"""Stage configuration for Dachshund Patrol.

Each stage is a StageConfig describing how hard it plays.
Tweak these numbers to rebalance the game quickly.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class StageConfig:
    name: str
    # Scrolling
    scroll_speed: float          # px per frame the terrain scrolls
    target_distance: int         # px of scrolling needed to clear the stage
    # Terrain generation (per 60 frames)
    hole_chance: float           # chance per column that a hole spawns (post-gap)
    hill_chance: float           # chance a new feature is an elevation change
    hole_width: tuple            # (min, max) width of holes in columns
    hole_gap: tuple              # (min, max) flat columns guaranteed between holes
    # Enemy spawning (chance per frame at 60fps)
    boulder_rate: float
    mine_rate: float
    hopper_rate: float
    # Enemy behaviour
    boulder_speed: tuple         # (min, max) px/frame boulders roll left
    mine_amplitude: float        # vertical bob of floating mines
    hopper_jump: float           # upward velocity of hoppers
    # Palette tint per stage (sky bands, ground)
    sky_top: tuple
    sky_bottom: tuple
    ground_hi: tuple
    ground_body: tuple
    ground_deep: tuple


# Colours are RGB tuples.  Stages get progressively darker / weirder.
STAGES = [
    StageConfig(
        name="STAGE 1 - MOONRISE MEADOW",
        scroll_speed=3.0,
        target_distance=3200,
        hole_chance=0.045,
        hill_chance=0.35,
        hole_width=(40, 80),
        hole_gap=(55, 90),
        boulder_rate=0.010,
        mine_rate=0.000,
        hopper_rate=0.000,
        boulder_speed=(2.0, 3.5),
        mine_amplitude=0.0,
        hopper_jump=0.0,
        sky_top=(8, 10, 30),
        sky_bottom=(35, 30, 70),
        ground_hi=(190, 195, 215),
        ground_body=(110, 112, 135),
        ground_deep=(55, 56, 75),
    ),
    StageConfig(
        name="STAGE 2 - CRATER CANYON",
        scroll_speed=3.6,
        target_distance=4000,
        hole_chance=0.055,
        hill_chance=0.35,
        hole_width=(45, 95),
        hole_gap=(48, 80),
        boulder_rate=0.014,
        mine_rate=0.006,
        hopper_rate=0.000,
        boulder_speed=(2.4, 4.2),
        mine_amplitude=22.0,
        hopper_jump=0.0,
        sky_top=(20, 8, 25),
        sky_bottom=(80, 35, 60),
        ground_hi=(215, 175, 160),
        ground_body=(130, 95, 90),
        ground_deep=(60, 40, 45),
    ),
    StageConfig(
        name="STAGE 3 - BONEYARD BELT",
        scroll_speed=4.2,
        target_distance=4800,
        hole_chance=0.065,
        hill_chance=0.30,
        hole_width=(50, 110),
        hole_gap=(42, 68),
        boulder_rate=0.018,
        mine_rate=0.009,
        hopper_rate=0.006,
        boulder_speed=(2.8, 5.0),
        mine_amplitude=30.0,
        hopper_jump=9.0,
        sky_top=(6, 14, 20),
        sky_bottom=(20, 70, 70),
        ground_hi=(170, 210, 180),
        ground_body=(85, 120, 100),
        ground_deep=(35, 55, 48),
    ),
    StageConfig(
        name="STAGE 4 - SOLAR STORM",
        scroll_speed=4.9,
        target_distance=5600,
        hole_chance=0.075,
        hill_chance=0.28,
        hole_width=(55, 120),
        hole_gap=(36, 58),
        boulder_rate=0.022,
        mine_rate=0.013,
        hopper_rate=0.009,
        boulder_speed=(3.2, 5.6),
        mine_amplitude=38.0,
        hopper_jump=10.5,
        sky_top=(25, 10, 5),
        sky_bottom=(120, 55, 20),
        ground_hi=(230, 190, 140),
        ground_body=(150, 100, 60),
        ground_deep=(70, 45, 30),
    ),
    StageConfig(
        name="STAGE 5 - THE LONG DOG SINGULARITY",
        scroll_speed=5.6,
        target_distance=6400,
        hole_chance=0.085,
        hill_chance=0.24,
        hole_width=(60, 140),
        hole_gap=(30, 50),
        boulder_rate=0.026,
        mine_rate=0.017,
        hopper_rate=0.012,
        boulder_speed=(3.6, 6.4),
        mine_amplitude=46.0,
        hopper_jump=12.0,
        sky_top=(2, 2, 10),
        sky_bottom=(40, 10, 60),
        ground_hi=(200, 160, 230),
        ground_body=(95, 70, 130),
        ground_deep=(40, 28, 60),
    ),
]