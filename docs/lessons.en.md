# Lessons learned

Translated from [licoes.md](licoes.md). These are the ones that came out of Ranger X Plus. Those from the earlier mods are in [X-Men 2 Plus](https://github.com/lordraphaelfox/x-men-2-plus/blob/main/docs/lessons.en.md).

## Wide core at 1024 px of width: H32 → H40 switch in VBlank (Ranger X, 2026-12-19)

- **Symptom:** in RetroArch, the 400 px view squeezed to the left and "repeated scene and garbage blocks" in the rest of the
  screen, throughout the game. In mdtest, `md.image()` fails ("cannot decode image data") and `md._video` reports width 1024
  with a pitch of 1440 bytes (720 px): the first 400 px are the right picture, the rest is leftover from old frames.
- **Cause (measured by switching the mode line by line):** Genesis Plus GX Wide computes the wrong width when register 12
  goes from H32 to H40 during VBlank (lines `$E0`-`$FF` and `$01`); with the switch between lines `$10` and `$DF` it comes out
  400. It holds until the next mode switch. A game that goes from an H32 menu to the H40 stage writing the VDP table right
  after waiting for VBlank always falls into this.
- **Fix:** write the registers with the beam in the middle of the picture (read the V counter at `$C00008` until 32-191,
  mask at 7). Harmless on the normal core.
- **Test:** check the width reported by the core (`md._video[1]`) throughout the game, not only the picture: the defect does not
  show up in a capture cropped to 400. Before blaming the game for garbage in the margins, look at the width.
- **The same applies to H40 → H32 (section 4):** switching in VBlank, Wide reports 256 px but draws the H32 screen from
  x = 40: the 40 px on the right disappear (in Ranger X, the "X" of the logo, the PLUS and the end of the mod's credit). Switching in the
  middle of the picture it reports **336** (the 256 in the middle and 40 on each side, with whatever the plane has there: black or the scenery).
  Find all the writes to register 12 with `mdtrace --watch C00004:2:w` from boot to the end of the game (filter `=8C`) and pass
  each mode switch through the beam wait; in Ranger X they are only `$5D2` (H40), `$6068E` (H32 of the scenes) and `$65002` (H40
  at the end of the ending). That way there is no need to redo H32 screens in H40.
- **Test of all the screens** (`ranger-x/testes/teste_telas.py`): width ∈ {400, 336} on Wide and {320, 256} on normal
  every 10 frames, single-color bands outside the action, and the middle (x 40-295) of the Wide H32 menu equal to the normal
  menu. "Outside the action" = stage loop stopped; switching stages by writing RAM in the middle of the action freezes the last frame
  of the previous stage during the load (false positive): go through the stages with the real end of stage.

## Stage narrower than the wide view: black block with the color looked up every frame (Ranger X, 2026-12-19)

- A 320 px arena in a game with a streamer: what the wide view shows outside the map is the map repeated. The streamer can
  write an opaque high-priority block (the mod's tile) in the columns outside the original's view: black bars that
  cover plane B and the low-priority sprites, without touching the stage logic.
- No palette color stays black all the time (palettes animate). Instead of fixing an index, look up on every loop pass a
  black color in the palette copy in RAM (same palette line as the tile) and redraw the tile (32 bytes) only when it changes.
  In the flashes that paint the whole palette the bar lightens along with the screen, which does not look like garbage.
- Checking the wide screen cell by cell against the RAM map (`projetos/ranger-x/testes/wide.py`, `confere_planos`)
  catches what the picture does not: the original only shows garbage after vertical scrolling and on stage load, because scrolling
  horizontally the 512 px plane still holds the right columns.

## A hook that covers the target of a loop of the original (Ranger X, 2026-12-19)

- An 8-byte `hookjmp` at `$60506` covered the instruction `$60508`, the target of the `bne` of the wait loop itself; the
  "as in the original" path of the new routine jumped to `$60508`, in the middle of the `jmp`, and the game's ending froze. The
  `mdpatch` report does not warn (the hook ends on a whole instruction). Before going back to the original after a hook,
  check whether any branch of the covered stretch points inside it; if it does, redo the whole loop in the new routine.

## Co-op with P2 in an AI vehicle: swap the inputs the AI reads (Ranger X, 2026-12-19)

- **Instead of writing new physics, make the AI obey P2.** The Ex-Up AI already had the commands "go left/
  right" (P1's X/Z) and the shot fired by a flag. The mod saves those inputs, puts in P2's, calls the original
  routine and gives back P1's afterwards: gravity, collision, walls and drawing stay the same. What did not exist (commanded
  jump, hover, aim) goes in by touching only the velocity before the routine.
- **"Without P2 = original" is proven by RAM, loop pass by loop pass, against the same ROM built without the section** (`-D SEM_COOP=1`),
  not against the original (section 1 already changes everything). Run at 400% so that each snapshot falls between two loop passes; at 100% a loop pass
  crosses frames and the snapshots catch states halfway. Ignore only the mod's RAM, the stack and the counters of the V-int and of the
  logo screens (those change with CPU cycles, not with logic).
- **A 1-frame tap is lost if the loop reads the held controller at 30 Hz**: collect the edges in the V-int (OR into a byte) and consume them
  in the loop. This applies to joining with START and to zeroing the idle counter.
- **Death and damage in a test: call the game's own routine**, do not write the health. A trigger in RAM only in the test
  build (`ifdef TESTE`, `[testes] defs = TESTE=1`) calls DanoRobo/DanoAcoplado in the loop; the test exercises the same
  path as an enemy shot.
- **"Stuck" test with two players**: leaning on the edge waiting for the partner is normal. It only counts as stuck when the
  two are on opposite edges (one cannot reach the other) or the vehicle left the view vertically.

## Extras of a mod: no lives, save, menu, control (Ranger X, 2026-12-19)

- **"No lives" through the path of the game's continue, without the deduction.** Instead of inventing a return, the mod waits for the
  explosion to end and does what the continue's START does (health, invulnerability, velocities zeroed), minus the `subq` of the
  lives. The continue count never starts because the explosion counter stops at `$F` instead of going past it.
- **A real end of stage in a test: make the game see 0 targets**, do not write the next stage. A hook only in the test
  build on the `tst` of the targets (`ifdef TESTE`) leads to the real end-of-stage path, where the save writes; writing `v_fase`
  skips exactly the code you want to test.
- **Turning off and on = another process with the written SRAM.** `mdtest` accepts one MD per process and `load_sram` only before
  the first frame; after that `md.sram()` returns only the used part (pad with `$FF` before reloading).
- **Measure control against the original ROM from the same state, and away from ceiling and floor.** The jet seemed to spend
  more and brake less until it turned out that the mod's robot, faster, hit the stage ceiling (velocity zeroed) in the middle of the
  measurement. Measure over few loop passes, in an open spot, and check the sequence loop pass by loop pass before trusting the number.
- **"Same fuel" with greater acceleration:** computing the spend with the variation the original would have (from the
  current velocity) keeps the spend per loop pass in flight; the takeoff gets cheaper because it lasts fewer loop passes.
- **Text in the game's menu: use its text routines** (text, cursor) and only swap the list; the up/down loop
  and the "confirm" stay in the mod, but the exit (new game, options) goes back to the original code.
- **Hidden stage without a guaranteed ending: give a way out** (here, pause + B, the path of the pause code) before
  offering it in a menu, even more so in a mod without game over, where there is no other way to leave.
- **Ending credits may roll in another mode** (here after the normal ending, in title mode, and only on normal):
  look for the text in VRAM over the whole ending before concluding that a page does not show up.

## Wrapping up a mod: screens, sprites per line and content without an end (Ranger X, 2026-12-19)

- **Sweep the screens by width, not only by picture:** one script per core (title cycle without touching, menu and options,
  the stages in sequence through the real end of stage, the ending up to the title) sampling `md._video[1]` every 10
  frames catches a video mode defect that no capture shows (`ranger-x/testes/teste_telas.py`, ~15 s).
- **Sprites per line: measure in the SAT, separated by owner.** Reading the list (register 5, links) of a savestate every 6
  frames and counting, per line, who goes past 20/25 sprites or 320 px gives what disappears and whose it is (tile). Compare with the
  original in the same stage, but know that random play diverges (another seed = another place = another count, up to 5x):
  conclude from what belongs to the mod (HUD, P2's shots: position in the list and lines they occupy), not from the total. A mod HUD early
  in the list never disappears; the `.opt` with `no_sprite_limit` solves it in RetroArch.
- **Development stage unlocked as an extra:** prove the ending before promising. Teleporting through RAM may not stick
  (Ranger X puts the robot back at the previous spot on the next frame); long, invincible random play says how far you
  get. Without a proven ending, leave a way out (pause + button) and say so at delivery.

## Game at 30 Hz: an interpolated intermediate frame gives 60 on screen without speeding up the game (Ranger X, 2026-12-19)

**General rule (2026-12-19): every mod optimization aims for 60 frames/s on screen without speeding up the
game.** A game whose logic runs at 30 Hz (waits 2 V-ints per loop pass) gets an interpolated intermediate frame; the
logic, the controller reading and the timings stay as they are. Code to reuse: `ranger-x/patch/interpola.asm`;
tests: `ranger-x/testes/teste_interpola.py`.

- **First find when loop pass N shows up.** In Ranger X the logic finishes, the wait counts T1 (the "middle" V-int, which in the
  original only adds to the counter) and only at T2 do the SAT and the scrolling of N go to the VDP. That is, the game already shows N one frame
  after finishing it: if the logic finishes before T1, RAM holds the whole N and the screen still shows N-1, and the T1 frame
  can receive the average of the two **with no extra delay at all**. If the game showed N as soon as it finished, the middle one would require
  delaying the picture by half a step (one more frame of delay): measure with the MAME trace (mask, `IRQ 6`, where the
  scrolling and the SAT DMA are written) before choosing.
- **Scrolling:** redo the routines that write H-scroll and VSRAM (full screen, per line, per cell) with the saved value of
  N-1 + half of the difference; big difference = jump (stage change, teleport), the new one counts. Round
  H-scroll and VSRAM so that the middle camera is an integer and the same one the sprites use.
- **Sprites without knowing about objects:** hook the routines that put a piece in the list (in Ranger X there are three) and record, for
  each piece, an owner key (address of the caller + the object pointer, a5) and the position. In the next loop pass the
  k-th piece of a key in N links with the k-th of the same key in N-1; the piece moves half of the displacement
  discounting the camera: `middle = N-1 + (displ + camera)/2 - camera/2` (with an integer middle camera, the HUD, which does not
  change, does not jitter). A piece that is new, unpaired or jumped stays where it is in N. The pose (tiles) is that of N: animation at 30.
- **Plane streamer: the new row may not be in VRAM.** Plane A is 256 px tall and the streamer writes the
  new row of N only after showing N; the middle one, half a step ahead of N-1, showed the row from the other side of the plane.
  Take N's row to VRAM before the middle one (before T1 if it does not show in N-1's view, which is the normal case; after
  T1 if it does) and clamp the vertical middle to the window of valid rows. Columns did not need it (plane 512, view 400).
  Check with `confere_planos` on the middle frames (`tol` = half a step).
- **Write only in VBlank.** At 100% the T1 V-int sometimes serves a game request and gives the CPU back 10-70 lines after
  VBlank; DMA at that time is slow and tears the picture. Test the V counter on waking up and give up on the middle one if it is past the
  start of VBlank; measure in the test build whether any write finished outside it.
- **Do not charge the cost to those who get nothing:** recording the pieces in every loop pass cost ~30 lines in the logic and made the game
  2-4% slower at 100%, where there is almost never a middle one. Record only in the loop pass following one that finished on time; compare the
  speed at 100% with the build without it, in long plays (3600 frames), because random play diverges.
- **At 100% CPU there is almost no middle frame**, because the logic of Ranger X runs past T1 in almost every loop pass (only one stage finishes
  earlier in ~40%). At 200% it comes out in most loop passes and at 400-500% in all of them. What gives 60 at 100% is optimizing the
  logic itself until it fits before T1. A slow loop pass stays as in the original, without a middle one and without harm.
- **Large buffers: check the "free" RAM with a sentinel before using it.** Ranger X's 3.5 KB went to a range
  that `mdtrace --escrita` reported as never written, but the sentinel in mdtest showed the title/menu writing into it
  (code copied to RAM). Free only in the stages: the hooks only write into it in stage mode.
- **Prove the game did not change:** with the same input, the game's RAM loop pass by loop pass (md5, ignoring the mod's RAM, the stack and
  the V-int counter) and the frame on which each loop pass ends have to be equal to those of the build without the interpolation
  (`-D SEM_INTERP=1`), with and without P2, at 400%.
- **Tests that catch a real defect:** each scrolling value of the middle one between the previous and the next (224 lines,
  VSRAM, H-scroll), a change on every frame in constant movement (60/s against 30/s in the build without), the middle SAT equal
  to that of N with the pieces at half a step, pieces paired by tile between N-1 and N, no middle frame in the pause and the title, planes
  against the map on the middle frames, and the cost (lines spent, loop passes with a middle one) at 100/200/400/500%.

**Second case, Beyond Oasis (2026-12-24), `beyond-oasis/patch/interpola.asm`:** what changed from the recipe above.
- **Sprite list of only N-1 on hand at T1:** when the tiles of N's animations only go to VRAM at T2, use in the middle one the
  list of N-1 (pose and tiles already in VRAM) with the pieces moving toward N. If the game builds N's list after T1, that of
  N-1 is still whole in RAM: move the pieces right in it, without a buffer.
- **Mark per object instead of per piece:** if a single loop draws all the objects, mark there the first piece and the
  object's position (8 bytes each). It costs much less than a key per piece, and nothing gets linked to an unrelated position: whatever
  spawns, vanishes, changes type or jumps stays still in the world. A shadow is a separate mark (it does not follow the height).
- **Look for the pass that already uses T1.** Tiles that did not fit in the DMA made the game redo the list and send it at T1; ~10%
  of the passes were left without a middle one in crowded rooms, and only the room-by-room test showed it.
- **Middle of the scrolling on wraps:** H-scroll wraps at 512 or 1024 and VSRAM at the plane height (256): take the
  difference in that size before dividing. And if the V-int only rewrites the scrolling when asked, ask for it again for T2,
  otherwise the screen keeps the middle one's.
- **Comparing the logic with the build without:** the address of the routines and the timing within the frame change; copy the RAM from one
  build to the other, sample with the pass settled and ignore only what is proven to be about drawing (list, streamer),
  with the reason written next to each range.
