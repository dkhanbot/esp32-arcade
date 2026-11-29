# Pocket Arcade

A Seeed XIAO ESP32-S3 that runs its own Wi-Fi hotspot and serves browser games. It works on
iPhone, Android, Windows and Mac browsers, with no app and no internet needed.

## For players

1. Plug the board into any USB power (a phone charger or a laptop).
2. On your phone or computer, join the Wi-Fi network named **Pocket Arcade** (or the name on your sticker).
3. The arcade page should open by itself. If it doesn't, open **http://192.168.4.1** in your
   browser. If it opened in a small sign-in window, use Safari or Chrome instead for full screen.
4. Pick a game:
   - **Asteroid Flight**: tap, click or press Space to fly through the gaps.
   - **Retro Console**: Atari 2600 games with on-screen controls (coming soon).

**Optional:** under **Wi-Fi settings** you can connect the board to your home Wi-Fi. It's then
also reachable from any device on that network at `http://arcade-xxxx.local`. The hotspot stays on.

## For developers

```
web/                 the games (plain HTML/JS, no build step)
  flap/              Asteroid Flight (put custom player art in web/flap/player.png)
  atari/             emulator (in progress)
firmware/            ESP-IDF 5.5 project: hotspot + home Wi-Fi, captive portal, file server
tools/pack_web.py    gzips web/ into the flash image during the firmware build
```

Play the games on your computer without the board:

```
cd web && python3 -m http.server 8000      # then open http://localhost:8000
```

Build and flash (the web files are flashed too):

```
. ~/esp/esp-idf/export.sh
cd firmware
idf.py build
idf.py -p /dev/cu.usbmodem* flash monitor
```

Default hotspot name, password (open by default) and client limit are under
`idf.py menuconfig` → **Arcade**.
