"""Turns the simulated speaker voltages into files to listen to.

  out/wav/<name>_brut.wav   speaker voltage at the 4 ohm tap, 48 kHz, 32-bit float, 1.0 = 60 V: for your own IR
  out/wav/<name>.wav        the same through a made-up 4x12 curve, all clips at the same rms level, 16 bit
  out/wav/comparaison.wav   five clips in a row, 0.4 s apart (see ORDER)

The cabinet curve is not a measurement and not a model of any speaker: a 75 Hz high-pass, a little bump at
115 Hz, a dip at 420 Hz, a presence peak at 2.6 kHz and a steep fall above 5 kHz, which is the family of curves of
a closed 4x12 miked close. It is there so that the clips can be compared by ear, nothing more. The guitar is
synthetic too (riff.py).

python3 master.py -> WAV files
"""
import os

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter, sosfilt

FS = 48000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
NAMES = ("serre", "preset", "melange_pre", "scie_pre", "scie", "melange_eq", "melange_eq_inv", "melange_eq-6")
ORDER = ("serre", "melange_pre", "scie", "melange_eq", "melange_eq_inv")


def peaking(f0, q, gain_db):
    a = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / FS
    al = np.sin(w) / (2 * q)
    b = np.array([1 + al * a, -2 * np.cos(w), 1 - al * a])
    den = np.array([1 + al / a, -2 * np.cos(w), 1 - al / a])
    return b / den[0], den / den[0]


def cab(x):
    y = sosfilt(butter(2, 75 / (FS / 2), "high", output="sos"), x)
    for f0, q, g in ((115, 1.2, 3.0), (420, 1.0, -3.5), (2600, 1.4, 5.0), (4000, 2.5, 3.0)):
        b, a = peaking(f0, q, g)
        y = lfilter(b, a, y)
    y = sosfilt(butter(4, 5200 / (FS / 2), "low", output="sos"), y)
    return sosfilt(butter(2, 7000 / (FS / 2), "low", output="sos"), y)


if __name__ == "__main__":
    os.makedirs(f"{OUT}/wav", exist_ok=True)
    clips = {}
    for n in NAMES:
        p = f"{OUT}/{n}.npy"
        if not os.path.exists(p):
            continue
        v = np.load(p)
        wavfile.write(f"{OUT}/wav/{n}_brut.wav", FS, (v / 60.0).astype(np.float32))
        y = cab(v)
        y = y / np.sqrt(np.mean(y * y))
        y[:240] *= np.linspace(0, 1, 240)
        y[-960:] *= np.linspace(1, 0, 960)
        clips[n] = y
    gain = 0.97 / max(np.max(np.abs(y)) for y in clips.values())      # one gain for all: the rms levels stay equal
    for n, y in clips.items():
        wavfile.write(f"{OUT}/wav/{n}.wav", FS, np.round(y * gain * 32767).astype(np.int16))
        print(f"{n:15s} crête {20 * np.log10(np.max(np.abs(y)) * gain):6.1f} dBFS, eff. {20 * np.log10(gain):6.1f} dBFS")
    gap = np.zeros(int(0.4 * FS))
    seq = np.concatenate([np.concatenate([clips[n] * gain, gap]) for n in ORDER if n in clips])
    wavfile.write(f"{OUT}/wav/comparaison.wav", FS, np.round(seq * 32767).astype(np.int16))
    print("comparaison.wav :", " / ".join(n for n in ORDER if n in clips), f"({len(seq) / FS:.1f} s)")
