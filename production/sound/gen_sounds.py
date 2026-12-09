"""The channel's own sound library, synthesised from nothing.

No downloads, no credits, no licence questions: every sound here is generated
from maths, so it is ours and it is free forever. Run it on any machine:

    python3 production/sound/gen_sounds.py

Writes 16-bit mono 44.1 kHz WAVs to production/sound/generated/.
The SFXMint downloads (production/sound/blop/, blip/) stay as the second
layer; when their daily limit is used up this is what keeps production moving.
"""

import math
import os
import random
import struct
import wave

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated")


# --- building blocks -----------------------------------------------------


def silence(seconds):
    return [0.0] * int(SR * seconds)


def lowpass(samples, cutoff):
    """One-pole low-pass: cheap, and fine for noise beds."""
    alpha = 1.0 - math.exp(-2.0 * math.pi * cutoff / SR)
    out = []
    last = 0.0
    for value in samples:
        last += alpha * (value - last)
        out.append(last)
    return out


def highpass(samples, cutoff):
    low = lowpass(samples, cutoff)
    return [a - b for a, b in zip(samples, low)]


def noise_bed(seconds, random_seed=7):
    rng = random.Random(random_seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(int(SR * seconds))]


def env(samples, attack=0.005, release=0.05, curve=1.0):
    """Fade in and out so nothing clicks."""
    total = len(samples)
    attack_n = max(1, int(SR * attack))
    release_n = max(1, int(SR * release))
    out = list(samples)
    for i in range(min(attack_n, total)):
        out[i] *= (i / attack_n) ** curve
    for i in range(min(release_n, total)):
        index = total - 1 - i
        out[index] *= (i / release_n) ** curve
    return out


def decay(samples, tau):
    return [value * math.exp(-i / (SR * tau)) for i, value in enumerate(samples)]


def sweep_tone(seconds, f_start, f_end, harmonics=(1.0,), vibrato=0.0):
    out = []
    count = int(SR * seconds)
    phase = 0.0
    for i in range(count):
        t = i / count
        freq = f_start * (f_end / f_start) ** t
        if vibrato:
            freq *= 1.0 + vibrato * math.sin(2.0 * math.pi * 5.5 * i / SR)
        phase += 2.0 * math.pi * freq / SR
        value = 0.0
        for harmonic, gain in enumerate(harmonics, start=1):
            value += gain * math.sin(phase * harmonic)
        out.append(value)
    return out


def mix(*layers):
    length = max(len(layer) for layer in layers)
    out = [0.0] * length
    for layer in layers:
        for i, value in enumerate(layer):
            out[i] += value
    return out


def pad(samples, seconds, at_start=True):
    filler = silence(seconds)
    return filler + samples if at_start else samples + filler


def normalize(samples, peak=0.7):
    highest = max(abs(value) for value in samples) or 1.0
    scale = peak / highest
    return [value * scale for value in samples]


def write(name, samples, peak=0.7):
    os.makedirs(OUT, exist_ok=True)
    data = normalize(env(samples), peak)
    path = os.path.join(OUT, name + ".wav")
    with wave.open(path, "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        frames = b"".join(
            struct.pack("<h", max(-32767, min(32767, int(value * 32767)))) for value in data
        )
        handle.writeframes(frames)
    print("%-22s %5.2fs  %s" % (name, len(data) / SR, path))


# --- the sounds ---------------------------------------------------------


def vacuum_hum(seconds=10.0):
    """The antagonist's voice: a low, indifferent machine drone."""
    body = sweep_tone(seconds, 58, 58, harmonics=(1.0, 0.55, 0.28, 0.14))
    wobble = [1.0 + 0.05 * math.sin(2.0 * math.pi * 0.7 * i / SR) for i in range(int(SR * seconds))]
    body = [value * wobble[i] for i, value in enumerate(body)]
    air = lowpass(noise_bed(seconds, 3), 900)
    air = [value * 0.18 for value in air]
    return mix(body, air)


def vacuum_start():
    hum = vacuum_hum(1.1)
    ramp = [min(1.0, i / (SR * 0.35)) for i in range(len(hum))]
    return [value * ramp[i] for i, value in enumerate(hum)]


def vacuum_stop():
    hum = vacuum_hum(1.0)
    ramp = [max(0.0, 1.0 - i / (SR * 0.55)) for i in range(len(hum))]
    return [value * ramp[i] for i, value in enumerate(hum)]


def blip_beep():
    """Blip's decision sound: short, certain, a little smug."""
    tone = sweep_tone(0.14, 1040, 980, harmonics=(1.0, 0.25))
    return decay(tone, 0.05)


def blip_alert():
    """Three rising beeps: something is wrong and he wants it on record."""
    out = []
    for freq in (880, 988, 1175):
        out += decay(sweep_tone(0.11, freq, freq, harmonics=(1.0, 0.3)), 0.05)
        out += silence(0.05)
    return out


def blip_click():
    burst = highpass(noise_bed(0.025, 11), 1800)
    return decay(burst, 0.006)


def blip_servo():
    """Joint movement: sawtooth buzz sweeping down, then a click."""
    buzz = sweep_tone(0.30, 320, 190, harmonics=(1.0, 0.5, 0.33, 0.25, 0.2))
    return mix(buzz, pad(blip_click(), 0.27))


def blip_clatter():
    """Panic: fast joints and a bounce."""
    out = []
    for offset in (0.0, 0.13, 0.29, 0.41):
        out = mix(out, pad(blip_servo(), offset))
    return out


def blop_pop():
    """A wet little body landing."""
    tone = decay(sweep_tone(0.22, 520, 170, harmonics=(1.0, 0.4)), 0.05)
    wet = decay(lowpass(noise_bed(0.12, 5), 1400), 0.02)
    return mix(tone, pad(wet, 0.01))


def blop_squelch():
    tone = decay(sweep_tone(0.42, 240, 150, harmonics=(1.0, 0.6, 0.3), vibrato=0.08), 0.12)
    wet = decay(highpass(noise_bed(0.4, 9), 700), 0.08)
    wet = [value * 0.35 for value in wet]
    return mix(tone, wet)


def blop_plip():
    """Being sucked in: the pitch climbs and stretches thin."""
    tone = sweep_tone(0.75, 260, 1500, harmonics=(1.0, 0.3, 0.1), vibrato=0.05)
    rise = [i / len(tone) for i in range(len(tone))]
    tone = [value * (0.35 + 0.65 * rise[i]) for i, value in enumerate(tone)]
    return decay(tone, 0.5)


def blop_chomp():
    thud = decay(sweep_tone(0.16, 150, 70, harmonics=(1.0, 0.5)), 0.05)
    crunch = decay(lowpass(noise_bed(0.16, 21), 2600), 0.03)
    return mix(thud, [value * 0.5 for value in crunch])


def bread_crumb():
    crunch = decay(highpass(noise_bed(0.22, 33), 1500), 0.04)
    return [value * 0.6 for value in crunch]


def fuzz_puff():
    """The fluff cloud he comes out covered in."""
    air = highpass(noise_bed(0.7, 41), 400)
    air = lowpass(air, 3800)
    swell = [math.sin(math.pi * i / len(air)) ** 1.5 for i in range(len(air))]
    return [value * swell[i] for i, value in enumerate(air)]


def cloth_whoosh():
    air = lowpass(noise_bed(0.55, 2), 2200)
    swell = [math.sin(math.pi * i / len(air)) ** 2 for i in range(len(air))]
    return [value * swell[i] for i, value in enumerate(air)]


def room_ambience(seconds=12.0):
    bed = lowpass(noise_bed(seconds, 17), 300)
    return [value * 0.25 for value in bed]


def theme_end(seconds=8.0):
    """Warm and simple: a soft four-chord phrase, piano-ish.

    The bells are stacked sines with a fast attack and long decay, which reads
    as a small felt piano without needing a sample library.
    """
    # C  -  Am  -  F  -  G, two seconds each
    chords = [
        (261.63, 329.63, 392.00),
        (220.00, 261.63, 329.63),
        (174.61, 220.00, 261.63),
        (196.00, 246.94, 293.66),
    ]
    out = silence(seconds)
    for index, chord in enumerate(chords):
        start = int(SR * 2.0 * index)
        for note_index, freq in enumerate(chord):
            note = decay(
                sweep_tone(1.9, freq, freq, harmonics=(1.0, 0.32, 0.12, 0.05)),
                0.55,
            )
            offset = start + int(SR * 0.04 * note_index)
            for i, value in enumerate(note):
                if offset + i < len(out):
                    out[offset + i] += value * 0.30
    return out


def main():
    write("vacuum_hum", vacuum_hum(), peak=0.45)
    write("vacuum_start", vacuum_start(), peak=0.5)
    write("vacuum_stop", vacuum_stop(), peak=0.45)
    write("blip_beep", blip_beep(), peak=0.5)
    write("blip_alert", blip_alert(), peak=0.5)
    write("blip_click", blip_click(), peak=0.4)
    write("blip_servo", blip_servo(), peak=0.5)
    write("blip_clatter", blip_clatter(), peak=0.5)
    write("blop_pop", blop_pop(), peak=0.6)
    write("blop_squelch", blop_squelch(), peak=0.6)
    write("blop_plip", blop_plip(), peak=0.55)
    write("blop_chomp", blop_chomp(), peak=0.6)
    write("bread_crumb", bread_crumb(), peak=0.45)
    write("fuzz_puff", fuzz_puff(), peak=0.5)
    write("cloth_whoosh", cloth_whoosh(), peak=0.45)
    write("room_ambience", room_ambience(), peak=0.3)
    write("theme_end", theme_end(), peak=0.55)


if __name__ == "__main__":
    main()
