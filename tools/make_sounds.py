#!/usr/bin/env python3
"""Make the Purple Desserts sound effects (sounds/*.wav).

Every sound is built here from scratch with simple physical models (struck bells,
filtered noise, a brass tone), so there are no recordings with
someone else's copyright. Run: python3 tools/make_sounds.py [names...]
Every file is written as 24-bit PCM, 48,000 Hz, stereo.
Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU AGPL v3 or later.
"""
import math, os, random, struct, sys, wave

RATE = 48000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sounds")
rng = random.Random(7)  # fixed seed: the same sounds every time


def silence(sec):
    return [0.0] * int(RATE * sec)


def mix(dst, src, at=0.0, gain=1.0):
    start = int(at * RATE)
    if len(dst) < start + len(src):
        dst.extend([0.0] * (start + len(src) - len(dst)))
    for i, v in enumerate(src):
        dst[start + i] += v * gain
    return dst


def noise(sec):
    return [rng.uniform(-1, 1) for _ in range(int(RATE * sec))]


class Biquad:
    """Standard audio filter (RBJ cookbook)."""

    def __init__(self, kind, freq, q=0.707):
        w = 2 * math.pi * freq / RATE
        cw, alpha = math.cos(w), math.sin(w) / (2 * q)
        if kind == "low":
            b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        elif kind == "high":
            b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        else:  # band
            b = [alpha, 0, -alpha]
        a = [1 + alpha, -2 * cw, 1 - alpha]
        self.b = [x / a[0] for x in b]
        self.a = [a[1] / a[0], a[2] / a[0]]
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0

    def run(self, xs):
        out = []
        b0, b1, b2 = self.b
        a1, a2 = self.a
        for x in xs:
            y = b0 * x + b1 * self.x1 + b2 * self.x2 - a1 * self.y1 - a2 * self.y2
            self.x2, self.x1, self.y2, self.y1 = self.x1, x, self.y1, y
            out.append(y)
        return out


def filt(xs, kind, freq, q=0.707):
    return Biquad(kind, freq, q).run(xs)


def env_exp(xs, decay, attack=0.002):
    a = max(1, int(attack * RATE))
    return [v * min(1.0, i / a) * math.exp(-i / (decay * RATE)) for i, v in enumerate(xs)]


def bell(freq, sec, partials=((1, 1, 1), (2.76, .5, .45), (5.4, .25, .25), (8.93, .12, .15)), gain=1.0):
    """A struck metal or glass bar: a few inharmonic partials that ring and fade."""
    n = int(RATE * sec)
    out = [0.0] * n
    for ratio, amp, dec in partials:
        f = freq * ratio
        if f > RATE / 2.2:
            continue
        d = sec * dec
        for i in range(n):
            out[i] += amp * math.sin(2 * math.pi * f * i / RATE) * math.exp(-i / (d * RATE))
    a = int(0.001 * RATE)
    return [v * gain * min(1.0, i / a) for i, v in enumerate(out)]


def brass(notes, vib=5.0):
    """A muted trombone: a buzzy sawtooth with vibrato through a soft filter."""
    out = []
    phase = 0.0
    for freq, sec, wobble in notes:
        n = int(RATE * sec)
        for i in range(n):
            t = i / RATE
            f = freq * (1 + wobble * 0.03 * math.sin(2 * math.pi * vib * t) * min(1, t * 3))
            phase = (phase + f / RATE) % 1.0
            saw = 2 * phase - 1
            e = min(1.0, t / 0.04) * min(1.0, (sec - t) / 0.06)
            out.append(saw * e)
    out = filt(out, "low", 1400, 0.9)
    return filt(out, "low", 2200)


def norm(xs, peak=1.0):
    top = max(1e-9, max(abs(v) for v in xs))
    return [v * peak / top for v in xs]


def clap():
    """One hand clap: a burst of noise in the 1 to 2 kHz band."""
    c = env_exp(noise(0.06), 0.009, 0.0005)
    return norm(filt(c, "band", rng.uniform(900, 1700), 1.4))


def reverb(xs, wet=0.25, size=1.0):
    """Small room: a few comb filters and an all-pass."""
    tail = int(0.6 * RATE * size)
    src = xs + [0.0] * tail
    out = [0.0] * len(src)
    for delay_ms, fb in ((29.7, .78), (37.1, .76), (41.1, .74), (43.7, .72)):
        d = int(delay_ms * size * RATE / 1000)
        buf = [0.0] * d
        for i, v in enumerate(src):
            y = buf[i % d]
            buf[i % d] = v + y * fb
            out[i] += y * 0.25
    d = int(5 * RATE / 1000)
    buf = [0.0] * d
    for i, v in enumerate(out):
        y = buf[i % d]
        buf[i % d] = v + y * 0.5
        out[i] = y - v * 0.5
    return [a * (1 - wet) + b * wet for a, b in zip(src, out)]


def pan_mix(out, src, at=0.0, gain=1.0, pan=0.0):
    """Mix a mono sound into a stereo pair [left, right]; pan -1 is left, 1 is right."""
    a = (pan + 1) * math.pi / 4
    mix(out[0], src, at, gain * math.cos(a) * math.sqrt(2))
    mix(out[1], src, at, gain * math.sin(a) * math.sqrt(2))
    return out


def save(name, xs, level=0.85):
    """Write 24-bit, 48,000 Hz, stereo. xs is a mono list (centered) or a [left, right] pair."""
    if xs and isinstance(xs[0], list):
        left, right = xs
    else:
        left, right = xs, list(xs)
    n = max(len(left), len(right))
    left, right = left + [0.0] * (n - len(left)), right + [0.0] * (n - len(right))
    peak = max(1e-9, max(abs(v) for v in left + right))
    tail = min(n, int(0.01 * RATE))  # fade the very end so nothing clicks
    for k in range(tail):
        left[-1 - k] *= k / tail
        right[-1 - k] *= k / tail
    top = 8388607 * level / peak
    data = bytearray()
    for l, r in zip(left, right):
        data += struct.pack("<i", int(l * top))[:3] + struct.pack("<i", int(r * top))[:3]
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(3); w.setframerate(RATE)
        w.writeframes(bytes(data))
    print(f"{name}: {n / RATE:.2f} s", file=sys.stderr)


# ---------------------------------------------------------------- the sounds
def click():
    """A soft button press: a small wooden tap."""
    tap = env_exp(noise(0.04), 0.004, 0.0003)
    tap = filt(tap, "band", 2400, 3)
    body = env_exp(bell(900, 0.04, ((1, 1, 1),)), 0.01)
    return mix(tap, body, 0, 0.3)


def flip():
    """A card flipped over: a quick swish of air and a soft snap on the table."""
    n = int(0.11 * RATE)
    sw = noise(0.11)
    sw = [v * math.sin(math.pi * i / n) ** 2 for i, v in enumerate(sw)]
    lo, hi = Biquad("band", 1500, 1.2), []
    for i, v in enumerate(sw):  # sweep the band upward
        if i % 64 == 0:
            f = 1500 + 3500 * i / n
            new = Biquad("band", f, 1.2)
            new.x1, new.x2, new.y1, new.y2 = lo.x1, lo.x2, lo.y1, lo.y2
            lo = new
        hi.append(lo.run([v])[0])
    snap = filt(env_exp(noise(0.03), 0.003, 0.0002), "band", 3200, 2)
    return reverb(mix(hi, snap, 0.1, 1.4), 0.12, 0.5)


def match():
    """Two glasses clinking: a bright two-note chime."""
    out = bell(1318, 0.9, ((1, 1, .5), (2.32, .4, .3), (4.25, .2, .2)))
    mix(out, bell(1760, 0.9, ((1, 1, .5), (2.32, .4, .3), (4.25, .2, .2))), 0.11, 0.9)
    return reverb(out, 0.2)


def wrong():
    """Not a match: a soft, low wooden 'bonk bonk'."""
    def bonk(f):
        b = bell(f, 0.25, ((1, 1, .3), (1.5, .3, .15), (2.9, .15, .1)))
        knock = filt(env_exp(noise(0.03), 0.004), "low", 900)
        return mix(b, knock, 0, 0.6)
    out = bonk(330)
    mix(out, bonk(247), 0.17)
    return reverb(out, 0.15, 0.6)


def coin():
    """Coins dropping on the counter (Purple Decoration: a tip from a happy customer)."""
    out = []
    t = 0.0
    for k in range(3):
        f = rng.uniform(3600, 4400)
        c = bell(f, 0.35, ((1, 1, .4), (1.41, .6, .3), (2.2, .4, .2), (2.83, .3, .15)))
        mix(out, c, t, 0.8 - k * 0.2)
        t += rng.uniform(0.05, 0.09)
    return reverb(out, 0.15, 0.5)


def register():
    """A cash register: a key clunk, the drawer sliding out, the bell, and coins."""
    out = []
    clunk = filt(env_exp(noise(0.08), 0.012), "low", 600)
    mix(out, clunk, 0)
    drawer = filt(noise(0.25), "band", 700, 0.8)
    drawer = [v * (0.6 + 0.4 * math.sin(2 * math.pi * 30 * i / RATE)) * math.sin(math.pi * i / len(drawer))
              for i, v in enumerate(drawer)]
    mix(out, drawer, 0.06, 0.5)
    mix(out, bell(2093, 1.1, ((1, 1, .6), (2.0, .4, .4), (3.0, .2, .3), (4.17, .2, .2))), 0.2, 1.2)
    mix(out, coin(), 0.32, 0.5)
    return reverb(out, 0.2)


def whisk():
    """Mixing batter with a whisk."""
    out = []
    for k in range(5):
        s = noise(0.12)
        s = [v * math.sin(math.pi * i / len(s)) for i, v in enumerate(s)]
        s = filt(s, "band", 2500 + 400 * (k % 2), 1.5)
        mix(out, s, k * 0.11)
    return out


def bake():
    """Mixing, the oven door closing, and the oven timer bell."""
    out = whisk()
    door = filt(env_exp(noise(0.2), 0.05), "low", 250)
    mix(out, door, 0.6, 1.4)
    mix(out, bell(1568, 1.0, ((1, 1, .7), (2.76, .4, .4), (5.4, .2, .25))), 1.0, 0.9)
    return reverb(out, 0.18)


def perfect():
    """A happy customer: a sparkly chime and a few claps."""
    out = []
    for k, f in enumerate((1568, 1976, 2349, 3136)):
        mix(out, bell(f, 0.7, ((1, 1, .5), (2.76, .3, .3))), k * 0.07, 0.8)
    for k in range(6):
        mix(out, clap(), 0.35 + k * 0.13 + rng.uniform(-0.02, 0.02), 1.5)
    return reverb(out, 0.2)


def tick():
    """A kitchen clock ticking (Comfy Cakes timer)."""
    t = filt(env_exp(noise(0.03), 0.002, 0.0002), "band", 4000, 4)
    return mix(t, bell(2800, 0.03, ((1, 1, .2),)), 0, 0.2)


def applause(sec=2.6):
    out = silence(sec)
    t = 0.0
    while t < sec - 0.1:
        dens = math.sin(math.pi * min(1.0, t / sec + 0.08)) + 0.15
        mix(out, clap(), t, rng.uniform(0.4, 1.0))
        t += rng.uniform(0.004, 0.03) / dens
    n = len(out)
    return norm([v * min(1.0, (n - i) / (0.8 * RATE)) for i, v in enumerate(out)])


def win():
    """A short fanfare of bells, then applause from the customers."""
    out = []
    for k, f in enumerate((523, 659, 784)):
        mix(out, bell(f, 0.5, ((1, 1, .6), (2, .5, .5), (3, .25, .4), (4.2, .1, .3))), k * 0.13, 0.9)
    mix(out, bell(1047, 1.4, ((1, 1, .6), (2, .5, .5), (3, .25, .4), (4.2, .1, .3))), 0.39, 1.1)
    mix(out, applause(), 0.6, 1.8)
    return reverb(out, 0.2)


def lose():
    """A sad trombone: 'wah wah wah waaah'."""
    return reverb(brass([(233, .35, 0), (220, .35, 0), (208, .35, 0), (196, 1.1, 1)]), 0.18)


def levelup():
    """A rising glockenspiel and a shimmer: you unlocked a new level."""
    out = []
    for k, f in enumerate((784, 988, 1175, 1568, 1976, 2349)):
        mix(out, bell(f, 0.8, ((1, 1, .5), (2.76, .3, .3), (5.4, .1, .2))), k * 0.08, 0.8)
    sh = filt(noise(0.8), "high", 6000)
    sh = [v * math.sin(math.pi * i / len(sh)) * 0.3 for i, v in enumerate(sh)]
    mix(out, sh, 0.4)
    return reverb(out, 0.25)


def doorbell():
    """The shop door bell: ding-dong. Played when you sign in."""
    part = ((1, 1, .8), (2.0, .3, .5), (3.0, .15, .3))
    out = bell(659, 1.4, part)
    mix(out, bell(523, 1.6, part), 0.45)
    return reverb(out, 0.25)


def door():
    """The shop door closing. Played when you sign out."""
    out = filt(env_exp(noise(0.25), 0.06), "low", 220)
    latch = filt(env_exp(noise(0.03), 0.004), "band", 2500, 2)
    mix(out, latch, 0.05, 0.6)
    mix(out, bell(1046, 0.6, ((1, 1, .4), (2.0, .3, .3))), 0.08, 0.25)
    return reverb(out, 0.25)


def timeout():
    """Time is up: the customer sighs and the door closes."""
    sigh = filt(noise(0.6), "band", 900, 0.7)
    sigh = [v * math.sin(math.pi * i / len(sigh)) ** 2 for i, v in enumerate(sigh)]
    return mix(sigh, door(), 0.5, 0.8)


# ---- sounds for the dress up, trivia and word games (added in 2.1) ----
def rustle():
    """Fabric swishing: trying on a piece of clothing. Moves from left to right."""
    out = [[], []]
    for k in range(3):
        s = noise(0.16)
        s = [v * math.sin(math.pi * i / len(s)) ** 2 for i, v in enumerate(s)]
        s = filt(filt(s, "band", 3000 + 900 * k, 0.8), "high", 1200)
        pan_mix(out, s, k * 0.09, 1.0 - k * 0.15, -0.6 + 0.6 * k)
    return [reverb(out[0], 0.12, 0.5), reverb(out[1], 0.12, 0.55)]


def camera():
    """A camera shutter and a little flash whine: showing off the outfit."""
    out = [[], []]
    for at in (0.0, 0.07):
        c = filt(env_exp(noise(0.03), 0.004, 0.0002), "band", 3500, 2)
        pan_mix(out, c, at, 1.0, 0)
        pan_mix(out, filt(env_exp(noise(0.05), 0.012), "low", 700), at, 0.7, 0)
    n = int(0.6 * RATE)
    whine, ph = [], 0.0
    for i in range(n):
        ph += (3000 + 4000 * i / n) / RATE
        whine.append(math.sin(2 * math.pi * ph) * 0.12 * math.sin(math.pi * i / n))
    pan_mix(out, whine, 0.15, 1.0, 0.3)
    return [reverb(out[0], 0.15, 0.6), reverb(out[1], 0.15, 0.65)]


def sparkle():
    """Magic sparkles that twinkle across from side to side: a great outfit."""
    out = [[], []]
    notes = (2093, 2637, 3136, 2349, 3520, 4186, 2794, 3951)
    for k, f in enumerate(notes):
        pan_mix(out, bell(f, 0.6, ((1, 1, .4), (2.76, .3, .25))), k * 0.06, 0.7, math.sin(k * 1.7) * 0.9)
    sh = filt(noise(1.0), "high", 7000)
    sh = [v * math.sin(math.pi * i / len(sh)) * 0.25 for i, v in enumerate(sh)]
    pan_mix(out, sh, 0.05, 1.0, -0.3)
    pan_mix(out, filt(noise(1.0), "high", 7500), 0.05, 0.0, 0.3)
    return [reverb(out[0], 0.3), reverb(out[1], 0.3, 1.1)]


def ding():
    """A bright game show 'ding ding': a right answer."""
    out = [[], []]
    part = ((1, 1, .6), (2.0, .5, .4), (3.0, .3, .3), (4.2, .15, .2))
    pan_mix(out, bell(1318, 0.8, part), 0.0, 0.9, -0.25)
    pan_mix(out, bell(1760, 1.0, part), 0.14, 1.0, 0.25)
    return [reverb(out[0], 0.2), reverb(out[1], 0.2, 1.05)]


def buzz():
    """A soft game show buzzer: not the right answer."""
    n = int(0.55 * RATE)
    out, ph = [], 0.0
    for i in range(n):
        ph = (ph + 130 / RATE) % 1.0
        sq = 1.0 if ph < 0.5 else -1.0
        e = min(1.0, i / (0.01 * RATE)) * min(1.0, (n - i) / (0.06 * RATE))
        out.append(sq * e)
    out = filt(filt(out, "low", 900), "low", 1600)
    return reverb(out, 0.12, 0.6)


def tile():
    """A wooden letter tile set down on the board: a right letter."""
    out = [[], []]
    knock = filt(env_exp(noise(0.05), 0.006, 0.0003), "band", 1800, 2.5)
    body = env_exp(bell(620, 0.12, ((1, 1, .3), (2.4, .3, .15))), 0.03)
    pan_mix(out, mix(knock, body, 0, 0.5), 0, 1.0, 0.1)
    return [reverb(out[0], 0.1, 0.4), reverb(out[1], 0.1, 0.45)]


def tiles():
    """A handful of wooden letter tiles shaken and spilled: new letters."""
    out = [[], []]
    t = 0.0
    for k in range(14):
        knock = filt(env_exp(noise(0.04), 0.004, 0.0002), "band", rng.uniform(1400, 2600), 2.5)
        body = env_exp(bell(rng.uniform(500, 800), 0.08, ((1, 1, .3),)), 0.02)
        pan_mix(out, mix(knock, body, 0, 0.4), t, rng.uniform(0.4, 1.0), rng.uniform(-0.8, 0.8))
        t += rng.uniform(0.02, 0.06)
    return [reverb(out[0], 0.15, 0.5), reverb(out[1], 0.15, 0.55)]


def hint():
    """A soft harp-like rising chime: a hint."""
    out = [[], []]
    for k, f in enumerate((784, 988, 1175)):
        pan_mix(out, bell(f, 0.9, ((1, 1, .5), (2.0, .25, .3), (3.0, .1, .2))), k * 0.09, 0.7, -0.5 + 0.5 * k)
    return [reverb(out[0], 0.25), reverb(out[1], 0.25, 1.1)]


# ---- sounds for Purple Decoration (added in 2.3) ----
def squeeze():
    """A piping bag squeezed: a soft, wet hiss of icing that swells and fades, with a little pop at the end."""
    out = [[], []]
    n = int(0.55 * RATE)
    s = noise(0.55)
    s = [v * math.sin(math.pi * i / n) ** 1.5 for i, v in enumerate(s)]
    s = filt(filt(s, "band", 900, 1.2), "low", 2500)
    # the icing wobbles a little as it comes out
    s = [v * (0.75 + 0.25 * math.sin(2 * math.pi * 11 * i / RATE)) for i, v in enumerate(s)]
    pan_mix(out, s, 0, 1.0, -0.2)
    pop = filt(env_exp(noise(0.03), 0.006, 0.0004), "band", 1400, 3)
    pan_mix(out, mix(pop, env_exp(bell(380, 0.08, ((1, 1, .3),)), 0.02), 0, 0.5), 0.5, 0.6, 0.2)
    return [reverb(out[0], 0.1, 0.4), reverb(out[1], 0.1, 0.45)]


def sprinkle():
    """Sprinkles shaken from a jar: many tiny ticks pattering down, spread from left to right."""
    out = [[], []]
    t = 0.0
    for k in range(70):
        g = filt(env_exp(noise(0.012), 0.0015, 0.0001), "band", rng.uniform(4000, 9000), 3)
        pan_mix(out, g, t, rng.uniform(0.3, 1.0) * math.sin(math.pi * min(1, t / 0.6)) + 0.1, rng.uniform(-0.9, 0.9))
        t += rng.uniform(0.004, 0.012)
    return [reverb(out[0], 0.12, 0.4), reverb(out[1], 0.12, 0.45)]


def plop():
    """A candy set down on soft frosting: a small, round, soft thud."""
    out = [[], []]
    n = int(0.12 * RATE)
    body, ph = [], 0.0
    for i in range(n):
        ph += (520 - 300 * i / n) / RATE
        body.append(math.sin(2 * math.pi * ph) * math.exp(-i / (0.025 * RATE)))
    tap = filt(env_exp(noise(0.03), 0.004, 0.0003), "band", 2200, 2)
    pan_mix(out, mix(body, tap, 0, 0.25), 0, 1.0, 0.15)
    return [reverb(out[0], 0.12, 0.4), reverb(out[1], 0.12, 0.45)]


def spread():
    """A spatula spreading frosting: two smooth strokes, one each way."""
    out = [[], []]
    for k in range(2):
        s = noise(0.32)
        s = [v * math.sin(math.pi * i / len(s)) ** 2 for i, v in enumerate(s)]
        s = filt(filt(s, "band", 1600 + 500 * k, 0.9), "low", 3500)
        pan_mix(out, s, k * 0.3, 0.9, -0.5 + k)
    return [reverb(out[0], 0.1, 0.45), reverb(out[1], 0.1, 0.5)]


SOUNDS = dict(click=click, flip=flip, match=match, wrong=wrong, coin=coin, register=register,
              bake=bake, perfect=perfect, tick=tick, win=win, lose=lose, levelup=levelup,
              doorbell=doorbell, door=door, timeout=timeout,
              rustle=rustle, camera=camera, sparkle=sparkle, ding=ding, buzz=buzz,
              tile=tile, tiles=tiles, hint=hint,
              squeeze=squeeze, sprinkle=sprinkle, plop=plop, spread=spread)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in (sys.argv[1:] or SOUNDS):
        save(name, SOUNDS[name]())
