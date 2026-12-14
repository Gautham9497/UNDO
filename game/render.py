"""Procedural pixel-art generation and scene rendering.

All art is drawn at startup with ``pygame.draw`` and cached on Surfaces — no
image files.  The renderer draws the 480x270 canvas; scaling to the window is
handled in main.py / states.py.
"""

import math
import random

import pygame

from game import settings as S
from game import fx as fxmod


# ---------------------------------------------------------------------------
# palettes
# ---------------------------------------------------------------------------
P1_PAL = {
    "suit": (44, 50, 72), "suit_dark": (30, 35, 52), "stripe": S.CYAN,
    "visor": S.CYAN, "skin": (238, 196, 158), "pack": (58, 66, 94),
    "boot": (24, 28, 44),
}
P2_PAL = {
    "suit": (46, 46, 74), "suit_dark": (31, 31, 52), "stripe": S.MAGENTA,
    "visor": S.MAGENTA, "skin": (240, 200, 160), "pack": (60, 52, 90),
    "boot": (26, 24, 46),
}
GHOST1_PAL = {
    "suit": (38, 150, 180), "suit_dark": (28, 112, 138), "stripe": (168, 246, 255),
    "visor": (210, 250, 255), "skin": (128, 224, 240), "pack": (46, 170, 202),
    "boot": (26, 132, 160),
}
GHOST2_PAL = {
    "suit": (186, 60, 148), "suit_dark": (140, 44, 112), "stripe": (255, 168, 226),
    "visor": (255, 210, 240), "skin": (240, 140, 200), "pack": (206, 66, 160),
    "boot": (150, 42, 118),
}


def _rect(surf, color, rect):
    pygame.draw.rect(surf, color, rect)


class Assets:
    """Generates and caches every sprite and background layer."""

    def __init__(self):
        self.tiles = {}
        self.hazard_frames = []
        self.acid_frames = []
        self.chars = {}          # (palette_key, anim, frame, facing) -> Surface
        self.plate_up = None
        self.plate_down = None
        self.lever_off = None
        self.lever_on = None
        self.platform = None
        self.crate = None
        self.clock_face = None
        self.gear = None
        self.monitor = None
        self.lights = {}         # (color, size) -> Surface
        self.vignette = None
        self.scanlines = None
        self.bg_layers = []
        self._build()

    # ---------------------------------------------------------------- tiles
    def _build(self):
        self._build_tiles()
        self._build_hazard()
        self._build_chars()
        self._build_objects()
        self._build_lights()
        self._build_background()
        self._build_post()

    def _build_tiles(self):
        for flags in range(16):
            up = bool(flags & 1)
            down = bool(flags & 2)
            left = bool(flags & 4)
            right = bool(flags & 8)
            self.tiles[flags] = self._tile_surface(up, down, left, right)

    def _tile_surface(self, up, down, left, right):
        s = pygame.Surface((S.TILE, S.TILE))
        base = S.STEEL
        # vertical shading
        for y in range(S.TILE):
            f = 1.0 - y / S.TILE * 0.35
            pygame.draw.line(s, (int(base[0] * f), int(base[1] * f), int(base[2] * f)),
                             (0, y), (S.TILE, y))
        # rivets
        riv = S.STEEL_DARK
        pygame.draw.rect(s, riv, (3, 3, 2, 2))
        pygame.draw.rect(s, riv, (11, 3, 2, 2))
        pygame.draw.rect(s, riv, (3, 11, 2, 2))
        pygame.draw.rect(s, riv, (11, 11, 2, 2))
        # edges / borders where open
        if up:
            pygame.draw.line(s, S.STEEL_EDGE, (0, 0), (S.TILE - 1, 0), 2)
        if down:
            pygame.draw.line(s, S.STEEL_DARK, (0, S.TILE - 1), (S.TILE - 1, S.TILE - 1), 2)
        if left:
            pygame.draw.line(s, S.STEEL_EDGE, (0, 0), (0, S.TILE - 1), 2)
        if right:
            pygame.draw.line(s, S.STEEL_DARK, (S.TILE - 1, 0), (S.TILE - 1, S.TILE - 1), 2)
        # corner caps
        if up and left:
            pygame.draw.rect(s, S.STEEL_EDGE, (0, 0, 2, 2))
        if up and right:
            pygame.draw.rect(s, S.STEEL_EDGE, (S.TILE - 2, 0, 2, 2))
        if down and left:
            pygame.draw.rect(s, S.STEEL_DARK, (0, S.TILE - 2, 2, 2))
        if down and right:
            pygame.draw.rect(s, S.STEEL_DARK, (S.TILE - 2, S.TILE - 2, 2, 2))
        return s

    def _build_hazard(self):
        # sparking floor (solid) — animated RED warning stripes
        for f in range(2):
            s = pygame.Surface((S.TILE, S.TILE))
            s.fill((46, 14, 20))
            for x in range(-S.TILE, S.TILE * 2, 8):
                shift = (x + f * 4) % (S.TILE * 2)
                pts = [(shift - 4, S.TILE), (shift, 0), (shift + 4, 0), (shift, S.TILE)]
                pygame.draw.polygon(s, S.RED, pts)
            pygame.draw.rect(s, (255, 140, 150), (0, 0, S.TILE, 1))
            pygame.draw.rect(s, (110, 24, 34), (0, S.TILE - 1, S.TILE, 1))
            self.hazard_frames.append(s)
        # acid (non-solid) — 2 frames of wavy RED surface
        for f in range(2):
            s = pygame.Surface((S.TILE, S.TILE), pygame.SRCALPHA)
            for y in range(S.TILE):
                t = y / (S.TILE - 1)
                col = (int(150 + 70 * t), int(28 + 26 * t), int(40 + 30 * t))
                pygame.draw.line(s, (*col, 232), (0, y), (S.TILE, y))
            # top surface highlight and bubbles
            pygame.draw.rect(s, (255, 170, 170, 235), (0, 0, S.TILE, 1))
            for x in range(0, S.TILE, 8):
                off = f * 2
                pygame.draw.rect(s, (255, 130, 135, 200), (x + off, 2, 5, 2))
                pygame.draw.rect(s, (255, 200, 200, 170), (x + 4 - off, 7, 3, 2))
                pygame.draw.rect(s, (120, 18, 30, 190), (x + 2 + off, 12, 4, 2))
            self.acid_frames.append(s)

    # ----------------------------------------------------------- characters
    def _build_chars(self):
        pals = [("p1", P1_PAL), ("p2", P2_PAL), ("g1", GHOST1_PAL), ("g2", GHOST2_PAL)]
        for key, pal in pals:
            for anim in ("idle", "run", "jump", "fall", "land", "interact"):
                n = 2 if anim == "idle" else (4 if anim == "run" else 1)
                for frame in range(n):
                    base = self._char_frame(pal, anim, frame)
                    for facing in (1, -1):
                        if facing == 1:
                            self.chars[(key, anim, frame, facing)] = base
                        else:
                            self.chars[(key, anim, frame, facing)] = pygame.transform.flip(base, True, False)
        # bake ghost alpha + dither
        for key in ("g1", "g2"):
            for k, surf in list(self.chars.items()):
                if k[0] == key:
                    surf.set_alpha(168)
                    self._dither(surf)

    def _dither(self, surf):
        for y in range(1, surf.get_height(), 2):
            for x in range(surf.get_width()):
                c = surf.get_at((x, y))
                if c.a > 0:
                    surf.set_at((x, y), (c.r, c.g, c.b, max(0, c.a - 55)))

    def _char_frame(self, pal, anim, frame):
        s = pygame.Surface((16, 24), pygame.SRCALPHA)
        suit = pal["suit"]
        suit_d = pal["suit_dark"]
        stripe = pal["stripe"]
        visor = pal["visor"]
        skin = pal["skin"]
        pack = pal["pack"]
        boot = pal["boot"]

        bob = 0
        if anim == "idle":
            bob = frame % 2
        elif anim == "run":
            bob = (0, 1, 0, 1)[frame]
        elif anim == "land":
            bob = 2

        # legs
        if anim == "jump":
            _rect(s, boot, (5, 17, 3, 3))
            _rect(s, boot, (8, 17, 3, 3))
            _rect(s, suit, (5, 14, 3, 4))
            _rect(s, suit, (8, 14, 3, 4))
        elif anim == "fall":
            _rect(s, suit, (4, 15, 3, 6))
            _rect(s, suit, (9, 15, 3, 6))
            _rect(s, boot, (4, 20, 3, 3))
            _rect(s, boot, (9, 20, 3, 3))
        elif anim == "run":
            if frame == 0:
                _rect(s, suit, (5, 15, 3, 6)); _rect(s, boot, (5, 20, 3, 3))
                _rect(s, suit, (9, 15, 3, 5)); _rect(s, boot, (9, 20, 3, 3))
            elif frame == 1:
                _rect(s, suit, (5, 15, 3, 5)); _rect(s, boot, (5, 20, 3, 3))
                _rect(s, suit, (9, 15, 3, 6)); _rect(s, boot, (9, 20, 3, 3))
            elif frame == 2:
                _rect(s, suit, (4, 15, 3, 6)); _rect(s, boot, (4, 20, 3, 3))
                _rect(s, suit, (9, 15, 3, 5)); _rect(s, boot, (9, 20, 3, 3))
            else:
                _rect(s, suit, (5, 15, 3, 5)); _rect(s, boot, (5, 20, 3, 3))
                _rect(s, suit, (8, 15, 3, 6)); _rect(s, boot, (8, 20, 3, 3))
        else:
            _rect(s, suit, (5, 15, 3, 6))
            _rect(s, suit, (8, 15, 3, 6))
            _rect(s, boot, (5, 21, 3, 3))
            _rect(s, boot, (8, 21, 3, 3))

        # backpack
        _rect(s, pack, (1, 8 + bob, 4, 8))

        # torso
        _rect(s, suit_d, (5, 7 + bob, 7, 8))
        _rect(s, suit, (6, 7 + bob, 5, 8))
        # stripe
        _rect(s, stripe, (8, 8 + bob, 2, 6))

        # head + visor
        _rect(s, suit_d, (5, 1 + bob, 6, 6))
        _rect(s, skin, (5, 1 + bob, 5, 5))
        _rect(s, visor, (8, 2 + bob, 3, 3))

        # arm
        if anim == "interact":
            _rect(s, suit, (11, 8 + bob, 4, 3))
            _rect(s, skin, (14, 8 + bob, 2, 2))
        elif anim in ("jump", "fall"):
            _rect(s, suit, (11, 5 + bob, 2, 4))
        else:
            _rect(s, suit, (11, 8 + bob, 2, 6))

        return s

    # -------------------------------------------------------------- objects
    def _build_objects(self):
        self.plate_up = self._plate(0.0)
        self.plate_down = self._plate(1.0)
        self.lever_off = self._lever(0.0)
        self.lever_on = self._lever(1.0)
        self.platform = self._platform()
        self.crate = self._crate()
        self.clock_face = self._clock_face()
        self.gear = self._gear()
        self.monitor = self._monitor()

    def _plate(self, dep):
        s = pygame.Surface((16, 8), pygame.SRCALPHA)
        pygame.draw.rect(s, S.STEEL_DARK, (0, 3 + dep, 16, 5))
        pygame.draw.rect(s, S.STEEL, (1, 2 + dep, 14, 3))
        col = S.AMBER if dep > 0.5 else (90, 100, 120)
        pygame.draw.line(s, col, (1, 1 + dep), (15, 1 + dep), 1)
        pygame.draw.line(s, col, (0, 3 + dep), (0, 7), 1)
        pygame.draw.line(s, col, (15, 3 + dep), (15, 7), 1)
        return s

    def _lever(self, on):
        s = pygame.Surface((12, 16), pygame.SRCALPHA)
        pygame.draw.rect(s, S.STEEL_DARK, (2, 8, 8, 8))
        pygame.draw.rect(s, S.STEEL, (3, 8, 6, 7))
        hx = 4 if on else 9
        pygame.draw.line(s, S.AMBER, (hx, 8), (hx, 2), 3)
        pygame.draw.circle(s, S.AMBER, (hx, 2), 2)
        pygame.draw.circle(s, (255, 230, 170), (hx - 1, 1), 1)
        return s

    def _platform(self):
        s = pygame.Surface((32, 10), pygame.SRCALPHA)
        pygame.draw.rect(s, S.STEEL_DARK, (0, 0, 32, 10))
        pygame.draw.rect(s, S.STEEL, (1, 1, 30, 3))
        pygame.draw.line(s, S.STEEL_EDGE, (1, 1), (31, 1), 1)
        pygame.draw.rect(s, S.CYAN, (6, 7, 3, 3))
        pygame.draw.rect(s, S.CYAN, (15, 7, 3, 3))
        pygame.draw.rect(s, S.CYAN, (24, 7, 3, 3))
        return s

    def _crate(self):
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        pygame.draw.rect(s, (110, 88, 50), (0, 0, 16, 16))
        pygame.draw.rect(s, (86, 68, 38), (1, 1, 14, 14))
        pygame.draw.line(s, (140, 115, 70), (1, 1), (15, 1), 1)
        pygame.draw.line(s, (140, 115, 70), (1, 1), (1, 15), 1)
        pygame.draw.line(s, (60, 46, 26), (1, 15), (15, 15), 1)
        pygame.draw.line(s, (60, 46, 26), (15, 1), (15, 15), 1)
        pygame.draw.rect(s, (70, 56, 32), (0, 5, 16, 2))
        pygame.draw.rect(s, (70, 56, 32), (0, 10, 16, 2))
        return s

    def _clock_face(self):
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        pygame.draw.circle(s, S.STEEL_DARK, (8, 8), 7)
        pygame.draw.circle(s, (30, 36, 54), (8, 8), 6)
        pygame.draw.circle(s, S.GREEN, (8, 8), 1)
        for a in range(4):
            ang = a * math.pi / 2
            x = 8 + int(math.cos(ang) * 5)
            y = 8 + int(math.sin(ang) * 5)
            s.set_at((x, y), S.GREEN)
        return s

    def _gear(self):
        s = pygame.Surface((20, 20), pygame.SRCALPHA)
        pygame.draw.circle(s, S.STEEL, (10, 10), 8)
        pygame.draw.circle(s, (20, 24, 36), (10, 10), 4)
        for a in range(8):
            ang = a * math.tau / 8
            x = 10 + int(math.cos(ang) * 10)
            y = 10 + int(math.sin(ang) * 10)
            pygame.draw.rect(s, S.STEEL, (x - 2, y - 2, 4, 4))
        return s

    def _monitor(self):
        s = pygame.Surface((22, 16), pygame.SRCALPHA)
        pygame.draw.rect(s, S.STEEL_DARK, (0, 0, 22, 16))
        pygame.draw.rect(s, (14, 24, 30), (2, 2, 18, 10))
        pygame.draw.line(s, (50, 180, 120), (2, 13), (20, 13), 1)
        return s

    # ---------------------------------------------------------------- lights
    def _build_lights(self):
        colors = {
            "white": (235, 240, 250), "cyan": S.CYAN, "magenta": S.MAGENTA,
            "amber": S.AMBER, "green": S.GREEN, "red": S.RED, "blue": (80, 130, 255),
        }
        for name, col in colors.items():
            self.lights[(name, 160)] = self._radial(160, col)
            self.lights[(name, 80)] = self._radial(80, col)
            self.lights[(name, 40)] = self._radial(40, col)

    def _radial(self, size, color):
        s = pygame.Surface((size, size))
        c = size / 2
        for y in range(size):
            for x in range(size):
                d = math.hypot(x - c, y - c) / c
                f = max(0.0, 1.0 - d)
                f = f * f
                s.set_at((x, y), (int(color[0] * f), int(color[1] * f), int(color[2] * f)))
        return s

    # ------------------------------------------------------------ background
    def _build_background(self):
        w, h = S.CANVAS_W, S.CANVAS_H
        # layer 0: distant
        l0 = pygame.Surface((w, h))
        for y in range(h):
            f = y / h
            col = (int(11 + 12 * f), int(16 + 18 * f), int(32 + 40 * f))
            pygame.draw.line(l0, col, (0, y), (w, y))
        # distant silhouettes
        rnd = random.Random(7)
        for i in range(14):
            x = rnd.randint(0, w - 30)
            bw = rnd.randint(14, 34)
            bh = rnd.randint(30, 90)
            by = rnd.randint(60, h - bh)
            pygame.draw.rect(l0, (22, 30, 52), (x, by, bw, bh))
            for wy in range(by + 6, by + bh - 4, 8):
                if rnd.random() < 0.6:
                    pygame.draw.rect(l0, (40, 70, 110), (x + 3, wy, 4, 3))
        self.bg_layers.append(l0)

        # layer 1: mid pipes/machinery
        l1 = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(5):
            x = rnd.randint(0, w - 10)
            r = rnd.randint(3, 6)
            top = rnd.randint(0, 40)
            pygame.draw.rect(l1, (35, 42, 66), (x, top, r, h - top))
            pygame.draw.rect(l1, (52, 62, 92), (x, top, r, 3))
        self.bg_layers.append(l1)

        # layer 2: foreground dust specks (drawn as faint dots)
        l2 = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(40):
            x = rnd.randint(0, w)
            y = rnd.randint(0, h)
            pygame.draw.rect(l2, (120, 130, 160, 40), (x, y, 1, 1))
        self.bg_layers.append(l2)

    # ----------------------------------------------------------------- post
    def _build_post(self):
        w, h = S.CANVAS_W, S.CANVAS_H
        vig = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(24):
            a = int(i * i * 0.4)
            pygame.draw.rect(vig, (0, 0, 0, a), (i, i, w - 2 * i, h - 2 * i), 1)
        self.vignette = vig

        scan = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(0, h, 2):
            pygame.draw.line(scan, (0, 0, 0, 42), (0, y), (w, y))
        self.scanlines = scan


# ---------------------------------------------------------------------------
# renderer
# ---------------------------------------------------------------------------
class Renderer:
    def __init__(self, assets, font):
        self.a = assets
        self.font = font
        self._dark_overlay = pygame.Surface((S.CANVAS_W, S.CANVAS_H), pygame.SRCALPHA)
        self._dark_overlay.fill((8, 12, 24, S.AMBIENT_DARK_ALPHA))
        self._scan_boost = pygame.Surface((S.CANVAS_W, S.CANVAS_H), pygame.SRCALPHA)
        for y in range(0, S.CANVAS_H, 2):
            pygame.draw.line(self._scan_boost, (0, 0, 0, 90), (0, y), (S.CANVAS_W, y))

    # ------------------------------------------------------------- helpers
    def _tile_neighbors(self, level, tx, ty):
        up = level.solid(tx, ty - 1)
        down = level.solid(tx, ty + 1)
        left = level.solid(tx - 1, ty)
        right = level.solid(tx + 1, ty)
        return (1 if up else 0) | (2 if down else 0) | (4 if left else 0) | (8 if right else 0)

    # -------------------------------------------------------------- background
    def draw_background(self, canvas, t, accent):
        # slow drifting parallax
        off0 = int(t * 2) % S.CANVAS_W
        off1 = int(t * 5) % S.CANVAS_W
        canvas.blit(self.a.bg_layers[0], (0, 0))
        # accent tint wash
        tint = pygame.Surface((S.CANVAS_W, S.CANVAS_H), pygame.SRCALPHA)
        tint.fill((*accent, 30))
        canvas.blit(tint, (0, 0))
        canvas.blit(self.a.bg_layers[1], (0, 0))
        self._draw_animated_bg(canvas, t)
        canvas.blit(self.a.bg_layers[2], (0, 0))

    def _draw_animated_bg(self, canvas, t):
        # rotating gears
        for (gx, gy, rate) in ((40, 60, 0.4), (430, 90, -0.3), (250, 40, 0.2)):
            ang = int(t * rate * 60) % 360
            rot = pygame.transform.rotate(self.a.gear, -ang)
            canvas.blit(rot, (gx - rot.get_width() // 2, gy - rot.get_height() // 2))
        # warning lights
        for (lx, ly, col, period) in ((60, 40, S.RED, 40), (400, 50, S.AMBER, 55), (200, 30, S.RED, 47)):
            if (int(t * 60) // period) % 2 == 0:
                pygame.draw.circle(canvas, col, (lx, ly), 2)
            pygame.draw.circle(canvas, (40, 44, 60), (lx, ly), 3, 1)
        # monitors with scrolling data
        self._draw_monitor(canvas, 90, 52, t)
        self._draw_monitor(canvas, 330, 74, t + 3)

    def _draw_monitor(self, canvas, x, y, t):
        canvas.blit(self.a.monitor, (x, y))
        for r in range(3):
            for i in range(8):
                phase = (int(t * 4) + r * 5 + i * 2) % 10
                if phase < 6:
                    pygame.draw.rect(canvas, (60, 200, 140), (x + 3 + i * 2, y + 3 + r * 3, 2, 2))

    # ------------------------------------------------------------------ tiles
    def draw_tiles(self, canvas, level, t):
        for ty in range(S.LEVEL_H_TILES):
            for tx in range(S.LEVEL_W_TILES):
                ch = level.decor[ty][tx]
                px = tx * S.TILE
                py = S.LEVEL_TOP + ty * S.TILE
                if level.hazard[ty][tx]:
                    frame = (int(t * 60) // 10) % 2
                    if ch == "^":
                        canvas.blit(self.a.hazard_frames[frame], (px, py))
                    elif ch == "~":
                        canvas.blit(self.a.acid_frames[frame], (px, py))
                elif level.solid_grid[ty][tx]:
                    flags = self._tile_neighbors(level, tx, ty)
                    canvas.blit(self.a.tiles[flags], (px, py))
                    if ch == "|":
                        pygame.draw.rect(canvas, S.STEEL_LIGHT, (px + 5, py, 3, S.TILE))
                        pygame.draw.rect(canvas, S.STEEL_DARK, (px + 9, py, 2, S.TILE))
                elif ch == "v":
                    self._draw_vent(canvas, px, py)
                elif ch == "g":
                    self._draw_glass(canvas, px, py)

    def _draw_vent(self, canvas, x, y):
        pygame.draw.rect(canvas, S.STEEL_DARK, (x + 2, y + 4, 12, 8))
        for i in range(4):
            pygame.draw.line(canvas, S.STEEL_LIGHT, (x + 3, y + 5 + i * 2), (x + 13, y + 5 + i * 2), 1)

    def _draw_glass(self, canvas, x, y):
        pygame.draw.rect(canvas, (24, 44, 70), (x, y, S.TILE, S.TILE))
        pygame.draw.rect(canvas, S.STEEL_DARK, (x, y, S.TILE, S.TILE), 1)
        pygame.draw.line(canvas, (70, 120, 170), (x + 3, y + 4), (x + 5, y + 12), 1)
        pygame.draw.line(canvas, (70, 120, 170), (x + 10, y + 4), (x + 12, y + 12), 1)

    # ------------------------------------------------------------------ wires
    def draw_wires(self, canvas, level):
        for door in level.doors:
            for lid in door.links:
                obj = level.by_id.get(lid)
                if obj is None:
                    continue
                x0 = obj.x + obj.w / 2
                y0 = S.LEVEL_TOP + obj.y + obj.h / 2
                x1 = door.x + door.w / 2
                y1 = S.LEVEL_TOP + door.y + door.h / 2
                # always faintly visible; brighter while the door is open
                alpha = 120 + int(door.anim * 135)
                self._wire(canvas, x0, y0, x1, y1, obj.color, alpha)
        for plat in level.platforms:
            if plat.gate and level.by_id.get(plat.gate):
                obj = level.by_id[plat.gate]
                self._wire(canvas, obj.x + obj.w / 2, S.LEVEL_TOP + obj.y + obj.h / 2,
                           plat.x + plat.w / 2, S.LEVEL_TOP + plat.y + plat.h / 2,
                           plat.color, 150)

    def _wire(self, canvas, x0, y0, x1, y1, color, alpha):
        # dotted glowing wire
        steps = max(4, int(math.hypot(x1 - x0, y1 - y0) / 5))
        base = min(1.0, alpha / 255.0)
        for i in range(steps):
            f = i / steps
            x = int(x0 + (x1 - x0) * f)
            y = int(y0 + (y1 - y0) * f)
            dim = base * (1.0 if i % 2 == 0 else 0.45)
            pygame.draw.rect(canvas, (int(color[0] * dim), int(color[1] * dim), int(color[2] * dim)),
                             (x - 1, y - 1, 3, 3))

    # ---------------------------------------------------------------- objects
    def draw_objects(self, canvas, level, t):
        for obj in level.objects:
            if obj.kind == "plate":
                self._draw_plate(canvas, obj, t)
            elif obj.kind == "lever":
                self._draw_lever(canvas, obj)
            elif obj.kind == "door":
                self._draw_door(canvas, obj, t)
            elif obj.kind == "platform":
                self._draw_platform(canvas, obj, t)
            elif obj.kind == "crate":
                canvas.blit(self.a.crate, (int(obj.x), S.LEVEL_TOP + int(obj.y)))
            elif obj.kind == "laser":
                self._draw_laser(canvas, obj, t)
            elif obj.kind == "checkpoint":
                self._draw_checkpoint(canvas, obj, t)
            elif obj.kind == "exit":
                self._draw_exit(canvas, obj, t)

    def _draw_plate(self, canvas, obj, t):
        x, y = int(obj.x), S.LEVEL_TOP + int(obj.y)
        if obj.press_anim < 0.5:
            canvas.blit(self.a.plate_up, (x, y))
        else:
            canvas.blit(self.a.plate_down, (x, y - 2))
        if obj.pressed:
            glow = int(120 + 60 * math.sin(t * 20))
            pygame.draw.line(canvas, (min(255, obj.color[0]), min(255, obj.color[1]), min(255, obj.color[2])),
                             (x + 1, y - 1), (x + 15, y - 1), 2)

    def _draw_lever(self, canvas, obj):
        x, y = int(obj.x), S.LEVEL_TOP + int(obj.y)
        canvas.blit(self.a.lever_on if obj.anim > 0.5 else self.a.lever_off, (x, y))

    def _draw_door(self, canvas, obj, t):
        x, y = int(obj.x), S.LEVEL_TOP + int(obj.y)
        w, h = obj.w, obj.h
        open_h = int(h * (1.0 - obj.anim))
        # frame
        pygame.draw.rect(canvas, S.STEEL_DARK, (x - 2, y - 2, w + 4, h + 2))
        # shutter (retracts upward)
        if open_h > 0:
            shutter = pygame.Rect(x, y + h - open_h, w, open_h)
            pygame.draw.rect(canvas, S.STEEL, shutter)
            for yy in range(shutter.top + 2, shutter.bottom - 1, 5):
                pygame.draw.line(canvas, S.STEEL_DARK, (shutter.left + 2, yy), (shutter.right - 2, yy), 1)
        # glowing edges
        if obj.open:
            col = S.GREEN
        else:
            col = obj.color
        pygame.draw.line(canvas, col, (x, y), (x, y + h), 1)
        pygame.draw.line(canvas, col, (x + w - 1, y), (x + w - 1, y + h), 1)

    def _draw_platform(self, canvas, obj, t):
        x, y = int(obj.x), S.LEVEL_TOP + int(obj.y)
        canvas.blit(self.a.platform, (x, y))
        flick = int(3 + math.sin(t * 30) * 1.5)
        pygame.draw.rect(canvas, (40, 90, 130), (x + 6, y + 10, 20, flick))

    def _draw_laser(self, canvas, obj, t):
        x, y = int(obj.x), S.LEVEL_TOP + int(obj.y)
        if not obj.active:
            pygame.draw.rect(canvas, S.STEEL_DARK, (x - 1, y - 1, obj.w + 2, obj.h + 2))
            return
        col = S.RED
        for i in range(3):
            a = int(90 + 60 * math.sin(t * 18 + i))
            pygame.draw.rect(canvas, (col[0], col[1] // 2, col[2] // 2), (x - i * 2, y - i * 2, obj.w + i * 4, obj.h + i * 4), 1)
        pygame.draw.rect(canvas, col, (x, y, obj.w, obj.h))

    def _draw_checkpoint(self, canvas, obj, t):
        x, y = int(obj.x), S.LEVEL_TOP + int(obj.y)
        canvas.blit(self.a.clock_face, (x, y))
        ang = t * 6
        cx, cy = x + 8, y + 8
        pygame.draw.line(canvas, S.GREEN, (cx, cy), (cx + int(math.cos(ang) * 4), cy + int(math.sin(ang) * 4)), 1)
        pygame.draw.line(canvas, (200, 255, 220), (cx, cy), (cx + int(math.cos(ang * 0.5) * 3), cy + int(math.sin(ang * 0.5) * 3)), 1)
        if obj.glow > 0.05:
            pygame.draw.circle(canvas, (int(109 * obj.glow), int(255 * obj.glow), int(154 * obj.glow)),
                               (cx, cy), 9, 1)

    def _draw_exit(self, canvas, obj, t):
        x, y = int(obj.x), S.LEVEL_TOP + int(obj.y)
        w, h = obj.w, obj.h
        cx, cy = x + w // 2, y + h // 2
        pulse = 0.5 + 0.5 * math.sin(t * 8)
        pygame.draw.ellipse(canvas, (30, 90, 70), (x, y, w, h))
        pygame.draw.ellipse(canvas, (50, 180, 130), (x + 3, y + 3, w - 6, h - 6))
        pygame.draw.ellipse(canvas, S.GREEN, (x + 6, y + 6, w - 12, h - 12))
        pygame.draw.ellipse(canvas, (200, 255, 220), (cx - 2, cy - 3, 4, 6))
        if obj.charge > 0.5:
            pygame.draw.ellipse(canvas, (200, 255, 220), (x - 2, y - 2, w + 4, h + 4), 2)

    # ------------------------------------------------------------ characters
    def _char_key(self, player_index, ghost, anim, frame, facing):
        key = ("g1" if player_index == 0 else "g2") if ghost else ("p1" if player_index == 0 else "p2")
        return (key, anim, frame, facing)

    def _frame_for_anim(self, anim, anim_time):
        if anim == "run":
            return (int(anim_time) // 6) % 4
        if anim == "idle":
            return (int(anim_time) // 18) % 2
        return 0

    def draw_players(self, canvas, level, t):
        scrubbing = level.state == "rewind"
        for p in level.players:
            if scrubbing:
                sx, sy, facing, anim = level.scrub[p.index]
                x = int(sx)
                y = S.LEVEL_TOP + int(sy)
                frame = 0
            else:
                x = int(p.x)
                y = S.LEVEL_TOP + int(p.y)
                facing = p.facing
                frame = self._frame_for_anim(p.anim, p.anim_time)
                if p.land_timer > 0:
                    anim = "land"
                    frame = 0
                else:
                    anim = p.anim
            spr = self.a.chars.get(self._char_key(p.index, False, anim, frame, facing))
            if spr:
                canvas.blit(spr, (x - 2, y))
            if not scrubbing and p.respawn_flash > 0:
                if (p.respawn_flash // 3) % 2 == 0:
                    pygame.draw.rect(canvas, (255, 255, 255), (x - 2, y, 16, 24), 1)

    def draw_ghosts(self, canvas, level, t):
        for g in level.ghosts:
            # afterimage trail
            for i, (tx, ty) in enumerate(g.trail):
                a = int(40 * (i + 1) / max(1, len(g.trail)))
                col = S.PLAYER_COLORS[g.player]
                surf = pygame.Surface((S.PLAYER_W, S.PLAYER_H), pygame.SRCALPHA)
                surf.fill((*col, a))
                canvas.blit(surf, (int(tx - 1), S.LEVEL_TOP + int(ty)))
            # body
            if g.finished and (int(g.flicker) // 12) % 2 == 0:
                continue
            frame = self._frame_for_anim(g.anim, g.anim_time)
            spr = self.a.chars.get(self._char_key(g.player, True, g.anim, frame, g.facing))
            if spr:
                canvas.blit(spr, (int(g.x - 2), S.LEVEL_TOP + int(g.y)))

    # ---------------------------------------------------------------- lights
    def apply_lighting(self, canvas, level, t):
        # dark ambient overlay (cached surface)
        canvas.blit(self._dark_overlay, (0, 0))

        # additive light sources
        lights = []
        for p in level.players:
            lights.append((p.x + p.w / 2, S.LEVEL_TOP + p.y + p.h / 2,
                           S.PLAYER_COLORS[p.index], 80))
        for g in level.ghosts:
            lights.append((g.x + g.w / 2, S.LEVEL_TOP + g.y + g.h / 2,
                           S.PLAYER_COLORS[g.player], 40))
        for obj in level.objects:
            if obj.kind == "plate":
                lights.append((obj.x + obj.w / 2, S.LEVEL_TOP + obj.y, obj.color,
                               60 if obj.pressed else 30))
            elif obj.kind == "lever":
                lights.append((obj.x + obj.w / 2, S.LEVEL_TOP + obj.y + 4, obj.color,
                               50 if obj.on else 30))
            elif obj.kind == "door":
                lights.append((obj.x + obj.w / 2, S.LEVEL_TOP + obj.y + obj.h / 2,
                               S.GREEN if obj.open else obj.color, 60 if obj.open else 30))
            elif obj.kind == "platform":
                lights.append((obj.x + obj.w / 2, S.LEVEL_TOP + obj.y + 8, S.CYAN, 40))
            elif obj.kind == "laser" and obj.active:
                lights.append((obj.x + obj.w / 2, S.LEVEL_TOP + obj.y + obj.h / 2, S.RED, 50))
            elif obj.kind == "checkpoint":
                lights.append((obj.x + 8, S.LEVEL_TOP + obj.y + 8, S.GREEN, 50))
            elif obj.kind == "exit":
                lights.append((obj.x + obj.w / 2, S.LEVEL_TOP + obj.y + obj.h / 2, S.GREEN, 70))

        # static lamps from decor
        for ty in range(S.LEVEL_H_TILES):
            for tx in range(S.LEVEL_W_TILES):
                if level.decor[ty][tx] == "v":
                    lights.append((tx * S.TILE + 8, S.LEVEL_TOP + ty * S.TILE + 8, (160, 190, 255), 30))

        # red glow over hazards (kill blocks)
        for r in level.hazard_rects:
            lights.append((r.x + r.w / 2, S.LEVEL_TOP + r.y + r.h / 2, S.RED, 40))

        for (x, y, col, size) in lights:
            if size <= 45:
                sz = 40
            elif size <= 100:
                sz = 80
            else:
                sz = 160
            spr = self.a.lights.get((self._light_name(col), sz))
            if spr is None:
                spr = self.a.lights.get(("white", sz))
            if spr:
                canvas.blit(spr, (int(x - sz / 2), int(y - sz / 2)), special_flags=pygame.BLEND_RGB_ADD)

    def _light_name(self, col):
        named = {
            "white": (235, 240, 250), "cyan": S.CYAN, "magenta": S.MAGENTA,
            "amber": S.AMBER, "green": S.GREEN, "red": S.RED, "blue": (80, 130, 255),
        }
        best = "white"
        best_d = 1e18
        for name, c in named.items():
            d = (c[0] - col[0]) ** 2 + (c[1] - col[1]) ** 2 + (c[2] - col[2]) ** 2
            if d < best_d:
                best_d = d
                best = name
        return best

    # ------------------------------------------------------------------ post
    def apply_post(self, canvas, t, rewind_t, scanline_boost):
        # vignette
        canvas.blit(self.a.vignette, (0, 0))
        # scanlines
        canvas.blit(self.a.scanlines, (0, 0))
        if scanline_boost > 0:
            self._scan_boost.set_alpha(int(255 * scanline_boost))
            canvas.blit(self._scan_boost, (0, 0))
        # rewind glitch
        if rewind_t > 0:
            fxmod.rewind_fx(canvas, rewind_t)

    # ------------------------------------------------------------- particles
    def draw_particles(self, canvas, fx):
        fx.particles.draw(canvas)
