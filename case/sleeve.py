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
SHIELD_UP = 3.75 - T             # shield can above the board top
PIN_PITCH, PIN_ROWS = 2.54, 15.24  # XIAO standard: 7 pins per side, rows 0.6 in apart

# Print (Bambu X1C, 0.4 mm nozzle, 0.2 mm layers, white PLA)
FLOOR = 0.8                      # 4 layers
WALL = 1.2                       # 3 lines
LIP_Z = FLOOR + 1.4              # lip underside: board top + 0.19 mm, on a layer boundary
LIP_T = 0.6
TOP = LIP_Z + LIP_T              # side walls' top
LIP_OVER = 1.4                   # how far the lips reach over the board: just past the pin-hole centres
LIP_X = (0.0, L)                 # full length: R/B buttons, LEDs and the antenna connector all sit 2.3+ mm in from the edges
END_GAP = 0.2                    # board end to the stop
STOP = 1.2                       # stop behind the board, only as tall as the PCB: the antenna cable passes over it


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
             box(x0 + L + END_GAP, xe, y0 - c, y0 + W + c, FLOOR, FLOOR + T),
             box(x0 + LIP_X[0], x0 + LIP_X[1], y0 - c, y0 + LIP_OVER, LIP_Z, TOP),
             box(x0 + LIP_X[0], x0 + LIP_X[1], y0 + W - LIP_OVER, y0 + W + c, LIP_Z, TOP)]
    for i in range(marks):
        mx = xe - 1.5 - i * 2.0
        parts.append(box(mx - 0.5, mx + 0.5, ya + 0.1, ya + 1.1, TOP, TOP + 0.4))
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


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl')
    os.makedirs(out, exist_ok=True)
    n = write_stl(os.path.join(out, 'fit_test.stl'), fit_test())
    print(f'fit_test.stl: {n} triangles; clearances per side {FIT_CLEARANCES} mm (1, 2, 3 bumps)')
