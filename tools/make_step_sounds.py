"""Soft footsteps: grass underfoot, and low, muffled steps through water.

The pack's digital grass steps are bright and clicky. Here each one is
low-passed to take the edge off, layered with the pack's softer snow step
for a padded crunch, given a gentle attack and a short fade. Water steps
are slices of the pack's splashing, pitched down and low-passed so they sit
low and round. Stone steps (the temple) are the pack's concrete steps, softened the same
way. Writes sound/sound/steps/grass_<n>.wav, water_<n>.wav and stone_<n>.wav.
"""
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / 'sound/sound/ui_sound/400 Sounds Pack'
OUT = ROOT / 'sound/sound/steps'
RATE = 44100


def load(path):
    with wave.open(str(path)) as source:
        data = np.frombuffer(source.readframes(source.getnframes()), '<i2').astype(float) / 32768
        if source.getnchannels() == 2:
            data = data.reshape(-1, 2).mean(axis=1)
    return data


def save(path, mono):
    data = (np.clip(mono, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


def lowpass(signal, cutoff, passes=2):
    """One-pole low-pass, applied a few times for a softer slope."""
    a = np.exp(-2 * np.pi * cutoff / RATE)
    for _ in range(passes):
        out = np.empty_like(signal)
        y = 0.0
        for i, x in enumerate(signal):
            y = (1 - a) * x + a * y
            out[i] = y
        signal = out
    return signal


def repitch(sample, ratio):
    """ratio < 1 lowers the pitch (and lengthens it)."""
    positions = np.arange(0, len(sample) - 1, ratio)
    return np.interp(positions, np.arange(len(sample)), sample)


def shape(sound, length, attack=.008, release=.12):
    sound = sound[:int(length * RATE)]
    n = len(sound)
    envelope = np.ones(n)
    a = int(attack * RATE)
    envelope[:a] = np.linspace(0, 1, a) ** 2
    r = min(n, int(release * RATE))
    envelope[n - r:] *= np.linspace(1, 0, r) ** 1.5
    return sound * envelope


def normalize(sound, peak):
    return sound * (peak / max(1e-6, np.abs(sound).max()))


def grass_step(n):
    grass = lowpass(load(PACK / f'Footsteps/digital/digital_footstep_grass_{n}.wav'), 2600)
    snow = lowpass(load(PACK / f'Footsteps/digital/digital_footstep_snow_{n}.wav'), 1800)
    length = min(len(grass), len(snow))
    mix = repitch(grass[:length] * .7 + snow[:length] * .55, .94)
    return normalize(shape(mix, .26), .42)


def water_step(n):
    splash = load(PACK / 'Environment/water_splashing.wav')
    start = int((.05 + .28 * n) * RATE)
    piece = repitch(splash[start:start + int(.35 * RATE)], .72)
    piece = lowpass(piece, 1300)
    return normalize(shape(piece, .34, attack=.012, release=.2), .4)


def stone_step(n):
    """A dull, heavy step on the temple's stone: the pack's concrete step
    with its click low-passed away and pitched down, over a soft low thud."""
    step = lowpass(repitch(load(PACK / f'Footsteps/foley_footstep_concrete_{n}.wav'), .8), 1100, passes=3)
    thud = lowpass(repitch(load(PACK / 'Weapons/harsh_thud.wav'), .7 + .04 * n), 380, passes=3)
    length = int(.24 * RATE)
    mix = np.zeros(length)
    mix[:min(length, len(step))] += step[:length] / max(1e-6, np.abs(step).max())
    mix[:min(length, len(thud))] += thud[:length] / max(1e-6, np.abs(thud).max()) * .55
    return normalize(shape(mix, .24, attack=.006, release=.14), .5)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for n in range(1, 5):
        save(OUT / f'stone_{n}.wav', stone_step(n))
    for n in range(1, 5):
        save(OUT / f'grass_{n}.wav', grass_step(n))
    for n in range(3):
        save(OUT / f'water_{n + 1}.wav', water_step(n))


if __name__ == '__main__':
    main()
