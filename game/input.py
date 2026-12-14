"""Keyboard input abstraction.

Tracks raw key state with edge detection (pressed this frame / released this
frame) purely from KEYDOWN/KEYUP events.  This is important for Pygbag (the
web build): ``pygame.key.get_pressed()`` polling is unreliable in the browser,
whereas SDL keyboard *events* are always delivered.  So the held-key state is
derived from events instead of being polled.
"""

import pygame

# --- bindings ----------------------------------------------------------------
P1_LEFT = pygame.K_a
P1_RIGHT = pygame.K_d
P1_JUMP = pygame.K_w
P1_INTERACT = (pygame.K_SPACE, pygame.K_s)

P2_LEFT = pygame.K_LEFT
P2_RIGHT = pygame.K_RIGHT
P2_JUMP = pygame.K_UP
P2_INTERACT = (pygame.K_RCTRL, pygame.K_RETURN)

REWIND = pygame.K_r
PAUSE = pygame.K_ESCAPE
MUTE = pygame.K_m
RESTART = pygame.K_t
CHEAT = pygame.K_PERIOD
PERF = pygame.K_F1
DEBUG = pygame.K_F3
HITBOX = pygame.K_F4
FULLSCREEN = pygame.K_F11

# menu keys
MENU_CONFIRM = (pygame.K_RETURN, pygame.K_SPACE)
MENU_UP = pygame.K_UP
MENU_DOWN = pygame.K_DOWN
MENU_LEFT = pygame.K_LEFT
MENU_RIGHT = pygame.K_RIGHT


class Input:
    """Collects key state each frame.

    ``down`` is the set of keys currently held (event-derived), ``pressed`` are
    the keys that went down this frame and ``released`` the ones that went up.
    """

    def __init__(self):
        self.down = set()
        self.pressed = set()
        self.released = set()
        self.typed = ""

    def update(self, events):
        self.pressed.clear()
        self.released.clear()
        self.typed = ""
        for e in events:
            if e.type == pygame.KEYDOWN:
                if e.key not in self.down:
                    self.pressed.add(e.key)
                self.down.add(e.key)
                ch = getattr(e, "unicode", "")
                if ch and len(ch) == 1 and ord(ch) >= 32:
                    self.typed += ch
            elif e.type == pygame.KEYUP:
                self.down.discard(e.key)
                self.released.add(e.key)

    def clear_edges(self):
        """Consume edge-triggered state after the first fixed-timestep tick."""
        self.pressed.clear()
        self.released.clear()

    def is_down(self, key):
        if isinstance(key, tuple):
            return any(k in self.down for k in key)
        return key in self.down

    def was_pressed(self, key):
        if isinstance(key, tuple):
            return any(k in self.pressed for k in key)
        return key in self.pressed

    # --- player axes --------------------------------------------------------
    def p1_axis(self):
        left = self.is_down(P1_LEFT)
        right = self.is_down(P1_RIGHT)
        return (1 if right else 0) - (1 if left else 0)

    def p2_axis(self):
        left = self.is_down(P2_LEFT)
        right = self.is_down(P2_RIGHT)
        return (1 if right else 0) - (1 if left else 0)

    def p1_jump(self):
        return self.is_down(P1_JUMP)

    def p2_jump(self):
        return self.is_down(P2_JUMP)

    def p1_jump_pressed(self):
        return self.was_pressed(P1_JUMP)

    def p2_jump_pressed(self):
        return self.was_pressed(P2_JUMP)

    def p1_interact(self):
        return self.was_pressed(P1_INTERACT)

    def p2_interact(self):
        return self.was_pressed(P2_INTERACT)

    # --- global actions ------------------------------------------------------
    def rewind(self):
        return self.was_pressed(REWIND)

    def pause(self):
        return self.was_pressed(PAUSE)

    def mute(self):
        return self.was_pressed(MUTE)

    def restart(self):
        return self.was_pressed(RESTART)

    def perf(self):
        return self.was_pressed(PERF)

    def debug(self):
        return self.was_pressed(DEBUG)

    def hitbox(self):
        return self.was_pressed(HITBOX)

    def fullscreen(self):
        return self.was_pressed(FULLSCREEN)

    # --- menu ----------------------------------------------------------------
    def menu_confirm(self):
        return self.was_pressed(MENU_CONFIRM)

    def menu_up(self):
        return self.was_pressed(MENU_UP)

    def menu_down(self):
        return self.was_pressed(MENU_DOWN)

    def menu_left(self):
        return self.was_pressed(MENU_LEFT)

    def menu_right(self):
        return self.was_pressed(MENU_RIGHT)
