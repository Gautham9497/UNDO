# TIMEBOUND

A cooperative time-loop puzzle platformer for two players on one keyboard.

> Most games let you undo a mistake. In **TIMEBOUND** you make the mistake on
> purpose, then rewind so your past self can hold the door open.

Two strangers wake up in an abandoned research facility where a time experiment
went wrong. Rewind time and your previous run becomes a **ghost echo** — an
extra body that replays your movements and interactions. Use ghosts to hold
switches, open doors and unlock paths.

Built with **pygame-ce**, runs locally or in the browser via **Pygbag**. No
assets, no numpy, no threads: every sprite and sound is generated in code.

---

## Controls

| Player 1          | Action                  |
| ----------------- | ----------------------- |
| `A` / `D`         | move                    |
| `W`               | jump                    |
| `Space` or `S`    | interact                |

| Player 2          | Action                  |
| ----------------- | ----------------------- |
| `←` / `→`         | move                    |
| `↑`               | jump                    |
| `Right Ctrl`/`Enter` | interact             |

| Global            | Action                  |
| ----------------- | ----------------------- |
| `R`               | rewind (either player)  |
| `T`               | restart level (no cost) |
| `Esc`             | pause / back            |
| `Enter`/`Space`   | confirm on menus        |
| `M`               | mute                    |
| `F11`             | toggle fullscreen       |
| `F1`              | toggle post effects     |
| `F3`              | debug overlay           |
| `F4`              | hitboxes                |

*(Space belongs to Player 1.)*

**Cheat code:** on the title or level-select screen press `.` (period), type
`unlock` and hit `Enter` to unlock every level. `Esc` cancels the prompt.

---

## The core mechanic

1. A **loop** starts when a level begins or after a rewind. The world state is
   snapshotted and every player position + interact event is recorded.
2. Press **R** to rewind: the world resets to the snapshot and your recordings
   become **ghosts** that replay from tick 0.
3. Ghosts are solid enough to stand on and they trigger pressure plates; they
   also re-toggle levers at the exact ticks you did.
4. Each rewind costs **1 time-energy** (4 per level). Refill at **checkpoints**
   (both players touch a clock). Max 4 ghosts (2 per player); the oldest fades
   when you exceed the cap. The loop auto-rewinds (free) after 30 seconds.

---

## Run it

```bash
# 1. install
pip install pygame-ce pygbag

# 2. play locally
python main.py
```

## Build for the web (Pygbag)

The repo ships a custom `index.tmpl` that fixes browser presentation: the
canvas is always a centered **16:9 box fitted to the viewport** (no stretching,
no grey page gutters), it renders natively at **1920x1080**, and it starts
immediately without requiring a click-to-start for audio.

```bash
# local web test (serves at http://localhost:8000)
pygbag --template index.tmpl .

# build a deployable folder
pygbag --template index.tmpl --title TIMEBOUND --build .
```

`pygbag --template index.tmpl --build .` creates a `build/web` folder (the
`pygbag.ini` file keeps `docs/`, `build/` and notes out of the packed archive).
To publish to **GitHub Pages**:

1. Push your repository to GitHub.
2. In the repo: **Settings → Pages → Source → Deploy from a branch**, pick the
   `main` branch and the `/docs` folder (or use a GitHub Action that runs
   `pygbag --template index.tmpl --build .`, copies `build/web` to `docs/` and
   commits it).
3. Open `https://<user>.github.io/<repo>/` and the game starts on the title
   screen.

The published build lives in `docs/` (currently
`https://gautham9497.github.io/UNDO/`). After changing the game, rebuild with
the command above and copy `build/web/*` into `docs/`.

> Notes for the web build:
> - The browser canvas renders at 1920x1080 and is CSS-fitted to a 16:9 box
>   filling the viewport; the desktop window opens at 1280x720 (resizable,
>   letterboxed, F11 toggles fullscreen).
> - Rendering: the pixel-art world is drawn at 480x270 and integer-scaled 4x to
>   a 1920x1080 UI canvas where text, HUD and menus are laid out in 960x540
>   design pixels.
> - Keyboard input is event-driven (not `pygame.key.get_pressed()`), so it
>   works reliably in the browser. Click the game once if a key ever seems
>   stuck after switching tabs.
> - Audio stays silent until the first click/tap (browser autoplay policy);
>   press `M` to mute/unmute. The game fully works with audio muted.

---

## Project layout

```
main.py                  async entry point (pygbag-compatible)
index.tmpl               custom Pygbag template (16:9 letterbox, instant start)
game/
  settings.py            all constants + palette
  input.py               keyboard bindings + edge detection
  recorder.py            Recorder / Snapshot / Ghost (the loop model)
  entities.py            Player + puzzle objects (plate, door, lever, ...)
  level.py               tiles, collision, simulation loop, rewind lifecycle
  levels_data.py         ASCII level maps + object config
  render.py              procedural art generation + scene renderer
  fx.py                  particles, shake, flash, rewind glitch
  audio.py               procedural sound synthesis
  ui.py                  font, HUD, menus, debug overlay
  states.py              state machine + window scaling
```

---

## Level solutions (intended)

**Chapter 1**

- **Level 1 — The Beginning**: toggle the lever to open the latched door, have
  one player hold the pressure plate, then rewind so the echo keeps holding it
  while both players reach the exit.
- **Level 2 — Broken Time**: run through the timed door, hold both plates at
  once (one on each side of the acid gap), then rewind so both ghosts hold the
  plates and both players walk through.
- **Level 3 — Paradox**: hold the plate to power the moving platform, ride it
  across, step on the second plate to open the timed door, then rewind so your
  echoes run the whole circuit while both players ride across to the exit.

**Chapter 2**

- **Level 4 — The Long Hall**: three gates (a laser and two held doors) in one
  corridor. Rewind twice to stack four echoes: three hold the gates, two walk
  through.
- **Level 5 — Split Second**: a laser, a gated moving platform across a wide
  pit, and a 3-second timed door. Rewind twice so echoes power the ride while
  you race the clock.
- **Level 6 — Echoes of Echoes**: the finale — laser, held door, gated platform
  and a timed door all chained together. Four gates need four echoes: rewind
  twice and let the past run the whole circuit.
