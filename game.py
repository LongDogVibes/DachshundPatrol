"""Dachshund Patrol — a Moon Patrol style game.

Main module: game states, player physics, enemies, collisions, HUD.
Run with:  python main.py   (or  python game.py)
"""
import math
import random
import sys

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

class Player:
    def __init__(self, terrain):
        self.terrain = terrain
        self.reset()

    def reset(self):
        self.world_x = float(self.terrain._scroll_px + PLAYER_X)
        self.y = float(self.terrain.base_y)   # foot y (screen)
        self.vy = 0.0
        self.grounded = True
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
            else:
                # snap toward the surface (walks up/down hills)
                self.y += (ground - self.y) * 0.4
        if not self.grounded:
            self.vy += GRAVITY
            self.y += self.vy
            if not over_hole and self.y >= ground:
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
        self.state = "title"      # title | playing | stage_clear | gameover | win
        self.high = 0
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
        self.stage_idx = 0
        self.score = 0
        self.lives = START_LIVES
        self.sausages = 0            # stage-clear rewards
        self.reset_stage()

    def reset_stage(self):
        self.stage = stages.STAGES[self.stage_idx]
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


    # ---------------------------------------------------------- update
    def handle_input(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            if ev.type == pygame.KEYDOWN:
                if self.state == "confirm":
                    if ev.key == pygame.K_y:
                        return False          # Y = quit
                    self.state = "playing"    # N (or any key) resumes
                elif ev.key == pygame.K_ESCAPE:
                    if self.state == "playing":
                        self.state = "confirm"  # ask first while playing
                    else:
                        return False
                if self.state in ("title", "gameover", "win"):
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
        jmove, jjump, jfire, jstart = self.poll_joystick()
        move = max(-1.0, min(1.0, move + jmove))
        self.move_input = move
        if self.state == "playing":
            if jjump:
                self.player.jump()
            if (fire or jfire) and pygame.time.get_ticks() - self._last_shot > 220:
                self.shoot()
        if self.state in ("title", "gameover", "win") and jstart:
            self.reset_run()
            self.state = "playing"
            sounds.play("start")
        return True

    def poll_joystick(self):
        """Return (move -1..1, jump_edge, fire_held, menu_edge) from pad 0.
        Xbox layout via SDL: A=0, B=1, X=2, Y=3, Start=7."""
        move = 0.0
        jump = fire = menu = False
        if self.joy is None:
            self._prev_buttons = ()
            return move, jump, fire, menu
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
            return 0.0, False, False, False
        prev = self._prev_buttons

        def edge(i):
            return i < len(nb) and nb[i] and (i >= len(prev) or not prev[i])

        if edge(0):                  # A button: jump
            jump = True
        if len(nb) > 2 and nb[2]:    # X button held: fire (rate limited)
            fire = True
        if any(edge(i) for i in range(len(nb))):
            menu = True              # any newly pressed button starts/retries
        self._prev_buttons = nb
        return max(-1.0, min(1.0, move)), jump, fire, menu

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
        if self.spawn_cooldown <= 0:
            self.spawn_debris()
            self.spawn_cooldown = max(18, int(70 - self.stage_idx * 8) + random.randint(0, 30))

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
        end_x = self.stage.target_distance + PLAYER_X
        if self.player.world_x >= end_x - 10 and self.state == "playing":
            sounds.play("clear")
            self.sausages += 1        # Daisy earns a sausage per stage
            self.high = max(self.high, self.score)
            if self.stage_idx >= len(stages.STAGES) - 1:
                self.state = "win"
                sounds.play("gameover")
            else:
                self.state = "stage_clear"
                self.clear_timer = 120

    def boom(self, pos):
        self.booms.append((pos[0], pos[1], 0))
        self.shake = 6

    def hit_player(self, fell=False):
        self.lives -= 1
        self.shake = 10
        if self.lives <= 0:
            sounds.play("gameover")
            self.high = max(self.high, self.score)
            self.state = "gameover"
            return
        if fell:
            sounds.play("fall")   # descending wobble when Daisy drops into a hole
        else:
            sounds.play("die")
        self.player.reset()
        self.player.invuln = 120
        if fell:
            # never respawn on top of a hole: slide forward to solid ground
            p = self.player
            guard = 0
            while p.terrain.in_hole(p.world_x + 54, 16) and guard < 400:
                p.world_x += 8
                guard += 1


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
                self.clear_timer -= 1
                self.draw()
                msg = self.font_big.render("STAGE CLEAR!", True, (140, 255, 140))
                self.screen.blit(msg, msg.get_rect(center=(W // 2, H // 2 - 40)))
                self.draw_sausage_reward()
                if self.clear_timer <= 0:
                    self.stage_idx += 1
                    self.reset_stage()
                    self.state = "playing"
            elif self.state == "title":
                self.draw_title()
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
        self.screen.blit(t1, t1.get_rect(center=(W // 2, H // 2 - 90)))
        self.screen.blit(t2, t2.get_rect(center=(W // 2, H // 2 - 50)))
        self.screen.blit(t3, t3.get_rect(center=(W // 2, H // 2 + 10)))
        self.screen.blit(t4, t4.get_rect(center=(W // 2, H // 2 + 42)))
        self.screen.blit(t4b, t4b.get_rect(center=(W // 2, H // 2 + 70)))
        self.screen.blit(t5, t5.get_rect(center=(W // 2, H // 2 + 110)))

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
        if self.state == "win":
            t = self.font_big.render("YOU WIN!", True, (140, 255, 140))
        else:
            t = self.font_big.render("GAME OVER", True, (255, 90, 90))
        s = self.font.render(f"Final score {self.score}   Press any key to retry", True, (255, 255, 255))
        self.screen.blit(t, t.get_rect(center=(W // 2, H // 2 - 40)))
        if self.state == "win":
            self.draw_sausage_reward(y=H // 2 + 10)
        self.screen.blit(s, s.get_rect(center=(W // 2, H // 2 + 70)))


def main():
    Game().run()


if __name__ == "__main__":
    main()