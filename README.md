# Dachshund Patrol

![Title screen](screenshots/title.png)

![In-game](screenshots/gameplay.png)

A 2D "Moon Patrol" style game built with Python + Pygame.
You control a black & tan dachshund patrolling the moon's surface:
jump over craters/holes, shoot falling debris, and survive 5 stages
of increasing difficulty.

## Requirements

- Python 3.10+
- Pygame: `pip install pygame`

## Play without installing Python

Download `DachshundPatrol.exe` from the [v1.0 release](https://github.com/LongDogVibes/DachshundPatrol/releases/tag/v1.0) — double-click to play.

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
| Any key (title/gameover/win) | Start / retry |

### Xbox-style gamepad

| Control | Action |
|---|---|
| D-pad / left analogue stick | Move Daisy |
| A button | Jump |
| X button | Shoot |
| Start button | Start / retry |

Keyboard and joystick can be used together or separately.

## Gameplay

- **5 stages**, each faster with more debris and more holes.
- **Debris types:** boulders (roll toward you), mines (float in sine waves),
  hoppers (bounce along the ground).
- **Holes:** fall in and you lose a life. Debris never spawns on top of a
  hole, so every obstacle is passable.
- **3 lives.** Score by destroying debris: boulder 30, hopper 40, mine 50.
- Each level starts and ends at a **dog kennel base** — reach the finish
  kennel to clear the stage and earn a **sausage** (shown on the HUD).
- Clear a stage by travelling its target distance (progress bar top-left).

## Files

- `main.py` — entry point
- `game.py` — game states, player, enemies, collisions, HUD
- `sprites.py` — procedural graphics (all drawn with Pygame primitives)
- `sounds.py` — procedural sound effects (no asset files needed)
- `terrain.py` — scrolling moon surface with holes
- `stages.py` — 5 stage difficulty configs