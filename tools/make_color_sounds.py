"""Synthesize short, sparkling cues for taking and giving color.

The stage BGM keeps almost all of its energy between 150 and 1200 Hz, so
cues in that range drown. These cues live above it (about 1.5-7 kHz): an
airy swish made of a sweeping cloud of partials, plus crystal glints. The
glints use D, E and A, the BGM's modal colour, two to three octaves up.
"""
from pathlib import Path
import random
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'sound/sound/color'
RATE = 44100
LENGTH = .45

D7, E7, A7, D8, E8 = 2349.32, 2637.02, 3520.0, 4698.64, 5274.04
GLINT_NOTES = (D7, E7, A7, D8, E8)


def timeline():
    return np.arange(int(LENGTH * RATE)) / RATE


def swish(start_hz, end_hz, envelope, amplitude, seed):
    """Breathy band of sound whose centre glides from start_hz to end_hz."""
    rng = np.random.default_rng(seed)
    t = timeline()
    progress = t / LENGTH
    centre = start_hz * (end_hz / start_hz) ** progress
    out = np.zeros((len(t), 2))
    for _ in range(48):
        spread = 2 ** rng.uniform(-.45, .45)
        phase = np.cumsum(2 * np.pi * centre * spread / RATE) + rng.uniform(0, 2 * np.pi)
        wobble = 1 + .35 * np.sin(2 * np.pi * rng.uniform(8, 20) * t + rng.uniform(0, 6))
        tone = np.sin(phase) * wobble
        pan = rng.uniform(-.6, .6)
        out[:, 0] += tone * (1 - pan)
        out[:, 1] += tone * (1 + pan)
    return out / 48 * envelope[:, None] * amplitude


def glint(frequency, start, amplitude, pan, decay=.05):
    t = timeline() - start
    alive = t >= 0
    t = np.where(alive, t, 0)
    tone = (np.sin(2 * np.pi * frequency * t) + .35 * np.sin(2 * np.pi * frequency * 2.01 * t)
            * np.exp(-t / (decay * .5)))
    tone *= np.exp(-t / decay) * np.clip(t / .002, 0, 1) * alive * amplitude
    return np.stack([tone * (1 - pan), tone * (1 + pan)], axis=1)


def echo(signal, mix=.22):
    """A few short, airy reflections so the sparkle does not sound dry."""
    out = signal.copy()
    for delay, gain, swap in ((.031, .45, True), (.053, .32, False), (.089, .22, True)):
        n = int(delay * RATE)
        tail = signal[:-n] * gain
        if swap:
            tail = tail[:, ::-1]
        out[n:] += tail * mix / .45
    return out


def finish(signal):
    t = timeline()
    fade = np.clip((LENGTH - t) / .08, 0, 1)[:, None]
    signal = signal * fade
    return signal / np.abs(signal).max() * .8


def take():
    """Rising swish; glints gather faster and land on a bright ting."""
    t = timeline()
    swell = np.clip(t / .3, 0, 1) ** 1.5 * np.clip((.42 - t) / .1, 0, 1)
    signal = swish(1500, 6000, swell, .9, seed=1)
    rng = random.Random(4)
    times = [.3 * (1 - (1 - k / 9) ** 1.6) for k in range(9)]  # Accelerating.
    for k, start in enumerate(times):
        signal += glint(rng.choice(GLINT_NOTES[:4]), start, .25 + .4 * k / 8, rng.uniform(-.7, .7))
    signal += glint(D8, .31, 1.0, 0, decay=.09) + glint(A7, .31, .5, .2, decay=.08)
    return finish(echo(signal))


def give():
    """A bright ting first, then glints scatter while the swish falls away."""
    t = timeline()
    fall = np.clip(t / .02, 0, 1) * np.clip(1 - t / .36, 0, 1) ** 1.3
    signal = swish(6000, 1600, fall, .8, seed=2)
    signal += glint(D8, 0.0, 1.0, 0, decay=.09) + glint(A7, .0, .5, -.2, decay=.08)
    rng = random.Random(9)
    for k in range(8):
        start = .04 + .3 * (k / 8) ** 1.3  # Spreading out.
        signal += glint(rng.choice(GLINT_NOTES), start, .55 - .45 * k / 8, rng.uniform(-.8, .8))
    return finish(echo(signal))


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
