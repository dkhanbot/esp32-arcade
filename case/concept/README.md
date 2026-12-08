# Case concepts

Concept renders for a 3D-printed case for the XIAO ESP32-S3. Sizes are placeholders (Seeed's
21 x 17.8 mm outline, antenna estimated from a photo) until the real measurements are in.

- `longsleeve.py`: **chosen**. One-piece open sleeve with the antenna stuck beside the board,
  plus a snap-on cover over the antenna bay only.
- `gumstick.py`: alternative. Tray plus snap-on lid, antenna under the lid above the board.

Render (needs `pyvista`, `numpy` and `pillow`): `python longsleeve.py <output-folder>`
