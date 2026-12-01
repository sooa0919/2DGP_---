"""Heavy device sounds: the stone door, the rope elevator and growing vines.

Door and elevator: a seamless loop that plays while the device moves, and a
short stop sound when it settles.
  * door     - stone grinding against stone (the pack's stone push, pitched
               down and low-passed) over a deep rumble; it stops with a thud.
  * elevator - a low wooden creak of the ropes and pulley over a soft
               rolling rumble; it stops with a hollow wooden knock.
Vines: a deep woody stretch and an earthy push instead of a bright rustle.
The stem's low creak swells under a rumble of soil, with only a faint, dull
leaf brush on top. Played backwards it is the withering sound.

Writes sound/sound/machines/*.wav and sound/sound/vine/*.wav.
"""
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / 'sound/sound/ui_sound/400 Sounds Pack'
MACHINES = ROOT / 'sound/sound/machines'
VINES = ROOT / 'sound/sound/vine'
RATE = 44100


def load(path):
    with wave.open(str(path)) as source:
        data = np.frombuffer(source.readframes(source.getnframes()), '<i2').astype(float) / 32768
        if source.getnchannels() == 2:
            data = data.reshape(-1, 2).mean(axis=1)
    return data


def save(path, mono):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(mono, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


def lowpass(signal, cutoff, passes=2):
    a = np.exp(-2 * np.pi * cutoff / RATE)
    for _ in range(passes):
        out = np.empty_like(signal)
        y = 0.0
        for i, x in enumerate(signal):
            y = (1 - a) * x + a * y
            out[i] = y
        signal = out
    return signal


def highpass(signal, cutoff):
    return signal - lowpass(signal, cutoff, passes=1)


def repitch(sample, ratio):
    positions = np.arange(0, len(sample) - 1, ratio)
    return np.interp(positions, np.arange(len(sample)), sample)


def fit(sample, length):
    n = int(length * RATE)
    if len(sample) >= n:
        return sample[:n]
    return np.concatenate([sample, np.zeros(n - len(sample))])


def normalize(sound, peak):
    return sound * (peak / max(1e-6, np.abs(sound).max()))


def fade(sound, attack, release):
    sound = sound.copy()
    a, r = int(attack * RATE), int(release * RATE)
    if a:
        sound[:a] *= np.linspace(0, 1, a) ** 2
    if r:
        sound[-r:] *= np.linspace(1, 0, r) ** 1.5
    return sound


def rumble(length, cutoff, rng):
    """Deep, slowly breathing noise: the weight of something big moving."""
    n = int(length * RATE)
    noise = lowpass(rng.standard_normal(n), cutoff, passes=3)
    t = np.arange(n) / RATE
    breathe = 1 + .25 * np.sin(2 * np.pi * .9 * t) + .15 * np.sin(2 * np.pi * 2.3 * t + 1)
    return noise / np.abs(noise).max() * breathe


def seamless(sound, overlap=.25):
    """Crossfade the tail into the head so the loop has no seam."""
    k = int(overlap * RATE)
    head, body, tail = sound[:k], sound[k:-k], sound[-k:]
    ramp = np.linspace(0, 1, k)
    return np.concatenate([tail * (1 - ramp) + head * ramp, body])


def door_loop(rng):
    stone = load(PACK / 'Materials/stone_push_long.wav')
    grind = lowpass(repitch(stone, .75), 1300)
    grind = np.concatenate([grind, grind[::-1]])  # Long enough for a 3s loop.
    grind = fit(grind, 3.0)
    loop = normalize(grind, 1) * .9 + rumble(3.0, 110, rng) * .4
    return normalize(seamless(loop), .7)


def door_stop():
    thud = lowpass(repitch(load(PACK / 'Weapons/harsh_thud.wav'), .6), 700)
    stone = lowpass(repitch(load(PACK / 'Materials/stone_push_short.wav'), .6), 600)
    mix = fit(thud, .7) + fit(stone, .7) * .35
    return normalize(fade(mix, .004, .35), .8)


def elevator_loop(rng):
    creak = lowpass(repitch(load(PACK / 'Environment/creaky_door_long.wav'), .62), 1100)
    creak = fit(creak, 4.0)
    loop = normalize(creak, 1) * .5 + rumble(4.0, 120, rng) * .6
    return normalize(seamless(loop, .4), .6)


def elevator_stop():
    knock = lowpass(repitch(load(PACK / 'Materials/wood_small_hollow.wav'), .55), 900)
    thud = lowpass(repitch(load(PACK / 'Weapons/harsh_thud.wav'), .75), 600)
    mix = fit(knock, .6) + fit(thud, .6) * .5
    return normalize(fade(mix, .003, .3), .75)


def vine_grow(length, rng):
    n = int(length * RATE)
    t = np.arange(n) / RATE
    out = np.zeros(n)
    # The stem stretching: a few low, woody creaks spread over the growth.
    creak = lowpass(repitch(load(PACK / 'Footsteps/foley_creak_1.wav'), .6), 1400)
    for k in range(max(2, round(length * 2.2))):
        start = int(length * .75 * k / max(1, round(length * 2.2) - 1) * RATE + rng.uniform(-.03, .03) * RATE)
        piece = repitch(creak, rng.uniform(.85, 1.1)) * rng.uniform(.6, 1)
        start = max(0, start)
        end = min(n, start + len(piece))
        out[start:end] += piece[:end - start]
    out = normalize(out, 1) * .9
    # The soil giving way: a stone push, very low, under the whole growth.
    earth = lowpass(repitch(load(PACK / 'Materials/stone_push_medium.wav'), .6), 900)
    earth = fit(earth, length)
    out += normalize(earth, 1) * .55
    # A deep swell that rises as the vine shoots up.
    pitch = 55 + 45 * np.clip(t / length, 0, 1)
    swell = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.clip(t / .12, 0, 1) * np.exp(-1.6 * t / length)
    out += (rumble(length, 160, rng) * .3 + swell * .25)
    # Only a faint, dull leaf brush on top.
    grass = lowpass(load(PACK / 'Footsteps/digital/digital_footstep_grass_2.wav'), 1500)
    for k in range(3):
        start = int(length * (.1 + .25 * k) * RATE)
        end = min(n, start + len(grass))
        out[start:end] += grass[:end - start] * .2
    out *= np.clip((length - t) / .2, 0, 1)
    return normalize(fade(out, .02, 0), .8)


def wither(signal):
    back = signal[::-1].copy()
    k = int(.06 * RATE)
    back[:k] *= np.linspace(0, 1, k)
    return back * .85


def main():
    rng = np.random.default_rng(7)
    save(MACHINES / 'door_loop.wav', door_loop(rng))
    save(MACHINES / 'door_stop.wav', door_stop())
    save(MACHINES / 'elevator_loop.wav', elevator_loop(rng))
    save(MACHINES / 'elevator_stop.wav', elevator_stop())
    # Durations match Vine.GROW_TIME and LiftVine.GROW_TIME.
    for name, length in (('vine', 1.0), ('lift', 1.9)):
        signal = vine_grow(length, rng)
        save(VINES / f'{name}_grow.wav', signal)
        save(VINES / f'{name}_wither.wav', wither(signal))


if __name__ == '__main__':
    main()
