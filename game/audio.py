"""Procedural audio synthesis for TIMEBOUND.

All sound effects are generated at startup with the built-in ``array`` module
and handed to :class:`pygame.mixer.Sound` as raw 16-bit signed mono buffers.
Every call is wrapped so the game still runs if the mixer is unavailable
(this is common in the browser under Pygbag until the first user gesture).
"""

import array
import math
import random

import pygame

SAMPLE_RATE = 22050

_initialized = False
_sounds = {}
_master = 1.0
_muted = False
_hum_channel = None


# ---------------------------------------------------------------------------
# small synthesis helpers
# ---------------------------------------------------------------------------
def _pack(samples):
    """Convert a list of floats in [-1, 1] into a raw 16-bit mono buffer."""
    arr = array.array("h")
    for s in samples:
        v = int(max(-1.0, min(1.0, s)) * 32000)
        arr.append(v)
    return arr.tobytes()


def _sweep(f0, f1, dur, vol=0.5, curve=1.0):
    """Frequency sweep from f0 to f1 with a smooth attack/decay envelope."""
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        p = i / max(1, n - 1)
        f = f0 + (f1 - f0) * (p ** curve)
        env = math.sin(math.pi * min(1.0, t / 0.008)) ** 2
        env *= math.exp(-t * 3.0)
        out[i] = math.sin(2 * math.pi * f * t) * vol * env
    return out


def _tone(freq, dur, vol=0.5, decay=4.0):
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(math.pi * min(1.0, t / 0.006)) ** 2
        env *= math.exp(-t * decay)
        out[i] = math.sin(2 * math.pi * freq * t) * vol * env
    return out


def _square(freq, dur, vol=0.4, decay=6.0):
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * decay)
        out[i] = (1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0) * vol * env
    return out


def _noise(dur, vol=0.5, decay=6.0, lowpass=0.0):
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    prev = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * decay)
        white = random.uniform(-1.0, 1.0)
        prev = prev + lowpass * (white - prev)
        out[i] = prev * vol * env
    return out


def _mix(*tracks):
    """Overlay several equal-length sample lists."""
    n = max(len(t) for t in tracks)
    out = [0.0] * n
    for t in tracks:
        for i in range(len(t)):
            out[i] += t[i]
    return out


def _concat(*tracks):
    out = []
    for t in tracks:
        out.extend(t)
    return out


def _silence(dur):
    return [0.0] * int(SAMPLE_RATE * dur)


# ---------------------------------------------------------------------------
# individual sounds
# ---------------------------------------------------------------------------
def _build_sounds():
    s = {}
    s["jump"] = _pack(_sweep(180, 520, 0.11, 0.35))
    s["land"] = _pack(_mix(_tone(90, 0.09, 0.4, 18.0), _noise(0.06, 0.25, 30.0)))
    s["footstep"] = _pack(_noise(0.045, 0.16, 40.0))
    s["plate"] = _pack(_concat(_square(620, 0.03, 0.25, 30.0), _tone(320, 0.05, 0.3, 22.0)))
    s["lever"] = _pack(_concat(_square(300, 0.03, 0.3, 28.0), _square(210, 0.04, 0.3, 26.0)))
    s["lever_soft"] = _pack(_square(300, 0.03, 0.16, 30.0))
    s["door_open"] = _pack(_mix(_sweep(120, 320, 0.22, 0.3), _noise(0.22, 0.18, 12.0)))
    s["door_close"] = _pack(_mix(_sweep(320, 110, 0.18, 0.3), _noise(0.16, 0.16, 14.0)))
    s["zap"] = _pack(_mix(_square(110, 0.22, 0.35, 14.0), _noise(0.2, 0.25, 18.0)))
    s["empty"] = _pack(_square(70, 0.3, 0.35, 9.0))
    s["chime"] = _pack(_concat(_tone(660, 0.12, 0.3, 6.0), _tone(990, 0.22, 0.3, 6.0)))
    s["complete"] = _pack(_concat(
        _tone(523, 0.12, 0.3, 5.0), _tone(659, 0.12, 0.3, 5.0),
        _tone(784, 0.12, 0.3, 5.0), _tone(1046, 0.34, 0.32, 4.0)))
    s["ui"] = _pack(_tone(880, 0.05, 0.22, 18.0))
    s["ui_back"] = _pack(_tone(440, 0.05, 0.22, 18.0))
    s["tick"] = _pack(_square(1200, 0.02, 0.12, 40.0))
    s["thump"] = _pack(_mix(_tone(60, 0.16, 0.5, 14.0), _noise(0.1, 0.25, 20.0)))
    s["ghost_birth"] = _pack(_mix(_sweep(500, 1400, 0.24, 0.22), _noise(0.22, 0.12, 10.0)))
    s["ghost_fade"] = _pack(_sweep(1200, 300, 0.3, 0.16))
    s["rewind"] = _pack(_concat(
        _sweep(900, 140, 0.3, 0.32), _sweep(140, 1000, 0.3, 0.32)))
    s["portal"] = _pack(_mix(_sweep(200, 900, 0.5, 0.3), _tone(660, 0.5, 0.15, 3.0)))
    s["hum"] = _pack(_mix(
        _tone(48, 1.0, 0.10, 0.4), _tone(96, 1.0, 0.05, 0.5),
        _tone(143, 1.0, 0.03, 0.5)))
    return s


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------
def init():
    global _initialized, _sounds
    try:
        if pygame.mixer.get_init() is None:
            pygame.mixer.init(SAMPLE_RATE, -16, 1, 512)
        if not _sounds:
            _sounds = _build_sounds()
        _initialized = True
    except Exception:
        _initialized = False
    return _initialized


def play(name, volume=1.0, loops=0):
    if not _initialized or _muted:
        return
    snd = _sounds.get(name)
    if snd is None:
        return
    try:
        snd.set_volume(max(0.0, min(1.0, volume * _master)))
        snd.play(loops=loops)
    except Exception:
        pass


def start_hum():
    global _hum_channel
    if not _initialized:
        return
    try:
        if _hum_channel is None:
            _hum_channel = pygame.mixer.find_channel(True)
        if _hum_channel:
            snd = _sounds.get("hum")
            if snd:
                snd.set_volume(0.5 * _master)
                _hum_channel.play(snd, loops=-1)
    except Exception:
        pass


def stop_hum():
    global _hum_channel
    if _hum_channel:
        try:
            _hum_channel.stop()
        except Exception:
            pass
        _hum_channel = None


def set_mute(muted):
    global _muted
    _muted = muted
    if _hum_channel:
        try:
            _hum_channel.pause() if _muted else _hum_channel.unpause()
        except Exception:
            pass


def toggle_mute():
    set_mute(not _muted)
    return _muted


def set_master(vol):
    global _master
    _master = max(0.0, min(1.0, vol))
