"""Printable case parts for the XIAO ESP32-S3 (long open sleeve), written as STL files.

Plain Python, nothing to install:  python3 case/sleeve.py [output-folder]   (default: case/stl)

Every part is a union of axis-aligned boxes. The union is computed on the grid of all the boxes'
edges and only the outer faces are written, so each STL is one closed, watertight solid.
x runs along the board (USB-C end at x = 0, open), y across it, z up (floor underside at z = 0).
"""
import os
import struct
import sys

# Board, measured with calipers (Dec 8, 2026). Top view, USB-C up: R button top left, B top right,
# antenna connector bottom left (2.5-5.4 mm in from the R edge), its plug and cable pointing off the far end.
L, W, T = 21.39, 17.72, 1.21     # length (without the USB-C overhang), width, PCB thickness
USB_UP = 4.45 - T                # USB-C housing above the board top
PLUG_UP = 3.75 - T               # antenna plug (with cable) above the board top: the tallest part after USB-C
SHIELD_UP = 2.0                  # shield can above the board top: not measured, lower than the plug
PIN_PITCH, PIN_ROWS = 2.54, 15.24  # XIAO standard: 7 pins per side, rows 0.6 in apart

# Antenna: Seeed 2.4G A-02 sticker antenna. Cable soldered to the middle of its face and running
# along the face to one short end; that end faces the board.
ANT_L, ANT_W, ANT_T = 38.0, 17.0, 2.0  # 2.0 = thickest point, the solder blob
CABLE = 50.0                     # with the plug; flexible

# Print (Bambu X1C, 0.4 mm nozzle, white PLA). Every height sits on a layer boundary, so the slicer
# never has to round one: the gap under the lips is what it says. Bambu's 0.16 mm profile: first
# layer 0.2, then 0.16. Printing with other layers? Change these two and rerun.
FIRST, LAYER = 0.2, 0.16
zl = lambda n: round(FIRST + (n - 1) * LAYER, 4)  # top of layer n
FLOOR = zl(5)                    # 0.84
WALL = 1.6                       # 4 lines; along the antenna bay: 0.8 wall plus a 0.8 recess for the cover's skirt
LIP_Z = next(zl(n) for n in range(1, 99) if zl(n) >= FLOOR + T + 0.18)  # lip underside: about 0.2 above the board
TOP = zl(20)                     # walls' top, 3.24: the bay is 2.4 deep, the antenna at most 2.0
LIP_OVER = 1.4                   # how far the lips reach over the board: just past the pin-hole centres
LIP_X = (0.0, L)                 # full length: R/B buttons, LEDs and the antenna connector all sit 2.3+ mm in from the edges
END_GAP = 0.2                    # board end to the stop
STOP = 1.2                       # stop behind the board, only as tall as the PCB: the antenna cable passes over it
STOP_TOP = max(zl(n) for n in range(1, 99) if zl(n) <= FLOOR + T)  # 1.96, just under the board top
SIDE_C = 0.25                    # board side clearance per side: the loosest fit-test piece, preferred (Dec 8, printed at 0.2)
ZONE = 5.0                       # stop to antenna: room for the cable to drop off the plug; its slack loops over the antenna (test print Dec 8: 10 mm left an empty gap)
BAY_PAD = 0.6                    # extra bay length around the antenna
PLUG_OUT = 4.0                   # the antenna plug overhangs the board's far end about 2 mm: the cover starts past it and the cable's drop
IN_WALL = 0.8                    # bay walls under the cover
COVER_C = 0.05                   # cover skirt to bay wall, per side (0.1 slid off too easily, Dec 8)
RIB = 0.15                       # crush ribs inside the cover's side skirts: how far each reaches in (0.1 presses into the bay wall); chosen from cover_test (Dec 9), 0.20 also OK
RIB_TEST = (0.10, 0.15, 0.20)    # cover_test.stl: one cover per rib size; 1, 2 and 3 bumps inside the top
RIB_W, RIB_N = 1.0, 3            # rib width along the skirt, ribs per side
COVER_T = zl(5)                 # cover top, 0.84: it prints top face down, so this is its first 5 layers (0.68 felt too thin on paper)
COVER_X0 = 15.5                  # the cover reaches over the board's far end from here: past the shield's end, over
                                 # the antenna plug (16.6-18.9) and the Sense connector; shield, buttons, LED stay open
COVER_IN = next(zl(n) for n in range(1, 99) if zl(n) >= FLOOR + T + PLUG_UP + 0.25 - 1e-9)  # underside: 0.25 over the plug

def box(xa, xb, ya, yb, za, zb):
    return (min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), min(za, zb), max(za, zb))


def pocket(c, x0=0.0, y0=0.0, marks=0):
    """The board end of the sleeve: floor, side walls, lips, stop. c = side clearance per side.
    Inner side walls at y = -c and W + c (shifted by y0). marks = little bumps on top of one wall."""
    ya, yb = y0 - c - WALL, y0 + W + c + WALL
    xe = x0 + L + END_GAP + STOP
    parts = [box(x0, xe, ya, yb, 0, FLOOR),
             box(x0, xe, ya, y0 - c, FLOOR, TOP),
             box(x0, xe, y0 + W + c, yb, FLOOR, TOP),
             box(x0 + L + END_GAP, xe, y0 - c, y0 + W + c, FLOOR, STOP_TOP),
             box(x0 + LIP_X[0], x0 + LIP_X[1], y0 - c, y0 + LIP_OVER, LIP_Z, TOP),
             box(x0 + LIP_X[0], x0 + LIP_X[1], y0 + W - LIP_OVER, y0 + W + c, LIP_Z, TOP)]
    for i in range(marks):
        mx = xe - 1.5 - i * 2.0
        parts.append(box(mx - 0.5, mx + 0.5, ya + 0.1, ya + 1.1, TOP, TOP + 3 * LAYER))
    return parts, (ya, yb, xe)


def union_triangles(boxes):
    xs = sorted({v for b in boxes for v in b[0:2]})
    ys = sorted({v for b in boxes for v in b[2:4]})
    zs = sorted({v for b in boxes for v in b[4:6]})
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    mid = lambda a, i: (a[i] + a[i + 1]) / 2
    filled = [[[any(b[0] < mid(xs, i) < b[1] and b[2] < mid(ys, j) < b[3] and b[4] < mid(zs, k) < b[5]
                    for b in boxes) for k in range(nz)] for j in range(ny)] for i in range(nx)]
    f = lambda i, j, k: 0 <= i < nx and 0 <= j < ny and 0 <= k < nz and filled[i][j][k]
    tris = []

    def quad(p, n):  # p: 4 corners counter-clockwise seen from outside, n: outward normal
        tris.append((n, p[0], p[1], p[2]))
        tris.append((n, p[0], p[2], p[3]))

    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                if not filled[i][j][k]:
                    continue
                x0, x1, y0, y1, z0, z1 = xs[i], xs[i + 1], ys[j], ys[j + 1], zs[k], zs[k + 1]
                if not f(i - 1, j, k): quad([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0))
                if not f(i + 1, j, k): quad([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0))
                if not f(i, j - 1, k): quad([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0))
                if not f(i, j + 1, k): quad([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], (0, 1, 0))
                if not f(i, j, k - 1): quad([(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], (0, 0, -1))
                if not f(i, j, k + 1): quad([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1))
    return tris


def write_stl(path, boxes):
    tris = union_triangles(boxes)
    with open(path, 'wb') as fh:
        fh.write(b'Pocket Arcade case'.ljust(80, b' '))
        fh.write(struct.pack('<I', len(tris)))
        for n, a, b, c in tris:
            fh.write(struct.pack('<12fH', *n, *a, *b, *c, 0))
    return len(tris)


FIT_CLEARANCES = (0.05, 0.15, 0.25)  # per side; 1, 2 and 3 bumps


def fit_test():
    """Three short pockets side by side, one per side clearance, to find the friction fit."""
    out, y = [], 0.0
    for n, c in enumerate(FIT_CLEARANCES, 1):
        parts, (ya, yb, _) = pocket(c, y0=y + c + WALL, marks=n)
        out += parts
        y = yb + 4.0  # gap between the pieces
    return out


def layout(c=SIDE_C):
    """Key x and y positions of the sleeve for board side clearance c."""
    d = dict(yi0=-c, yi1=W + c)
    d.update(ya=d['yi0'] - WALL, yb=d['yi1'] + WALL)
    d['stop0'] = L + END_GAP
    d['stop1'] = d['stop0'] + STOP
    d['ant0'] = d['stop1'] + ZONE + BAY_PAD / 2
    d['bay1'] = d['ant0'] + ANT_L + BAY_PAD / 2
    d['xend'] = d['bay1'] + WALL
    d['cx0'] = L + PLUG_OUT
    return d


def sleeve(c=SIDE_C):
    """The whole sleeve: board pocket (full walls), then the bay with thin walls the cover slips over."""
    k = layout(c)
    ya, yb, yi0, yi1, cx0, bay1, xend = (k[n] for n in ('ya', 'yb', 'yi0', 'yi1', 'cx0', 'bay1', 'xend'))
    rec = cx0 - COVER_C                                          # where the recess for the cover starts
    return [box(0, xend, ya, yb, 0, FLOOR),                        # floor, full length and width
            box(0, rec, ya, yi0, FLOOR, TOP), box(0, rec, yi1, yb, FLOOR, TOP),       # pocket walls
            box(rec, xend - WALL + IN_WALL, yi0 - IN_WALL, yi0, FLOOR, TOP),        # bay walls
            box(rec, xend - WALL + IN_WALL, yi1, yi1 + IN_WALL, FLOOR, TOP),
            box(bay1, bay1 + IN_WALL, yi0 - IN_WALL, yi1 + IN_WALL, FLOOR, TOP),    # far end wall
            box(*LIP_X, yi0, LIP_OVER, LIP_Z, TOP), box(*LIP_X, W - LIP_OVER, yi1, LIP_Z, TOP),  # lips
            box(k['stop0'], k['stop1'], yi0, yi1, FLOOR, STOP_TOP)]   # stop


def cover(c=SIDE_C, flip=True, rib=RIB, marks=0, y0=0.0):
    """Cover from just past the shield to the far end, over the antenna plug, the cable and the antenna.
    Over the board it rests on the side walls; over the bay its skirts drop into the walls' recess.
    Its top is level all along, just above the plug. flip: top face down on z = 0, the way it prints.
    rib: crush ribs on the skirts' inner faces, pressing on the bay walls (a flat 0.05 gap slid off
    too easily, Dec 9). marks: little bumps under the top, over the bay, to tell test pieces apart."""
    k = layout(c)
    ya, yb, yi0, yi1, cx0, bay1, xend = (k[n] for n in ('ya', 'yb', 'yi0', 'yi1', 'cx0', 'bay1', 'xend'))
    zb = FLOOR + LAYER                                             # skirt bottom: one layer clear of the floor's ledge
    zt = COVER_IN + COVER_T
    parts = [box(COVER_X0, xend, ya, yb, COVER_IN, zt),            # top
             box(COVER_X0, xend, ya, yi0, TOP, COVER_IN),          # sides, resting on the wall tops
             box(COVER_X0, xend, yi1, yb, TOP, COVER_IN),
             box(bay1, xend, ya, yb, TOP, COVER_IN),               # far end, resting on the end wall
             box(cx0, xend, ya, yi0 - IN_WALL - COVER_C, zb, TOP),  # skirts in the recess
             box(cx0, xend, yi1 + IN_WALL + COVER_C, yb, zb, TOP),
             box(bay1 + IN_WALL + COVER_C, xend, ya, yb, zb, TOP)]
    if rib > 0:
        s0, s1 = yi0 - IN_WALL - COVER_C, yi1 + IN_WALL + COVER_C   # skirts' inner faces
        rz = next(zl(n) for n in range(1, 99) if zl(n) >= zb + 0.5)  # ribs start 0.5 up: the skirt lines up before they bite
        xa, xb = cx0 + 3.0, bay1 - 3.0 - RIB_W
        for i in range(RIB_N):
            x = xa + i * (xb - xa) / (RIB_N - 1)
            parts += [box(x, x + RIB_W, s0, s0 + rib, rz, TOP), box(x, x + RIB_W, s1 - rib, s1, rz, TOP)]
    for i in range(marks):
        mx = bay1 - 3.0 - i * 2.0
        parts.append(box(mx - 0.5, mx + 0.5, W / 2 - 0.5, W / 2 + 0.5, COVER_IN - 3 * LAYER, COVER_IN))
    parts = [(b[0], b[1], b[2] + y0, b[3] + y0, b[4], b[5]) for b in parts]
    if flip:
        parts = [(b[0], b[1], b[2], b[3], zt - b[5], zt - b[4]) for b in parts]
    return parts


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl')
    os.makedirs(out, exist_ok=True)
    n = write_stl(os.path.join(out, 'fit_test.stl'), fit_test())
    print(f'fit_test.stl: {n} triangles; clearances per side {FIT_CLEARANCES} mm (1, 2, 3 bumps)')
    k = layout()
    for name, parts in (('sleeve', sleeve()), ('cover', cover())):
        n = write_stl(os.path.join(out, f'{name}.stl'), parts)
        print(f'{name}.stl: {n} triangles')
    width = k['yb'] - k['ya'] + 4.0
    test = [b for i, r in enumerate(RIB_TEST) for b in cover(rib=r, marks=i + 1, y0=i * width)]
    n = write_stl(os.path.join(out, 'cover_test.stl'), test)
    print(f'cover_test.stl: {n} triangles; ribs {RIB_TEST} mm (1, 2, 3 bumps inside the top)')
    print(f'sleeve {k["xend"]:.1f} x {k["yb"] - k["ya"]:.1f} x {TOP:.1f} mm; '
          f'{COVER_IN + COVER_T:.2f} mm tall with the cover, which is {k["xend"] - COVER_X0:.1f} mm long')
