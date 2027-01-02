"""The sound of the film, made of nothing but arithmetic: python3 score.py sounds.json OUT.wav

It takes numpy and scipy. The heart beats 62 times in a minute, so the music has 124 beats, in D minor. What is
heard on a click or a key is where the picture has it, because both come from plan.mjs.

In the middle, the beat is cut out together with the dead code, and there is a rest. Out of it comes the heart, alone:
one beat for each launch that Littmann records. The music is back with the answer.
"""
import json
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

RATE = 48_000
plan = json.load(open(sys.argv[1]))
BAR, BEAT = plan["bar"], plan["beat"]
APP, REST, HEART, BACK, STORE, GET, LAND, AGENT, ARCHIVE, LIGHTER, NAME, AAH = (plan["parts"][k] for k in ("app", "rest", "heart", "back", "store", "get", "land", "agent", "archive", "lighter", "name", "aah"))
QUARTER, STEP = BAR / 4, BAR / 16
N = int((plan["length"] + 2.5) * RATE)
rng = np.random.default_rng(62)
time = np.arange(N) / RATE


def seconds(n):
    return np.arange(int(n * RATE)) / RATE


def note(name):
    names = {"C": 0, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "Gb": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
    return 440.0 * 2 ** ((names[name[:-1]] + 12 * (int(name[-1]) + 1) - 69) / 12)


def band(x, low=None, high=None, order=2):
    if low and high:
        sos = butter(order, [low, high], "bandpass", fs=RATE, output="sos")
    elif low:
        sos = butter(order, low, "highpass", fs=RATE, output="sos")
    else:
        sos = butter(order, high, "lowpass", fs=RATE, output="sos")
    return sosfilt(sos, x, axis=0)


def sweep(x, cutoffs, q=0.8):
    """A lowpass whose cutoff moves: `cutoffs` has one for every 256 samples or less."""
    out, state, size = np.zeros_like(x), np.zeros(2), 256
    for i in range(0, len(x), size):
        f = float(np.interp(i / max(len(x), 1), np.linspace(0, 1, len(cutoffs)), cutoffs))
        w = 2 * np.pi * min(f, RATE * 0.45) / RATE
        a = np.sin(w) / (2 * q)
        b0 = (1 - np.cos(w)) / 2
        b, d = np.array([b0, 2 * b0, b0]), np.array([1 + a, -2 * np.cos(w), 1 - a])
        out[i : i + size], state = lfilter(b / d[0], d / d[0], x[i : i + size], zi=state)
    return out


def saw(f, t, phase=0.0):
    # With soft edges, so that high notes do not hiss.
    p = (f * t + phase) % 1.0
    dt = f / RATE
    s = 2 * p - 1
    low, high = p < dt, p > 1 - dt
    x = p[low] / dt
    s[low] -= x + x - x * x - 1
    x = (p[high] - 1) / dt
    s[high] -= x * x + x + x + 1
    return s


class Bus:
    """Two channels to add sounds to."""

    def __init__(self):
        self.x = np.zeros((N, 2))

    def add(self, sound, at, gain=1.0, pan=0.0):
        i = int(round(at * RATE))
        if i < 0:
            sound, i = sound[-i:], 0
        n = min(len(sound), N - i)
        if n <= 0:
            return
        if sound.ndim == 1:
            sound = np.stack([sound * np.cos((pan + 1) * np.pi / 4), sound * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414
        self.x[i : i + n] += sound[:n] * gain


# Instruments. ---------------------------------------------------------------------------------------------


def thump(second=False):
    """A sound of the heart, as site/pulse/heart.blood makes it."""
    high, low, fade = (74, 48, 19) if second else (58, 34, 12)
    t = seconds(0.6)
    phase = np.cumsum(low + (high - low) * np.exp(-t * 26)) / RATE
    dull = lfilter([0.06], [1, -0.94], rng.uniform(-1, 1, len(t)))
    tone = np.sin(phase * 2 * np.pi) + 0.22 * np.sin(phase * 4 * np.pi) + 0.10 * np.sin(phase * 6 * np.pi)
    return (1 - np.exp(-t * 420)) * (tone * np.exp(-t * fade) * 0.72 + dull * np.exp(-t * 46) * 1.5)


def kick():
    t = seconds(0.42)
    phase = np.cumsum(43 + 105 * np.exp(-t * 34)) / RATE
    return np.tanh(1.5 * np.sin(phase * 2 * np.pi) * np.exp(-t * 9.5)) * 0.8 + band(rng.uniform(-1, 1, len(t)), 1800) * np.exp(-t * 260) * 0.12


def hat(length=0.05):
    t = seconds(length * 4)
    return band(rng.uniform(-1, 1, len(t)), 7600) * np.exp(-t / length * 1.6) * 0.34


def snap():
    t = seconds(0.3)
    n = band(rng.uniform(-1, 1, len(t)), 900, 5200)
    hits = sum(np.where(t > d, np.exp(-(t - d) * 60), 0) for d in (0, 0.011, 0.023))
    return n * (hits * 0.5 + np.exp(-t * 17) * 0.35) * 0.55


def bass(f, length, bright=1.0):
    t = seconds(length)
    x = 0.55 * saw(f, t) + 0.45 * saw(f * 1.004, t, 0.3)
    x = sweep(x, np.interp(np.linspace(0, 1, 30), [0, 0.12, 1], [620 * bright, 320 * bright, 150]), 1.1)
    env = np.minimum(t * 260, 1) * np.minimum((length - t) * 90, 1) * np.exp(-t * 2.1)
    return (x * 0.7 + np.sin(2 * np.pi * f * t) * 0.62) * env


def pluck(f, bright=1.0):
    t = seconds(0.55)
    x = sum(saw(f * d, t, p) for d, p in ((0.997, 0.1), (1.003, 0.6))) * 0.5 + 0.3 * np.sign(np.sin(2 * np.pi * f * t))
    x = sweep(x, np.geomspace(5200 * bright, 420, 26), 1.3)
    return x * np.minimum(t * 700, 1) * np.exp(-t * 9)


def pad(notes, length, low=500, high=1500, rise=0.5):
    t = seconds(length + 0.9)
    out = np.zeros((len(t), 2))
    for i, f in enumerate(notes):
        for d, side in ((0.9945, 0.12), (0.998, 0.35), (1.0018, 0.68), (1.0061, 0.9)):
            s = saw(f * d, t, rng.random())
            out[:, 0] += s * np.sqrt(1 - side)
            out[:, 1] += s * np.sqrt(side)
    cut = np.interp(np.linspace(0, 1, 60), [0, 0.5, 1], [low, high, low])
    env = np.minimum(t / rise, 1) * np.clip((length + 0.9 - t) / 0.9, 0, 1)
    return np.stack([sweep(out[:, c], cut, 0.7) for c in (0, 1)], 1) * env[:, None] / (len(notes) * 2.4)


def bell(f, length=1.6):
    t = seconds(length)
    return (np.sin(2 * np.pi * f * t + 1.5 * np.exp(-t * 7) * np.sin(2 * np.pi * f * 3.01 * t)) + 0.32 * np.sin(4 * np.pi * f * t) * np.exp(-t * 4)) * np.exp(-t * 3.1) * np.minimum(t * 900, 1) * 0.5


def aah(notes, length):
    """A choir that opens its mouth."""
    t = seconds(length)
    out = np.zeros((len(t), 2))
    for f in notes:
        for k in range(5):
            wave = 1 + 0.0045 * np.sin(2 * np.pi * (4.6 + rng.random()) * t + rng.random() * 6) * np.minimum(t * 1.6, 1) + (rng.random() - 0.5) * 0.007
            p = np.cumsum(f * wave) / RATE + rng.random()
            s = 2 * (p % 1) - 1
            s = 0.16 * s + 1.0 * band(s, 640, 900) + 0.62 * band(s, 1020, 1290) + 0.24 * band(s, 2500, 3100)
            pan = rng.random()
            out[:, 0] += s * np.sqrt(1 - pan)
            out[:, 1] += s * np.sqrt(pan)
    env = np.minimum(t / 0.16, 1) ** 1.5 * np.clip((length - t) / (length * 0.55), 0, 1) ** 1.3
    return out * env[:, None] / (len(notes) * 3.2)


def whoosh(length=0.75, low=300, high=2600):
    t = seconds(length)
    u = t / length
    x = np.stack([sweep(rng.uniform(-1, 1, len(t)), low + (high - low) * np.sin(np.pi * np.linspace(0, 1, 40)) ** 2, 1.4) for _ in (0, 1)], 1)
    side = np.stack([np.sqrt(1 - u * 0.7), np.sqrt(0.3 + u * 0.7)], 1)
    return band(x, 160) * side * (np.sin(np.pi * u ** 0.8) ** 2)[:, None] * 0.6


def click():
    t = seconds(0.07)
    return band(rng.uniform(-1, 1, len(t)), 1500, 7000) * np.exp(-t * 330) * 0.9 + np.sin(2 * np.pi * 1450 * t) * np.exp(-t * 200) * 0.16


def key():
    t = seconds(0.05)
    f = 1100 + rng.random() * 900
    return band(rng.uniform(-1, 1, len(t)), f, f * 3.2) * np.exp(-t * (240 + rng.random() * 120)) * (0.6 + rng.random() * 0.4)


def boom(length=1.9):
    t = seconds(length)
    phase = np.cumsum(33 + 62 * np.exp(-t * 11)) / RATE
    return np.tanh(1.9 * np.sin(2 * np.pi * phase) * np.exp(-t * 2.3)) * 0.8 + band(rng.uniform(-1, 1, len(t)), None, 420) * np.exp(-t * 7) * 0.8


def splash():
    t = seconds(1.3)
    x = np.stack([sweep(rng.uniform(-1, 1, len(t)), np.geomspace(6800, 380, 40), 1.0) for _ in (0, 1)], 1) * (np.exp(-t * 5.2) * np.minimum(t * 300, 1))[:, None] * 0.5
    for _ in range(16):
        at, f, n = 0.04 + rng.random() * 0.55, 420 + rng.random() * 1100, seconds(0.09)
        drop = np.sin(2 * np.pi * np.cumsum(f * (1 + n * 8)) / RATE) * np.exp(-n * 46) * 0.16 * (1 - at)
        i, pan = int(at * RATE), rng.random()
        x[i : i + len(n), 0] += drop * (1 - pan)
        x[i : i + len(n), 1] += drop * pan
    return x


def riser(length):
    t = seconds(length)
    u = t / length
    n = np.stack([sweep(rng.uniform(-1, 1, len(t)), np.geomspace(240, 9000, 50), 1.6) for _ in (0, 1)], 1)
    p = np.cumsum(note("D2") * 2 ** (u ** 2 * 2)) / RATE
    tone = sweep(2 * (p % 1) - 1, np.geomspace(300, 4200, 50), 1.2)
    return (n * 0.42 + tone[:, None] * 0.2) * (u ** 2.2)[:, None]


# The piece. -----------------------------------------------------------------------------------------------

beats, music, soft, effects = Bus(), Bus(), Bus(), Bus()
first, again = thump(), thump(True)
bar = lambda n: n * BAR

# The heart: alone at the start and at the end, and under the music between.
for i in range(int(plan["length"] / BEAT) + 1):
    b = i / 2
    loud = 0.95 if b < 4 else 1.0 if b < APP else 0.0 if b < HEART else 1.0 if b < BACK else 0.5 if b < GET else 0.85 if b < LAND else 0.0 if b < AGENT else 0.42 if b < ARCHIVE else 0.0 if b < LIGHTER else 0.8 if b < NAME - 0.5 else 0.62 if b < AAH - 0.5 else 1.0 if b < AAH + 1.5 else 0
    grow = min(1.0, 0.45 + b * 0.16) if b < 4 else 1
    if loud:
        beats.add(first, i * BEAT, 1.02 * loud * grow)
        beats.add(again, i * BEAT + 0.29, 0.72 * loud * grow)
        if b < 4 or HEART <= b < BACK or b >= AAH + 0.6:
            # Little else plays there, and the speaker of a phone has none of these lows. So they get overtones.
            for sound, late, gain in ((first, 0, 1.1), (again, 0.29, 0.84)):
                beats.add(band(np.tanh(5 * sound), 170, 900), i * BEAT + late, gain * loud * grow)

CHORDS = {
    "Dm": ("D2", ["D3", "A3", "D4", "F4", "E4"], ["D4", "F4", "A4", "D5", "E5", "A4", "F4", "A4"]),
    "Bb": ("Bb1", ["Bb2", "F3", "D4", "F4", "A4"], ["D4", "F4", "Bb4", "D5", "F5", "Bb4", "F4", "Bb4"]),
    "F": ("F2", ["F3", "C4", "F4", "A4", "G4"], ["C4", "F4", "A4", "C5", "F5", "A4", "F4", "A4"]),
    "C": ("C2", ["C3", "G3", "E4", "G4", "D5"], ["C4", "E4", "G4", "C5", "E5", "G4", "E4", "G4"]),
    "Gm": ("G1", ["G2", "D3", "Bb3", "D4", "F4"], ["D4", "G4", "Bb4", "D5", "G5", "Bb4", "G4", "Bb4"]),
    "A": ("A1", ["A2", "E3", "A3", "Db4", "E4"], ["Db4", "E4", "A4", "Db5", "E5", "A4", "E4", "A4"]),
}
# from bar, bars, chord
PLAN = [(8, 2, "Dm"), (10, 2, "Bb"), (12, 2, "F"), (14, 1.2, "C"), (15.2, 1.05, "Dm"), (16.25, 1.75, "F"), (18, 1.2, "Dm"), (19.2, 1.05, "Bb"), (20.25, 1, "C"), (21.25, 0.25, "F"),
        (24.5, 2, "F"), (26.5, 1.5, "Bb"), (28, 1, "C"), (29, 1.5, "Dm"), (30.5, 1, "Gm"), (31.5, 1.25, "Dm"), (32.75, 1.25, "A"), (34, 2, "Bb"), (36, 1.5, "F"), (37.5, 1.5, "C"), (39, 1.25, "Dm"), (40.25, 1.25, "Bb"), (41.5, 2, "F"), (43.5, 2, "C")]

# A low tone that opens while the app puts on weight.
t = seconds(bar(4) + 0.4)
low = sum(saw(note("D1") * d, t, p) for d, p in ((0.997, 0), (1.004, 0.4), (2.003, 0.2))) / 3
low = sweep(low, np.interp(np.linspace(0, 1, 80), [0, 0.6, 0.97, 1], [90, 210, 900, 200]), 1.3) * np.interp(t / bar(4), [0, 0.12, 0.97, 1.0, 1.05], [0, 0.35, 1, 0.3, 0])
music.add(low, 0, 0.62)
music.add(riser(bar(0.95)), bar(2.55), 0.34)
effects.add(boom(), plan["grow"], 0.86)
effects.add(boom(1.4), bar(4.02), 0.34)

# The scope comes down, and what is far away becomes clear.
soft.add(pad([note(n) for n in ("D3", "A3", "D4", "E4")], bar(3.4), 260, 1500, 1.4), plan["contact"], 0.62)
soft.add(whoosh(0.95, 180, 1500), bar(4.05), 0.6)
effects.add(splash(), plan["contact"], 0.62)
effects.add(boom(1.5), plan["contact"], 0.5)
for i, n in enumerate(["A4", "D5", "E5", "A5", "F5", "E5"]):
    soft.add(bell(note(n)), bar(4.75) + i * QUARTER * 1.5, 0.22, (-1) ** i * 0.4)
music.add(riser(plan["zoom"][1] - plan["zoom"][0] + 0.12), plan["zoom"][0] - 0.12, 0.62)
effects.add(boom(), plan["zoom"][1], 0.8)

for at, length, name in PLAN:
    root, chord, run = CHORDS[name]
    calm, last = AGENT <= at < ARCHIVE, at >= LIGHTER
    soft.add(pad([note(n) for n in chord], bar(length), 480 if calm else 620, 1300 if calm else 2300, 0.35), bar(at), 0.46 if calm else 0.52)
    # The chord changes with the cut. Where that is off the grid, the figure and the bass stay on it, or the bass comes before the kick.
    start = np.ceil(at * 16 - 1e-6) / 16
    for i in range(int(np.ceil((at + length) * 16 - 1e-6) - start * 16)):
        b = start + i / 16
        f = note(run[i % 8]) * (2 if (i // 8) % 4 == 3 else 1)
        # The figure thins out where something is to be read.
        if not calm or i % 4 == 0:
            loud = (0.20 if i % 4 == 0 else 0.125) * (0.7 if calm else 1.0) * (0.75 if last else 1)
            soft.add(pluck(f, 0.55 if calm or last else 0.6 + 0.4 * min(1, (b - 8) / 10)), bar(b), loud, 0.45 * np.sin(i * 1.7))
        if i % 2 == 0 and not calm:
            music.add(bass(note(root) * (2 if i % 16 in (6, 14) else 1), STEP * 1.85, 1.0 if not last else 0.7), bar(b), 0.42 if not last else 0.3)
    if calm:
        music.add(bass(note(root), bar(length) * 0.96, 0.6), bar(at), 0.34)

# The chord on which the beat is cut off closes, and the room has a bar to fall silent before the picture changes.
soft.add(pad([note(n) for n in CHORDS["F"][1]], bar(0.45), 420, 700, 0.02), bar(REST), 0.26)

kicks = []
for i in range(int(APP * 4), int(LIGHTER * 4)):
    b = i / 4
    # It comes back at the pace of the heart, and holds its breath before the landing.
    if AGENT <= b < ARCHIVE or REST <= b < BACK or (b < STORE and b >= BACK and i % 2) or LAND - 0.25 <= b < LAND:
        continue
    kicks.append(bar(b))
    beats.add(kick(), bar(b), 0.74)
    if i % 2 == 1 and b >= 10:
        effects.add(snap(), bar(b), 0.30, 0.08)
    for k in (1, 3):
        if b >= 9:
            effects.add(hat(0.035 if k == 1 else 0.06), bar(b) + k * STEP, 0.20 if k == 1 else 0.13, 0.25)
music.add(riser(bar(1.1)), bar(ARCHIVE - 1.1), 0.5)
effects.add(boom(), bar(ARCHIVE), 0.62)
for i, (n, at) in enumerate([("D5", 12), ("F5", 12.375), ("A5", 12.75), ("G5", 13.25), ("F5", 14), ("E5", 14.5), ("A5", 15.2), ("F5", 15.7), ("F5", 19.2), ("D5", 19.7), ("C6", 24.5), ("A5", 24.75), ("E5", 25.5), ("D5", 29), ("A5", 29.75), ("G5", 30.5), ("D5", 31),
                             ("A5", 31.5), ("F5", 32.25), ("E5", 32.75), ("Db5", 33.5), ("A5", 39), ("F5", 39.5), ("D5", 40.25), ("F5", 40.75), ("C6", 41.5), ("A5", 42.25), ("G5", 43.5), ("E5", 44.25)]):
    soft.add(bell(note(n), 1.9), bar(at), 0.27, 0.3 * (-1) ** i)
# Three things go, and come back: three notes down, and up again. Then three more go for good.
for at, figure in zip([*plan["trash"], plan["code"]], (("C6", "A5", "F5"), ("F5", "A5", "D6"), ("C6", "A5", "F5"))):
    soft.add(whoosh(0.7, 400, 3000), at - 0.12, 0.3)
    effects.add(boom(1.2), at, 0.34)
    for i, n in enumerate(figure):
        soft.add(bell(note(n), 1.3), at + i * STEP, 0.26, -0.3 + i * 0.3)
# The answer: how many functions run before the first tap.
music.add(riser(bar(0.45)), bar(BACK - 0.45), 0.30)
effects.add(boom(1.3), bar(BACK), 0.40)
# The others are lighter: the end of the figure that falls later, when Nimbus is lighter too.
for i, n in enumerate(["A5", "G5", "F5", "C5", "A4"]):
    soft.add(bell(note(n), 1.5), plan["others"] + i * BAR / 8, 0.30, -0.3 + i * 0.15)
# Two beats push the blood through the tube of the download, and it lands beside today's build.
for at in (GET, GET + 0.5):
    soft.add(whoosh(0.8, 220, 1500), bar(at), 0.40)
music.add(riser(bar(LAND - GET)), bar(GET), 0.55)
for i in range(6):
    effects.add(snap(), bar(GET + i / 8), 0.12 + 0.03 * i, 0.08)
effects.add(boom(), bar(LAND), 0.8)
effects.add(splash(), bar(LAND), 0.5)
# Lighter: a figure that falls.
for i, n in enumerate(["F6", "E6", "C6", "A5", "G5", "F5", "C5", "A4"]):
    soft.add(bell(note(n), 1.0), plan["slim"][0] + i * (plan["slim"][1] - plan["slim"][0]) / 8, 0.15, -0.5 + i / 7)
soft.add(whoosh(1.4, 500, 4200), plan["slim"][0] - 0.2, 0.4)

# The name.
end = plan["end"]
effects.add(boom(2.4), end, 0.82)
# It is over before the choir opens its mouth, which has the same notes.
soft.add(pad([note(n) for n in ("D2", "D3", "A3", "D4", "F4", "A4", "E5")], bar(AAH - NAME - 0.6), 900, 3400, 0.03), end, 0.86)
for i, n in enumerate(["D5", "A5", "D6", "E6"]):
    soft.add(bell(note(n), 2.6), end + i * STEP * 1.5, 0.26, -0.4 + i * 0.27)
music.add(bass(note("D2"), bar(2.4), 0.8), end, 0.5)
soft.add(aah([note(n) for n in ("D3", "A3", "D4", "F4", "A4")], 2.5), plan["aah"], 0.92)

# What the hands do.
for at in plan["clicks"]:
    effects.add(click(), at + 0.004, 0.62)
for at in plan["keys"]:
    # The beat plays over those in the App Store, and nothing over those of the agent.
    effects.add(key(), at + 0.004, (0.20 + rng.random() * 0.08) * (2.5 if at < bar(AGENT) else 1), rng.uniform(-0.2, 0.2))
for at in plan["lines"]:
    effects.add(key(), at, 0.32)
for i, at in enumerate(plan["done"]):
    soft.add(bell(note(["D5", "E5", "F5", "A5", "D6"][i]), 0.9), at, 0.24)
effects.add(boom(1.3), plan["lines"][-1], 0.5)
for at in plan["moves"]:
    effects.add(whoosh(0.62, 260, 1900), at, 0.21)

# The mix. -------------------------------------------------------------------------------------------------

# Everything gives way to the kick for a moment.
duck = np.ones(N)
for at in kicks:
    i, d = int(at * RATE), seconds(0.26)
    n = min(len(d), N - i)
    duck[i : i + n] = np.minimum(duck[i : i + n], 0.42 + 0.58 * (d[:n] / 0.26) ** 0.7)
music.x *= duck[:, None]
soft.x *= (0.35 + 0.65 * duck)[:, None]

# A dotted echo for what is soft, and a room for all of it.
delay = int(QUARTER * 0.75 * RATE)
echo = np.zeros_like(soft.x)
for k, g in ((1, 0.30), (2, 0.16), (3, 0.08)):
    side = soft.x[: N - delay * k]
    echo[delay * k :] += (side[:, ::-1] if k % 2 else side) * g
soft.x += band(echo, 350)
t = seconds(2.2)
room = np.stack([band(rng.normal(0, 1, len(t)), 240, 6200) * np.exp(-t * 3.1) * np.minimum(t * 90, 1) for _ in (0, 1)], 1)
room /= np.sqrt((room**2).sum(0))
wet = soft.x * 0.34 + effects.x * 0.20 + beats.x * 0.05
wet = np.stack([fftconvolve(wet[:, c], room[:, c])[:N] for c in (0, 1)], 1)
mix = beats.x * 0.70 + music.x * 0.46 + soft.x * 1.12 + effects.x * 0.86 + wet * 0.86
# Nothing below what a speaker can do, and the lows in the middle.
mix = band(mix, 26)
lows = band(mix, None, 130)
mix = mix - lows + lows.mean(1, keepdims=True)
mix *= np.interp(time, [0, 0.02, plan["length"] - 0.25, plan["length"]], [0, 1, 1, 0])[:, None]
mix = mix[: int(plan["length"] * RATE)]
# What sticks out is bent back, so that nothing goes over the top.
mix /= np.percentile(np.abs(mix), 99.7) * 1.25
mix = np.tanh(mix * 1.12)
mix *= 0.84 / np.abs(mix).max()
wavfile.write(sys.argv[2], RATE, (mix * 32767).astype(np.int16))
loud = lambda x: 10 * np.log10(np.mean(x**2) + 1e-12)
part = mix[int(bar(12) * RATE) : int(bar(20) * RATE)]
print(f"{sys.argv[2]}: {len(mix) / RATE:.2f} s, peak {np.abs(mix).max():.2f}; with the beat, " + ", ".join(f"{a or 0}-{b or 'up'} Hz {loud(band(part, a, b, 4)):.1f} dB" for a, b in ((None, 120), (120, 500), (500, 2500), (2500, None))))
