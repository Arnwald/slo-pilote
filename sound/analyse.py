"""Compares the renders: level of the speaker voltage (no cabinet) in bands one octave wide, centred every third
of an octave, for the riff part (muted notes and accents) and for the held chord.

Bands one octave wide and not a third: below 300 Hz the partials of a low E are further apart than a third of an
octave, so that narrower bands only tell which ones hold a partial.

python3 analyse.py -> tables on stdout, out/analyse.json
"""
import json
import os

import numpy as np

FS = 48000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
NAMES = ("serre", "preset", "melange_pre", "scie_pre", "scie", "melange", "melange_inv", "melange_eq", "melange_eq_inv",
         "melange_eq-6")
FC = 1000 * 2 ** (np.arange(-11, 9) / 3)          # 79 Hz to 6.3 kHz


def bands(x, width=1.0):
    """Levels of x in dB re 1 V rms in bands `width` octaves wide centred on FC (Hann window, power summed)."""
    n = len(x)
    w = np.hanning(n)
    sp = np.abs(np.fft.rfft(x * w)) ** 2 * 2 / (np.sum(w * w) * n)      # one-sided power per bin, V^2
    f = np.fft.rfftfreq(n, 1 / FS)
    h = 2 ** (width / 2)
    return np.array([10 * np.log10(sp[(f >= c / h) & (f < c * h)].sum() + 1e-15) for c in FC])


if __name__ == "__main__":
    res = {}
    for n in NAMES:
        p = f"{OUT}/{n}.npy"
        if not os.path.exists(p):
            continue
        v = np.load(p)
        half = len(v) // 2
        res[n] = {"fc": FC.tolist(), "riff": bands(v[:half]).tolist(), "ring": bands(v[half:]).tolist(),
                  "rms": float(np.sqrt(np.mean(v * v))), "rms_riff": float(np.sqrt(np.mean(v[:half] ** 2))),
                  "rms_ring": float(np.sqrt(np.mean(v[half:] ** 2))), "pk": float(np.max(np.abs(v)))}
    json.dump(res, open(f"{OUT}/analyse.json", "w"), indent=1)
    names = list(res)
    print("Tension au HP, V eff. (riff / accord tenu) et crête :")
    for n in names:
        r = res[n]
        print(f"  {n:15s} {r['rms']:6.2f}  ({r['rms_riff']:5.2f} / {r['rms_ring']:5.2f})  crête {r['pk']:5.1f} V  "
              f"{r['rms'] ** 2 / 4:5.1f} W sur 4 ohms")
    for part, title in (("riff", "Riff (notes étouffées et accents)"), ("ring", "Accord tenu")):
        print(f"\n{title} : niveau par bande d'une octave, dB re 1 V pour serre, écart à serre pour les autres")
        print("f (Hz)  " + "".join(f"{n[:13]:>14s}" for n in names))
        for i, f0 in enumerate(FC):
            ref = res["serre"][part][i]
            print(f"{f0:6.0f}  " + f"{ref:14.1f}" + "".join(f"{res[n][part][i] - ref:+14.1f}" for n in names[1:]))
