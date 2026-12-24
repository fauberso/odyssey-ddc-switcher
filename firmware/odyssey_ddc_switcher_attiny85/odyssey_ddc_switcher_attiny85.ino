/*
 * Samsung Odyssey G95C / Neo G95NC Hardware Input Switcher (Digispark ATtiny85)
 *
 * Uses a Digispark ATtiny85 Rev 3 board + HDMI breakout board plugged into a
 * spare HDMI port to switch monitor inputs, toggle PIP, and probe VCP registers
 * via VESA DDC/CI (I2C @ 0x37). Implements an open-drain software I2C master on
 * P0 (SDA) and P2 (SCL) with clock-stretching support, so no external I2C
 * library is required.
 *
 * Two modes (controlled by ENABLE_DIGICDC below):
 *
 *   ENABLE_DIGICDC = 1 (default):
 *     - Virtual USB serial via <DigiCDC.h> (SerialUSB) over P3 (D-) and P4 (D+).
 *     - Supports interactive commands: r, p, pip, scan, get <vcp>,
 *       set <vcp> <val>, pbp <hex>, <hex>, help.
 *     - Because DigiCDC uses P3 and P4 for USB, only P1 is used as a physical
 *       push button (cycles DisplayPort <-> HDMI 1). Do not press any buttons
 *       wired to P3/P4 while USB serial is active.
 *     - Requires Digistump AVR Boards (ArminJo/DigistumpArduino) for <DigiCDC.h>.
 *
 *   ENABLE_DIGICDC = 0 (standalone 3-button mode):
 *     - No USB serial stack; frees P3 and P4 for three dedicated buttons:
 *         P1 -> Button 1 to +5V (DisplayPort, active-HIGH + 10k pull-down R3)
 *         P3 -> Button 2 to GND (HDMI 1, active-LOW, INPUT_PULLUP)
 *         P4 -> Button 3 to GND (Toggle PIP on/off, active-LOW, INPUT_PULLUP)
 *
 * Digispark ATtiny85 Rev 3 Pinout:
 *   5V  -> Bottom +5V rail (+ HDMI Pin 18, spare port only)
 *   GND -> Bottom GND rail (+ HDMI Pin 17)
 *   P0  -> HDMI Pin 16 (DDC SDA) [with 4.7k pull-up R1 to 5V]
 *   P1  -> Button 1 -> 5V (active-HIGH with 10k pull-down R3 to GND)
 *   P2  -> HDMI Pin 15 (DDC SCL) [with 4.7k pull-up R2 to 5V]
 *   P3  -> USB D- (DigiCDC when enabled; Button 2 -> GND when disabled)
 *   P4  -> USB D+ (DigiCDC when enabled; Button 3 -> GND when disabled)
 *   P5  -> Unused (RESET on most Rev 3 clones)
 *
 * License: MIT
 */

#include <Arduino.h>

// Set to 1 for DigiCDC virtual USB serial (SerialUSB) + P1 DP/HDMI1 cycle button.
// Set to 0 for standalone 3-button mode (P1=DP, P3=HDMI 1, P4=PIP toggle).
#define ENABLE_DIGICDC 1

// Set to 1 for Odyssey firmware 1009.2+ (HDMI 1 = 0x11).
// Set to 0 for older firmware ~1007.0   (HDMI 1 = 0x05).
#define ODYSSEY_FIRMWARE_1009_PLUS 0

#if ENABLE_DIGICDC
#include <DigiCDC.h>
#endif

#if ODYSSEY_FIRMWARE_1009_PLUS
static const uint16_t VAL_HDMI1 = 0x11;
#else
static const uint16_t VAL_HDMI1 = 0x05;
#endif
static const uint16_t VAL_DP      = 0x0F;
static const uint16_t VAL_PBP_OFF = 0x00;
static const uint16_t VAL_PIP_ON  = 0x10;

// Digispark ATtiny85 pin numbers (P0..P4)
static const uint8_t PIN_SDA       = 0; // P0 (PB0)
static const uint8_t PIN_BTN_DP    = 1; // P1 (PB1, active-HIGH due to onboard LED)
static const uint8_t PIN_SCL       = 2; // P2 (PB2)
static const uint8_t PIN_BTN_HDMI1 = 3; // P3 (PB3, USB D- when DigiCDC enabled)
static const uint8_t PIN_BTN_PIP   = 4; // P4 (PB4, USB D+ when DigiCDC enabled)

// DDC/CI constants
static const uint8_t I2C_ADDR_EDID    = 0x50; // Monitor EDID EEPROM
static const uint8_t I2C_ADDR_DDC_CI  = 0x37; // 7-bit address (write 0x6E, read 0x6F)
static const uint8_t VCP_INPUT_SOURCE = 0x60;
static const uint8_t VCP_SAMSUNG_PBP  = 0xE2;

// Timing constants
static const uint8_t  I2C_HALF_DELAY_US = 12; // ~40 kHz
static const uint32_t DEBOUNCE_MS       = 60;
static const uint8_t  MAX_TX_ATTEMPTS   = 2;

static bool pipEnabled = false;

// Keep USB alive during delays when DigiCDC is enabled
inline void waitMs(uint16_t ms) {
#if ENABLE_DIGICDC
  SerialUSB.delay(ms);
#else
  delay(ms);
#endif
}

inline void usbRefresh() {
#if ENABLE_DIGICDC
  SerialUSB.refresh();
#endif
}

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
  // Support clock stretching while staying well under V-USB's 10 ms service window
  uint16_t timeout = 400;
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
  usbRefresh();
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

uint8_t i2cReadByte(bool sendAck) {
  uint8_t data = 0;
  sdaRelease();
  for (uint8_t i = 0; i < 8; ++i) {
    data <<= 1;
    delayMicroseconds(I2C_HALF_DELAY_US);
    sclRelease();
    delayMicroseconds(I2C_HALF_DELAY_US);
    if (digitalRead(PIN_SDA) == HIGH) {
      data |= 1;
    }
    sclLow();
  }

  // 9th clock cycle: master drives ACK (LOW) or NACK (HIGH)
  if (sendAck) {
    sdaLow();
  } else {
    sdaRelease();
  }
  delayMicroseconds(I2C_HALF_DELAY_US);
  sclRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  sclLow();
  sdaRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  return data;
}

#if ENABLE_DIGICDC
bool pingI2C(uint8_t addr) {
  i2cStart();
  const bool ack = i2cWriteByte((uint8_t)(addr << 1));
  i2cStop();
  return ack;
}
#endif

// VESA DDC/CI "Set VCP Feature" (Command 0x03)
// Wire format: [0x6E] 0x51 0x84 0x03 <vcp> <valHi> <valLo> <xor_checksum>
bool sendSetVcpOnce(uint8_t vcpCode, uint16_t value) {
  const uint8_t destWrite = (uint8_t)(I2C_ADDR_DDC_CI << 1); // 0x6E
  const uint8_t valHi = (uint8_t)((value >> 8) & 0xFF);
  const uint8_t valLo = (uint8_t)(value & 0xFF);
  const uint8_t chk = destWrite ^ 0x51 ^ 0x84 ^ 0x03 ^ vcpCode ^ valHi ^ valLo;

  const uint8_t packet[8] = {
    destWrite, 0x51, 0x84, 0x03, vcpCode, valHi, valLo, chk,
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
  waitMs(60);
  return ok;
}

bool setVcp(uint8_t vcpCode, uint16_t value) {
  for (uint8_t attempt = 0; attempt < MAX_TX_ATTEMPTS; ++attempt) {
    if (sendSetVcpOnce(vcpCode, value)) {
      return true;
    }
    waitMs(50);
  }
  return false;
}

// VESA DDC/CI "Get VCP Feature" (Command 0x01)
// Request: [0x6E] 0x51 0x82 0x01 <vcp> <xor_checksum>
// Reply:   [0x6F] 0x6E 0x88 0x02 <rc> <vcp> <type> <mh> <ml> <sh> <sl> <chk>
bool getVcp(uint8_t vcpCode, uint16_t& currentVal, uint16_t* maxVal = nullptr) {
  const uint8_t destWrite = (uint8_t)(I2C_ADDR_DDC_CI << 1); // 0x6E
  const uint8_t chk = destWrite ^ 0x51 ^ 0x82 ^ 0x01 ^ vcpCode;
  const uint8_t req[6] = { destWrite, 0x51, 0x82, 0x01, vcpCode, chk };

  i2cStart();
  bool ok = true;
  for (uint8_t i = 0; i < sizeof(req); ++i) {
    if (!i2cWriteByte(req[i])) {
      ok = false;
      break;
    }
  }
  i2cStop();
  if (!ok) return false;

  // VESA DDC/CI spec requires >= 40 ms wait before reading the reply
  waitMs(50);

  uint8_t buf[11];
  i2cStart();
  if (!i2cWriteByte((uint8_t)(destWrite | 0x01))) { // 0x6F read address
    i2cStop();
    return false;
  }
  for (uint8_t i = 0; i < 11; ++i) {
    buf[i] = i2cReadByte(i < 10); // ACK first 10 bytes, NACK final checksum byte
  }
  i2cStop();

  uint8_t rchk = 0x50;
  for (uint8_t i = 0; i < 10; ++i) {
    rchk ^= buf[i];
  }
  if (rchk != buf[10] || buf[2] != 0x02 || buf[3] != 0x00) {
    return false;
  }

  if (maxVal != nullptr) {
    *maxVal = ((uint16_t)buf[6] << 8) | buf[7];
  }
  currentVal = ((uint16_t)buf[8] << 8) | buf[9];
  return true;
}

// Queries VCP 0xE2 first (low byte is 0x00 when off, e.g. 0x3900 / 0x3910)
// and falls back to local state if the read fails.
bool togglePip() {
  uint16_t cur = 0;
  if (getVcp(VCP_SAMSUNG_PBP, cur)) {
    pipEnabled = ((cur & 0xFF) != VAL_PBP_OFF);
  }
  pipEnabled = !pipEnabled;
  return setVcp(VCP_SAMSUNG_PBP, pipEnabled ? VAL_PIP_ON : VAL_PBP_OFF);
}

#if ENABLE_DIGICDC

// Compact SerialUSB formatting and parsing (no String or strtoul to fit ATtiny85 flash)

void printHexByte(uint8_t val) {
  SerialUSB.print(F("0x"));
  if (val < 0x10) SerialUSB.print('0');
  SerialUSB.print(val, HEX);
}

void printHex16(uint16_t val) {
  SerialUSB.print(F("0x"));
  if (val > 0xFF) {
    if (val < 0x1000) SerialUSB.print('0');
  } else if (val < 0x10) {
    SerialUSB.print('0');
  }
  SerialUSB.print(val, HEX);
}

void printBusStatus() {
  SerialUSB.print(F("EDID 0x50: "));
  SerialUSB.println(pingI2C(I2C_ADDR_EDID) ? F("OK") : F("NO"));
  SerialUSB.print(F("DDC  0x37: "));
  SerialUSB.println(pingI2C(I2C_ADDR_DDC_CI) ? F("OK") : F("NO"));
}

void printHelp() {
  SerialUSB.println(F("r | p | pip | scan | get <vcp> | set <vcp> <val> | pbp <hex> | <hex>"));
}

bool eqIgnoreCase(const char* a, const char* b) {
  while (*a && *b) {
    char ca = (*a >= 'A' && *a <= 'Z') ? (char)(*a + ('a' - 'A')) : *a;
    char cb = (*b >= 'A' && *b <= 'Z') ? (char)(*b + ('a' - 'A')) : *b;
    if (ca != cb) return false;
    ++a;
    ++b;
  }
  return *a == '\0' && *b == '\0';
}

bool nextToken(const char*& p, char* out, uint8_t outSize) {
  while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') ++p;
  if (*p == '\0') {
    out[0] = '\0';
    return false;
  }
  uint8_t i = 0;
  while (*p && *p != ' ' && *p != '\t' && *p != '\r' && *p != '\n') {
    if (i + 1 < outSize) out[i++] = *p;
    ++p;
  }
  out[i] = '\0';
  return true;
}

bool parseHexUint16(const char* s, uint16_t& out) {
  if (s == nullptr || *s == '\0') return false;
  if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) s += 2;
  if (*s == '\0') return false;

  uint32_t acc = 0;
  while (*s) {
    const char c = *s++;
    uint8_t nib = 0;
    if (c >= '0' && c <= '9') nib = (uint8_t)(c - '0');
    else if (c >= 'a' && c <= 'f') nib = (uint8_t)(c - 'a' + 10);
    else if (c >= 'A' && c <= 'F') nib = (uint8_t)(c - 'A' + 10);
    else return false;
    acc = (acc << 4) | nib;
    if (acc > 0xFFFFUL) return false;
  }
  out = (uint16_t)acc;
  return true;
}

bool parseHexByte(const char* s, uint8_t& out) {
  uint16_t tmp = 0;
  if (!parseHexUint16(s, tmp) || tmp > 0xFF) return false;
  out = (uint8_t)tmp;
  return true;
}

void readAndPrintVcp(uint8_t vcpCode) {
  uint16_t cur = 0;
  uint16_t maxVal = 0;
  if (getVcp(vcpCode, cur, &maxVal)) {
    SerialUSB.print(F("VCP "));
    printHexByte(vcpCode);
    SerialUSB.print(F(" = "));
    printHex16(cur);
    SerialUSB.print(F(" (max "));
    printHex16(maxVal);
    SerialUSB.println(')');
  } else {
    SerialUSB.println(F("GetVCP failed"));
  }
}

void writeAndPrintVcp(uint8_t vcpCode, uint16_t value) {
  SerialUSB.print(F("Set "));
  printHexByte(vcpCode);
  SerialUSB.print(F(" -> "));
  printHex16(value);
  SerialUSB.println(setVcp(vcpCode, value) ? F(" OK") : F(" NACK"));
}

void processSerialLine(const char* line) {
  const char* p = line;
  char tok1[10];
  char tok2[10];
  char tok3[10];
  char extra[4];

  if (!nextToken(p, tok1, sizeof(tok1))) return;
  const bool has2 = nextToken(p, tok2, sizeof(tok2));
  const bool has3 = has2 ? nextToken(p, tok3, sizeof(tok3)) : false;
  const bool hasExtra = has3 ? nextToken(p, extra, sizeof(extra)) : false;

  if (eqIgnoreCase(tok1, "r") && !has2) {
    readAndPrintVcp(VCP_INPUT_SOURCE);
  } else if (eqIgnoreCase(tok1, "p") && !has2) {
    readAndPrintVcp(VCP_SAMSUNG_PBP);
  } else if (eqIgnoreCase(tok1, "pip") && !has2) {
    const bool ok = togglePip();
    SerialUSB.print(F("PIP -> "));
    SerialUSB.print(pipEnabled ? F("ON") : F("OFF"));
    SerialUSB.println(ok ? F(" OK") : F(" NACK"));
  } else if (eqIgnoreCase(tok1, "scan") && !has2) {
    printBusStatus();
  } else if ((eqIgnoreCase(tok1, "help") || eqIgnoreCase(tok1, "?")) && !has2) {
    printHelp();
  } else if (eqIgnoreCase(tok1, "get")) {
    uint8_t vcp = 0;
    if (!has2 || has3 || !parseHexByte(tok2, vcp)) {
      SerialUSB.println(F("Use: get <vcp>"));
      return;
    }
    readAndPrintVcp(vcp);
  } else if (eqIgnoreCase(tok1, "set")) {
    uint8_t vcp = 0;
    uint16_t val = 0;
    if (!has2 || !has3 || hasExtra || !parseHexByte(tok2, vcp) || !parseHexUint16(tok3, val)) {
      SerialUSB.println(F("Use: set <vcp> <val>"));
      return;
    }
    writeAndPrintVcp(vcp, val);
  } else if (eqIgnoreCase(tok1, "pbp")) {
    uint16_t val = 0;
    if (!has2 || has3 || !parseHexUint16(tok2, val)) {
      SerialUSB.println(F("Use: pbp <hex>"));
      return;
    }
    writeAndPrintVcp(VCP_SAMSUNG_PBP, val);
  } else if (!has2) {
    uint16_t val = 0;
    if (!parseHexUint16(tok1, val)) {
      SerialUSB.println(F("Unknown. Type help"));
      return;
    }
    writeAndPrintVcp(VCP_INPUT_SOURCE, val);
  } else {
    SerialUSB.println(F("Unknown. Type help"));
  }
}

void pollSerialUSB() {
  static char rxBuf[24];
  static uint8_t rxLen = 0;

  while (SerialUSB.available()) {
    const char c = (char)SerialUSB.read();
    if (c == '\r' || c == '\n') {
      if (rxLen > 0) {
        rxBuf[rxLen] = '\0';
        rxLen = 0;
        processSerialLine(rxBuf);
      }
    } else if (rxLen < (uint8_t)(sizeof(rxBuf) - 1)) {
      rxBuf[rxLen++] = c;
    }
  }
  SerialUSB.refresh();
}

// In DigiCDC mode, P1 cycles between DisplayPort and HDMI 1
static const uint16_t CYCLE_INPUTS[] = { VAL_DP, VAL_HDMI1 };
static const uint8_t NUM_CYCLE_INPUTS = sizeof(CYCLE_INPUTS) / sizeof(CYCLE_INPUTS[0]);
static uint8_t cycleIndex = 0;
static bool p1LastReading = LOW;
static bool p1StableState = LOW;
static uint32_t p1LastChangeMs = 0;

#else

struct SourceTrigger {
  uint8_t pin;
  bool activeLow;     // true: button to GND (INPUT_PULLUP); false: button to 5V + 10k pull-down (INPUT)
  uint8_t vcpCode;
  uint16_t value;
  bool isPipToggle;
  bool lastReading;
  bool stableState;
  uint32_t lastChangeMs;
};

SourceTrigger triggers[] = {
  { PIN_BTN_DP,    false, VCP_INPUT_SOURCE, VAL_DP,     false, LOW,  LOW,  0 },
  { PIN_BTN_HDMI1, true,  VCP_INPUT_SOURCE, VAL_HDMI1,  false, HIGH, HIGH, 0 },
  { PIN_BTN_PIP,   true,  VCP_SAMSUNG_PBP,  VAL_PIP_ON, true,  HIGH, HIGH, 0 },
};

static const uint8_t NUM_TRIGGERS = sizeof(triggers) / sizeof(triggers[0]);

#endif

void setup() {
  i2cInit();

#if ENABLE_DIGICDC
  pinMode(PIN_BTN_DP, INPUT); // P1 active-HIGH with external 10k pull-down R3
  SerialUSB.begin();
  waitMs(500);
  SerialUSB.println(F("Odyssey DDC/CI (DigiCDC)"));
  printBusStatus();
  printHelp();
#else
  for (uint8_t i = 0; i < NUM_TRIGGERS; ++i) {
    pinMode(triggers[i].pin, triggers[i].activeLow ? INPUT_PULLUP : INPUT);
  }
  waitMs(200);
#endif
}

void loop() {
  const uint32_t now = millis();

#if ENABLE_DIGICDC
  // Single cycle button on P1 (active-HIGH): DisplayPort <-> HDMI 1
  const bool reading = (digitalRead(PIN_BTN_DP) == HIGH);
  if (reading != p1LastReading) {
    p1LastChangeMs = now;
    p1LastReading = reading;
  }
  if ((now - p1LastChangeMs) >= DEBOUNCE_MS && reading != p1StableState) {
    p1StableState = reading;
    if (p1StableState == HIGH) {
      writeAndPrintVcp(VCP_INPUT_SOURCE, CYCLE_INPUTS[cycleIndex]);
      cycleIndex = (uint8_t)((cycleIndex + 1) % NUM_CYCLE_INPUTS);
    }
  }

  pollSerialUSB();
#else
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
        if (t.isPipToggle) {
          togglePip();
        } else {
          setVcp(t.vcpCode, t.value);
        }
      }
    }
  }
#endif
}
