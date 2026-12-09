"""Mixes the episode soundtrack from the generated WAVs, on a cue sheet.

Every setting about the sound of episode 1 lives here, in seconds, so a note
change is a one-line edit and a rebuild in a few hundred milliseconds.

    python3 production/sound/build_track.py

Reads production/sound/generated/*.wav and writes production/sound/track.wav
(48 kHz mono, 42 s) plus a printable report of what went where.
"""

import math
import os
import struct
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
GENERATED = os.path.join(HERE, "generated")
OUTPUT = os.path.join(HERE, "track.wav")
SR = 48000
DURATION = 42.0

# (second, seconds-on-screen or None for "play the whole file", file, gain, loop)
CUES = [
    (0.0, 42.0, "room_ambience", 0.30, True),
    (0.0, 36.0, "vacuum_hum", 0.22, True),
    (2.3, None, "bread_crumb", 0.40, False),
    (3.80, None, "blip_beep", 0.35, False),
    (5.60, None, "blip_servo", 0.25, False),
    (6.00, None, "blip_alert", 0.32, False),
    (8.00, None, "blip_clatter", 0.45, False),
    (9.00, None, "blop_pop", 0.35, False),
    (10.10, None, "cloth_whoosh", 0.25, False),
    (12.00, None, "blip_click", 0.40, False),
    (12.20, None, "blip_click", 0.38, False),
    (12.40, None, "blip_click", 0.36, False),
    (13.40, None, "blip_alert", 0.22, False),
    (15.80, None, "blop_squelch", 0.30, False),
    (20.50, None, "blop_plip", 0.45, False),
    (21.80, None, "blop_plip", 0.52, False),
    (23.50, None, "blip_servo", 0.30, False),
    (25.00, None, "blip_servo", 0.28, False),
    (27.00, None, "blip_servo", 0.28, False),
    (29.00, None, "blip_servo", 0.30, False),
    (31.00, None, "blip_click", 0.38, False),
    (32.00, None, "blop_pop", 0.52, False),
    (32.20, None, "fuzz_puff", 0.48, False),
    (33.00, None, "theme_end", 0.34, False),
    (36.00, None, "cloth_whoosh", 0.32, False),
    (36.10, None, "blop_squelch", 0.26, False),
    (39.20, None, "blip_click", 0.30, False),
    (40.00, None, "vacuum_start", 0.42, False),
]


def read_wav(name):
    path = os.path.join(GENERATED, name + ".wav")
    with wave.open(path, "r") as handle:
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    if width != 2:
        raise ValueError("%s is not 16-bit" % path)
    values = struct.unpack("<%dh" % (len(frames) // 2), frames)
    if channels > 1:
        values = values[::channels]
    if rate != SR:
        # Nearest-neighbour is enough for effects; keeps this dependency-free.
        ratio = SR / rate
        values = [values[min(len(values) - 1, int(i / ratio))] for i in range(int(len(values) * ratio))]
    return [value / 32768.0 for value in values]


def place(track, samples, start, gain, loop_to=None):
    start_index = int(start * SR)
    if loop_to is None:
        loop_to = start + len(samples) / SR
    end_index = min(len(track), int(loop_to * SR))
    source = samples or [0.0]
    index = 0
    for position in range(start_index, end_index):
        track[position] += source[index % len(source)] * gain
        index += 1


def main():
    total = int(DURATION * SR)
    track = [0.0] * total
    for start, length, name, gain, loop in CUES:
        samples = read_wav(name)
        window = None if not loop else start + length
        place(track, samples, start, gain, window)
        print("%6.2fs  %-16s gain %.2f%s" % (start, name, gain, " (looped)" if loop else ""))

    # Soft clip, then normalise to a comfortable peak for a -14 LUFS master.
    peak = max(abs(value) for value in track) or 1.0
    scale = 0.89 / peak
    shaped = [math.tanh(value * scale * 1.1) for value in track]

    with wave.open(OUTPUT, "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(
            b"".join(
                struct.pack("<h", max(-32767, min(32767, int(value * 32767)))) for value in shaped
            )
        )
    print("wrote %s (%.1fs, peak %.2f)" % (OUTPUT, DURATION, max(abs(v) for v in shaped)))


if __name__ == "__main__":
    main()
