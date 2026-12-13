#!/usr/bin/env python3
"""Make a board's labels for a Niimbot B1 label printer (300 dpi, black only):

  stickers/<name>_card.png    fills a whole label, for the card in the gift box: the board's name,
                              "1 · Join Wi-Fi" and "2 · Launch games" (http://192.168.4.1) codes.
  stickers/<name>_step1.png   one step per 80 x 50 label, for the bottom of the gift box: a big
  stickers/<name>_step2.png   code on the left, the step and instructions on the right.
  stickers/<name>_top.png     round sticker for the top of the pill box: name and code 1 (join Wi-Fi).
  stickers/<name>_bottom.png  round sticker for the bottom: name and code 2 (open the arcade).

Cut the round ones out with a circle punch (default size: 1 inch). The thin ring just outside the
cut line is a guide: a centred punch cuts it away completely.

Print at 100% in the Niimbot app (no "scale to fit"). Every QR square is a whole number of printer
dots, so the codes print sharp.

One-time setup:   python3 -m venv tools/.venv && tools/.venv/bin/pip install segno pillow
Make the labels:  tools/.venv/bin/python tools/make_sticker.py "Dana's Arcade" [--label 80x50] [--lid-mm 25.4]
"""
import argparse
import os
import re

import segno
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCADE_URL = 'http://192.168.4.1'
DPI = 300
MIN_DOTS = 4  # smallest QR square, in printer dots, that still scans reliably
FONT_FILES = ['/System/Library/Fonts/Helvetica.ttc', '/Library/Fonts/Arial.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']


def dots(mm):
    return round(mm / 25.4 * DPI)


def wifi_payload(ssid):
    """Standard Wi-Fi QR text for an open network (iPhone and Android cameras understand it)."""
    esc = re.sub(r'([\\;,:"])', r'\\\1', ssid)
    return f'WIFI:T:nopass;S:{esc};;'


def font(size_px, bold=True):
    for f in FONT_FILES:
        if os.path.exists(f):
            try:
                return ImageFont.truetype(f, size_px, index=int(bold) if f.endswith('.ttc') else 0)
            except OSError:
                return ImageFont.truetype(f, size_px)
    return ImageFont.load_default()


def text(g, xy, s, size_mm, max_w_mm, min_mm=1.4):
    """Centred text at baseline xy (dots), shrunk until it fits max_w_mm."""
    size = dots(size_mm)
    f = font(size)
    while g.textlength(s, font=f) > dots(max_w_mm) and size > dots(min_mm):
        size -= 1
        f = font(size)
    g.text(xy, s, font=f, fill=0, anchor='ms')


def qr(g, payload, cx, top, box_mm, notes):
    """Draw a QR code centred on cx, inside a box_mm square whose top edge is `top` (dots)."""
    code = segno.make(payload, error='m', boost_error=False)
    n = len(code.matrix)
    m = dots(box_mm) // n
    if m < MIN_DOTS:
        notes.append(f'WARNING: {payload!r} needs {n} squares; only {m} dots each fit, may not scan')
    size = n * m
    x0, y0 = cx - size // 2, top + (dots(box_mm) - size) // 2
    for r, row in enumerate(code.matrix):
        for c, v in enumerate(row):
            if v:
                g.rectangle([x0 + c * m, y0 + r * m, x0 + (c + 1) * m - 1, y0 + (r + 1) * m - 1], fill=0)
    notes.append(f'{n}x{n} code, {m} dots ({m * 25.4 / DPI:.2f} mm) per square, {size * 25.4 / DPI:.1f} mm wide')


def card(name, w, h, notes):
    """Whole-label card, laid out for 50 x 30 mm and scaled to fit other sizes."""
    k = min(w / 50, h / 30)
    ox, oy = (w - 50 * k) / 2, (h - 30 * k) / 2
    at = lambda x, y: (dots(ox + x * k), dots(oy + y * k))
    img = Image.new('L', (dots(w), dots(h)), 255)
    g = ImageDraw.Draw(img)
    g.fontmode = '1'  # no grey edges: small letters keep their i-dots on a black-only printer
    text(g, at(25, 4.6), name, 3.4 * k, 46 * k)
    for cx, payload, label, hint in ((13, wifi_payload(name), '1 · Join Wi-Fi', 'Scan, then tap Join'),
                                     (37, ARCADE_URL, '2 · Launch games', 'Scan after step 1')):
        x, top = at(cx, 6.8)
        qr(g, payload, x, top, 14.8 * k, notes)
        text(g, at(cx, 24.4), label, 2.3 * k, 23 * k)
        text(g, at(cx, 27.5), hint, 1.8 * k, 23 * k)
    return img


def wrap(g, s, f, max_w):
    """Split s into lines no wider than max_w dots; a newline in s forces a break."""
    if '\n' in s:
        return [l for part in s.split('\n') for l in wrap(g, part, f, max_w)]
    lines, line = [], ''
    for word in s.split():
        test = f'{line} {word}'.strip()
        if line and g.textlength(test, font=f) > max_w:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line] if line else lines


def step_label(name, w, h, step, payload, title, lines, notes):
    """One step per 50 x 30 label: a big code on the left, the step and instructions on the right.
    Laid out for 50 x 30 mm and scaled to fit other sizes."""
    k = min(w / 50, h / 30)
    ox, oy = (w - 50 * k) / 2, (h - 30 * k) / 2
    at = lambda x, y: (dots(ox + x * k), dots(oy + y * k))
    img = Image.new('L', (dots(w), dots(h)), 255)
    g = ImageDraw.Draw(img)
    g.fontmode = '1'  # no grey edges: small letters keep their i-dots on a black-only printer
    x, top = at(14.5, 2.5)
    qr(g, payload, x, top, 25 * k, notes)
    col, col_w = 29.5, 18.5  # text column, mm
    # The big digit spans exactly from the top of the title's capitals to its last baseline.
    tf = font(dots(3.2 * k))
    first, last = at(0, 5.6), at(0, 5.6 + (len(title) - 1) * 4.0)
    cap_top = first[1] + g.textbbox((0, 0), 'H', font=tf, anchor='ls')[1]
    span = last[1] - cap_top
    size = span
    for _ in range(3):  # cap height isn't exactly proportional at whole-dot sizes: settle it
        num = font(size)
        ink = -g.textbbox((0, 0), step, font=num, anchor='ls')[1]
        size = round(size * span / ink)
    num = font(size)
    x0 = at(col, 0)[0]
    left = g.textbbox((0, 0), step, font=num, anchor='ls')[0]
    g.text((x0 - left, last[1]), step, font=num, fill=0, anchor='ls')
    tx = col + (g.textbbox((0, 0), step, font=num, anchor='ls')[2] - left) / dots(k) + 1.5
    for i, t in enumerate(title):
        g.text(at(tx, 5.6 + i * 4.0), t, font=tf, fill=0, anchor='ls')
    # Instructions: (text, bold[, size mm]); plain text 2.0 mm, bold 1.8 mm, a gap where they meet.
    y, prev = 15.2, None
    for t, bold, *size in lines:
        mm = size[0] if size else 1.8 if bold else 2.0
        f = font(dots(mm * k), bold=bold)
        if prev is not None and bold != prev:
            y += 1.2
        for line in wrap(g, t, f, dots(col_w * k)):
            g.text(at(col, y), line, font=f, fill=0, anchor='ls')
            y += mm + 0.6  # 2.4 for bold, 2.6 for plain, as before
        prev = bold
    y -= mm + 0.6  # y was the next line's baseline: check the last one actually drawn
    if y > 29.2 - 2.0:
        notes.append(f'WARNING: step {step} text runs off the bottom of the label; shorten it')
    return img


def round_sticker(name, w, h, d, step, payload, caption, hint, notes, fit=None):
    """Round sticker of diameter d mm, centred on the label, laid out for 25.4 mm and scaled.
    A label exactly d mm across is taken to be a pre-cut round label: no punch guide ring, and
    everything kept 1 mm in from the edge, since the printer can place it slightly off-centre.
    fit: the flat area it sticks to, if smaller than the sticker (a 38 mm punch on a 35 mm lid): the
    printing stays 1 mm inside it, and the plain rim beyond folds over the edge or is trimmed off."""
    pre_cut = d >= min(w, h)
    k = (d - 2 if pre_cut else d) / 25.4
    if fit and fit < d:
        k = min(k, (fit - 2) / 25.4)
    ox, oy = (w - 25.4 * k) / 2, (h - 25.4 * k) / 2
    at = lambda x, y: (dots(ox + x * k), dots(oy + y * k))
    img = Image.new('L', (dots(w), dots(h)), 255)
    g = ImageDraw.Draw(img)
    g.fontmode = '1'  # no grey edges: small letters keep their i-dots on a black-only printer
    if not pre_cut:
        cx, cy, r = dots(w / 2), dots(h / 2), dots(d / 2 + 0.6)  # guide ring 0.6 mm outside the cut
        g.ellipse([cx - r, cy - r, cx + r, cy + r], outline=0, width=2)
    hint = hint if 25.4 * k >= 30 - 2 else ''  # below about 30 mm, the room is better spent on a bigger code
    # With a hint line under the caption, the code shrinks a little to make room.
    box, top, cap_y = (11.8, 6.6, 20.9) if hint else (12.7, 6.8, 22.0)
    text(g, at(12.7, 4.9), name, 2.3 * k, 16 * k)
    x, y = at(12.7, top)
    qr(g, payload, x, y, box * k, notes)
    # Big step number in the spare room left of the code; the caption stays short, clear of the cut.
    g.text(at(3.1, top + box / 2), step, font=font(dots(5.6 * k)), fill=0, anchor='mm')
    text(g, at(12.7, cap_y), caption, 2.0 * k, 16 * k)
    if hint:
        text(g, at(12.7, 23.3), hint, 1.6 * k, 13 * k)
    return img


def make(name, label, lid_mm, out_dir, fit=None):
    w, h = label
    if lid_mm != min(w, h) and lid_mm + 1.6 > min(w, h):
        raise SystemExit(f'A {lid_mm} mm round sticker plus its guide ring does not fit a {w}x{h} mm label.')
    os.makedirs(out_dir, exist_ok=True)
    safe = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_') or 'arcade'
    paths = []
    rounds = {'top': ('1', wifi_payload(name), 'Scan to join Wi-Fi', 'Flip for step 2'),
              'bottom': ('2', ARCADE_URL, 'Scan to join game', 'After step 1')}
    steps = {'step1': ('1', wifi_payload(name), ['Join', 'Wi-Fi'],
                       [('Scan to join:', False), (name, True)]),
             'step2': ('2', ARCADE_URL, ['Play', 'Games'],
                       [('Scan to open:', False), (name, True),
                        (f'Or type in your browser:\n{ARCADE_URL}', False, 1.6)])}
    for kind in ('card', 'step1', 'step2', 'top', 'bottom'):
        notes = []
        if kind == 'card':
            img = card(name, w, h, notes)
        elif kind in steps:
            img = step_label(name, w, h, *steps[kind], notes)
        else:
            img = round_sticker(name, w, h, lid_mm, *rounds[kind], notes, fit)
        path = os.path.join(out_dir, f'{safe}_{kind}.png')
        img.point(lambda v: 255 if v >= 128 else 0).convert('1').save(path, dpi=(DPI, DPI))  # pure black/white
        print(f'{kind}: {path}\n  ' + '\n  '.join(notes))
        paths.append(path)
    return paths


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('name', help='the board\'s hotspot name, e.g. "Dana\'s Arcade"')
    ap.add_argument('--label', default='80x50', help='label size in mm, width x height (default 80x50, chosen Dec 8)')
    ap.add_argument('--lid-mm', type=float, default=25.4,
                    help='round sticker diameter = your circle punch (default 25.4, a 1 inch punch)')
    ap.add_argument('--fit-mm', type=float,
                    help="flat area the sticker goes on, if smaller than the sticker: printing stays inside it")
    ap.add_argument('--out', default=os.path.join(ROOT, 'stickers'))
    a = ap.parse_args()
    lw, lh = (float(v) for v in a.label.lower().split('x'))
    make(a.name, (lw, lh), a.lid_mm, a.out, a.fit_mm)
