"""Gumstick case concept: tray + snap lid, antenna stuck under the lid above the XIAO.
Placeholder sizes (Seeed outline, antenna estimated from a photo); measurements replace them."""
import sys
import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1]
# Board: x from the USB end, y across, z up from the PCB bottom (mm)
L, W, T = 21.0, 17.8, 1.2
USB_TOP = 4.5
AL, AW, AT = 35.0, 17.0, 0.3        # antenna (estimate)
C, FLOOR, WALL, LID = 0.15, 0.8, 1.2, 0.8
A0 = 4.0                            # antenna starts past the B/R buttons
IL = A0 + AL + 0.5                  # inside length
IW = W + 2 * C
H = USB_TOP + AT + 0.05             # inside height: lid (with antenna) rests on the USB-C housing
x0, x1 = -WALL, IL + WALL
y0, y1 = -C - WALL, W + C + WALL

def box(xa, xb, ya, yb, za, zb):
    return pv.Box(bounds=(xa, xb, ya, yb, za, zb))

def tray():
    parts = [box(x0, x1, y0, y1, -FLOOR, 0),                       # floor
             box(x0, x1, y0, -C, 0, H), box(x0, x1, W + C, y1, 0, H),  # side walls
             box(IL, x1, -C, W + C, 0, H)]                         # far end wall
    # USB end wall with an opening for the USB-C housing
    uw = 9.6
    parts += [box(x0, 0, -C, W / 2 - uw / 2, 0, H), box(x0, 0, W / 2 + uw / 2, W + C, 0, H),
              box(x0, 0, W / 2 - uw / 2, W / 2 + uw / 2, 0, T)]
    return parts

def lid(dz):
    z = H + dz
    parts = [box(x0, x1, y0, y1, z, z + LID)]
    # skirt that drops inside the walls, with snap bumps
    s = 0.8
    parts += [box(0.3, IL - 0.3, -C + 0.1, -C + 0.1 + s, z - 1.6, z),
              box(0.3, IL - 0.3, W + C - 0.1 - s, W + C - 0.1, z - 1.6, z)]
    for xb in (8, IL / 2 + 4, IL - 6):
        parts += [box(xb - 1.5, xb + 1.5, -C + 0.1 - 0.3, -C + 0.1, z - 1.4, z - 0.9),
                  box(xb - 1.5, xb + 1.5, W + C - 0.1, W + C - 0.1 + 0.3, z - 1.4, z - 0.9)]
    return parts

def board():
    holes = [pv.Cylinder(center=(L / 2 + (i - 3) * 2.54, yc, T + 0.01), direction=(0, 0, 1), radius=0.5, height=0.02)
             for i in range(7) for yc in (0.6, W - 0.6)]
    return dict(pcb=box(0, L, 0, W, 0, T), usb=box(-0.8, 6.7, W / 2 - 4.5, W / 2 + 4.5, T, USB_TOP),
                shield=box(8.5, 19.8, 2.6, W - 2.6, T, T + 1.6), ufl=box(18.5, 20.5, 0.8, 2.8, T, T + 1.0),
                holes=holes)

def cable(dz):
    # from the U.FL connector, looping through the cable bay up to the antenna feed
    pts = np.array([(19.5, 1.8, 2.2), (24, 1.5, 2.4), (30, 3, 2.8), (33, 9, 3.0), (29, 14, 3.2),
                    (24, 12, 3.6), (A0 + 7, 6, H + dz - AT - 0.2)])
    sp = pv.Spline(pts, 60)
    return sp.tube(radius=0.55)

def antenna(dz):
    return box(A0, A0 + AL, (W - AW) / 2, (W + AW) / 2, H + dz - AT, H + dz)

COL = dict(case='#9aa4b5', lid='#b8c1cf', pcb='#2f855a', usb='#cbd5e0', shield='#e2e8f0', ufl='#d4af37',
           holes='#d69e2e', ant='#1a202c', cable='#2d3748')

def render(name, dz, lid_opacity, cam, show_lid=True):
    p = pv.Plotter(off_screen=True, window_size=(1300, 850))
    p.set_background('white')
    for m in tray():
        p.add_mesh(m, color=COL['case'], ambient=0.25, specular=0.2)
    b = board()
    for k in ('pcb', 'usb', 'shield', 'ufl'):
        p.add_mesh(b[k], color=COL[k], ambient=0.25, specular=0.2)
    for h in b['holes']:
        p.add_mesh(h, color=COL['holes'])
    if show_lid:
        p.add_mesh(cable(dz), color=COL['cable'], ambient=0.3)
        p.add_mesh(antenna(dz), color=COL['ant'], ambient=0.3, opacity=1.0)
    else:  # lid and antenna off: the cable just coils in the bay
        p.add_mesh(pv.Spline(np.array([(19.5, 1.8, 2.2), (24, 1.5, 2.2), (31, 3, 2.2), (33, 9, 2.2), (30, 15, 2.2),
                                       (24, 15, 2.2), (23, 9, 2.4)]), 60).tube(radius=0.55), color=COL['cable'], ambient=0.3)
    if show_lid:
        for m in lid(dz):
            p.add_mesh(m, color=COL['lid'], opacity=lid_opacity, ambient=0.25, specular=0.2)
        # button holes (drawn as dark discs on the lid top) for B and R
        for yc in (1.6, W - 1.6):
            p.add_mesh(pv.Cylinder(center=(2.0, yc, H + dz + LID + 0.01), direction=(0, 0, 1), radius=0.9, height=0.03),
                       color='#2d3748', opacity=max(lid_opacity, 0.6))
    p.camera_position = cam
    p.enable_anti_aliasing('ssaa')
    p.screenshot(f'{OUT}/{name}.png')
    p.close()

ctr = (IL / 2, W / 2, 2)
render('gum_open', 9, 0.35, [(-30, -42, 42), (IL / 2, W / 2, 6), (0, 0, 1)])
render('gum_closed', 0, 1.0, [(-26, -38, 30), ctr, (0, 0, 1)])
render('gum_inside', 0, 1.0, [(IL / 2 + 2, -26, 48), ctr, (0, 0, 1)], show_lid=False)

def crop(path):
    im = np.array(Image.open(path).convert('RGB'))
    nz = np.where((im < 245).any(2))
    return Image.fromarray(im[max(nz[0].min() - 25, 0):nz[0].max() + 25, max(nz[1].min() - 25, 0):nz[1].max() + 25])

tiles = [(crop(f'{OUT}/gum_open.png'), 'Lid lifted (see-through): antenna stuck under the lid'),
         (crop(f'{OUT}/gum_inside.png'), 'Inside, lid and antenna off: board at the USB end, cable bay beyond'),
         (crop(f'{OUT}/gum_closed.png'), 'Closed: lid snaps on, holes over the B and R buttons')]
font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 30)
bold = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 38, index=1)
tw = 1250
tiles = [(t.resize((tw, int(t.height * tw / t.width))), c) for t, c in tiles]
Ho = 90 + sum(t.height + 70 for t, _ in tiles) + 280
o = Image.new('RGB', (tw + 80, Ho), 'white'); g = ImageDraw.Draw(o)
g.text((40, 30), 'Gumstick case concept (placeholder sizes)', font=bold, fill='black')
y = 100
for t, c in tiles:
    g.text((40, y), c, font=font, fill='#2d3748'); y += 45
    o.paste(t, (40, y)); y += t.height + 25
notes = [f'About {x1 - x0:.0f} x {y1 - y0:.1f} x {FLOOR + H + LID:.1f} mm outside (antenna estimated at {AL:.0f} x {AW:.0f} mm).',
         'Lid rests on the USB-C housing (antenna between): snug, no bridge, no gap.',
         'Board sits at the USB end; the cable loops in the bay; the antenna starts past the buttons.',
         'Both parts print flat with no supports; the lid prints top-down so its inside face is exact.']
for n in notes:
    g.text((40, y), '• ' + n, font=font, fill='black'); y += 44
o.save(f'{OUT}/gumstick_concept.png')
print('ok', f'{x1 - x0:.1f} x {y1 - y0:.1f} x {FLOOR + H + LID:.1f}')
