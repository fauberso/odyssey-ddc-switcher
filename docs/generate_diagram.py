#!/usr/bin/env python3
"""
Generates a Fritzing-style breadboard wiring diagram (SVG) for the
Samsung Odyssey G95C / Neo G95NC DDC/CI Input Switcher using an Arduino Nano.

Usage:
    python3 docs/generate_diagram.py
    inkscape docs/wiring_breadboard.svg --export-type=png --export-dpi=180 \
        --export-filename=docs/wiring_breadboard.png
"""

from pathlib import Path
from xml.sax.saxutils import escape

# Canvas dimensions
W, H = 1320, 830

# Breadboard geometry (half-size 30-column breadboard, 1 pitch = 0.1" = 24 px)
P = 24
BB_X = 96
BB_Y = 104
COLS = 30
COL1_X = BB_X + 42

# Vertical layout of breadboard rows
Y_TOP_GND = BB_Y + 24
Y_TOP_VCC = Y_TOP_GND + P
Y_A = Y_TOP_VCC + 36
ROW_Y = {
    "a": Y_A + 0 * P,
    "b": Y_A + 1 * P,
    "c": Y_A + 2 * P,  # Arduino Nano TOP header row (D12..TX1)
    "d": Y_A + 3 * P,
    "e": Y_A + 4 * P,  # Tactile button TOP legs
    "f": Y_A + 7 * P,  # Tactile button BOTTOM legs (0.3" ravine = 3*P)
    "g": Y_A + 8 * P,  # Arduino Nano BOTTOM header row (D13..VIN, 0.6" = 6*P from row c)
    "h": Y_A + 9 * P,
    "i": Y_A + 10 * P,
    "j": Y_A + 11 * P,
}
Y_BOT_VCC = ROW_Y["j"] + 50  # Generous margin so 4.7k resistors sit cleanly in the gap
Y_BOT_GND = Y_BOT_VCC + P
BB_W = 42 * 2 + (COLS - 1) * P
BB_H = (Y_BOT_GND + 24) - BB_Y

# Standard half-size breadboard power rail hole columns (5 groups of 5 holes)
RAIL_COLS = [
    2, 3, 4, 5, 6,
    8, 9, 10, 11, 12,
    14, 15, 16, 17, 18,
    20, 21, 22, 23, 24,
    26, 27, 28, 29, 30,
]

# Arduino Nano v3 exact pinout (USB on LEFT, ICSP on RIGHT, cols 3..17)
NANO_COL_START = 3
NANO_TOP_PINS = [
    "D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5",
    "D4", "D3", "D2", "GND", "RST", "RX0", "TX1",
]
NANO_BOT_PINS = [
    "D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4",
    "A5", "A6", "A7", "5V", "RST", "GND", "VIN",
]

# HDMI Breakout board geometry (below breadboard)
HDMI_X = 132
HDMI_Y = 636
HDMI_PIN_PITCH = 22
HDMI_PIN1_X = HDMI_X + 60
HDMI_PIN_Y = HDMI_Y + 28
HDMI_W = 60 + 18 * HDMI_PIN_PITCH + 26
HDMI_H = 124


def cx(col: float) -> float:
    return COL1_X + (col - 1) * P


def hdmi_pin_x(pin_num: int) -> float:
    return HDMI_PIN1_X + (pin_num - 1) * HDMI_PIN_PITCH


def wire_path(points: list[tuple[float, float]], color: str, width: float = 4.6,
              radius: float = 10.0, halo: bool = True) -> str:
    """Draws a Fritzing-style insulated jumper wire with rounded corners, shadow & sheen."""
    assert len(points) >= 2
    d_parts = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
    for i in range(1, len(points) - 1):
        p0, p1, p2 = points[i - 1], points[i], points[i + 1]
        v1x, v1y = p0[0] - p1[0], p0[1] - p1[1]
        v2x, v2y = p2[0] - p1[0], p2[1] - p1[1]
        len1 = (v1x ** 2 + v1y ** 2) ** 0.5
        len2 = (v2x ** 2 + v2y ** 2) ** 0.5
        r = min(radius, len1 / 2.0, len2 / 2.0)
        if r > 0.5:
            ax = p1[0] + v1x / len1 * r
            ay = p1[1] + v1y / len1 * r
            bx = p1[0] + v2x / len2 * r
            by = p1[1] + v2y / len2 * r
            d_parts.append(f"L {ax:.1f} {ay:.1f}")
            d_parts.append(f"Q {p1[0]:.1f} {p1[1]:.1f} {bx:.1f} {by:.1f}")
        else:
            d_parts.append(f"L {p1[0]:.1f} {p1[1]:.1f}")
    d_parts.append(f"L {points[-1][0]:.1f} {points[-1][1]:.1f}")
    d = " ".join(d_parts)

    out = []
    # Subtle drop shadow
    out.append(
        f'<path d="{d}" fill="none" stroke="#0F172A" stroke-opacity="0.20" '
        f'stroke-width="{width + 1.4:.1f}" stroke-linecap="round" stroke-linejoin="round" '
        f'transform="translate(1.5,2.2)"/>'
    )
    if halo:
        out.append(
            f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-opacity="0.78" '
            f'stroke-width="{width + 2.4:.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    # Main colored insulation
    out.append(
        f'<path d="{d}" fill="none" stroke="{color}" '
        f'stroke-width="{width:.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
    )
    # Subtle top highlight for 3D cable look
    out.append(
        f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-opacity="0.30" '
        f'stroke-width="{max(1.2, width * 0.28):.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
    )
    # Endpoint pin ferrules
    for px, py in (points[0], points[-1]):
        out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="#1E293B" stroke="{color}" stroke-width="1.6"/>')
    return "\n".join(out)


def draw_breadboard() -> str:
    g = ['<g id="breadboard">']
    # Outer plastic body
    g.append(
        f'<rect x="{BB_X}" y="{BB_Y}" width="{BB_W}" height="{BB_H}" rx="10" '
        f'fill="#F6F5EE" stroke="#C8C4B4" stroke-width="2" filter="url(#shadow)"/>'
    )
    # Top & bottom rail separator grooves
    g.append(f'<line x1="{BB_X + 10}" y1="{Y_TOP_VCC + 16}" x2="{BB_X + BB_W - 10}" y2="{Y_TOP_VCC + 16}" stroke="#DCD8C8" stroke-width="1.5"/>')
    g.append(f'<line x1="{BB_X + 10}" y1="{Y_BOT_VCC - 18}" x2="{BB_X + BB_W - 10}" y2="{Y_BOT_VCC - 18}" stroke="#DCD8C8" stroke-width="1.5"/>')

    # Center DIP ravine
    ravine_y = (ROW_Y["e"] + ROW_Y["f"]) / 2.0 - 12
    g.append(
        f'<rect x="{BB_X + 10}" y="{ravine_y:.1f}" width="{BB_W - 20}" height="24" rx="3" '
        f'fill="#E7E4D8" stroke="#D2CEBF" stroke-width="1"/>'
    )

    # Power rail colored stripes
    rail_x1 = cx(1.5)
    rail_x2 = cx(30.5)
    g.append(f'<line x1="{rail_x1}" y1="{Y_TOP_GND - 11}" x2="{rail_x2}" y2="{Y_TOP_GND - 11}" stroke="#2563EB" stroke-width="2.2" opacity="0.85"/>')
    g.append(f'<line x1="{rail_x1}" y1="{Y_TOP_VCC + 11}" x2="{rail_x2}" y2="{Y_TOP_VCC + 11}" stroke="#DC2626" stroke-width="2.2" opacity="0.85"/>')
    g.append(f'<line x1="{rail_x1}" y1="{Y_BOT_VCC - 11}" x2="{rail_x2}" y2="{Y_BOT_VCC - 11}" stroke="#DC2626" stroke-width="2.2" opacity="0.85"/>')
    g.append(f'<line x1="{rail_x1}" y1="{Y_BOT_GND + 11}" x2="{rail_x2}" y2="{Y_BOT_GND + 11}" stroke="#2563EB" stroke-width="2.2" opacity="0.85"/>')

    # + and - symbols
    for x_sym in (BB_X + 18, BB_X + BB_W - 18):
        g.append(f'<text x="{x_sym}" y="{Y_TOP_GND + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#2563EB">−</text>')
        g.append(f'<text x="{x_sym}" y="{Y_TOP_VCC + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#DC2626">+</text>')
        g.append(f'<text x="{x_sym}" y="{Y_BOT_VCC + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#DC2626">+</text>')
        g.append(f'<text x="{x_sym}" y="{Y_BOT_GND + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#2563EB">−</text>')

    # Power rail holes
    for col in RAIL_COLS:
        x = cx(col)
        for y in (Y_TOP_GND, Y_TOP_VCC, Y_BOT_VCC, Y_BOT_GND):
            g.append(f'<rect x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" rx="1.2" fill="#3B3E42" stroke="#BDB9AA" stroke-width="0.9"/>')

    # Main breadboard holes (cols 1..30, rows a..j)
    for col in range(1, COLS + 1):
        x = cx(col)
        if col == 1 or col % 5 == 0:
            g.append(f'<text x="{x:.1f}" y="{ROW_Y["a"] - 10}" text-anchor="middle" font-size="9" font-weight="700" fill="#64748B">{col}</text>')
            g.append(f'<text x="{x:.1f}" y="{ROW_Y["j"] + 16}" text-anchor="middle" font-size="9" font-weight="700" fill="#64748B">{col}</text>')
        for y in ROW_Y.values():
            g.append(f'<rect x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" rx="1.2" fill="#3B3E42" stroke="#BDB9AA" stroke-width="0.9"/>')

    # Row labels a..j on left and right edges
    for label, y in ROW_Y.items():
        g.append(f'<text x="{BB_X + 18}" y="{y + 3.5:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="#64748B">{label}</text>')
        g.append(f'<text x="{BB_X + BB_W - 18}" y="{y + 3.5:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="#64748B">{label}</text>')

    g.append("</g>")
    return "\n".join(g)


def draw_arduino_nano() -> str:
    """Draws an authentic Fritzing-style Arduino Nano v3 straddling rows c and g, cols 3..17."""
    x1 = cx(NANO_COL_START) - 18
    x2 = cx(NANO_COL_START + 14) + 18
    y1 = ROW_Y["c"] - 14
    y2 = ROW_Y["g"] + 14
    w = x2 - x1
    h = y2 - y1
    mid_y = (y1 + y2) / 2.0

    g = ['<g id="arduino-nano">']
    # Main teal PCB
    g.append(
        f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" '
        f'fill="#007A82" stroke="#00555B" stroke-width="1.8" filter="url(#shadow)"/>'
    )
    # Subtle inner PCB highlight border
    g.append(
        f'<rect x="{x1 + 2.5:.1f}" y="{y1 + 2.5:.1f}" width="{w - 5:.1f}" height="{h - 5:.1f}" rx="2.5" '
        f'fill="none" stroke="#22B8C2" stroke-width="0.9" opacity="0.55"/>'
    )

    # Corner mounting holes
    for mx in (x1 + 7, x2 - 7):
        for my in (y1 + 7, y2 - 7):
            g.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="3.4" fill="#F6F5EE" stroke="#D4AF37" stroke-width="1.6"/>')

    # Mini-B USB connector overhanging left edge
    usb_w, usb_h = 56, 62
    usb_x = x1 - 14
    usb_y = mid_y - usb_h / 2.0
    g.append(
        f'<rect x="{usb_x:.1f}" y="{usb_y:.1f}" width="{usb_w}" height="{usb_h}" rx="3" '
        f'fill="url(#metalGrad)" stroke="#64748B" stroke-width="1.5"/>'
    )
    g.append(f'<rect x="{usb_x + 4:.1f}" y="{usb_y + 10:.1f}" width="10" height="{usb_h - 20}" rx="1" fill="#475569" opacity="0.45"/>')
    g.append(f'<rect x="{usb_x + 22:.1f}" y="{usb_y + 18:.1f}" width="24" height="26" rx="2" fill="#94A3B8" stroke="#64748B" stroke-width="1"/>')
    g.append(f'<text x="{usb_x + 34:.1f}" y="{mid_y + 3:.1f}" text-anchor="middle" font-size="8.5" font-weight="700" fill="#1E293B">USB</text>')

    # ATmega328P TQFP-32 rotated 45 deg
    ic_cx = x1 + 132
    ic_cy = mid_y
    ic_size = 42
    g.append(f'<g transform="translate({ic_cx:.1f},{ic_cy:.1f}) rotate(45)">')
    for k in range(-3, 4):
        off = k * 5.0
        g.append(f'<rect x="{off - 1.2:.1f}" y="{-ic_size / 2 - 5:.1f}" width="2.4" height="{ic_size + 10}" fill="#CBD5E1"/>')
        g.append(f'<rect x="{-ic_size / 2 - 5:.1f}" y="{off - 1.2:.1f}" width="{ic_size + 10}" height="2.4" fill="#CBD5E1"/>')
    g.append(f'<rect x="{-ic_size / 2:.1f}" y="{-ic_size / 2:.1f}" width="{ic_size}" height="{ic_size}" rx="2" fill="#1E293B" stroke="#0F172A" stroke-width="1.2"/>')
    g.append(f'<circle cx="{-ic_size / 2 + 7:.1f}" cy="{-ic_size / 2 + 7:.1f}" r="2.2" fill="#64748B"/>')
    g.append('<text x="0" y="2" text-anchor="middle" font-size="5.8" font-weight="600" fill="#94A3B8">ATMEGA328P</text>')
    g.append("</g>")

    # Silkscreen branding
    g.append(f'<text x="{ic_cx + 72:.1f}" y="{mid_y - 26:.1f}" text-anchor="middle" font-size="11.5" font-weight="800" fill="#FFFFFF" letter-spacing="0.6">ARDUINO</text>')
    g.append(f'<text x="{ic_cx + 72:.1f}" y="{mid_y - 13:.1f}" text-anchor="middle" font-size="9" font-weight="700" fill="#CCFBF1" letter-spacing="1.2">NANO v3.0</text>')

    # Tactile RESET button
    rst_x = ic_cx + 72
    rst_y = mid_y + 10
    g.append(f'<rect x="{rst_x - 13:.1f}" y="{rst_y - 10:.1f}" width="26" height="20" rx="2" fill="#E2E8F0" stroke="#64748B" stroke-width="1.2"/>')
    g.append(f'<circle cx="{rst_x:.1f}" cy="{rst_y:.1f}" r="6.2" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.2"/>')
    g.append(f'<text x="{rst_x:.1f}" y="{rst_y + 20:.1f}" text-anchor="middle" font-size="7.2" font-weight="700" fill="#CCFBF1">RESET</text>')

    # 4 SMD status LEDs (TX, RX, PWR, L)
    led_x = rst_x + 58
    leds = [("TX", -24, "#F59E0B"), ("RX", -8, "#F59E0B"), ("PWR", 8, "#22C55E"), ("L", 24, "#EF4444")]
    for lbl, dy, col in leds:
        ly = mid_y + dy
        g.append(f'<rect x="{led_x - 4:.1f}" y="{ly - 3:.1f}" width="8" height="6" rx="1" fill="#F8FAFC" stroke="#94A3B8" stroke-width="0.8"/>')
        g.append(f'<rect x="{led_x - 2:.1f}" y="{ly - 2:.1f}" width="4" height="4" rx="0.5" fill="{col}"/>')
        g.append(f'<text x="{led_x - 8:.1f}" y="{ly + 2.5:.1f}" text-anchor="end" font-size="6.5" font-weight="700" fill="#E0F2FE">{lbl}</text>')

    # ICSP 2x3 male header on the right edge
    icsp_x = x2 - 42
    icsp_y = mid_y - 24
    g.append(f'<rect x="{icsp_x:.1f}" y="{icsp_y:.1f}" width="32" height="48" rx="2" fill="#1E293B" stroke="#0F172A" stroke-width="1.2"/>')
    for r in range(3):
        for c in range(2):
            px = icsp_x + 9 + c * 14
            py = icsp_y + 10 + r * 14
            g.append(f'<rect x="{px - 2.6:.1f}" y="{py - 2.6:.1f}" width="5.2" height="5.2" fill="#FACC15" stroke="#A16207" stroke-width="0.8"/>')

    # Highlight used pins
    used_top = {"D4", "D5", "D6"}
    used_bot = {"A4", "A5", "5V", "GND"}

    # Draw 15 top pins (row c) and 15 bottom pins (row g)
    for idx in range(15):
        col = NANO_COL_START + idx
        px = cx(col)

        # Top row pin
        top_lbl = NANO_TOP_PINS[idx]
        py_top = ROW_Y["c"]
        ring_col = "#FDE047" if top_lbl in used_top else "#D4AF37"
        g.append(f'<circle cx="{px:.1f}" cy="{py_top:.1f}" r="5.6" fill="#0F172A" stroke="{ring_col}" stroke-width="2.2"/>')
        g.append(f'<circle cx="{px:.1f}" cy="{py_top:.1f}" r="2.2" fill="#E2E8F0"/>')
        txt_col = "#FEF08A" if top_lbl in used_top else "#E2E8F0"
        g.append(
            f'<text x="{px:.1f}" y="{py_top + 11:.1f}" text-anchor="start" '
            f'font-size="8.2" font-weight="700" fill="{txt_col}" '
            f'transform="rotate(90 {px:.1f},{py_top + 11:.1f}) translate(0,3)">{top_lbl}</text>'
        )

        # Bottom row pin
        bot_lbl = NANO_BOT_PINS[idx]
        py_bot = ROW_Y["g"]
        ring_col = "#FDE047" if bot_lbl in used_bot else "#D4AF37"
        g.append(f'<circle cx="{px:.1f}" cy="{py_bot:.1f}" r="5.6" fill="#0F172A" stroke="{ring_col}" stroke-width="2.2"/>')
        g.append(f'<circle cx="{px:.1f}" cy="{py_bot:.1f}" r="2.2" fill="#E2E8F0"/>')
        txt_col = "#FEF08A" if bot_lbl in used_bot else "#E2E8F0"
        g.append(
            f'<text x="{px:.1f}" y="{py_bot - 11:.1f}" text-anchor="end" '
            f'font-size="8.2" font-weight="700" fill="{txt_col}" '
            f'transform="rotate(90 {px:.1f},{py_bot - 11:.1f}) translate(0,3)">{bot_lbl}</text>'
        )

    g.append("</g>")
    return "\n".join(g)


def draw_vertical_resistor(col: int, y_top: float, y_bot: float, rid: str) -> str:
    """Draws a Fritzing-style 4.7k ohm (Yellow-Violet-Red-Gold) 1/4W vertical resistor."""
    x = cx(col)
    mid_y = (y_top + y_bot) / 2.0
    body_h = 26.0
    body_w = 12.0
    by1 = mid_y - body_h / 2.0

    g = [f'<g id="resistor-{rid}">']
    # Metal leads
    g.append(f'<line x1="{x:.1f}" y1="{y_top:.1f}" x2="{x:.1f}" y2="{y_bot:.1f}" stroke="#94A3B8" stroke-width="2.6" stroke-linecap="round"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_top:.1f}" r="2.6" fill="#64748B"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_bot:.1f}" r="2.6" fill="#64748B"/>')
    # Ceramic tan body
    g.append(
        f'<rect x="{x - body_w / 2:.1f}" y="{by1:.1f}" width="{body_w:.1f}" height="{body_h:.1f}" rx="4.5" '
        f'fill="#DFC08D" stroke="#9C7B47" stroke-width="1.1"/>'
    )
    # 4.7k ohm 5% color bands: Yellow (4), Violet (7), Red (x100), Gold (5%)
    bands = [
        (4.0, "#FACC15"),   # Yellow
        (9.0, "#7C3AED"),   # Violet
        (14.0, "#DC2626"),  # Red
        (20.0, "#CA8A04"),  # Gold
    ]
    for dy, color in bands:
        g.append(f'<rect x="{x - body_w / 2 + 0.6:.1f}" y="{by1 + dy:.1f}" width="{body_w - 1.2:.1f}" height="3.0" fill="{color}"/>')
    g.append("</g>")
    return "\n".join(g)


def draw_pushbutton(col_left: int, name: str, sublabel: str, cap_accent: str) -> str:
    """Draws a classic 6mm 4-pin tactile pushbutton straddling rows e and f."""
    x1 = cx(col_left)
    x2 = cx(col_left + 2)
    ye = ROW_Y["e"]
    yf = ROW_Y["f"]
    mid_x = (x1 + x2) / 2.0
    mid_y = (ye + yf) / 2.0
    size = 54.0

    g = [f'<g id="btn-{escape(name)}">']
    # 4 metal legs plugging into breadboard holes (col_left & col_left+2, rows e & f)
    for lx in (x1, x2):
        g.append(f'<line x1="{lx:.1f}" y1="{ye:.1f}" x2="{lx:.1f}" y2="{mid_y - size / 2 + 4:.1f}" stroke="#94A3B8" stroke-width="3.2" stroke-linecap="round"/>')
        g.append(f'<line x1="{lx:.1f}" y1="{yf:.1f}" x2="{lx:.1f}" y2="{mid_y + size / 2 - 4:.1f}" stroke="#94A3B8" stroke-width="3.2" stroke-linecap="round"/>')
        g.append(f'<circle cx="{lx:.1f}" cy="{ye:.1f}" r="2.8" fill="#475569"/>')
        g.append(f'<circle cx="{lx:.1f}" cy="{yf:.1f}" r="2.8" fill="#475569"/>')

    # Metallic bezel housing
    g.append(
        f'<rect x="{mid_x - size / 2:.1f}" y="{mid_y - size / 2:.1f}" width="{size:.1f}" height="{size:.1f}" rx="5" '
        f'fill="#CBD5E1" stroke="#64748B" stroke-width="1.6" filter="url(#shadow)"/>'
    )
    # 4 corner rivets
    for rx in (mid_x - size / 2 + 7, mid_x + size / 2 - 7):
        for ry in (mid_y - size / 2 + 7, mid_y + size / 2 - 7):
            g.append(f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="2.8" fill="#334155"/>')
    # Round black actuator plunger with colored ring matching its signal wire
    g.append(f'<circle cx="{mid_x:.1f}" cy="{mid_y:.1f}" r="16.5" fill="#1E293B" stroke="{cap_accent}" stroke-width="2.8"/>')
    g.append(f'<circle cx="{mid_x - 3.5:.1f}" cy="{mid_y - 3.5:.1f}" r="5.5" fill="#FFFFFF" fill-opacity="0.16"/>')

    # Crisp pill badge cleanly below the breadboard aligned directly under each button
    badge_y = BB_Y + BB_H + 14
    g.append(f'<line x1="{mid_x:.1f}" y1="{Y_BOT_GND + 14:.1f}" x2="{mid_x:.1f}" y2="{badge_y:.1f}" stroke="{cap_accent}" stroke-width="1.3" stroke-dasharray="2.5,2.5"/>')
    g.append(
        f'<rect x="{mid_x - 38:.1f}" y="{badge_y:.1f}" width="76" height="32" rx="6" '
        f'fill="#FFFFFF" stroke="{cap_accent}" stroke-width="1.5" filter="url(#shadow)"/>'
    )
    g.append(f'<text x="{mid_x:.1f}" y="{badge_y + 14:.1f}" text-anchor="middle" font-size="10" font-weight="800" fill="#0F172A">{escape(name)}</text>')
    g.append(f'<text x="{mid_x:.1f}" y="{badge_y + 26:.1f}" text-anchor="middle" font-size="8.5" font-weight="600" fill="#475569">{escape(sublabel)}</text>')
    g.append("</g>")
    return "\n".join(g)


def draw_hdmi_breakout() -> str:
    """Draws an HDMI Type-A breakout board with Pins 1..19 and highlighted DDC pins 15..18."""
    g = ['<g id="hdmi-breakout">']

    # Green breakout PCB
    g.append(
        f'<rect x="{HDMI_X}" y="{HDMI_Y}" width="{HDMI_W}" height="{HDMI_H}" rx="7" '
        f'fill="#166534" stroke="#14532D" stroke-width="2" filter="url(#shadow)"/>'
    )
    g.append(
        f'<rect x="{HDMI_X + 3}" y="{HDMI_Y + 3}" width="{HDMI_W - 6}" height="{HDMI_H - 6}" rx="5" '
        f'fill="none" stroke="#4ADE80" stroke-width="0.9" opacity="0.45"/>'
    )

    # Metallic HDMI Type-A receptacle overhanging left edge
    port_x = HDMI_X - 28
    port_y = HDMI_Y + 26
    port_w, port_h = 68, 72
    g.append(
        f'<rect x="{port_x}" y="{port_y}" width="{port_w}" height="{port_h}" rx="3" '
        f'fill="url(#metalGrad)" stroke="#475569" stroke-width="1.6"/>'
    )
    g.append(f'<rect x="{port_x + 4}" y="{port_y + 12}" width="16" height="48" rx="2" fill="#1E293B"/>')
    g.append(f'<text x="{port_x + 42}" y="{port_y + 40}" text-anchor="middle" font-size="10" font-weight="800" fill="#1E293B" transform="rotate(-90 {port_x + 42},{port_y + 40})">HDMI</text>')

    # Cable arrow hint to the left
    g.append(f'<text x="{port_x - 8}" y="{port_y + 26}" text-anchor="end" font-size="10.5" font-weight="700" fill="#0F172A">← To Spare</text>')
    g.append(f'<text x="{port_x - 8}" y="{port_y + 40}" text-anchor="end" font-size="10.5" font-weight="700" fill="#0F172A">HDMI Port</text>')
    g.append(f'<text x="{port_x - 8}" y="{port_y + 54}" text-anchor="end" font-size="9" font-weight="600" fill="#64748B">(Odyssey G95C)</text>')

    # Silkscreen title
    g.append(f'<text x="{HDMI_X + 54}" y="{HDMI_Y + 89}" font-size="13" font-weight="800" fill="#FFFFFF" letter-spacing="0.3">HDMI Type-A Breakout Board</text>')
    g.append(f'<text x="{HDMI_X + 54}" y="{HDMI_Y + 107}" font-size="9.8" font-weight="600" fill="#BBF7D0">Using DDC/CI I²C bus (Pins 15–18) — Pin 13 (CEC) unused on Odyssey G95C</text>')

    # Highlight box around Pins 15..18
    hl_x = hdmi_pin_x(15) - 12
    hl_w = 3 * HDMI_PIN_PITCH + 24
    g.append(
        f'<rect x="{hl_x:.1f}" y="{HDMI_PIN_Y - 14:.1f}" width="{hl_w:.1f}" height="52" rx="5" '
        f'fill="#FDE047" fill-opacity="0.16" stroke="#FDE047" stroke-width="1.4" stroke-dasharray="3,2"/>'
    )

    # Pin header strip (Pins 1..19)
    pin_tags = {13: "CEC", 15: "SCL", 16: "SDA", 17: "GND", 18: "+5V", 19: "HPD"}
    pin_colors = {15: "#F59E0B", 16: "#16A34A", 17: "#E2E8F0", 18: "#EF4444"}
    for pin in range(1, 20):
        px = hdmi_pin_x(pin)
        py = HDMI_PIN_Y
        is_used = pin in pin_colors
        ring = pin_colors[pin] if is_used else "#D4AF37"
        g.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.8" fill="#0F172A" stroke="{ring}" stroke-width="{2.4 if is_used else 1.5}"/>')
        g.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.0" fill="#E2E8F0"/>')
        num_fill = "#FEF08A" if is_used else "#DCFCE7"
        g.append(f'<text x="{px:.1f}" y="{py + 18:.1f}" text-anchor="middle" font-size="8.4" font-weight="700" fill="{num_fill}">{pin}</text>')
        if pin in pin_tags:
            tag_fill = "#FFFFFF" if is_used else "#86EFAC"
            g.append(f'<text x="{px:.1f}" y="{py + 30:.1f}" text-anchor="middle" font-size="7.6" font-weight="800" fill="{tag_fill}">{pin_tags[pin]}</text>')

    g.append("</g>")
    return "\n".join(g)


def draw_legend() -> str:
    """Draws a crisp right-hand wiring summary, bill of materials, and serial commands."""
    lx = 928
    ly = 104
    lw = 356

    g = ['<g id="legend">']

    # Card 1: Wiring Reference
    g.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="292" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5" filter="url(#shadow)"/>')
    g.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="36" rx="10" fill="#0F172A"/>')
    g.append(f'<rect x="{lx}" y="{ly + 24}" width="{lw}" height="12" fill="#0F172A"/>')
    g.append(f'<text x="{lx + 16}" y="{ly + 23}" font-size="13" font-weight="800" fill="#FFFFFF">Wiring Summary (Arduino Nano)</text>')

    rows = [
        ("#F59E0B", "A5 (SCL)", "HDMI Pin 15 (SCL)", "4.7 kΩ pull-up (R2) to 5V"),
        ("#16A34A", "A4 (SDA)", "HDMI Pin 16 (SDA)", "4.7 kΩ pull-up (R1) to 5V"),
        ("#1E293B", "GND",      "HDMI Pin 17 + Buttons", "Common ground rail"),
        ("#DC2626", "5V",       "HDMI Pin 18 (+5V)", "Spare port power rail"),
        ("#2563EB", "D4",       "Button 1 → GND", "DisplayPort (0x0F)"),
        ("#9333EA", "D5",       "Button 2 → GND", "HDMI 1 (0x05 / 0x11)"),
        ("#0891B2", "D6",       "Button 3 → GND", "HDMI 2 (0x06 / 0x12)"),
    ]
    ry = ly + 56
    for color, src, dst, note in rows:
        g.append(f'<rect x="{lx + 16}" y="{ry - 8}" width="18" height="6" rx="3" fill="{color}"/>')
        g.append(f'<text x="{lx + 42}" y="{ry - 1}" font-size="11" font-weight="800" fill="#0F172A">{escape(src)}</text>')
        g.append(f'<text x="{lx + 114}" y="{ry - 1}" font-size="10.8" font-weight="600" fill="#334155">→ {escape(dst)}</text>')
        g.append(f'<text x="{lx + 114}" y="{ry + 12}" font-size="9.3" fill="#64748B">{escape(note)}</text>')
        ry += 33

    # Card 2: Components
    c2y = ly + 312
    g.append(f'<rect x="{lx}" y="{c2y}" width="{lw}" height="164" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5" filter="url(#shadow)"/>')
    g.append(f'<text x="{lx + 16}" y="{c2y + 26}" font-size="12.5" font-weight="800" fill="#0F172A">Bill of Materials</text>')
    g.append(f'<line x1="{lx + 16}" y1="{c2y + 35}" x2="{lx + lw - 16}" y2="{c2y + 35}" stroke="#E2E8F0" stroke-width="1.2"/>')
    bom = [
        "1× Arduino Nano v3 (ATmega328P, 5V)",
        "1× HDMI Type-A Breakout Board",
        "2× 4.7 kΩ Resistors (Yellow-Violet-Red-Gold)",
        "3× Momentary Push Buttons",
        "1× Half-Size Breadboard + Jumper Wires",
    ]
    by = c2y + 56
    for item in bom:
        g.append(f'<circle cx="{lx + 22}" cy="{by - 3.5}" r="2.6" fill="#007A82"/>')
        g.append(f'<text x="{lx + 32}" y="{by}" font-size="10.8" font-weight="500" fill="#334155">{escape(item)}</text>')
        by += 22

    # Card 3: Serial Discovery Quick Reference
    c3y = c2y + 184
    g.append(f'<rect x="{lx}" y="{c3y}" width="{lw}" height="140" rx="10" fill="#F0F9FF" stroke="#38BDF8" stroke-width="1.5"/>')
    g.append(f'<text x="{lx + 16}" y="{c3y + 25}" font-size="12" font-weight="800" fill="#0369A1">Serial Monitor Helper (115200 baud)</text>')
    cmds = [
        ("r",         "Read current input (VCP 0x60)"),
        ("p",         "Read current PBP mode (VCP 0xE2)"),
        ("scan",      "Check I²C: EDID (0x50) &amp; DDC (0x37)"),
        ("0F / 05",   "Switch VCP 0x60 directly by hex"),
        ("pbp 03",    "Switch PBP mode (00=Off, 03=50/50)"),
    ]
    ty = c3y + 47
    for cmd, desc in cmds:
        g.append(f'<text x="{lx + 16}" y="{ty}" font-size="10.2" font-weight="800" fill="#0C4A6E">{cmd}</text>')
        g.append(f'<text x="{lx + 86}" y="{ty}" font-size="10.0" font-weight="500" fill="#334155">— {desc}</text>')
        ty += 18

    g.append("</g>")
    return "\n".join(g)


def build_svg() -> str:
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        """<defs>
  <style>
    text { font-family: "DejaVu Sans", "Liberation Sans", "Segoe UI", Arial, sans-serif; }
  </style>
  <filter id="shadow" x="-6%" y="-6%" width="116%" height="118%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="3.2" result="blur"/>
    <feOffset in="blur" dx="0" dy="3" result="offsetBlur"/>
    <feComponentTransfer in="offsetBlur" result="softShadow">
      <feFuncA type="linear" slope="0.16"/>
    </feComponentTransfer>
    <feMerge>
      <feMergeNode in="softShadow"/>
      <feMergeNode in="SourceGraphic"/>
    </feMerge>
  </filter>
  <linearGradient id="metalGrad" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="#E2E8F0"/>
    <stop offset="50%" stop-color="#CBD5E1"/>
    <stop offset="100%" stop-color="#94A3B8"/>
  </linearGradient>
</defs>""",
        # Clean light Fritzing canvas background
        f'<rect width="{W}" height="{H}" fill="#F8FAFC"/>',
        # Header banner
        '<text x="96" y="42" font-size="23" font-weight="800" fill="#0F172A">Samsung Odyssey G95C / Neo G95NC — DDC/CI Input Switcher</text>',
        '<text x="96" y="66" font-size="13" font-weight="500" fill="#475569">Fritzing-Style Breadboard Wiring Diagram · Arduino Nano v3 + HDMI Breakout Board (I²C @ 0x37)</text>',
    ]

    # 1. Breadboard base
    parts.append(draw_breadboard())

    # 2. Components seated on breadboard
    parts.append(draw_arduino_nano())

    # Two 4.7k pull-up resistors sitting cleanly in the gap between row j and bottom +5V rail
    parts.append(draw_vertical_resistor(10, ROW_Y["j"], Y_BOT_VCC, "R1"))
    parts.append(draw_vertical_resistor(11, ROW_Y["j"], Y_BOT_VCC, "R2"))

    # Clean non-overlapping callout badge for R1 & R2 in open space to the left of the green wire
    r_mid_y = (ROW_Y["j"] + Y_BOT_VCC) / 2.0 + 3.0
    parts.append(
        f'<g id="resistor-callout">'
        f'<rect x="{cx(1.8):.1f}" y="{r_mid_y - 10:.1f}" width="142" height="21" rx="5" fill="#FFFBEB" stroke="#D97706" stroke-width="1.2"/>'
        f'<text x="{cx(1.8) + 71:.1f}" y="{r_mid_y + 4.0:.1f}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#92400E">R1, R2: 4.7 kΩ pull-ups</text>'
        f'<line x1="{cx(1.8) + 142:.1f}" y1="{r_mid_y + 0.5:.1f}" x2="{cx(10) - 9:.1f}" y2="{r_mid_y + 0.5:.1f}" stroke="#D97706" stroke-width="1.2" stroke-dasharray="2.5,2"/>'
        f'</g>'
    )

    # Three tactile pushbuttons straddling rows e and f on the right half
    parts.append(draw_pushbutton(20, "DisplayPort", "D4 · 0x0F", "#2563EB"))
    parts.append(draw_pushbutton(24, "HDMI 1", "D5 · 0x05", "#9333EA"))
    parts.append(draw_pushbutton(28, "HDMI 2", "D6 · 0x06", "#0891B2"))

    # 3. HDMI Breakout Board below breadboard
    parts.append(draw_hdmi_breakout())

    # 4. Jumper wires (rendered cleanly on top of breadboard & components)
    wires = ['<g id="wires">']

    # --- Power distribution from Nano to bottom rails ---
    # Nano 5V (col 14, row j) -> Bottom +5V rail (col 14)
    wires.append(wire_path([
        (cx(14), ROW_Y["j"]),
        (cx(14), Y_BOT_VCC),
    ], "#DC2626"))
    # Nano GND (col 16, row j) -> Bottom GND rail (col 16)
    wires.append(wire_path([
        (cx(16), ROW_Y["j"]),
        (cx(16), Y_BOT_GND),
    ], "#1E293B"))

    # --- Button GND returns (row i -> bottom GND rail) ---
    for col in (20, 24, 28):
        wires.append(wire_path([
            (cx(col), ROW_Y["i"]),
            (cx(col), Y_BOT_GND),
        ], "#1E293B"))

    # --- Three concentric zero-crossing button signal wires (D4, D5, D6) ---
    # Keep horizontal tracks cleanly BETWEEN power rail rows so they never look plugged into rails
    # D4 (col 11, row b) -> Button 1 (col 20, row b) [innermost track]
    wires.append(wire_path([
        (cx(11), ROW_Y["b"]),
        (cx(11), Y_TOP_VCC + 15),
        (cx(20), Y_TOP_VCC + 15),
        (cx(20), ROW_Y["b"]),
    ], "#2563EB"))
    # D5 (col 10, row b) -> Button 2 (col 24, row b) [middle track]
    wires.append(wire_path([
        (cx(10), ROW_Y["b"]),
        (cx(10), (Y_TOP_GND + Y_TOP_VCC) / 2.0),
        (cx(24), (Y_TOP_GND + Y_TOP_VCC) / 2.0),
        (cx(24), ROW_Y["b"]),
    ], "#9333EA"))
    # D6 (col 9, row b) -> Button 3 (col 28, row b) [outermost track]
    wires.append(wire_path([
        (cx(9), ROW_Y["b"]),
        (cx(9), BB_Y + 7),
        (cx(28), BB_Y + 7),
        (cx(28), ROW_Y["b"]),
    ], "#0891B2"))

    # --- HDMI DDC/CI bus wires (breadboard -> HDMI Breakout Pins 15..18) ---
    p15x = hdmi_pin_x(15)
    p16x = hdmi_pin_x(16)
    p17x = hdmi_pin_x(17)
    p18x = hdmi_pin_x(18)

    # Route SCL (Amber/Yellow) from Nano A5 (col 11, row h) right to col 12.5, down to Pin 15
    wires.append(wire_path([
        (cx(11), ROW_Y["h"]),
        (cx(12.6), ROW_Y["h"]),
        (cx(12.6), BB_Y + BB_H + 38),
        (p15x, BB_Y + BB_H + 38),
        (p15x, HDMI_PIN_Y),
    ], "#F59E0B"))

    # Route SDA (Green) from Nano A4 (col 10, row i) left to col 8.6 (clear of R1), down to Pin 16
    wires.append(wire_path([
        (cx(10), ROW_Y["i"]),
        (cx(8.6), ROW_Y["i"]),
        (cx(8.6), BB_Y + BB_H + 56),
        (p16x, BB_Y + BB_H + 56),
        (p16x, HDMI_PIN_Y),
    ], "#16A34A"))

    # Route GND (Black) from bottom GND rail (col 17) -> Pin 17
    wires.append(wire_path([
        (cx(17), Y_BOT_GND),
        (cx(17), BB_Y + BB_H + 38),
        (p17x, BB_Y + BB_H + 38),
        (p17x, HDMI_PIN_Y),
    ], "#1E293B"))

    # Route +5V (Red) from bottom +5V rail (col 18) -> Pin 18 (zero crossing with Black!)
    wires.append(wire_path([
        (cx(18), Y_BOT_VCC),
        (cx(18), BB_Y + BB_H + 22),
        (p18x, BB_Y + BB_H + 22),
        (p18x, HDMI_PIN_Y),
    ], "#DC2626"))

    wires.append("</g>")
    parts.append("\n".join(wires))

    # 5. Legend & BOM cards on the right
    parts.append(draw_legend())

    # Footer note
    parts.append(
        f'<text x="96" y="{H - 18}" font-size="10.5" fill="#64748B">'
        'Note: Supply +5V to HDMI Pin 18 ONLY when plugged into a dedicated/spare HDMI port on the monitor.'
        '</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    out_svg = Path(__file__).resolve().parent / "wiring_breadboard.svg"
    out_svg.write_text(build_svg(), encoding="utf-8")
    print(f"Wrote {out_svg}")


if __name__ == "__main__":
    main()
