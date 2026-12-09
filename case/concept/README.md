# Case concepts

Concept renders for a 3D-printed case for the XIAO ESP32-S3. Sizes are placeholders (Seeed's
21 x 17.8 mm outline, antenna estimated from a photo) until the real measurements are in.

- `longsleeve.py`: **chosen**. One-piece open sleeve with the antenna stuck beside the board,
  plus a snap-on cover over the antenna bay only.
- `gumstick.py`: alternative. Tray plus snap-on lid, antenna under the lid above the board.

Render (needs `pyvista`, `numpy` and `pillow`): `python longsleeve.py <output-folder>`

Printable parts: `python3 case/sleeve.py` (plain Python, nothing to install) writes STL files to
`case/stl/`:
- `fit_test.stl`: three short board pockets with different side clearances (1, 2, 3 bumps =
  0.05, 0.15, 0.25 mm per side) to find the friction fit. Set `SIDE_C` to the winner.
- `sleeve.stl`: the long sleeve, 73 x 21.2 x 3.2 mm. Board pocket with lips, a low stop, a cable
  zone where the antenna cable's slack lies in an S-bend, and the antenna bay.
- `cover.stl`: slips over the cable zone and the bay (4.0 mm tall there), flush with the sides.
  Friction fit (`COVER_C`). Prints top face down, as written.
