#!/usr/bin/env python3
"""Flash a Pocket Arcade board and personalise it in one go, then make its labels.

    . ~/esp/esp-idf/export.sh
    python tools/flash_board.py "Dana's Arcade"            # hotspot name for this board
    python tools/flash_board.py "Dana's Arcade" --keep     # keep its saved settings and added games

What it does:
  1. builds the firmware (so the web files are current),
  2. writes the hotspot name into the board's settings (NVS) partition,
  3. flashes firmware + web files + settings in one pass and, unless --keep, wipes the
     "added games" area so the board starts clean,
  4. makes the board's labels in stickers/, 80 x 50 unless --label (needs the tools venv; see make_sticker.py).
After flashing it leaves the USB port alone: poking the XIAO's port right after a reset can
leave it stuck until it's unplugged.
"""
import argparse
import csv
import glob
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW = os.path.join(ROOT, 'firmware')
NVS_OFFSET, NVS_SIZE = 0x9000, 0x6000          # must match firmware/partitions.csv
GAMES_OFFSET, GAMES_SIZE = 0x550000, 0x2B0000


def run(cmd, **kw):
    print('+', ' '.join(cmd))
    subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('name', help='hotspot name, e.g. "Dana\'s Arcade" (max 32 bytes)')
    ap.add_argument('--port', help='serial port (default: the only /dev/cu.usbmodem*)')
    ap.add_argument('--keep', action='store_true', help="don't reset the board's settings and added games")
    ap.add_argument('--no-sticker', action='store_true')
    ap.add_argument('--label', default='80x50', help='label size in mm, width x height (default 80x50)')
    args = ap.parse_args()

    if not 0 < len(args.name.encode()) <= 32:
        sys.exit('Hotspot names can be 1-32 bytes (emoji count as 4).')
    idf = os.environ.get('IDF_PATH')
    if not idf:
        sys.exit('Run `. ~/esp/esp-idf/export.sh` first.')
    port = args.port
    if not port:
        ports = glob.glob('/dev/cu.usbmodem*')
        if len(ports) != 1:
            sys.exit(f'Plug in exactly one board (found: {ports or "none"}), or pass --port.')
        port = ports[0]

    run(['idf.py', 'build'], cwd=FW)
    build = os.path.join(FW, 'build')
    with tempfile.TemporaryDirectory() as tmp:
        flash = ['@flash_args']
        if not args.keep:
            nvs_csv, nvs_bin = os.path.join(tmp, 'nvs.csv'), os.path.join(tmp, 'nvs.bin')
            with open(nvs_csv, 'w', newline='') as f:
                w = csv.writer(f)
                w.writerow(['key', 'type', 'encoding', 'value'])
                w.writerow(['arcade', 'namespace', '', ''])
                w.writerow(['ap_name', 'data', 'string', args.name])
            run([sys.executable, os.path.join(idf, 'components/nvs_flash/nvs_partition_generator/nvs_partition_gen.py'),
                 'generate', nvs_csv, nvs_bin, hex(NVS_SIZE)])
            blank = os.path.join(tmp, 'blank_games.bin')
            with open(blank, 'wb') as f:
                f.write(b'\xff' * GAMES_SIZE)          # erased flash; the firmware formats it on first boot
            flash += [hex(NVS_OFFSET), nvs_bin, hex(GAMES_OFFSET), blank]
        else:
            print('--keep: leaving settings and added games as they are; set the name on /setup.html instead')
        run([sys.executable, '-m', 'esptool', '--chip', 'esp32s3', '-p', port, '-b', '460800',
             '--before', 'default_reset', '--after', 'hard_reset', 'write_flash'] + flash, cwd=build)

    print(f'\nFlashed. In a few seconds the board shows up as Wi-Fi "{args.name}".')
    if not args.no_sticker:
        venv_py = os.path.join(ROOT, 'tools', '.venv', 'bin', 'python')
        if os.path.exists(venv_py):
            run([venv_py, os.path.join(ROOT, 'tools', 'make_sticker.py'), args.name, '--label', args.label])
        else:
            print('(Sticker skipped: create the tools venv first, see tools/make_sticker.py.)')


if __name__ == '__main__':
    main()
