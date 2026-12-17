# Dachshund Patrol

![Title screen](screenshots/title.png)

![In-game](screenshots/gameplay.png)

A 2D "Moon Patrol" style game built with Python + Pygame.
You control Daisy, a black & tan dachshund patrolling the moon's surface:
jump over craters/holes, shoot falling debris, and survive 5 stages of
increasing difficulty that cycle endlessly in ever-faster laps.

## Requirements

- Python 3.10+
- Pygame: `pip install pygame`

## Play without installing Python

Download `DachshundPatrol.exe` from the
[latest release](https://github.com/LongDogVibes/DachshundPatrol/releases) — double-click to play.

## How to run

```
python main.py
```

(or `python game.py` — same thing)

## Controls

### Keyboard

| Key | Action |
|---|---|
| Left / Right arrows (or A / D) | Move Daisy |
| Space | Jump |
| Left Ctrl / Right Ctrl | Shoot (hold for auto-fire) |
| Esc | Quit — prompts "Are you sure? [Y/N]" |
| Letters/digits + Enter | Enter initials on a new high score |
| Any key (title/gameover/win) | Start / retry |

### Xbox-style gamepad

| Control | Action |
|---|---|
| D-pad / left analogue stick | Move Daisy |
| A button | Jump |
| X button | Shoot |
| D-pad left/right (high-score screen) | Cycle letter at the cursor |
| A button (high-score screen) | Confirm letter / commit score on last slot |
| Start button | Start / retry |

Keyboard and joystick can be used together or separately.

## Gameplay

- **5 stages that cycle endlessly in laps** — after stage 5 comes a bonus
  round, then LAP 2 begins (stage 1 again, faster). Each lap adds
  +0.35 scroll speed and higher obstacle rates, so runs keep escalating.
- **Debris types:** boulders (roll toward you), mines (float in sine waves),
  hoppers (bounce along the ground).
- **Holes:** fall in and you lose a life. Debris never spawns on top of a
  hole, so every obstacle is passable.
- **3 lives.** Score by destroying debris: boulder 30, hopper 40, mine 50.
- **High scores:** the top 5 runs are saved to `scores.json` next to the game;
  qualify and enter your 3-letter initials. Win-screen rank:
  **S** (flawless, no deaths), **A** (1 death), **B** (2+).
- Each level starts and ends at a **dog kennel base** — reach the finish
  kennel to clear the stage and earn a **sausage** (shown on the HUD).
- Clear a stage by travelling its target distance (progress bar top-left).
- **Bonus sausage round** after every stage 5: no enemies, but holes remain.
  Collect all 25 sausages (run through the ground trails, hop for the arcs
  and hurdles — none are missable).
- **Safe respawn:** after a death, holes ahead of you are filled and new
  hole generation pauses for ~3 seconds, so deaths can't chain.
- **Atmosphere:** parallax starfields, drifting mountain ridge silhouettes,
  translucent crater shading, and retro synth sound effects.

## Files

- `main.py` — entry point
- `game.py` — game states, player, enemies, collisions, HUD
- `sprites.py` — procedural graphics (all drawn with Pygame primitives)
- `sounds.py` — procedural sound effects (no asset files needed)
- `terrain.py` — scrolling moon surface with holes
- `stages.py` — 5 stage difficulty configs

## Changelog

### v1.1

- Endless mode is now the default: the 5 stages cycle as laps with
  escalating difficulty (+0.35 scroll speed and higher obstacle rates per lap).
- Bonus sausage round after each stage 5: collect 25 sausages — all
  guaranteed collectable by running and jumping.
- Safe respawn runway: holes ahead of the respawn point are filled and new
  hole generation pauses briefly, eliminating chain deaths.
- Unified STAGE terminology across HUD and summary screens; the next-stage
  prompt now correctly shows "STAGE 1 LAP 2" after the bonus round.
- Joypad support for high-score initials entry; game over returns to the
  title screen when no high score is set.
- Visual polish: parallax star scrolling, dark mountain ridge silhouettes,
  translucent blue hole shading, resampled sausage sprite, cleaner HUD layout.
- Retro synth sound effects (jump, shoot, hit, pickup, stage jingle).

### v1.0

- Initial release.