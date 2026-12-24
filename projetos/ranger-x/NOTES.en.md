# Ranger X (USA)

English translation of [NOTAS.md](NOTAS.md). The code comments are in Portuguese.

Conventions: "mdtest" = measured in `mdtest.py` (Genesis Plus GX); "mdtrace" = watch/bp/coverage in MAME; "Ghidra" =
reading of the code (`mdghidra.py ranger-x dis/decomp/xrefs/faixa`); "search" = scan for a byte pattern in the whole ROM.
Names in parentheses are the ones from Ghidra and from `patch/simbolos.inc`.

## Base ROM

- No-Intro file: `Ranger X (USA).bin` (copy in `roms/`).
- CRC32 55915915; SHA-1 2611c818ecb53edc7d561fce1a349acad6abff4a.
- Size 1 MiB; region U, NTSC export only; I/O "J6" (6-button controller declared).
- Public disassembly: there is none.
- **The boot checks the checksum** (`$32C-$354`): it sums the words from `$200` to the header's end of ROM (`$1A4`) and
  compares with `$18E`; if wrong, it goes to `$41C` (single-color screen, endless loop). `mdpatch` redoes the checksum, so it passes.
- Region: `$C14D` reads the console version; only NTSC export (`$80`) enters the loop; otherwise `$1264`, region screen.
- Vectors: initial SP `$FFFE00`; all exceptions go to `$200` (endless nop/nop/bra loop): crash = frozen game.
  V-int `$FAE`, H-int `$FDE` (only `rte`).
- SRAM: none. Header without `RA`; 0 references to `$200000-$3FFFFF` and to `$A130xx` (Ghidra, `faixa`).

## Goal of the mod

Ranger X Plus: widescreen, optimization, co-op with P2 on the Ex-Up, no lives, save at the end of the stage, agile control.

## Modes and loop

| Address | What it is | How I found it |
|---|---|---|
| `$3E8` (LacoModos) | boot loop: `jsr ($3F8 + v_modo&$1F)` | Ghidra |
| `$FFBE04` (v_modo) | 0 logos `$798`, 6 → `$14D6`, `$0C` title `$14E0`, `$12` menu `$157E`, `$18` game `$3184`, `$1E` ending `$14F4` (goes back to 0) | Ghidra + mdtest |
| `$FFC14E` (v_voltas) | **loop counter**: +1 per loop pass at `$AFB0`; 30/s; zeroed in the demo | mdtest (goes up 30 per 60 frames) + Ghidra |
| `$FFC258` (v_vints) | +1 on every V-int (`$FAE`); the loop wait requires 2 and zeroes it | Ghidra |
| `$FFC254` (v_pedidoVint) | request to the V-int (index &$3C into table `$FDC`); the V-int zeroes it | Ghidra |
| `$FFC252` | counter decremented in the V-int | Ghidra |
| `$FFFFFC` | "init": warm boot mark | Ghidra |

- Cold boot zeroes `$FFFE00-$FFFFFF`; every boot zeroes `$FF0000-$FFFDFF`.
- **The game loop runs at 30 Hz**: it waits 2 V-ints. "No slowdown" = 30 loop passes/s at `$FFC14E`.

### All the VBlank waits (search for byte patterns in the whole ROM)

| Address | Type | Who calls it |
|---|---|---|
| `$A1F6` (EsperaVoltas) | `cmpi.w #2,$C258 / bcs`: V-int counter. The pattern `0C78 xxxx C258` only shows up here | end of every game loop pass (`$A190`, FimQuadro) |
| `$B532` (EsperaVB) | **VB bit of the VDP status**: waits VB=0, then VB=1, D0+1 times | 18 callers: pause, menu, `$13F4`, `$1E90`, `$21BC`, reset `$1284` |
| `$60506` (EsperaVBCena) | same wait on the VB bit, in the scene bank | `$600D2`, `$60266`, `$60774`, `$6367C`, `$63BC6` |
| `$D974` (EsperaPedidoVint) | `move #$2500,SR / tst.b $C254 / bne` | `$8AE` |
| `$30A`, `$69A`, `$60002`, `$6064A` | DMA waits (status bit 1), not VBlank waits | — |

No `STOP` in the ROM (the 3 `4E72` found are data).

Section 1 (`patch/otimo.asm`): the four of them sleep with `STOP` until the V-int. Facts used:
- The V-int (`$FAE`, fixed vector) always adds 1 to `$FFC258`, in the first instruction after the `movem`. After the VDP
  initialization (`$5D2`) reg 1 never loses the V-int bit: values measured in the savestate every 3 frames over 9000 frames of
  title and demo and in a game with pause, stage, game over and ending: `$14`/`$04` only at boot, then `$74`, `$64`, `$24`.
- `$B532` and `$60506` become V-int counting (change of `$FFC258`). Before the initialization (`VINT_ON` = 0) and with the
  mask at 6-7 they follow the original. **Title, demo and ending run with the mask at 7** (`$FFC258` stopped the whole
  time, measured): there the scene wait keeps reading the VB bit, as in the original.
- The loop at `$60506` goes back to `$60508` (in the middle of the hook): the original's path was redone entirely in the new routine
  (the first version jumped to `$60508` and froze the ending).
- At 500% (stage 19, 1800 frames) the emulation spends 31-40% less time than the same ROM with the waits awake
  (`-D DORME=0`).

## Stages

| Address | What it is | How I found it |
|---|---|---|
| `$FFCC74` (v_fase) | record of the requested stage | mdtest (writing + TRANS=0 loads it) |
| `$FFCC76` (v_faseCarregada) | loaded record; the outer loop reloads when it differs from v_fase and TRANS=0 | Ghidra + mdtest |
| `$FFF036` (v_transicao) | transition count; end of stage writes field 31×2+2 | Ghidra |
| `$FFF080` (v_conjunto) | set of stages (copy of `$FFFE08`, 0-3) | Ghidra |
| `$22B8` | first record of each set: [0, 15, 29, 43] | Ghidra |
| `$22C0` | records of `$40` bytes; -1 in record 57 terminates | Ghidra |

Record fields (words): 0 map (`$100` = ending); 1 palette; 6/7 minimum X/Y (16-blocks); 8/9 size (blocks;
camera maximum = size×16 − 320 / − 224); 10/11 starting position; 13 shadow/highlight (reg 12 = `$8C89`); 15-17
sprite sets; 18 opening (scene; 0 = none); 19 reg 11, scrolling (0 full, 2 per cell, 3 per line); 20/21
background routine (`$D71A` through table `$C4E6`, `$E540` through `$C526`, `$D71E` through `$BE86`); 23 Ex-Up (1 bike, 2
flying platform, 0 none); 24/25 Ex-Up position; 27 reg 7; 28 maybe music; 30/31 TRANS.

Set 1 (normal), measured in mdtest (all of them load and the robot walks, `teste_base.py`):

| Reg | Map | Size (px) | Note |
|---|---|---|---|
| 15 | 3 | 5936×256 | scrolling 2, Ex 1 (bike), opening 5 |
| 16 | 12 | 320×256 | boss arena, Ex 1 |
| 17 | 5 | 4096×1024 | S/H, Ex 1, opening 6 |
| 18 | 15 | 3872×224 | scrolling 3, Ex 1 |
| 19 | 2 | 8176×480 | S/H, Ex 2 (platform), opening 7 |
| 20 | 11 | 496×256 | boss, Ex 2 |
| 21 | 4 | 496×8192 | vertical upward, starts at Y 7920, Ex 2, opening 8 |
| 22 | 13 | 2032×464 | Ex 2 |
| 23 | 1 | 8176×496 | S/H, Ex 2, opening 9 |
| 24 | 14 | 16384×224 | scrolling 3, Ex 1 |
| 25 | 7 | 16384×256 | scrolling 3, Ex 1, opening 10 |
| 26 | 10 | 336×8192 | vertical downward, no Ex-Up |
| 27 | 6 | 320×224 | final boss, Ex 1 |
| 28 | `$100` | — | ending (scene 3) → logos → title (measured) |

- **Record 14** (map 0, 8192×512, Ex 1, after the ending of set 0): unreachable in the normal game, hidden stage. It loads and the robot
  walks (mdtest).
- Sets 2 and 3 repeat the maps with other palettes (difficulties).
- **Stages narrower than 400 px:** 16 and 27 (320) and 26 (336).
- **End of stage:** with v_morto=0 and `$FFE652` (v_alvos, recounted on every loop pass) = 0, `$FFF00C` (v_fimFase) goes up to
  `$E0`; then v_fase+1 and TRANS.

## Robot

| Address | What it is | How I found it |
|---|---|---|
| `$FFC128`/`$FFC12C` (v_roboX/Y) | position 16.16 | mdtest (moves with the d-pad) |
| `$FFC130-$FFC13C` | velocities (limit ±`$200000`) | Ghidra |
| `$FFD722` (v_vidaRobo) | health 0-`$3E`; damage at `$A3B6` (DanoRobo) and `$A48E` (DanoAcoplado) | mdtest + Ghidra |
| `$FFD728` (v_morto) | dead: counts up to `$F`, then CONTINUE | mdtest |
| `$FFD6FC` (v_energia) | energy `$F80`; the main shot spends it; recharges while docked | mdtest |
| `$FFD6FA` (v_arma) | current weapon (via `$F090`) | Ghidra + mdtest |
| `$FFDAFA-$FFDB00` (v_armas) | available weapons; new game [1,1,0,0,0,0,0] | mdtest |
| `$FFD72A` (v_controle) | virtual controller: bit 4 shot, `$40` look left, `$20` look right; `$D72B` bits 2/1/0 = Ex left/special/Ex right | Ghidra (`$4738`/`$4768`) |
| `$FFD4B8` (v_olha) | side it is facing | mdtest |
| `$FFD4BC` (v_virando) | turn counter: 8 loop passes (~267 ms) until v_olha changes | mdtest (A/C) |
| `$FFF034` (v_invuln) | invulnerable (`$40` on continue); pause only works with 0 | mdtest |
| `$4798` (Robo), `$663E` (ArmasRobo) | routines | Ghidra + coverage |

- **Shot:** the fire rate is per loop pass; holding B and tapping B give the same energy spent in 120 frames (724); the game already
  auto-fires with B held (mdtest).

## Ex-Up

Mode 1, bike (`$6D3E`, ExUpMoto):

| Address | What it is | How I found it |
|---|---|---|
| `$FFD6CA`/`$FFD6CE` (v_exX/Y) | position | mdtest |
| `$FFD6D2`/`$FFD6D6` | velocities (X up to 10) | Ghidra |
| `$FFD6C6` (v_exOn) | present | Ghidra |
| `$FFD6C8` (v_acopla) | 0 loose, 1 mounted, 2→3 docked, 4 undocking | mdtest (`teste_base`) |
| `$FFF016` (v_vidaExUp) | health; 0 → explodes (`$D6E2` ≥ `$14`), the robot carries on | mdtest |
| `$FFE530` (v_trocaArma) | 1 = docked; enables weapon switching and energy recharge | mdtest |
| `$FFF01A` | alternates the collision | Ghidra |

- Mounted: robot within X ±16 and Y −16..−22; it stays at X = exX, Y = exY − 16. Down docks (only the vehicle, can jump,
  switches weapon); up releases.
- Loose AI: stays on screen (screen X 8..`$120`; constant 288 at `$732A`), follows the robot's left/right d-pad,
  X/Z command it directly, shoots when the robot turns with A/C (`$CC9A/$CC9C`, at `$71AE`), has gravity.
- Damage while docked (`$A48E`) kills both. The Ex-Up's health comes back on continue.

Mode 2, flying platform (`$7B9A`, ExUpVoo), stages 19-23: `$FFE318` (v_voaOn), X at `$FFE31A` = f(robot), sways in
a sine, shoots sometimes (`$E528`). The robot stays on top; crouching facing right docks (`$FFE52A` 1 → 2, switches weapon);
up releases (3 → 0).

## Camera

| Address | What it is | How I found it |
|---|---|---|
| `$FFC094`/`$FFC090` (v_camX/Y) | camera | mdtest |
| `$FFC84A/$C84C/$C84E/$C850` | minimum X/Y, maximum X/Y; maximum X = width×16 − `$140` at `$36FC` | Ghidra |
| `$FFE544` (v_camDx) | look-ahead `$70`/`$D0`, approaches by 1/16 | Ghidra |
| `$FFE546` (v_camDy) | `$80` + velocity×4, approaches by 1/8 | Ghidra |
| `$3C34` (SegueCamera) | moves up to 16 px per loop pass; called from `$55B8` (robot), `$6EF8`, `$6FFE`, `$715A` (Ex-Up) | Ghidra |
| `$3B82` (LimitaCamera) | clamps to the limits | Ghidra |
| `$FFC120`/`$FFC122` | camera − `$80` | Ghidra |
| `$FFEA74` | shake | Ghidra |

## Screen

- VDP: plane A `$C000`, B `$E000`, window `$D000` with regs 17/18 = 0 (**no window**), SAT `$D800`, H-scroll `$D400`,
  reg 16 = `$01` (64×32 cells: plane 512 px wide).
- **HUD entirely in high-priority sprites** (mdtest, SAT): top left corner (x 16-80, y 16-32), bottom
  left (x 16-80, y 200-216), bottom middle (x 160-240), bottom right (x 280-312, y 190-214), radar at the top in the
  middle (x 144-190, y 16-56), one dummy sprite at (1,1). 26-35 sprites on the test screen.
- SAT in RAM `$FFC8AC` (v_sat); DMA to `$D800` at `$A226`, after the wait `$A1F6`. Lists at `$FFCB2C`, `$FFD72E`,
  `$FFD9AE`. `$FFC8AA` counts sprites (up to `$4F`).
- **Sprite clipping** `$BB0C`/`$BB6A`: accepts X (+`$80`) between `$60` and `$1C0` (up to 320 px) and Y between `$60` and `$160`.
- **Streamer** (when `$E314` ≠ 0): `$BA9A`; rows `$B7DC` (StreamerLinhas: 24 blocks of 16 = 384 px per row,
  when camera Y crosses 16 px); columns `$B928` (StreamerColunas: new column 22 blocks = 352 px ahead, 16 blocks
  tall). Block map at `$FF0A04`, blocks of 8 bytes at `$FF0000`.
- Width constants (search in the immediates of the executed code): 320 at `$36FC`, `$9652`, `$96D6`, `$973E`, `$97F6`,
  `$9840`, `$98B6`, `$9914`, `$B03E`, `$B1AE`, `$B3AC`, `$1B8A4`, `$1F898`, `$20D04`; 288 at `$732A`, `$14930`,
  `$615D2`; 448 (`$1C0`) at `$7FDA`, `$BB16`, `$BB74`, `$169DC`, `$16A0E`, `$60436`; 352 (`$160`) at `$7FE6`, `$BB22`,
  `$BB80`, `$120A6`, `$12192`, `$122D4`, `$123F6`, `$125DE`, `$169E8`, `$16A14`, `$1B7EC`, `$1E2F2`, `$23802`, `$6043E`,
  `$61600`; 272 at `$A0A4`, `$A136`, `$B1E6`, `$B202`, `$C652-$C6C4`; 336 at `$A14E`; 384 at `$B1F2`, `$16FC2`,
  `$2083C`, `$6126E`, `$614A6`; 160 at `$FB0A`, `$10FB0`, `$152C4`, `$1532C`, `$16FB0`, `$1F658`.
- Object table at `$FF7E00`, `$40` bytes per object (+`$04` type, +`$06` X, +`$0A` Y; to be checked).
- Scenes (opening, ending) in their own bank from `$60000` on, with work RAM at `$FFF600-$FFF64F` and
  `$FF7800-$FF7DFF` (code copied to RAM and executed there: 273 PCs at `$FF7800+`, coverage).

## Controls

| Address | What it is | How I found it |
|---|---|---|
| `$4A0` (LerPad6) | reads controller 1 with 6 buttons | Ghidra |
| `$FFC11C` (v_pad) | SACBRLDU; `$FFC11D` = MXYZ in bits 3-0; up+down together zero the d-pad | Ghidra + mdtest |
| `$FFC256` (v_padNovo) | pressed now | mdtest |
| `$4AE` | port 2 reader (`$FFC11E`, `$A10005`) **with no caller** | Ghidra (`xrefs`) |
| `$588`/`$596` (LerPads3) | the pause reads **both** ports with 3 buttons and merges (OR) port 2 into v_pad | Ghidra |
| `$FFFE06` (v_esquema) | scheme 0-5, tables `$4738` (B, C, A) and `$4768` (X, Y, Z) → v_controle | Ghidra + coverage of all 6 |

Scheme 0: B shot; A looks left; C looks right; up jet; down crouch/dock; X Ex-Up to the left; Z Ex-Up to the
right; Y special. **Weapon switching only while docked** (v_trocaArma=1): Y previous, B next, animation at `$FFDAF8`.

## Lives, death, menu

| Address | What it is | How I found it |
|---|---|---|
| `$FFFE02` (v_vidas) | lives (3 in a new game) | mdtest |
| `$FFF01E` (v_continua) | continue count (`$140` loop passes) | mdtest |
| `$FFF020` (v_gameOver) | game over, 1..`$E0`, then mode 0 | mdtest |
| `$FFFE04` (v_opcoesOk) | the menu initializes FE04=1, FE06=0, FE08=1, FE0C=100000 when FE04=0 | Ghidra + mdtest |
| `$FFFE08` (v_dificuldade) | difficulty 0-3 = set | Ghidra |
| `$FFFE0A` (v_demo) | 1 demo; **2 = leftover demo recorder** (records inputs at pointer `$F074`, which points into ROM) | Ghidra |
| `$FFFE0C` (v_proxVida) | HI SCORE (the name turned out wrong; see "Extras") | Ghidra + mdtest |
| `$FFFE10` (v_pontos) | score (zeroed at start) | Ghidra |
| `$FFF094` (v_codigo) | progress of the pause code (11 = accepted) | mdtest |
| `$FFD6C2` (v_passoAPasso) | frame advance of the pause | Ghidra |

- Death: with lives > 0, START during the count → lives −1, health and Ex-Up `$3E`, invulnerable `$40`, **continues in the same
  place**. **There are no checkpoints.** Without START, the count ends in game over; with 0 lives, game over right away. Game over →
  logos → title in 571 frames (mdtest).
- Menu: up/down choose, START/A/B/C confirm; options through table `$1DEA`, code at `$1E90-$2000`.
- **Pause code** (table `$5DBC`): up down up down up down C B A right left. In the pause, B skips the stage
  and A turns on frame advance (mdtest).

## Free RAM (proven)

- Blocks never written in 52 MAME runs (`--escrita`, whole game: all the stages of sets 0, 1 and 3,
  docking, platform, death, game over, ending, demo, options, 6 schemes): `FF4AA0-FF5FFF`,
  `FFF0A0-FFF5FF`, `FFF650-FFFD2F`, `FFFE20-FFFFFF` and smaller pieces (`FFC0A0`, `FFC1D0`, `FFC320`, `FFC430`, `FFC600`,
  `FFC700`, `FFE290`, `FFE360-FFE51F`, `FFEAE0-FFEC7F`, `FFECA0-FFEDFF`, `FFEE10-FFEFFF`).
- `mdghidra faixa`: no instruction reads or writes `FFF0A0-FFF5FF`, `FFF700-FFFBFF` and `FFFE14-FFFEFF` (only fake "DATA",
  tables read as pointers). `FF4AA0-FF5FFF` is next to map buffers (`$FF4A0C` written at `$E7F2`): avoid.
- Stack: starts at `$FFFE00`; the lowest address written in `$FFF000-$FFFDFF` was `$FFFD30` (V-int on top of the loop).
- **Sentinel** (`testes/teste_ram_livre.py`, PASSED): `$FFF100-$FFF5FF`, `$FFF700-$FFFBFF` and `$FFFE20-$FFFEFF` written
  at the title remain intact after the menu, the 14 stages played (with docking), death, continue, two game overs,
  pause code, ending, credits and 9000 frames of title/demo.
- **For the mod:** `$FFF700-$FFFBFF` (1280 bytes) main; `$FFF100-$FFF5FF` (1280) reserve. `$FFFE20-$FFFEFF` survives
  warm boot (for data that must last between games).
- **In use (v0.3):** `$FFF700-$FFF8EF` (sections 1-3 up to `$F89F`, interpolation `$F8A0-$F8EF`), `$FFF100-$FFF47F` (H-scroll
  of the middle frame) and `$FF5000-$FF5E3F` (SAT and registers of the middle, H-scroll of N-1).
- **`$FF4000-$FF5FFF` is a scene buffer, not free RAM:** MAME's "never written" above was wrong for it. In the
  title → menu switch, code copied to RAM (`$FF78B0`-`$FF7A0C`, a1 = `$FF4C00`...) writes into it (found with the
  sentinel of `teste_ram_livre` in the original and `mdtrace --watch`). In the stages nobody touches it: sentinel intact in the 14
  stages (entering through RAM) and in the 12 real stage transitions (with the openings). That is why v0.3 only writes into its
  buffers there in stage mode (`$FFBE04` = `$18`), and `teste_ram_livre` now writes the sentinel around them when
  entering each stage.

## Widescreen and speed

- Main loop counter: `$FFC14E`, 30/s.
- VBlank wait: `$A1F6` (V-int counter `$C258`); outside the game `$B532`/`$60506` (VB bit of the status). All of them
  sleep since section 1.
- Camera X/Y and limits: `$FFC094`/`$FFC090`; `$FFC84A-$C850`; maximum X computed at `$36FC` (width×16 − 320).
- Streamer: columns `$B928` (22 blocks ahead), rows `$B7DC` (24 blocks); plane of 64 cells (512 px).
- Sprite list: `$FFC8AC`, DMA at `$A226` to `$D800`; clipping at `$BB0C`/`$BB6A` (`$1C0`).
- Width constants: see "Screen".
- **Original at 100/400/500%** (`teste_velocidade.py`, 13 stages × 1200 frames, random input, wide and normal):
  100% → 30.0 loop passes/s in 11 stages; stage 19 average 28.6-28.8 (min 21, 1-2 s below 25) and stage 23 average 27.8-28.2
  (min 20, 3 s below 25); worst loop pass 4 frames. 400% and 500% → 30.0 in all, worst loop pass 2 frames (the goal). No
  crash in any.

## Widescreen (section 1, `patch/wide.asm` and `patch/comum.asm`)

| Address | What it is | How I found it / what the mod does |
|---|---|---|
| `$38A` | boot: RAM cleared, screen off, before initializing the VDP | Ghidra; detection hook (`SondaWide`) |
| `$5D2` (IniciaVdp) | writes the 19 registers of table `$648` (H40 `$8C81`); called at boot, `$41C` and game entry `$3184` | Ghidra; the mod writes with the beam on lines 32-191 (1024 px defect, below) |
| `$B850-$B8BA` | fetch of the streamer's new row (24 blocks from `C826-1`, buffer `$FFC25E`) | Ghidra; redone with 29 blocks from `C826-4` in buffer `$FFF740` |
| `$B8DA`/`$B8E0` | row writer: buffer and count (`#$17`) | Ghidra; the mod's buffer and count |
| `$B96A`/`$B990` | new columns of plane A: `C826 + 22` / `C826 - 1` | Ghidra; `+24` / `-4` on Wide |
| `$B6E2`/`$B708` | the same on plane B (`moveq #-1` + `bra`) | Ghidra |
| `$B9F2` | column fetched (buffer `$FFC3AE`, 16 blocks), before computing the position | Ghidra; black block in the narrow stages |
| `$FF0A04` | block map of plane A (index `(row<<C82E) + column`, masks `C832`/`C834`); blocks of 8 bytes at `$FF0000` | Ghidra + mdtest (the test rebuilds the screen from it) |
| `$C836`/`$C83A`/`$C83E`/`$C842`/`$C844` | the same for plane B (pointers, shift and masks); camera of B `$C80A`/`$C80C` | Ghidra |
| `$FFE314`/`$FFDB0E` | streamer of plane A / of B on (24 and 27 draw A through another routine) | Ghidra + mdtest |
| `$36FC` | camera maximum X = width − 320 (minimum = field 6 × 16); `$3B82` applies it, the maximum beats the minimum | Ghidra; limits hook (CamLimites) |
| `$C59C` | end of the loop pass (`FimVolta`, mask at 7) | Ghidra; hook for the black block color |
| `$FFE552` | copy of the palette in RAM (64 colors; line 2 always has a black one, in the narrow stages) | mdtest (CRAM compared with RAM) |
| `$7FD4/$7FDA`, `$BB10/$BB16`, `$BB6E/$BB74`, `$169D6/$169DC`, `$169FA/$16A0E` | clipping of sprite pieces at hardware X `$60`/`$1C0`; an object outside the clipping does not move | Ghidra (search of the immediates) |
| `$9642`... `$9914` (9 routines) | screen collision grids `$FF6A04`/`$FFE660`: `[camera, +320]` | Ghidra |
| `$12092/$120A6` and 6 more; `$1B890`, `$238C8` | hit windows `[camera − 32, +352]` and `[camera, +320]` | Ghidra |
| `$50B4`/`$50C0` | robot held on screen: camera − robot between `-8` and `-$136` | Ghidra |
| `$732A`/`$7354` | bike Ex-Up AI: x on screen between 8 and `$120`; `$FFD6CA` = Ex-Up x | Ghidra + mdtest |
| `$B218`, `$B232`, `$B240`, `$B2EC` | hardware X of the left-side HUD (`$90`, `$B0`) | Ghidra |
| VRAM `$DFE0` (tile `$6FF`) | zeroed in all stages (scan of the tiles never used in the 13 stages; also `$5D8`, `$5FD-$5FE`, `$6BC-$6BF`, `$6E0-$6FF`, `$7B7-$7BF`) | mdtest; tile of the black block |

Mod RAM: `$FFF700-$FFF72F` (variables; list at the top of `wide.asm`), `$FFF740-$FFF827` (row buffer).

- **Genesis Plus GX Wide defect (measured here, applies to any game):** if the H32 → H40 switch happens in VBlank
  (lines `$E0`-`$FF` and `$01`), the core starts reporting 1024 px of width (the buffer has a pitch of 720) until the next
  mode switch: in RetroArch the 400 view shows up squeezed to the left and the rest is garbage from old frames. Lines
  `$10`-`$DF`: correct 400. The original switches from the menu to the game in VBlank: the whole game came out with 1024.
  mdtest's `md.image()` fails in this case; `testes/wide.py` (`imagem`) decodes with the pitch and crops 400.
- Title and menu are H32. In the original, Wide reported 256 and drew from x = 40 (right side cut off: the "X" of the
  logo, the PLUS and the credit); with the switch to H32 in the middle of the picture (section 4, `comum.asm`) it comes out 336, centered.
- Constants that are not about width (checked): `$B03E`, `$B1AE`, `$B3AC`, `$14930`, `$FB0A`, `$A0A4`..., `$C652`,
  `$1E2F2` (fixed centered positions); `$1E3D0`, `$1FE66`, `$2000E` (random effects inside the screen); `$155D6`
  (vanishes at camera − 256). `$1F898`/`$20D04` (scrolling of the bosses' plane B) stayed as they are: stage 20 checks out in the picture.

## Co-op (section 2, `patch/coop.asm`)

New findings about the game (Ghidra + mdtest, section 2 session):

| Address | What it is | How I found it |
|---|---|---|
| `$3B24`/`$3B28` | `bsr ExUpMoto` / `bsr ExUpVoo` in the stage loop (`$3B1A`) | Ghidra (`dis $3B1A`) |
| `$FFD72A` (v_controle) | the bike AI reads the low byte: bit 0 = "Ex-Up to the right" (Z), bit 2 = to the left (X); bits 3/2 of the high one = the robot's d-pad, which it follows | Ghidra (`$6D3E`) |
| `$FFCC9A`/`$FFCC9C` | "robot turned with A/C": fires the loose Ex-Up's shot at `$71AE` (written by Robo at `$49CA-$4A02`) | Ghidra + mdtest |
| `$FFD6DA` | Ex-Up side (1 right), only changed in the docked branch `$7012-$708C`; the sprite uses it | Ghidra |
| `$FFD70C` | on the ground = 2, goes down 1 per loop pass; the AI's wall jump sets vy = −6 | Ghidra + mdtest |
| `$FFD6E2` | frame of the Ex-Up wreck (= `$D728` + `$14`, `$7A50`); does not draw with `$F01E` ≠ 0 | Ghidra |
| `$7BB6`/`$7BDE` | platform: follow the robot in X (except map `$B`, stage 20) / automatic shot at the targets | Ghidra |
| `$82F6` | creates a projectile: copies `$C85C-$C89B` into one of the 32 slots of `$FFCCA4` (`$40` bytes); spends no energy | Ghidra |
| `$DC52` | direction table: 256 longs (x, y) of magnitude 64; angle 0 up, `$40` right | Ghidra |
| `$B4E2` | hit test on the robot (box `$D4A6/$D4AA` 32×32 against d0-d3), 44 callers | Ghidra (`xrefs`) |
| `$A3B6`/`$A48E` | DanoRobo / DanoAcoplado (d0 = damage); death zeroes `$D722` and `$F016` (`$A418`) | Ghidra |
| `$B19C` | InicioVolta: `addq $D728` (death count); at > `$F` sets `$F01E` = `$140` | Ghidra + mdtest |
| `$B0EE` | continue: `$F034`=`$40`, health and Ex-Up health `$3E`, `$FE02` − 1 | Ghidra |
| `$5648` | drawing of the robot's wreck (`$563E-$56C8`, 4 pieces) | Ghidra |
| `$6D92` | bike: test of "robot on top" (mounts) | Ghidra |
| `$5C4` | frame advance of the pause: it already read port 2 and mixed it into `$C11C` (the mod removes its START) | Ghidra |
| `$D980` | random draw: deterministic LFSR (`$C118`); the HV counter is only read in the waits → extra cycles do not change the game | Ghidra |

Hooks (all on a whole instruction, checked in the `mdpatch` report): `$FB2` V-int (reads port 2), `$3B24`
(before/between/after ExUpMoto and ExUpVoo), `$55B8` (robot camera → midpoint), `$B4E2` (hit on P2's bike),
`$A3B6`/`$A48E` (damage to P2), `$A418` (robot dead with P2 alive: keeps the Ex-Up health), `$B19C` (wreck held /
return to the spot), `$5648` (wreck blinks), `$6D92` (fallen bike does not mount), `$7BB6`/`$7BDE` (P2's platform), `$5C4`.

Mod RAM (`$FFF840-$FFF86C`): `F840` port 2 held (S A C B R L D U), `F841` new presses (V-int), `F843` P2 in
control, `F844` idle (frames, 1800 = leaves), `F846` hover bar (45), `F848` aim angle, `F84A` shot wait,
`F84C` bike down, `F84D` fallen robot held, `F84E` revive (45 loop passes), `F850` bike invulnerability, `F852` hit
was on the bike, `F853` P2's platform in this loop pass, `F854` teleport count, `F858` presses of the loop pass, `F85A` stage (zeroes
on change), `F85C-F861` saved AI inputs, `F862` camera in the middle; counters for the tests: `F863` jumps,
`F864` teleports, `F866` revives (high robot, low bike), `F868` returns to the spot, `F86A` shots of the gunner and of the
platform; `F86C` damage trigger (only the `TESTE` build). HUD tiles: VRAM `$DC00` (tiles `$6E0-$6F4`).

## Extras (section 3, `patch/extras.asm`)

| Address | What it is | How I found it |
|---|---|---|
| `$B0EE-$B188` | the game's continue: invuln `$40`, `$C256`=0, **`subq` lives (`$B0FC`)**, dead=0, continue=0, health/Ex `$3E`, `$CC7A-$CC86`=-1, `$C130-$C13C`=0 | Ghidra |
| `$B19C` | `addq.w #1,v_morto` (dead ≠ 0, no count); goes past `$F` → `v_continua = $140` (`$B1AE`) | Ghidra |
| `$3B6E` | game over exit: v_modo=0, `$C89C`=0, `rts` of TelaJogo | Ghidra |
| `$FFFE02` | lives: only shown on the continue screen (`$B0BE`); ending bonus `$20CCA` (lives x 10^7); extra life every 200 thousand (`$FFBE`, max. 9) | Ghidra |
| `$FFFE0C` | actually the HI SCORE (shown on the title), not "next life" | mdtest |
| `$FFEA6C` | score (accumulator of SomaPontos); `$FFFE10` is the displayed copy | Ghidra + mdtest |
| `$FFDB06` | copy of v_arma (`$6758`) | Ghidra |
| `$3184` TelaJogo | `$31D2` weapon=0, `$31DA` set=difficulty, `$3220` lives=3, `$3238-$3268` weapons [1,1,0..], `$3270` score=0, **`$3290` v_fase = 1st of the set** (8 bytes), `$3298` loop of each stage (target of the `bne` at `$3B68`), **`$329E` move.w v_fase,d0**; map `$100` → v_modo `$1E` | Ghidra |
| `$C5C6`/`$C60C` | end of stage: `tst v_alvos`; `$FFF00C` up to `$E0`; **`$C60C` addq.w #1,v_fase** (6 bytes, only at a real end) | Ghidra + mdtest |
| `$5CA4`-`$5CF6` | pause: `tst d7` (code accepted), A → frame advance, B → `$5CC8` skips the stage (`$5CF2` addq v_fase) | Ghidra |
| `$22B8` | first record of each set [0, 15, 29, 43]; record 13/28 = ending, 14 = hidden stage | Ghidra |
| `$17B6` | title menu: `lea $1C80` (blank line) + START line 16 / OPTIONS 18, cursor `$20A2` (d0 col, d1 line, d2 char), confirm `$C256 & $F000`; new game `$186A`, options `$1890` | Ghidra + mdtest |
| `$2132` | text on the title's plane A: a3 text, d2 column, d3 line; tile = ASCII - `$20`, attribute `$E000` | Ghidra |
| `$16CC` | `jsr $2132` of "GAU ENTERTAINMENT" (line 24); line 27 free | Ghidra + VRAM |
| `$1602-$1668`, `$163C` | logo zoom (15 pieces of table `$1506`, d7 `$200`→`$40`); `$163C jsr $21BC` sends the sprite list | Ghidra |
| `$BB0C` | puts one sprite piece: d0 x, d1 y, a0 attribute, a1 size | Ghidra |
| VRAM `$7780-$803F` | zeroed on the title (tiles `$3BC-$401` free); the PLUS uses `$3C0-$3D7` | mdtest (VRAM) |
| `$4862-$48CA` | P1's v_controle through schemes `$4738` (ABC) and `$4768` (XYZ → bit 2 Ex left, 1 special, 0 Ex right); `$48CA move.w d7,v_controle`; the demo rewrites it right after (`$48D0`) | Ghidra |
| `$7376`/`$7380` | ExUpMoto reads bits 2/0 of `$FFD72B` (only readers); bit 1 read at `$67B0` (docked switch) | Ghidra (`xrefs`) |
| `$663E` ArmasRobo, `$678E` | switch: `tst v_trocaArma`/`beq $68A0`; `$67E0` common path (d7 previous, d6 next); animation `$FFDAF8`, new weapon at `$674E` | Ghidra |
| `$4A30`/`$4A60` | `addq.w #1,v_virando` (turns in 8 loop passes; shot blocked while turning, `$4B34`) | Ghidra + mdtest |
| `$4F9A`/`$4FBC` | jet: up and fuel `$FFCC8C` > 0; vy `$FFC134` -= `$C000` (min. -8 px); spend = Δvy>>14; recharge +1 every 2 loop passes up to `$C0` (`$500A`) | Ghidra + mdtest |
| `$61612` | 8 page pointers of the credits (read by `$6154A`, after the normal ending, in mode `$0C`): flag 0 small font (`$6749E`, ASCII - `$20`), 1 large font (`$674D2`, `;` = space); `$61744` producer; the page `$61766` "THE END" did not show up in the normal ending | Ghidra + mdtest (VRAM) |
| `$63C9E`, `$63DF8` | scene "DEBUG MODE": `$FFF602 == $100D` in a 3D scene (`$63B3A` → `$FF8C00`=1) | Ghidra |
| `$A05A` | counts one target (v_alvos recounted on every loop pass, d0/d1 = target position); stage 14: targets at (2784, 320) and (3520, 320) | Ghidra + mdtrace `--bp` |

- The easy ending (record 13) only shows "CONGRATULATIONS / LET'S CHALLENGE NORMAL RANK"; the credits roll after the
  normal one (record 28), already in title mode.
- Stage 14: the robot, on foot and docked, gets as far as x ≈ 3618 (pillar); the radar points backward; the random tests did not
  finish it (v_alvos reaches 0 for moments, because the targets out of range are not counted).
- Mod RAM (section 3): `$FFF880-$FFF89C` (names in `extras.asm` and `testes/rx.py`). SRAM: progress at `$200010`
  ("RX", stage, set, weapon, `$DB06`, 7 weapons, score, sum), beaten at `$200040` ("RZ", n, n xor `$5A5A`).
- Mod hooks: `$B19C` (only with `SEM_COOP`; otherwise section 2's ContaMorte calls `MorteSolo`), `$C60C`, `$17B6`,
  `$3290`, `$329E`, `$5CA4`, `$48CA`, `$678E`, `$4A30`/`$4A60` (patched to `addq #4`), `$4FBC`, `$163C`, `$16CC`,
  `$6162A` (pointer of the producer page), header `$1B0` (SRAM); only in the test build, `$C5C6`.

## Wrap-up (section 4)

| Address | What it is | How I found it |
|---|---|---|
| `$6068E` | `move.w #$8C00,$C00004`: the only switch to H32 in the game (scenes: opening credits, title, menu, options, ending and credits), right after the H40 table of `$6065E` written at `$6060E` | `mdtrace --watch C00004:2:w` from boot to the end of the ending (record 28), filter `=8C` |
| `$65002` | `move.w #$8C81,$C00004`: back to H40 at the end of the ending | same |
| `$3430`/`$343C` | `$8C81`/`$8C89` (S/H) on stage entry: H40 → H40, no effect on Wide | same |

- **Hooks** (`comum.asm`, `CenaH32`/`FinalH40`/`TrocaModo`): the register 12 write waits for the beam between lines
  32 and 191 (`EsperaLinhaMeio`, the same as in `$5D2`). On Wide the H32 screen comes out 336 px (before, 256 cut off); on normal
  nothing changes beyond a few microseconds.
- **Bands of the H32 screens on Wide:** black in the menu, the options, PRESS START and the ending. The opening credits show
  the plane A landscape in the bands (64-cell plane, the landscape continues seamlessly; checked by image) and the
  logo, when zooming in, sends letters through the bands for ~20 frames. Accepted (it is not garbage).
- **Sprites per line** (SAT read every 6 frames, 2400 frames per stage, random play, limit 20/320 px on normal and
  25/320 px on Wide): the original already drops sprites in the crowded stages (23: ~6400 sprite-lines lost in 400 samples).
  The mod loses more with P2 (15: 6960 against 1996 of the original; 21: 5888 against 1358; 23: 13719 against 6488) because the
  wide view draws more objects and random play by two goes to more crowded places; the count varies a lot between
  seeds. P2's HUD (9 sprites on lines 16-59) enters the list early (positions 10-23): it never disappears, and the losses
  in its band do not go up with P2 (513-598 against 625-2080 without it). Live P2 shots: 0.8 on average. Decision: no
  code change; the delivery `.opt` turns on `no_sprite_limit` (like Castle and QuackShot).
- **Extra stage (record 14):** 6 random games of 40000 frames, invincible: the robot reaches the pillar at x = 3620 and does not
  get past, knocks down 1 of the 3 targets and the other 2 remain (counter 2 to the end). Teleporting through RAM does not stick (the robot goes back
  to the previous spot on the next frame). No reachable ending proven: the way out is pause + B.

## Intermediate frame (v0.3, `patch/interpola.asm`)

| Address | What it is | How I found it |
|---|---|---|
| `$A190` (FimQuadro) | builds SAT N in RAM (`$FFC8AC`), list 1 (`$BB0C`/`$7FB4`) and then list 2 (`$D72E`/`$D9AE`, from `$BB6A`), sorts at `$99CA` (links only) | Ghidra + trace |
| `$A1F2-$A1FC` | the wait for 2 V-ints (`$C258`), with `move #$2500,sr` before: hook `IntEspera` (takes the `move` to see the pending V-int) | MAME trace (masks) |
| `$A204`, `$B532` | mask 7, zeroes the counter; waits one more V-int (T2) and does the SAT DMA (`$9A92`: a0 source, d0 words, d1 = 2, a1 destination) | trace |
| `$D496` | `movea.l $E540,a0 / jmp (a0)`: the stage's background routine (table `$C526`, field 20 of the stage) writes H-scroll and VSRAM; `$D638` waits for line `$E8` and writes the palette from `$FFE5D2` | Ghidra |
| `$D4EE`, `$D49C` | full screen: H-scroll A = -`$C094`, B = -`$C80A` at `$D400`; VSRAM A = `$C090` (`$D49C`: +`$100` if `$EA82` = 0), B = `$C80C` | same |
| `$D532`, `$D56C`, `$D5B2` | per line: DMA of `$1C0` words from `$FFDB10` (the last two shift the table by `$C80C`*4) | same |
| `$D5F6` | per cell: 28 longs from `$FFDB10` into `$D400+i*$20` (`$D930` sets the address); calls `$B8C4` | same |
| Stages (set 1) | 15 → `$D5F6`; 16/22 → `$D49C`; 14/17/21/23/26 → `$D4EE`; 18/20/24/27 → `$D532`; 19 → `$D5B2`; 25 → `$D56C` | RAM `$E540` per stage |
| `$BB0C`, `$BB6A`, `$7FB4` | the only ones that write pieces into the list (apart from the title `$21xx`): d0 x, d1 y, a0 attribute, a1 size, d2 sort key; `$7FB4` = multi-piece object (anchor d0/d1 → d7/d6, table a1). a5 = the object ("self"): becomes the owner's identity | Ghidra + `--watch` on the list |
| Hooks | `$BB56`, `$BBB8`, `$800A` (record of each piece: key = who called + a5, anchor); `$A190` (`IntFimQ`, keeps how many are from list 1) | `mdpatch` (whole instructions) |
| `$B7DC` / `$B8C4` | row streamer of plane A: in the logic, adds the camera Y step into `$C814`; crossed 16 → `$C828` ±1 and puts row `$C828`+14 (going down) or `$C828`-1 (going up) in the queue `$C25E` (`$C81A` = 1). `$B8C4` takes the queue to VRAM only at the presentation of N (T2). Camera Y = 16*`$C828` + `$C814`, always | `mdis` + per-frame probe |
| `$FAE` | V-int: +1 to `$C258`; if `$C254` ≠ 0, serves a request (table `$FDC`). At 100% this sometimes gives the CPU back 10-70 lines after VBlank | probe of the line on waking up |

- **Loop pass timing:** the screen shows loop pass N at T2, one frame after the logic finishes. At 100% the logic almost always
  runs past T1 (stage 15: 80 of 80 loop passes; only 26 finishes earlier in ~40%); at 200% 30-100% depending on the stage; at 400% and 500%
  100% (the middle one comes out in every loop pass). With the logic running at mask 7 (`$AE8A`), "ran past T1" = bit 7 of the
  VDP status (V-int pending) or `$C258` ≥ 2.
- **Cost** (screen lines spent in the preparation, `INT_LIN*` in the test build, Wide, random play): 500% average 14-37;
  400% average 17-49, max. 67; 200% average 31-98; 100% average 40-146 (in the rare loop passes on time). The writing in VBlank: H-scroll, VSRAM, SAT by DMA and the streamer
  row (`$B8C4`, ~33 lines at 100%: that is why it goes before T1 when it does not show in N-1, and zeroes `$C81A` so that the presentation of N
  does not redo it).
- **Recording only when useful:** the piece hooks only record in the loop pass following one that finished before T1
  (`INT_GRAVA`); recording always, at 100% the game lost 2-4% of loop passes.
- **RAM:** variables `$FFF8A0-$FFF8EF`, buffers `$FF5000-$FF5E3F` (stage mode only) and `$FFF100-$FFF47F` (see
  "Free RAM").

## Free space in the ROM

- Not measured yet; the new code goes after the end of the ROM (expands; allowed). Sections 1 to 3 occupy `$100000-$101DFF`
  (approx.; the `mdpatch` report gives the exact end).

## Ghidra

- Coverage `cob.txt`: 23847 PCs (57 runs); 746 functions (408 before).
- 94 names (routines and RAM) → `patch/simbolos.inc`.

## Diary

- 2026-12-18: first findings.
- 2026-12-19: section 0: map above, test suite (`rx.py`, `teste_base`, `teste_ram_livre`, `teste_velocidade`).
- 2026-12-19: section 1: widescreen and sleeping waits (`wide.asm`, `comum.asm`, `otimo.asm`; `teste_wide`,
  `teste_otimo`, `wide.py`).
- 2026-12-19: section 2: co-op, P2 on the Ex-Up (`coop.asm`, `coop_tiles.inc`; `teste_coop`, P2 in `teste_velocidade`).
- 2026-12-19: section 3: extras (`extras.asm`, `titulo_dados.inc`, `gerar_titulo.py`; `teste_extras`, death without lives
  in `teste_base`, `teste_ram_livre` and `teste_coop`).
- 2026-12-19: section 4: H32/H40 switch in the middle of the picture (`comum.asm`), `teste_telas`, sprites per line, extra stage,
  final test suite, BPS v0.2, delivery.
- 2026-12-19: v0.3: intermediate frame (`interpola.asm`, `teste_interpola`; `confere_planos(tol=)` in `wide.py`,
  new sentinel in `teste_ram_livre`).
