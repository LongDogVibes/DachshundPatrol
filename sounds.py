"""Tiny synthesised sound effects for Dachshund Patrol.

All sounds are generated procedurally with math + array at first use,
so the project needs no external audio files.  Everything degrades
gracefully (silently) if the audio device is unavailable.
"""
import array
import math
import random

import pygame

RATE = 22050

_cache = {}
_enabled = True
# Actual mixer format, filled in by _ensure_mixer().  Buffers are generated
# to match whatever the audio device really opened, so nothing plays at the
# wrong speed/length.
_act = {"rate": RATE, "ch": 1}


def _ensure_mixer():
    global _enabled
    if not _enabled:
        return False
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(RATE, -16, 1, 512)
        init = pygame.mixer.get_init()
        # pygame.init() opens the mixer with the system default format (e.g.
        # 44100 Hz stereo) and re-calling init() while it is open is a no-op.
        # Rather than fight it, remember the real format and build every sound
        # buffer to match it (see _tone / _concat).
        _act["rate"] = init[0] or RATE
        _act["ch"] = init[2] or 1
    except pygame.error:
        _enabled = False
    return _enabled


def _tone(freq0, freq1, ms, kind="square", vol=0.5):
    """Generate a simple tone sweep as a pygame.mixer.Sound."""
    rate = _act["rate"]
    n = max(1, int(rate * ms / 1000))
    buf = array.array("h")
    phase = 0.0
    step = 2.0 * math.pi / rate
    for i in range(n):
        t = i / n
        f = freq0 + (freq1 - freq0) * t
        phase += step * f
        if kind == "square":
            s = 1.0 if math.sin(phase) >= 0 else -1.0
        elif kind == "saw":
            s = (phase / math.pi) % 2.0 - 1.0
        else:  # noise
            s = random.random() * 2.0 - 1.0
        env = (1.0 - t) ** 1.5
        v = int(32767 * vol * env * s)
        buf.append(max(-32768, min(32767, v)))
    return buf.tobytes()          # raw 16-bit mono samples


def _concat(parts):
    """Join raw 16-bit mono buffers and expand to the live mixer format."""
    mono = bytearray()
    for part in parts:
        mono.extend(part)
    ch = _act["ch"]
    if ch == 1:
        data = bytes(mono)
    else:
        # Duplicate each mono sample across the channel count so the mixer
        # interprets the buffer at the correct speed and length.
        src = array.array("h")
        src.frombytes(bytes(mono))
        out = array.array("h")
        for s in src:
            out.extend((s,) * ch)
        data = out.tobytes()
    return pygame.mixer.Sound(buffer=data)


def _build_all():
    _cache["shoot"] = _concat([_tone(880, 220, 90, "square", 0.25)])
    _cache["jump"] = _concat([_tone(300, 760, 110, "square", 0.25)])
    _cache["explode"] = _concat([_tone(0, 0, 260, "noise", 0.45)])
    _cache["die"] = _concat([_tone(420, 55, 420, "saw", 0.35)])
    _cache["clear"] = _concat([
        _tone(523, 523, 90, "square", 0.3),
        _tone(659, 659, 90, "square", 0.3),
        _tone(784, 784, 140, "square", 0.3),
    ])
    _cache["gameover"] = _concat([
        _tone(392, 392, 170, "saw", 0.3),
        _tone(311, 311, 170, "saw", 0.3),
        _tone(262, 262, 170, "saw", 0.3),
        _tone(196, 196, 300, "saw", 0.3),
    ])
    # falling into a hole: quick descending wobble, softer so it isn't harsh
    _cache["fall"] = _concat([_tone(600, 90, 380, "square", 0.22)])
    # bonus sausage pickup: short happy blip, kept quiet
    _cache["pickup"] = _concat([
        _tone(740, 740, 45, "square", 0.18),
        _tone(988, 988, 70, "square", 0.18),
    ])
    # short "start" jingle for a fresh run (louder + longer so it's noticed)
    _cache["start"] = _concat([
        _tone(392, 392, 110, "square", 0.4),
        _tone(523, 523, 110, "square", 0.4),
        _tone(659, 659, 220, "square", 0.4),
    ])


import os

_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds_debug.log")


def _dbg(msg):
    if os.environ.get("SND_DEBUG"):
        try:
            with open(_LOG, "a") as f:
                f.write(msg + "\n")
        except OSError:
            pass


def play(name):
    """Play a sound effect by name.  Silently does nothing if audio fails."""
    if not _enabled:
        _dbg(f"play({name}): DISABLED")
        return
    try:
        if not _cache:
            if not _ensure_mixer():
                return
            _build_all()
        snd = _cache.get(name)
        if snd is not None:
            snd.play()
            _dbg(f"play({name}) ok, init={pygame.mixer.get_init()}")
    except Exception:
        # Never let audio problems crash the game.
        import traceback
        _dbg("play(" + name + ") EXC:\n" + traceback.format_exc())
        globals()["_enabled"] = False


def set_enabled(flag):
    globals()["_enabled"] = bool(flag)


if __name__ == "__main__":
    # Self-test: play every effect in sequence so you can hear them all.
    import time
    for _name in ("shoot", "jump", "explode", "fall", "die", "clear", "gameover", "start"):
        print("playing:", _name)
        play(_name)
        time.sleep(0.7)
    print("done. cache:", sorted(_cache))