# Samsung Odyssey G95C / Neo G95NC — Hardware Input Switcher

A simple, zero-dependency Arduino Nano hardware switcher that changes video inputs (DisplayPort, HDMI 1, HDMI 2, HDMI 3) and Picture-by-Picture (PBP) modes on a **Samsung Odyssey G95C (49")** or **Odyssey Neo G95NC (57")** monitor using **VESA DDC/CI over a spare HDMI port**—no host PC software required.

> **Why DDC/CI instead of HDMI-CEC?**  
> Unlike Samsung smart TVs (or the Tizen-powered OLED G95SC), the Odyssey **G95C** and **Neo G95NC** do not support HDMI-CEC / Anynet+ (HDMI Pin 13). However, they do support **DDC/CI over I²C** (HDMI Pins 15 & 16)—and they continue listening on a spare HDMI port even while displaying DisplayPort or another active input.

---

## Wiring Visualization (Arduino Nano)

![Arduino Nano DDC/CI Breadboard Wiring](docs/wiring_breadboard.png)

*(Vector source: [`docs/wiring_breadboard.svg`](docs/wiring_breadboard.svg), generated reproducibly by [`docs/generate_diagram.py`](docs/generate_diagram.py).)*

---

## Bill of Materials

* **1× Arduino Nano v3** (5V, ATmega328P)
* **1× HDMI Type-A Breakout Board** + standard HDMI cable (plugged into a spare HDMI port on the monitor)
* **2× 4.7 kΩ Resistors** (Yellow–Violet–Red–Gold; 2.2 kΩ–4.7 kΩ also works) for I²C pull-ups
* **3× Momentary Push Buttons** *(optional—see [Using Exposed Wires](#using-exposed-wires-no-buttons) below)*
* **1× Half-Size Breadboard** & jumper wires

---

## Pin Connections

### Arduino Nano ↔ HDMI Breakout Board

HDMI's DDC I²C bus is natively **5V**, so a 5V Arduino Nano connects directly without a level shifter:

| Arduino Nano | HDMI Breakout Pin | Signal | Notes |
| :--- | :--- | :--- | :--- |
| **`A5`** (`SCL`) | **Pin 15** | DDC SCL | Pull up to `5V` via **4.7 kΩ** (`R2`) |
| **`A4`** (`SDA`) | **Pin 16** | DDC SDA | Pull up to `5V` via **4.7 kΩ** (`R1`) |
| **`GND`** | **Pin 17** | DDC/CEC GND | Common ground with buttons |
| **`5V`** | **Pin 18** | +5V Power | Powers the monitor's DDC interface (<50 mA). **Only connect on a spare/dedicated HDMI port**—skip Pin 18 if tapping inline with an already-connected PC/console cable. |

> **Using a 3.3V board (ESP32, RP2040, Arduino Zero)?** Insert a bidirectional 3.3V↔5V I²C level shifter on `SDA`/`SCL`, and supply `5V` (e.g., from USB `VBUS`) to HDMI Pin 18.

### Input Triggers (Buttons or Exposed Wires)

| Arduino Nano | Trigger Target | Default VCP `0x60` Value |
| :--- | :--- | :--- |
| **`D4`** → `GND` | DisplayPort | `0x0F` |
| **`D5`** → `GND` | HDMI 1 | `0x05` *(or `0x11` on some firmware)* |
| **`D6`** → `GND` | HDMI 2 | `0x06` *(or `0x12` on some firmware)* |

### Using Exposed Wires (No Buttons)

Because `D4`, `D5`, and `D6` use `INPUT_PULLUP` (~30 kΩ internal pull-up), you can skip push buttons entirely:

1. Plug one loose jumper wire into **`GND`**.
2. Briefly tap its exposed end against `D4`, `D5`, or `D6` (draws only ~0.15 mA).
3. Keep the loose `GND` wire away from the `5V` pin and HDMI Pin 18 to avoid shorting power.
4. If bare-wire chatter causes double triggers, increase `DEBOUNCE_MS` in the sketch from `60` to `150`–`200`.

---

## Setup & Uploading

1. Open [`firmware/odyssey_ddc_switcher/odyssey_ddc_switcher.ino`](firmware/odyssey_ddc_switcher/odyssey_ddc_switcher.ino) in the **Arduino IDE**.
2. Select:
   * **Board:** `Arduino Nano`
   * **Processor:** `ATmega328P` *(try `ATmega328P (Old Bootloader)` if uploading to a clone fails)*
3. Upload the sketch and open **Serial Monitor** at **`115200` baud**.
4. Confirm both I²C targets respond on boot:
   ```text
   === Samsung Odyssey DDC/CI Input Switcher ===
     EDID   (0x50): OK
     DDC/CI (0x37): OK
   ```

### Discovering Your Exact Firmware Input Codes

Samsung's Odyssey firmware versions differ slightly on which hex values map to HDMI 1/2/3. Use the built-in Serial Monitor commands to verify yours before finalizing the sketch:

| Serial Command | Action |
| :--- | :--- |
| `r` | Read the currently active input's `VCP 0x60` hex code |
| `p` | Read the current Samsung PBP layout (`VCP 0xE2`) hex code |
| `scan` | Re-check I²C connectivity to `0x50` (EDID) and `0x37` (DDC/CI) |
| `<hex>` (e.g. `0F`, `05`, `11`) | Immediately switch input (`VCP 0x60`) to `<hex>` |
| `pbp <hex>` (e.g. `pbp 00`, `pbp 03`) | Switch Samsung PBP layout (`VCP 0xE2`) |

1. Manually switch inputs on the monitor using its joystick and type **`r`** after each switch.
2. Update the `triggers[]` table in [`odyssey_ddc_switcher.ino`](firmware/odyssey_ddc_switcher/odyssey_ddc_switcher.ino) with the hex codes your monitor reported, then re-upload.

---

## Reference VCP Codes (Odyssey G95C / Neo G95NC)

### Input Source (`VCP 0x60`)

| Input | Typical Hex Value(s) |
| :--- | :--- |
| DisplayPort | `0x0F` |
| HDMI 1 | `0x05` or `0x11` |
| HDMI 2 | `0x06` or `0x12` |
| HDMI 3 *(57" G95NC)* | `0x01` or `0x13` |

### Picture-by-Picture Layout (`VCP 0xE2`, Samsung Vendor Code)

| Mode | Hex Value |
| :--- | :--- |
| Single Source (PBP Off) | `0x00` |
| 2-Way PBP (50 / 50) | `0x03` |
| 2-Way PBP (21:9 + 11:9) | `0x04` |
| 3-Way PBP *(57" G95NC)* | `0x07` / `0x08` / `0x09` |
| Picture-in-Picture (PIP) | `0x10` |

---

## Troubleshooting

* **`EDID (0x50): NOT FOUND`**: Check `A4` (SDA) ↔ Pin 16, `A5` (SCL) ↔ Pin 15, `GND` ↔ Pin 17, `5V` ↔ Pin 18, and verify both 4.7 kΩ pull-up resistors are connected to `5V`.
* **`EDID (0x50): OK` but `DDC/CI (0x37): NOT FOUND`**: Wake the monitor from deep standby (DDC/CI sleeps when the panel is powered off), or try plugging the breakout into a different HDMI port on the monitor.
* **Swapped SDA/SCL?** If neither `0x50` nor `0x37` appears, double-check you didn't swap Pin 15 (`SCL` → `A5`) and Pin 16 (`SDA` → `A4`).
* **Upload fails on Arduino Nano clone:** Switch **Tools → Processor** to **`ATmega328P (Old Bootloader)`** in the Arduino IDE.

---

## Repository Structure

```text
odyssey-ddc-switcher/
├── firmware/
│   └── odyssey_ddc_switcher/
│       └── odyssey_ddc_switcher.ino   # Arduino Nano DDC/CI sketch
├── docs/
│   ├── wiring_breadboard.png          # High-res breadboard diagram (for README)
│   ├── wiring_breadboard.svg          # Editable vector breadboard diagram
│   └── generate_diagram.py            # Script to regenerate the SVG diagram
├── LICENSE                            # MIT License
└── README.md
```

## License

[MIT](LICENSE)
