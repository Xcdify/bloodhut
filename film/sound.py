"""The sound of the film, made from nothing but sums: python3 sound.py OUT.wav  (the times are those of film.mjs)

First comes the race, in which every sound falls when somebody is ready. While the hut is a drawing there is only a music box. When it becomes real the bass and the drums come in."""
import json, os, sys, numpy as np
from scipy.signal import fftconvolve, butter, sosfilt
from scipy.io import wavfile
SR, INTRO, END = 48000, 4.4, 28.4
here = os.path.dirname(os.path.abspath(__file__)); story = json.load(open(here + '/story.json')); speed = json.load(open(here + '/../bench/speed.json'))
LINES = [(.35, .2, .75), (1.35, .85, 2.35), (4.5, .75, 6.05), (9.1, 1.05, 10.45)]
RISE, BACK, FIRST, SLEEP, WAKE, ALL, WAVE, NAME = 5.35, 11.75, 13.35, 16.3, 18.75, 19.35, 20.75, 21.35
hundred = sorted(speed['100 at once, Linux: until the last'])[1] / 1000
rng = np.random.default_rng(1897)
mix = {k: np.zeros((int(END * SR), 2)) for k in ('dry', 'wet', 'music')}

def secs(n): return np.arange(int(n * SR)) / SR
shift = 0.
def put(x, at, gain=1., pan=0., bus='dry', send=0.):
    i = int((at + shift) * SR)
    if x.ndim == 1: x = np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414
    n = min(len(x), len(mix[bus]) - i)
    if n <= 0: return
    mix[bus][i:i + n] += x[:n] * gain
    if send: mix['wet'][i:i + n] += x[:n] * gain * send
def filt(x, f, kind, order=2): return sosfilt(butter(order, f, kind, fs=SR, output='sos'), x, axis=0)
def noise(d): return rng.standard_normal(int(d * SR))
def fade(x, a=.002, r=.01): n, m = int(a * SR), int(r * SR); x = x.copy(); x[:n] *= np.linspace(0, 1, n); x[-m:] *= np.linspace(1, 0, m); return x
def midi(n): return 440 * 2 ** ((n - 69) / 12)
def sweep(f0, f1, d, bend=1.): t = secs(d) / d; return np.sin(2 * np.pi * np.cumsum(f0 * (f1 / f0) ** (t ** bend)) / SR)

# --- instruments
def box(n, d=.9):  # a tooth of a music box
    t = secs(d); f = midi(n); return fade((np.sin(2 * np.pi * f * t) * np.exp(-t * 5) + .35 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 14) + .12 * np.sin(2 * np.pi * f * 6.2 * t) * np.exp(-t * 34)), .001, .1)
def wood(n, d=.4):  # a bar of a marimba
    t = secs(d); f = midi(n); return fade(np.sin(2 * np.pi * f * t) * np.exp(-t * 9) + .3 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 32) + filt(noise(d), [800, 3000], 'band') * np.exp(-t * 160) * .15)
def key(big=False):  # a key of a keyboard goes down
    d = .07; t = secs(d); x = filt(noise(d), [1600, 6000], 'band') * np.exp(-t * 210) + filt(noise(d), [250, 700], 'band') * np.exp(-t * (60 if big else 95)) * (1.3 if big else .7)
    return fade(x * rng.uniform(.8, 1.1))
def pad(notes, d, bright=1200):
    t = secs(d); x = sum(np.sin(2 * np.pi * midi(n) * m * (1 + c) * t + rng.uniform(0, 6)) * g for n in notes for m, g in ((1, 1), (2, .4), (3, .22), (4, .1)) for c in (-.0016, .0013)); return fade(filt(x, bright, 'low') / len(notes), min(.12, d / 4), min(.3, d / 3))
def bass(n, d=.42): t = secs(d); f = midi(n); return fade(np.tanh((np.sin(2 * np.pi * f * t) + .45 * np.sin(4 * np.pi * f * t) + .15 * np.sin(6 * np.pi * f * t)) * 1.4) * np.exp(-t * 3.2), .004, .06)
def kick(): d = .3; t = secs(d); return fade(np.tanh((sweep(150, 47, d, .33) * np.exp(-t * 11) + filt(noise(d), 2000, 'high') * np.exp(-t * 260) * .3) * 1.5))
def snap(): d = .18; t = secs(d); return fade(filt(noise(d), [1100, 4200], 'band') * (np.exp(-t * 170) + .5 * np.exp(-np.clip(t - .014, 0, 9) * 34) * (t > .014)))
def hat(): d = .05; t = secs(d); return fade(filt(noise(d), 7800, 'high') * np.exp(-t * 90))
def boom(): d = 1.4; t = secs(d); return fade(np.tanh((sweep(105, 33, d, .35) * np.exp(-t * 4) * 1.3 + filt(noise(d), 700, 'low') * np.exp(-t * 12) * .7) * 1.4), r=.3)
def whoosh(d, f0, f1, peak=.7):
    n, out, t = noise(d), np.zeros(int(d * SR)), secs(d) / d; f = f0 * (f1 / f0) ** t; edges = np.geomspace(min(f0, f1) * .7, max(f0, f1) * 1.4, 13)
    for a, b in zip(edges, edges[1:]): out += filt(n, [a, b], 'band', 1) * np.exp(-(np.log(f / np.sqrt(a * b)) / .33) ** 2)
    return fade(out * np.where(t < peak, (t / peak) ** 2, ((1 - t) / (1 - peak)) ** 1.5) * 2.2)

# --- the race: the result, back to the start, and then as long as it really takes
GO, BOAT, AGENT37 = 1.55, 1.13, 2.07
put(boom(), 0, .8, send=.35); put(pad((50, 57, 62, 66, 69), 1.35, 2200), 0, .42, send=.5)
for i, m in enumerate((74, 78, 81)): put(box(m), .03 + i * .09, .3, pan=-.3 + i * .3, send=.4)
put(whoosh(.36, 2400, 420, .5), 1.1, .5, send=.15)
put(wood(74, .3), GO, .4); put(box(86, 1.4), GO + .016, .62, pan=.05, send=.5); put(box(93, 1.2), GO + .016, .3, pan=.1, send=.5)
for i in range(1, 17): put(wood(62 if i % 4 else 66, .12), GO + i * .125, .13 if GO + i * .125 < GO + BOAT else .17, pan=-.15)
for at, n in ((GO + BOAT, 57), (GO + AGENT37, 50)): put(wood(n, .8), at, .6, pan=-.1, send=.35); put(kick(), at, .42)
put(whoosh(.5, 500, 2600, .8), INTRO - .4, .34, send=.2)
shift = INTRO

# --- hands on a keyboard, and answers
for (at, long, done), s in zip(LINES, story):
    n = len(s['cmd'])
    for i, c in enumerate(s['cmd']): put(key(c == ' '), at + long * i / n + rng.uniform(0, .008), .62, pan=rng.uniform(-.45, -.05), send=.05)
    real = at > RISE - 1.2
    if at < 4 or at > 7: put(key(True), max(at + long + .03, done - .1), .8, pan=-.2, send=.06)
    for j, m in enumerate((74, 81) if not real else (62, 69, 74)): put(box(m) if not real else wood(m, .6), done + j * .06, .34, pan=-.2 + j * .2, send=.35)

# --- the music, on beats of half a second from .35
B, G = .5, .35
beat = lambda k: G + k * B
CH = [(50, (62, 66, 69), (74, 78, 81, 78)), (45, (61, 64, 69), (73, 76, 81, 76)), (47, (59, 62, 66), (71, 74, 78, 74)), (43, (59, 62, 67), (71, 74, 79, 83))]
def chord(k): return CH[(k // 4) % 4]
for k in range(48):
    at = beat(k); root, triad, tune = chord(k)
    if at > WAVE - .1: break
    asleep = SLEEP - .1 < at < ALL - .1
    if asleep: continue
    full = at >= RISE + .95 and not BACK - .1 < at < FIRST - .1; crowd = at >= FIRST - .01
    for j in range(2):
        note = tune[(k * 2 + j) % 4]; put(box(note), at + j * B / 2, (.27 if not full else .13) * (1 if j == 0 else .8), pan=.35 * (-1) ** (k + j), bus='music', send=.3)
    if full:
        put(kick(), at, .5, bus='music'); put(hat(), at + B / 2, .12, pan=.25, bus='music')
        if k % 2: put(snap(), at, .22, bus='music', send=.15)
        put(bass(root - 12 if k % 4 != 3 else root - 5), at, .34, bus='music')
        if k % 4 == 0: put(pad(triad, 2.05, 1700 if crowd else 1200), at, .22, bus='music', send=.25)
        if crowd:
            for j in (1, 3): put(wood(triad[(k + j) % 3] + 12), at + j * B / 4, .16, pan=.5 * (-1) ** j, bus='music', send=.25)

# --- the hut becomes real
put(whoosh(1.15, 130, 1900, .87), RISE - .05, .75, send=.2)
put(boom(), RISE + 1., .85, send=.35); put(pad((50, 57, 62, 66, 69), 1.6, 2200), RISE + 1., .38, send=.5)
# --- the camera goes back, and there are a hundred
put(whoosh(1.5, 2200, 260, .35), BACK - .1, .36, send=.25); put(whoosh(.55, 300, 3000, .95), FIRST - .56, .4)
scale = [62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86, 88, 90, 93]
born = np.sort(.35 + .65 * rng.random(99)) * hundred
for i, b in enumerate(born): put(wood(scale[int(i / 99 * 13.99)], .3), FIRST + b, .15, pan=rng.uniform(-.85, .85), send=.3)
put(boom(), FIRST + hundred, .7, send=.35); put(pad((50, 57, 62, 66, 69, 74), 1.5, 2600), FIRST + hundred, .4, send=.5)
# --- they sleep: notes go down, and somebody snores
for i, m in enumerate((81, 78, 74, 69, 66, 62)): put(box(m, 1.3), SLEEP + .02 + i * .12, .26 - i * .02, pan=-.6 + i * .24, send=.6)
put(pad((38, 45, 50), WAKE - SLEEP - .1, 420), SLEEP + .1, .11, send=.3)
for at, lo, hi in ((SLEEP + .85, 240, 520), (SLEEP + 1.65, 520, 220)): put(filt(whoosh(.75, lo, hi, .55), 900, 'low'), at, .3, pan=.1, send=.3)
# --- one wakes up, and then the others
put(wood(86, .8), WAKE, .5, send=.55); put(box(74), WAKE + .07, .3, send=.5)
for i in range(40): put(wood(scale[2 + int(i / 40 * 11.99)], .25), ALL + .36 * i / 40, .12, pan=rng.uniform(-.8, .8), send=.3)
put(boom(), ALL, .35, send=.2)
# --- the red wave, and the name
put(whoosh(.8, 200, 2600, .8), WAVE - .1, .7, send=.2)
put(boom(), NAME, .95, send=.45); put(pad((38, 50, 57, 62, 66, 69, 74), 2.5, 2600), NAME, .55, send=.6)
for i, m in enumerate((74, 78, 81, 86)): put(box(m, 1.6), NAME + .05 + i * .125, .36, pan=-.4 + i * .27, send=.6)
put(wood(62, .8), NAME + 1.25, .3, send=.5); put(box(86, 1.4), NAME + 1.25, .2, send=.6)

# --- the room, and the balance
d = 1.7; t = secs(d); room = np.stack([filt(filt(noise(d), 200, 'high'), 5500, 'low') * np.exp(-t * 4) for _ in range(2)], 1); room[:int(.01 * SR)] = 0; room /= np.sqrt((room ** 2).sum(0))
wet = np.stack([fftconvolve(mix['wet'][:, c], room[:, c])[:len(mix['wet'])] for c in range(2)], 1)
# Keys must be heard, so the music makes way for them.
duck = np.ones(int(END * SR)); edge = int(.08 * SR)
for at, long, done in LINES: duck[int((INTRO + at) * SR):int((INTRO + at + long) * SR)] = .62
duck = np.convolve(duck, np.ones(edge) / edge, 'same')[:, None]
out = filt(mix['dry'] + mix['music'] * duck + wet * .5, 30, 'high')
out = np.tanh(out / np.percentile(np.abs(out), 99.8) * .8); tail = int(.5 * SR); out[-tail:] *= np.linspace(1, 0, tail)[:, None] ** 1.5
wavfile.write(sys.argv[1], SR, (out / np.abs(out).max() * .87 * 32767).astype(np.int16)); print(sys.argv[1], round(len(out) / SR, 2), 's')
