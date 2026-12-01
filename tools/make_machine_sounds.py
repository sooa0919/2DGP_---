"""Heavy device sounds: the stone door, the rope elevator and growing vines.

Door and elevator: a seamless loop that plays while the device moves, and a
short stop sound when it settles.
  * door     - stone grinding against stone (the pack's stone push, pitched
               down and low-passed) over a deep rumble; it stops with a thud.
  * elevator - a steady drrrr of gear and chain over a rolling rumble;
               it stops with a hollow wooden knock.
  * pillar   - the tutorial's stone pillars grinding up through the earth.
And a waterfall loop for stage one's falls while they hold blue.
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


def stone_grind(rng, pitch, length=3.0):
    stone = load(PACK / 'Materials/stone_push_long.wav')
    grind = lowpass(repitch(stone, pitch), 1300)
    grind = np.concatenate([grind, grind[::-1], grind])  # Long enough to loop.
    return normalize(fit(grind, length), 1)


def door_loop(rng):
    loop = stone_grind(rng, .75) * .9 + rumble(3.0, 110, rng) * .4
    return normalize(seamless(loop), .95)


def door_stop():
    thud = lowpass(repitch(load(PACK / 'Weapons/harsh_thud.wav'), .6), 700)
    stone = lowpass(repitch(load(PACK / 'Materials/stone_push_short.wav'), .6), 600)
    mix = fit(thud, .7) + fit(stone, .7) * .35
    return normalize(fade(mix, .004, .35), .95)


def rattle(length, rate, rng):
    """A steady drrrr: quick, slightly uneven knocks of a gear and chain."""
    n = int(length * RATE)
    out = np.zeros(n)
    click = lowpass(load(PACK / 'Materials/metal_blunt_tap.wav')[:int(.05 * RATE)], 1500)
    wood = lowpass(load(PACK / 'Materials/wood_small_drop.wav')[:int(.05 * RATE)], 1000)
    click = fade(click, .001, .03)
    wood = fade(wood, .001, .03)
    t = 0.0
    k = 0
    while t < length:
        piece = click if k % 3 else wood
        piece = repitch(piece, rng.uniform(.55, .7)) * rng.uniform(.6, 1.0)
        i = int(t * RATE)
        end = min(n, i + len(piece))
        out[i:end] += piece[:end - i]
        t += rng.uniform(.8, 1.2) / rate
        k += 1
    return normalize(out, 1)


def elevator_loop(rng):
    loop = rattle(3.0, 19, rng) * .8 + rumble(3.0, 150, rng) * .55
    return normalize(seamless(loop, .3), .8)


def elevator_stop():
    knock = lowpass(repitch(load(PACK / 'Materials/wood_small_hollow.wav'), .55), 900)
    thud = lowpass(repitch(load(PACK / 'Weapons/harsh_thud.wav'), .75), 600)
    mix = fit(knock, .6) + fit(thud, .6) * .5
    return normalize(fade(mix, .003, .3), .8)


def pillar_loop(rng):
    """A stone pillar pushing up through the earth: grinding, rumbling, pebbles."""
    loop = stone_grind(rng, .6) * .8 + rumble(3.0, 90, rng) * .6
    pebbles = rattle(3.0, 9, rng)
    loop += highpass(pebbles, 300) * .25
    return normalize(seamless(loop), .9)


def pillar_stop():
    thud = lowpass(repitch(load(PACK / 'Weapons/harsh_thud.wav'), .5), 600)
    stone = lowpass(repitch(load(PACK / 'Materials/stone_push_short.wav'), .5), 700)
    mix = fit(thud, .8) + fit(stone, .8) * .4
    return normalize(fade(mix, .004, .4), .9)


def waterfall_loop(rng):
    """Falling water: a broad, soft roar with the babble of the splash below."""
    length = 4.0
    n = int(length * RATE)
    roar = lowpass(rng.standard_normal(n), 2200, passes=2)
    roar = highpass(roar, 120)
    t = np.arange(n) / RATE
    roar *= 1 + .12 * np.sin(2 * np.pi * .5 * t) + .06 * np.sin(2 * np.pi * 1.75 * t)
    babble = fit(lowpass(load(PACK / 'Environment/water_babbling_loop.wav'), 3000), length)
    loop = normalize(roar, 1) * .7 + normalize(babble, 1) * .6
    return normalize(seamless(loop, .5), .8)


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
    save(MACHINES / 'pillar_loop.wav', pillar_loop(rng))
    save(MACHINES / 'pillar_stop.wav', pillar_stop())
    save(MACHINES / 'waterfall_loop.wav', waterfall_loop(rng))
    # Durations match Vine.GROW_TIME and LiftVine.GROW_TIME.
    for name, length in (('vine', 1.0), ('lift', 1.9)):
        signal = vine_grow(length, rng)
        save(VINES / f'{name}_grow.wav', signal)
        save(VINES / f'{name}_wither.wav', wither(signal))


if __name__ == '__main__':
    main()
