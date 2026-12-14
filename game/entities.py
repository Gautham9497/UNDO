"""Entities: players and the interactive puzzle objects.

Simulation classes here never touch the display; they only mutate numeric
state.  Rendering reads this state separately (see render.py).
"""

import math

import pygame

from game import settings as S

# update order so derived objects (doors/lasers/platforms) see fresh plate
# states each tick.
ORDER_PLATE = 0
ORDER_LEVER = 1
ORDER_DOOR = 2
ORDER_LASER = 3
ORDER_PLATFORM = 4
ORDER_CRATE = 5
ORDER_CHECKPOINT = 6
ORDER_EXIT = 7


def rects_overlap(ax, ay, aw, ah, bx, by, bw, bh):
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


class Player:
    """A live, physically-simulated player character."""

    def __init__(self, index, x, y):
        self.index = index
        self.spawn = (float(x), float(y))
        self.x = float(x)
        self.y = float(y)
        self.w = S.PLAYER_W
        self.h = S.PLAYER_H
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.on_ground = False
        self.coyote = 0
        self.jump_buffer = 0
        self.anim = "idle"
        self.anim_time = 0.0
        self.land_timer = 0
        self.interact_timer = 0
        self.respawn_flash = 0
        self.wants_interact = False
        self.is_player = True

    def bounds(self):
        return (self.x, self.y, self.w, self.h)

    def reset(self):
        self.x, self.y = self.spawn
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.coyote = 0
        self.jump_buffer = 0
        self.anim = "idle"
        self.land_timer = 0
        self.interact_timer = 0

    def respawn(self):
        """Return to spawn without a full loop reset (used by hazards)."""
        self.x, self.y = self.spawn
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.respawn_flash = 14

    def physics(self, level, axis, jump_pressed, jump_held):
        accel = S.MOVE_ACCEL if self.on_ground else S.AIR_ACCEL
        if axis != 0:
            self.vx += axis * accel
            self.facing = axis
        else:
            self.vx *= S.FRICTION
            if abs(self.vx) < 0.05:
                self.vx = 0.0
        self.vx = max(-S.MOVE_MAX, min(S.MOVE_MAX, self.vx))

        # jump buffering + coyote time
        if jump_pressed:
            self.jump_buffer = S.JUMP_BUFFER_TICKS
        elif self.jump_buffer > 0:
            self.jump_buffer -= 1

        if self.on_ground:
            self.coyote = S.COYOTE_TICKS
        elif self.coyote > 0:
            self.coyote -= 1

        self.vy = min(S.MAX_FALL, self.vy + S.GRAVITY)

        # variable jump height
        if not jump_held and self.vy < S.JUMP_CUT:
            self.vy = S.JUMP_CUT

        if self.jump_buffer > 0 and self.coyote > 0:
            self.vy = S.JUMP_VEL
            self.jump_buffer = 0
            self.coyote = 0
            self.on_ground = False
            level.on_jump(self)

        grounded_before = self.on_ground
        self.x, self.y = level.move_body(self)
        if self.on_ground and not grounded_before:
            level.on_land(self)

        if self.interact_timer > 0:
            self.interact_timer -= 1
        if self.respawn_flash > 0:
            self.respawn_flash -= 1
        self.update_anim(axis)

    def update_anim(self, axis):
        self.anim_time += 1
        if self.interact_timer > 0:
            self.anim = "interact"
        elif not self.on_ground:
            self.anim = "jump" if self.vy < 0 else "fall"
        elif axis != 0:
            self.anim = "run"
        else:
            self.anim = "idle"


class Entity:
    """Base class for puzzle objects."""

    kind = "entity"

    def __init__(self, obj_id, x, y, w, h):
        self.id = obj_id
        self.x = float(x)
        self.y = float(y)
        self.w = w
        self.h = h
        self.color = S.AMBER
        self.update_order = 99

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def bounds(self):
        return (self.x, self.y, self.w, self.h)

    def get_state(self):
        return {}

    def set_state(self, state):
        pass


class PressurePlate(Entity):
    """Active while any player, ghost or crate stands on it."""

    kind = "plate"

    def __init__(self, obj_id, x, y, w, h):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_PLATE
        self.pressed = False
        self.press_anim = 0.0

    def update(self, level):
        self.pressed = False
        for body in level.overlap_bodies(self.x, self.y, self.w, self.h):
            self.pressed = True
            break
        target = 1.0 if self.pressed else 0.0
        self.press_anim += (target - self.press_anim) * 0.35

    def get_state(self):
        return {"press_anim": self.press_anim}

    def set_state(self, state):
        self.press_anim = state.get("press_anim", 0.0)


class Lever(Entity):
    """A latched toggle.  Interact flips it on/off."""

    kind = "lever"

    def __init__(self, obj_id, x, y, w, h):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_LEVER
        self.on = False
        self.anim = 0.0

    def activate(self, level, by_ghost=False):
        self.on = not self.on
        level.on_lever_toggle(self, by_ghost)

    def update(self, level):
        target = 1.0 if self.on else 0.0
        self.anim += (target - self.anim) * 0.3

    def get_state(self):
        return {"on": self.on}

    def set_state(self, state):
        self.on = bool(state.get("on", False))
        self.anim = 1.0 if self.on else 0.0


class Door(Entity):
    """Blocks the path.  Opens while its links are satisfied.

    modes:
      "held"   - open while every linked plate/lever is active
      "latched"- open while every linked lever is on
      "timed"  - open for ``duration`` ticks after its links become active
    """

    kind = "door"

    def __init__(self, obj_id, x, y, w, h, mode="held", links=(), duration=180):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_DOOR
        self.mode = mode
        self.links = list(links)
        self.duration = duration
        self.timer = 0
        self.open = False
        self.anim = 0.0
        self.color = S.AMBER
        self._was_active = False
        self._prev_open = False

    def condition_active(self, level):
        return all(level.object_active(lid) for lid in self.links)

    def update(self, level):
        if self.mode == "held" or self.mode == "latched":
            self.open = self.condition_active(level)
        elif self.mode == "timed":
            active = self.condition_active(level)
            if active and not self._was_active:
                self.timer = self.duration
                level.on_door_trigger(self)
            self._was_active = active
            self.timer = max(0, self.timer - 1)
            self.open = self.timer > 0
        if self.open != self._prev_open:
            if self.open:
                level.on_door_open(self)
            else:
                level.on_door_close(self)
            self._prev_open = self.open
        target = 1.0 if self.open else 0.0
        self.anim += (target - self.anim) * (0.22 if self.open else 0.16)

    def is_solid(self):
        return self.anim < 0.85

    def get_state(self):
        return {"timer": self.timer, "open": self.open, "anim": self.anim,
                "was_active": self._was_active}

    def set_state(self, state):
        self.timer = state.get("timer", 0)
        self.open = state.get("open", False)
        self.anim = state.get("anim", 0.0)
        self._was_active = state.get("was_active", False)
        self._prev_open = self.open


class MovingPlatform(Entity):
    """Loops along a horizontal tick-based path, optionally gated by a link.

    Position is a pure function of ``phase`` (the number of ticks the gate has
    been active), so the platform is deterministic across loops.
    """

    kind = "platform"

    def __init__(self, obj_id, x, y, w, h, x1, x2, speed=1.2, gate=None):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_PLATFORM
        self.x1 = float(x1)
        self.x2 = float(x2)
        self.speed = speed
        self.gate = gate
        self.phase = 0.0
        self.direction = 1
        self.range = abs(self.x2 - self.x1)
        self.color = S.CYAN
        self.dx = 0.0  # delta applied this tick (for carrying riders)

    def is_active(self, level):
        return level.object_active(self.gate) if self.gate else True

    def apply_phase(self):
        period = 2 * self.range
        p = self.phase % period if period > 0 else 0.0
        if p <= self.range:
            self.x = self.x1 + p
            self.direction = 1
        else:
            self.x = self.x2 - (p - self.range)
            self.direction = -1

    def reverse(self, amount):
        self.phase = max(0.0, self.phase - amount)
        self.apply_phase()

    def update(self, level):
        old_x = self.x
        if self.is_active(level):
            self.phase += self.speed
        self.apply_phase()
        self.dx = self.x - old_x

    def get_state(self):
        return {"phase": self.phase}

    def set_state(self, state):
        self.phase = state.get("phase", 0.0)
        self.apply_phase()


class Crate(Entity):
    """A pushable solid box (optional; part of snapshot/rewind state)."""

    kind = "crate"

    def __init__(self, obj_id, x, y, w, h):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_CRATE
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False

    def update(self, level):
        self.vy = min(S.MAX_FALL, self.vy + S.GRAVITY)
        self.x, self.y = level.move_body(self)

    def get_state(self):
        return {"x": self.x, "y": self.y, "vx": self.vx, "vy": self.vy}

    def set_state(self, state):
        self.x = state.get("x", self.x)
        self.y = state.get("y", self.y)
        self.vx = state.get("vx", 0.0)
        self.vy = state.get("vy", 0.0)


class Laser(Entity):
    """A force-field barrier that blocks until its gate is active."""

    kind = "laser"

    def __init__(self, obj_id, x, y, w, h, gate=None):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_LASER
        self.gate = gate
        self.active = True
        self.color = S.RED

    def update(self, level):
        self.active = not level.object_active(self.gate) if self.gate else True

    def is_solid(self):
        return self.active


class Checkpoint(Entity):
    """Refills energy when two distinct bodies (players or ghosts) touch it."""

    kind = "checkpoint"

    def __init__(self, obj_id, x, y, w, h):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_CHECKPOINT
        self.touched = set()
        self.glow = 0.0

    def update(self, level):
        bodies = level.overlap_bodies(self.x, self.y, self.w, self.h)
        for body in bodies:
            self.touched.add(id(body))
        if len(self.touched) >= 2:
            level.on_checkpoint(self)
            self.touched.clear()
            self.glow = 1.0
        self.glow = max(0.0, self.glow - 0.04)

    def get_state(self):
        return {"touched": list(self.touched)}

    def set_state(self, state):
        self.touched = set()


class ExitPortal(Entity):
    """Completes the level when both live players stand inside it."""

    kind = "exit"

    def __init__(self, obj_id, x, y, w, h):
        super().__init__(obj_id, x, y, w, h)
        self.update_order = ORDER_EXIT
        self.charge = 0.0
        self.color = S.GREEN

    def update(self, level):
        p0 = level.players[0]
        p1 = level.players[1]
        a = rects_overlap(p0.x, p0.y, p0.w, p0.h, self.x, self.y, self.w, self.h)
        b = rects_overlap(p1.x, p1.y, p1.w, p1.h, self.x, self.y, self.w, self.h)
        target = 1.0 if (a and b) else 0.0
        self.charge += (target - self.charge) * 0.2
        if a and b:
            level.on_exit(self)
