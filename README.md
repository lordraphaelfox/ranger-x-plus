# Ranger X Plus

**English** | [Português](README.pt-BR.md)

A mod for Ranger-X on the Mega Drive / Genesis. A second player drives the Ex-Up, the robot's bike. The picture is widescreen and moves at 60 frames a second, there are no lives, and the game saves your progress. Version 0.3 beta.

![The robot and player 2's bike under fire in stage 1, in the 400-pixel picture](imagens/tela-larga.png)

**[Download the mod (ranger-x-plus.bps)](../../raw/main/patches/ranger-x-plus.bps)**

The file is 7 KB and holds only the changes. To play, you need your own Ranger-X ROM.

> **The mod is made for the Genesis Plus GX Wide core in RetroArch, with CPU Speed (overclock) at 500%.** The wide picture only exists on that core, and the 60 frames only come out in full with the overclock.

This is my eighth published mod. The others are [Urban Strike Plus](https://github.com/lordraphaelfox/urban-strike-plus), [Zero Tolerance Plus](https://github.com/lordraphaelfox/zero-tolerance-plus), [The Immortal Plus](https://github.com/lordraphaelfox/the-immortal-plus), [X-Men 2 Plus](https://github.com/lordraphaelfox/x-men-2-plus), [Landstalker Plus](https://github.com/lordraphaelfox/landstalker-plus), [Alien Soldier Plus](https://github.com/lordraphaelfox/alien-soldier-plus) and [Castle of Illusion Plus](https://github.com/lordraphaelfox/castle-of-illusion-plus).

- [What the mod changes](#what-the-mod-changes)
- [How to apply the mod](#how-to-apply-the-mod)
- [How to play](#how-to-play)
- [What's missing and what can go wrong](#whats-missing-and-what-can-go-wrong)
- [How the mod was made](#how-the-mod-was-made)
- [The tools](#the-tools)
- [Building the mod from source](#building-the-mod-from-source)
- [Credits and license](#credits-and-license)

## What the mod changes

### Player 2 drives the Ex-Up

In the original, the Ex-Up follows the robot on its own. Now START on controller 2 hands it to a friend, at any point in a stage. START again, or 30 seconds without touching the controller, gives it back to the game.

- **The bike** drives, shoots, jumps and hovers. The hover has its own gauge, which refills on the ground.
- **The flying platform** of the air stages moves in every direction and shoots.
- **When the robot docks**, player 1 drives and player 2 becomes the gunner, aiming in 8 directions with automatic fire.
- **Whoever falls becomes a wreck** on the spot. The partner stays close for a second and a half and gets them back up. If both fall, the game goes on from the same place.
- **The camera** follows the middle point between the two. If the bike gets stuck, it's teleported to the robot.

![Player 2 flying the platform while the robot fights below](imagens/coop.png)

### No lives

- **Dying costs a second.** The robot explodes and comes back in the same place, with full health. There's no countdown and no game over.
- **The game saves** at the end of each stage: stage, difficulty, weapons and score. The menu gets CONTINUE and NEW GAME.
- **A hidden stage.** The ROM has one that can't be reached in the original. After you finish the game, it appears in the menu as EXTRA STAGE.

### Controls

- **X and Z change weapons** at any time, on a 6-button controller. In the original you had to be docked.
- **The robot turns around** in 67 milliseconds. It used to take 267.
- **The jet** accelerates twice as fast, with the same fuel tank.

### Picture and speed

- **Widescreen.** 400 pixels on the Genesis Plus GX Wide core. Three stages have maps narrower than that and keep the original view in the middle. The same ROM runs in 4:3 on the regular core.
- **60 frames a second, at the original speed.** The game updates 30 times a second. The mod draws one more frame between each two, with the scenery and the sprites halfway. Nothing runs faster, and there's no added input delay.

![A later stage, in widescreen](imagens/base.png)

## How to apply the mod

You'll combine two files: your ROM and the `.bps` from this repository. The ROM has to be this one:

| | |
|---|---|
| Name | Ranger X (USA) |
| Size | 1 MB (1,048,576 bytes) |
| CRC32 | `55915915` |
| MD5 | `4e8a318ba7f70b42816fbdafd2624bef` |
| SHA-1 | `2611c818ecb53edc7d561fce1a349acad6abff4a` |

The result has 1,114,112 bytes, CRC32 `A8E111E0` and MD5 `fe8282be78257e5f6b25ef082041c65e`. The European Ex-Ranza and the Japanese version won't work. Please don't ask for the ROM in the Issues. It isn't here and it won't be.

### In your browser

1. Download [ranger-x-plus.bps](../../raw/main/patches/ranger-x-plus.bps).
2. If your ROM is in a `.zip`, extract it first.
3. Open [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/).
4. Under **ROM file**, pick your ROM.
5. Under **Patch file**, pick the `.bps`.
6. Click **Apply patch** and keep the file it downloads. That's the modded game.

If you get a checksum error, your ROM isn't the one in the table. Compare the CRC32.

### On Windows, with Flips

1. Download [Flips](https://github.com/Sir-Walrus/Flips) and open it.
2. Click **Apply Patch**, pick the `.bps`, then the ROM.
3. Save it under a new name so you keep the original ROM.

## How to play

1. In [RetroArch](https://www.retroarch.com/), go to **Online Updater > Core Downloader** and get Genesis Plus GX Wide.
2. Open the ROM with that core.
3. In the core options, set **CPU Speed** to 500%.
4. Also in the core options, turn on **Remove Per-Line Sprite Limit**. The wide picture fits more enemies, and without it some sprites blink in the crowded stages.
5. Set controller 1 to 6 buttons.

At 400% and 500%, the tests get the extra frame in every update of all 13 stages. At 200% it comes out part of the time. At 100% the game runs without crashing, but the picture stays at 30 almost everywhere, and stages 5 and 9 slow down for a few seconds.

| Player 1 | What it does |
|---|---|
| A / C | look left / right and fire the main weapon |
| B or Y | special weapon (uses energy) |
| X / Z | previous / next weapon |
| UP | jet |
| DOWN | crouch; on top of the Ex-Up, dock |
| START | pause |

| Player 2 | What it does |
|---|---|
| START | join and leave |
| D-pad | drive the bike, move the platform, or aim when docked |
| B | shoot; when docked, lock the aim |
| C | jump; hold to hover |
| A | turn around |

Those are the default buttons for player 1. OPTIONS still has the other five layouts. Player 2 can use a 3-button controller.

## What's missing and what can go wrong

- **It needs people.** The testing behind this version is almost all automated, with a robot pressing buttons at random on both controllers. I have no report yet of a full run, alone or in co-op. The bike's jump and the platform's speed were picked by measurement and may feel off.
- **The bike takes damage when player 2 drives it.** The flying platform doesn't.
- **Player 2 sits out the vertical descent** near the end. That stage has no Ex-Up.
- **EXTRA STAGE may have no ending.** It's a development leftover, and the tests never finished it. To leave, pause and press B.
- **The poses still change 30 times a second.** Only the movement is at 60.
- **In the last boss fight** a background effect shows in the side bars.
- Nobody has tried it on real hardware.

Found something else? Open an [Issue](../../issues) with your emulator, the core, the stage and what happened. If you want to change the code, send a pull request.

## How the mod was made

I'm not a programmer. Like my other mods, this one is an experiment in using AI. I don't want to make money from it. I want to trade knowledge and share the fun with people who played these games.

Claude wrote the code, through Claude Code. I answered eleven rounds of questions about what the game should be before it wrote the first line, and said what was wrong when I saw it.

### The numbers

| | |
|---|---|
| Time | 2 days, December 18 and 19, 2026 |
| Mod code | about 3,200 lines of assembly |
| Automated tests | 9 |

### 1. No map

I found no public disassembly of Ranger-X. The only other hack we knew of was BillyTime!'s save patch, from 2022. Claude ran the game 57 times in MAME, recording which code ran, and used that to guide Ghidra. The number of routines found went from 408 to 746.

### 2. Two screens on my phone

The first build I opened on the phone showed the game squeezed to one side, with old pieces of the picture repeated next to it. The cause was the moment the game switches from the menu's resolution to the stage's. If it happens while the screen is blank, the Wide core reports 1,024 pixels instead of 400. The mod now makes the switch in the middle of the picture. The title had the opposite problem and lost its right edge.

### 3. The AI already knew how to drive

Player 2 has no physics of their own. The Ex-Up's AI already took "go left" and "go right" orders from the robot's X and Z buttons. The mod puts the second controller in that place, and gravity, walls and collisions still come from the game. With nobody on controller 2, the tests find the same memory, update by update, as in a build without co-op.

### 4. The frame in the middle

I asked if the game could run at 60 frames without getting faster. The game already waited one frame before showing what it had calculated. The mod uses that wait: it takes the previous positions and the new ones, and draws the average. To check that nothing else changed, the tests compare the game's memory with and without the extra frame.

The lessons from this mod are in [docs/lessons.en.md](docs/lessons.en.md). The method for changing a game without its source code is in the [Urban Strike Plus README](https://github.com/lordraphaelfox/urban-strike-plus#how-the-mod-was-made). The instructions Claude reads in this project are in [CLAUDE.md](CLAUDE.md), in Portuguese.

## The tools

Made for this project, in the [ferramentas](ferramentas) folder.

| Tool | What it does |
|---|---|
| `mdtest.py` | Runs the game with no window, presses buttons, reads memory and saves the screen |
| `mdtrace.py` | Shows which code writes to an address and which parts run |
| `mdghidra.py` | Drives Ghidra from the command line |
| `mdpatch.py` | Assembles the new code, applies it to the ROM, makes the `.bps` and runs the tests |
| `mdis.py` | Shows the instructions in a stretch of the ROM |
| `mdmame.py` | Runs the test scripts on MAME |
| `mdtool.py` | Reads the ROM header, fixes the checksum, compares files and exports graphics |

Made by other people, and there'd be no mod without them.

- [Genesis Plus GX](https://github.com/libretro/Genesis-Plus-GX) and [Genesis Plus GX Wide](https://github.com/libretro/Genesis-Plus-GX-Wide): emulation
- [MAME](https://github.com/mamedev/mame): debugging
- [Ghidra](https://github.com/NationalSecurityAgency/ghidra) and [ghidra_sega_ldr](https://github.com/lab313ru/ghidra_sega_ldr): reverse engineering
- [AS](https://github.com/flamewing/asl-releases): assembler
- [Flips](https://github.com/Sir-Walrus/Flips) and [Rom Patcher JS](https://github.com/marcrobledo/RomPatcher.js): patches

The full list is in [docs/ferramentas.md](docs/ferramentas.md), in Portuguese. What we found inside the game is in [NOTES.en.md](projetos/ranger-x/NOTES.en.md).

## Building the mod from source

You only need this to change the code. It takes Windows, Python 3.10 or newer and git. The code comments are in Portuguese.

1. Get the tools.

   ```powershell
   powershell -ExecutionPolicy Bypass -File ferramentas\setup.ps1 asl flips mame libretro
   pip install pillow numpy
   ```

2. Put your ROM in `roms\Ranger X (USA).bin`.

3. Generate the letters of the PLUS. They come from the game's own font, so they aren't in the repository.

   ```powershell
   python projetos\ranger-x\patch\gerar_titulo.py
   ```

4. Build and test.

   ```powershell
   python ferramentas\mdpatch.py projetos\ranger-x --testar
   ```

The game comes out at `projetos\ranger-x\build\ranger-x-plus.bin`, with the CRC32 of the result given above.

## Credits and license

Mod by SteveMauCarater, 2026, with code written by Claude, from Anthropic.

- **BillyTime!**, for the idea of saving at the end of each stage, from the Ranger-X save patch. The code here was written from scratch.
- **[The Cutting Room Floor](https://tcrf.net/Ranger-X)** and **[Sega Retro](https://segaretro.org/Ranger-X/Hidden_content)**, for the notes on the game's hidden content.

The mod, the text and the images that are mine are under [CC BY-NC-SA 4.0](LICENSE). You can modify and republish them, with credit and without selling. The tools in the `ferramentas` folder are under [MIT](ferramentas/LICENSE).

Ranger-X was made by Gau Entertainment and released by Sega in 1993. This project has no connection to either of them.
