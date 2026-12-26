"""Levels of the TS808 and HM-2 models at the settings of the Line 6 reference preset.

Reference preset (Line 6 Helix, snapshot Rythm): Scream 808 Gain 0.10, Tone 0.90, Level 0.90 on path A;
Swedish Chainsaw Drive 0.60 (0.50 in other snapshots), Bass 1, Treble 1, Level 0.60 on path B; merge A 0 dB,
B -30 dB, polarity normal. Pot positions are converted with an audio (log) law for the TS drive and the levels,
linear for the HM-2 drive (the Boss D law is not documented).
TS tone: in ts.py the parameter runs from the bright end (0, wiper on the inverting input) to the dark end (1),
and nearly all the action of a linear 20 k pot sits in its first 2 k; the original G-law pot and the 16-step
ladder of steps.py both spread it evenly. Tone 0.90 is therefore taken as 10 % of the range below full bright:
step 2 of the ladder (127 ohm from the bright end), not tone=0.9 as in the first version of this script, which
was almost the dark end and made the TS 4 dB too quiet at 1 kHz.

python3 preset_levels.py   ->  output of each pedal at full level, and the HM-2 / TS ratio at the amp input
"""
import numpy as np

import json
import os

import hm2
import ts

STEPS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "steps.json")))
TONE = STEPS["ts_tone"]["cum"][2] / STEPS["ts_tone"]["cum"][-1]      # ladder step 2, from the bright end


def audio_law(x):
    """Fraction of the track between lug 1 and the wiper for an audio taper at rotation x."""
    return (10 ** (2 * x) - 1) / 99


def rms(t, y):
    """AC rms of y(t), weighted by time: the simulator takes more samples on the edges of a clipped wave."""
    dt = np.diff(t)
    w = np.concatenate([[dt[0]], dt[1:] + dt[:-1], [dt[-1]]]) / 2
    m = np.sum(w * y) / np.sum(w)
    return float(np.sqrt(np.sum(w * (y - m) ** 2) / np.sum(w)))


def dbu(v):
    return 20 * np.log10(v / 0.775)


if __name__ == "__main__":
    ts_level = 20 * np.log10(audio_law(0.90))       # TS level pot at 0.90
    hm_level = 20 * np.log10(audio_law(0.60))       # HM-2 level pot at 0.60
    merge_b = -30.0
    rel = merge_b + hm_level - ts_level
    print(f"TS level {ts_level:+.1f} dB, HM-2 level {hm_level:+.1f} dB, merge B {merge_b:+.0f} dB "
          f"-> HM-2 path {rel:+.1f} dB relative to the TS path (VCA A {ts_level:+.1f} dB, VCA B {merge_b + hm_level:+.1f} dB)")
    print("f (Hz)  input   HM-2 max   TS max   HM-2 / TS at the amp input")
    for f in (82.4, 110.0, 440.0, 1000.0):
        for a in (0.03, 0.1, 0.3):
            th, d = hm2.tran(f, a, probes=("out",), cycles=24, dist=0.55)
            tt, y = ts.tran(f, a, version="ts808", drive=audio_law(0.10), tone=TONE, level=1.0, cycles=24)
            h, t = dbu(rms(th, d["out"])), dbu(rms(tt, y))
            print(f"{f:7.1f} {a * 1000:4.0f} mV {h:+7.1f} dBu {t:+7.1f} dBu   {h - t + rel:+6.1f} dB")
