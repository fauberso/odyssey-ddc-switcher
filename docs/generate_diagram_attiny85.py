#!/usr/bin/env python3
"""
Generates a Fritzing-style breadboard wiring diagram (SVG) for the
Samsung Odyssey G95C / Neo G95NC DDC/CI Input Switcher using a
Digispark ATtiny85 Rev 3 board.

Usage:
    python3 docs/generate_diagram_attiny85.py
    inkscape docs/wiring_breadboard_attiny85.svg --export-type=png --export-dpi=180 \
        --export-filename=docs/wiring_breadboard_attiny85.png
"""

from pathlib import Path
from xml.sax.saxutils import escape

# Canvas dimensions (matches Arduino Nano diagram width for README consistency)
W, H = 1320, 906

# Breadboard geometry (half-size 30-column breadboard, 1 pitch = 0.1" = 24 px)
P = 24
BB_X = 96
BB_Y = 126
COLS = 30
COL1_X = BB_X + 42

# Vertical layout of breadboard rows
Y_TOP_GND = BB_Y + 24
Y_TOP_VCC = Y_TOP_GND + P
Y_A = Y_TOP_VCC + 36
ROW_Y = {
    "a": Y_A + 0 * P,
    "b": Y_A + 1 * P,
    "c": Y_A + 2 * P,
    "d": Y_A + 3 * P,
    "e": Y_A + 4 * P,  # Tactile button TOP legs
    "f": Y_A + 7 * P,  # Digispark P0..P5 header & button BOTTOM legs (0.3" ravine)
    "g": Y_A + 8 * P,
    "h": Y_A + 9 * P,
    "i": Y_A + 10 * P,
    "j": Y_A + 11 * P,
}
Y_BOT_VCC = ROW_Y["j"] + 54  # Generous bottom gap for R1, R2 (4.7k) and R3 (10k)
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

# Digispark P0..P5 horizontal header plugs into row f, cols 9..14
DIGI_COL_START = 9

# 2x10 HDMI Type-A male breakout board geometry (below breadboard, plug pointing down)
HDMI_X = 274
HDMI_Y = 638
HDMI_PIN_PITCH = 24
HDMI_PIN0_X = HDMI_X + 35
HDMI_ODD_Y = HDMI_Y + 32    # Top row (odd pins, left-to-right: 19, 17, 15 ... 1)
HDMI_EVEN_Y = HDMI_Y + 56   # Bottom row (even pins, left-to-right: 20, 18, 16 ... 2)
HDMI_W = 286
HDMI_H = 148


def cx(col: float) -> float:
    return COL1_X + (col - 1) * P


def hdmi_pin_pos(pin_num: int) -> tuple[float, float]:
    """Returns (x, y) for pins 1..20 on the rotated 2x10 breakout (plug pointing down)."""
    col_idx = 9 - ((pin_num - 1) // 2)
    px = HDMI_PIN0_X + col_idx * HDMI_PIN_PITCH
    py = HDMI_ODD_Y if (pin_num % 2 == 1) else HDMI_EVEN_Y
    return px, py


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
    out.append(
        f'<path d="{d}" fill="none" stroke="{color}" '
        f'stroke-width="{width:.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
    )
    out.append(
        f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-opacity="0.30" '
        f'stroke-width="{max(1.2, width * 0.28):.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
    )
    for px, py in (points[0], points[-1]):
        out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="#1E293B" stroke="{color}" stroke-width="1.6"/>')
    return "\n".join(out)


def draw_breadboard() -> str:
    g = ['<g id="breadboard">']
    g.append(
        f'<rect x="{BB_X}" y="{BB_Y}" width="{BB_W}" height="{BB_H}" rx="10" '
        f'fill="#F6F5EE" stroke="#C8C4B4" stroke-width="2" filter="url(#shadow)"/>'
    )
    g.append(f'<line x1="{BB_X + 10}" y1="{Y_TOP_VCC + 16}" x2="{BB_X + BB_W - 10}" y2="{Y_TOP_VCC + 16}" stroke="#DCD8C8" stroke-width="1.5"/>')
    g.append(f'<line x1="{BB_X + 10}" y1="{Y_BOT_VCC - 18}" x2="{BB_X + BB_W - 10}" y2="{Y_BOT_VCC - 18}" stroke="#DCD8C8" stroke-width="1.5"/>')

    ravine_y = (ROW_Y["e"] + ROW_Y["f"]) / 2.0 - 12
    g.append(
        f'<rect x="{BB_X + 10}" y="{ravine_y:.1f}" width="{BB_W - 20}" height="24" rx="3" '
        f'fill="#E7E4D8" stroke="#D2CEBF" stroke-width="1"/>'
    )

    rail_x1 = cx(1.5)
    rail_x2 = cx(30.5)
    g.append(f'<line x1="{rail_x1}" y1="{Y_TOP_GND - 11}" x2="{rail_x2}" y2="{Y_TOP_GND - 11}" stroke="#2563EB" stroke-width="2.2" opacity="0.85"/>')
    g.append(f'<line x1="{rail_x1}" y1="{Y_TOP_VCC + 11}" x2="{rail_x2}" y2="{Y_TOP_VCC + 11}" stroke="#DC2626" stroke-width="2.2" opacity="0.85"/>')
    g.append(f'<line x1="{rail_x1}" y1="{Y_BOT_VCC - 11}" x2="{rail_x2}" y2="{Y_BOT_VCC - 11}" stroke="#DC2626" stroke-width="2.2" opacity="0.85"/>')
    g.append(f'<line x1="{rail_x1}" y1="{Y_BOT_GND + 11}" x2="{rail_x2}" y2="{Y_BOT_GND + 11}" stroke="#2563EB" stroke-width="2.2" opacity="0.85"/>')

    for x_sym in (BB_X + 18, BB_X + BB_W - 18):
        g.append(f'<text x="{x_sym}" y="{Y_TOP_GND + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#2563EB">−</text>')
        g.append(f'<text x="{x_sym}" y="{Y_TOP_VCC + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#DC2626">+</text>')
        g.append(f'<text x="{x_sym}" y="{Y_BOT_VCC + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#DC2626">+</text>')
        g.append(f'<text x="{x_sym}" y="{Y_BOT_GND + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="#2563EB">−</text>')

    for col in RAIL_COLS:
        x = cx(col)
        for y in (Y_TOP_GND, Y_TOP_VCC, Y_BOT_VCC, Y_BOT_GND):
            g.append(f'<rect x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" rx="1.2" fill="#3B3E42" stroke="#BDB9AA" stroke-width="0.9"/>')

    for col in range(1, COLS + 1):
        x = cx(col)
        if col == 1 or col % 5 == 0:
            g.append(f'<text x="{x:.1f}" y="{ROW_Y["a"] - 10}" text-anchor="middle" font-size="9" font-weight="700" fill="#64748B">{col}</text>')
            g.append(f'<text x="{x:.1f}" y="{ROW_Y["j"] + 16}" text-anchor="middle" font-size="9" font-weight="700" fill="#64748B">{col}</text>')
        for y in ROW_Y.values():
            g.append(f'<rect x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" rx="1.2" fill="#3B3E42" stroke="#BDB9AA" stroke-width="0.9"/>')

    for label, y in ROW_Y.items():
        g.append(f'<text x="{BB_X + 18}" y="{y + 3.5:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="#64748B">{label}</text>')
        g.append(f'<text x="{BB_X + BB_W - 18}" y="{y + 3.5:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="#64748B">{label}</text>')

    g.append("</g>")
    return "\n".join(g)


def draw_digispark() -> tuple[str, tuple[float, float], tuple[float, float]]:
    """
    Draws an authentic Digispark ATtiny85 Rev 3 board matching the user's photo:
    - Matte black PCB with integrated gold-finger USB-A tongue pointing UP
    - Left vertical 3-pin power header (5V, GND, VIN)
    - 78M05 5V regulator + SOIC-8 ATMEL TINY85 + SMD LED/diode
    - Bottom horizontal 6-pin header (P0..P5) plugged into breadboard row f, cols 9..14
    Returns (svg_markup, pad_5v_xy, pad_gnd_xy).
    """
    p0_x = cx(DIGI_COL_START)
    p5_x = cx(DIGI_COL_START + 5)
    mid_x = (p0_x + p5_x) / 2.0

    # Main black square body
    body_x1 = p0_x - 30.0
    body_x2 = p5_x + 16.0
    body_y2 = ROW_Y["f"] + 13.0
    body_y1 = ROW_Y["a"] - 14.0
    bw = body_x2 - body_x1
    bh = body_y2 - body_y1

    # Integrated PCB USB-A tongue protruding from top edge
    usb_w = 104.0
    usb_h = 84.0
    usb_x1 = mid_x - usb_w / 2.0 - 4.0
    usb_y1 = body_y1 - usb_h + 2.0

    g = ['<g id="digispark-rev3">']

    # Single silhouette path (USB tongue + main body) with drop shadow
    path_d = (
        f"M {usb_x1:.1f} {usb_y1 + 3:.1f} "
        f"Q {usb_x1:.1f} {usb_y1:.1f} {usb_x1 + 3:.1f} {usb_y1:.1f} "
        f"L {usb_x1 + usb_w - 3:.1f} {usb_y1:.1f} "
        f"Q {usb_x1 + usb_w:.1f} {usb_y1:.1f} {usb_x1 + usb_w:.1f} {usb_y1 + 3:.1f} "
        f"L {usb_x1 + usb_w:.1f} {body_y1:.1f} "
        f"L {body_x2 - 4:.1f} {body_y1:.1f} "
        f"Q {body_x2:.1f} {body_y1:.1f} {body_x2:.1f} {body_y1 + 4:.1f} "
        f"L {body_x2:.1f} {body_y2 - 4:.1f} "
        f"Q {body_x2:.1f} {body_y2:.1f} {body_x2 - 4:.1f} {body_y2:.1f} "
        f"L {body_x1 + 4:.1f} {body_y2:.1f} "
        f"Q {body_x1:.1f} {body_y2:.1f} {body_x1:.1f} {body_y2 - 4:.1f} "
        f"L {body_x1:.1f} {body_y1 + 4:.1f} "
        f"Q {body_x1:.1f} {body_y1:.1f} {body_x1 + 4:.1f} {body_y1:.1f} "
        f"L {usb_x1:.1f} {body_y1:.1f} Z"
    )
    g.append(f'<path d="{path_d}" fill="#171A21" stroke="#090B0E" stroke-width="1.8" filter="url(#shadow)"/>')

    # USB-A tongue: 4 gold PCB contact fingers (outer two longer, inner two shorter)
    finger_specs = [
        (usb_x1 + 17, usb_y1 + 10, 12, 66),   # Left outer (5V)
        (usb_x1 + 38, usb_y1 + 18, 10, 58),   # Left inner (D-)
        (usb_x1 + 56, usb_y1 + 18, 10, 58),   # Right inner (D+)
        (usb_x1 + 75, usb_y1 + 10, 12, 66),   # Right outer (GND)
    ]
    for fx, fy, fw, fh in finger_specs:
        g.append(f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{fw}" height="{fh}" rx="1" fill="url(#goldGrad)" stroke="#8A6920" stroke-width="0.7"/>')
    # Small via below inner fingers
    g.append(f'<circle cx="{usb_x1 + 52:.1f}" cy="{usb_y1 + 80:.1f}" r="2.6" fill="#0F172A" stroke="#C59B38" stroke-width="1.1"/>')

    # Silkscreen on USB tongue ("rev3" at top, "Digispark" along right edge)
    g.append(f'<text x="{usb_x1 + usb_w / 2:.1f}" y="{usb_y1 + 12:.1f}" text-anchor="middle" font-size="8.2" font-weight="700" fill="#E2E8F0">rev3</text>')
    g.append(
        f'<text x="{usb_x1 + usb_w - 7:.1f}" y="{usb_y1 + 43:.1f}" text-anchor="middle" '
        f'font-size="8.6" font-weight="800" fill="#F8FAFC" '
        f'transform="rotate(90 {usb_x1 + usb_w - 7:.1f},{usb_y1 + 43:.1f})">Digispark</text>'
    )
    # Callout badge cleanly ABOVE the breadboard top border (zero overlap with top rail holes)
    cb_x = usb_x1 + usb_w + 14.0
    cb_y = usb_y1 + 2.0
    g.append(
        f'<rect x="{cb_x:.1f}" y="{cb_y:.1f}" width="176" height="32" rx="6" '
        f'fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.3" filter="url(#shadow)"/>'
    )
    g.append(f'<text x="{cb_x + 10:.1f}" y="{cb_y + 13:.1f}" font-size="9.2" font-weight="800" fill="#0F172A">← Integrated USB-A</text>')
    g.append(f'<text x="{cb_x + 10:.1f}" y="{cb_y + 25:.1f}" font-size="8.2" font-weight="500" fill="#475569">Micronucleus upload / power-only 5V</text>')

    # Left vertical 3-pin power header (5V, GND, VIN) with white silkscreen frame
    pwr_x = body_x1 + 15.0
    pwr_5v_y = body_y1 + 26.0
    pwr_gnd_y = body_y1 + 50.0
    pwr_vin_y = body_y1 + 74.0
    g.append(
        f'<rect x="{pwr_x - 10:.1f}" y="{pwr_5v_y - 11:.1f}" width="20" height="70" rx="5" '
        f'fill="none" stroke="#E2E8F0" stroke-width="1.3"/>'
    )
    pwr_pads = [
        (pwr_5v_y, "5V", "#EF4444"),
        (pwr_gnd_y, "GND", "#94A3B8"),
        (pwr_vin_y, "VIN", "#D4AF37"),
    ]
    for py, lbl, ring in pwr_pads:
        g.append(f'<circle cx="{pwr_x:.1f}" cy="{py:.1f}" r="5.6" fill="#0F172A" stroke="{ring}" stroke-width="2.1"/>')
        g.append(f'<circle cx="{pwr_x:.1f}" cy="{py:.1f}" r="2.2" fill="#E2E8F0"/>')
        g.append(f'<text x="{pwr_x + 14:.1f}" y="{py + 3:.1f}" font-size="7.6" font-weight="800" fill="#F8FAFC">{lbl}</text>')

    # 78M05 5V voltage regulator (center-left, matching photo!)
    reg_x = body_x1 + 52.0
    reg_y = body_y1 + 16.0
    # Silver DPAK heatsink tab at top
    g.append(f'<rect x="{reg_x + 6:.1f}" y="{reg_y:.1f}" width="38" height="12" rx="1.5" fill="url(#metalGrad)" stroke="#64748B" stroke-width="0.9"/>')
    # Regulator black body
    g.append(f'<rect x="{reg_x:.1f}" y="{reg_y + 10:.1f}" width="50" height="44" rx="2" fill="#0F172A" stroke="#334155" stroke-width="1.1"/>')
    g.append(f'<text x="{reg_x + 25:.1f}" y="{reg_y + 34:.1f}" text-anchor="middle" font-size="8.2" font-weight="700" fill="#94A3B8">78M05</text>')
    # Regulator bottom leads
    for lx in (reg_x + 9, reg_x + 41):
        g.append(f'<rect x="{lx - 2.5:.1f}" y="{reg_y + 54:.1f}" width="5" height="16" fill="#CBD5E1" stroke="#64748B" stroke-width="0.7"/>')
    # Tiny SMD decoupling caps beneath 78M05
    g.append(f'<rect x="{reg_x + 19:.1f}" y="{reg_y + 59:.1f}" width="12" height="7" rx="1" fill="#A16207" stroke="#CBD5E1" stroke-width="1.2"/>')

    # SOIC-8 ATMEL TINY85 IC (right side, matching photo!)
    ic_x = body_x2 - 54.0
    ic_y = body_y1 + 42.0
    ic_w = 44.0
    ic_h = 38.0
    for k in range(4):
        pin_x = ic_x + 6.5 + k * 10.3
        g.append(f'<rect x="{pin_x - 2:.1f}" y="{ic_y - 7:.1f}" width="4" height="{ic_h + 14:.1f}" fill="#CBD5E1"/>')
    g.append(f'<rect x="{ic_x:.1f}" y="{ic_y:.1f}" width="{ic_w:.1f}" height="{ic_h:.1f}" rx="2" fill="#0F172A" stroke="#334155" stroke-width="1.1"/>')
    g.append(f'<text x="{ic_x + ic_w / 2:.1f}" y="{ic_y + 17:.1f}" text-anchor="middle" font-size="7.0" font-weight="700" fill="#94A3B8">ATMEL</text>')
    g.append(f'<text x="{ic_x + ic_w / 2:.1f}" y="{ic_y + 27:.1f}" text-anchor="middle" font-size="7.4" font-weight="800" fill="#CBD5E1">TINY85</text>')

    # Tiny SMD status LEDs (PWR + P1 LED) and Schottky diode near bottom-left
    g.append(f'<rect x="{body_x1 + 10:.1f}" y="{body_y1 + 98:.1f}" width="11" height="7" rx="1" fill="#F8FAFC" stroke="#94A3B8" stroke-width="0.7"/>')
    g.append(f'<rect x="{body_x1 + 13:.1f}" y="{body_y1 + 99.5:.1f}" width="5" height="4" rx="0.5" fill="#EF4444"/>')
    g.append(f'<text x="{body_x1 + 25:.1f}" y="{body_y1 + 104:.1f}" font-size="6.4" font-weight="700" fill="#FCA5A5">P1 LED</text>')
    # Black Schottky diode on lower-left corner (clear above P0 header frame)
    g.append(f'<rect x="{body_x1 + 8:.1f}" y="{body_y2 - 44:.1f}" width="11" height="19" rx="1.5" fill="#0F172A" stroke="#94A3B8" stroke-width="0.9"/>')
    g.append(f'<rect x="{body_x1 + 8:.1f}" y="{body_y2 - 44:.1f}" width="11" height="3.5" fill="#CBD5E1"/>')
    g.append(f'<rect x="{body_x1 + 8:.1f}" y="{body_y2 - 28.5:.1f}" width="11" height="3.5" fill="#CBD5E1"/>')

    # Bottom 6-pin horizontal header (P0..P5) plugged into breadboard row f, cols 9..14
    pin_y = ROW_Y["f"]
    g.append(
        f'<rect x="{p0_x - 10:.1f}" y="{pin_y - 10:.1f}" width="{(p5_x - p0_x) + 20:.1f}" height="20" rx="5" '
        f'fill="none" stroke="#E2E8F0" stroke-width="1.3"/>'
    )
    pin_rings = ["#16A34A", "#3B82F6", "#F59E0B", "#A855F7", "#06B6D4", "#64748B"]
    for idx in range(6):
        px = cx(DIGI_COL_START + idx)
        ring = pin_rings[idx]
        g.append(f'<circle cx="{px:.1f}" cy="{pin_y:.1f}" r="5.6" fill="#0F172A" stroke="{ring}" stroke-width="2.2"/>')
        g.append(f'<circle cx="{px:.1f}" cy="{pin_y:.1f}" r="2.2" fill="#E2E8F0"/>')
        lbl_col = "#FFFFFF" if idx < 5 else "#94A3B8"
        g.append(f'<text x="{px:.1f}" y="{pin_y - 15:.1f}" text-anchor="middle" font-size="9.5" font-weight="800" fill="{lbl_col}">P{idx}</text>')

    g.append("</g>")
    return "\n".join(g), (pwr_x, pwr_5v_y), (pwr_x, pwr_gnd_y)


def draw_vertical_resistor(col: int, y_top: float, y_bot: float, rid: str,
                           bands: list[tuple[float, str]], body_center_y: float | None = None) -> str:
    """Draws a Fritzing-style 1/4W vertical axial resistor with specified color bands."""
    x = cx(col)
    mid_y = body_center_y if body_center_y is not None else (y_top + y_bot) / 2.0
    body_h = 26.0
    body_w = 11.8
    by1 = mid_y - body_h / 2.0

    g = [f'<g id="resistor-{rid}">']
    # White halo under lead so crossing the red +5V rail stripe for R3 looks crisp
    g.append(f'<line x1="{x:.1f}" y1="{y_top:.1f}" x2="{x:.1f}" y2="{y_bot:.1f}" stroke="#FFFFFF" stroke-opacity="0.7" stroke-width="4.4" stroke-linecap="round"/>')
    g.append(f'<line x1="{x:.1f}" y1="{y_top:.1f}" x2="{x:.1f}" y2="{y_bot:.1f}" stroke="#94A3B8" stroke-width="2.5" stroke-linecap="round"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_top:.1f}" r="2.6" fill="#64748B"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_bot:.1f}" r="2.6" fill="#64748B"/>')
    g.append(
        f'<rect x="{x - body_w / 2:.1f}" y="{by1:.1f}" width="{body_w:.1f}" height="{body_h:.1f}" rx="4.5" '
        f'fill="#DFC08D" stroke="#9C7B47" stroke-width="1.1"/>'
    )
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
    for lx in (x1, x2):
        g.append(f'<line x1="{lx:.1f}" y1="{ye:.1f}" x2="{lx:.1f}" y2="{mid_y - size / 2 + 4:.1f}" stroke="#94A3B8" stroke-width="3.2" stroke-linecap="round"/>')
        g.append(f'<line x1="{lx:.1f}" y1="{yf:.1f}" x2="{lx:.1f}" y2="{mid_y + size / 2 - 4:.1f}" stroke="#94A3B8" stroke-width="3.2" stroke-linecap="round"/>')
        g.append(f'<circle cx="{lx:.1f}" cy="{ye:.1f}" r="2.8" fill="#475569"/>')
        g.append(f'<circle cx="{lx:.1f}" cy="{yf:.1f}" r="2.8" fill="#475569"/>')

    g.append(
        f'<rect x="{mid_x - size / 2:.1f}" y="{mid_y - size / 2:.1f}" width="{size:.1f}" height="{size:.1f}" rx="5" '
        f'fill="#CBD5E1" stroke="#64748B" stroke-width="1.6" filter="url(#shadow)"/>'
    )
    for rx in (mid_x - size / 2 + 7, mid_x + size / 2 - 7):
        for ry in (mid_y - size / 2 + 7, mid_y + size / 2 - 7):
            g.append(f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="2.8" fill="#334155"/>')
    g.append(f'<circle cx="{mid_x:.1f}" cy="{mid_y:.1f}" r="16.5" fill="#1E293B" stroke="{cap_accent}" stroke-width="2.8"/>')
    g.append(f'<circle cx="{mid_x - 3.5:.1f}" cy="{mid_y - 3.5:.1f}" r="5.5" fill="#FFFFFF" fill-opacity="0.16"/>')

    badge_y = BB_Y + BB_H + 14
    g.append(f'<line x1="{mid_x:.1f}" y1="{Y_BOT_GND + 14:.1f}" x2="{mid_x:.1f}" y2="{badge_y:.1f}" stroke="{cap_accent}" stroke-width="1.3" stroke-dasharray="2.5,2.5"/>')
    g.append(
        f'<rect x="{mid_x - 42:.1f}" y="{badge_y:.1f}" width="84" height="32" rx="6" '
        f'fill="#FFFFFF" stroke="{cap_accent}" stroke-width="1.5" filter="url(#shadow)"/>'
    )
    g.append(f'<text x="{mid_x:.1f}" y="{badge_y + 14:.1f}" text-anchor="middle" font-size="10" font-weight="800" fill="#0F172A">{escape(name)}</text>')
    g.append(f'<text x="{mid_x:.1f}" y="{badge_y + 26:.1f}" text-anchor="middle" font-size="8.3" font-weight="600" fill="#475569">{escape(sublabel)}</text>')
    g.append("</g>")
    return "\n".join(g)


def draw_hdmi_breakout() -> str:
    """
    Draws the matte-black 2x10 HDMI Type-A male breakout board matching the user's photo,
    oriented with the gold HDMI male plug pointing down toward the monitor:
      - Top header row (left -> right):    19, 17, 15, 13, 11, 9, 7, 5, 3, 1 (square pad on 1)
      - Bottom header row (left -> right): 20, 18, 16, 14, 12, 10, 8, 6, 4, 2
    """
    g = ['<g id="hdmi-breakout">']

    # Gold HDMI Type-A male plug protruding downward from the bottom center
    plug_w = 114
    plug_h = 68
    plug_x = HDMI_X + (HDMI_W - plug_w) / 2.0
    plug_y = HDMI_Y + HDMI_H - 8
    g.append(
        f'<rect x="{plug_x:.1f}" y="{plug_y:.1f}" width="{plug_w}" height="{plug_h}" rx="3" '
        f'fill="url(#goldPlugGrad)" stroke="#8A6920" stroke-width="1.6" filter="url(#shadow)"/>'
    )
    g.append(f'<line x1="{plug_x + 2:.1f}" y1="{plug_y + 18:.1f}" x2="{plug_x + plug_w - 2:.1f}" y2="{plug_y + 18:.1f}" stroke="#A17B2B" stroke-width="1.3"/>')
    g.append(f'<text x="{plug_x + plug_w / 2:.1f}" y="{plug_y + 44:.1f}" text-anchor="middle" font-size="10.5" font-weight="800" fill="#5C420E">HDMI Male</text>')

    # Matte black PCB body
    g.append(
        f'<rect x="{HDMI_X}" y="{HDMI_Y}" width="{HDMI_W}" height="{HDMI_H}" rx="4" '
        f'fill="#161920" stroke="#090B0E" stroke-width="1.8" filter="url(#shadow)"/>'
    )

    # Corner silver-ringed mounting holes (large upper, small lower on each side, matching photo)
    for mx in (HDMI_X + 24, HDMI_X + HDMI_W - 24):
        g.append(f'<circle cx="{mx:.1f}" cy="{HDMI_Y + 111:.1f}" r="9.2" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="2.4"/>')
        g.append(f'<circle cx="{mx:.1f}" cy="{HDMI_Y + 133:.1f}" r="5.8" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="2.0"/>')

    # Silver SMD connector anchor legs + row of HDMI solder pins at bottom center
    for ax in (plug_x - 8, plug_x + plug_w + 1):
        g.append(f'<rect x="{ax:.1f}" y="{HDMI_Y + HDMI_H - 22:.1f}" width="7" height="19" rx="1" fill="#CBD5E1" stroke="#64748B" stroke-width="0.8"/>')
    for k in range(10):
        sx = plug_x + 12 + k * 9.8
        g.append(f'<rect x="{sx:.1f}" y="{HDMI_Y + HDMI_H - 20:.1f}" width="4.4" height="16" rx="0.8" fill="#CBD5E1" stroke="#64748B" stroke-width="0.6"/>')

    # White silkscreen rectangle framing the 2x10 pin header
    box_x = HDMI_PIN0_X - 13
    box_w = 9 * HDMI_PIN_PITCH + 26
    g.append(
        f'<rect x="{box_x:.1f}" y="{HDMI_ODD_Y - 12:.1f}" width="{box_w:.1f}" height="48" rx="2" '
        f'fill="none" stroke="#E2E8F0" stroke-width="1.4"/>'
    )

    # Dashed highlight box around DDC pins 15, 16, 17, 18
    p17x, _ = hdmi_pin_pos(17)
    p15x, _ = hdmi_pin_pos(15)
    g.append(
        f'<rect x="{p17x - 11:.1f}" y="{HDMI_ODD_Y - 11:.1f}" width="{(p15x - p17x) + 22:.1f}" height="46" rx="3" '
        f'fill="#FDE047" fill-opacity="0.14" stroke="#FDE047" stroke-width="1.3" stroke-dasharray="3,2"/>'
    )

    # 20 through-hole pads (square pad on Pin 1) + crisp upright silkscreen numbers
    pin_colors = {15: "#F59E0B", 16: "#16A34A", 17: "#E2E8F0", 18: "#EF4444"}
    for pin in range(1, 21):
        px, py = hdmi_pin_pos(pin)
        is_used = pin in pin_colors
        ring = pin_colors[pin] if is_used else "#CBD5E1"
        if pin == 1:
            g.append(f'<rect x="{px - 6.2:.1f}" y="{py - 6.2:.1f}" width="12.4" height="12.4" rx="1" fill="#0F172A" stroke="{ring}" stroke-width="2.0"/>')
        else:
            g.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="6.0" fill="#0F172A" stroke="{ring}" stroke-width="{2.5 if is_used else 1.8}"/>')
        g.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.3" fill="#475569"/>')

        lbl_y = (HDMI_ODD_Y - 16) if (pin % 2 == 1) else (HDMI_EVEN_Y + 23)
        lbl_fill = "#FEF08A" if is_used else "#E2E8F0"
        g.append(f'<text x="{px:.1f}" y="{lbl_y:.1f}" text-anchor="middle" font-size="8.6" font-weight="800" fill="{lbl_fill}">{pin}</text>')

    # Side callout next to the breakout board (cleanly to the right of the gold plug)
    cx_note = HDMI_X + HDMI_W + 18
    cy_note = HDMI_Y + 56
    g.append(f'<text x="{cx_note}" y="{cy_note}" font-size="12" font-weight="800" fill="#0F172A">HDMI Breakout (2x10)</text>')
    g.append(f'<text x="{cx_note}" y="{cy_note + 16}" font-size="9.5" font-weight="600" fill="#475569">Odd pins (19..1) on top row</text>')
    g.append(f'<text x="{cx_note}" y="{cy_note + 29}" font-size="9.5" font-weight="600" fill="#475569">Even pins (20..2) on bottom row</text>')

    # Compact color-coded pin key right beneath the board title
    key_items = [
        ("#F59E0B", "15: SCL"), ("#16A34A", "16: SDA"),
        ("#1E293B", "17: GND"), ("#DC2626", "18: +5V"),
    ]
    for i, (col, txt) in enumerate(key_items):
        kx = cx_note + (i % 2) * 86
        ky = cy_note + 48 + (i // 2) * 16
        g.append(f'<circle cx="{kx + 4}" cy="{ky - 3}" r="3.5" fill="{col}"/>')
        g.append(f'<text x="{kx + 12}" y="{ky}" font-size="9.6" font-weight="700" fill="#1E293B">{txt}</text>')

    # Direction label below gold plug
    g.append(f'<text x="{plug_x + plug_w / 2:.1f}" y="{plug_y + plug_h + 15:.1f}" text-anchor="middle" font-size="9.8" font-weight="700" fill="#334155">↓ To Spare HDMI Port (Odyssey G95C)</text>')

    g.append("</g>")
    return "\n".join(g)


def draw_legend() -> str:
    """Draws the right-hand wiring summary and parts list."""
    lx = 928
    ly = BB_Y
    lw = 356

    g = ['<g id="legend">']

    # Card 1: Wiring Summary
    g.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="324" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5" filter="url(#shadow)"/>')
    g.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="36" rx="10" fill="#0F172A"/>')
    g.append(f'<rect x="{lx}" y="{ly + 24}" width="{lw}" height="12" fill="#0F172A"/>')
    g.append(f'<text x="{lx + 16}" y="{ly + 23}" font-size="13" font-weight="800" fill="#FFFFFF">Wiring Summary (Digispark Rev 3)</text>')

    rows = [
        ("#F59E0B", "P2 (SCL)", "HDMI Pin 15 (SCL)", "4.7 kΩ pull-up (R2) to 5V"),
        ("#16A34A", "P0 (SDA)", "HDMI Pin 16 (SDA)", "4.7 kΩ pull-up (R1) to 5V"),
        ("#1E293B", "GND",      "HDMI Pin 17 + B2/B3", "Common ground rail"),
        ("#DC2626", "5V",       "HDMI Pin 18 + B1", "Spare port + Button 1 rail"),
        ("#2563EB", "P1",       "Button 1 to +5V", "DP / Cycle DP-HDMI1 (10 kΩ R3)"),
        ("#9333EA", "P3",       "Button 2 to GND", "HDMI 1 (0x05 / 0x11)"),
        ("#0891B2", "P4",       "Button 3 to GND", "PIP Toggle (0xE2: 0x10 / 0x00)"),
        ("#94A3B8", "P5",       "Unconnected", "RESET on most Rev 3 boards"),
    ]
    ry = ly + 56
    for color, src, dst, note in rows:
        g.append(f'<rect x="{lx + 16}" y="{ry - 8}" width="18" height="6" rx="3" fill="{color}"/>')
        g.append(f'<text x="{lx + 42}" y="{ry - 1}" font-size="10.8" font-weight="800" fill="#0F172A">{escape(src)}</text>')
        g.append(f'<text x="{lx + 114}" y="{ry - 1}" font-size="10.6" font-weight="600" fill="#334155">→ {escape(dst)}</text>')
        g.append(f'<text x="{lx + 114}" y="{ry + 12}" font-size="9.2" fill="#64748B">{escape(note)}</text>')
        ry += 33

    # Card 2: Parts
    c2y = ly + 344
    g.append(f'<rect x="{lx}" y="{c2y}" width="{lw}" height="186" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5" filter="url(#shadow)"/>')
    g.append(f'<text x="{lx + 16}" y="{c2y + 26}" font-size="12.5" font-weight="800" fill="#0F172A">Parts</text>')
    g.append(f'<line x1="{lx + 16}" y1="{c2y + 35}" x2="{lx + lw - 16}" y2="{c2y + 35}" stroke="#E2E8F0" stroke-width="1.2"/>')
    bom = [
        "1x Digispark ATtiny85 Rev 3 board",
        "1x HDMI Type-A Breakout Board",
        "2x 4.7 kΩ Resistors (Yellow-Violet-Red-Gold)",
        "1x 10 kΩ Resistor (Brown-Black-Orange-Gold)",
        "3x Momentary Push Buttons",
        "1x Half-Size Breadboard and Jumper Wires",
    ]
    by = c2y + 56
    for item in bom:
        g.append(f'<circle cx="{lx + 22}" cy="{by - 3.5}" r="2.6" fill="#171A21"/>')
        g.append(f'<text x="{lx + 32}" y="{by}" font-size="10.6" font-weight="500" fill="#334155">{escape(item)}</text>')
        by += 22

    g.append("</g>")
    return "\n".join(g)


def build_svg() -> str:
    digi_svg, digi_5v_pt, digi_gnd_pt = draw_digispark()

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
  <linearGradient id="goldGrad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="#B78A28"/>
    <stop offset="50%" stop-color="#E4C165"/>
    <stop offset="100%" stop-color="#A87E22"/>
  </linearGradient>
  <linearGradient id="goldPlugGrad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="#C6A150"/>
    <stop offset="35%" stop-color="#F1D999"/>
    <stop offset="68%" stop-color="#D7B260"/>
    <stop offset="100%" stop-color="#B08939"/>
  </linearGradient>
</defs>""",
        f'<rect width="{W}" height="{H}" fill="#F8FAFC"/>',
        '<text x="96" y="42" font-size="23" font-weight="800" fill="#0F172A">Samsung Odyssey G95C / Neo G95NC: DDC/CI Input Switcher</text>',
        '<text x="96" y="66" font-size="13" font-weight="500" fill="#475569">Breadboard wiring for a Digispark ATtiny85 Rev 3 and HDMI breakout board (I2C at 0x37)</text>',
    ]

    # 1. Breadboard base
    parts.append(draw_breadboard())

    # 2. Digispark board seated with P0..P5 in row f (cols 9..14)
    parts.append(digi_svg)

    # 3. Resistors seated cleanly in the bottom gap (row j -> bottom rails)
    bands_4k7 = [(4.0, "#FACC15"), (9.0, "#7C3AED"), (14.0, "#DC2626"), (20.0, "#CA8A04")]
    bands_10k = [(4.0, "#78350F"), (9.0, "#0F172A"), (14.0, "#EA580C"), (20.0, "#CA8A04")]
    r_mid_y = (ROW_Y["j"] + Y_BOT_VCC) / 2.0 + 3.0

    # R1 (4.7k, P0/SDA -> +5V), R3 (10k, P1 -> GND), R2 (4.7k, P2/SCL -> +5V)
    parts.append(draw_vertical_resistor(9,  ROW_Y["j"], Y_BOT_VCC, "R1", bands_4k7, r_mid_y))
    parts.append(draw_vertical_resistor(10, ROW_Y["j"], Y_BOT_GND, "R3", bands_10k, r_mid_y))
    parts.append(draw_vertical_resistor(11, ROW_Y["j"], Y_BOT_VCC, "R2", bands_4k7, r_mid_y))

    # Clean two-line callout badge in the wide-open pocket right of R2 (cols 12.2..18.5, well clear of col 20)
    parts.append(
        f'<g id="resistor-callout">'
        f'<line x1="{cx(11) + 7:.1f}" y1="{r_mid_y:.1f}" x2="{cx(12.2):.1f}" y2="{r_mid_y:.1f}" stroke="#D97706" stroke-width="1.2" stroke-dasharray="2.5,2"/>'
        f'<rect x="{cx(12.2):.1f}" y="{r_mid_y - 14:.1f}" width="150" height="28" rx="5" fill="#FFFBEB" stroke="#D97706" stroke-width="1.2"/>'
        f'<text x="{cx(12.2) + 75:.1f}" y="{r_mid_y - 2.5:.1f}" text-anchor="middle" font-size="8.8" font-weight="700" fill="#92400E">R1, R2: 4.7 kΩ (to +5V)</text>'
        f'<text x="{cx(12.2) + 75:.1f}" y="{r_mid_y + 9.5:.1f}" text-anchor="middle" font-size="8.8" font-weight="700" fill="#92400E">R3: 10 kΩ (P1 to GND)</text>'
        f'</g>'
    )

    # 4. Three tactile pushbuttons straddling rows e and f on the right half
    parts.append(draw_pushbutton(20, "DisplayPort", "P1 (+5V, 0x0F)", "#2563EB"))
    parts.append(draw_pushbutton(24, "HDMI 1", "P3 (GND, 0x05)", "#9333EA"))
    parts.append(draw_pushbutton(28, "PIP Toggle", "P4 (GND, 0xE2)", "#0891B2"))

    # 5. HDMI Breakout Board below breadboard
    parts.append(draw_hdmi_breakout())

    # 6. Jumper wires
    wires = ['<g id="wires">']

    # --- Digispark 5V and GND header pads -> bottom power rails ---
    wires.append(wire_path([
        digi_5v_pt,
        (cx(3), digi_5v_pt[1]),
        (cx(3), Y_BOT_VCC),
    ], "#DC2626"))
    wires.append(wire_path([
        digi_gnd_pt,
        (cx(4), digi_gnd_pt[1]),
        (cx(4), Y_BOT_GND),
    ], "#1E293B"))

    # --- Button rail returns ---
    # Button 1 (P1 active-HIGH): bottom leg -> Bottom +5V rail (RED!)
    wires.append(wire_path([
        (cx(20), ROW_Y["i"]),
        (cx(20), Y_BOT_VCC),
    ], "#DC2626"))
    # Buttons 2 & 3 (P3, P4 active-LOW): bottom leg -> Bottom GND rail (BLACK)
    for col in (24, 28):
        wires.append(wire_path([
            (cx(col), ROW_Y["i"]),
            (cx(col), Y_BOT_GND),
        ], "#1E293B"))

    # --- Three zero-crossing planar button signal wires (P1, P3, P4) ---
    # P1 (col 10, row i) -> right to col 18 -> up to row d -> Button 1 (col 20, row d)
    wires.append(wire_path([
        (cx(10), ROW_Y["i"]),
        (cx(18), ROW_Y["i"]),
        (cx(18), ROW_Y["d"]),
        (cx(20), ROW_Y["d"]),
    ], "#2563EB"))

    # P3 (col 12, row h) -> right to col 17 -> up to row c -> Button 2 (col 24, row c)
    wires.append(wire_path([
        (cx(12), ROW_Y["h"]),
        (cx(17), ROW_Y["h"]),
        (cx(17), ROW_Y["c"]),
        (cx(24), ROW_Y["c"]),
    ], "#9333EA"))

    # P4 (col 13, row g) -> right to col 16 -> up to row b -> Button 3 (col 28, row b)
    wires.append(wire_path([
        (cx(13), ROW_Y["g"]),
        (cx(16), ROW_Y["g"]),
        (cx(16), ROW_Y["b"]),
        (cx(28), ROW_Y["b"]),
    ], "#0891B2"))

    # --- HDMI DDC/CI bus wires (breadboard -> 2x10 HDMI Breakout Pins 15..18) ---
    p15x, p15y = hdmi_pin_pos(15)
    p16x, p16y = hdmi_pin_pos(16)
    p17x, p17y = hdmi_pin_pos(17)
    p18x, p18y = hdmi_pin_pos(18)

    # Top row entries (Pins 17 & 15) enter cleanly from ABOVE (vertically staggered, zero overlap)
    # GND (Black): Bottom - rail (col 8) -> bends lower (+24) -> Pin 17 (top row)
    wires.append(wire_path([
        (cx(8), Y_BOT_GND),
        (cx(8), BB_Y + BB_H + 24),
        (p17x, BB_Y + BB_H + 24),
        (p17x, p17y),
    ], "#1E293B"))

    # SCL (Amber): P2 (col 11, row g) -> left to col 8.6 -> bends higher (+10) -> Pin 15 (top row)
    wires.append(wire_path([
        (cx(11), ROW_Y["g"]),
        (cx(8.6), ROW_Y["g"]),
        (cx(8.6), BB_Y + BB_H + 10),
        (p15x, BB_Y + BB_H + 10),
        (p15x, p15y),
    ], "#F59E0B"))

    # Bottom row entries (Pins 18 & 16) wrap cleanly around left side of HDMI PCB and enter from BELOW
    # +5V (Red): Bottom + rail (col 6) -> down left of PCB -> right below row 2 -> up into Pin 18
    wires.append(wire_path([
        (cx(6), Y_BOT_VCC),
        (cx(6), HDMI_Y + 90),
        (p18x, HDMI_Y + 90),
        (p18x, p18y),
    ], "#DC2626"))

    # SDA (Green): P0 (col 9, row h) -> left to col 5.0 -> down left of PCB -> right -> up into Pin 16
    wires.append(wire_path([
        (cx(9), ROW_Y["h"]),
        (cx(5.0), ROW_Y["h"]),
        (cx(5.0), HDMI_Y + 102),
        (p16x, HDMI_Y + 102),
        (p16x, p16y),
    ], "#16A34A"))

    wires.append("</g>")
    parts.append("\n".join(wires))

    # Crisp dark badges over wire entries so HDMI pin numbers 15..18 remain 100% legible
    lbl_overlay = ['<g id="hdmi-pin-badges">']
    for pin in (15, 16, 17, 18):
        px, _ = hdmi_pin_pos(pin)
        ly = (HDMI_ODD_Y - 16) if (pin % 2 == 1) else (HDMI_EVEN_Y + 23)
        lbl_overlay.append(f'<rect x="{px - 8.5:.1f}" y="{ly - 8.5:.1f}" width="17" height="11" rx="2.5" fill="#161920"/>')
        lbl_overlay.append(f'<text x="{px:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="8.6" font-weight="800" fill="#FEF08A">{pin}</text>')
    lbl_overlay.append("</g>")
    parts.append("\n".join(lbl_overlay))

    # 7. Legend & Parts cards on the right
    parts.append(draw_legend())

    # Footer note
    parts.append(
        f'<text x="96" y="{H - 18}" font-size="10.2" fill="#64748B">'
        'Note: Only connect +5V to HDMI Pin 18 on a spare HDMI port. In daily use, power via a power-only USB cable or the 5V/GND pins.'
        '</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    out_svg = Path(__file__).resolve().parent / "wiring_breadboard_attiny85.svg"
    out_svg.write_text(build_svg(), encoding="utf-8")
    print(f"Wrote {out_svg}")


if __name__ == "__main__":
    main()
