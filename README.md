# Pocket Arcade

A tiny game console that makes its own Wi-Fi. Plug it in, join its network, and play in the web
browser on your phone, tablet or computer: iPhone, Android, Windows or Mac. No app to install, and
no internet needed.

## Get playing

1. **Plug it in.** Any USB-C power works: a phone charger, a laptop or a power bank.
2. **Join its Wi-Fi.** Point your phone's camera at the code on the lid (or *1 · Join Wi-Fi* on
   the card) and tap the prompt. Or join the network named on the lid (for example
   *Dana's Arcade*) in your Wi-Fi settings. There's no password.
3. **Open the arcade.** Open **http://192.168.4.1** in Safari or Chrome, or scan *2 · Launch games* on
   the card. **How to play** on the arcade's home page has these instructions too.

While you're on the arcade's Wi-Fi, other apps and websites won't work: switch back to your usual
Wi-Fi when you're done. To keep your internet while playing, put the arcade on your home Wi-Fi (see
[Wi-Fi settings](#wi-fi-settings)).

> **If your phone says the network has no internet:** that's expected. The arcade *is* the whole
> network. If it asks whether to stay connected, choose to stay connected (the wording depends on
> your phone). On Android, if http://192.168.4.1 still won't load, turn off mobile data while you
> play.

## The games

### Asteroid Flight

Fly your rocket through the gaps in the asteroid field. **Tap** (or click, or press **Space**) to
thrust up. Best played with your phone upright. **P** pauses and **M** mutes on a keyboard.

### Retro Console

Classic NES and Atari 2600 games, with free games already included.

1. Pick a game, then tap **Start Game**.
2. **Turn your phone sideways** for the biggest on-screen controls. NES games get a D-pad, **A**,
   **B**, an **A+B** button for pressing both at once, plus Select and Start. Atari games get a
   joystick, **FIRE**, Select and Reset.
3. The **☰** button (top right) opens the menu: save and load your progress, volume, restart and
   more.
4. **← Games** (or your phone's Back) returns to the game list.

On a keyboard: arrow keys to move, **Z** = A, **X** = B or Fire, **Enter** = Start/Reset,
**V** = Select. Bluetooth game controllers paired with your phone or computer work too.

Not every Atari game uses the Reset switch. Some start with FIRE instead.

## Add your own games

Have an NES (`.nes`) or Atari (`.a26` / `.bin`) game file? Only use games you own or that are free to
share.

- **Load NES game / Load Atari game** plays it straight away and remembers it **on that device**, so
  it's in the list next time. It isn't sent anywhere.
- **Add to board** copies it onto the arcade so it shows up for **everyone** who joins it. There's
  room for about 2.7 MB of games (dozens of NES or hundreds of Atari games), up to 1 MB each.
- **Remove** takes a game off your device. **Remove from board** takes it off the arcade for everyone.

## Wi-Fi settings

Open **Wi-Fi settings** at the bottom of the arcade's home page to:

- **Rename the hotspot.** Everyone on it is disconnected and needs to join the new name.
- **Join your home Wi-Fi** (optional). The arcade then also works from any device on your home
  network, at the address shown on that page (like `http://danas-arcade.local` for "Dana's
  Arcade", or `http://arcade-1a2b.local` on an unnamed board). Its own hotspot stays on either way.

## Something not working?

| Problem | Try this |
|---|---|
| The page won't open | Make sure you're on the arcade's Wi-Fi, type `http://` (not `https://`), and on Android turn off mobile data. |
| No sound | Turn off your phone's silent switch, and tap the game once. |
| A game seems stuck | ☰ menu → **Restart**, or **← Games** and open it again. |
| The arcade stopped responding | Unplug it, wait two seconds, plug it back in. Your saved and added games stay. |

---

Pocket Arcade runs [EmulatorJS](https://github.com/EmulatorJS/EmulatorJS) and includes free games by
their authors; credits and licenses are on the Retro Console page and in
[DEVELOPERS.md](DEVELOPERS.md#licenses), which also covers how the arcade is built. Pocket Arcade's own
code is MIT licensed (see [LICENSE](LICENSE)).
