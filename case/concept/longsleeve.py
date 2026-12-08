"""Long open sleeve concept: board in one end, antenna stuck on the plastic in the other.
Placeholder sizes (Seeed outline, antenna estimated from a photo)."""
import sys
import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1]
L, W, T = 21.0, 17.8, 1.2
USB_TOP = 4.5
AL, AW = 35.0, 17.0
C, FLOOR, WALL = 0.15, 0.6, 0.8
LIP_W, LIP_T = 2.2, 0.6
LIP_Z = T + 0.25                    # a little extra room under the lips for print droop
TOP = LIP_Z + LIP_T
RIB = 1.0                           # stop behind the board, with a notch for the antenna cable
BAY0 = L + C + RIB                  # antenna bay starts here
BAY1 = BAY0 + AL + 0.6
y0, y1 = -C - WALL, W + C + WALL
XEND = BAY1 + WALL

def box(xa, xb, ya, yb, za, zb):
    return pv.Box(bounds=(xa, xb, ya, yb, za, zb))

def sleeve():
    return [box(0, XEND, y0, y1, -FLOOR, 0),                            # floor, full length
            box(0, XEND, y0, -C, 0, TOP), box(0, XEND, W + C, y1, 0, TOP),  # side walls
            box(BAY1, XEND, -C, W + C, 0, TOP),                         # closed far end
            box(0, L + C, -C, -C + LIP_W, LIP_Z, TOP),                  # lips over the header holes
            box(0, L + C, W + C - LIP_W, W + C, LIP_Z, TOP),
            box(L + C, BAY0, 4.0, W + C, 0, T),                         # board stop (notch at y < 4 for the cable)
            ]

def board():
    holes = [pv.Cylinder(center=(L / 2 + (i - 3) * 2.54, yc, T + 0.01), direction=(0, 0, 1), radius=0.5, height=0.02)
             for i in range(7) for yc in (0.6, W - 0.6)]
    return [(box(0, L, 0, W, 0, T), '#2f855a'), (box(-0.8, 6.7, W / 2 - 4.5, W / 2 + 4.5, T, USB_TOP), '#cbd5e0'),
            (box(8.5, 19.8, 2.6, W - 2.6, T, T + 1.6), '#e2e8f0'), (box(18.5, 20.5, 0.8, 2.8, T, T + 1.0), '#d4af37')] + \
           [(h, '#d69e2e') for h in holes]

ant = box(BAY0 + 0.3, BAY0 + 0.3 + AL, (W - AW) / 2, (W + AW) / 2, 0, 0.3)
label = pv.Text3D('seeed studio  2.4G', depth=0.02, height=2.2)
label.translate((BAY0 + 6, W / 2 - 1, 0.32), inplace=True)
cable = pv.Spline(np.array([(19.5, 1.8, 2.0), (22.5, 1.6, 1.6), (27, 2.2, 1.1), (33, 4.5, 0.9), (36, 7.5, 0.8),
                            (BAY0 + 9, 9.5, 0.5)]), 60).tube(radius=0.55)

CS = 0.8          # cover thickness and skirt thickness
CX0 = L + C - 0.2 # cover starts just past the board, over the stop and the cable notch

def cover(dz):
    z = TOP + dz
    parts = [box(CX0, XEND + CS, y0 - CS, y1 + CS, z, z + CS),                      # top
             box(CX0, XEND + CS, y0 - CS, y0, z - 1.8, z), box(CX0, XEND + CS, y1, y1 + CS, z - 1.8, z),  # side skirts
             box(XEND, XEND + CS, y0, y1, z - 1.8, z)]                                # end skirt
    for xb in (CX0 + 8, XEND - 8):                                                  # snap bumps
        parts += [box(xb - 2, xb + 2, y0, y0 + 0.3, z - 1.6, z - 1.1), box(xb - 2, xb + 2, y1 - 0.3, y1, z - 1.6, z - 1.1)]
    txt = pv.Text3D('POCKET ARCADE', depth=0.03, height=2.6)  # drawn flat: engraved in the real part
    b = txt.bounds
    txt.translate(((CX0 + XEND) / 2 - (b[0] + b[1]) / 2, W / 2 - (b[2] + b[3]) / 2, z + CS), inplace=True)
    return parts, txt

def render(name, cam, with_board=True, cover_dz=None, cover_opacity=1.0):
    p = pv.Plotter(off_screen=True, window_size=(1500, 800))
    p.set_background('white')
    for m in sleeve():
        p.add_mesh(m, color='#9aa4b5', ambient=0.25, specular=0.2)
    if with_board:
        for m, c in board():
            p.add_mesh(m, color=c, ambient=0.25, specular=0.2)
        p.add_mesh(ant, color='#1a202c', ambient=0.3)
        pass  # (antenna lettering left out)
        p.add_mesh(cable, color='#2d3748', ambient=0.3)
    if cover_dz is not None:
        parts, txt = cover(cover_dz)
        for m in parts:
            p.add_mesh(m, color='#b8c1cf', opacity=cover_opacity, ambient=0.25, specular=0.2)
        p.add_mesh(txt, color='#2d3748', opacity=max(cover_opacity, 0.7), ambient=0.6)
    p.camera_position = cam
    p.enable_anti_aliasing('ssaa')
    p.screenshot(f'{OUT}/{name}.png')
    p.close()

ctr = (XEND / 2, W / 2, 0.5)
render('long_full', [(-20, -50, 45), ctr, (0, 0, 1)])
render('long_empty', [(-20, -50, 45), ctr, (0, 0, 1)], with_board=False)
render('long_cover_open', [(-20, -55, 55), (XEND / 2, W / 2, 3), (0, 0, 1)], cover_dz=7, cover_opacity=0.4)
render('long_cover_closed', [(-20, -50, 45), ctr, (0, 0, 1)], cover_dz=0)

def crop(path):
    im = np.array(Image.open(path).convert('RGB'))
    nz = np.where((im < 245).any(2))
    return Image.fromarray(im[max(nz[0].min() - 25, 0):nz[0].max() + 25, max(nz[1].min() - 25, 0):nz[1].max() + 25])

tw = 1300
tiles = [(crop(f'{OUT}/long_empty.png'), 'The sleeve: lips over the header holes, a stop behind the board, a bay for the antenna'),
         (crop(f'{OUT}/long_full.png'), 'Board in, antenna stuck on the plastic beside it (off the board: best range)'),
         (crop(f'{OUT}/long_cover_open.png'), 'Snap-on cover over the antenna bay (lifted, see-through)'),
         (crop(f'{OUT}/long_cover_closed.png'), 'Closed: board open for heat; antenna and cable hidden; flat top for engraved text')]
tiles = [(t.resize((tw, int(t.height * tw / t.width))), c) for t, c in tiles]
font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 28)
bold = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 38, index=1)
Ho = 100 + sum(t.height + 75 for t, _ in tiles) + 250
o = Image.new('RGB', (tw + 80, Ho), 'white'); g = ImageDraw.Draw(o)
g.text((40, 30), 'Long open sleeve concept (placeholder sizes)', font=bold, fill='black')
y = 100
for t, c in tiles:
    g.text((40, y), c, font=font, fill='#2d3748'); y += 45
    o.paste(t, (40, y)); y += t.height + 30
for n in [f'Sleeve about {XEND:.0f} x {y1 - y0:.1f} x {FLOOR + TOP:.1f} mm; with the cover, {FLOOR + TOP + CS:.1f} mm tall at the antenna end.',
          f'Cover top about {XEND + CS - CX0:.0f} x {y1 - y0 + 2 * CS:.0f} mm: room for engraved text (shown) or a sticker.',
          'Both parts print flat with no supports. The cover prints top face down, text engraved into that face.',
          'Open top: B and R buttons, LED and the antenna connector all stay reachable.',
          'The cable crosses the stop through a notch and runs to the antenna (the slack lies along the side).',
          'No USB-C band. The stop takes the push of plugging in.']:
    g.text((40, y), '• ' + n, font=font, fill='black'); y += 44
o.save(f'{OUT}/longsleeve_concept.png')
print('ok', f'{XEND:.1f} x {y1 - y0:.1f} x {FLOOR + TOP:.2f}')
