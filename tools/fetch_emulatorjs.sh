#!/bin/sh
# Rebuilds web/retro/ejs/ from pinned EmulatorJS npm packages (GPL-3.0), keeping only what the
# board needs: the player code, the 7z/zip extractors, and the WebGL1 ("legacy") build of each core.
#   - Threaded cores are skipped: they need SharedArrayBuffer, which browsers only allow over HTTPS.
#   - The scripts are bundled into emulator.min.js (as the official release does) because loading the
#     separate debug files also turns off EmulatorJS's core caching.
#   - Translations are skipped; the player page pins English.
set -eu
VER=4.2.3
CORES="fceumm stella2014"

ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT="$ROOT/web/retro/ejs"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cd "$TMP"

npm pack --silent "@emulatorjs/emulatorjs@$VER" >/dev/null
for c in $CORES; do npm pack --silent "@emulatorjs/core-$c@$VER" >/dev/null; done

mkdir ejs && tar xzf "emulatorjs-emulatorjs-$VER.tgz" -C ejs
D=ejs/package/data
rm -rf "$OUT"
mkdir -p "$OUT/compression" "$OUT/cores/reports"

cp "$D/loader.js" "$D/version.json" "$OUT/"
cp ejs/package/LICENSE "$OUT/LICENSE.txt"
for f in emulator.js nipplejs.js shaders.js storage.js gamepad.js GameManager.js socket.io.min.js compression.js; do
    cat "$D/src/$f"
    printf '\n;\n'
done > "$OUT/emulator.min.js"
cp "$D/emulator.css" "$OUT/emulator.min.css"
cp "$D/compression/extract7z.js" "$D/compression/extractzip.js" "$OUT/compression/"

for c in $CORES; do
    mkdir "core-$c" && tar xzf "emulatorjs-core-$c-$VER.tgz" -C "core-$c"
    cp "core-$c/package/$c-legacy-wasm.data" "$OUT/cores/"
    cp "core-$c/package/reports/$c.json" "$OUT/cores/reports/"
done

cat > "$OUT/SOURCE.txt" <<EOF
EmulatorJS $VER (GPL-3.0): https://github.com/EmulatorJS/EmulatorJS/tree/v$VER
npm packages: @emulatorjs/emulatorjs@$VER, $(for c in $CORES; do printf '@emulatorjs/core-%s@%s ' "$c" "$VER"; done)
Cores (libretro, GPL-2.0): https://github.com/libretro/libretro-fceumm  https://github.com/libretro/stella2014-libretro
Each core's license text is inside its .data archive.
EOF
du -sh "$OUT"
