#!/usr/bin/env python3
"""Make a round Pocket Arcade sticker: the board's name, a QR code that joins its Wi-Fi, and a
QR code for the instructions page. Writes stickers/<name>.svg (vector) and .png (600 dpi).

One-time setup:   python3 -m venv tools/.venv && tools/.venv/bin/pip install segno pillow
Make a sticker:   tools/.venv/bin/python tools/make_sticker.py "Dana's Arcade" [--size-mm 50]
"""
import argparse
import os
import re

import segno
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://github.com/dkhanbot/esp32-arcade'
NAVY, GOLD, INK = '#16204a', '#c98f00', '#000000'
FONT_FILES = ['/System/Library/Fonts/Helvetica.ttc', '/Library/Fonts/Arial.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']


def wifi_payload(ssid):
    """Standard Wi-Fi QR text for an open network (iPhone and Android cameras understand it)."""
    esc = re.sub(r'([\\;,:"])', r'\\\1', ssid)
    return f'WIFI:T:nopass;S:{esc};;'


def layout(d):
    """Positions in mm for a circle of diameter d (designed at 50 mm, scaled)."""
    k = d / 50
    return {
        'title_y': 13.6 * k, 'title_max_w': 38 * k, 'title_size': 5.2 * k,
        'qr': 16.5 * k, 'qr_y': 17.2 * k, 'qr_x': (7.0 * k, 26.5 * k),
        'label_y': 37.0 * k, 'label_size': 2.3 * k,
        'foot_y': 42.0 * k, 'foot_size': 2.2 * k,
    }


def find_font(size_px):
    for f in FONT_FILES:
        if os.path.exists(f):
            try:
                return ImageFont.truetype(f, size_px, index=1 if f.endswith('.ttc') else 0)  # bold face
            except OSError:
                return ImageFont.truetype(f, size_px)
    return ImageFont.load_default()


def svg_qr(qr, x, y, size):
    m = qr.matrix
    n = len(m)
    cell = size / n
    path = ''.join(f'M{x + c * cell:.3f} {y + r * cell:.3f}h{cell:.3f}v{cell:.3f}h-{cell:.3f}z'
                   for r, row in enumerate(m) for c, v in enumerate(row) if v)
    return f'<path d="{path}" fill="{INK}"/>'


def make(name, d, out_dir):
    wifi = segno.make(wifi_payload(name), error='m', boost_error=False)
    web = segno.make(URL, error='m', boost_error=False)
    L = layout(d)
    safe = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_') or 'arcade'
    os.makedirs(out_dir, exist_ok=True)
    esc = lambda t: t.replace('&', '&amp;').replace('<', '&lt;').replace("'", '&#39;')

    # --- SVG (mm units) ---
    r = d / 2
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{d}mm" height="{d}mm" viewBox="0 0 {d} {d}">',
           f'<circle cx="{r}" cy="{r}" r="{r - 0.1}" fill="#fff" stroke="{NAVY}" stroke-width="0.2"/>',
           f'<text x="{r}" y="{L["title_y"]}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" '
           f'font-weight="700" font-size="{L["title_size"]}" fill="{NAVY}" textLength="{L["title_max_w"]}" '
           f'lengthAdjust="spacingAndGlyphs">{esc(name)}</text>']
    for qr, x in ((wifi, L['qr_x'][0]), (web, L['qr_x'][1])):
        svg.append(svg_qr(qr, x, L['qr_y'], L['qr']))
    for label, x in (('1 · Join Wi-Fi', L['qr_x'][0]), ('2 · How to play', L['qr_x'][1])):
        svg.append(f'<text x="{x + L["qr"] / 2}" y="{L["label_y"]}" text-anchor="middle" '
                   f'font-family="Helvetica, Arial, sans-serif" font-weight="700" font-size="{L["label_size"]}" '
                   f'fill="{NAVY}">{esc(label)}</text>')
    svg.append(f'<text x="{r}" y="{L["foot_y"]}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" '
               f'font-size="{L["foot_size"]}" fill="{GOLD}" font-weight="700">then open 192.168.4.1</text>')
    svg.append('</svg>')
    # textLength forces the title to exactly title_max_w; only use it for long names
    if len(name) < 14:
        svg[2] = re.sub(r' textLength="[^"]+" lengthAdjust="[^"]+"', '', svg[2])
    svg_path = os.path.join(out_dir, f'{safe}.svg')
    open(svg_path, 'w').write('\n'.join(svg))

    # --- PNG at 600 dpi ---
    px = lambda mm: round(mm / 25.4 * 600)
    S = px(d)
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(img)
    g.ellipse([0, 0, S - 1, S - 1], fill='white', outline=NAVY, width=max(1, px(0.2)))
    fsize = px(L['title_size'])
    font = find_font(fsize)
    while g.textlength(name, font=font) > px(L['title_max_w']) and fsize > 10:
        fsize -= 2
        font = find_font(fsize)
    g.text((S / 2, px(L['title_y'])), name, font=font, fill=NAVY, anchor='ms')
    for qr, x in ((wifi, L['qr_x'][0]), (web, L['qr_x'][1])):
        m = qr.matrix
        n = len(m)
        cell = px(L['qr']) / n
        x0, y0 = px(x), px(L['qr_y'])
        for rr, row in enumerate(m):
            for cc, v in enumerate(row):
                if v:
                    g.rectangle([x0 + cc * cell, y0 + rr * cell, x0 + (cc + 1) * cell - 1, y0 + (rr + 1) * cell - 1], fill=INK)
    lf = find_font(px(L['label_size']))
    for label, x in (('1 · Join Wi-Fi', L['qr_x'][0]), ('2 · How to play', L['qr_x'][1])):
        g.text((px(x + L['qr'] / 2), px(L['label_y'])), label, font=lf, fill=NAVY, anchor='ms')
    g.text((S / 2, px(L['foot_y'])), 'then open 192.168.4.1', font=find_font(px(L['foot_size'])), fill=GOLD, anchor='ms')
    png_path = os.path.join(out_dir, f'{safe}.png')
    img.save(png_path, dpi=(600, 600))
    print(f'Sticker for "{name}": {svg_path} and {png_path} '
          f'(QR codes {L["qr"]:.1f} mm; Wi-Fi code {len(wifi.matrix)}x{len(wifi.matrix)}, '
          f'web code {len(web.matrix)}x{len(web.matrix)} modules)')
    return png_path


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('name', help='the board\'s hotspot name, e.g. "Dana\'s Arcade"')
    ap.add_argument('--size-mm', type=float, default=50.0, help='sticker diameter (default 50)')
    ap.add_argument('--out', default=os.path.join(ROOT, 'stickers'))
    a = ap.parse_args()
    make(a.name, a.size_mm, a.out)
