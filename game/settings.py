"""TIMEBOUND — global constants, palette and tuning.

Everything that is a magic number elsewhere lives here so the game can be
tuned and themed from a single place.
"""

# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------
CANVAS_W = 480        # internal world render resolution (pixel-art layer)
CANVAS_H = 270
UI_SCALE = 4          # world is integer-scaled up to the UI canvas (1920x1080)
UI_W = CANVAS_W * UI_SCALE   # 1920 (native UI / text resolution)
UI_H = CANVAS_H * UI_SCALE   # 1080
# The UI is laid out in 960x540 "design pixels" and rendered at UI_W x UI_H.
UI_DESIGN_W = 960
UI_DESIGN_H = 540
UI_K = UI_W / UI_DESIGN_W    # design -> native UI scale factor
DEFAULT_WIN_W = 1280
DEFAULT_WIN_H = 720
WEB_WIN_W = 1920      # backing-store resolution of the browser canvas
WEB_WIN_H = 1080
FPS = 60
FIXED_DT = 1.0 / FPS

# ---------------------------------------------------------------------------
# Tile / level geometry
# ---------------------------------------------------------------------------
TILE = 16
LEVEL_W_TILES = 30
LEVEL_H_TILES = 16
LEVEL_W = LEVEL_W_TILES * TILE      # 480
LEVEL_H = LEVEL_H_TILES * TILE      # 256
LEVEL_TOP = (CANVAS_H - LEVEL_H) // 2   # vertical offset of the room (7 px)

# ---------------------------------------------------------------------------
# Physics (units are pixels / fixed-tick, i.e. 60 Hz)
# ---------------------------------------------------------------------------
GRAVITY = 0.42
MAX_FALL = 8.5
MOVE_ACCEL = 0.62
AIR_ACCEL = 0.46
FRICTION = 0.82
MOVE_MAX = 2.55
JUMP_VEL = -7.8
JUMP_CUT = -2.4
COYOTE_TICKS = 6
JUMP_BUFFER_TICKS = 6
PLAYER_W = 12
PLAYER_H = 22
INTERACT_RANGE = 22.0

# ---------------------------------------------------------------------------
# Loop / rewind / energy
# ---------------------------------------------------------------------------
LOOP_SECONDS = 30
LOOP_TICKS = LOOP_SECONDS * FPS     # 1800
ENERGY_MAX = 4
GHOST_CAP_PER_PLAYER = 2
GHOST_CAP_TOTAL = 4
REWIND_TICKS = 36                   # 0.6 s of visual rewind
GHOST_FADE_TICKS = 20               # dissolve length for an evicted ghost

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
BG_DEEP = (11, 16, 32)
BG_MID = (20, 26, 51)
BG_HIGH = (31, 42, 77)

STEEL = (72, 82, 104)
STEEL_DARK = (42, 48, 64)
STEEL_LIGHT = (116, 128, 154)
STEEL_EDGE = (150, 162, 186)

CYAN = (77, 225, 255)
CYAN_DARK = (34, 120, 150)
MAGENTA = (255, 92, 200)
MAGENTA_DARK = (150, 44, 118)
AMBER = (255, 179, 71)
AMBER_DARK = (170, 108, 30)
GREEN = (109, 255, 154)
GREEN_DARK = (44, 150, 88)
RED = (255, 77, 94)
RED_DARK = (150, 40, 50)
WHITE = (235, 240, 250)
OFF_WHITE = (205, 214, 230)
GRAY = (120, 130, 150)
INK = (8, 10, 18)

# Per-player identity colours (suit stripe + ghosts).
P1_COLOR = CYAN
P2_COLOR = MAGENTA
PLAYER_COLORS = (P1_COLOR, P2_COLOR)
PLAYER_COLORS_DARK = (CYAN_DARK, MAGENTA_DARK)

# Link / wire colour cycle (assigned to each mechanism group).
LINK_COLORS = (CYAN, MAGENTA, AMBER, GREEN)

# ---------------------------------------------------------------------------
# Visual quality toggles
# ---------------------------------------------------------------------------
AMBIENT_DARK_ALPHA = 95           # darkness of the ambient overlay (0-255)
LIGHT_SCALE = 1.0                  # brightness multiplier for additive lights

# ---------------------------------------------------------------------------
# Text / UI
# ---------------------------------------------------------------------------
FONT_SMALL = 16
FONT_MED = 22
FONT_BIG = 30
FONT_TITLE = 48

# Hint / tutorial text for the HUD is set per-level in levels_data.py.
