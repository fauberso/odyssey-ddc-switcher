/*
 * Samsung Odyssey G95C / Neo G95NC Hardware Input Switcher (DDC/CI over HDMI)
 *
 * Uses an Arduino Nano + HDMI breakout board plugged into a spare HDMI port
 * to switch monitor inputs (DisplayPort, HDMI 1, HDMI 2, HDMI 3) and PBP modes
 * via VESA DDC/CI (I2C @ 0x37) using physical push buttons or exposed wires.
 *
 * Wiring (Arduino Nano -> HDMI Breakout):
 *   A5 (SCL) -> HDMI Pin 15 (DDC SCL)  [with 4.7k pull-up to 5V]
 *   A4 (SDA) -> HDMI Pin 16 (DDC SDA)  [with 4.7k pull-up to 5V]
 *   GND      -> HDMI Pin 17 (DDC/CEC GND)
 *   5V       -> HDMI Pin 18 (+5V Power, spare port only!)
 *
 * Triggers (momentary button or exposed wire tapped to GND):
 *   D4 -> DisplayPort (0x0F)
 *   D5 -> HDMI 1      (0x05 — may be 0x11 on some firmware revisions)
 *   D6 -> HDMI 2      (0x06 — may be 0x12 on some firmware revisions)
 *
 * Serial Monitor (115200 baud) discovery commands:
 *   r         -> Read current VCP 0x60 (Input Source) hex code
 *   p         -> Read current VCP 0xE2 (Samsung PBP Layout) hex code
 *   scan      -> Check I2C connectivity to EDID (0x50) and DDC/CI (0x37)
 *   <hex>     -> Send VCP 0x60 = <hex> (e.g. "0F", "05", "06", "11", "12")
 *   pbp <hex> -> Send VCP 0xE2 = <hex> (e.g. "pbp 00" single, "pbp 03" 50/50)
 *
 * License: MIT
 */

#include <Wire.h>

// 7-bit I2C addresses on the HDMI DDC bus
static const uint8_t I2C_ADDR_EDID   = 0x50;  // Monitor EDID EEPROM
static const uint8_t I2C_ADDR_DDC_CI = 0x37;  // DDC/CI command interface (write byte 0x6E)

// VESA MCCS & Samsung vendor VCP feature codes
static const uint8_t VCP_INPUT_SOURCE = 0x60; // Standard Input Source Select
static const uint8_t VCP_SAMSUNG_PBP  = 0xE2; // Samsung PBP/PIP Layout Mode

// Debounce window in milliseconds.
// Increase to 150-200 ms if using bare/exposed wires instead of tactile switches.
static const uint32_t DEBOUNCE_MS = 60;

// I2C bus clock in Hz (50 kHz is significantly more reliable over HDMI cables)
static const uint32_t DDC_I2C_CLOCK_HZ = 50000UL;

struct SourceTrigger {
  uint8_t pin;
  uint8_t vcpCode;
  uint16_t value;
  const char* label;
  bool lastReading;
  bool stableState;
  uint32_t lastChangeMs;
};

// Typical Samsung Odyssey G95C (49") / Neo G95NC (57") VCP 0x60 values:
//   DisplayPort : 0x0F (15)
//   HDMI 1      : 0x05 or 0x11 (depends on firmware version)
//   HDMI 2      : 0x06 or 0x12 (depends on firmware version)
//   HDMI 3      : 0x01 or 0x13 (57" Neo G95NC only)
//
// Tip: Switch inputs manually with the monitor joystick and type 'r' in
// Serial Monitor to verify the exact hex values for your firmware.
SourceTrigger triggers[] = {
  { 4, VCP_INPUT_SOURCE, 0x0F, "DisplayPort", HIGH, HIGH, 0 },
  { 5, VCP_INPUT_SOURCE, 0x05, "HDMI 1",      HIGH, HIGH, 0 },
  { 6, VCP_INPUT_SOURCE, 0x06, "HDMI 2",      HIGH, HIGH, 0 },
  // Optional extra triggers (uncomment and wire to D7/D8 -> GND):
  // { 7, VCP_INPUT_SOURCE, 0x01, "HDMI 3",      HIGH, HIGH, 0 },
  // { 8, VCP_SAMSUNG_PBP,  0x03, "PBP 50/50",   HIGH, HIGH, 0 },
};

static const uint8_t NUM_TRIGGERS = sizeof(triggers) / sizeof(triggers[0]);

// --- Low-level DDC/CI helpers ---

bool pingI2C(uint8_t addr) {
  Wire.beginTransmission(addr);
  return Wire.endTransmission() == 0;
}

// VESA DDC/CI "Set VCP Feature" (Command 0x03)
// Wire format: [0x6E] 0x51 0x84 0x03 <vcp> <valHi> <valLo> <xor_checksum>
bool setVcp(uint8_t vcpCode, uint16_t value) {
  const uint8_t valHi = (uint8_t)((value >> 8) & 0xFF);
  const uint8_t valLo = (uint8_t)(value & 0xFF);
  const uint8_t destWrite = (uint8_t)(I2C_ADDR_DDC_CI << 1); // 0x6E
  const uint8_t chk = destWrite ^ 0x51 ^ 0x84 ^ 0x03 ^ vcpCode ^ valHi ^ valLo;

  Wire.beginTransmission(I2C_ADDR_DDC_CI);
  Wire.write(0x51);     // Source address: Host
  Wire.write(0x84);     // Length: 4 payload bytes | 0x80 flag
  Wire.write(0x03);     // Opcode: Set VCP Feature
  Wire.write(vcpCode);  // Feature code
  Wire.write(valHi);    // Value high byte (SH)
  Wire.write(valLo);    // Value low byte (SL)
  Wire.write(chk);      // XOR checksum
  const uint8_t err = Wire.endTransmission();

  if (err != 0) {
    Serial.print(F("DDC/CI write failed (I2C error "));
    Serial.print(err);
    Serial.println(F(")"));
    return false;
  }

  // VESA DDC/CI spec requires >= 50 ms after a Set VCP command
  delay(60);
  return true;
}

// VESA DDC/CI "Get VCP Feature" (Command 0x01)
// Request: [0x6E] 0x51 0x82 0x01 <vcp> <xor_checksum>
// Reply:   [0x6F] 0x6E 0x88 0x02 <rc> <vcp> <type> <mh> <ml> <sh> <sl> <chk>
bool getVcp(uint8_t vcpCode, uint16_t& currentVal) {
  const uint8_t destWrite = (uint8_t)(I2C_ADDR_DDC_CI << 1); // 0x6E
  const uint8_t chk = destWrite ^ 0x51 ^ 0x82 ^ 0x01 ^ vcpCode;

  Wire.beginTransmission(I2C_ADDR_DDC_CI);
  Wire.write(0x51);
  Wire.write(0x82);     // Length: 2 payload bytes | 0x80 flag
  Wire.write(0x01);     // Opcode: Get VCP Feature
  Wire.write(vcpCode);
  Wire.write(chk);
  const uint8_t err = Wire.endTransmission();
  if (err != 0) {
    Serial.print(F("GetVCP write failed (I2C error "));
    Serial.print(err);
    Serial.println(F(")"));
    return false;
  }

  // VESA DDC/CI spec requires >= 40 ms wait before reading the reply
  delay(50);

  const uint8_t received = Wire.requestFrom(I2C_ADDR_DDC_CI, (uint8_t)11);
  if (received < 11) {
    Serial.print(F("GetVCP short read ("));
    Serial.print(received);
    Serial.println(F(" bytes)"));
    return false;
  }

  uint8_t buf[11];
  for (uint8_t i = 0; i < 11; ++i) {
    buf[i] = Wire.read();
  }

  // Reply checksum starts with virtual host destination address 0x50
  uint8_t rchk = 0x50;
  for (uint8_t i = 0; i < 10; ++i) {
    rchk ^= buf[i];
  }

  if (rchk != buf[10]) {
    Serial.println(F("GetVCP checksum mismatch."));
    return false;
  }
  if (buf[2] != 0x02 || buf[3] != 0x00) {
    Serial.print(F("GetVCP unsupported or error (opcode=0x"));
    Serial.print(buf[2], HEX);
    Serial.print(F(", rc=0x"));
    Serial.print(buf[3], HEX);
    Serial.println(F(")"));
    return false;
  }

  currentVal = ((uint16_t)buf[8] << 8) | buf[9];
  return true;
}

void printBusStatus() {
  Serial.print(F("  EDID   (0x50): "));
  Serial.println(pingI2C(I2C_ADDR_EDID) ? F("OK") : F("NOT FOUND"));
  Serial.print(F("  DDC/CI (0x37): "));
  Serial.println(pingI2C(I2C_ADDR_DDC_CI) ? F("OK") : F("NOT FOUND"));
}

void printHex16(uint16_t val) {
  Serial.print(F("0x"));
  if (val < 0x10) Serial.print('0');
  Serial.println(val, HEX);
}

void handleSerialCommand() {
  if (!Serial.available()) return;

  String line = Serial.readStringUntil('\n');
  line.trim();
  if (line.length() == 0) return;

  if (line.equalsIgnoreCase("r")) {
    uint16_t val = 0;
    if (getVcp(VCP_INPUT_SOURCE, val)) {
      Serial.print(F("Current Input (VCP 0x60) = "));
      printHex16(val);
    }
  } else if (line.equalsIgnoreCase("p")) {
    uint16_t val = 0;
    if (getVcp(VCP_SAMSUNG_PBP, val)) {
      Serial.print(F("Current PBP Mode (VCP 0xE2) = "));
      printHex16(val);
    }
  } else if (line.equalsIgnoreCase("scan")) {
    Serial.println(F("Scanning HDMI DDC bus..."));
    printBusStatus();
  } else if (line.startsWith("pbp ") || line.startsWith("PBP ")) {
    uint16_t val = (uint16_t)strtoul(line.c_str() + 4, nullptr, 16);
    Serial.print(F("Setting PBP Mode (VCP 0xE2) -> "));
    printHex16(val);
    setVcp(VCP_SAMSUNG_PBP, val);
  } else {
    uint16_t val = (uint16_t)strtoul(line.c_str(), nullptr, 16);
    Serial.print(F("Setting Input Source (VCP 0x60) -> "));
    printHex16(val);
    setVcp(VCP_INPUT_SOURCE, val);
  }
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  Wire.setClock(DDC_I2C_CLOCK_HZ);

  for (uint8_t i = 0; i < NUM_TRIGGERS; ++i) {
    pinMode(triggers[i].pin, INPUT_PULLUP);
  }

  Serial.println();
  Serial.println(F("=== Samsung Odyssey DDC/CI Input Switcher ==="));
  printBusStatus();
  Serial.println(F("Commands: 'r' (read input), 'p' (read PBP), 'scan', '<hex>', 'pbp <hex>'"));
}

void loop() {
  const uint32_t now = millis();

  // Check physical buttons / exposed wire triggers
  for (uint8_t i = 0; i < NUM_TRIGGERS; ++i) {
    SourceTrigger& t = triggers[i];
    const bool reading = digitalRead(t.pin);

    if (reading != t.lastReading) {
      t.lastChangeMs = now;
      t.lastReading = reading;
    }

    if ((now - t.lastChangeMs) >= DEBOUNCE_MS && reading != t.stableState) {
      t.stableState = reading;
      if (t.stableState == LOW) {
        Serial.print(F("Trigger [D"));
        Serial.print(t.pin);
        Serial.print(F("] -> "));
        Serial.print(t.label);
        Serial.print(F(" (VCP 0x"));
        Serial.print(t.vcpCode, HEX);
        Serial.print(F(" = "));
        printHex16(t.value);
        setVcp(t.vcpCode, t.value);
      }
    }
  }

  // Handle interactive Serial Monitor commands
  handleSerialCommand();
}
