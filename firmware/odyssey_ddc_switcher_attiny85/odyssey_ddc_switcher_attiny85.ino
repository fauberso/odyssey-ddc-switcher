/*
 * Samsung Odyssey G95C / Neo G95NC Hardware Input Switcher (Digispark ATtiny85)
 *
 * Uses a Digispark ATtiny85 Rev 3 board + HDMI breakout board plugged into a
 * spare HDMI port to switch monitor inputs, toggle PIP, and probe VCP registers
 * via VESA DDC/CI (I2C @ 0x37). Uses direct Port B register access and a tiny
 * SerialUSB.write()-only command handler so the sketch fits comfortably inside
 * the ATtiny85's ~6 KB usable flash alongside DigiCDC.
 *
 * Two modes (controlled by ENABLE_DIGICDC below):
 *
 *   ENABLE_DIGICDC = 1 (default):
 *     - Virtual USB serial via <DigiCDC.h> (SerialUSB) over P3 (D-) and P4 (D+).
 *     - Commands: r, p, pip, scan, get <vcp>, set <vcp> <val>, pbp <hex>, <hex>, ?
 *     - P1 acts as a single push button cycling DisplayPort <-> HDMI 1.
 *     - Do not press buttons wired to P3/P4 while USB serial is active.
 *
 *   ENABLE_DIGICDC = 0 (standalone 3-button mode):
 *     - Drops the USB serial stack (~3.5 KB flash saved) and frees P3/P4:
 *         P1 -> Button 1 to +5V (DisplayPort, active-HIGH + 10k pull-down R3)
 *         P3 -> Button 2 to GND (HDMI 1, active-LOW, internal pull-up)
 *         P4 -> Button 3 to GND (Toggle PIP on/off, active-LOW, internal pull-up)
 *
 * License: MIT
 */

#include <Arduino.h>

#ifdef __AVR__
#include <avr/pgmspace.h>
#else
#define PSTR(s) (s)
#define pgm_read_byte(p) (*(const uint8_t*)(p))
#endif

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

// Port B bit positions on ATtiny85 (Digispark P0..P4)
static const uint8_t BIT_SDA   = 0; // P0 (PB0)
static const uint8_t BIT_BTN1  = 1; // P1 (PB1, active-HIGH due to onboard LED)
static const uint8_t BIT_SCL   = 2; // P2 (PB2)
static const uint8_t BIT_BTN2  = 3; // P3 (PB3, USB D- when DigiCDC enabled)
static const uint8_t BIT_BTN3  = 4; // P4 (PB4, USB D+ when DigiCDC enabled)

// DDC/CI constants
static const uint8_t I2C_ADDR_EDID    = 0x50;
static const uint8_t I2C_ADDR_DDC_CI  = 0x37; // write 0x6E, read 0x6F
static const uint8_t VCP_INPUT_SOURCE = 0x60;
static const uint8_t VCP_SAMSUNG_PBP  = 0xE2;

// Timing constants
static const uint8_t  I2C_HALF_DELAY_US = 12; // ~40 kHz
static const uint16_t DEBOUNCE_MS       = 60;
static const uint8_t  MAX_TX_ATTEMPTS   = 2;

static bool pipEnabled = false;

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

// Open-drain software I2C master using atomic single-bit Port B ops (SBI/CBI)
// so V-USB interrupts on PB3/PB4 are never raced.

inline void sdaLow()     { DDRB |=  (uint8_t)(1 << BIT_SDA); }
inline void sdaRelease() { DDRB &= (uint8_t)~(1 << BIT_SDA); }
inline void sclLow()     { DDRB |=  (uint8_t)(1 << BIT_SCL); }

inline void sclRelease() {
  DDRB &= (uint8_t)~(1 << BIT_SCL);
  // Short clock-stretch wait (~500 us max) so a disconnected/floating SCL pin
  // never stalls V-USB past its 10 ms service window.
  uint8_t timeout = 100;
  while ((PINB & (1 << BIT_SCL)) == 0 && --timeout > 0) {
    delayMicroseconds(5);
  }
}

void i2cInit() {
  // Keep PORTB output latch low on PB0/PB2 so toggling DDRB acts as open-drain
  PORTB &= (uint8_t)~(1 << BIT_SDA);
  PORTB &= (uint8_t)~(1 << BIT_SCL);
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
    if (data & mask) sdaRelease();
    else sdaLow();
    delayMicroseconds(I2C_HALF_DELAY_US);
    sclRelease();
    delayMicroseconds(I2C_HALF_DELAY_US);
    sclLow();
  }
  sdaRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  sclRelease();
  delayMicroseconds(I2C_HALF_DELAY_US);
  const bool ack = ((PINB & (1 << BIT_SDA)) == 0);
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
    if ((PINB & (1 << BIT_SDA)) != 0) data |= 1;
    sclLow();
  }
  if (sendAck) sdaLow();
  else sdaRelease();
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

bool sendBytes(const uint8_t* buf, uint8_t len) {
  i2cStart();
  bool ok = true;
  for (uint8_t i = 0; i < len; ++i) {
    if (!i2cWriteByte(buf[i])) {
      ok = false;
      break;
    }
  }
  i2cStop();
  return ok;
}

// VESA DDC/CI "Set VCP Feature" (Command 0x03)
bool setVcp(uint8_t vcpCode, uint16_t value) {
  const uint8_t destWrite = (uint8_t)(I2C_ADDR_DDC_CI << 1); // 0x6E
  const uint8_t valHi = (uint8_t)(value >> 8);
  const uint8_t valLo = (uint8_t)(value & 0xFF);
  const uint8_t pkt[8] = {
    destWrite, 0x51, 0x84, 0x03, vcpCode, valHi, valLo,
    (uint8_t)(destWrite ^ 0x51 ^ 0x84 ^ 0x03 ^ vcpCode ^ valHi ^ valLo)
  };

  for (uint8_t attempt = 0; attempt < MAX_TX_ATTEMPTS; ++attempt) {
    const bool ok = sendBytes(pkt, sizeof(pkt));
    waitMs(60);
    if (ok) return true;
  }
  return false;
}

// VESA DDC/CI "Get VCP Feature" (Command 0x01)
bool getVcp(uint8_t vcpCode, uint16_t& currentVal, uint16_t* maxVal) {
  const uint8_t destWrite = (uint8_t)(I2C_ADDR_DDC_CI << 1); // 0x6E
  const uint8_t req[6] = {
    destWrite, 0x51, 0x82, 0x01, vcpCode,
    (uint8_t)(destWrite ^ 0x51 ^ 0x82 ^ 0x01 ^ vcpCode)
  };
  if (!sendBytes(req, sizeof(req))) return false;

  waitMs(50);

  uint8_t buf[11];
  i2cStart();
  if (!i2cWriteByte((uint8_t)(destWrite | 0x01))) {
    i2cStop();
    return false;
  }
  for (uint8_t i = 0; i < 11; ++i) {
    buf[i] = i2cReadByte(i < 10);
  }
  i2cStop();

  uint8_t rchk = 0x50;
  for (uint8_t i = 0; i < 10; ++i) rchk ^= buf[i];
  if (rchk != buf[10] || buf[2] != 0x02 || buf[3] != 0x00) return false;

  if (maxVal != NULL) *maxVal = ((uint16_t)buf[6] << 8) | buf[7];
  currentVal = ((uint16_t)buf[8] << 8) | buf[9];
  return true;
}

bool togglePip() {
  uint16_t cur = 0;
  if (getVcp(VCP_SAMSUNG_PBP, cur, NULL)) {
    pipEnabled = ((cur & 0xFF) != VAL_PBP_OFF);
  }
  pipEnabled = !pipEnabled;
  return setVcp(VCP_SAMSUNG_PBP, pipEnabled ? VAL_PIP_ON : VAL_PBP_OFF);
}

#if ENABLE_DIGICDC

// Ultra-compact SerialUSB.write()-only I/O (avoids linking Arduino Print/32-bit div)

void putPgm(const char* p) {
  uint8_t c;
  while ((c = pgm_read_byte(p++)) != 0) {
    SerialUSB.write(c);
  }
}

void putHexNib(uint8_t n) {
  n &= 0x0F;
  SerialUSB.write((uint8_t)(n < 10 ? ('0' + n) : ('A' + n - 10)));
}

void putHex8(uint8_t v) {
  putHexNib((uint8_t)(v >> 4));
  putHexNib(v);
}

void putHex16(uint16_t v) {
  if (v > 0xFF) putHex8((uint8_t)(v >> 8));
  putHex8((uint8_t)(v & 0xFF));
}

void putOk(bool ok) {
  putPgm(ok ? PSTR(" OK\n") : PSTR(" NO\n"));
}

void printBusStatus() {
  putPgm(PSTR("50:"));
  putOk(pingI2C(I2C_ADDR_EDID));
  putPgm(PSTR("37:"));
  putOk(pingI2C(I2C_ADDR_DDC_CI));
}

bool atEnd(const char* p) {
  while (*p == ' ' || *p == '\t') ++p;
  return *p == '\0';
}

// Parses 1..4 lowercase hex digits (optional 0x prefix) and advances p
bool parseNextHex(const char*& p, uint16_t& out) {
  while (*p == ' ' || *p == '\t') ++p;
  if (*p == '\0') return false;
  if (p[0] == '0' && p[1] == 'x') p += 2;
  uint16_t acc = 0;
  uint8_t digits = 0;
  while (*p && *p != ' ' && *p != '\t') {
    const char c = *p++;
    uint8_t nib;
    if (c >= '0' && c <= '9') nib = (uint8_t)(c - '0');
    else if (c >= 'a' && c <= 'f') nib = (uint8_t)(c - 'a' + 10);
    else return false;
    if (++digits > 4) return false;
    acc = (uint16_t)((acc << 4) | nib);
  }
  if (digits == 0) return false;
  out = acc;
  return true;
}

void skipWord(const char*& p) {
  while (*p && *p != ' ' && *p != '\t') ++p;
}

void readAndPrintVcp(uint8_t vcpCode) {
  uint16_t cur = 0;
  uint16_t maxVal = 0;
  putHex8(vcpCode);
  if (getVcp(vcpCode, cur, &maxVal)) {
    SerialUSB.write('=');
    putHex16(cur);
    SerialUSB.write('/');
    putHex16(maxVal);
    SerialUSB.write('\n');
  } else {
    putPgm(PSTR(" ERR\n"));
  }
}

void writeAndPrintVcp(uint8_t vcpCode, uint16_t value) {
  putHex8(vcpCode);
  SerialUSB.write('>');
  putHex16(value);
  putOk(setVcp(vcpCode, value));
}

void processSerialLine(const char* p) {
  while (*p == ' ' || *p == '\t') ++p;
  if (*p == '\0') return;

  if (p[0] == 'r' && atEnd(p + 1)) {
    readAndPrintVcp(VCP_INPUT_SOURCE);
  } else if (p[0] == 'p' && atEnd(p + 1)) {
    readAndPrintVcp(VCP_SAMSUNG_PBP);
  } else if (p[0] == 'p' && p[1] == 'i' && p[2] == 'p' && atEnd(p + 3)) {
    const bool ok = togglePip();
    putPgm(pipEnabled ? PSTR("PIP 1") : PSTR("PIP 0"));
    putOk(ok);
  } else if (p[0] == 's' && p[1] == 'c' && p[2] == 'a' && p[3] == 'n' && atEnd(p + 4)) {
    printBusStatus();
  } else if ((p[0] == '?' && atEnd(p + 1)) ||
             (p[0] == 'h' && p[1] == 'e' && p[2] == 'l' && p[3] == 'p' && atEnd(p + 4))) {
    putPgm(PSTR("r|p|pip|scan|get|set|pbp|<hex>\n"));
  } else if (p[0] == 'g' && (p[1] == ' ' || (p[1] == 'e' && p[2] == 't' && p[3] == ' '))) {
    uint16_t vcp = 0;
    skipWord(p);
    if (parseNextHex(p, vcp) && vcp <= 0xFF && atEnd(p)) {
      readAndPrintVcp((uint8_t)vcp);
    } else {
      putPgm(PSTR("?\n"));
    }
  } else if ((p[0] == 'w' && p[1] == ' ') ||
             (p[0] == 's' && p[1] == 'e' && p[2] == 't' && p[3] == ' ')) {
    uint16_t vcp = 0;
    uint16_t val = 0;
    skipWord(p);
    if (parseNextHex(p, vcp) && vcp <= 0xFF && parseNextHex(p, val) && atEnd(p)) {
      writeAndPrintVcp((uint8_t)vcp, val);
    } else {
      putPgm(PSTR("?\n"));
    }
  } else if (p[0] == 'p' && p[1] == 'b' && p[2] == 'p' && p[3] == ' ') {
    uint16_t val = 0;
    skipWord(p);
    if (parseNextHex(p, val) && atEnd(p)) {
      writeAndPrintVcp(VCP_SAMSUNG_PBP, val);
    } else {
      putPgm(PSTR("?\n"));
    }
  } else {
    uint16_t val = 0;
    if (parseNextHex(p, val) && atEnd(p)) {
      writeAndPrintVcp(VCP_INPUT_SOURCE, val);
    } else {
      putPgm(PSTR("?\n"));
    }
  }
}

void pollSerialUSB() {
  static char rxBuf[20];
  static uint8_t rxLen = 0;

  while (SerialUSB.available()) {
    char c = (char)SerialUSB.read();
    if (c == '\r' || c == '\n') {
      if (rxLen > 0) {
        rxBuf[rxLen] = '\0';
        rxLen = 0;
        processSerialLine(rxBuf);
      }
    } else if (rxLen < (uint8_t)(sizeof(rxBuf) - 1)) {
      if (c >= 'A' && c <= 'Z') c = (char)(c + ('a' - 'A'));
      rxBuf[rxLen++] = c;
    }
  }
  SerialUSB.refresh();
}

// In DigiCDC mode, P1 cycles strictly between DisplayPort and HDMI 1
static const uint16_t CYCLE_INPUTS[2] = { VAL_DP, VAL_HDMI1 };
static uint8_t cycleIndex = 0;
static bool p1LastReading = false;
static bool p1StableState = false;
static uint16_t p1LastChangeMs = 0;

#else

struct SourceTrigger {
  uint8_t bit;
  bool activeLow;
  uint8_t vcpCode;
  uint16_t value;
  bool isPipToggle;
  bool lastReading;
  bool stableState;
  uint16_t lastChangeMs;
};

SourceTrigger triggers[3] = {
  { BIT_BTN1, false, VCP_INPUT_SOURCE, VAL_DP,     false, false, false, 0 },
  { BIT_BTN2, true,  VCP_INPUT_SOURCE, VAL_HDMI1,  false, true,  true,  0 },
  { BIT_BTN3, true,  VCP_SAMSUNG_PBP,  VAL_PIP_ON, true,  true,  true,  0 },
};

#endif

void setup() {
  i2cInit();

  // P1 input without internal pull-up (external 10k pull-down R3, active-HIGH)
  DDRB  &= (uint8_t)~(1 << BIT_BTN1);
  PORTB &= (uint8_t)~(1 << BIT_BTN1);

#if ENABLE_DIGICDC
  SerialUSB.begin();
  // Do not run I2C bus scans or write before the host finishes USB enumeration.
  // Open the serial port after ~6 seconds and type 'scan' or '?'.
#else
  // P3 and P4 inputs with internal pull-up (active-LOW buttons to GND)
  DDRB  &= (uint8_t)~(1 << BIT_BTN2);
  PORTB |=  (uint8_t)(1 << BIT_BTN2);
  DDRB  &= (uint8_t)~(1 << BIT_BTN3);
  PORTB |=  (uint8_t)(1 << BIT_BTN3);
  waitMs(200);
#endif
}

void loop() {
  const uint16_t now = (uint16_t)millis();

#if ENABLE_DIGICDC
  const bool reading = ((PINB & (1 << BIT_BTN1)) != 0);
  if (reading != p1LastReading) {
    p1LastChangeMs = now;
    p1LastReading = reading;
  }
  if ((uint16_t)(now - p1LastChangeMs) >= DEBOUNCE_MS && reading != p1StableState) {
    p1StableState = reading;
    if (p1StableState) {
      writeAndPrintVcp(VCP_INPUT_SOURCE, CYCLE_INPUTS[cycleIndex]);
      cycleIndex ^= 1;
    }
  }
  pollSerialUSB();
#else
  for (uint8_t i = 0; i < 3; ++i) {
    SourceTrigger& t = triggers[i];
    const bool reading = ((PINB & (1 << t.bit)) != 0);
    if (reading != t.lastReading) {
      t.lastChangeMs = now;
      t.lastReading = reading;
    }
    if ((uint16_t)(now - t.lastChangeMs) >= DEBOUNCE_MS && reading != t.stableState) {
      t.stableState = reading;
      const bool pressed = t.activeLow ? !t.stableState : t.stableState;
      if (pressed) {
        if (t.isPipToggle) togglePip();
        else setVcp(t.vcpCode, t.value);
      }
    }
  }
#endif
}
