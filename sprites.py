"""Procedural sprite art for Dachshund Patrol.

Everything is drawn with pygame primitives at startup, so the project
needs no external image files.  Call init() once after pygame.init().
"""
import math
import pygame
import random

# Palette
BLACK = (18, 16, 20)
DARK = (10, 9, 12)
TAN = (198, 138, 82)
TAN_LIGHT = (226, 176, 122)
RED_BACKPACK = (150, 40, 45)
STEEL = (170, 175, 185)
STEEL_DARK = (95, 100, 110)
CYAN = (120, 230, 240)
EYE = (255, 230, 120)
WHITE = (240, 240, 240)

S = {}  # sprite registry filled by build functions


def init():
    build_dachshund()
    build_enemies()
    build_bases()
    build_fx()


# ---------------------------------------------------------------- helpers
def _surface(w, h, flags=pygame.SRCALPHA):
    return pygame.Surface((w, h), flags)


def _scaled(surf, size):
    return pygame.transform.smoothscale(surf, size) if surf.get_size() != size else surf


# ---------------------------------------------------------------- dachshund
def build_dachshund():
    """Build run / airborne / hit frames of a black & tan dachshund
    facing right.  Drawn at 4x then downscaled for smooth edges."""
    W, H = 4, 2  # scale factor
    fw, fh = 96 * W, 56 * W  # working size (drawn at 4x, then downscaled)

    def base():
        s = _surface(fw, fh)
        return s

    # Common geometry (working pixels, before downscale)
    body = pygame.Rect(8 * W, 22 * W, 58 * W, 18 * W)
    head = pygame.Rect(60 * W, 10 * W, 26 * W, 16 * W)
    muzzle = pygame.Rect(80 * W, 14 * W, 12 * W, 8 * W)
    ear = pygame.Rect(60 * W, 8 * W, 9 * W, 16 * W)
    tail = pygame.Rect(0, 18 * W, 10 * W, 5 * W)

    def draw_common(s, leg_offsets, backpack=True):
        # tail
        pygame.draw.rect(s, BLACK, tail, border_radius=3 * W)
        # body
        pygame.draw.rect(s, BLACK, body, border_radius=8 * W)
        # tan belly stripe
        pygame.draw.rect(s, TAN, (body.x + 4 * W, body.bottom - 5 * W, body.w - 8 * W, 4 * W), border_radius=2 * W)
        # head
        pygame.draw.rect(s, BLACK, head, border_radius=7 * W)
        # tan cheek / eyebrow
        pygame.draw.rect(s, TAN, (head.x + 2 * W, head.bottom - 7 * W, 8 * W, 5 * W), border_radius=2 * W)
        # muzzle
        pygame.draw.rect(s, TAN, muzzle, border_radius=4 * W)
        pygame.draw.rect(s, DARK, (muzzle.right - 3 * W, muzzle.y + 1 * W, 3 * W, 4 * W), border_radius=1 * W)
        # floppy ear
        pygame.draw.rect(s, DARK, ear, border_radius=4 * W)
        # eye
        pygame.draw.rect(s, EYE, (head.x + 14 * W, head.y + 5 * W, 3 * W, 3 * W) if head.w < 30 * W else (0, 0, 0, 0))
        # legs (rects per frame)
        for lx, ly, lw, lh in leg_offsets:
            pygame.draw.rect(s, BLACK, (lx * W, ly * W, lw * W, lh * W), border_radius=2 * W)
            pygame.draw.rect(s, TAN, (lx * W, (ly + lh - 2) * W, lw * W, 2 * W), border_radius=1 * W)
        # red adventure backpack with cannon
        if backpack:
            pygame.draw.rect(s, RED_BACKPACK, (16 * W, 14 * W, 22 * W, 10 * W), border_radius=3 * W)
            pygame.draw.rect(s, STEEL_DARK, (30 * W, 16 * W, 14 * W, 3 * W), border_radius=1 * W)

    frames = {}

    # RUN frames: legs cycle
    run_legs = [
        [(14, 38, 6, 12), (26, 40, 6, 10), (44, 38, 6, 12), (56, 40, 6, 10)],
        [(14, 40, 6, 10), (26, 38, 6, 12), (44, 40, 6, 10), (56, 38, 6, 12)],
        [(16, 38, 6, 12), (44, 40, 6, 10)],
        [(26, 38, 6, 12), (56, 40, 6, 10)],
    ]
    for i, legs in enumerate(run_legs):
        s = base()
        draw_common(s, legs)
        frames[f"run{i}"] = _scaled(s, (fw // W, fh // W))

    # AIRBORNE frame: legs tucked / splayed
    s = base()
    draw_common(s, [(16, 36, 12, 4), (52, 36, 12, 4)])
    frames["jump"] = _scaled(s, (fw // W, fh // W))

    # HIT frame: flash white silhouette
    s = base()
    s.fill(WHITE)
    frames["hit"] = _scaled(s, (fw // W, fh // W))

    S["dog_run"] = [frames[f"run{i}"] for i in range(len(run_legs))]
    S["dog_jump"] = frames["jump"]
    S["dog_hit"] = frames["hit"]
    S["dog_size"] = (fw // W, fh // W)

    # Bullet: little glowing bone
    bw, bh = 14, 6
    s = _surface(bw * 4, bh * 4)
    pygame.draw.rect(s, WHITE, (4, 6 * 1, 0, 0), border_radius=2)  # noop guard
    pygame.draw.rect(s, WHITE, (3 * 4, 5 * 4, 8 * 4, 2 * 4), border_radius=4)
    pygame.draw.circle(s, WHITE, (3 * 4, 6 * 4), 4 * 4 // 2 + 2)
    pygame.draw.circle(s, WHITE, (11 * 4, 6 * 4), 4 * 4 // 2 + 2)
    pygame.draw.circle(s, CYAN, (3 * 4, 6 * 4), 2 * 4 // 2 + 1)
    pygame.draw.circle(s, CYAN, (11 * 4, 6 * 4), 2 * 4 // 2 + 1)
    S["bullet"] = _scaled(s, (bw, bh))


# ---------------------------------------------------------------- enemies
def build_enemies():
    # --- Boulder (rolling debris) ---
    size = 30
    for shade, key in ((None, "boulder"),):
        s = _surface(size, size)
        pygame.draw.circle(s, (120, 118, 130), (size // 2, size // 2), size // 2 - 1)
        pygame.draw.circle(s, (85, 82, 95), (size // 2 + 4, size // 2 + 4), size // 3)
        pygame.draw.circle(s, (150, 148, 160), (size // 2 - 6, size // 2 - 6), size // 5)
        pygame.draw.circle(s, (60, 58, 70), (size // 2, size // 2), size // 2 - 1, 2)
        S["boulder"] = s
    S["boulder_frames"] = [S["boulder"],
                           pygame.transform.rotate(S["boulder"], 45),
                           pygame.transform.rotate(S["boulder"], 90),
                           pygame.transform.rotate(S["boulder"], 135)]

    # --- Mine (floating spiked debris) ---
    size = 26
    s = _surface(size, size)
    cx, cy = size // 2, size // 2
    for ang in range(0, 360, 45):
        import math
        r = size // 2 - 1
        x = cx + r * math.cos(math.radians(ang))
        y = cy + r * math.sin(math.radians(ang))
        pygame.draw.circle(s, (200, 90, 90), (int(x), int(y)), 4)
    pygame.draw.circle(s, (140, 45, 55), (cx, cy), size // 2 - 5)
    pygame.draw.circle(s, (220, 120, 120), (cx, cy), size // 2 - 5, 2)
    pygame.draw.circle(s, (255, 220, 120), (cx, cy), 3)
    S["mine"] = s

    # --- Hoppy alien blob (stage 3+) ---
    size = 28
    s = _surface(size, size)
    pygame.draw.ellipse(s, (90, 200, 120), (2, 8, size - 4, size - 10))
    pygame.draw.ellipse(s, (140, 240, 160), (6, 10, size - 16, size // 2))
    pygame.draw.circle(s, (20, 60, 40), (9, 14), 3)
    pygame.draw.circle(s, (20, 60, 40), (size - 10, 14), 3)
    S["hopper"] = s


# ---------------------------------------------------------------- bases
WOOD = (150, 96, 52)
WOOD_DARK = (104, 62, 32)
ROOF = (178, 60, 56)
ROOF_DARK = (128, 40, 40)
SAUSAGE = (208, 88, 50)
SAUSAGE_HI = (238, 142, 98)
SAUSAGE_MARK = (162, 58, 38)


def _build_kennel(banner=None):
    """Dog kennel drawn at 4x then downscaled.  Returns a Surface with
    its bottom edge on the ground line."""
    W4, H4 = 4, 4  # supersample
    fw, fh = 110 * W4, 92 * W4
    s = _surface(fw, fh)
    # body
    body = pygame.Rect(14 * W4, 40 * W4, 82 * W4, 52 * W4)
    pygame.draw.rect(s, WOOD, body, border_radius=3 * W4)
    # plank lines
    for py in (52, 64, 76):
        pygame.draw.rect(s, WOOD_DARK, (16 * W4, py * W4, 78 * W4, 1 * W4))
    # roof (triangle with overhang)
    pygame.draw.polygon(s, ROOF, [(6 * W4, 44 * W4), (55 * W4, 10 * W4),
                                   (104 * W4, 44 * W4)])
    pygame.draw.polygon(s, ROOF_DARK, [(6 * W4, 44 * W4), (55 * W4, 10 * W4),
                                        (104 * W4, 44 * W4)], 2 * W4)
    # arched doorway
    door = pygame.Rect(38 * W4, 56 * W4, 34 * W4, 36 * W4)
    pygame.draw.rect(s, DARK, door, border_radius=14 * W4)
    pygame.draw.rect(s, WOOD_DARK, door, 2 * W4, border_radius=14 * W4)
    # bone nameplate above the door
    pygame.draw.rect(s, WHITE, (40 * W4, 46 * W4, 30 * W4, 7 * W4), border_radius=3 * W4)
    pygame.draw.circle(s, WHITE, (41 * W4, 48 * W4), 3 * W4)
    pygame.draw.circle(s, WHITE, (41 * W4, 52 * W4), 3 * W4)
    pygame.draw.circle(s, WHITE, (69 * W4, 48 * W4), 3 * W4)
    pygame.draw.circle(s, WHITE, (69 * W4, 52 * W4), 3 * W4)
    if banner:
        # little pennant flag on the roof peak
        pygame.draw.rect(s, STEEL_DARK, (54 * W4, 0, 2 * W4, 12 * W4))
        pygame.draw.polygon(s, banner, [(56 * W4, 0), (76 * W4, 5 * W4),
                                         (56 * W4, 10 * W4)])
    return _scaled(s, (fw // W4, fh // W4))


def build_bases():
    S["kennel_start"] = _build_kennel()
    S["kennel_finish"] = _build_kennel(banner=(250, 210, 80))
    S["sausage"] = _build_sausage()


def _build_sausage():
    """Plump curved link with grill marks and twisted ends, drawn at 4x."""
    SS = 4
    sw, sh = 36, 18
    s = _surface(sw * SS, sh * SS)
    n = 28

    def centre(t):
        """Sagging smile-curve: ends raised, middle plump and low."""
        x = 4.5 + t * (sw - 9)
        y = 5.0 + 5.2 * math.sin(math.pi * t)
        r = 3.0 + 1.9 * math.sin(math.pi * t)
        return x, y, r

    # twisted end fins first so the body overlaps their inner edge
    for pts in (((0.6, 1.6), (5.0, 4.6), (0.6, 8.0)),
                ((sw - 0.6, 1.6), (sw - 5.0, 4.6), (sw - 0.6, 8.0))):
        pygame.draw.polygon(s, SAUSAGE, [(px * SS, py * SS) for px, py in pts])
    # body: chain of circles along the curve
    for i in range(n + 1):
        x, y, r = centre(i / n)
        pygame.draw.circle(s, SAUSAGE, (x * SS, y * SS), r * SS)
    # top highlight ridge
    for i in range(3, n - 2):
        x, y, r = centre(i / n)
        pygame.draw.circle(s, SAUSAGE_HI, (x * SS, (y - r + 1.2) * SS), 0.85 * SS)
    # grill marks: short dark slashes slanting across the body
    for t in (0.24, 0.38, 0.5, 0.62, 0.76):
        x, y, r = centre(t)
        p1 = ((x - 0.5) * SS, (y - r + 1.4) * SS)
        p2 = ((x + 1.1) * SS, (y - r + 3.6) * SS)
        pygame.draw.line(s, SAUSAGE_MARK, p1, p2, width=int(1.0 * SS))
    return _scaled(s, (sw, sh))


# ---------------------------------------------------------------- fx / ui
def build_fx():
    # Explosion frames: expanding ring + shards
    frames = []
    for i, r in enumerate((8, 16, 24, 30)):
        size = 64
        s = _surface(size, size)
        c = size // 2
        col = (255, 200 - i * 40, 90 - i * 20)
        pygame.draw.circle(s, col, (c, c), r, max(2, 6 - i))
        import math
        for ang in range(0, 360, 60):
            x = c + (r + 6) * math.cos(math.radians(ang + i * 15))
            y = c + (r + 6) * math.sin(math.radians(ang + i * 15))
            pygame.draw.rect(s, (255, 230, 140), (int(x) - 2, int(y) - 2, 4, 4))
        frames.append(s)
    S["explosion"] = frames

    # Layered star sprites for parallax depth (small/dim = far away)
    far = _surface(2, 2)
    pygame.draw.rect(far, (105, 115, 155), (0, 0, 2, 2))
    S["star_far"] = far
    mid = _surface(3, 3)
    pygame.draw.rect(mid, (205, 218, 255), (0, 0, 3, 3))
    S["star_mid"] = mid
    near = _surface(5, 5)                      # plus-shaped sparkle
    pygame.draw.rect(near, (255, 255, 235), (2, 0, 1, 5))
    pygame.draw.rect(near, (255, 255, 235), (0, 2, 5, 1))
    pygame.draw.rect(near, (255, 250, 200), (1, 1, 3, 3))
    S["star_near"] = near
    S["star"] = mid                             # legacy alias
    S["ridge"] = _make_ridge()


def _make_ridge(w=1920, h=240, color=(30, 24, 56)):
    """Seamlessly tileable jagged mountain silhouette for the parallax
    background. Built from random triangular peaks; every peak is also
    stamped with wrap-around so left and right edges join."""
    rng = random.Random(11)
    top = [h] * w                    # y of ridge line per column
    for _ in range(16):
        px = rng.uniform(0, w)
        hp = rng.uniform(60, h - 40)  # peak height
        hw = rng.uniform(70, 220)      # half width
        for dx in range(int(hw) + 1):
            y = h - hp * (1.0 - dx / hw)
            for x in (int(px + dx) % w, int(px - dx) % w):
                if y < top[x]:
                    top[x] = int(y)
    s = _surface(w, h)
    pts = [(0, h)] + [(x, top[x]) for x in range(w)] + [(w - 1, h)]
    pygame.draw.polygon(s, color, pts)
    return s


def get(name):
    return S.get(name)