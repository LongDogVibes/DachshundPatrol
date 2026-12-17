"""Scrolling lunar terrain for Dachshund Patrol.

The surface is a heightmap: a list of column heights sampled every
STEP pixels.  Holes are gaps in the heightmap where the dog will
fall if it doesn't jump.  Hills raise/lower the ground.

Bookkeeping model
-----------------
* ``heights[i]`` is the surface height of world column ``col0 + i``.
* ``col0`` advances when columns are pruned from the front, so the
  list always starts at (or just behind) the left edge of the screen.
* ``holes`` stores ``(world_start_col, width_cols)`` in absolute world
  columns, so hole queries are independent of pruning.
"""
import random

import pygame

STEP = 8  # horizontal resolution of the heightmap (px per column)


class Terrain:
    def __init__(self, width, ground_y):
        self.width = width
        self.base_y = ground_y          # nominal ground line (screen y)
        self.col0 = 0                   # world column stored at heights[0]
        self.heights = []               # surface y per world column
        self.holes = []                 # (world_start_col, width_cols)
        self._scroll_px = 0.0            # total pixels scrolled
        self.reset()

    # ------------------------------------------------------------- API
    def reset(self):
        self.col0 = 0
        self.holes = []
        self.hole_zones = []             # (world_x0, world_x1) ranges where holes never spawn
        self._hole_cooldown = 0
        self._scroll_px = 0.0
        # pre-fill a full screen of flat ground
        n = self.width // STEP + 16
        self.heights = [self.base_y] * n

    def update(self, dx, stage):
        """Scroll the world by dx pixels and generate new terrain ahead."""
        self._scroll_px += dx
        # generate columns until the world covers the screen + margin
        needed_px = self._scroll_px + self.width + 32
        while (self.col0 + len(self.heights)) * STEP < needed_px:
            self._gen_column(stage)
        # prune columns that have scrolled off the left edge
        keep = self.width // STEP + 16
        excess = len(self.heights) - keep
        if excess > 0:
            del self.heights[:excess]
            self.col0 += excess
            self.holes = [(s, l) for s, l in self.holes if s + l > self.col0 - 4]

    def ground_y_at(self, world_x):
        """Screen-y of the ground surface at absolute world x."""
        col = int(world_x // STEP)
        idx = col - self.col0
        idx = max(0, min(idx, len(self.heights) - 1))
        return self.heights[idx]

    def _in_hole_zone(self, world_x):
        """True if this world x sits inside a base's hole-free zone."""
        for x0, x1 in self.hole_zones:
            if x0 <= world_x <= x1:
                return True
        return False

    def in_hole(self, world_x, width=0):
        """True if the horizontal span [world_x, world_x+width] overlaps a hole."""
        c0 = int(world_x // STEP)
        c1 = int((world_x + max(width, 1)) // STEP)
        for start, length in self.holes:
            if c1 >= start and c0 < start + length:
                return True

    def fill_holes_between(self, world_x0, world_x1):
        """Fill any hole overlapping world span [world_x0, world_x1] with
        solid ground, and pause new hole generation for that distance.
        Used to guarantee a safe respawn runway after a death."""
        c0 = int(world_x0 // STEP)
        c1 = int(world_x1 // STEP)
        kept = []
        for start, length in self.holes:
            if c1 >= start and c0 < start + length:
                # overwrite the pit-floor columns with flat ground
                i0 = start - self.col0
                i1 = i0 + length
                lo = max(0, i0)
                hi = min(len(self.heights), i1)
                for i in range(lo, hi):
                    self.heights[i] = self.base_y
            else:
                kept.append((start, length))
        self.holes = kept
        # no fresh holes for at least this many generated columns
        self._hole_cooldown = max(self._hole_cooldown, c1 - c0)
        return False

    def screen_x(self, world_x):
        """Convert an absolute world x to a screen x."""
        return world_x - self._scroll_px

    # ------------------------------------------------------- generation
    def _gen_hill(self, stage):
        """Append one gently sloped hill column."""
        last = self.heights[-1]
        rise = random.choice((-2, -1, 1, 2)) * random.randint(6, 16)
        new = max(self.base_y - 90, min(self.base_y + 40, last - rise))
        delta = max(-10, min(10, new - last))      # step gently
        self.heights.append(last + delta)

    def _gen_column(self, stage):
        col = self.col0 + len(self.heights)   # world column being generated
        r = random.random()
        if self._in_hole_zone(col * STEP):
            # keep the area around a base flat and hole-free
            self.heights.append(self.base_y)
            return
        if self._hole_cooldown > 0:
            # no holes for a while after each hole: guaranteed flat runway
            self._hole_cooldown -= 1
            if r < stage.hill_chance:
                self._gen_hill(stage)
            else:
                self.heights.append(self.heights[-1])
            return
        if r < stage.hole_chance:
            wmin, wmax = stage.hole_width
            w = max(3, random.randint(wmin, wmax) // STEP)
            for _ in range(w):
                self.heights.append(self.base_y + 90)  # deep pit floor
            self.holes.append((col, w))
            self.heights.append(self.base_y)           # landing lip
            gmin, gmax = stage.hole_gap
            self._hole_cooldown = random.randint(gmin, gmax)
        elif r < stage.hole_chance + stage.hill_chance:
            self._gen_hill(stage)
        else:
            self.heights.append(self.heights[-1])

    # ---------------------------------------------------------- drawing
    def draw(self, screen, stage):
        """Render the terrain strip aligned with world/collision coords.

        World column c must be drawn at screen x = c*STEP - scroll so the
        rendered holes line up exactly with the hitboxes used by
        ``in_hole()``.  heights[0] is world column ``col0``, so every
        drawn x is shifted left by ``off = scroll - col0*STEP``.
        """
        w = screen.get_width()
        h = screen.get_height()
        off = self._scroll_px - self.col0 * STEP
        cols = min(len(self.heights), int((w + off) // STEP) + 4)
        # Draw the ground as solid spans with real gaps at holes, so the
        # sky/mountains show through and holes need no fill colour.
        for xs, xe in self._solid_spans(w):
            i0 = max(0, int((xs + off) // STEP))
            i1 = min(cols - 1, int((xe + off) // STEP))
            if i1 <= i0:
                continue
            x0, x1 = i0 * STEP - off, i1 * STEP - off
            # deep ground body below the nominal ground line
            pygame.draw.rect(screen, stage.ground_deep,
                             (x0, self.base_y + 40, x1 - x0, h - self.base_y - 40))
            # surface polygon (closes into vertical walls at hole edges)
            pts = [(i * STEP - off, self.heights[i]) for i in range(i0, i1 + 1)]
            pts.append((x1, h))
            pts.append((x0, h))
            pygame.draw.polygon(screen, stage.ground_body, pts)
            # bright rim along the surface and down the hole walls
            for i in range(i0, i1):
                pygame.draw.line(screen, stage.ground_hi,
                                 (i * STEP - off, self.heights[i]),
                                 ((i + 1) * STEP - off, self.heights[i + 1]), 3)

    def _solid_spans(self, w):
        """Screen-x spans of solid ground, i.e. the full width minus the
        holes, clamped to the visible area."""
        spans = []
        cursor = 0.0
        for start, length in self.holes:
            x0 = start * STEP - self._scroll_px
            x1 = (start + length) * STEP - self._scroll_px
            if x1 <= 0 or x0 >= w:
                continue
            x0, x1 = max(x0, 0.0), min(x1, float(w))
            if x0 > cursor:
                spans.append((cursor, x0))
            cursor = max(cursor, x1)
        if cursor < w:
            spans.append((cursor, float(w)))
        return spans