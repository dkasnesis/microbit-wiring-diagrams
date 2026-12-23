#!/usr/bin/env python3
"""Draw a Fritzing-style wiring diagram for a micro:bit on the Keyestudio Sensor Shield V2 (KS0360).

Usage: python3 draw_wiring.py circuit.json [-o OUTPUT_BASENAME]
Writes OUTPUT.svg and OUTPUT.png, prints the connection list, and checks the circuit.
Exit code 1 = the circuit has an ERROR (the drawing is not written).
See references/spec.md for the JSON format.
"""
import argparse, json, re, shutil, subprocess, sys
from html import escape

P = 24                                   # 2.54 mm on the drawing
SX, SY = 372, 370                        # shield corner
R0 = SY + 314                            # y of the first G/V/S row
LEFT = [str(i) for i in range(10)]
RIGHT = ['NC', '20', '19', '16', '15', '14', '13', '12', '11', '10']
SX_COL = {'LG': 16, 'LV': 40, 'LS': 64, 'RS': 403, 'RV': 427, 'RG': 451}
I2C = ['20', '19', 'V2', 'G']            # vertical header, top to bottom
SPI = ['16', '15', '14', '13', 'V2', 'G']
SHR = SX + 548                           # right edge of the shield
BX = 108
ROWS = dict(zip('JIHGFEDCBA', [108, 132, 156, 180, 204, 276, 300, 324, 348, 372]))
RAILS = {'T+': 30, 'T-': 54, 'B+': 428, 'B-': 452}
RAILCOLS = [c for c in range(2, 31) if (c - 1) % 6]
COLORS = {'red': ('#d81e1e', '#850b0b'), 'black': ('#3a3a3a', '#000'), 'orange': ('#f28c1b', '#a85a00'),
          'green': ('#2fa84f', '#17692d'), 'blue': ('#2f7fe0', '#174f96'), 'yellow': ('#f4cf1f', '#8f7600'),
          'purple': ('#8e55d6', '#55298f'), 'white': ('#f4f4f4', '#777'), 'brown': ('#9a5b2c', '#5a3012'),
          'grey': ('#a5a8ac', '#5f6266'), 'pink': ('#ee7fb4', '#a83c72')}
CYCLE = ['orange', 'green', 'blue', 'yellow', 'purple', 'brown', 'pink', 'grey', 'white']
TXT = {'en': {'button': 'button', 'jump': 'Both voltage jumpers on {}', 'jump2': 'Voltage jumpers: V1 on {}, V2 on {}',
              'rgbk': 'RGB LED (common cathode)', 'rgba': 'RGB LED (common anode)',
              'longk': 'longest leg = − (GND)', 'longa': 'longest leg = +', 'led': 'long leg = +'},
       'el': {'button': 'κουμπί', 'jump': 'Και τα δύο jumper τάσης στα {}', 'jump2': 'Jumper τάσης: V1 στα {}, V2 στα {}',
              'rgbk': 'RGB LED (κοινής καθόδου)', 'rgba': 'RGB LED (κοινής ανόδου)',
              'longk': 'μακρύτερο πόδι = − (GND)', 'longa': 'μακρύτερο πόδι = +', 'led': 'μακρύ πόδι = +'}}
ANALOG = {'0', '1', '2', '3', '4', '10'}
OUTPUTS = {'servo', 'led', 'traffic_light', 'buzzer', 'relay'}
MATRIX = {'3', '4', '6', '7', '9', '10'}

errors, warnings = [], []
def err(m): errors.append(m)
def warn(m):
    if m not in warnings: warnings.append(m)
def die():
    for e in errors: print('ERROR:', e)
    sys.exit(1)

# ------------------------------------------------------------------ drawing helpers
out, bounds = [], [SX, 30, SHR, SY + 700]
def a(s): out.append(s)
def grow(x0, y0, x1, y1):
    bounds[0] = min(bounds[0], x0); bounds[1] = min(bounds[1], y0)
    bounds[2] = max(bounds[2], x1); bounds[3] = max(bounds[3], y1)
def rect(x, y, w, h, f, r=0, e=''): a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" {e}/>')
def circ(x, y, r, f, e=''): a(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" {e}/>')
def tw(s, size): return len(s) * size * .6
def text(x, y, s, size=13, f='#222', anchor='middle', w=600):
    a(f'<text x="{x}" y="{y}" font-size="{size}" fill="{f}" text-anchor="{anchor}" font-weight="{w}">{escape(s)}</text>')
    n = tw(s, size); lo = x - (n / 2 if anchor == 'middle' else n if anchor == 'end' else 0); grow(lo, y - size, lo + n, y + 4)
def stroke(d, c, w=6, dw=10):
    a(f'<path d="{d}" fill="none" stroke="{c[1]}" stroke-width="{dw}" stroke-linecap="round" stroke-linejoin="round"/>'
      f'<path d="{d}" fill="none" stroke="{c[0]}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
def path(pts, r=14):
    pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
    d = f'M{pts[0][0]} {pts[0][1]}'
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1:i + 2]
        l1 = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5; l2 = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** .5; q = min(r, l1 / 2, l2 / 2)
        d += f' L{x1 - (x1 - x0) * q / l1:.1f} {y1 - (y1 - y0) * q / l1:.1f} Q{x1} {y1} {x1 + (x2 - x1) * q / l2:.1f} {y1 + (y2 - y1) * q / l2:.1f}'
    for p in pts: grow(p[0] - 10, p[1] - 10, p[0] + 10, p[1] + 10)
    return d + f' L{pts[-1][0]} {pts[-1][1]}'
def tag(x, y, s, color):
    dark = color in ('yellow', 'white', 'pink', 'grey'); w = 14 + 9 * len(s)
    fill = COLORS[color][0] if dark else {'black': '#222', 'orange': '#c96a00', 'green': '#1f8a3b', 'red': '#c41818'}.get(color, COLORS[color][0])
    rect(x - w / 2, y - 12, w, 24, fill, 7, 'stroke="#fff" stroke-width="2"'); text(x, y + 5, s, 14, '#222' if dark else '#fff', w=700)
def pill(x, y, s):
    w = 16 + 8.6 * len(s); rect(x - w / 2, y - 12, w, 24, '#fff', 6, 'stroke="#999"'); text(x, y + 5, s, 14)

# ------------------------------------------------------------------ breadboard geometry
BY = 1110
def col(n): return 152 + P * (n - 1)
def parse_hole(name):
    m = re.fullmatch(r'([TB][+-]|[A-J])(\d+)', str(name))
    if not m: err(f'"{name}" is not a breadboard hole (use A1-J30, or T+2 T-2 B+2 B-2 for the rails)'); die()
    k, c = m[1], int(m[2])
    if not 1 <= c <= 30: err(f'{name}: columns go from 1 to 30'); die()
    if len(k) == 2 and c not in RAILCOLS: err(f'{name}: the rails have no hole at column {c}; use {k}{c + 1}'); die()
    return k, c
def hole(name):
    k, c = parse_hole(name); return col(c), BY + (RAILS[k] if len(k) == 2 else ROWS[k])
def strip(name):
    k, c = parse_hole(name); return k if len(k) == 2 else ('top' if k in 'FGHIJ' else 'bot') + str(c)

# ------------------------------------------------------------------ electrical net
class Net:
    def __init__(s): s.p = {}
    def f(s, x):
        s.p.setdefault(x, x)
        while s.p[x] != x: x = s.p[x]
        return x
    def u(s, x, y): s.p[s.f(x)] = s.f(y)

def ohms(v):
    m = re.fullmatch(r'\s*([\d.]+)\s*([kKM]?)\s*(?:Ω|ohm|ohms)?\s*', str(v))
    if not m: err(f'resistor value "{v}" not understood (use 220, 10k, 4.7k)'); die()
    return float(m[1]) * {'': 1, 'k': 1e3, 'K': 1e3, 'M': 1e6}[m[2]]
def bands(v):
    n = ohms(v); e = 0
    while n >= 99.5: n /= 10; e += 1
    while n < 10: n *= 10; e -= 1
    c = ['#111', '#8a4a14', '#d62828', '#f57c14', '#f2d31b', '#2f9e44', '#2563c9', '#8e44c9', '#8a8d91', '#fafafa']
    n = round(n); return [c[n // 10], c[n % 10], c[e] if e >= 0 else '#c9a227', '#c9a227']

# ------------------------------------------------------------------ shield pins
class Pin:
    """One physical pin on the shield."""
    def __init__(s, kind, name, x, y, side, net, header=False):
        s.kind, s.name, s.x, s.y, s.side, s.net, s.header = kind, name, x, y, side, net, header
        s.key = (x, y)
def shield_pin(ref, side='L', used=()):
    ref = str(ref).strip(); m = re.fullmatch(r'(\w+)@(I2C|SPI)', ref)
    if m:
        lst, off = (I2C, 0) if m[2] == 'I2C' else (SPI, 5)
        n = m[1].lstrip('P') if m[1].startswith('P') else m[1]; n = {'GND': 'G', 'V': 'V2'}.get(n, n)
        if n not in lst: err(f'{ref}: that header has {", ".join(lst)}'); die()
        return Pin('H', ref, SX + 524, R0 + (off + lst.index(n)) * P, 'R', {'G': 'GND', 'V2': 'V2'}.get(n, 'P' + n), True)
    m = re.fullmatch(r'P(\d+)', ref)
    if m:
        n = m[1]
        if n in LEFT: return Pin('S', ref, SX + 64, R0 + LEFT.index(n) * P, 'L', ref)
        if n in RIGHT: return Pin('S', ref, SX + 403, R0 + RIGHT.index(n) * P, 'R', ref)
        err(f'{ref} is not on the shield (P0-P16, P19, P20)'); die()
    m = re.fullmatch(r'(G|GND|V|V1|V2)(?:@(\d+|NC))?', ref)
    if not m: err(f'"{ref}" is not a shield pin (use P0, GND, V, G@8, V@9, 20@I2C ...)'); die()
    k = m[1][0]
    if m[1] == 'V1': side = 'L'
    if m[1] == 'V2': side = 'R'
    def mk(n):
        s = 'L' if n in LEFT else 'R'
        return Pin(k, m[1], SX + SX_COL[s + k], R0 + (LEFT if s == 'L' else RIGHT).index(n) * P, s, 'GND' if k == 'G' else ('V1' if s == 'L' else 'V2'))
    if m[2]:
        if m[2] not in LEFT + RIGHT: err(f'{ref}: no such row'); die()
        return mk(m[2])
    for n in reversed(LEFT if side == 'L' else RIGHT):          # automatic: lowest free row
        p = mk(n)
        if k == 'G' and (SX + SX_COL[p.side + 'V'], p.y) in used: continue      # keeps G clear of the V wire
        if p.key not in used and exit_slot(p, dry=True) is not None: return p
    err(f'no free {k} pin left on the {"left" if side == "L" else "right"} side; share a rail'); die()

slots = {'L': [], 'R': []}
def exit_slot(p, half=4.5, dry=False):
    """y at which a wire can leave the board without running over other pins or wires."""
    if p.header: c = [p.y]
    elif p.side == 'L' and p.kind == 'G': c = [p.y, p.y - 12, p.y + 12]
    else: c = [p.y - 12, p.y + 12]
    if half > 5: c = [p.y] if p.side == 'L' else [p.y - 12]
    for y in c:
        if all(abs(y - q) >= half + h - 1.6 for q, h in slots[p.side]):
            if not dry: slots[p.side].append((y, half))
            return y
    return None

# ------------------------------------------------------------------ static artwork
Y = '#f3dc4b'
def header_pin(x, y, c):
    rect(x - 11, y - 11, 22, 22, c, 4, 'stroke="#000" stroke-opacity=".35"'); rect(x - 3.5, y - 3.5, 7, 7, '#e9e9e9', 1, 'stroke="#555" stroke-width=".8"')
def draw_microbit():
    x, y, w = SX + 28, 30, 492
    rect(x, y, w, 400, '#15171a', 22)
    for bx, l in ((x + 50, 'A'), (x + w - 50, 'B')):
        rect(bx - 25, y + 150, 50, 50, '#b9bcc4', 5); circ(bx, y + 175, 14, '#26282c'); text(bx, y + 140, l, 17, '#fff', w=700)
    for i in range(5):
        for j in range(5): rect(x + w / 2 - 92 + i * 42, y + 92 + j * 38, 16, 9, '#ff4a3d', 2)
    rect(x + w / 2 - 36, y + 26, 72, 30, 'none', 15, 'stroke="#d9b64a" stroke-width="5"')
    for i, l in enumerate(['0', '1', '2', '3V', 'GND']):
        cx = x + 42 + i * (w - 84) / 4; circ(cx, y + 334, 17, 'none', 'stroke="#e2b93b" stroke-width="7"'); text(cx, y + 306, l, 14, '#fff')
def draw_shield(volt):
    rect(SX, SY, 548, 654, '#1d1f22', 16); rect(SX, SY - 8, 548, 226, '#0c0d0e', 5, 'stroke="#33363a" stroke-width="2"'); rect(SX + 14, SY + 6, 520, 12, '#26292c', 3)
    for i in range(40): rect(SX + 32 + i * 12.2, SY + 150, 4, 40 + (i % 2) * 14, '#c9ccd0', 1)
    rect(SX, SY + 220, 548, 3, '#e8cf3a')
    for hx, hy in ((29, 262), (519, 262), (29, 624), (519, 624)): circ(SX + hx, SY + hy, 15, '#fff')
    text(SX + 234, SY + 268, 'Sensor Shield V2', 22, Y)
    colr = {'G': '#3b3e42', 'V': '#d13a3a', 'S': '#efc93a'}
    for s, pins in (('L', LEFT), ('R', RIGHT)):
        for k in 'GVS':
            x = SX + SX_COL[s + k]; text(x, SY + 293, k if k != 'V' else ('V1' if s == 'L' else 'V2'), 14, Y)
            for i in range(10): header_pin(x, R0 + i * P, colr[k])
        for i, p in enumerate(pins):
            text(SX + (SX_COL['LS'] + 18 if s == 'L' else SX_COL['RS'] - 18), R0 + i * P + 5, p, 14, Y, 'start' if s == 'L' else 'end')
    text(SX + 518, SY + 293, 'I2C', 12, Y); text(SX + 518, R0 + 4.15 * P, 'SPI', 12, Y)
    for lst, off in ((I2C, 0), (SPI, 5)):
        for i, p in enumerate(lst): header_pin(SX + 524, R0 + (off + i) * P, '#efc93a'); text(SX + 508, R0 + (off + i) * P + 5, p, 11, Y, 'end')
    for i, p in enumerate(['V1', 'G', 'RX', 'TX']): header_pin(SX + 16 + i * P, R0 + 10.2 * P, '#efa92a'); text(SX + 16 + i * P, R0 + 10.2 * P + 25, p, 10, Y)
    for cx in (180, 276):
        rect(SX + cx - 12, SY + 330, 48, 56, '#33373c', 3); rect(SX + cx + 36, SY + 342, 16, 32, '#c9ccd0', 2)
        for k in range(3): rect(SX + cx - 28, SY + 336 + k * 17, 16, 9, '#c9ccd0', 1)
    for cx in (150, 200, 252, 302): rect(SX + cx, SY + 410, 34, 18, '#c79b55', 2); rect(SX + cx, SY + 410, 8, 18, '#dadada', 1); rect(SX + cx + 26, SY + 410, 8, 18, '#dadada', 1)
    rect(SX + 124, SY + 592, 96, 66, '#c4c7cb', 7, 'stroke="#85888d" stroke-width="2"'); rect(SX + 140, SY + 620, 64, 22, '#77797d', 4); text(SX + 172, SY + 584, 'USB 5V', 12, Y)
    rect(SX + 258, SY + 510, 96, 146, '#0a0a0b', 9, 'stroke="#44474b" stroke-width="2"'); rect(SX + 276, SY + 516, 60, 98, '#24262a', 12); text(SX + 306, SY + 502, '7–9V', 12, Y)
    for y, k in ((590, 'V2'), (616, 'V1')):
        rect(SX + 393, SY + y - 12, 74, 24, '#0a0a0b', 3)
        for x in (406, 430, 454): rect(SX + x - 3.5, SY + y - 3.5, 7, 7, '#e9e9e9', 1)
        x = 419 if volt[k] == '3V3' else 395
        rect(SX + x, SY + y - 10, 46, 20, '#35c98f', 4, 'stroke="#0d6b47" stroke-width="1.5"'); rect(SX + x + 18, SY + y - 3, 10, 6, '#0f3d2b', 1)
    text(SX + 430, SY + 573, 'V2', 12, Y); text(SX + 430, SY + 643, 'V1', 12, Y); text(SX + 387, SY + 608, '5V', 12, Y, 'end'); text(SX + 471, SY + 608, '3V3', 12, Y, 'start')
def draw_breadboard(used):
    rect(BX, BY, 784, 482, '#dcdcdb', 6, 'stroke="#bdbdbb" stroke-width="1.5"'); grow(BX, BY, BX + 784, BY + 482)
    rect(BX, BY + 226, 784, 28, '#c9c8c5')
    for y in (82, 400): rect(BX, BY + y, 784, 2, '#bcbbb8')
    for y, c in ((14, '#d62828'), (70, '#2a3bd0'), (412, '#d62828'), (468, '#2a3bd0')): rect(BX + 16, BY + y - 1, 752, 2, c)
    for y, s, c in ((30, '+', '#d62828'), (54, '−', '#2a3bd0'), (428, '+', '#d62828'), (452, '−', '#2a3bd0')):
        text(BX + 16, BY + y + 6, s, 17, c, w=700); text(BX + 768, BY + y + 6, s, 17, c, w=700)
    def dh(x, y, on):
        if on: circ(x, y, 9.5, '#8fdc95', 'opacity=".85"')
        else: circ(x + .6, y + .8, 7.5, '#efefee')
        circ(x, y, 4.3, '#1f5a2b' if on else '#333')
    for k, y in RAILS.items():
        for c in RAILCOLS: dh(col(c), BY + y, k in used)
    for r, y in ROWS.items():
        text(BX + 22, BY + y + 4, r, 11, '#8c8c8a'); text(BX + 762, BY + y + 4, r, 11, '#8c8c8a')
        for c in range(1, 31): dh(col(c), BY + y, strip(f'{r}{c}') in used)
    for c in (1, 5, 10, 15, 20, 25, 30): text(col(c), BY + 97, str(c), 10, '#8c8c8a'); text(col(c), BY + 394, str(c), 10, '#8c8c8a')

# ------------------------------------------------------------------ parts that sit on the breadboard
def draw_resistor(h1, h2, value):
    (x1, y1), (x2, y2) = hole(h1), hole(h2)
    import math
    ln = math.hypot(x2 - x1, y2 - y1); ang = math.degrees(math.atan2(y2 - y1, x2 - x1)); body = min(62, ln - 16); b = (ln - body) / 2
    a(f'<g transform="translate({x1} {y1}) rotate({ang:.2f})"><path d="M0 0 H{ln:.1f}" stroke="#8d9093" stroke-width="5" stroke-linecap="round"/>'
      f'<rect x="{b:.1f}" y="-8.5" width="{body:.1f}" height="17" rx="6" fill="#dfbd7e" stroke="#a5834a"/>')
    for q, c in zip((.15, .33, .51, .78), bands(value)): rect(round(b + q * body, 1), -8.5, 6, 17, c)
    a('</g>')
def draw_hanging(legs, body, color, badges):
    """LED-like part: legs in the lower rows, body hanging below them."""
    pts = [hole(h) for h in legs]; ymax = max(y for _, y in pts); cx = (min(x for x, _ in pts) + max(x for x, _ in pts)) / 2
    low = ymax >= BY + 340                       # rows A/B: hang outside the board
    yb = BY + 505 if low else ymax + 62; n = len(pts)
    for i, (x, y) in enumerate(pts):
        x2 = cx + (i - (n - 1) / 2) * (14 if n > 2 else 18); d = f'M{x} {y} V{yb - 75 if low else y + 14} L{x2} {yb - 29 if low else yb - 14} V{yb}'
        a(f'<path d="{d}" fill="none" stroke="#7d7f82" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/><path d="{d}" fill="none" stroke="#b4b6b9" stroke-width="3" stroke-linecap="round"/>')
    if body == 'led':
        w = 31 if n > 2 else 22
        a(f'<path d="M{cx - w} {yb + 7} V{yb + 40} A{w} {w} 0 0 0 {cx + w} {yb + 40} V{yb + 7} Z" fill="{color}" fill-opacity=".9" stroke="#7f858b" stroke-width="2"/>')
        rect(cx - w - 6, yb - 5, 2 * w + 12, 14, color if color[0] == '#' else '#eef1f4', 4, 'stroke="#7f858b" stroke-width="2"'); grow(cx - 40, yb, cx + 40, yb + 78)
    else:                                          # light sensor
        circ(cx, yb + 20, 23, '#d9a35c', 'stroke="#8a5a20" stroke-width="2"'); grow(cx - 26, yb, cx + 26, yb + 48)
        a(f'<path d="M{cx - 14} {yb + 9} h28 v7 h-28 v7 h28 v7 h-28" fill="none" stroke="#7a2f13" stroke-width="3"/>')
    if badges:
        for (x, y), (t, c) in zip(pts, badges):
            by = BY + 414 if low else y + 22; circ(x, by, 10.5, c, 'stroke="#fff" stroke-width="1.5"'); text(x, by + 4.5, t, 13, '#fff', w=700)
    return cx, yb
def draw_button(pins):
    xs = [hole(h)[0] for h in pins]; ys = [hole(h)[1] for h in pins]; cx = (min(xs) + max(xs)) / 2; cy = (min(ys) + max(ys)) / 2; hw = (max(xs) - min(xs)) / 2 + 7
    for h in pins: x, y = hole(h); rect(x - 4, min(y, cy), 8, abs(y - cy) + 3, '#a9acb0', 2)
    rect(cx - hw, cy - 29, 2 * hw, 58, '#2b2d30', 5); rect(cx - hw + 4, cy - 25, 2 * hw - 8, 50, '#a3a6aa', 4)
    for dx in (-1, 1):
        for dy in (-18, 18): circ(cx + dx * (hw - 11), cy + dy, 3.5, '#222')
    circ(cx, cy, 17, '#e23232', 'stroke="#8d1414" stroke-width="2"'); return cx, cy
def draw_block(kind, pins, label):
    pts = [hole(h) for h in pins]; x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts); y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if kind == 'potentiometer':
        rect(cx - 36, y1 + 11, 72, 72, '#2a64b8', 6, 'stroke="#173c73" stroke-width="2"'); circ(cx, y1 + 47, 25, '#e9e9e9', 'stroke="#8b8e92" stroke-width="2"'); rect(cx - 3, y1 + 24, 6, 24, '#444', 2)
        for x, y in pts: rect(x - 3.5, y - 2, 7, 15, '#b4b6b9', 2)
        return cx, y1 + 97
    if kind == 'buzzer':
        circ(cx, cy, max(34, (x1 - x0) / 2 + 14), '#1b1c1e', 'stroke="#000" stroke-width="2"'); circ(cx, cy, 8, '#5a5d61'); text(x0 - 0, cy + 6, '+', 18, '#fff'); return cx, cy + 50
    rect(x0 - 12, y0 - 12 if y1 > y0 else y0 + 11, x1 - x0 + 24, y1 - y0 + 24 if y1 > y0 else 44, '#26282b', 5, 'stroke="#000"')
    for x, y in pts: rect(x - 4, y - 4, 8, 14 if y1 == y0 else 8, '#c9ccd0', 1)
    text(cx, cy + 5 if y1 > y0 else y0 + 38, label or 'IC', 13, '#fff'); return cx, y1 + 70

# ------------------------------------------------------------------ plug-in modules beside the shield
SIZES = {'servo': (120, 128), 'ultrasonic': (176, 100), 'lcd': (240, 130), 'oled': (130, 116)}
def draw_module(kind, cx, y, pins, name):
    w, h = SIZES.get(kind, (116, 122)); w = max(w, len(pins) * P + 28); x = cx - w / 2
    base = {'servo': '#2a64b8', 'ultrasonic': '#1f6fb5', 'lcd': '#1f7a45'}.get(kind, '#1d1f22')
    rect(x, y, w, h, base, 9, 'stroke="#000" stroke-opacity=".5" stroke-width="2"'); grow(x, y - 20, x + w, y + h + 30)
    for i, p in enumerate(pins):
        px = cx + (i - (len(pins) - 1) / 2) * P; rect(px - 10, y - 12, 20, 24, '#111', 3); text(px, y + 26, p, 11 if len(p) < 3 else 8.5, '#fff', w=700)
    c, m = cx, y + h / 2 + 18
    if kind == 'led' or kind.startswith('led:'):
        f = {'red': '#ff5147', 'green': '#46d160', 'blue': '#4d8dff', 'yellow': '#ffd43b', 'white': '#f6f6f6'}.get(kind[4:], '#ff5147'); circ(c, m, 21, f, 'stroke="#fff" stroke-opacity=".6" stroke-width="3"'); circ(c - 6, m - 7, 5, '#fff', 'opacity=".7"')
    elif kind == 'traffic_light':
        for i, f in enumerate(('#ff4a3d', '#ffd43b', '#46d160')): circ(c + (i - 1) * 32, m, 13, f, 'stroke="#fff" stroke-opacity=".5" stroke-width="2"')
    elif kind == 'buzzer': circ(c, m, 27, '#050505', 'stroke="#555" stroke-width="3"'); circ(c, m, 6, '#777')
    elif kind == 'button': rect(c - 25, m - 25, 50, 50, '#b9bcc4', 6); circ(c, m, 16, '#e23232', 'stroke="#8d1414" stroke-width="2"')
    elif kind == 'potentiometer': circ(c, m, 27, '#d7d9dc', 'stroke="#777" stroke-width="3"'); rect(c - 3, m - 25, 6, 24, '#333', 2)
    elif kind == 'light': circ(c, m, 23, '#d9a35c', 'stroke="#8a5a20" stroke-width="2"'); a(f'<path d="M{c - 13} {m - 11} h26 v7 h-26 v7 h26 v7 h-26" fill="none" stroke="#7a2f13" stroke-width="3"/>')
    elif kind == 'temperature': rect(c - 6, m - 28, 12, 40, '#fff', 6); circ(c, m + 14, 12, '#ff4a3d', 'stroke="#fff" stroke-width="4"'); rect(c - 2.5, m - 12, 5, 24, '#ff4a3d')
    elif kind == 'dht': rect(c - 26, m - 28, 52, 54, '#3f9ad6', 5); [rect(c - 18 + i * 14, m - 20 + j * 13, 8, 7, '#1c5b85', 1) for i in range(3) for j in range(3)]
    elif kind == 'pir': circ(c, m, 28, '#f3f3ef', 'stroke="#b9b9b3" stroke-width="2"'); a(f'<path d="M{c - 26} {m} h52 M{c} {m - 26} v52 M{c - 18} {m - 18} l36 36 M{c + 18} {m - 18} l-36 36" stroke="#cfcfc8" stroke-width="2"/>')
    elif kind == 'sound': circ(c, m, 20, '#c9ccd0', 'stroke="#777" stroke-width="3"'); circ(c, m, 12, '#222')
    elif kind == 'obstacle': circ(c - 16, m, 11, '#e8ecff', 'stroke="#999" stroke-width="2"'); circ(c + 16, m, 11, '#222', 'stroke="#999" stroke-width="2"')
    elif kind == 'relay': rect(c - 28, m - 24, 56, 46, '#2f7fe0', 4); text(c, m + 4, 'RELAY', 12, '#fff')
    elif kind == 'soil': rect(c - 22, m - 26, 12, 56, '#d9b64a', 5); rect(c + 10, m - 26, 12, 56, '#d9b64a', 5)
    elif kind == 'ultrasonic': [(circ(c + d, y + 62, 28, '#c9ccd0', 'stroke="#7d8084" stroke-width="3"'), circ(c + d, y + 62, 18, '#3a3d41')) for d in (-48, 48)]
    elif kind == 'servo': circ(c, m + 4, 24, '#1b4687'); rect(c - 6, m - 24, 12, 60, '#f4f4f4', 6); circ(c, m + 4, 5, '#888')
    elif kind == 'lcd': rect(x + 16, y + 40, w - 32, 72, '#2b56d8', 4, 'stroke="#111" stroke-width="5"'); text(c, y + 72, 'Hello', 16, '#fff'); text(c, y + 96, 'micro:bit', 16, '#fff')
    elif kind == 'oled': rect(x + 14, y + 38, w - 28, 62, '#05070a', 4, 'stroke="#666" stroke-width="2"'); text(c, y + 75, 'OLED', 17, '#7fd3ff')
    else: rect(c - 26, m - 20, 52, 40, '#3a3d42', 5, 'stroke="#777"'); circ(c, m, 8, '#c9ccd0')
    if name: text(cx, y + 154, name, 16)

# ------------------------------------------------------------------ main
def main():
    global BY
    ap = argparse.ArgumentParser(); ap.add_argument('spec'); ap.add_argument('-o', '--out'); args = ap.parse_args()
    spec = json.load(open(args.spec, encoding='utf-8')); base = args.out or re.sub(r'\.json$', '', args.spec)
    T = TXT[spec.get('lang', 'en')]
    volt = {'V1': '3V3', 'V2': '3V3', **spec.get('voltage', {})}
    for k, v in volt.items():
        if k not in ('V1', 'V2') or v not in ('3V3', '5V'): err('voltage must look like {"V1": "3V3", "V2": "5V"}'); die()
    wires, parts, modules = spec.get('wires', []), spec.get('parts', []), spec.get('modules', [])
    board = bool(wires or parts); net, closed, taken = Net(), Net(), {}
    def join(x, y): net.u(x, y); closed.u(x, y)
    ends = {}                                       # strip -> things attached
    def use(h, who):
        parse_hole(h)
        if h in taken: err(f'hole {h} is used twice: {taken[h]} and {who}')
        taken[h] = who; ends.setdefault(strip(h), []).append(who); return strip(h)
    used_pins = {}
    def claim(p, who):
        if p.key in used_pins: err(f'shield pin {p.name} is used twice: {used_pins[p.key]} and {who}')
        used_pins[p.key] = who
    isbb = lambda s: bool(re.fullmatch(r'([TB][+-]|[A-J])\d+', str(s)))

    # --- collect modules first (their rows are fixed), then explicit pins, then automatic ones
    mods, report = [], []
    for m in modules:
        name = m.get('name', m.get('type', 'module'))
        if 'signal' in m:
            p = shield_pin(m['signal'])
            if p.header: err(f'{name}: "signal" needs a G/V/S row such as P0'); die()
            i = (LEFT if p.side == 'L' else RIGHT).index(p.name[1:]); y = R0 + i * P
            for k in 'GVS': claim(Pin(k, m['signal'], SX + SX_COL[p.side + k], y, p.side, ''), name)
            e = exit_slot(p, 8.5)
            if e is None: err(f'{name}: row {p.name} is crowded; move it or a neighbouring wire'); die()
            v = 'V1' if p.side == 'L' else 'V2'; join(f'{name}.S', p.name); join(f'{name}.V', v); join(f'{name}.G', 'GND')
            mods.append(dict(m, name=name, side=p.side, y=e, row=y, plug=True, labels=m.get('labels', ['G', 'V', 'S'])))
            report.append((f'{p.name} row (G, {v}, S)', f'{name}: G, V, S', '3-pin cable'))
            if volt[v] == '5V' and m.get('type', '').split(':')[0] not in OUTPUTS and not m.get('output'):
                warn(f'{name} is powered from {v} at 5V: if it is a sensor, its signal can put 5V on {p.name} and damage the micro:bit. Use 3V3, or add "output": true if it only receives a signal.')
        else: mods.append(dict(m, name=name, plug=False))
    pend = []
    for w in wires:
        f, t = w['from'], w['to']
        if isbb(f) and not isbb(t): f, t = t, f
        if not isbb(t): err(f'wire {w}: one end must be a breadboard hole'); die()
        pend.append(dict(w, f=f, t=t, link=isbb(f)))
    todo = [('w', w, w['f']) for w in pend if not w['link']] + [('m', (m, i), r) for m in mods if not m['plug'] for i, (_, r) in enumerate(m['pins'])]
    auto = lambda r: bool(re.fullmatch(r'GND|G|V|V1|V2', str(r)))
    todo.sort(key=lambda t: (auto(t[2]), str(t[2])[0] != 'V'))
    pinof = {}
    for kind, obj, ref in todo:
        side = 'L'
        if kind == 'w': side = obj.get('side', 'L')
        else:
            sig = [shield_pin(r) for _, r in obj[0]['pins'] if not auto(r)]
            if not sig: err(f'{obj[0]["name"]}: needs at least one signal pin'); die()
            side = sig[0].side
            if any(s.side != side for s in sig): err(f'{obj[0]["name"]}: its signal pins must all be on the same side of the shield (P0-P9 left, P10-P20 right)'); die()
            obj[0]['side'] = side
        p = shield_pin(ref, side, used_pins); who = f'wire to {obj["t"]}' if kind == 'w' else obj[0]['name']; claim(p, who); p.exit = exit_slot(p)
        if p.exit is None: err(f'{ref}: no room for this wire next to its neighbours; use another pin or row'); die()
        pinof[id(obj) if kind == 'w' else (id(obj[0]), obj[1])] = p
    n = iter(CYCLE * 9); taken_col = {q.get('color') for q in pend + mods}
    def fresh():
        c = next(n)
        while c in taken_col and len(taken_col & set(CYCLE)) < len(CYCLE): c = next(n)
        return c
    def colour(p, want):
        if want: 
            if want not in COLORS: err(f'colour "{want}" unknown; use {", ".join(COLORS)}'); die()
            return want
        if p.net == 'GND': return 'black'
        if p.net in ('V1', 'V2'): return 'red'
        return fresh()
    lab = lambda p: 'GND' if p.net == 'GND' else volt[p.net] if p.net in volt else p.net

    # --- breadboard wiring
    sw = []
    for w in pend:
        if w['link']: join(use(w['f'], f'wire {w["f"]}-{w["t"]}'), use(w['t'], f'wire {w["f"]}-{w["t"]}')); w['color'] = w.get('color') or ('black' if '-' in w['f'] + w['t'] else 'red' if '+' in w['f'] + w['t'] else fresh()); report.append((w['f'], w['t'], w['color']))
        else:
            p = pinof[id(w)]; join(p.net, use(w['t'], f'wire from {p.name}')); w['color'] = colour(p, w.get('color')); sw.append((w, p))
            row = (LEFT if p.side == 'L' else RIGHT)[round((p.y - R0) / P)] if not p.header else ''
            report.append((lab(p) if p.kind == 'S' or p.header else f'{p.kind}{"" if p.kind == "G" else p.net[1]} (row {row})', w['t'], w['color']))

    # --- parts
    leds, nparts = [], []
    for i, q in enumerate(parts):
        t = q['type']; who = q.get('name') or f'{t} {i + 1}'
        if t in ('resistor', 'ldr', 'buzzer', 'potentiometer', 'part'):
            pins = q['pins']; ss = [use(h, who) for h in pins]
            if t == 'resistor': ohms(q['value'])
            if len(set(ss)) < len(ss): err(f'{who}: two of its legs are in the same connected column, so it is shorted')
            nparts.append((who, t, ss))
        elif t in ('led', 'rgb_led'):
            d = q['pins']; ss = {k: use(h, who) for k, h in d.items()}
            if len(set(ss.values())) < len(ss): err(f'{who}: two of its legs are in the same connected column')
            if t == 'led' and set(d) != {'+', '-'}: err(f'{who}: an led needs pins "+" and "-"'); die()
            if t == 'rgb_led' and (not {'R', 'G', 'B'} <= set(d) or len(d) != 4): err(f'{who}: an rgb_led needs R, G, B and "-" (or "+")'); die()
            leds.append((who, t, ss)); nparts.append((who, t, list(ss.values())))
        elif t == 'button':
            if len(q['pins']) != 4: err(f'{who}: give the 4 legs, e.g. ["F24","F26","E24","E26"]'); die()
            by = {}
            for h in q['pins']: by.setdefault(parse_hole(h)[1], []).append(use(h, who))
            if len(by) != 2 or any(len(v) != 2 or v[0] == v[1] for v in by.values()): err(f'{who}: put it across the middle gap, with legs in rows E and F of two columns')
            else:
                x, y = by.values(); join(*x); join(*y); closed.u(x[0], y[0]); nparts.append((who, t, [x[0], y[0]]))
        else: err(f'unknown part type "{t}"'); die()
    for m in mods:
        if not m['plug']:
            
            ps = [pinof[(id(m), i)] for i in range(len(m['pins']))]
            if any(volt.get(p.net) == '5V' for p in ps) and any(p.kind == 'S' for p in ps) and not m.get('output'):
                warn(f'{m["name"]} is powered at 5V: a signal it sends back (such as Echo) can put 5V on the micro:bit. Use a 3.3V version, or two resistors as a voltage divider.')
            for i, (l, r) in enumerate(m['pins']): p = ps[i]; join(f'{m["name"]}.{l}', p.net); report.append((p.name if '@' in p.name else lab(p), f'{m["name"]}: {l}', 'wire'))

    # --- electrical checks
    sup = ['GND', 'V1', 'V2']; sigs = sorted({p.net for p in pinof.values() if p.net[0] == 'P'} | {m['signal'] for m in mods if m['plug']})
    for x in sup + sigs: net.f(x); closed.f(x)
    for N, how in ((net, ''), (closed, ' when a button is pressed')):
        for v in ('V1', 'V2'):
            if N.f(v) == N.f('GND'): err(f'short circuit: {volt[v]} is connected to GND{how}')
        if volt['V1'] != volt['V2'] and N.f('V1') == N.f('V2'): err(f'V1 and V2 are joined but set to different voltages{how}')
        for i, s in enumerate(sigs):
            for v in ('V1', 'V2'):
                if N.f(s) == N.f(v):
                    if volt[v] == '5V': err(f'{s} gets 5V{how}: this can damage the micro:bit. Set {v} to 3V3.')
                    elif not how: err(f'{s} is connected straight to {volt[v]}')
            if not how and N.f(s) == N.f('GND'): err(f'{s} is connected straight to GND')
            for s2 in sigs[i + 1:]:
                if N.f(s) == N.f(s2): (err if not how else warn)(f'{s} and {s2} are connected together{how}')
        if errors: break
    groups = {}
    for who, _, ss in nparts:
        for s in ss: groups.setdefault(net.f(s), set()).add(who)
    hot = {net.f(x) for x in sup + sigs}
    for who, t, ss in nparts:
        for s in ss:
            if net.f(s) not in hot and len(groups[net.f(s)]) < 2: warn(f'{who}: the leg in column {re.sub("[a-zT+-]", "", s) or s} is not connected to anything')
    for who, t, ss in leds:
        com = net.f(ss.get('-', ss.get('+')))
        for k, s in ss.items():
            if k in ('+', '-') and t == 'rgb_led': continue
            other = ss['-'] if t == 'led' and k == '+' else None
            if t == 'led' and k == '-': continue
            if net.f(s) in hot and (com if t == 'rgb_led' else net.f(other)) in hot: warn(f'{who}: no resistor in series{"" if t == "led" else " with " + k}; add 100-330 ohm')
    for who, t, ss in nparts:
        for s in sigs:
            if t in ('potentiometer', 'ldr') and s[1:] not in ANALOG and net.f(s) in [net.f(x) for x in ss]: warn(f'{who}: {s} cannot read analog values; use P0, P1 or P2')
    for s in sigs:
        n_ = s[1:]
        if n_ in ('5', '11'): warn(f'{s} is shared with micro:bit button {"A" if n_ == "5" else "B"}')
        if n_ in MATRIX: warn(f'{s} is shared with the LED screen; turn the screen off in the program (led enable false) or use P0, P1, P2, P8, P12-P16')
    for q in mods + parts:
        if q.get('analog') and q.get('signal', 'P0')[1:] not in ANALOG: err(f'{q.get("name")}: {q["signal"]} cannot read analog values; use P0, P1, P2, P3, P4 or P10')
    if errors: die()

    # --- lanes from the shield down to the breadboard
    chan = [(w, p) for w, p in sw if p.side == 'R' or hole(w['t'])[0] > SX - 24]; BY = 1110 + max(0, len(chan) - 1) * 16
    lanes, routes = {'L': [], 'R': []}, []
    for w, p in sw:
        if (w, p) not in chan: lanes['L'].append(hole(w['t'])[0]); w['lane'] = lanes['L'][-1]
    for s in 'LR':
        x = SX - 28 if s == 'L' else SHR + 28
        for w, p in sorted((c for c in chan if c[1].side == s), key=lambda c: -c[1].exit):
            while any(abs(x - q) < 20 for q in lanes[s]): x += -4 if s == 'L' else 4
            lanes[s].append(x); w['lane'] = x
    order = sorted(chan, key=lambda c: abs(c[0]['lane'] - (SX + 274)))
    for i, (w, p) in enumerate(order): w['chan'] = 1068 + i * 16
    drops = []
    for w, p in sw:
        hx, hy = hole(w['t']); drops.append((hx, w.get('chan', p.exit), hy, w['t'])); e = [(p.x, p.y)]
        if p.exit != p.y: e.append((p.x + (-12 if p.side == 'L' else 12), p.exit))
        e.append((w['lane'], p.exit))
        if 'chan' in w: e += [(w['lane'], w['chan']), (hx, w['chan'])]
        routes.append((w, p, e + [(hx, hy)]))
    links = [w for w in pend if w['link']]
    for w in links:
        (x1, y1), (x2, y2) = hole(w['f']), hole(w['t'])
        if x1 == x2: drops.append((x1, min(y1, y2), max(y1, y2), f'{w["f"]}-{w["t"]}'))
    for i, d in enumerate(drops):
        for e in drops[i + 1:]:
            if d[0] == e[0] and min(d[2], e[2]) - max(d[1], e[1]) > 6: warn(f'the wires at {d[3]} and {e[3]} lie on top of each other; move one to another column')

    # --- module places: innermost first
    MY = 975
    for s in 'LR':
        ms = sorted((m for m in mods if m['side'] == s), key=lambda m: -(m['y'] if m['plug'] else min(pinof[(id(m), i)].exit for i in range(len(m['pins'])))))
        edge = min([SX - 24] + [x - 22 for x in lanes['L']] + ([BX - 24] if board else [])) if s == 'L' else max([SHR + 24] + [x + 22 for x in lanes['R']] + ([BX + 808] if board else []))
        for m in ms:
            k = m.get('type', '').split(':')[0]; w = max(SIZES.get(k, (116, 0))[0], len(m.get('pins', [0] * 3)) * P + 28, tw(m['name'], 16)) + 26
            m['cx'] = edge - w / 2 if s == 'L' else edge + w / 2; edge += -w if s == 'L' else w

    # ================= draw
    used = {strip(h) for h in taken}
    draw_microbit(); draw_shield(volt)
    if board: draw_breadboard(used)
    if spec.get('title'): text(SX + 274, 8, spec['title'], 26); grow(SX, -26, SHR, 0)
    labels = []
    def put_label(q, x, y, default=None):
        s = q.get('label', default)
        if s:
            if 'label_at' in q: x, y = hole(q['label_at'])
            labels.append((x, y, s))
    a('<defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#ffd3d3"/><stop offset=".5" stop-color="#dcffe0"/><stop offset="1" stop-color="#cfe0ff"/></linearGradient></defs>')
    LC = {'red': '#ff6a60', 'green': '#63d67a', 'blue': '#6aa0ff', 'yellow': '#ffd94d', 'white': '#f7f7f7', 'orange': '#ffa04a'}
    for q in parts:
        if q['type'] in ('led', 'rgb_led'):
            d = q['pins']
            if q['type'] == 'led':
                ks = sorted(d, key=lambda k: hole(d[k])[0]); cx, yb = draw_hanging([d[k] for k in ks], 'led', LC.get(q.get('color', 'red'), '#ff6a60'), [('+', '#d62828') if k == '+' else ('−', '#222') for k in ks])
                if q.get('label'): text(cx, yb + 82, q['label'], 15)
            else:
                ks = sorted(d, key=lambda k: hole(d[k])[0]); c = {'R': ('R', '#d62828'), 'G': ('G', '#1f8a3b'), 'B': ('B', '#2160c4'), '-': ('−', '#222'), '+': ('+', '#222')}
                cx, yb = draw_hanging([d[k] for k in ks], 'led', 'url(#g)', [c[k] for k in ks]); k = 'k' if '-' in d else 'a'
                text(cx + 56, yb + 27, q.get('label', T['rgb' + k]), 17, anchor='start'); text(cx + 56, yb + 50, T['long' + k], 15, '#555', 'start', 500)
        elif q['type'] == 'ldr': cx, yb = draw_hanging(q['pins'], 'ldr', '', None); pill(cx, yb + 62, q.get('label', 'LDR'))
    for w, p, pts in routes:
        stroke(path(pts), COLORS[w['color']]); circ(p.x, p.y, 3, '#fff'); circ(*pts[-1], 3, '#fff')
    for w in links:
        (x1, y1), (x2, y2) = hole(w['f']), hole(w['t']); stroke(f'M{x1} {y1} L{x2} {y2}', COLORS[w['color']]); circ(x1, y1, 3, '#fff'); circ(x2, y2, 3, '#fff')
    for q in parts:
        t = q['type']
        if t == 'resistor':
            draw_resistor(*q['pins'], q['value']); (x1, y1), (x2, y2) = hole(q['pins'][0]), hole(q['pins'][1]); v = str(q['value']); d = re.sub(r'([kM])$', r' \1', v) + ('Ω' if v[-1] in 'kM' else ' Ω'); n_ = len(q.get('label', d))
            if x1 == x2: put_label(q, x1 + 22 + (16 + 8.6 * n_) / 2, (y1 + y2) / 2, d)
            else: put_label(q, (x1 + x2) / 2, (y1 + y2) / 2 + 28, d)
        elif t == 'button': cx, cy = draw_button(q['pins']); s = q.get('label', T['button']); put_label(q, cx - 42 - (16 + 8.6 * len(s)) / 2, cy, T['button'])
        elif t in ('buzzer', 'potentiometer', 'part'): cx, y = draw_block(t, q['pins'], q.get('label')); t != 'part' and put_label(q, cx, y)
    for m in mods:
        cx = m['cx']; s = m['side']
        if m['plug']:
            sg = -1 if s == 'L' else 1; x0, x1 = (SX + 16, SX + 64) if s == 'L' else (SX + 403, SX + 451); y = m['row']; ye = m['y']
            # top-to-bottom order that arrives as G V S from left to right
            seq = [('G', 'black'), ('V', 'red'), ('S', m.get('color') or fresh())] if s == 'L' else [('S', m.get('color') or fresh()), ('V', 'red'), ('G', 'black')]
            xe = x0 - 11 if s == 'L' else x1 + 11
            for i, (k, c) in enumerate(seq):
                off = (i - 1) * 6; lx = cx + sg * (1 - i) * 6 if s == 'R' else cx + (i - 1) * 6; tx = cx + {'G': -P, 'V': 0, 'S': P}[k]
                pts = [(xe - sg * 6, y + off)] + ([(xe + 12, ye + off)] if ye != y else []) + [(lx, ye + off), (lx, MY - 52), (tx, MY - 30), (tx, MY - 6)]
                stroke(path(pts, 9), COLORS[c], 3.6, 5.6); 
            rect(x0 - 12, y - 10.5, 72, 21, '#0b0b0c', 4, 'stroke="#fff" stroke-opacity=".55" stroke-width="1.2"')
            for k in 'GVS': circ(SX + SX_COL[s + k], y, 5, {'G': '#777', 'V': '#e23232', 'S': '#efc93a'}[k])
            draw_module(m.get('type', ''), cx, MY, m['labels'], m['name']); tag(cx, MY - 78, m['signal'], next(c for k, c in seq if k == 'S'))
        else:
            np_ = len(m['pins'])
            for i, (l, r) in enumerate(m['pins']):
                p = pinof[(id(m), i)]; px = cx + (i - (np_ - 1) / 2) * P; c = colour(p, None); e = [(p.x, p.y)]
                if p.exit != p.y: e.append((p.x + (-12 if s == 'L' else 12), p.exit))
                stroke(path(e + [(px, p.exit), (px, MY - 6)]), COLORS[c]); circ(p.x, p.y, 3, '#fff')
                if p.net[0] == 'P': tag(px, MY - 40 - 28 * (i % 2), p.net, c)
            draw_module(m.get('type', ''), cx, MY, [l for l, _ in m['pins']], m['name'])
    # wire tags, staggered so that neighbours do not cover each other
    for s in 'LR':
        ws = sorted(((w, p) for w, p in sw if p.side == s), key=lambda c: c[0]['lane'])
        for i, (w, p) in enumerate(ws):
            t = w.get('label', lab(p)); hw = 7 + 4.5 * len(t); x = w['lane']; near = [q for q in lanes[s] if q != x]
            r = min([q - x for q in near if q > x] or [99]); l = min([x - q for q in near if q < x] or [99])
            if r < hw + 7 and l > r: x -= min(hw + 7 - r, hw - 9)
            elif l < hw + 7 and r > l: x += min(hw + 7 - l, hw - 9)
            tag(x, max(p.exit + 30, 860 + (i % 5) * 36), t, w['color'])
    for x, y, s in labels: pill(x, y, s)
    msg = T['jump'].format(volt['V1']) if volt['V1'] == volt['V2'] else T['jump2'].format(volt['V1'], volt['V2']); text(SX + 330, 1050, msg, 15, '#0d6b47', w=700)

    x0, y0, x1, y1 = bounds[0] - 30, bounds[1] - 30, bounds[2] + 30, bounds[3] + 24; W, H = x1 - x0, y1 - y0
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}" font-family="Open Sans, DejaVu Sans, Arial, sans-serif">'
           f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{W:.0f}" height="{H:.0f}" fill="#fff"/>' + '\n'.join(out) + '</svg>')
    open(base + '.svg', 'w', encoding='utf-8').write(svg); png(base)
    print('| From | To | Wire |\n|---|---|---|'); [print(f'| {x} | {y} | {z} |') for x, y, z in report]
    for q in parts: print(f'| {q["type"]}{" " + str(q["value"]) if "value" in q else ""} | {q["pins"] if isinstance(q["pins"], list) else ", ".join(f"{k}: {v}" for k, v in q["pins"].items())} | part |')
    for w in warnings: print('WARNING:', w)
    print(f'OK: wrote {base}.svg and {base}.png')

def png(base):
    if shutil.which('rsvg-convert'): return subprocess.run(['rsvg-convert', '-z', '2', base + '.svg', '-o', base + '.png'], check=True)
    try: import cairosvg
    except ImportError: subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--break-system-packages', 'cairosvg'], check=True); import cairosvg
    cairosvg.svg2png(url=base + '.svg', write_to=base + '.png', scale=2)

if __name__ == '__main__': main()
