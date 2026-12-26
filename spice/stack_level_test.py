"""Why the tone stack runs 17.5 dB lower than in revision 0.3, and what it costs (see pots_stress.py).

  revision 0.3 : V3A cathode - 0.1 u - [220 k to ground] - 300 k (LDR "push" across) - 0.1 u - White CF grid (450 k bias)
  adopted      : V3A cathode - 22 n - Rser - [220 k to ground] - 390 k (LDR across) - 0.1 u - White CF grid
                 and gain G on the buffer of the gate VCA (U807A), between the masters and the phase inverter

The first coupling capacitor (C301) sees Rser more than before: left at 0.1 uF it would let through 2 dB more
at 5 Hz. 22 nF, with the 7 Hz corner of the gain stage (10.5 k and 2.2 uF), gives the response of revision 0.3
back down to 10 Hz.

The tone stack is linear, so only the level changes there; this script measures what is left of a difference
(small-signal response, level and distortion at the speaker) and recomputes the track loading of the pots.

python3 stack_level_test.py [Rser]  -> stack_level_<Rser>.txt
Rser = 1Meg is the adopted value (G = 1 + 68 k / 10.5 k, as built); another value is compared with its ideal gain.
"""
import os
import sys

import numpy as np

import pots_stress as ps
import sim
import slo

HERE = os.path.dirname(os.path.abspath(__file__))
RSER = sys.argv[1] if len(sys.argv) > 1 else "1Meg"
OLD = dict(stack_att=False, gate_buf=True)      # revision 0.3


class Forced:
    """Context: sim.tran / sim.ac build their netlists through slo.netlist; force some of its options."""

    def __init__(self, **opts):
        self.opts = opts

    def __enter__(self):
        self.orig = slo.netlist
        slo.netlist = lambda *a, **k: self.orig(*a, **dict(k, **self.opts))

    def __exit__(self, *exc):
        slo.netlist = self.orig


def db(x):
    return 20 * np.log10(abs(x))


def at(f, h, f0):
    return float(db(h[np.argmin(abs(f - f0))]))


if __name__ == "__main__":
    kw = dict(gain_od=0.7, master=0.3, depth=0.5, depth_net="lin100k", load="spk")
    L = []
    # 1. level at the tone stack input, push off and on
    lev = {}
    for push in (False, True):
        with Forced(**OLD):
            f, h0 = sim.ac("mod", "ts", 20, 20e3, 10, push=push, **kw)
        with Forced(rser=RSER):
            f, h1 = sim.ac("mod", "ts", 20, 20e3, 10, push=push, **kw)
        lev[push] = (at(f, h0, 1000), at(f, h1, 1000))
    att = lev[False][0] - lev[False][1]
    ideal = 10 ** (att / 20)
    G = slo.GATE_GAIN if RSER == "1Meg" else ideal
    NEW = dict(rser=RSER, gate_gain=G)
    L.append(f"Rser = {RSER}, R302 = 390k")
    L.append(f"Niveau à l'entrée du tone stack : {-att:.1f} dB sans poussée, {lev[True][1] - lev[True][0]:.1f} dB avec.")
    L.append(f"Poussée : +{lev[True][0] - lev[False][0]:.2f} dB en révision 0.3, +{lev[True][1] - lev[False][1]:.2f} dB ensuite.")
    L.append(f"Gain de rattrapage entre les masters et le déphaseur : x{ideal:.2f} (+{att:.1f} dB) dans l'idéal"
             + (f", x{G:.2f} câblé (68 k / 10,5 k, {db(G / ideal):+.2f} dB)." if RSER == "1Meg" else "."))
    # 2. the sound must not change: response and large-signal level at the speaker
    with Forced(**OLD):
        f, h0 = sim.ac("mod", "sec", 2, 20e3, 20, **kw)
    with Forced(**NEW):
        f, h1 = sim.ac("mod", "sec", 2, 20e3, 20, **kw)
    band = (f >= 40) & (f <= 10e3)
    d = db(h1[band]) - db(h0[band])
    L.append(f"Réponse au HP, 40 Hz à 10 kHz : écart de {d.min():+.2f} à {d.max():+.2f} dB.")
    low = (5, 10, 20, 30)
    L.append("Sous 40 Hz, selon C301 (écart en dB à " + ", ".join(f"{x} Hz" for x in low) + ") :")
    for c in ("0.1u", "22n", "15n"):
        with Forced(**dict(NEW, cw0=c)):
            f, hc = sim.ac("mod", "sec", 2, 20e3, 20, **kw)
        L.append(f"  {c:5s}" + " ".join(f"{at(f, hc, x) - at(f, h0, x):+6.2f}" for x in low)
                 + ("   (retenu)" if c == slo.CW0_ATT and RSER == "1Meg" else ""))
    for fr, amp in ((100.0, 0.3), (1000.0, 0.3), (1000.0, 0.05)):
        res = []
        for opts in (OLD, NEW):
            with Forced(**opts):
                t, y, _ = sim.tran("mod", 60 / fr, 1 / fr / 200, ["sec"], tstart=40 / fr, maxstep=1 / fr / 200,
                                   vin_spec=f"SIN(0 {amp} {fr})", **kw)
            h = sim.spectrum(t, y["sec"], fr, 8)
            res.append((h[0], float(np.sqrt(sum(a * a for a in h[1:])) / h[0])))
        L.append(f"  {fr:.0f} Hz, {amp} V : {res[0][0]:.2f} V crête et {100 * res[0][1]:.1f} % en révision 0.3, "
                 f"{res[1][0]:.2f} V et {100 * res[1][1]:.1f} % ensuite ({db(res[1][0] / res[0][0]):+.2f} dB)")
    # 3. track loading
    TR, BS, MD = np.meshgrid(ps.POS, ps.POS, ps.POS, indexing="ij")
    L.append("Charge des pistes (1 = à la limite) et tension de piste, pire cas sur toutes les positions :")
    for cfg, level, fr in (("preset", 0.3, 1000.0), ("preset", 0.3, 4000.0), ("poussé", 0.3, 100.0), ("poussé", 0.3, 1000.0),
                           ("poussé", 0.3, 4000.0)):
        row = []
        for opts in (OLD, NEW):
            with Forced(**opts):
                w = ps.amp_run(cfg, level, fr)
            r = ps.stack(fr, w["ts"], TR, BS, MD, ps.CONFIGS[cfg]["master"], 0.3)
            row.append({p: (float(v.max()), float(ld.max())) for p, (v, ld) in r.items()})
        L.append(f"  {cfg}, {fr:.0f} Hz : " + " ; ".join(
            f"{p} {row[0][p][1]:.1f} -> {row[1][p][1]:.2f} ({row[0][p][0]:.0f} -> {row[1][p][0]:.0f} V)"
            for p in ("Treble", "Bass", "Mid", "Master OD")))
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(HERE, f"stack_level_{RSER}.txt"), "w").write(txt + "\n")
