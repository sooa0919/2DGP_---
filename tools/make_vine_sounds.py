"""Synthesize the sound of a vine growing (and, reversed, withering).

Like the color cues it stays above the BGM's 150-1200 Hz band: a leafy
rustle that thickens as the vine climbs, woody creaks of the stem
stretching, a soft rising glide, and small plinks as leaves pop open.
Played backwards it becomes the withering sound.
"""
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'sound/sound/vine'
RATE = 44100

D7, E7, A7, D8 = 2349.32, 2637.02, 3520.0, 4698.64
A6 = 1760.0


def stereo(mono, pan):
    return np.stack([mono * (1 - pan), mono * (1 + pan)], axis=1)


def rustle(t, length, rng):
    """Short grains of bright noise, denser and louder while growing fast."""
    out = np.zeros((len(t), 2))
    count = int(70 * length)
    for _ in range(count):
        # More grains early, when the vine shoots up.
        start = length * .85 * rng.random() ** 1.4
        size = rng.uniform(.012, .045)
        n0, n = int(start * RATE), int(size * RATE)
        noise = rng.standard_normal(n)
        noise = np.diff(noise, prepend=0)  # Tilt toward the highs.
        noise = np.diff(noise, prepend=0) * .5
        env = np.sin(np.pi * np.arange(n) / n) ** 2
        grain = noise * env * rng.uniform(.25, 1.0) * (1 - start / length) ** .5
        end = min(len(t), n0 + n)
        out[n0:end] += stereo(grain[:end - n0], rng.uniform(-.7, .7))
    return out * .35


def creak(t, start, length, pitch, pan):
    """A stem stretching: a fast train of resonant ticks that slows down."""
    out = np.zeros(len(t))
    time, rate = start, 70.0
    while time < start + length:
        n0 = int(time * RATE)
        k = np.arange(int(.012 * RATE))
        ping = np.sin(2 * np.pi * pitch * k / RATE) * np.exp(-k / (.0025 * RATE))
        end = min(len(t), n0 + len(k))
        out[n0:end] += ping[:end - n0] * (1 - (time - start) / length) ** .6
        time += 1 / rate
        rate *= .985
    return stereo(out * .35, pan)


def glide(t, length):
    """Soft rising whistle of the shoot, from A6 up to D8."""
    progress = np.clip(t / (length * .8), 0, 1)
    freq = A6 * (D8 / A6) ** (1 - (1 - progress) ** 2)
    phase = np.cumsum(2 * np.pi * freq * (1 + .006 * np.sin(2 * np.pi * 6 * t)) / RATE)
    env = np.clip(t / .08, 0, 1) * np.clip((length * .85 - t) / (length * .3), 0, 1)
    tone = (np.sin(phase) + .25 * np.sin(2 * phase)) * env * .16
    return stereo(tone, 0)


def plink(t, start, freq, amp, pan):
    tt = t - start
    alive = tt >= 0
    tt = np.where(alive, tt, 0)
    tone = (np.sin(2 * np.pi * freq * tt) + .3 * np.sin(2 * np.pi * freq * 2.02 * tt))
    tone *= np.exp(-tt / .06) * np.clip(tt / .002, 0, 1) * alive * amp
    return stereo(tone, pan)


def grow(length, seed):
    rng = np.random.default_rng(seed)
    t = np.arange(int(length * RATE)) / RATE
    signal = rustle(t, length, rng) + glide(t, length)
    for i, (start, pitch) in enumerate(((.03, 2100), (length * .3, 2500), (length * .55, 1900))):
        signal += creak(t, start, length * .22, pitch, (-.4, .4, 0)[i])
    notes = (D7, E7, A7, D7 * 1.5, D8)
    for k in range(5):
        start = length * .75 * (1 - (1 - (k + .5) / 5) ** 1.5)
        signal += plink(t, start, notes[k], .35, rng.uniform(-.6, .6))
    fade = np.clip((length - t) / .12, 0, 1)[:, None]
    signal *= fade
    return signal / np.abs(signal).max() * .8


def save(signal, name):
    FOLDER.mkdir(parents=True, exist_ok=True)
    data = (np.clip(signal, -1, 1) * 32767).astype('<i2')
    with wave.open(str(FOLDER / f'{name}.wav'), 'wb') as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


def wither(signal):
    """The growth played backwards, softened at its new start."""
    back = signal[::-1].copy()
    n = int(.05 * RATE)
    back[:n] *= np.linspace(0, 1, n)[:, None]
    return back * .8


def main():
    # Durations match Vine.GROW_TIME and LiftVine.GROW_TIME.
    for name, length, seed in (('vine', 1.0, 3), ('lift', 1.9, 5)):
        signal = grow(length, seed)
        save(signal, f'{name}_grow')
        save(wither(signal), f'{name}_wither')


if __name__ == '__main__':
    main()
