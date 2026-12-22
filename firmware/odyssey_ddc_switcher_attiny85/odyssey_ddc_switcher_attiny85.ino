/*
 * Samsung Odyssey G95C / Neo G95NC Hardware Input Switcher (Digispark ATtiny85)
 *
 * Uses a Digispark ATtiny85 Rev 3 board + HDMI breakout board plugged into a
 * spare HDMI port to switch monitor inputs via VESA DDC/CI (I2C @ 0x37) with
 * 3 push buttons. Implements a small open-drain bit-banged I2C master on P0
 * (SDA) and P2 (SCL) with clock-stretching support, so no external I2C library
 * (TinyWireM / Wire) is required.
 *
 * Digispark ATtiny85 Rev 3 Pinout:
 *   5V  -> Bottom +5V rail (+ HDMI Pin 18, spare port only)
 *   GND -> Bottom GND rail (+ HDMI Pin 17)
 *   P0  -> HDMI Pin 16 (DDC SDA) [with 4.7k pull-up R1 to 5V]
 *   P1  -> Button 1 -> 5V (DisplayPort, active-HIGH with 10k pull-down R3 to GND;
 *          wired active-HIGH because Digispark's onboard LED pulls P1 toward GND)
 *   P2  -> HDMI Pin 15 (DDC SCL) [with 4.7k pull-up R2 to 5V]
 *   P3  -> Button 2 -> GND (HDMI 1, active-LOW using INPUT_PULLUP)
 *   P4  -> Button 3 -> GND (HDMI 2, active-LOW using INPUT_PULLUP)
 *   P5  -> Unused (RESET on most Rev 3 clones)
 *
 * Arduino IDE settings (ATTinyCore or Digistump AVR Boards):
 *   ATTinyCore : ATtiny85 (Micronucleus / DigiSpark), 16 MHz
 *   Digistump  : Digispark (Default - 16.5mhz)
 *
 * License: MIT
 */

#include <Arduino.h>

// Set to 1 for Odyssey firmware 1009.2+ (HDMI 1 = 0x11, HDMI 2 = 0x12).
// Set to 0 for older firmware ~1007.0   (HDMI 1 = 0x05, HDMI 2 = 0x06).
#define ODYSSEY_FIRMWARE_1009_PLUS 0

#if ODYSSEY_FIRMWARE_1009_PLUS
static const uint16_t VAL_HDMI1 = 0x11;
static const uint16_t VAL_HDMI2 = 0x12;
#else
static const uint16_t VAL_HDMI1 = 0x05;
static const uint16_t VAL_HDMI2 = 0x06;
#endif
static const uint16_t VAL_DP = 0x0F;

// Digispark ATtiny85 pin numbers (P0..P4)
static const uint8_t PIN_SDA       = 0; // P0 (PB0)
static const uint8_t PIN_BTN_DP    = 1; // P1 (PB1, active-HIGH due to onboard LED)
static const uint8_t PIN_SCL       = 2; // P2 (PB2)
static const uint8_t PIN_BTN_HDMI1 = 3; // P3 (PB3, active-LOW)
static const uint8_t PIN_BTN_HDMI2 = 4; // P4 (PB4, active-LOW)

// DDC/CI constants
static const uint8_t I2C_ADDR_DDC_CI  = 0x37; // 7-bit address (write byte 0x6E)
static const uint8_t VCP_INPUT_SOURCE = 0x60;
static const uint8_t VCP_SAMSUNG_PBP  = 0xE2;

// Timing constants
static const uint8_t  I2C_HALF_DELAY_US = 12; // ~40 kHz
static const uint32_t DEBOUNCE_MS       = 60;
static const uint8_t  MAX_TX_ATTEMPTS   = 2;

struct SourceTrigger {
  uint8_t pin;
  bool activeLow;     // true: button to GND (INPUT_PULLUP); false: button to 5V + 10k pull-down (INPUT)
  uint8_t vcpCode;
  uint16_t value;
  bool lastReading;
  bool stableState;
  uint32_t lastChangeMs;
};

// Reassign any button to HDMI 3 (0x01 / 0x13) or PBP (VCP_SAMSUNG_PBP, 0x03) if needed.
SourceTrigger triggers[] = {
  { PIN_BTN_DP,    false, VCP_INPUT_SOURCE, VAL_DP,    LOW,  LOW,  0 },
  { PIN_BTN_HDMI1, true,  VCP_INPUT_SOURCE, VAL_HDMI1, HIGH, HIGH, 0 },
  { PIN_BTN_HDMI2, true,  VCP_INPUT_SOURCE, VAL_HDMI2, HIGH, HIGH, 0 },
};

static const uint8_t NUM_TRIGGERS = sizeof(triggers) / sizeof(triggers[0]);

// Open-drain software I2C master (never drives pins OUTPUT HIGH)

inline void sdaLow() {
  digitalWrite(PIN_SDA, LOW);
  pinMode(PIN_SDA, OUTPUT);
}

inline void sdaRelease() {
  pinMode(PIN_SDA, INPUT);
  digitalWrite(PIN_SDA, LOW);
}

inline void sclLow() {
  digitalWrite(PIN_SCL, LOW);
  pinMode(PIN_SCL, OUTPUT);
}

inline void sclRelease() {
  pinMode(PIN_SCL, INPUT);
  digitalWrite(PIN_SCL, LOW);
  // Wait for slave clock stretching with a ~10 ms timeout
  uint16_t timeout = 2000;
  while (digitalRead(PIN_SCL) == LOW && --timeout > 0) {
    delayMicroseconds(5);
  }
}

void i2cInit() {
  sdaRelease();
  sclRelease();
}

void i2cStart() {
  sdaRelease();
  sclRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  sdaLow();
  delayMicroseconds(I2C_HALF_DELAY_US);
  sclLow();
  delayMicroseconds(I2C_HALF_DELAY_US);
}

void i2cStop() {
  sdaLow();
  delayMicroseconds(I2C_HALF_DELAY_US);
  sclRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  sdaRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
}

bool i2cWriteByte(uint8_t data) {
  for (uint8_t mask = 0x80; mask != 0; mask >>= 1) {
    if (data & mask) {
      sdaRelease();
    } else {
      sdaLow();
    }
    delayMicroseconds(I2C_HALF_DELAY_US);
    sclRelease();
    delayMicroseconds(I2C_HALF_DELAY_US);
    sclLow();
  }

  // 9th clock cycle: sample ACK (LOW = ACK, HIGH = NACK)
  sdaRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  sclRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  const bool ack = (digitalRead(PIN_SDA) == LOW);
  sclLow();
  delayMicroseconds(I2C_HALF_DELAY_US);
  return ack;
}

// VESA DDC/CI "Set VCP Feature" (Command 0x03)
// Wire format: [0x6E] 0x51 0x84 0x03 <vcp> <valHi> <valLo> <xor_checksum>
bool sendSetVcpOnce(uint8_t vcpCode, uint16_t value) {
  const uint8_t destWrite = (uint8_t)(I2C_ADDR_DDC_CI << 1); // 0x6E
  const uint8_t valHi = (uint8_t)((value >> 8) & 0xFF);
  const uint8_t valLo = (uint8_t)(value & 0xFF);
  const uint8_t chk = destWrite ^ 0x51 ^ 0x84 ^ 0x03 ^ vcpCode ^ valHi ^ valLo;

  const uint8_t packet[8] = {
    destWrite,
    0x51,
    0x84,
    0x03,
    vcpCode,
    valHi,
    valLo,
    chk,
  };

  i2cStart();
  bool ok = true;
  for (uint8_t i = 0; i < sizeof(packet); ++i) {
    if (!i2cWriteByte(packet[i])) {
      ok = false;
      break;
    }
  }
  i2cStop();

  // VESA DDC/CI spec requires >= 50 ms after a Set VCP command
  delay(60);
  return ok;
}

bool setVcp(uint8_t vcpCode, uint16_t value) {
  for (uint8_t attempt = 0; attempt < MAX_TX_ATTEMPTS; ++attempt) {
    if (sendSetVcpOnce(vcpCode, value)) {
      return true;
    }
    delay(50);
  }
  return false;
}

void setup() {
  i2cInit();
  for (uint8_t i = 0; i < NUM_TRIGGERS; ++i) {
    pinMode(triggers[i].pin, triggers[i].activeLow ? INPUT_PULLUP : INPUT);
  }
  // Give the monitor's DDC interface a moment to settle on power-up
  delay(200);
}

void loop() {
  const uint32_t now = millis();

  for (uint8_t i = 0; i < NUM_TRIGGERS; ++i) {
    SourceTrigger& t = triggers[i];
    const bool reading = (digitalRead(t.pin) == HIGH);

    if (reading != t.lastReading) {
      t.lastChangeMs = now;
      t.lastReading = reading;
    }

    if ((now - t.lastChangeMs) >= DEBOUNCE_MS && reading != t.stableState) {
      t.stableState = reading;
      const bool pressed = t.activeLow ? !t.stableState : t.stableState;
      if (pressed) {
        setVcp(t.vcpCode, t.value);
      }
    }
  }
}
