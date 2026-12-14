"""The loop + ghost model.

This is the heart of TIMEBOUND.  We never "scrub the world back" — instead we
record each player's *positions* and *interact events* during a loop, then turn
those recordings into ghosts that replay them as extra bodies.

Recording positions (rather than raw inputs) is what guarantees ghosts can
never desync: a ghost is not re-simulating physics, it is simply copying the
exact state its player had on the corresponding tick.
"""

from game import settings as S


class Recorder:
    """Stores one frame of data per sim tick for a single player.

    ``frames[t]`` holds ``(x, y, facing, anim)`` for the player at the end of
    tick ``t``.  ``events[t]`` holds the list of object ids the player
    interacted with on tick ``t``.
    """

    def __init__(self):
        self.frames = []
        self.events = {}

    def reset(self):
        # rebind (not mutate) so any Ghost holding old references stays intact
        self.frames = []
        self.events = {}

    def record(self, x, y, facing, anim):
        self.frames.append((x, y, facing, anim))

    def add_event(self, tick, obj_id):
        self.events.setdefault(tick, []).append(obj_id)


class Snapshot:
    """A full capture of mutable world state taken at the start of a loop.

    Rewinding restores this snapshot so every object (door, platform, crate,
    lever...) returns to the exact state it had when the loop began.  Player
    energy is deliberately *not* part of the snapshot: spending energy on a
    rewind is permanent until a checkpoint refills it.
    """

    def __init__(self, level):
        self.data = level.capture_state()

    def restore(self, level):
        level.restore_state(self.data)


class Ghost:
    """Replays a :class:`Recorder`'s data as a non-lethal echo body.

    A ghost is:
      * solid enough to stand on (one-way platform from above),
      * able to trigger pressure plates (by occupying them),
      * able to replay interact events (toggling levers/buttons) at the exact
        ticks the original player did,
      * never lethal and never counted by the exit portal.

    When its recording is exhausted it freezes in place, flickers, and keeps
    holding whatever plate it stands on until the next loop begins (at which
    point every ghost restarts its replay from tick 0 so all echoes line up
    with the new loop's timeline).

    ``frames`` and ``events`` are captured by reference at construction time;
    the owning :class:`Recorder` later rebinds its own lists on reset, so a
    ghost's copy of a finished loop is never mutated underneath it.
    """

    def __init__(self, player_index, frames, events):
        self.player = player_index
        self.frames = frames
        self.events = events
        self.index = 0
        self.finished = False
        self.flicker = 0.0
        self.w = S.PLAYER_W
        self.h = S.PLAYER_H
        self.x = 0.0
        self.y = 0.0
        self.facing = 1
        self.anim = "idle"
        self.anim_time = 0.0
        self.trail = []
        self.trail_timer = 0
        if self.frames:
            self.x, self.y, self.facing, self.anim = self.frames[0]

    def restart(self):
        """Rewind this ghost's playback to the start of its recording."""
        self.index = 0
        self.finished = False
        self.flicker = 0.0
        self.trail = []
        self.trail_timer = 0
        if self.frames:
            self.x, self.y, self.facing, self.anim = self.frames[0]

    def update(self, level):
        """Advance playback by one tick and fire any queued interact events."""
        self.anim_time += 1
        self.trail_timer += 1
        if self.trail_timer % 3 == 0:
            self.trail.append((self.x, self.y))
            if len(self.trail) > 8:
                self.trail.pop(0)
        if self.finished:
            self.flicker += 1
            return
        if self.index < len(self.frames):
            self.x, self.y, self.facing, self.anim = self.frames[self.index]
            for oid in self.events.get(self.index, ()):
                level.activate_by_ghost(oid)
            self.index += 1
            if self.index >= len(self.frames):
                self.finished = True
        else:
            self.finished = True

    def bounds(self):
        return (self.x, self.y, self.w, self.h)
