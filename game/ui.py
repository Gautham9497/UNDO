"""UI: bitmap font cache, HUD and menu screens.

The UI is laid out in a 960x540 "design pixel" space and rendered onto the
native 1920x1080 UI canvas (the 480x270 pixel-art world is integer-scaled 4x
first, so text stays crisp and readable at full HD).  Scaling to the window
happens afterwards in states.py.
"""

import math

import pygame

from game import settings as S

# UI layout space (design pixels) and native scale factor
W = S.UI_DESIGN_W          # 960 design px
H = S.UI_DESIGN_H          # 540 design px
CX = W // 2
K = S.UI_K                 # design px -> native UI px
D2 = S.UI_DESIGN_W // S.CANVAS_W   # world px -> design px (2)


# ---------------------------------------------------------------------------
# scaling draw helpers (all take design-space coordinates)
# ---------------------------------------------------------------------------
def _line(surf, color, x1, y1, x2, y2, width=1):
    pygame.draw.line(surf, color, (int(x1 * K), int(y1 * K)), (int(x2 * K), int(y2 * K)),
                     max(1, int(round(width * K))))


def _rect(surf, color, rect, width=0):
    x, y, w, h = rect
    pygame.draw.rect(surf, color, (int(x * K), int(y * K), int(w * K), int(h * K)),
                     int(round(width * K)) if width else 0)


def _poly(surf, color, pts, width=0):
    sp = [(int(x * K), int(y * K)) for x, y in pts]
    pygame.draw.polygon(surf, color, sp, int(round(width * K)) if width else 0)


# ---------------------------------------------------------------------------
# font
# ---------------------------------------------------------------------------
class Font:
    def __init__(self):
        self._cache = {}

    def _get(self, size):
        if size not in self._cache:
            self._cache[size] = pygame.font.Font(None, size)
        return self._cache[size]

    def render(self, text, size, color):
        return self._get(size).render(text, True, color)

    def text(self, surf, text, x, y, size, color, align="left", alpha=255):
        """Draw text at design coords (x, y) with a design-space font size."""
        px_size = max(8, int(round(size * K)))
        img = self.render(text, px_size, color)
        if alpha < 255:
            img.set_alpha(alpha)
        r = img.get_rect()
        nx, ny = int(round(x * K)), int(round(y * K))
        if align == "center":
            r.midtop = (nx, ny)
        elif align == "right":
            r.topright = (nx, ny)
        elif align == "midcenter":
            r.center = (nx, ny)
        else:
            r.topleft = (nx, ny)
        surf.blit(img, r)
        return r


def _glow_text(font, surf, text, cx, cy, size, color, glow=0.6):
    dim = (int(color[0] * glow), int(color[1] * glow), int(color[2] * glow))
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        font.text(surf, text, cx + ox, cy + oy, size, dim, align="midcenter")
    font.text(surf, text, cx, cy, size, color, align="midcenter")


def _diamond(surf, cx, cy, r, color):
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    _poly(surf, color, pts)


# ---------------------------------------------------------------------------
# HUD
# ---------------------------------------------------------------------------
def draw_hud(canvas, font, game, level, t):
    # --- energy cells (top-left) -------------------------------------------
    for i in range(S.ENERGY_MAX):
        cx = 28 + i * 36
        cy = 34
        charged = i < level.energy
        if charged:
            _diamond(canvas, cx, cy, 12, S.CYAN)
            _diamond(canvas, cx, cy, 4, (230, 250, 255))
        else:
            _poly(canvas, (40, 46, 64),
                  [(cx, cy - 12), (cx + 12, cy), (cx, cy + 12), (cx - 12, cy)], 1)
    font.text(canvas, "ENERGY", 20, 50, S.FONT_SMALL, (150, 160, 185))

    # --- ghost slots (below energy) ----------------------------------------
    for pi in (0, 1):
        col = S.PLAYER_COLORS[pi]
        n = len(level.ghosts_by_player[pi])
        for slot in range(S.GHOST_CAP_PER_PLAYER):
            cx = 28 + slot * 28 + (pi * 160)
            cy = 92
            filled = slot < n
            if filled:
                _diamond(canvas, cx, cy, 10, col)
                _diamond(canvas, cx, cy, 3, (240, 250, 255))
            else:
                _poly(canvas, (40, 46, 64),
                      [(cx, cy - 10), (cx + 10, cy), (cx, cy + 10), (cx - 10, cy)], 1)
    font.text(canvas, "ECHOES", 20, 108, S.FONT_SMALL, (150, 160, 185))

    # --- loop timer bar (top-center) ---------------------------------------
    bar_w = 280
    bar_x = CX - bar_w // 2
    bar_y = 20
    frac = 1.0 - min(1.0, level.tick / S.LOOP_TICKS)
    if level.state == "rewind":
        col = S.CYAN
        frac = level.rewind_progress
    else:
        if frac > 0.5:
            col = S.GREEN
        elif frac > 0.25:
            col = S.AMBER
        else:
            col = S.RED
    _rect(canvas, (30, 36, 54), (bar_x - 2, bar_y - 2, bar_w + 4, 14))
    _rect(canvas, col, (bar_x, bar_y, int(bar_w * frac), 10))
    if level.state == "rewind":
        font.text(canvas, "REWIND", CX, bar_y + 18, S.FONT_SMALL, S.CYAN, align="center")
    else:
        font.text(canvas, "LOOP", CX, bar_y + 18, S.FONT_SMALL, (150, 160, 185), align="center")

    # --- level name ---------------------------------------------------------
    font.text(canvas, level.name.upper(), 28, 136, S.FONT_MED, S.WHITE)

    # --- hint text (bottom) -------------------------------------------------
    if level.hint:
        font.text(canvas, level.hint, CX, H - 30, S.FONT_SMALL,
                  (180, 190, 210), align="center", alpha=220)

    # --- controls reminder --------------------------------------------------
    font.text(canvas, "P1  A/D W SPACE   |   P2  Arrows + R-Ctrl   |   R rewind   |   T restart",
              16, H - 56, S.FONT_SMALL, (120, 130, 150), alpha=190)

    # --- mute indicator -----------------------------------------------------
    if game.muted:
        font.text(canvas, "[M] MUTED", W - 16, 16, S.FONT_SMALL, S.RED, align="right")

    # --- in-world tutorials (world px -> design px) -------------------------
    for (x, y, txt, col) in level.defn.get("tutorials", []):
        font.text(canvas, txt, x * D2, (S.LEVEL_TOP + y) * D2,
                  S.FONT_SMALL, col, alpha=220)


# ---------------------------------------------------------------------------
# menus
# ---------------------------------------------------------------------------
def _menu_panel(canvas, font, title, cx, cy):
    _glow_text(font, canvas, title, cx, cy, S.FONT_TITLE, S.WHITE)
    _line(canvas, S.CYAN, cx - 160, cy + 42, cx + 160, cy + 42, 2)


def draw_title(canvas, font, t, alpha=255):
    # short logo reads best a little larger than the menu titles
    _glow_text(font, canvas, "UNDO", CX, 118, int(S.FONT_TITLE * 1.4), S.CYAN)
    font.text(canvas, "a cooperative time-loop puzzle", CX, 180, S.FONT_MED,
              (200, 210, 230), align="center")
    _line(canvas, S.MAGENTA, CX - 180, 210, CX + 180, 210, 2)

    pulse = int(170 + 70 * math.sin(t * 4))
    font.text(canvas, "PRESS  ENTER  TO  START", CX, 240, S.FONT_MED,
              (pulse, pulse, 255), align="center")
    font.text(canvas, "2 players | one keyboard", CX, 290, S.FONT_SMALL,
              (150, 160, 185), align="center")
    font.text(canvas, "Most games let you undo a mistake.", CX, 322, S.FONT_SMALL,
              S.MAGENTA, align="center")
    font.text(canvas, "Here, you make it on purpose - then let your past self hold the door.",
              CX, 348, S.FONT_SMALL, (200, 210, 230), align="center")
    font.text(canvas, "press  .  to enter a cheat code", CX, H - 26, S.FONT_SMALL,
              (100, 110, 135), align="center")


def draw_level_select(canvas, font, levels, unlocked, selected, t):
    _menu_panel(canvas, font, "SELECT  LEVEL", CX, 70)
    y = 132
    last_chapter = None
    for i, lv in enumerate(levels):
        chapter = lv.get("chapter", 1)
        if chapter != last_chapter:
            last_chapter = chapter
            font.text(canvas, f"CHAPTER {chapter}", CX, y, S.FONT_SMALL, S.AMBER, align="center")
            y += 26
        lock = i > unlocked
        if i == selected:
            _glow_text(font, canvas, ">", 250, y, S.FONT_MED, S.CYAN)
        num = i + 1
        name = lv["name"]
        if lock:
            font.text(canvas, f"{num}.  {name}   [LOCKED]", CX, y, S.FONT_MED,
                      (90, 98, 120), align="center")
        else:
            col = S.WHITE if i == selected else (160, 170, 195)
            _glow_text(font, canvas, f"{num}.  {name}", CX, y, S.FONT_MED, col, glow=0.3)
        y += 34
    font.text(canvas, "UP/DOWN choose   |   ENTER play", CX, H - 50, S.FONT_SMALL,
              (150, 160, 185), align="center")
    font.text(canvas, "press  .  for cheat code", W - 16, H - 24, S.FONT_SMALL,
              (100, 110, 135), align="right")


def draw_pause(canvas, font, selected, t):
    _menu_panel(canvas, font, "PAUSED", CX, 110)
    items = ["Resume", "Restart Level", "Level Select", "Quit to Title"]
    for i, label in enumerate(items):
        y = 230 + i * 56
        col = S.CYAN if i == selected else (160, 170, 195)
        prefix = "> " if i == selected else "  "
        font.text(canvas, prefix + label, CX, y, S.FONT_MED, col, align="center")
    font.text(canvas, "M mute   |   Esc resume", CX, 480, S.FONT_SMALL,
              (150, 160, 185), align="center")


def draw_win(canvas, font, level_name, total_time, total_rewinds, is_final, t):
    _menu_panel(canvas, font, "LEVEL  COMPLETE", CX, 90)
    mins = int(total_time) // 60
    secs = int(total_time) % 60
    font.text(canvas, f"{level_name}", CX, 180, S.FONT_MED, S.WHITE, align="center")
    font.text(canvas, f"total time   {mins:02d}:{secs:02d}", CX, 240, S.FONT_MED,
              S.CYAN, align="center")
    font.text(canvas, f"rewinds used   {total_rewinds}", CX, 290, S.FONT_MED,
              S.MAGENTA, align="center")
    if is_final:
        font.text(canvas, "PRESS  ENTER  FOR  CREDITS", CX, 370, S.FONT_MED,
                  (210, 225, 255), align="center")
    else:
        font.text(canvas, "PRESS  ENTER  TO  CONTINUE", CX, 370, S.FONT_MED,
                  (210, 225, 255), align="center")


def draw_credits(canvas, font, t, scroll):
    cx = CX
    y = H - scroll
    lines = [
        ("UNDO", S.FONT_BIG, S.CYAN),
        ("", S.FONT_SMALL, S.WHITE),
        ("The time machine shuts down.", S.FONT_MED, (200, 210, 230)),
        ("Light floods the ruined lab.", S.FONT_MED, (200, 210, 230)),
        ("Two strangers step out together.", S.FONT_MED, (200, 210, 230)),
        ("", S.FONT_SMALL, S.WHITE),
        ("A game by Burgundies", S.FONT_MED, S.AMBER),
        ("Made for The 12 AM Club", S.FONT_SMALL, (160, 170, 195)),
        ("", S.FONT_SMALL, S.WHITE),
        ("Pygame-CE  |  Pygbag  |  no assets, all code", S.FONT_SMALL, (160, 170, 195)),
        ("", S.FONT_SMALL, S.WHITE),
        ("Thanks for playing.", S.FONT_BIG, S.GREEN),
    ]
    for text, size, col in lines:
        if text == "":
            y += 22
            continue
        font.text(canvas, text, cx, y, size, col, align="center")
        y += size + 14
        if y > H + 60:
            break
    if y < -20:
        font.text(canvas, "ENTER  to  return  to  title", cx, H - 40, S.FONT_SMALL,
                  (210, 225, 255), align="center")


# ---------------------------------------------------------------------------
# cheat-code prompt + feedback message
# ---------------------------------------------------------------------------
def draw_cheat(canvas, font, open_, buffer, msg, msg_t, t):
    if msg_t > 0 and msg:
        col = S.GREEN if msg.startswith("ALL") else S.RED
        _glow_text(font, canvas, msg, CX, 394, S.FONT_MED, col, glow=0.45)
    if not open_:
        return
    x, y, w, h = CX - 240, 412, 480, 72
    panel = pygame.Surface((int(w * K), int(h * K)), pygame.SRCALPHA)
    panel.fill((6, 9, 20, 225))
    canvas.blit(panel, (int(x * K), int(y * K)))
    _rect(canvas, S.CYAN, (x, y, w, h), 1)
    font.text(canvas, "ENTER CHEAT CODE:", x + 16, y + 7, S.FONT_SMALL, S.CYAN)
    cursor = "_" if (int(t * 3) % 2 == 0) else " "
    font.text(canvas, buffer + cursor, x + 16, y + 26, S.FONT_MED, S.WHITE)
    font.text(canvas, "type code, ENTER confirms, Esc cancels", x + w - 14, y + h - 22,
              S.FONT_SMALL, (130, 140, 165), align="right")


# ---------------------------------------------------------------------------
# debug overlay (F3 / F4)
# ---------------------------------------------------------------------------
def draw_debug(canvas, font, game, level, fps):
    if not game.debug:
        return
    font.text(canvas, f"FPS {fps:.0f}  tick {level.tick}/{S.LOOP_TICKS}  state {level.state}",
              16, 160, S.FONT_SMALL, (120, 255, 160))
    font.text(canvas, f"energy {level.energy}  ghosts {len(level.ghosts)}  rewinds {level.rewinds_used}",
              16, 182, S.FONT_SMALL, (120, 255, 160))
    y = 204
    for g in level.ghosts:
        n = len(g.frames)
        font.text(canvas, f"ghost p{g.player} idx {g.index}/{n} {'DONE' if g.finished else ''}",
                  16, y, S.FONT_SMALL, S.PLAYER_COLORS[g.player])
        y += 22
    if game.hitboxes:
        sc = S.UI_W / S.CANVAS_W   # world px -> native UI px
        for p in level.players:
            pygame.draw.rect(canvas, S.PLAYER_COLORS[p.index],
                             (int(p.x * sc), int((S.LEVEL_TOP + p.y) * sc), p.w * sc, p.h * sc), 2)
        for g in level.ghosts:
            pygame.draw.rect(canvas, S.PLAYER_COLORS[g.player],
                             (int(g.x * sc), int((S.LEVEL_TOP + g.y) * sc), g.w * sc, g.h * sc), 2)
        for obj in level.objects:
            pygame.draw.rect(canvas, obj.color,
                             (int(obj.x * sc), int((S.LEVEL_TOP + obj.y) * sc), obj.w * sc, obj.h * sc), 2)
        for r in level.hazard_rects:
            pygame.draw.rect(canvas, S.RED,
                             (int(r.x * sc), int((S.LEVEL_TOP + r.y) * sc), r.w * sc, r.h * sc), 2)
