"""Simulated listening test of the return of path B after the preamp (relay K801, schematic 0.4).

Variants (speaker voltage at the 4 ohm tap, 48 kHz, two seconds: ten sixteenth notes of the riff, then the chord):

  serre          TS808 alone into the head (VCA A at -4 dB), the HM-2 off
  preset         the starting mix: TS808 + HM-2 added before the head (VCA B at -46 dB)
  scie_pre       HM-2 alone before the head, at the level the TS path has there (VCA B at -17 dB)
  melange_pre    TS808 + HM-2 at equal levels before the head (VCA B at -17 dB), sum at the level of the TS alone
  scie           HM-2 alone entering after the preamp, at the gate VCA (K801 on), preamp silent
  melange        TS808 into the preamp + HM-2 after it, each at the level it has alone
  melange_inv    the same with the return inverted (relay K503)
  melange_eq     both paths 3.6 dB lower, so that the mix reaches the speaker at the level of one path alone
  melange_eq_inv the same, return inverted
  melange_eq-6   the return 6 dB below the preamp path, same level at the speaker

python3 pedals.py ; python3 render.py [names]  -> out/*.npy    (about 7 minutes per variant, 1 minute for scie)
python3 analyse.py ; python3 figure.py ; python3 master.py     -> tables, figure, WAV files
"""
import os
import sys

import numpy as np

import chain

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
AMP = dict(channel="od", gain_od=0.6, treble=0.6, mid=0.45, bass=0.45, presence=0.6, depth=0.5, depth_net="lin100k",
           clipper="10k", bypass="reduced", cc_v2a="2n2", master=0.25, load="spk")
GA = 10 ** (-4 / 20)
GB = 10 ** (-46 / 20)


def rms(x):
    return float(np.sqrt(np.mean(x * x)))


if __name__ == "__main__":
    # excerpt: the last ten sixteenth notes of the riff and one second of the chord left to ring
    i0, i1 = int(1.45 * chain.FS), int(3.45 * chain.FS)
    ts, hm = np.load(f"{HERE}/ts.npy")[i0:i1], np.load(f"{HERE}/hm.npy")[i0:i1]
    which = sys.argv[1:] or ["serre", "preset", "scie_pre", "melange_pre", "scie", "melange", "melange_inv",
                             "melange_eq", "melange_eq_inv", "melange_eq-6"]
    if "serre" in which:
        y, dt = chain.amp(GA * ts, **AMP)
        np.save(f"{OUT}/serre.npy", y["sec"]); np.save(f"{OUT}/serre_pidr.npy", y["pidr"])
        print("serre", round(dt), "s ; HP", round(rms(y["sec"]), 2), "V eff. ; déphaseur", round(rms(y["pidr"]), 3), "V eff., crête",
              round(float(np.max(np.abs(y["pidr"]))), 2), "V", flush=True)
    # 0 dB for the return: the level the preamp path has at the phase inverter (after the make-up stage)
    k = rms(np.load(f"{OUT}/serre_pidr.npy")) / rms(hm)
    print("niveau du retour pour 0 dB :", round(20 * np.log10(k), 1), "dB sur la sortie de la HM-2", flush=True)
    # EQ: both paths lowered by the same amount so that the mix reaches the speaker at about the level of each
    # path alone (the two add up partly in phase: 19.3 V for 13.0 V and 12.7 V)
    EQ = 0.66
    jobs = {"preset": (GA * ts + GB * hm, None, 1.0), "scie": (0 * ts, k * hm, 1.0), "melange": (GA * ts, k * hm, 1.0),
            "melange_inv": (GA * ts, -k * hm, 1.0), "melange_eq": (GA * ts, EQ * k * hm, EQ),
            "melange_eq_inv": (GA * ts, -EQ * k * hm, EQ), "melange_eq-6": (GA * ts, 0.4 * k * hm, 0.8)}
    # the HM-2 alone through the existing mixer, at the level the TS path has at the grid of V1B: what the Blend
    # knob gives today at its HM-2 end
    gpre = rms(GA * ts) / rms(hm)
    print("HM-2 seule avant le préampli : VCA B à", round(20 * np.log10(gpre), 1), "dB", flush=True)
    jobs["scie_pre"] = (gpre * hm, None, 1.0)
    # the two paths at equal level in the existing mixer, the sum brought back to the level of the TS path alone
    mix = GA * ts + gpre * hm
    jobs["melange_pre"] = (mix * rms(GA * ts) / rms(mix), None, 1.0)
    for name in which:
        if name == "serre":
            continue
        vin, post, pg = jobs[name]
        y, dt = chain.amp(vin, post=post, pre_gain=pg, **AMP)
        np.save(f"{OUT}/{name}.npy", y["sec"])
        print(name, round(dt), "s ; HP", round(rms(y["sec"]), 2), "V eff. ; déphaseur crête",
              round(float(np.max(np.abs(y["pidr"]))), 2), "V", flush=True)
