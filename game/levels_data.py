"""Level definitions as ASCII tile maps plus object config.

Tile legend
-----------
    #   solid metal wall / floor (auto-tiled)
    |   solid pipe
    .   empty space
    ^   sparking floor (hazard, solid — zaps on touch)
    ~   acid pool (hazard, non-solid — falling in zaps)
    v   vent grate (decor, non-solid)
    g   glass window (decor, non-solid)
    1   Player 1 spawn
    2   Player 2 spawn

Interactive objects (plates, doors, levers, platforms, lasers, checkpoints and
the exit portal) are declared in the ``objects`` list with tile coordinates.
``tx, ty`` locate an object; floor-standing objects are bottom-aligned to the
tile row (``foot = (ty+1)*16``) so placing one at ``ty=14`` sits it on the
floor.  Links reference object ids; each door + its links share a colour so the
glowing wires are readable.
"""


def _row(cells=None):
    """Build one interior row: '#' walls on both ends, 28 columns in between."""
    cells = cells or {}
    s = ["#"] + ["."] * 28 + ["#"]
    for col, ch in cells.items():
        s[col] = ch
    return "".join(s)


def _solid():
    return "#" * 30


# ===========================================================================
# LEVEL 1 — "The Beginning"  (Easy)
#
# Teaches movement, jump, a latched lever -> door, and the core rewind->ghost
# trick: one player holds a pressure plate, the other walks through the door,
# then REWIND turns the plate-holder into a ghost that keeps holding the plate
# so both players can reach the exit.
#
# INTENDED SOLUTION:
#   1. Either player walks to lever0 and interacts -> door0 (latched) opens.
#   2. Both walk through door0.  P2 stands on plate0 -> door1 (held) opens.
#   3. P1 walks through door1 toward the exit, then presses R.
#   4. After rewind: P1's ghost re-toggles lever0 (re-opening door0) and P2's
#      ghost stands on plate0 (holding door1 open).  Both live players walk
#      through both doors and step into the exit portal together.
# ===========================================================================
LEVEL1 = {
    "name": "The Beginning",
    "chapter": 1,
    "hint": "Hold the plate, then press R - your echo holds it for you.",
    "accent": (30, 60, 110),
    "map": [
        _solid(),
        _row({6: "g", 12: "g", 20: "g"}),
        _row({}),
        _row({4: "v", 24: "v"}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({3: "1", 6: "2"}),
        _solid(),
    ],
    "objects": [
        {"type": "lever", "id": "lever0", "tx": 9, "ty": 14},
        {"type": "door", "id": "door0", "tx": 16, "ty": 14, "th": 6,
         "mode": "latched", "links": ["lever0"]},
        {"type": "plate", "id": "plate0", "tx": 20, "ty": 14},
        {"type": "door", "id": "door1", "tx": 23, "ty": 14, "th": 6,
         "mode": "held", "links": ["plate0"]},
        {"type": "exit", "id": "exit", "tx": 28, "ty": 14},
    ],
    "tutorials": [
        (40, 116, "A/D  or  <-/->  move", (200, 210, 230)),
        (40, 132, "W  or  Up  jump", (200, 210, 230)),
        (128, 86, "SPACE / Ctrl: interact", (255, 179, 71)),
        (296, 96, "stand on the plate", (200, 210, 230)),
        (392, 70, "R: rewind -> your echo", (77, 225, 255)),
    ],
}

# ===========================================================================
# LEVEL 2 — "Broken Time"  (Medium)
#
# Two plates far apart must be held at the same time to open door1.  Add a
# lever-triggered timed door (door0) and an acid gap that must be jumped, plus
# a checkpoint that refills energy when both players touch it.
#
# INTENDED SOLUTION:
#   1. Toggle lever0 -> door0 (timed, 4s) opens; run through it before it shuts.
#   2. P1 stands on plate0 (left of the acid gap); P2 jumps the gap and stands
#      on plate1 (right).  Both plates held -> door1 (held) opens.
#   3. Press R.  Now P1's ghost holds plate0 and P2's ghost holds plate1, so
#      door1 stays open.  Both live players jump the gap, walk through door1
#      and step into the exit.
# ===========================================================================
LEVEL2 = {
    "name": "Broken Time",
    "chapter": 1,
    "hint": "Two plates at once - a ghost can stand in for you.",
    "accent": (60, 40, 110),
    "map": [
        _solid(),
        _row({8: "g", 16: "g", 24: "g"}),
        _row({}),
        _row({6: "v", 22: "v"}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({2: "1", 5: "2"}),
        "#" * 19 + "~~" + "#" * 9,
    ],
    "objects": [
        {"type": "lever", "id": "lever0", "tx": 8, "ty": 14},
        {"type": "checkpoint", "id": "cp0", "tx": 11, "ty": 14},
        {"type": "door", "id": "door0", "tx": 13, "ty": 14, "th": 6,
         "mode": "timed", "links": ["lever0"], "duration": 240},
        {"type": "plate", "id": "plate0", "tx": 17, "ty": 14},
        {"type": "plate", "id": "plate1", "tx": 22, "ty": 14},
        {"type": "door", "id": "door1", "tx": 25, "ty": 14, "th": 6,
         "mode": "held", "links": ["plate0", "plate1"]},
        {"type": "exit", "id": "exit", "tx": 28, "ty": 14},
    ],
    "tutorials": [
        (60, 96, "lever -> timed door", (255, 179, 71)),
        (280, 96, "both plates at once", (200, 210, 230)),
        (400, 80, "R: let a ghost hold one", (255, 92, 200)),
    ],
}

# ===========================================================================
# LEVEL 3 — "Paradox"  (Hard, FINALE)
#
# Combines two ghosts, a moving platform that only runs while a plate is held,
# and a timed door.  The exit still needs both live players.
#
# INTENDED SOLUTION:
#   1. P1 stands on plate0 -> this powers platform0 (it only moves while the
#      plate is held).  P2 rides platform0 across the acid gap to the right.
#   2. P2 steps onto plate1 -> door0 (timed, 4s) opens; P2 walks through it
#      toward the exit, then presses R.
#   3. After rewind: P1's ghost holds plate0 (platform keeps running) and P2's
#      ghost rides across, steps on plate1 (re-triggering door0), then walks on.
#      Both live players ride the platform across, pass the checkpoint, walk
#      through the open door0 and step into the exit together.
# ===========================================================================
LEVEL3 = {
    "name": "Paradox",
    "chapter": 1,
    "hint": "Power the platform, ride it - let your echoes run the circuit.",
    "accent": (110, 40, 60),
    "map": [
        _solid(),
        _row({4: "g", 10: "g", 18: "g", 24: "g"}),
        _row({}),
        _row({6: "v", 20: "v"}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({3: "1", 6: "2"}),
        "#" * 13 + "~~~" + "#" * 14,
    ],
    "objects": [
        {"type": "plate", "id": "plate0", "tx": 9, "ty": 14},
        {"type": "platform", "id": "platform0", "tx": 12, "ty": 15,
         "x1": 192, "x2": 256, "speed": 1.0, "gate": "plate0"},
        {"type": "plate", "id": "plate1", "tx": 18, "ty": 14},
        {"type": "checkpoint", "id": "cp0", "tx": 20, "ty": 14},
        {"type": "door", "id": "door0", "tx": 23, "ty": 14, "th": 6,
         "mode": "timed", "links": ["plate1"], "duration": 240},
        {"type": "exit", "id": "exit", "tx": 27, "ty": 14},
    ],
    "tutorials": [
        (150, 96, "hold plate -> power", (77, 225, 255)),
        (300, 96, "step on plate -> door", (255, 179, 71)),
        (400, 70, "R: echoes run the circuit", (109, 255, 154)),
    ],
}

LEVELS = [LEVEL1, LEVEL2, LEVEL3]

# ===========================================================================
# CHAPTER 2 — harder puzzles that demand multiple rewinds (and multiple echoes)
# ===========================================================================

# ===========================================================================
# LEVEL 4 — "The Long Hall"  (Chapter 2, Medium-Hard)
#
# Three sequential gates in a single corridor: a laser (held open by plate0),
# then two held doors (plate1 -> door0, plate2 -> door1).  With only two
# players you can never hold all three gates at once, so you rewind TWICE to
# stack up four echoes.
#
# INTENDED SOLUTION:
#   1. P1 holds plate0 (laser off); P2 walks through and holds plate1 (door0
#      opens).  Press R.
#   2. Now two echoes hold plate0 and plate1.  Live players walk to plate2:
#      P1 holds it (door1 opens), P2 walks toward the exit.  Press R again.
#   3. Four echoes hold plate0, plate1 and plate2.  Both live players stroll
#      through the laser and both doors into the exit.
# ===========================================================================
LEVEL4 = {
    "name": "The Long Hall",
    "chapter": 2,
    "hint": "Three gates, two players. Rewind twice - three echoes hold them.",
    "accent": (36, 84, 96),
    "map": [
        _solid(),
        _row({4: "g", 12: "g", 20: "g", 26: "g"}),
        _row({}),
        _row({6: "v", 18: "v"}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({2: "1", 5: "2"}),
        _solid(),
    ],
    "objects": [
        {"type": "plate", "id": "p0", "tx": 6, "ty": 14},
        {"type": "laser_v", "id": "laser0", "tx": 9, "ty": 14, "gate": "p0"},
        {"type": "plate", "id": "p1", "tx": 13, "ty": 14},
        {"type": "door", "id": "door0", "tx": 16, "ty": 14, "th": 6,
         "mode": "held", "links": ["p1"]},
        {"type": "plate", "id": "p2", "tx": 20, "ty": 14},
        {"type": "door", "id": "door1", "tx": 23, "ty": 14, "th": 6,
         "mode": "held", "links": ["p2"]},
        {"type": "exit", "id": "exit", "tx": 27, "ty": 14},
    ],
    "tutorials": [
        (96, 100, "hold plate -> laser off", (77, 225, 255)),
        (224, 90, "three gates, two players", (200, 210, 230)),
        (400, 70, "R x2", (255, 92, 200)),
    ],
}

# ===========================================================================
# LEVEL 5 — "Split Second"  (Chapter 2, Hard)
#
# A laser gate, a moving platform that only runs while plate1 is held, and a
# timed door that stays open a mere 3 seconds.  The platform crosses a wide
# acid pit too far to jump, so echoes must power the ride while you sprint
# through the timed door.
#
# INTENDED SOLUTION:
#   1. P1 holds plate0 (laser off); P2 walks through and holds plate1 (the
#      platform starts).  Press R.
#   2. Echoes hold plate0 and plate1.  Both live players ride the platform
#      across; P1 steps on plate2 (timed door opens), P2 runs through.  Press R.
#   3. Echoes hold plate0, plate1 and plate2.  Both live players ride across
#      and race through the open timed door into the exit.
# ===========================================================================
LEVEL5 = {
    "name": "Split Second",
    "chapter": 2,
    "hint": "Power the ride, beat the clock. Rewind twice to keep it all held.",
    "accent": (96, 60, 30),
    "map": [
        _solid(),
        _row({4: "g", 12: "g", 22: "g", 26: "g"}),
        _row({}),
        _row({6: "v", 24: "v"}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({2: "1", 5: "2"}),
        "#" * 13 + "~" * 7 + "#" * 10,
    ],
    "objects": [
        {"type": "plate", "id": "p0", "tx": 4, "ty": 14},
        {"type": "laser_v", "id": "laser0", "tx": 7, "ty": 14, "gate": "p0"},
        {"type": "plate", "id": "p1", "tx": 10, "ty": 14},
        {"type": "platform", "id": "platform0", "tx": 12, "ty": 15,
         "x1": 192, "x2": 320, "speed": 1.0, "gate": "p1"},
        {"type": "plate", "id": "p2", "tx": 22, "ty": 14},
        {"type": "door", "id": "door0", "tx": 25, "ty": 14, "th": 6,
         "mode": "timed", "links": ["p2"], "duration": 180},
        {"type": "exit", "id": "exit", "tx": 27, "ty": 14},
    ],
    "tutorials": [
        (64, 100, "hold plate -> laser off", (200, 210, 230)),
        (220, 90, "plate powers the ride", (77, 225, 255)),
        (352, 70, "timed door - hurry!", (255, 179, 71)),
    ],
}

# ===========================================================================
# LEVEL 6 — "Echoes of Echoes"  (Chapter 2, FINALE)
#
# Everything at once: a laser, a held door, a gated moving platform across a
# huge acid pit, and a timed door.  Four gates need four holders, which means
# two full rewinds to stack four echoes.
#
# INTENDED SOLUTION:
#   1. P1 holds plate0 (laser off); P2 walks through and holds plate3 (door1
#      opens).  Press R.
#   2. Echoes hold plate0 and plate3.  Live P1 holds plate1 (platform runs)
#      while P2 rides across, then P2 steps on plate2 (timed door opens) and
#      walks on.  Press R again.
#   3. Four echoes hold plate0, plate3, plate1 and plate2.  Both live players
#      ride the platform across and run through the open timed door to exit.
# ===========================================================================
LEVEL6 = {
    "name": "Echoes of Echoes",
    "chapter": 2,
    "hint": "Four gates. Four echoes. Rewind twice and let the past do the work.",
    "accent": (90, 30, 66),
    "map": [
        _solid(),
        _row({4: "g", 10: "g", 20: "g", 26: "g"}),
        _row({}),
        _row({6: "v", 24: "v"}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({}),
        _row({2: "1", 5: "2"}),
        "#" * 13 + "~" * 7 + "#" * 10,
    ],
    "objects": [
        {"type": "plate", "id": "p0", "tx": 4, "ty": 14},
        {"type": "laser_v", "id": "laser0", "tx": 6, "ty": 14, "gate": "p0"},
        {"type": "plate", "id": "p3", "tx": 8, "ty": 14},
        {"type": "door", "id": "door1", "tx": 9, "ty": 14, "th": 6,
         "mode": "held", "links": ["p3"]},
        {"type": "plate", "id": "p1", "tx": 11, "ty": 14},
        {"type": "platform", "id": "platform0", "tx": 12, "ty": 15,
         "x1": 192, "x2": 320, "speed": 1.0, "gate": "p1"},
        {"type": "plate", "id": "p2", "tx": 22, "ty": 14},
        {"type": "door", "id": "door0", "tx": 25, "ty": 14, "th": 6,
         "mode": "timed", "links": ["p2"], "duration": 180},
        {"type": "exit", "id": "exit", "tx": 27, "ty": 14},
    ],
    "tutorials": [
        (80, 100, "laser -> door -> platform", (200, 210, 230)),
        (360, 70, "R x2: echoes run it all", (109, 255, 154)),
    ],
}

LEVELS = [LEVEL1, LEVEL2, LEVEL3, LEVEL4, LEVEL5, LEVEL6]
