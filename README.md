# Rugrats in Paris: The Movie, native for PC

The PS1 game translated to C and compiled for Windows. It runs on the engine of
[Rugrats: Search for Reptar Recomp](https://github.com/wbalmung/Rugrats-Search-for-Reptar-Recomp) (MIT).
Nothing of the game is included: you need your own disc image.

## Discs

| Disc | Code |
|---|---|
| USA | SLUS-01116 |
| Europe | SLES-03342 |
| Spain | SLES-03344 |
| France | SLES-03343 |

The language is the disc's. Each one builds to its own folder.

## Configurator

`Configurator.bat` opens one window for both games, this one and Search for Reptar (all seven discs):

- **Language:** it finds your disc images and says which language each one has. Picking one picks the disc.
- **Screen:** 4:3, 16:9, 21:9 or the shape of your screen. Wider shows more of the scene; nothing is stretched. Four minigames
  drawn for the TV stay 4:3 (Lick 'Em Stick 'Em, Baseball Toss, Bowl-Cano and Toss Your Cookies).
- **Smooth motion:** the game draws 20 or 30 pictures a second. This draws the ones in between, at the same speed and
  without delay. On by default.
- **Quality:** four presets, from the console's own picture to 4K with everything on.
- **Lighting:** ambient occlusion (HBAO), bounced light, contact shadows, reflections, bloom, ink outlines and depth of
  field, each with its strength. A new game starts on "Recommended"; "Off" is the picture as on the disc.
- **Colour:** looks, brightness, contrast, gamma, saturation, temperature, sharpening, vignette, grain and TV screens.
- **Clean sound:** crisper music and effects, with no distortion when everything plays at once. Off is as the console.
- **Sound, controls, game and extras:** the rest of what F1 has. A change shows at once, even with the game running.
- **HD textures:** pick a pack's folder and it is on, in every language, without copying it. It tells you when pictures
  are missing or damaged, or when the pack is for the other game.
- **Play:** the first time, it builds the game from your disc.

It needs the same as building by hand (below).

## Build and play

Windows, with Python 3, git and clang (llvm-mingw) on the PATH. The engine goes next to this folder, on its
`lighting` branch (or anywhere else, with its `recomp` folder named in `REPTAR_RECOMP`):

    git clone -b lighting https://github.com/The128ReBits/Rugrats-Search-for-Reptar-Recomp reptar-recomp
    git clone -b lighting https://github.com/The128ReBits/Rugrats-in-Paris-Recomp paris-recomp
    cd paris-recomp
    python build_paris.py "<your disc>.bin"

Run `build/<region>/RugratsParis.exe`. The program has the game's code inside: it is for you only, never share it.

| Key | |
|---|---|
| F1 | options: resolution, anti-aliasing, lighting, colour, skip the intro... |
| F2 (held) | the picture without lighting and colour effects, to compare |
| F5 / F7 | quick save / quick load (F6: slot) |
| Tab (held) | fast-forward |
| F9 / F11 | widescreen / fullscreen |

Two players: a second Xbox controller joins as player 2 when it is connected. F1 > Game/Input > "Player 2" gives that
place to the keyboard instead, or to the only Xbox controller when player 1 has a PlayStation one.

Settings live in `rugrats.ini`, next to the program.

## Textures

A ready-made HD texture pack for this port (10873 textures, 4x) is on ModDB:
[FULL](https://www.moddb.com/games/rugrats-in-paris-the-movie/addons/rugrats-in-paris-hd-textures-x4-full-the128rebits-pc-port), lossless, or
[COMPRESSED](https://www.moddb.com/games/rugrats-in-paris-the-movie/addons/rugrats-in-paris-hd-textures-x4-compressed-the128rebits-pc-port), same resolution and about half
the download. To make your own:

    python tools/textures_paris.py <folder> --disc "<your disc>.bin"
    python tools/hdpack_paris.py <mod folder> --model <4x model> [--grain-model <4x model>] --disc "<your disc>.bin" [more discs] [--extra <textures_dump>]

The first saves every texture on the disc. The second enlarges them with an AI model (PyTorch, NumPy, Pillow and
spandrel) and leaves a mod: put it in `mods/` next to the program and name it in `rugrats.ini` (`[mods]`, `enabled=<folder>`).
`--grain-model` uses a second model, mixed with plain smoothing, only in speckled spots (sand, grass, carpet) and soft
shades (sky, cloth, light), where some models invent patterns.
`--extra` adds what the game changes while it runs (blinks, mouths, water), from a dump made while playing with
`RUGRATS_TEXDUMP=1`.

## Not there yet

- Tested most with the USA disc. The other three start, quick save and run ten levels each; the rest of their levels weren't tried, nor were their memory cards, except saving with the Spanish disc.
- Nobody has played it from start to finish. Two players were only tried up to the first game.
- More than the original frame rate hasn't been tried.
- Windows only.

## Licence

MIT, see [LICENSE](LICENSE). A fan project, not connected with the game's owners.
