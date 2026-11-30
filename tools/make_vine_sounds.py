"""Build the sound of a vine growing (and, reversed, withering) from grass.

The vine should sound like grass and leaves brushing as it pushes up, not
like a tone. Short grass rustles from the footstep pack are layered in a
quick, overlapping run that is densest while the vine shoots up and
thins out as it settles, each one pitched and panned a little
differently, over a soft bed of leafy noise. Low frequencies are trimmed
so the rustle sits above the BGM's 150-1200 Hz band. Played backwards it
becomes the withering sound.
"""
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'sound/sound/vine'
GRASS = [ROOT / f'sound/sound/ui_sound/400 Sounds Pack/Footsteps/digital/digital_footstep_grass_{i}.wav'
         for i in range(1, 5)]
RATE = 44100


def load(path):
    with wave.open(str(path)) as source:
        data = np.frombuffer(source.readframes(source.getnframes()), '<i2').astype(float) / 32768
        if source.getnchannels() == 2:
            data = data.reshape(-1, 2).mean(axis=1)
    return data


def highpass(signal, cutoff):
    """One-pole high-pass: keeps the crisp leafy part, drops the thump."""
    a = 1 / (1 + 2 * np.pi * cutoff / RATE)
    out = np.zeros_like(signal)
    prev_x = prev_y = 0.0
    for i, x in enumerate(signal):
        prev_y = a * (prev_y + x - prev_x)
        prev_x = x
        out[i] = prev_y
    return out


def repitch(sample, ratio):
    positions = np.arange(0, len(sample) - 1, ratio)
    return np.interp(positions, np.arange(len(sample)), sample)


def stereo(mono, pan):
    return np.stack([mono * (1 - pan), mono * (1 + pan)], axis=1)


def leaf_bed(length, rng):
    """Soft crackle of many tiny leaf touches under the rustles."""
    n = int(length * RATE)
    t = np.arange(n) / RATE
    noise = rng.standard_normal((n, 2))
    # Band-limit to roughly 2-7 kHz: leafy, not a hiss.
    kernel = np.ones(4) / 4
    noise = np.stack([np.convolve(noise[:, c], kernel, 'same') for c in range(2)], axis=1)
    noise = noise - np.stack([np.convolve(noise[:, c], np.ones(12) / 12, 'same') for c in range(2)], axis=1)
    # Crackle: random short bursts rather than a steady hiss.
    gate = np.zeros(n)
    for _ in range(int(160 * length)):
        start = int(length * .9 * rng.random() ** 1.3 * RATE)
        size = int(rng.uniform(.004, .02) * RATE)
        gate[start:start + size] += np.hanning(size)[:max(0, min(size, n - start))] * rng.uniform(.3, 1)
    swell = np.clip(t / .06, 0, 1) * np.clip(1 - t / length, 0, 1) ** .8
    return noise * (gate * swell)[:, None] * .08


def grow(length, seed):
    rng = np.random.default_rng(seed)
    grass = [highpass(load(path), 900) for path in GRASS]
    out = np.zeros((int(length * RATE) + RATE, 2))
    count = int(14 * length)
    for k in range(count):
        # Densest at the start, when the vine shoots up; then it settles.
        start = length * .82 * (1 - (1 - k / count) ** 1.8) + rng.uniform(-.015, .015)
        sample = repitch(grass[rng.integers(len(grass))], rng.uniform(1.0, 1.35))
        gain = rng.uniform(.55, 1.0) * (1 - .55 * k / count)
        n0 = max(0, int(start * RATE))
        out[n0:n0 + len(sample)] += stereo(sample * gain, rng.uniform(-.6, .6))
    out = out[:int(length * RATE)]
    bed = leaf_bed(length, rng)
    out += bed / np.abs(bed).max() * np.abs(out).max() * .18
    t = np.arange(len(out)) / RATE
    out *= np.clip((length - t) / .15, 0, 1)[:, None]
    return out / np.abs(out).max() * .8


def wither(signal):
    """The growth played backwards, softened at its new start."""
    back = signal[::-1].copy()
    n = int(.05 * RATE)
    back[:n] *= np.linspace(0, 1, n)[:, None]
    return back * .8


def save(signal, name):
    FOLDER.mkdir(parents=True, exist_ok=True)
    data = (np.clip(signal, -1, 1) * 32767).astype('<i2')
    with wave.open(str(FOLDER / f'{name}.wav'), 'wb') as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


def main():
    # Durations match Vine.GROW_TIME and LiftVine.GROW_TIME.
    for name, length, seed in (('vine', 1.0, 3), ('lift', 1.9, 5)):
        signal = grow(length, seed)
        save(signal, f'{name}_grow')
        save(wither(signal), f'{name}_wither')


if __name__ == '__main__':
    main()
