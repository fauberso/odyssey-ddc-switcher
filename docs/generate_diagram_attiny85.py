#!/usr/bin/env python3
"""
Generates a Fritzing-style breadboard wiring diagram (SVG) for the
Samsung Odyssey G95C / Neo G95NC DDC/CI Input Switcher using an ATtiny85 (DIP-8).

Usage:
    python3 docs/generate_diagram_attiny85.py
    inkscape docs/wiring_breadboard_attiny85.svg --export-type=png --export-dpi=180 \
        --export-filename=docs/wiring_breadboard_attiny85.png
"""

from pathlib import Path
from xml.sax.saxutils import escape

# Canvas dimensions
W, H = 1360, 854

# Breadboard geometry (half-size 30-column breadboard, 1 pitch = 0.1" = 24 px)
P = 24
BB_X = 136
BB_Y = 118
COLS = 30
COL1_X = BB_X + 42

# Vertical layout of breadboard rows
Y_TOP_GND = BB_Y + 24
Y_TOP_VCC = Y_TOP_GND + P
Y_A = Y_TOP_VCC + 54  # Generous top gap so R1 & R2 (4.7k pull-ups) sit cleanly here
ROW_Y = {
    "a": Y_A + 0 * P,
    "b": Y_A + 1 * P,
    "c": Y_A + 2 * P,
    "d": Y_A + 3 * P,
    "e": Y_A + 4 * P,  # ATtiny85 TOP pins (8..5) & button TOP legs
    "f": Y_A + 7 * P,  # ATtiny85 BOTTOM pins (1..4) & button BOTTOM legs (0.3" ravine)
    "g": Y_A + 8 * P,
    "h": Y_A + 9 * P,
    "i": Y_A + 10 * P,
    "j": Y_A + 11 * P,
}
Y_BOT_VCC = ROW_Y["j"] + 36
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

# ATtiny85 DIP-8 sits across cols 11..14, straddling rows e and f (notch on LEFT)
MCU_COL_START = 11

# HDMI Breakout board geometry (below breadboard)
HDMI_X = 172
HDMI_Y = 662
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


def draw_usb_power_module() -> tuple[str, tuple[float, float], tuple[float, float]]:
    """Draws a compact 5V USB power breakout to the left of the breadboard."""
    ux = 22
    uy = BB_Y + 6
    uw = 92
    uh = 86
    g = ['<g id="usb-power">']
    g.append(
        f'<rect x="{ux}" y="{uy}" width="{uw}" height="{uh}" rx="6" '
        f'fill="#B91C1C" stroke="#7F1D1D" stroke-width="1.8" filter="url(#shadow)"/>'
    )
    # Metallic USB connector on left side
    g.append(f'<rect x="{ux - 10}" y="{uy + 20}" width="22" height="44" rx="2" fill="url(#metalGrad)" stroke="#475569" stroke-width="1.4"/>')
    g.append(f'<rect x="{ux - 8}" y="{uy + 26}" width="7" height="32" rx="1" fill="#1E293B"/>')
    g.append(f'<text x="{ux + 42}" y="{uy + 74}" text-anchor="middle" font-size="9.5" font-weight="800" fill="#FFFFFF">5V USB Power</text>')

    # Output pads on right edge aligned with top rails
    pad_x = ux + uw - 12
    gnd_y = Y_TOP_GND
    vcc_y = Y_TOP_VCC
    g.append(f'<circle cx="{pad_x}" cy="{gnd_y}" r="4.8" fill="#0F172A" stroke="#CBD5E1" stroke-width="1.8"/>')
    g.append(f'<circle cx="{pad_x}" cy="{vcc_y}" r="4.8" fill="#0F172A" stroke="#FDE047" stroke-width="1.8"/>')
    g.append(f'<text x="{pad_x - 10}" y="{gnd_y + 3}" text-anchor="end" font-size="8.2" font-weight="800" fill="#FFFFFF">GND</text>')
    g.append(f'<text x="{pad_x - 10}" y="{vcc_y + 3}" text-anchor="end" font-size="8.2" font-weight="800" fill="#FEF08A">+5V</text>')

    # Caption below USB power block
    g.append(f'<text x="{ux + uw / 2:.1f}" y="{uy + uh + 16}" text-anchor="middle" font-size="9" font-weight="700" fill="#334155">Monitor USB Hub</text>')
    g.append(f'<text x="{ux + uw / 2:.1f}" y="{uy + uh + 28}" text-anchor="middle" font-size="8.5" font-weight="500" fill="#64748B">or 5V Charger</text>')
    g.append("</g>")
    return "\n".join(g), (pad_x, vcc_y), (pad_x, gnd_y)


def draw_attiny85() -> str:
    """Draws an authentic Fritzing-style ATtiny85 DIP-8 IC straddling rows e and f, cols 11..14."""
    x_left = cx(MCU_COL_START) - 14
    x_right = cx(MCU_COL_START + 3) + 14
    y_e = ROW_Y["e"]
    y_f = ROW_Y["f"]
    body_y1 = y_e + 7
    body_y2 = y_f - 7
    bw = x_right - x_left
    bh = body_y2 - body_y1
    mid_x = (x_left + x_right) / 2.0
    mid_y = (body_y1 + body_y2) / 2.0

    g = ['<g id="attiny85">']

    # 8 metallic DIP legs plugging into rows e and f
    top_pins = [(8, "VCC", "#EF4444"), (7, "SCL", "#F59E0B"), (6, "PB1", "#3B82F6"), (5, "SDA", "#22C55E")]
    bot_pins = [(1, "RST", "#94A3B8"), (2, "PB3", "#A855F7"), (3, "PB4", "#06B6D4"), (4, "GND", "#94A3B8")]

    for idx in range(4):
        px = cx(MCU_COL_START + idx)
        # Top leg
        g.append(f'<rect x="{px - 4.2:.1f}" y="{y_e - 2:.1f}" width="8.4" height="12" rx="1" fill="#CBD5E1" stroke="#64748B" stroke-width="1"/>')
        g.append(f'<circle cx="{px:.1f}" cy="{y_e:.1f}" r="2.6" fill="#475569"/>')
        # Bottom leg
        g.append(f'<rect x="{px - 4.2:.1f}" y="{y_f - 10:.1f}" width="8.4" height="12" rx="1" fill="#CBD5E1" stroke="#64748B" stroke-width="1"/>')
        g.append(f'<circle cx="{px:.1f}" cy="{y_f:.1f}" r="2.6" fill="#475569"/>')

    # Matte dark-gray DIP-8 epoxy body
    g.append(
        f'<rect x="{x_left:.1f}" y="{body_y1:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" '
        f'fill="#1E293B" stroke="#0F172A" stroke-width="1.8" filter="url(#shadow)"/>'
    )
    # Beveled inner top face
    g.append(
        f'<rect x="{x_left + 4:.1f}" y="{body_y1 + 4:.1f}" width="{bw - 8:.1f}" height="{bh - 8:.1f}" rx="2" '
        f'fill="#273449" stroke="#334155" stroke-width="0.9"/>'
    )
    # Semicircular orientation notch on the LEFT edge
    g.append(
        f'<path d="M {x_left:.1f} {mid_y - 9:.1f} A 9 9 0 0 1 {x_left:.1f} {mid_y + 9:.1f} Z" '
        f'fill="#0F172A" stroke="#475569" stroke-width="1"/>'
    )
    # Pin 1 dimple tucked cleanly near left edge below notch
    g.append(f'<circle cx="{x_left + 7:.1f}" cy="{body_y2 - 8:.1f}" r="2.6" fill="#0F172A" stroke="#94A3B8" stroke-width="0.9"/>')

    # Laser-etched IC markings
    g.append(f'<text x="{mid_x + 4:.1f}" y="{mid_y + 3.5:.1f}" text-anchor="middle" font-size="10.5" font-weight="800" fill="#E2E8F0" letter-spacing="0.4">ATtiny85</text>')

    # Stacked crisp pin number + short function label inside top & bottom edges (well spaced inside 24 px cols)
    for idx, (pnum, lbl, accent) in enumerate(top_pins):
        px = cx(MCU_COL_START + idx)
        g.append(f'<text x="{px:.1f}" y="{body_y1 + 10:.1f}" text-anchor="middle" font-size="6.6" font-weight="700" fill="#94A3B8">{pnum}</text>')
        g.append(f'<text x="{px:.1f}" y="{body_y1 + 18:.1f}" text-anchor="middle" font-size="6.8" font-weight="800" fill="{accent}">{lbl}</text>')

    for idx, (pnum, lbl, accent) in enumerate(bot_pins):
        px = cx(MCU_COL_START + idx)
        g.append(f'<text x="{px:.1f}" y="{body_y2 - 12:.1f}" text-anchor="middle" font-size="6.8" font-weight="800" fill="{accent}">{lbl}</text>')
        g.append(f'<text x="{px:.1f}" y="{body_y2 - 4:.1f}" text-anchor="middle" font-size="6.6" font-weight="700" fill="#94A3B8">{pnum}</text>')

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
    g.append(f'<line x1="{x:.1f}" y1="{y_top:.1f}" x2="{x:.1f}" y2="{y_bot:.1f}" stroke="#94A3B8" stroke-width="2.6" stroke-linecap="round"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_top:.1f}" r="2.6" fill="#64748B"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_bot:.1f}" r="2.6" fill="#64748B"/>')
    g.append(
        f'<rect x="{x - body_w / 2:.1f}" y="{by1:.1f}" width="{body_w:.1f}" height="{body_h:.1f}" rx="4.5" '
        f'fill="#DFC08D" stroke="#9C7B47" stroke-width="1.1"/>'
    )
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


def draw_ceramic_capacitor(col: int, y_top: float, y_bot: float) -> str:
    """Draws a classic Fritzing orange/yellow 0.1 uF (104) ceramic disc decoupling cap."""
    x = cx(col)
    mid_y = (y_top + y_bot) / 2.0
    g = ['<g id="cap-c1">']
    g.append(f'<line x1="{x:.1f}" y1="{y_top:.1f}" x2="{x:.1f}" y2="{y_bot:.1f}" stroke="#94A3B8" stroke-width="2.4" stroke-linecap="round"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_top:.1f}" r="2.6" fill="#64748B"/>')
    g.append(f'<circle cx="{x:.1f}" cy="{y_bot:.1f}" r="2.6" fill="#64748B"/>')
    g.append(f'<ellipse cx="{x:.1f}" cy="{mid_y:.1f}" rx="8.5" ry="6.5" fill="#F59E0B" stroke="#B45309" stroke-width="1.2"/>')
    g.append(f'<text x="{x:.1f}" y="{mid_y + 2.5:.1f}" text-anchor="middle" font-size="6.4" font-weight="800" fill="#78350F">104</text>')
    # Callout badge neatly above breadboard
    g.append(f'<line x1="{x:.1f}" y1="{y_top - 4:.1f}" x2="{x:.1f}" y2="{BB_Y - 12:.1f}" stroke="#B45309" stroke-width="1.2" stroke-dasharray="2.5,2"/>')
    g.append(f'<rect x="{x - 42:.1f}" y="{BB_Y - 30:.1f}" width="84" height="19" rx="5" fill="#FFFBEB" stroke="#D97706" stroke-width="1.2"/>')
    g.append(f'<text x="{x:.1f}" y="{BB_Y - 17.5:.1f}" text-anchor="middle" font-size="9" font-weight="700" fill="#92400E">C1: 0.1 uF cap</text>')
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
        f'<rect x="{mid_x - 40:.1f}" y="{badge_y:.1f}" width="80" height="32" rx="6" '
        f'fill="#FFFFFF" stroke="{cap_accent}" stroke-width="1.5" filter="url(#shadow)"/>'
    )
    g.append(f'<text x="{mid_x:.1f}" y="{badge_y + 14:.1f}" text-anchor="middle" font-size="10" font-weight="800" fill="#0F172A">{escape(name)}</text>')
    g.append(f'<text x="{mid_x:.1f}" y="{badge_y + 26:.1f}" text-anchor="middle" font-size="8.4" font-weight="600" fill="#475569">{escape(sublabel)}</text>')
    g.append("</g>")
    return "\n".join(g)


def draw_hdmi_breakout() -> str:
    """Draws an HDMI Type-A breakout board with Pins 1..19 and highlighted DDC pins 15..18."""
    g = ['<g id="hdmi-breakout">']
    g.append(
        f'<rect x="{HDMI_X}" y="{HDMI_Y}" width="{HDMI_W}" height="{HDMI_H}" rx="7" '
        f'fill="#166534" stroke="#14532D" stroke-width="2" filter="url(#shadow)"/>'
    )
    g.append(
        f'<rect x="{HDMI_X + 3}" y="{HDMI_Y + 3}" width="{HDMI_W - 6}" height="{HDMI_H - 6}" rx="5" '
        f'fill="none" stroke="#4ADE80" stroke-width="0.9" opacity="0.45"/>'
    )

    port_x = HDMI_X - 28
    port_y = HDMI_Y + 26
    port_w, port_h = 68, 72
    g.append(
        f'<rect x="{port_x}" y="{port_y}" width="{port_w}" height="{port_h}" rx="3" '
        f'fill="url(#metalGrad)" stroke="#475569" stroke-width="1.6"/>'
    )
    g.append(f'<rect x="{port_x + 4}" y="{port_y + 12}" width="16" height="48" rx="2" fill="#1E293B"/>')
    g.append(f'<text x="{port_x + 42}" y="{port_y + 40}" text-anchor="middle" font-size="10" font-weight="800" fill="#1E293B" transform="rotate(-90 {port_x + 42},{port_y + 40})">HDMI</text>')

    g.append(f'<text x="{port_x - 8}" y="{port_y + 26}" text-anchor="end" font-size="10.5" font-weight="700" fill="#0F172A">← To Spare</text>')
    g.append(f'<text x="{port_x - 8}" y="{port_y + 40}" text-anchor="end" font-size="10.5" font-weight="700" fill="#0F172A">HDMI Port</text>')
    g.append(f'<text x="{port_x - 8}" y="{port_y + 54}" text-anchor="end" font-size="9" font-weight="600" fill="#64748B">(Odyssey G95C)</text>')

    g.append(f'<text x="{HDMI_X + 54}" y="{HDMI_Y + 89}" font-size="13" font-weight="800" fill="#FFFFFF" letter-spacing="0.3">HDMI Type-A Breakout Board</text>')
    g.append(f'<text x="{HDMI_X + 54}" y="{HDMI_Y + 107}" font-size="9.6" font-weight="600" fill="#BBF7D0">DDC/CI over I2C (Pins 15-18). Pin 13 (CEC) is unused.</text>')

    hl_x = hdmi_pin_x(15) - 12
    hl_w = 3 * HDMI_PIN_PITCH + 24
    g.append(
        f'<rect x="{hl_x:.1f}" y="{HDMI_PIN_Y - 14:.1f}" width="{hl_w:.1f}" height="52" rx="5" '
        f'fill="#FDE047" fill-opacity="0.16" stroke="#FDE047" stroke-width="1.4" stroke-dasharray="3,2"/>'
    )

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
    """Draws the right-hand wiring summary and parts list."""
    lx = 964
    ly = BB_Y
    lw = 368

    g = ['<g id="legend">']

    # Card 1: Wiring Summary
    g.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="324" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5" filter="url(#shadow)"/>')
    g.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="36" rx="10" fill="#0F172A"/>')
    g.append(f'<rect x="{lx}" y="{ly + 24}" width="{lw}" height="12" fill="#0F172A"/>')
    g.append(f'<text x="{lx + 16}" y="{ly + 23}" font-size="13" font-weight="800" fill="#FFFFFF">Wiring Summary (ATtiny85 DIP-8)</text>')

    rows = [
        ("#F59E0B", "Pin 7 (PB2)", "HDMI Pin 15 (SCL)", "4.7 kΩ pull-up (R2) to 5V"),
        ("#16A34A", "Pin 5 (PB0)", "HDMI Pin 16 (SDA)", "4.7 kΩ pull-up (R1) to 5V"),
        ("#1E293B", "Pin 4 (GND)", "HDMI Pin 17 + Buttons", "Common ground rail"),
        ("#DC2626", "Pin 8 (VCC)", "5V USB + HDMI Pin 18", "Plus 0.1 uF cap (C1) to GND"),
        ("#2563EB", "Pin 6 (PB1)", "Button 1 to GND", "DisplayPort (0x0F)"),
        ("#9333EA", "Pin 2 (PB3)", "Button 2 to GND", "HDMI 1 (0x05 / 0x11)"),
        ("#0891B2", "Pin 3 (PB4)", "Button 3 to GND", "HDMI 2 (0x06 / 0x12)"),
        ("#94A3B8", "Pin 1 (PB5)", "Unconnected (RESET)", "Keep free for ISP flashing"),
    ]
    ry = ly + 56
    for color, src, dst, note in rows:
        g.append(f'<rect x="{lx + 16}" y="{ry - 8}" width="18" height="6" rx="3" fill="{color}"/>')
        g.append(f'<text x="{lx + 42}" y="{ry - 1}" font-size="10.8" font-weight="800" fill="#0F172A">{escape(src)}</text>')
        g.append(f'<text x="{lx + 132}" y="{ry - 1}" font-size="10.6" font-weight="600" fill="#334155">→ {escape(dst)}</text>')
        g.append(f'<text x="{lx + 132}" y="{ry + 12}" font-size="9.2" fill="#64748B">{escape(note)}</text>')
        ry += 33

    # Card 2: Parts
    c2y = ly + 344
    g.append(f'<rect x="{lx}" y="{c2y}" width="{lw}" height="206" rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5" filter="url(#shadow)"/>')
    g.append(f'<text x="{lx + 16}" y="{c2y + 26}" font-size="12.5" font-weight="800" fill="#0F172A">Parts</text>')
    g.append(f'<line x1="{lx + 16}" y1="{c2y + 35}" x2="{lx + lw - 16}" y2="{c2y + 35}" stroke="#E2E8F0" stroke-width="1.2"/>')
    bom = [
        "1x ATtiny85 (DIP-8, 5V)",
        "1x HDMI Type-A Breakout Board",
        "1x 5V USB Power Breakout (or 5V supply)",
        "2x 4.7 kΩ Resistors (Yellow-Violet-Red-Gold)",
        "1x 0.1 uF (100 nF) Ceramic Capacitor",
        "3x Momentary Push Buttons",
        "1x Half-Size Breadboard and Jumper Wires",
    ]
    by = c2y + 56
    for item in bom:
        g.append(f'<circle cx="{lx + 22}" cy="{by - 3.5}" r="2.6" fill="#1E293B"/>')
        g.append(f'<text x="{lx + 32}" y="{by}" font-size="10.6" font-weight="500" fill="#334155">{escape(item)}</text>')
        by += 22

    g.append("</g>")
    return "\n".join(g)


def build_svg() -> str:
    usb_svg, usb_vcc_pt, usb_gnd_pt = draw_usb_power_module()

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
        f'<rect width="{W}" height="{H}" fill="#F8FAFC"/>',
        '<text x="136" y="42" font-size="23" font-weight="800" fill="#0F172A">Samsung Odyssey G95C / Neo G95NC: DDC/CI Input Switcher</text>',
        '<text x="136" y="66" font-size="13" font-weight="500" fill="#475569">Breadboard wiring for an ATtiny85 (DIP-8) and HDMI breakout board (I2C at 0x37)</text>',
    ]

    # 1. Breadboard base & external 5V USB power supply
    parts.append(draw_breadboard())
    parts.append(usb_svg)

    # 2. Components seated on breadboard
    parts.append(draw_attiny85())
    parts.append(draw_ceramic_capacitor(9, Y_TOP_GND, Y_TOP_VCC))

    # Two 4.7k pull-up resistors sitting cleanly in the top gap between Top +5V rail and row a
    parts.append(draw_vertical_resistor(12, Y_TOP_VCC, ROW_Y["a"], "R2"))
    parts.append(draw_vertical_resistor(14, Y_TOP_VCC, ROW_Y["a"], "R1"))

    # Callout badge for R1 & R2 cleanly positioned above column numbers 5 and 10
    r_badge_y = Y_TOP_VCC + 19.0
    parts.append(
        f'<g id="resistor-callout">'
        f'<rect x="{cx(4.2):.1f}" y="{r_badge_y - 10:.1f}" width="138" height="20" rx="5" fill="#FFFBEB" stroke="#D97706" stroke-width="1.2"/>'
        f'<text x="{cx(4.2) + 69:.1f}" y="{r_badge_y + 3.5:.1f}" text-anchor="middle" font-size="9.2" font-weight="700" fill="#92400E">R1, R2: 4.7 kΩ pull-ups</text>'
        f'<line x1="{cx(4.2) + 138:.1f}" y1="{r_badge_y:.1f}" x2="{cx(12) - 8:.1f}" y2="{r_badge_y:.1f}" stroke="#D97706" stroke-width="1.2" stroke-dasharray="2.5,2"/>'
        f'</g>'
    )

    # Three tactile pushbuttons straddling rows e and f on the right half
    parts.append(draw_pushbutton(20, "DisplayPort", "PB1 (0x0F)", "#2563EB"))
    parts.append(draw_pushbutton(24, "HDMI 1", "PB3 (0x05)", "#9333EA"))
    parts.append(draw_pushbutton(28, "HDMI 2", "PB4 (0x06)", "#0891B2"))

    # 3. HDMI Breakout Board below breadboard
    parts.append(draw_hdmi_breakout())

    # 4. Jumper wires
    wires = ['<g id="wires">']

    # --- 5V USB Power into top rails + vertical bridges to bottom rails ---
    wires.append(wire_path([
        usb_vcc_pt,
        (cx(2), Y_TOP_VCC),
    ], "#DC2626"))
    wires.append(wire_path([
        usb_gnd_pt,
        (cx(3), Y_TOP_GND),
    ], "#1E293B"))
    # Bridge top rails to bottom rails on far left (cols 2 & 3, clear of everything)
    wires.append(wire_path([
        (cx(2), Y_TOP_VCC),
        (cx(2), Y_BOT_VCC),
    ], "#DC2626"))
    wires.append(wire_path([
        (cx(3), Y_TOP_GND),
        (cx(3), Y_BOT_GND),
    ], "#1E293B"))

    # --- ATtiny85 Power (Pin 8 VCC -> Top +5V, Pin 4 GND -> Bottom GND) ---
    wires.append(wire_path([
        (cx(11), ROW_Y["a"]),
        (cx(11), Y_TOP_VCC),
    ], "#DC2626"))
    wires.append(wire_path([
        (cx(14), ROW_Y["j"]),
        (cx(14), Y_BOT_GND),
    ], "#1E293B"))

    # --- Button GND returns (row i -> bottom GND rail) ---
    for col in (20, 24, 28):
        wires.append(wire_path([
            (cx(col), ROW_Y["i"]),
            (cx(col), Y_BOT_GND),
        ], "#1E293B"))

    # --- Three button signal wires ---
    # Button 1 (DisplayPort): Pin 6 (PB1, col 13, row d) -> Button 1 (col 20, row d)
    wires.append(wire_path([
        (cx(13), ROW_Y["d"]),
        (cx(20), ROW_Y["d"]),
    ], "#2563EB"))

    # Button 2 (HDMI 1): Pin 2 (PB3, col 12, row h) -> right to col 17 -> up -> Button 2 (col 24, row b)
    wires.append(wire_path([
        (cx(12), ROW_Y["h"]),
        (cx(17), ROW_Y["h"]),
        (cx(17), ROW_Y["a"] - 14),
        (cx(24), ROW_Y["a"] - 14),
        (cx(24), ROW_Y["b"]),
    ], "#9333EA"))

    # Button 3 (HDMI 2): Pin 3 (PB4, col 13, row g) -> right to col 16 -> up -> Button 3 (col 28, row b)
    wires.append(wire_path([
        (cx(13), ROW_Y["g"]),
        (cx(16), ROW_Y["g"]),
        (cx(16), Y_TOP_VCC + 20),
        (cx(28), Y_TOP_VCC + 20),
        (cx(28), ROW_Y["b"]),
    ], "#0891B2"))

    # --- HDMI DDC/CI bus wires (breadboard -> HDMI Breakout Pins 15..18) ---
    p15x = hdmi_pin_x(15)
    p16x = hdmi_pin_x(16)
    p17x = hdmi_pin_x(17)
    p18x = hdmi_pin_x(18)

    # SCL (Amber): Pin 7 (PB2, col 12, row c) -> left to col 7 -> down -> HDMI Pin 15
    wires.append(wire_path([
        (cx(12), ROW_Y["c"]),
        (cx(7), ROW_Y["c"]),
        (cx(7), BB_Y + BB_H + 38),
        (p15x, BB_Y + BB_H + 38),
        (p15x, HDMI_PIN_Y),
    ], "#F59E0B"))

    # SDA (Green): Pin 5 (PB0, col 14, row b) -> left to col 8.5 -> down -> HDMI Pin 16
    wires.append(wire_path([
        (cx(14), ROW_Y["b"]),
        (cx(8.5), ROW_Y["b"]),
        (cx(8.5), BB_Y + BB_H + 56),
        (p16x, BB_Y + BB_H + 56),
        (p16x, HDMI_PIN_Y),
    ], "#16A34A"))

    # GND (Black): Bottom - rail (col 17) -> HDMI Pin 17
    wires.append(wire_path([
        (cx(17), Y_BOT_GND),
        (cx(17), BB_Y + BB_H + 38),
        (p17x, BB_Y + BB_H + 38),
        (p17x, HDMI_PIN_Y),
    ], "#1E293B"))

    # +5V (Red): Bottom + rail (col 18) -> HDMI Pin 18
    wires.append(wire_path([
        (cx(18), Y_BOT_VCC),
        (cx(18), BB_Y + BB_H + 22),
        (p18x, BB_Y + BB_H + 22),
        (p18x, HDMI_PIN_Y),
    ], "#DC2626"))

    wires.append("</g>")
    parts.append("\n".join(wires))

    # 5. Legend & Parts cards on the right
    parts.append(draw_legend())

    # Footer note
    parts.append(
        f'<text x="136" y="{H - 18}" font-size="10.5" fill="#64748B">'
        'Note: Only connect +5V to HDMI Pin 18 when using a spare HDMI port on the monitor.'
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
