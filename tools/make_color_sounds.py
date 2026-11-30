"""Synthesize short, glassy bell cues for taking and giving color.

The stage BGM centres on D (a D minor / dorian colour), so the cues use only
D, E and A: an open, third-less sound that sits inside the music without
sounding major or minor. Each cue is about half a second long.
"""
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'sound/sound/color'
RATE = 44100
LENGTH = .55

A4, D5, E5, A5, D6, E6, A6 = 440.0, 587.33, 659.26, 880.0, 1174.66, 1318.51, 1760.0
# Inharmonic partials give a celesta / glass-bell timbre.
PARTIALS = ((1.0, 1.0, 1.0), (2.0, .32, 1.6), (2.76, .22, 2.4), (5.4, .08, 4.0))


def bell(frequency, start, amplitude, decay=.28, pan=0.0):
    t = np.arange(int(LENGTH * RATE)) / RATE - start
    alive = t >= 0
    t = np.where(alive, t, 0)
    tone = np.zeros_like(t)
    for ratio, gain, speed in PARTIALS:
        tone += gain * np.sin(2 * np.pi * frequency * ratio * t) * np.exp(-t * speed / decay)
    attack = np.clip(t / .004, 0, 1)  # Click-free onset.
    tone *= attack * alive * amplitude
    left, right = tone * (1 - pan) / 2 ** .5, tone * (1 + pan) / 2 ** .5
    return np.stack([left, right], axis=1)


def shimmer(start, end, rising=True, amplitude=.12):
    """A soft, high glistening band that swells into (or out of) the notes."""
    t = np.arange(int(LENGTH * RATE)) / RATE
    window = np.clip((t - start) / (end - start), 0, 1)
    envelope = np.sin(np.pi * window) ** 2 * ((t >= start) & (t <= end))
    envelope *= window if rising else 1 - window
    tone = sum(np.sin(2 * np.pi * f * t + phase) for f, phase in ((D6 * 2, 0), (E6 * 2, 1.3), (A6 * 1.5, 2.1)))
    tremolo = .6 + .4 * np.sin(2 * np.pi * 23 * t)
    mono = tone * tremolo * envelope * amplitude / 3
    return np.stack([mono * .8, mono], axis=1)


def reverb(signal, mix=.28):
    """Small Schroeder reverb for an airy, forest-glade tail."""
    out = np.zeros_like(signal)
    for delay, feedback in ((1116, .62), (1188, .6), (1277, .58), (1356, .56)):
        comb = signal.copy()
        for i in range(delay, len(comb)):
            comb[i] += feedback * comb[i - delay]
        out += comb / 4
    for delay, gain in ((225, .5), (556, .5)):
        allpass = np.zeros_like(out)
        for i in range(len(out)):
            delayed = allpass[i - delay] if i >= delay else 0
            source = out[i - delay] if i >= delay else 0
            allpass[i] = -gain * out[i] + source + gain * delayed
        out = allpass
    return signal * (1 - mix) + out * mix


def finish(signal):
    t = np.arange(len(signal)) / RATE
    fade = np.clip((LENGTH - t) / .12, 0, 1)[:, None]  # Gentle tail cut.
    signal = signal * fade
    return signal / np.abs(signal).max() * .7


def take():
    """Rising arpeggio swelling toward the character."""
    notes = ((A4, 0.0, .55, -.3), (D5, .055, .7, -.1), (E5, .11, .85, .1), (A5, .165, 1.0, .3))
    signal = sum(bell(f, s, a, pan=p) for f, s, a, p in notes)
    signal += shimmer(0.0, .2, rising=True)
    return finish(reverb(signal))


def give():
    """Falling arpeggio, as if color is released outward."""
    notes = ((A5, 0.0, 1.0, .3), (E5, .05, .8, .1), (D5, .1, .7, -.1), (A4, .16, .6, -.3))
    signal = sum(bell(f, s, a, pan=p, decay=.32) for f, s, a, p in notes)
    signal += shimmer(0.0, .22, rising=False, amplitude=.14)
    return finish(reverb(signal))


def save(signal, name):
    FOLDER.mkdir(parents=True, exist_ok=True)
    data = (np.clip(signal, -1, 1) * 32767).astype('<i2')
    with wave.open(str(FOLDER / f'{name}.wav'), 'wb') as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


def main():
    save(take(), 'color_take')
    save(give(), 'color_give')


if __name__ == '__main__':
    main()
