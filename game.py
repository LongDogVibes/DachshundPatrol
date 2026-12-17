"""Dachshund Patrol — a Moon Patrol style game.

Main module: game states, player physics, enemies, collisions, HUD.
Run with:  python main.py   (or  python game.py)
"""
import json
import math
import os
import random
import sys
from dataclasses import replace

import pygame

import sprites
import sounds
import stages
from terrain import Terrain, STEP

W, H = 960, 540
FPS = 60
GROUND_Y = 410          # nominal ground line (screen y)
PLAYER_X = 150          # dog's fixed screen x
GRAVITY = 0.6
JUMP_V = 13.5
BULLET_SPEED = 14.0
START_LIVES = 3
PLAYER_SPEED = 4.0       # px/frame horizontal movement (arrows / joystick)
JOY_DEADZONE = 0.3       # left analogue stick deadzone
INITIALS_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def _scores_path():
    """scores.json lives next to the script, or next to the .exe when frozen."""
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), "scores.json")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "scores.json")


def load_scores():
    """Top-5 high scores as a list of [score, initials, sausages, lives].
    Corrupt/missing file is treated as an empty table."""
    try:
        with open(_scores_path(), encoding="utf-8") as f:
            data = json.load(f)
        rows = [list(x) for x in data.get("scores", [])][:5]
        rows.sort(key=lambda e: e[0], reverse=True)
        return rows
    except Exception:
        return []


def save_scores(scores):
    try:
        with open(_scores_path(), "w", encoding="utf-8") as f:
            json.dump({"scores": scores}, f, indent=1)
    except Exception:
        pass


class Player:
    def __init__(self, terrain):
        self.terrain = terrain
        self.reset()

    def reset(self):
        self.world_x = float(self.terrain._scroll_px + PLAYER_X)
        self.y = float(self.terrain.base_y)   # foot y (screen)
        self.vy = 0.0
        self.grounded = True
        self.hole_fall = False                   # committed to a hole fall
        self.invuln = 0                        # frames of invulnerability
        self.run_frame = 0
        self.anim_t = 0

    @property
    def screen_x(self):
        return self.world_x - self.terrain._scroll_px

    def jump(self):
        if self.grounded:
            self.vy = -JUMP_V
            self.grounded = False
            sounds.play("jump")

    def update(self, scroll_dx, move=0.0):
        # follow the world scroll: stay glued at PLAYER_X on screen
        self.world_x += scroll_dx
        # player-driven horizontal movement (Left/Right keys or joystick)
        if move:
            self.world_x += move * PLAYER_SPEED
            sx = self.screen_x
            if sx < 24:                      # keep on screen, left half
                self.world_x += 24 - sx
            elif sx > W // 2:
                self.world_x -= sx - W // 2
        self.anim_t += 1
        if self.anim_t % 6 == 0:
            self.run_frame = (self.run_frame + 1) % 4

        # Foot hitbox matches the sprite's front legs (sprite x 56-62).
        # The dog falls only when its front paws are over the hole, which
        # feels fair: the rear can hang over the edge.
        ground = self.terrain.ground_y_at(self.world_x + 60)
        over_hole = self.terrain.in_hole(self.world_x + 54, 16)

        if self.grounded:
            if over_hole:
                self.grounded = False           # walked into a hole
                self.hole_fall = True           # committed: can't land again
            else:
                # snap toward the surface (walks up/down hills)
                self.y += (ground - self.y) * 0.4
        if not self.grounded:
            self.vy += GRAVITY
            self.y += self.vy
            if not over_hole and not self.hole_fall and self.y >= ground:
                self.y = ground
                self.vy = 0.0
                self.grounded = True

        if self.invuln > 0:
            self.invuln -= 1

    @property
    def dead_by_fall(self):
        return self.y > H + 40

    def rect(self):
        fw, fh = sprites.get("dog_size")
        # sprite drawn ~ fw x fh; body sits on the foot line
        return pygame.Rect(int(self.screen_x), int(self.y - fh), fw, fh)


class Enemy:
    """Debris: boulder (rolls along ground), mine (floats, sine),
    hopper (jumps).  All use absolute world x."""

    def __init__(self, kind, world_x, terrain, stage):
        self.kind = kind
        self.world_x = float(world_x)
        self.terrain = terrain
        self.speed = random.uniform(*stage.boulder_speed)  # px/frame, fixed per enemy
        self.dead = False
        self.falling_into_hole = False   # cratered enemies never reappear
        self.y = 0.0
        self.vy = 0.0
        if kind == "boulder":
            self.y = float(terrain.ground_y_at(self.world_x))
            bf = sprites.get("boulder_frames")
            self.w, self.h = bf[0].get_width(), bf[0].get_height()
        elif kind == "mine":
            self.base_y = float(terrain.ground_y_at(self.world_x)) - random.randint(40, 110)
            self.phase = random.uniform(0, math.tau)
            self.w = self.h = 22
        else:  # hopper
            self.y = float(terrain.ground_y_at(self.world_x))
            self.w, self.h = 24, 24
            self.jump_timer = random.randint(20, 50)

    def update(self, stage):
        if self.kind == "boulder":
            self.world_x -= self.speed
            cx = self.world_x + self.w / 2
            if not self.falling_into_hole and self.terrain.in_hole(cx, 1):
                self.falling_into_hole = True   # rolled into a crater: gone for good
            if self.falling_into_hole:
                self.vy += GRAVITY
                self.y += self.vy
                if self.y > H + 40:
                    self.dead = True
            else:
                self.y = self.terrain.ground_y_at(cx)
        elif self.kind == "mine":
            self.world_x -= self.speed * 0.6
            self.y = self.base_y + math.sin(self.phase) * stage.mine_amplitude
            self.phase += 0.06
        else:  # hopper
            self.world_x -= self.speed * 0.8
            self.jump_timer -= 1
            if self.jump_timer <= 0 and self.vy == 0 and self.y >= self.terrain.ground_y_at(self.world_x):
                self.vy = -stage.hopper_jump
                self.jump_timer = random.randint(35, 70)
            self.vy += GRAVITY
            self.y += self.vy
            g = self.terrain.ground_y_at(self.world_x + self.w / 2)
            if self.vy > 0 and self.y >= g and not self.terrain.in_hole(self.world_x, self.w):
                self.y = g
                self.vy = 0.0
            if self.y > H + 40:
                self.dead = True   # dropped into a crater: never reappears

    @property
    def scroll_px(self):
        return self.terrain._scroll_px

    def screen_x(self):
        return self.world_x - self.terrain._scroll_px

    def rect(self):
        sx = int(self.screen_x())
        if self.kind == "boulder":
            return pygame.Rect(sx, int(self.y) - self.h, self.w, self.h)
        return pygame.Rect(sx, int(self.y) - self.h, self.w, self.h)


class Bullet:
    def __init__(self, world_x, y):
        self.world_x = float(world_x)
        self.y = y
        self.dead = False

    def update(self):
        self.world_x += BULLET_SPEED


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Dachshund Patrol — Moon Patrol style")
        self.clock = pygame.time.Clock()
        self.font_big = pygame.font.SysFont("consolas,menlo,monospace", 48, bold=True)
        self.font = pygame.font.SysFont("consolas,menlo,monospace", 20)
        self.font_hud = pygame.font.SysFont("consolas,menlo,monospace", 18, bold=True)
        sprites.init()
        self.terrain = Terrain(W, GROUND_Y)
        self.state = "title"      # title | playing | stage_clear | gameover | win | initials
        self._title_lock = 0       # ticks until title-screen start input is accepted
        self.scores = load_scores()
        self.high = self.scores[0][0] if self.scores else 0
        self.hs_letters = ["A", "A", "A"]   # high-score initials entry
        self.hs_cursor = 0
        self.move_input = 0.0        # -1..1 horizontal input each frame
        self._prev_buttons = ()      # joystick edge detection
        pygame.joystick.init()
        self.joy = None
        if pygame.joystick.get_count() > 0:
            self.joy = pygame.joystick.Joystick(0)
            self.joy.init()
        self._make_star_layers()
        self.reset_run()

    def _make_star_layers(self):
        """Three parallax star layers: (scroll factor, sprite key, stars).
        Each star is (x, y, twinkle phase); positions are seeded so the
        sky looks the same every run."""
        rng = random.Random(7)
        def layer(count):
            return [(rng.uniform(0, W), rng.uniform(20, 200), rng.uniform(0, math.tau))
                    for _ in range(count)]
        self.star_layers = (
            (0.05, "star_far", layer(40)),   # distant: slow, dim, no twinkle
            (0.14, "star_mid", layer(22)),   # medium: gentle twinkle
            (0.30, "star_near", layer(8)),   # close: fast, bright sparkle
        )

    def reset_run(self):
        self.endless = True          # Endless is the only mode now
        self.stage_idx = 0
        self.score = 0
        self.lives = START_LIVES
        self.sausages = 0            # stage-clear rewards
        self.bonus_round = False      # True during a bonus sausage round
        self.bonus_end = False         # True on the bonus round summary screen
        self.bonus_collected = 0
        self.bonus_total = 25          # sausages on offer in the bonus round
        self.bonus_items = []          # [world_x, taken] pairs
        self.reset_stage()

    def _escalate(self, cfg):
        """Endless mode: after the first full lap of 5 stages, every extra
        lap adds a difficulty multiplier on top of the base stage config."""
        lap = self.stage_idx // len(stages.STAGES)
        if lap == 0:
            return cfg
        return replace(cfg,
                      scroll_speed=cfg.scroll_speed + 0.35 * lap,
                      hole_chance=min(0.9, cfg.hole_chance + 0.01 * lap),
                      boulder_rate=cfg.boulder_rate + 0.005 * lap,
                      mine_rate=cfg.mine_rate + 0.005 * lap,
                      hopper_rate=cfg.hopper_rate + 0.005 * lap,
                      name=f"{cfg.name}  LAP {lap + 1}")

    def reset_stage(self):
        base = stages.STAGES[self.stage_idx % len(stages.STAGES)]
        if self.bonus_round:
            # Bonus sausage round: same terrain + holes, but zero enemies
            self.stage = replace(base,
                                 name="BONUS ROUND",
                                 boulder_rate=0.0, mine_rate=0.0, hopper_rate=0.0)
        else:
            self.stage = self._escalate(base) if self.endless else base
        self.terrain.reset()
        # keep the start and finish kennel areas flat and hole-free
        end_x = self.stage.target_distance + PLAYER_X
        self.terrain.hole_zones = [(0, 340), (end_x - 260, end_x + 480)]
        self.player = Player(self.terrain)
        self.bullets = []
        self.enemies = []
        self.booms = []            # (screen_x, y, frames_elapsed)
        self.distance = 0.0        # px scrolled this stage
        self._score_dist = 0.0     # distance-score accumulator
        self.spawn_cooldown = 60
        self.clear_timer = 0
        self.shake = 0
        self._last_shot = 0
        self.bonus_collected = 0
        self.bonus_items = self._make_bonus_items() if self.bonus_round else []

    # ---------------------------------------------------------- spawning
    def _safe_spawn_x(self):
        """Pick a world x just off the right edge, not overlapping a hole.
        Returns None if the area is unsafe (retry next frame).  This is the
        debris/hole sanity check: debris never drops on top of a pit."""
        base = self.terrain._scroll_px + W + 40
        for _ in range(24):
            x = base + random.randint(0, 220)
            if not self.terrain.in_hole(x - 120, 260):   # margin +/- around spawn
                return x
        return None

    def spawn_debris(self):
        x = self._safe_spawn_x()
        if x is None:
            return
        r = random.random()
        if r < 0.45:
            kind = "boulder"
        elif r < 0.75:
            kind = "mine"
        else:
            kind = "hopper"
        self.enemies.append(Enemy(kind, x, self.terrain, self.stage))

    def _make_bonus_items(self):
        """25 collectable sausages in varied groups: ground trails to run
        through, arcs and hurdle rows that need a jump.  Heights stay below
        the jump apex (~150px) and every sausage sits on solid ground, so
        all of them are collectable."""
        end_x = self.stage.target_distance + PLAYER_X
        x0, x1 = PLAYER_X + 140, end_x - 140
        items = []          # [world_x, taken, height_above_ground]
        x = float(x0)
        while len(items) < self.bonus_total:
            r = random.random()
            if r < 0.38:                        # ground trail: run through
                n = min(random.randint(3, 5), self.bonus_total - len(items))
                hs = [random.uniform(2, 10)] * n
                gap = 27
            elif r < 0.72:                        # arc: hop for the crest
                n = min(random.randint(4, 5), self.bonus_total - len(items))
                crest = random.uniform(85, 125)
                hs = [math.sin((k + 0.5) / n * math.pi) * crest for k in range(n)]
                gap = 30
            else:                                   # hurdle row: hop them all
                n = min(random.randint(2, 3), self.bonus_total - len(items))
                hs = [random.uniform(65, 115)] * n
                gap = 34
            for k in range(n):
                items.append([x + k * gap, False, hs[k]])
            x += n * gap + random.uniform(40, 110)
        items = items[:self.bonus_total]
        # compress horizontally so the groups fit the stage span exactly
        last = max(it[0] for it in items)
        f = (x1 - x0) / max(1.0, last - x0)
        for it in items:
            it[0] = x0 + (it[0] - x0) * f
        # keep EVERY sausage off holes so none are missable: ground items
        # are collectable by running, raised ones by a simple hop in place
        for it in items:
            gx = it[0]
            while self.terrain.in_hole(gx - 12, 24):
                gx += 24
            it[0] = gx
        return items

    def _collect_sausages(self):
        prect = self.player.rect()
        img = sprites.get("sausage")
        w, h = img.get_width(), img.get_height()
        scroll = self.terrain._scroll_px
        for it in self.bonus_items:
            if it[1]:
                continue
            # holes are carved as terrain scrolls in, so re-check once the
            # ground under a sausage becomes final and hop it clear
            while self.terrain.in_hole(it[0] - 12, 24):
                it[0] += 24
            # collect on true rect overlap: ANY part of Daisy touching the
            # sausage collects it (old point-check missed sausages brushed
            # by her nose/body edges)
            sy = self.terrain.ground_y_at(it[0]) - it[2]
            srect = pygame.Rect(int(it[0] - scroll - w // 2), int(sy - h - 6), w, h)
            if prect.colliderect(srect):
                it[1] = True
                self.bonus_collected += 1
                sounds.play("pickup")

    def _bonus_proceed(self):
        """Leave the bonus-round summary screen and start the next stage."""
        self.bonus_round = False
        self.bonus_end = False
        # stage_idx was already advanced when the stage-clear fired; the
        # bonus round sits between stage 5 and the next lap's stage 1.
        self.reset_stage()
        self.state = "playing"

    # ---------------------------------------------------------- update
    def _to_title(self):
        """Return to the title hub, briefly ignoring start input so the
        key/button press that ended the game doesn't immediately restart."""
        self.state = "title"
        self._title_lock = pygame.time.get_ticks() + 700

    def handle_input(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            if ev.type == pygame.KEYDOWN:
                if self.state == "initials":
                    self._initials_key(ev.key)
                    continue
                if self.state == "confirm":
                    if ev.key == pygame.K_y:
                        return False          # Y = quit
                    self.state = "playing"    # N (or any key) resumes
                elif ev.key == pygame.K_ESCAPE:
                    if self.state == "playing":
                        self.state = "confirm"  # ask first while playing
                    else:
                        return False
                if (self.state == "stage_clear" and self.bonus_end
                        and pygame.time.get_ticks() >= self._title_lock):
                    self._bonus_proceed()
                    continue
                if self.state in ("gameover", "win"):
                    self._to_title()
                elif self.state == "title" and pygame.time.get_ticks() >= self._title_lock:
                    self.reset_run()
                    self.state = "playing"
                    sounds.play("start")
                elif self.state == "playing":
                    if ev.key == pygame.K_SPACE:
                        self.player.jump()
                        sounds.play("jump")
                    elif ev.key in (pygame.K_LCTRL, pygame.K_RCTRL):
                        self.shoot()
        # keyboard held keys: Left/Right move, Ctrl fire (rate limited)
        move = 0.0
        fire = False
        keys = pygame.key.get_pressed()
        if self.state == "playing":
            if keys[pygame.K_LEFT]:
                move -= 1.0
            if keys[pygame.K_RIGHT]:
                move += 1.0
            fire = bool(keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL])
        # joystick: D-pad / left stick move, A jump, X fire
        jmove, jjump, jfire, jstart, jendless = self.poll_joystick()
        move = max(-1.0, min(1.0, move + jmove))
        self.move_input = move
        if self.state == "playing":
            if jjump:
                self.player.jump()
            if (fire or jfire) and pygame.time.get_ticks() - self._last_shot > 220:
                self.shoot()
        if (self.state == "stage_clear" and self.bonus_end and jstart
                and pygame.time.get_ticks() >= self._title_lock):
            self._bonus_proceed()
        elif self.state in ("gameover", "win") and jstart:
            self._to_title()
        elif self.state == "title" and jstart and pygame.time.get_ticks() >= self._title_lock:
            self.reset_run()
            self.state = "playing"
            sounds.play("start")
        if self.state == "initials":
            self._initials_pad()
        return True

    def poll_joystick(self):
        """Return (move -1..1, jump_edge, fire_held, menu_edge, endless_edge)
        from pad 0.  Xbox layout via SDL: A=0, B=1, X=2, Y=3, Start=7."""
        move = 0.0
        jump = fire = menu = endless = False
        if self.joy is None:
            self._prev_buttons = ()
            return move, jump, fire, menu, endless
        try:
            hat = self.joy.get_hat(0)
            if hat[0] < 0:
                move -= 1.0
            elif hat[0] > 0:
                move += 1.0
            ax = self.joy.get_axis(0)
            if abs(ax) > JOY_DEADZONE:
                move += ax
            nb = tuple(self.joy.get_button(i) for i in range(self.joy.get_numbuttons()))
        except pygame.error:
            self.joy = None           # pad unplugged mid-game
            self._prev_buttons = ()
            return 0.0, False, False, False, False
        prev = self._prev_buttons

        def edge(i):
            return i < len(nb) and nb[i] and (i >= len(prev) or not prev[i])

        if edge(0):                  # A button: jump
            jump = True
        if len(nb) > 2 and nb[2]:    # X button held: fire (rate limited)
            fire = True
        if edge(1):                  # B button: endless mode from title
            endless = True
        if any(edge(i) for i in range(len(nb))):
            menu = True              # any newly pressed button starts/retries
        self._prev_buttons = nb
        return max(-1.0, min(1.0, move)), jump, fire, menu, endless

    def shoot(self):
        self._last_shot = pygame.time.get_ticks()
        self.bullets.append(Bullet(self.player.world_x + 20, self.player.y - 26))
        sounds.play("shoot")


    def update_playing(self):
        dx = self.stage.scroll_speed
        self.terrain.update(dx, self.stage)
        self.distance += dx
        # distance score: +1 point per 32 px travelled
        self._score_dist += dx
        while self._score_dist >= 32:
            self._score_dist -= 32
            self.score += 1
        self.player.update(dx, self.move_input)
        self.move_input = 0.0

        # debris spawning, rate scaled by stage
        self.spawn_cooldown -= 1
        if self.spawn_cooldown <= 0 and not self.bonus_round:
            self.spawn_debris()
            self.spawn_cooldown = max(18, int(70 - (self.stage_idx % len(stages.STAGES)) * 8) + random.randint(0, 30))

        # enemies
        for e in self.enemies:
            e.update(self.stage)
            if e.screen_x() < -80 or e.screen_x() > W + 400:
                e.dead = True

        # bullets vs enemies
        for b in self.bullets:
            b.update()
            br = pygame.Rect(int(b.world_x - self.terrain._scroll_px), int(b.y) - 2, 12, 4)
            for e in self.enemies:
                if not e.dead and br.colliderect(e.rect()):
                    e.dead = True
                    b.dead = True
                    self.boom(e.rect().center)
                    self.score += {"boulder": 30, "mine": 50, "hopper": 40}[e.kind]
                    sounds.play("explode")
        self.bullets = [b for b in self.bullets if not b.dead and b.world_x - self.terrain._scroll_px < W + 40]
        self.enemies = [e for e in self.enemies if not e.dead]

        # explosions animate then pop
        self.booms = [(bx, by, t + 1) for (bx, by, t) in self.booms if t + 1 < len(sprites.get("explosion")) * 8]
        self.booms = [(bx, by, t) for (bx, by, t) in self.booms]

        # player collisions
        if self.player.invuln <= 0 and not self.player.dead_by_fall:
            pr = self.player.rect()
            for e in self.enemies:
                if pr.colliderect(e.rect()):
                    self.hit_player()
                    break
        if self.player.dead_by_fall:
            self.hit_player(fell=True)

        # stage clear? Trigger when Daisy physically reaches the finish
        # kennel (world x), not just when the scroll distance hits the target.
        if self.bonus_round:
            self._collect_sausages()

        end_x = self.stage.target_distance + PLAYER_X
        if self.player.world_x >= end_x - 10 and self.state == "playing":
            sounds.play("clear")
            if self.bonus_round:
                # Bonus round over: summary screen, waits for key/button.
                # Short input lock so a key held from gameplay can't skip it.
                self.sausages += self.bonus_collected
                self.state = "stage_clear"
                self.bonus_end = True
                self._title_lock = pygame.time.get_ticks() + 700
                return
            self.sausages += 1        # Daisy earns a sausage per stage
            if self.stage_idx >= len(stages.STAGES) - 1 and not self.endless:
                sounds.play("gameover")
                self._record_score(won=True)
            else:
                self.state = "stage_clear"
                self.clear_timer = 120

    def _record_score(self, won):
        """End of run: update HI, save to scores.json if it makes the top 5."""
        self._won = won
        self.high = max(self.high, self.score)
        best5 = self.scores[4][0] if len(self.scores) >= 5 else 0
        if self.score > 0 and (len(self.scores) < 5 or self.score >= best5):
            self.hs_letters = ["A", "A", "A"]
            self.hs_cursor = 0
            self.state = "initials"
        else:
            self.state = "win" if won else "gameover"

    def _commit_score(self):
        """Save the entered initials and move to the end screen."""
        self.scores.append([self.score, "".join(self.hs_letters),
                            self.sausages, self.lives])
        self.scores.sort(key=lambda e: e[0], reverse=True)
        self.scores = self.scores[:5]
        save_scores(self.scores)
        self.state = "title"   # back to the hub so the new score shows

    def _rank(self):
        """S/A/B grade on a win, based on lives remaining (deaths taken)."""
        deaths = START_LIVES - self.lives
        if deaths <= 0:
            return "S", (255, 220, 80)     # gold: flawless
        if deaths == 1:
            return "A", (140, 255, 140)    # green
        return "B", (140, 200, 255)        # blue

    def _initials_key(self, key):
        """Keyboard initials entry: letters/digits fill a slot and advance,
        Backspace steps back, Enter confirms."""
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._commit_score()
        elif key == pygame.K_BACKSPACE:
            self.hs_cursor = max(0, self.hs_cursor - 1)
            self.hs_letters[self.hs_cursor] = "A"
        elif pygame.K_a <= key <= pygame.K_z or pygame.K_0 <= key <= pygame.K_9:
            self.hs_letters[self.hs_cursor] = chr(key).upper()
            self.hs_cursor = (self.hs_cursor + 1) % 3

    def _initials_pad(self):
        """Pad initials entry: D-pad/stick left-right cycles the letter at the
        cursor (repeat-throttled), A button confirms."""
        if self.joy is None:
            return
        now = pygame.time.get_ticks()
        try:
            hat = self.joy.get_hat(0)[0]
            nb = tuple(self.joy.get_button(i)
                       for i in range(self.joy.get_numbuttons()))
        except pygame.error:
            return
        prev_hat = getattr(self, "_hs_hat", 0)
        if hat != 0 and hat != prev_hat and now - getattr(self, "_hs_t", 0) > 160:
            cur = self.hs_letters[self.hs_cursor]
            idx = (INITIALS_CHARS.index(cur) + hat) % len(INITIALS_CHARS)
            self.hs_letters[self.hs_cursor] = INITIALS_CHARS[idx]
            self._hs_t = now
        self._hs_hat = hat
        # A button rising edge: confirm the current letter and step the
        # cursor forward; pressing A on the last slot commits the score.
        prev_a = getattr(self, "_hs_prev_a", False)
        if nb and nb[0] and not prev_a:
            if self.hs_cursor < 2:
                self.hs_cursor += 1
            else:
                self._commit_score()
        self._hs_prev_a = bool(nb and nb[0])

    def boom(self, pos):
        self.booms.append((pos[0], pos[1], 0))
        self.shake = 6

    def hit_player(self, fell=False):
        self.lives -= 1
        self.shake = 10
        if self.lives <= 0:
            sounds.play("gameover")
            self._record_score(won=False)
            return
        if fell:
            sounds.play("fall")   # descending wobble when Daisy drops into a hole
        else:
            sounds.play("die")
        self.player.reset()
        self.player.invuln = 120
        # Safe respawn runway: fill any hole in front of the respawn point
        # and pause hole generation for ~3 seconds of travel, so deaths
        # can't chain when the next hole would arrive before the player
        # can react.
        p = self.player
        runway = max(800, int(self.stage.scroll_speed * 180))
        self.terrain.fill_holes_between(p.world_x - 200, p.world_x + runway)


    # ---------------------------------------------------------- drawing
    def draw(self):
        self.screen.fill(self.stage.sky_top)
        self.draw_ridge()
        self.draw_starfield()

    def draw_ridge(self):
        """Dark mountain silhouette scrolling at 15% of ground speed —
        slower than the stars' near layer, so it reads as distant terrain."""
        r = sprites.get("ridge")
        off = int(self.terrain._scroll_px * 0.15) % r.get_width()
        y = self.terrain.base_y - r.get_height() + 60
        self.screen.blit(r, (-off, y))
        self.screen.blit(r, (r.get_width() - off, y))

    def draw_starfield(self):
        """Parallax star sky: each layer scrolls at its own speed and the
        brighter layers twinkle."""
        scroll = self.terrain._scroll_px
        t = pygame.time.get_ticks() * 0.001
        for speed, key, stars in self.star_layers:
            s = sprites.get(key)
            off = int(scroll * speed)
            for sx, sy, ph in stars:
                if key != "star_far":
                    rate = 2.2 if key == "star_near" else 1.4
                    s.set_alpha(int(150 + 105 * math.sin(t * rate + ph)))
                self.screen.blit(s, (int(sx - off) % W, int(sy)))
        self.terrain.draw(self.screen, self.stage)
        self.draw_bases()
        self.draw_bonus_items()
        self.draw_enemies()
        self.draw_player()
        self.draw_hud()

    def draw_bases(self):
        """Start kennel at the beginning of the level, finish kennel at
        the end (world x = target_distance + PLAYER_X)."""
        end_x = self.stage.target_distance + PLAYER_X
        for wx, key in ((40, "kennel_start"), (end_x, "kennel_finish")):
            img = sprites.get(key)
            sx = int(wx - self.terrain._scroll_px)
            if sx > W or sx + img.get_width() < 0:
                continue
            gy = self.terrain.ground_y_at(wx + img.get_width() // 2)
            self.screen.blit(img, (sx, int(gy) - img.get_height()))

    def draw_bonus_items(self):
        """Collectable bonus sausages, bobbing gently above the ground."""
        if not self.bonus_round:
            return
        img = sprites.get("sausage")
        w, h = img.get_width(), img.get_height()
        t = pygame.time.get_ticks() * 0.006
        for i, it in enumerate(self.bonus_items):
            wx, taken, lift = it
            if taken:
                continue
            sx = int(wx - self.terrain._scroll_px)
            if sx < -20 or sx > W + 20:
                continue
            gy = self.terrain.ground_y_at(wx)
            bob = math.sin(t + i * 0.7) * 3
            self.screen.blit(img, (sx - w // 2, int(gy - h - 6 - lift + bob)))

    def draw_bonus_end(self):
        """Bonus round summary: collected count + continue prompt."""
        msg = self.font_big.render("BONUS ROUND COMPLETE!", True, (255, 220, 120))
        self.screen.blit(msg, msg.get_rect(center=(W // 2, H // 2 - 60)))
        sub = self.font_hud.render(
            f"You collected {self.bonus_collected} out of {self.bonus_total} sausages!",
            True, (255, 255, 200))
        self.screen.blit(sub, sub.get_rect(center=(W // 2, H // 2)))
        # stage_idx was already advanced by the stage-clear handler, so the
        # upcoming stage is STAGES[stage_idx % 5] (no extra +1 here)
        nxt = self._escalate(stages.STAGES[self.stage_idx % len(stages.STAGES)])
        prompt = self.font_hud.render(
            f"Press any key or button to continue to {nxt.name}",
            True, (180, 255, 180))
        self.screen.blit(prompt, prompt.get_rect(center=(W // 2, H // 2 + 60)))

    def draw_enemies(self):
        for e in self.enemies:
            sx = int(e.screen_x())
            if sx < -60 or sx > W + 60:
                continue
            if e.kind == "boulder":
                bf = sprites.get("boulder_frames")
                img = bf[(int(self.terrain._scroll_px // 14)) % len(bf)]
                self.screen.blit(img, (sx, int(e.y) - img.get_height()))
            elif e.kind == "mine":
                self.screen.blit(sprites.get("mine"), (sx, int(e.y) - 22))
            else:
                self.screen.blit(sprites.get("hopper"), (sx, int(e.y) - 24))
        for b in self.bullets:
            self.screen.blit(sprites.get("bullet"), (int(b.world_x - self.terrain._scroll_px), int(b.y)))
        frames = sprites.get("explosion")
        for (bx, by, t) in self.booms:
            img = frames[min(t // 8, len(frames) - 1)]
            self.screen.blit(img, (bx - img.get_width() // 2, by - img.get_height() // 2))


    def draw_player(self):
        p = self.player
        if p.dead_by_fall:
            return
        if p.invuln > 0 and (p.invuln // 6) % 2 == 0:
            pass  # blink: skip drawing this frame
        elif not p.grounded:
            self.screen.blit(sprites.get("dog_jump"), (p.screen_x, int(p.y) - 34))
        else:
            frames = sprites.get("dog_run")
            img = frames[(p.anim_t // 8) % len(frames)]
            self.screen.blit(img, (p.screen_x, int(p.y) - img.get_height()))

    def draw_hud(self):
        font = self.font_hud
        lives_txt = font.render("LIVES: " + "\u2665" * max(0, self.lives), True, (255, 220, 220))
        score_txt = font.render(f"SCORE {self.score:06d}  HI {self.high:06d}", True, (255, 255, 200))
        if self.bonus_round:
            stage_txt = font.render(
                f"BONUS ROUND  SAUSAGES {self.bonus_collected}/{self.bonus_total}",
                True, (255, 210, 150))
        else:
            stage_txt = font.render(self.stage.name, True, (200, 230, 255))
        self.screen.blit(lives_txt, (16, 12))
        self.screen.blit(score_txt, (200, 12))
        # sausage counter + stage name, right-aligned so long names fit the window
        sa = sprites.get("sausage")
        sa_small = pygame.transform.scale(sa, (int(sa.get_width() * 0.75), int(sa.get_height() * 0.75)))
        sa_txt = font.render(f"x{self.sausages}", True, (255, 210, 150))
        right = W - 16
        self.screen.blit(stage_txt, (right - stage_txt.get_width(), 12))
        right -= stage_txt.get_width() + 16
        self.screen.blit(sa_txt, (right - sa_txt.get_width(), 12))
        right -= sa_txt.get_width() + 8
        self.screen.blit(sa_small, (right - sa_small.get_width(), 14))
        prog = min(1.0, self.distance / self.stage.target_distance)
        pygame.draw.rect(self.screen, (40, 40, 60), (16, 44, 240, 10), border_radius=4)
        pygame.draw.rect(self.screen, (120, 220, 120), (16, 44, int(240 * prog), 10), border_radius=4)


    # ---------------------------------------------------------- main loop
    def run(self):
        running = True
        while running:
            running = self.handle_input()
            if self.state == "playing":
                self.update_playing()
                if self.state == "playing":
                    self.draw()
            elif self.state == "confirm":
                self.draw()
                self.draw_confirm()
            elif self.state == "stage_clear":
                if self.bonus_end:
                    # Bonus round summary: waits for key/button (no timer)
                    self.draw()
                    self.draw_bonus_end()
                else:
                    self.clear_timer -= 1
                    self.draw()
                    msg = self.font_big.render("STAGE CLEAR!", True, (140, 255, 140))
                    self.screen.blit(msg, msg.get_rect(center=(W // 2, H // 2 - 40)))
                    self.draw_sausage_reward()
                    if self.clear_timer <= 0:
                        self.stage_idx += 1
                        # bonus sausage round only follows stage 5 of each lap
                        if self.stage_idx % len(stages.STAGES) == 0:
                            self.bonus_round = True
                        self.reset_stage()
                        self.state = "playing"
            elif self.state == "title":
                self.draw_title()
            elif self.state == "initials":
                self.draw()
                self.draw_end()
                self.draw_initials()
            else:  # gameover / win
                self.draw()
                self.draw_end()
            if self.shake > 0:
                self.shake -= 1
            pygame.display.flip()
            self.clock.tick(FPS)
        pygame.quit()

    def draw_title(self):
        self.screen.fill((8, 6, 24))
        keys = ("star_far", "star_mid", "star_near")
        for i in range(64):
            self.screen.blit(sprites.get(keys[i % 3]), ((i * 97) % W, (i * 61) % H))
        r = sprites.get("ridge")
        self.screen.blit(r, (0, H - r.get_height()))
        t1 = self.font_big.render("DACHSHUND PATROL", True, (255, 220, 120))
        t2 = self.font.render("A Moon Patrol style adventure for a very long dog", True, (180, 200, 255))
        joy_name = self.joy.get_name() if self.joy else "not connected"
        t3 = self.font.render("KEYBOARD:  Left/Right move   Space jump   Ctrl shoot   ESC quit (Y/N)",
                              True, (200, 255, 200))
        t4 = self.font.render("JOYPAD:  D-pad/L-stick move   A jump   X shoot",
                              True, (200, 255, 200))
        t4b = self.font.render(f"[{joy_name}]", True, (150, 190, 150))
        t5 = self.font.render("Press any key or pad button to start", True, (255, 255, 255))
        top3 = self.scores[:3]
        # Title block near the top of the screen
        self.screen.blit(t1, t1.get_rect(center=(W // 2, 56)))
        self.screen.blit(t2, t2.get_rect(center=(W // 2, 94)))
        # Controls in the middle
        self.screen.blit(t3, t3.get_rect(center=(W // 2, H // 2 - 80)))
        self.screen.blit(t4, t4.get_rect(center=(W // 2, H // 2 - 48)))
        self.screen.blit(t4b, t4b.get_rect(center=(W // 2, H // 2 - 22)))
        # High scores, one per line
        if top3:
            header = self.font.render("HIGH SCORES", True, (255, 220, 150))
            self.screen.blit(header, header.get_rect(center=(W // 2, H // 2 + 22)))
            y = H // 2 + 54
            for i, e in enumerate(top3):
                line = self.font.render(f"{i + 1}.   {e[1]}   {e[0]:06d}",
                                        True, (255, 220, 150))
                self.screen.blit(line, line.get_rect(center=(W // 2, y)))
                y += 30
        # Prompt pinned to the bottom
        self.screen.blit(t5, t5.get_rect(center=(W // 2, H - 48)))

    def draw_sausage_reward(self, y=None):
        """Overlay line: Daisy earned a sausage for clearing the stage.
        Centred as one group on the screen."""
        sa = sprites.get("sausage")
        big = pygame.transform.scale(sa, (sa.get_width() * 2, sa.get_height() * 2))
        txt = self.font.render(
            f"Sausage earned!  x{self.sausages}", True, (255, 210, 150))
        gap = 14
        total_w = txt.get_width() + gap + big.get_width()
        x = (W - total_w) // 2
        y = H // 2 + 20 if y is None else y
        self.screen.blit(txt, (x, y))
        self.screen.blit(big, (x + txt.get_width() + gap,
                               y + txt.get_height() // 2 - big.get_height() // 2))

    def draw_confirm(self):
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))
        t1 = self.font_big.render("Quit game?", True, (255, 220, 120))
        t2 = self.font.render("Are you sure?  [Y] quit    [N] resume", True, (255, 255, 255))
        self.screen.blit(t1, t1.get_rect(center=(W // 2, H // 2 - 30)))
        self.screen.blit(t2, t2.get_rect(center=(W // 2, H // 2 + 20)))

    def draw_end(self):
        won = self.state == "win"
        t = self.font_big.render("YOU WIN!" if won else "GAME OVER", True,
                                 (140, 255, 140) if won else (255, 90, 90))
        self.screen.blit(t, t.get_rect(center=(W // 2, H // 2 - 40)))
        if won:
            # rank letter beside the headline, colour-coded
            rank, col = self._rank()
            rk = self.font_big.render(f"RANK: {rank}", True, col)
            self.screen.blit(rk, rk.get_rect(
                midleft=(W // 2 + t.get_width() // 2 + 24, H // 2 - 40)))
            self.draw_sausage_reward(y=H // 2 + 10)
        s = self.font.render("Final score {}   Press any key to return to title screen".format(self.score),
                             True, (255, 255, 255))
        self.screen.blit(s, s.get_rect(center=(W // 2, H // 2 + 70)))

    def draw_initials(self):
        """Overlay: enter 3-letter initials for a qualifying high score."""
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))
        t1 = self.font.render("NEW HIGH SCORE!  Enter your initials", True, (255, 220, 120))
        self.screen.blit(t1, t1.get_rect(center=(W // 2, H // 2 - 70)))
        # each letter slot in its own box; the active slot is highlighted
        slot_w = self.font_big.size("M")[0] + 18
        x0 = W // 2 - slot_w * 3 // 2
        for i, ch in enumerate(self.hs_letters):
            img = self.font_big.render(ch, True, (255, 255, 255))
            rect = img.get_rect(center=(x0 + slot_w * i + slot_w // 2, H // 2))
            if i == self.hs_cursor:
                pygame.draw.rect(self.screen, (255, 220, 120),
                                 rect.inflate(10, 10), 2)
            self.screen.blit(img, rect)
        t3 = self.font.render("Type letters/digits + Enter", True, (200, 210, 255))
        t4 = self.font.render("Pad: D-pad cycles letter, A next slot (last A commits)",
                              True, (200, 210, 255))
        self.screen.blit(t3, t3.get_rect(center=(W // 2, H // 2 + 108)))
        self.screen.blit(t4, t4.get_rect(center=(W // 2, H // 2 + 136)))


def main():
    Game().run()


if __name__ == "__main__":
    main()