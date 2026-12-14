"""Particles, screen shake, flash and the rewind glitch effect.

Everything here is purely cosmetic: it reads simulation state but never writes
back to it, so the puzzle logic stays deterministic.
"""

import math
import random

import pygame

from game import settings as S


# ---------------------------------------------------------------------------
# particle system (fixed pool, no per-frame allocation)
# ---------------------------------------------------------------------------
class Particles:
    def __init__(self, size=700):
        self.pool = []
        for _ in range(size):
            self.pool.append([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (255, 255, 255), 1.0, 0.0, False])
        # [x, y, vx, vy, life, max_life, color, size, grav, active]

    def spawn(self, x, y, vx, vy, life, color, size=1.0, grav=0.0):
        for p in self.pool:
            if not p[9]:
                p[0] = x
                p[1] = y
                p[2] = vx
                p[3] = vy
                p[4] = life
                p[5] = life
                p[6] = color
                p[7] = size
                p[8] = grav
                p[9] = True
                return
        # pool exhausted: overwrite the oldest
        self.pool[0][0] = x
        self.pool[0][1] = y
        self.pool[0][2] = vx
        self.pool[0][3] = vy
        self.pool[0][4] = life
        self.pool[0][5] = life
        self.pool[0][6] = color
        self.pool[0][7] = size
        self.pool[0][8] = grav
        self.pool[0][9] = True

    def update(self, dt):
        k = dt * 60.0
        for p in self.pool:
            if not p[9]:
                continue
            p[0] += p[2] * k
            p[1] += p[3] * k
            p[3] += p[8] * k
            p[4] -= k
            if p[4] <= 0:
                p[9] = False

    def draw(self, surf):
        for p in self.pool:
            if not p[9]:
                continue
            f = max(0.0, min(1.0, p[4] / p[5]))
            c = p[6]
            col = (int(c[0] * f), int(c[1] * f), int(c[2] * f))
            s = max(1, int(p[7]))
            pygame.draw.rect(surf, col, (int(p[0]), int(p[1]), s, s))

    def dust(self, x, y, n, color):
        for _ in range(n):
            self.spawn(x + random.uniform(-4, 4), y + random.uniform(-2, 2),
                       random.uniform(-0.6, 0.6), random.uniform(-1.2, -0.3),
                       random.uniform(10, 20), color, random.uniform(1, 2), 0.05)

    def sparks(self, x, y, n, color):
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(1.0, 3.5)
            self.spawn(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                       random.uniform(8, 18), color, 1.5, 0.12)

    def motes(self, x, y, n, color):
        for _ in range(n):
            self.spawn(x + random.uniform(-6, 6), y + random.uniform(-6, 6),
                       random.uniform(-0.3, 0.3), random.uniform(-0.9, -0.2),
                       random.uniform(20, 40), color, random.uniform(1, 2), -0.01)

    def steam(self, x, y, n):
        for _ in range(n):
            self.spawn(x + random.uniform(-4, 4), y + random.uniform(-4, 0),
                       random.uniform(-0.3, 0.3), random.uniform(-0.8, -0.2),
                       random.uniform(25, 50), (190, 200, 215), 2, -0.02)

    def ghost_burst(self, x, y, color):
        for _ in range(14):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(0.6, 2.2)
            self.spawn(x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                       random.uniform(16, 30), color, 2, 0.0)
        for _ in range(6):
            self.spawn(x + random.uniform(-5, 5), y + random.uniform(-8, 8),
                       random.uniform(-0.2, 0.2), random.uniform(-0.5, -0.1),
                       random.uniform(20, 35), (255, 255, 255), 1.5, 0.0)


# ---------------------------------------------------------------------------
# screen shake + flash
# ---------------------------------------------------------------------------
class CameraFX:
    def __init__(self):
        self.shake_mag = 0.0
        self.flash_alpha = 0.0

    def shake(self, mag):
        self.shake_mag = min(8.0, max(self.shake_mag, mag))

    def flash(self, strength):
        self.flash_alpha = max(0.0, min(1.0, max(self.flash_alpha, strength)))

    def update(self, dt):
        k = dt * 60.0
        self.shake_mag = max(0.0, self.shake_mag - 0.5 * k)
        self.flash_alpha = max(0.0, self.flash_alpha - 0.14 * k)

    def offset(self):
        if self.shake_mag <= 0.01:
            return (0, 0)
        return (int(random.uniform(-1, 1) * self.shake_mag),
                int(random.uniform(-1, 1) * self.shake_mag))


class FX:
    """Facade over particles + camera fx used by the simulation side-effects."""

    def __init__(self):
        self.particles = Particles()
        self.camera = CameraFX()

    def update(self, dt):
        self.particles.update(dt)
        self.camera.update(dt)

    # passthroughs ---------------------------------------------------------
    def dust(self, *a):
        self.particles.dust(*a)

    def sparks(self, *a):
        self.particles.sparks(*a)

    def motes(self, *a):
        self.particles.motes(*a)

    def steam(self, *a):
        self.particles.steam(*a)

    def ghost_burst(self, *a):
        self.particles.ghost_burst(*a)

    def shake(self, mag):
        self.camera.shake(mag)

    def flash(self, strength):
        self.camera.flash(strength)


# ---------------------------------------------------------------------------
# rewind glitch effect (operates on the 480x270 canvas)
# ---------------------------------------------------------------------------
_r_mask = None
_g_mask = None
_b_mask = None


def _ensure_masks():
    global _r_mask, _g_mask, _b_mask
    if _r_mask is None:
        w, h = S.CANVAS_W, S.CANVAS_H
        _r_mask = pygame.Surface((w, h))
        _g_mask = pygame.Surface((w, h))
        _b_mask = pygame.Surface((w, h))


def _rgb_split(canvas, amount):
    """Split the canvas into R/G/B channels and recombine with x offsets."""
    _ensure_masks()
    w, h = S.CANVAS_W, S.CANVAS_H
    _r_mask.fill((255, 0, 0))
    _r_mask.blit(canvas, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    _g_mask.fill((0, 255, 0))
    _g_mask.blit(canvas, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    _b_mask.fill((0, 0, 255))
    _b_mask.blit(canvas, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    canvas.fill((0, 0, 0))
    dx = int(amount)
    canvas.blit(_r_mask, (-dx, 0), special_flags=pygame.BLEND_RGB_ADD)
    canvas.blit(_g_mask, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    canvas.blit(_b_mask, (dx, 0), special_flags=pygame.BLEND_RGB_ADD)


def _glitch(canvas, amount):
    w, h = S.CANVAS_W, S.CANVAS_H
    n = int(3 + amount * 9)
    for _ in range(n):
        y = random.randint(0, h - 5)
        hh = random.randint(2, 10)
        hh = min(hh, h - y)
        off = random.randint(-24, 24)
        band = canvas.subsurface((0, y, w, hh)).copy()
        canvas.blit(band, (off, y))


def rewind_fx(canvas, t):
    """Apply the signature rewind glitch.  ``t`` is progress 0..1."""
    if t <= 0.02:
        return
    intensity = min(1.0, t * 1.4)
    _rgb_split(canvas, 1.0 + intensity * 2.5)
    _glitch(canvas, intensity)
    # blue-cyan tint wash
    tint = pygame.Surface((S.CANVAS_W, S.CANVAS_H), pygame.SRCALPHA)
    tint.fill((36, 150, 255, int(40 + 50 * intensity)))
    canvas.blit(tint, (0, 0))
