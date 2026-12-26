"""Synthetic guitar DI for listening tests, by additive synthesis of string partials.

Each note is a sum of the partials of a stiff string plucked at one point and sensed by a bridge pickup:
amplitudes sin(n pi p) / n (pluck at p of the length) times |sin(n pi q)| (pickup at q), slightly inharmonic,
each decaying at its own rate (highs die first; palm muting shortens everything), plus a short pick click and
the resonance of a humbucker into a buffer. The riff: muted sixteenth notes on a low E with open power-chord
accents, then a power chord left to ring. It is not a recording; it gives the chain something guitar-like.
"""
import numpy as np
from scipy.signal import lfilter

FS = 48000
E2, B2, E3 = 82.41, 123.47, 164.81


def note(f0, dur, amp=1.0, mute=False, pick=0.12, pickup=0.075, seed=0, fmax=7000.0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(dur * FS)) / FS
    y = np.zeros_like(t)
    B = 1.2e-4 if f0 < 100 else 0.7e-4                  # inharmonicity (wound strings)
    t60_1 = 9.0 if f0 < 100 else 7.0                    # fundamental decay
    for n in range(1, int(fmax / f0) + 1):
        fn = n * f0 * np.sqrt(1 + B * n * n)
        if fn > fmax:
            break
        a = np.sin(n * np.pi * pick) / n * abs(np.sin(n * np.pi * pickup)) * n   # velocity pickup: x n
        t60 = t60_1 / (1 + (fn / 900.0) ** 1.3)
        if mute:
            t60 = 0.22 / (1 + (fn / 250.0) ** 1.6)
            a *= 1 / (1 + (fn / 1200.0) ** 2)
        y += a * np.exp(-6.91 * t / t60) * np.sin(2 * np.pi * fn * t + rng.uniform(0, 2 * np.pi) * 0.15)
    # pick click: 3 ms of band-passed noise
    nk = int(0.003 * FS)
    click = rng.normal(0, 1, nk) * np.hanning(nk)
    y[:nk] += 0.25 * np.max(np.abs(y)) * click * (0.4 if mute else 1.0)
    # 1 ms rise so that the note does not start with a step
    r = int(0.001 * FS)
    y[:r] *= np.linspace(0, 1, r)
    return amp * y / (np.max(np.abs(y)) + 1e-12)


def pickup_filter(y):
    w0 = 2 * np.pi * 3400 / FS
    q = 2.0
    al = np.sin(w0) / (2 * q)
    c = np.cos(w0)
    b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
    a = np.array([1 + al, -2 * c, 1 - al])
    return lfilter(b / a[0], a / a[0], y)


def riff(total=5.6):
    """Returns (t, v) in volts at the guitar output: about 0.3 V peak on the chords, 0.15 V on muted notes."""
    step = 0.1                                   # sixteenth note at 150 bpm
    y = np.zeros(int(total * FS))

    def add(sig, t0):
        i = int(t0 * FS)
        fade = int(0.004 * FS)                   # a new attack stops what was ringing
        y[i - fade:i] *= np.linspace(1, 0, fade)
        y[i:] = 0.0
        m = min(len(sig), len(y) - i)
        y[i:i + m] += sig[:m]

    def chord(dur, seed):
        return note(E2, dur, 1.0, seed=seed) + 0.85 * note(B2, dur, 1.0, seed=seed + 1) + 0.75 * note(E3, dur, 1.0, seed=seed + 2)

    pattern = "mmmCmmCmmmmCmmCmmmCmmCmC"          # m = muted low E, C = open E5 chord (accent)
    for k, c in enumerate(pattern):
        t0 = 0.05 + k * step
        if c == "m":
            add(0.5 * note(E2, step * 1.2, 1.0, mute=True, seed=k), t0)
        else:
            add(chord(step * 1.2, 100 + 3 * k) / 2.2, t0)
    t0 = 0.05 + len(pattern) * step
    add(chord(total - t0, 7) / 2.2, t0)
    y = pickup_filter(y)
    y *= 0.30 / np.max(np.abs(y))
    y[-int(0.02 * FS):] *= np.linspace(1, 0, int(0.02 * FS))
    return np.arange(len(y)) / FS, y


if __name__ == "__main__":
    import sys
    from scipy.io import wavfile
    t, y = riff()
    out = sys.argv[1] if len(sys.argv) > 1 else "di.wav"
    wavfile.write(out, FS, (y / 0.5 * 32767).astype(np.int16))
    print(out, len(y) / FS, "s ; crête", round(float(np.max(np.abs(y))), 3), "V ; eff.", round(float(np.sqrt(np.mean(y * y))), 3), "V")
