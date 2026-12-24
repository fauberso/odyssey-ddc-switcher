/*
 * Samsung Odyssey G95C / Neo G95NC Hardware Input Switcher (DDC/CI over HDMI)
 *
 * Uses an Arduino Nano + HDMI breakout board plugged into a spare HDMI port
 * to switch monitor inputs (DisplayPort, HDMI 1, HDMI 2, HDMI 3) and PBP modes
 * via VESA DDC/CI (I2C @ 0x37) using physical push buttons.
 *
 * Wiring (Arduino Nano -> HDMI Breakout):
 *   A5 (SCL) -> HDMI Pin 15 (DDC SCL)  [with 4.7k pull-up to 5V]
 *   A4 (SDA) -> HDMI Pin 16 (DDC SDA)  [with 4.7k pull-up to 5V]
 *   GND      -> HDMI Pin 17 (DDC/CEC GND)
 *   5V       -> HDMI Pin 18 (+5V Power, spare port only)
 *
 * Push Buttons (momentary switch between pin and GND, using INPUT_PULLUP):
 *   D4 -> DisplayPort (VCP 0x60 = 0x0F)
 *   D5 -> HDMI 1      (VCP 0x60 = 0x05, or 0x11 on some firmware revisions)
 *   D6 -> Toggle PIP  (VCP 0xE2 = 0x10 / 0x00)
 *
 * Serial Monitor (115200 baud) commands:
 *   r               -> Read current VCP 0x60 (Input Source)
 *   p               -> Read current VCP 0xE2 (Samsung PBP/PIP Layout)
 *   pip             -> Toggle PIP on/off (VCP 0xE2 = 0x10 / 0x00)
 *   scan            -> Check I2C connectivity to EDID (0x50) and DDC/CI (0x37)
 *   get <vcp>       -> Read any VCP code in hex (e.g. "get 10", "get 0xE2")
 *   set <vcp> <val> -> Write a 16-bit hex value to any VCP code (e.g. "set E3 0110")
 *   pbp <hex>       -> Shortcut for "set E2 <hex>" (e.g. "pbp 00", "pbp 03", "pbp 10")
 *   <hex>           -> Shortcut for "set 60 <hex>" (e.g. "0F", "05", "11")
 *   help            -> Print available commands
 *
 * License: MIT
 */

#include <Wire.h>

// 7-bit I2C addresses on the HDMI DDC bus
static const uint8_t I2C_ADDR_EDID   = 0x50;  // Monitor EDID EEPROM
static const uint8_t I2C_ADDR_DDC_CI = 0x37;  // DDC/CI command interface (write byte 0x6E)

// VESA MCCS & Samsung vendor VCP feature codes
static const uint8_t  VCP_INPUT_SOURCE = 0x60; // Standard Input Source Select
static const uint8_t  VCP_SAMSUNG_PBP  = 0xE2; // Samsung PBP/PIP Layout Mode
static const uint16_t VAL_PBP_OFF      = 0x00;
static const uint16_t VAL_PIP_ON       = 0x10;

// Debounce window in milliseconds.
static const uint32_t DEBOUNCE_MS = 60;

// I2C bus clock in Hz (50 kHz is significantly more reliable over HDMI cables)
static const uint32_t DDC_I2C_CLOCK_HZ = 50000UL;

struct SourceTrigger {
  uint8_t pin;
  uint8_t vcpCode;
  uint16_t value;
  bool isPipToggle;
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
  { 4, VCP_INPUT_SOURCE, 0x0F,       false, "DisplayPort", HIGH, HIGH, 0 },
  { 5, VCP_INPUT_SOURCE, 0x05,       false, "HDMI 1",      HIGH, HIGH, 0 },
  { 6, VCP_SAMSUNG_PBP,  VAL_PIP_ON, true,  "PIP Toggle",  HIGH, HIGH, 0 },
  // Optional extra triggers (uncomment and wire to D7/D8 -> GND):
  // { 7, VCP_INPUT_SOURCE, 0x06,       false, "HDMI 2",      HIGH, HIGH, 0 },
  // { 8, VCP_SAMSUNG_PBP,  0x03,       false, "PBP 50/50",   HIGH, HIGH, 0 },
};

static const uint8_t NUM_TRIGGERS = sizeof(triggers) / sizeof(triggers[0]);
static bool pipEnabled = false;

// Low-level DDC/CI helpers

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
bool getVcp(uint8_t vcpCode, uint16_t& currentVal, uint16_t* maxVal = nullptr) {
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

  if (maxVal != nullptr) {
    *maxVal = ((uint16_t)buf[6] << 8) | buf[7];
  }
  currentVal = ((uint16_t)buf[8] << 8) | buf[9];
  return true;
}

// Formatting and parsing helpers

void printHexByte(uint8_t val) {
  Serial.print(F("0x"));
  if (val < 0x10) Serial.print('0');
  Serial.print(val, HEX);
}

void printHex16(uint16_t val) {
  Serial.print(F("0x"));
  if (val > 0xFF) {
    if (val < 0x1000) Serial.print('0');
  } else if (val < 0x10) {
    Serial.print('0');
  }
  Serial.print(val, HEX);
}

void printBusStatus() {
  Serial.print(F("  EDID   (0x50): "));
  Serial.println(pingI2C(I2C_ADDR_EDID) ? F("OK") : F("NOT FOUND"));
  Serial.print(F("  DDC/CI (0x37): "));
  Serial.println(pingI2C(I2C_ADDR_DDC_CI) ? F("OK") : F("NOT FOUND"));
}

void printHelp() {
  Serial.println(F("Commands:"));
  Serial.println(F("  r               Read input source (VCP 0x60)"));
  Serial.println(F("  p               Read PBP/PIP layout (VCP 0xE2)"));
  Serial.println(F("  pip             Toggle PIP on/off (VCP 0xE2 = 0x10 / 0x00)"));
  Serial.println(F("  scan            Check EDID (0x50) and DDC/CI (0x37)"));
  Serial.println(F("  get <vcp>       Read any VCP code in hex (e.g. get 10)"));
  Serial.println(F("  set <vcp> <val> Write 16-bit hex value (e.g. set E3 0110)"));
  Serial.println(F("  pbp <hex>       Shortcut for set E2 <hex>"));
  Serial.println(F("  <hex>           Shortcut for set 60 <hex>"));
  Serial.println(F("  help            Show this message"));
}

bool eqIgnoreCase(const char* a, const char* b) {
  while (*a && *b) {
    char ca = (*a >= 'A' && *a <= 'Z') ? (*a + ('a' - 'A')) : *a;
    char cb = (*b >= 'A' && *b <= 'Z') ? (*b + ('a' - 'A')) : *b;
    if (ca != cb) return false;
    ++a;
    ++b;
  }
  return *a == '\0' && *b == '\0';
}

bool nextToken(const char*& p, char* out, size_t outSize) {
  while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') ++p;
  if (*p == '\0') {
    out[0] = '\0';
    return false;
  }
  size_t i = 0;
  while (*p && *p != ' ' && *p != '\t' && *p != '\r' && *p != '\n') {
    if (i + 1 < outSize) {
      out[i++] = *p;
    }
    ++p;
  }
  out[i] = '\0';
  return true;
}

bool parseHexUint16(const char* str, uint16_t& out) {
  if (str == nullptr || *str == '\0') return false;
  if (str[0] == '0' && (str[1] == 'x' || str[1] == 'X')) {
    str += 2;
  }
  if (*str == '\0') return false;

  char* endPtr = nullptr;
  unsigned long parsed = strtoul(str, &endPtr, 16);
  if (endPtr == str || *endPtr != '\0' || parsed > 0xFFFFUL) {
    return false;
  }
  out = (uint16_t)parsed;
  return true;
}

bool parseHexByte(const char* str, uint8_t& out) {
  uint16_t tmp = 0;
  if (!parseHexUint16(str, tmp) || tmp > 0xFF) return false;
  out = (uint8_t)tmp;
  return true;
}

void readAndPrintVcp(uint8_t vcpCode) {
  uint16_t cur = 0;
  uint16_t maxVal = 0;
  if (getVcp(vcpCode, cur, &maxVal)) {
    Serial.print(F("VCP "));
    printHexByte(vcpCode);
    Serial.print(F(" = "));
    printHex16(cur);
    Serial.print(F(" (dec "));
    Serial.print(cur);
    Serial.print(F(", max "));
    printHex16(maxVal);
    Serial.print(F(" / "));
    Serial.print(maxVal);
    Serial.println(F(")"));
  }
}

void writeAndPrintVcp(uint8_t vcpCode, uint16_t value) {
  Serial.print(F("Setting VCP "));
  printHexByte(vcpCode);
  Serial.print(F(" -> "));
  printHex16(value);
  Serial.println();
  setVcp(vcpCode, value);
}

// Queries VCP 0xE2 first (low byte is 0x00 when off, e.g. 0x3900 / 0x3910)
// and falls back to local state if the read fails.
void togglePip() {
  uint16_t cur = 0;
  if (getVcp(VCP_SAMSUNG_PBP, cur)) {
    pipEnabled = ((cur & 0xFF) != VAL_PBP_OFF);
  }
  pipEnabled = !pipEnabled;
  const uint16_t target = pipEnabled ? VAL_PIP_ON : VAL_PBP_OFF;
  Serial.print(F("PIP -> "));
  Serial.println(pipEnabled ? F("ON (0x10)") : F("OFF (0x00)"));
  setVcp(VCP_SAMSUNG_PBP, target);
}

void handleSerialCommand() {
  if (!Serial.available()) return;

  String line = Serial.readStringUntil('\n');
  line.trim();
  if (line.length() == 0) return;

  const char* p = line.c_str();
  char tok1[16];
  char tok2[16];
  char tok3[16];
  char extra[8];

  if (!nextToken(p, tok1, sizeof(tok1))) return;
  const bool has2 = nextToken(p, tok2, sizeof(tok2));
  const bool has3 = has2 ? nextToken(p, tok3, sizeof(tok3)) : false;
  const bool hasExtra = has3 ? nextToken(p, extra, sizeof(extra)) : false;

  if (eqIgnoreCase(tok1, "r") && !has2) {
    readAndPrintVcp(VCP_INPUT_SOURCE);
  } else if (eqIgnoreCase(tok1, "p") && !has2) {
    readAndPrintVcp(VCP_SAMSUNG_PBP);
  } else if (eqIgnoreCase(tok1, "pip") && !has2) {
    togglePip();
  } else if (eqIgnoreCase(tok1, "scan") && !has2) {
    Serial.println(F("Scanning HDMI DDC bus..."));
    printBusStatus();
  } else if ((eqIgnoreCase(tok1, "help") || eqIgnoreCase(tok1, "?")) && !has2) {
    printHelp();
  } else if (eqIgnoreCase(tok1, "get")) {
    uint8_t vcp = 0;
    if (!has2 || has3 || !parseHexByte(tok2, vcp)) {
      Serial.println(F("Usage: get <vcp_hex>  (example: get 10)"));
      return;
    }
    readAndPrintVcp(vcp);
  } else if (eqIgnoreCase(tok1, "set")) {
    uint8_t vcp = 0;
    uint16_t val = 0;
    if (!has2 || !has3 || hasExtra || !parseHexByte(tok2, vcp) || !parseHexUint16(tok3, val)) {
      Serial.println(F("Usage: set <vcp_hex> <val_hex>  (example: set E3 0110)"));
      return;
    }
    writeAndPrintVcp(vcp, val);
  } else if (eqIgnoreCase(tok1, "pbp")) {
    uint16_t val = 0;
    if (!has2 || has3 || !parseHexUint16(tok2, val)) {
      Serial.println(F("Usage: pbp <val_hex>  (example: pbp 03)"));
      return;
    }
    writeAndPrintVcp(VCP_SAMSUNG_PBP, val);
  } else if (!has2) {
    uint16_t val = 0;
    if (!parseHexUint16(tok1, val)) {
      Serial.println(F("Unknown command. Type 'help' for usage."));
      return;
    }
    writeAndPrintVcp(VCP_INPUT_SOURCE, val);
  } else {
    Serial.println(F("Unknown command. Type 'help' for usage."));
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
  printHelp();
}

void loop() {
  const uint32_t now = millis();

  // Check physical push buttons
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
        if (t.isPipToggle) {
          Serial.print(F("Trigger [D"));
          Serial.print(t.pin);
          Serial.print(F("] -> "));
          togglePip();
        } else {
          Serial.print(F("Trigger [D"));
          Serial.print(t.pin);
          Serial.print(F("] -> "));
          Serial.print(t.label);
          Serial.print(F(" (VCP "));
          printHexByte(t.vcpCode);
          Serial.print(F(" = "));
          printHex16(t.value);
          Serial.println(F(")"));
          setVcp(t.vcpCode, t.value);
        }
      }
    }
  }

  // Handle interactive Serial Monitor commands
  handleSerialCommand();
}
