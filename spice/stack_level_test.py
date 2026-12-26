"""Proposed remedy for the overloaded tone stack pots (see pots_stress.py): run the tone stack 13 to 18 dB lower
and make the level up after the masters, around the gate VCA (gain on its input buffer U807A).

  as drawn : V3A cathode - 0.1 u - [220 k to ground] - 300 k (LDR "push" across) - 0.1 u - White CF grid (450 k bias)
  proposed : V3A cathode - 0.1 u - Rser - [220 k to ground] - 390 k (LDR across) - 0.1 u - White CF grid
             and gain G between the masters and the phase inverter

The tone stack is linear, so only the level changes there; this script measures what is left of a difference
(small-signal response, level and distortion at the speaker) and recomputes the track loading of the pots.
Not applied to the schematic: it is a proposal.

python3 stack_level_test.py [Rser]  -> stack_level_<Rser>.txt     (Rser: 510k by default, 1Meg for more margin)
"""
import os

import numpy as np

import pots_stress as ps
import sim
import slo

HERE = os.path.dirname(os.path.abspath(__file__))
import sys

RSER, RWAT = (sys.argv[1] if len(sys.argv) > 1 else "510k"), "390k"


def patched(net, gain):
    """Insert the series resistor ahead of the attenuator and set the gain of the gate VCA stage."""
    out = []
    for line in net.splitlines():
        if line.startswith("Cw0 "):
            out += ["Cw0 k3a wx 0.1u", f"Rser wx w0 {RSER}"]
        elif line.startswith("Egate "):
            out.append(f"Egate pidr 0 piin 0 {gain:.5g}")
        else:
            out.append(line)
    return "\n".join(out)


class Fixed:
    """Context: sim.tran / sim.ac build their netlists through slo.netlist; wrap it for the proposed version."""

    def __init__(self, gain):
        self.gain = gain

    def __enter__(self):
        self.orig = slo.netlist
        slo.netlist = lambda *a, **k: patched(self.orig(*a, **dict(k, rwat=RWAT)), self.gain)

    def __exit__(self, *exc):
        slo.netlist = self.orig


def db(x):
    return 20 * np.log10(abs(x))


def at(f, h, f0):
    return float(db(h[np.argmin(abs(f - f0))]))


if __name__ == "__main__":
    kw = dict(gain_od=0.7, master=0.3, gate_buf=True, depth=0.5, depth_net="lin100k", load="spk")
    L = []
    # 1. level at the tone stack input, push off and on
    lev = {}
    for push in (False, True):
        f, h0 = sim.ac("mod", "ts", 20, 20e3, 10, push=push, **kw)
        with Fixed(1.0):
            f, h1 = sim.ac("mod", "ts", 20, 20e3, 10, push=push, **kw)
        lev[push] = (at(f, h0, 1000), at(f, h1, 1000))
    att = lev[False][0] - lev[False][1]
    G = 10 ** (att / 20)
    L.append(f"Niveau à l'entrée du tone stack : {-att:.1f} dB sans poussée, {lev[True][1] - lev[True][0]:.1f} dB avec.")
    L.append(f"Poussée : +{lev[True][0] - lev[False][0]:.2f} dB aujourd'hui, +{lev[True][1] - lev[False][1]:.2f} dB proposé.")
    L.insert(0, f"Rser = {RSER}, R302 = {RWAT}")
    L.append(f"Gain de rattrapage entre les masters et le déphaseur : x{G:.2f} (+{att:.1f} dB).")
    # 2. the sound must not change: response and large-signal level at the speaker
    f, h0 = sim.ac("mod", "sec", 20, 20e3, 20, **kw)
    with Fixed(G):
        f, h1 = sim.ac("mod", "sec", 20, 20e3, 20, **kw)
    band = (f >= 40) & (f <= 10e3)
    L.append(f"Réponse au HP, 40 Hz à 10 kHz : écart maximal {np.max(np.abs(db(h1[band]) - db(h0[band]))):.2f} dB.")
    for fr, amp in ((100.0, 0.3), (1000.0, 0.3), (1000.0, 0.05)):
        res = []
        for fixed in (False, True):
            run = lambda: sim.tran("mod", 60 / fr, 1 / fr / 200, ["sec"], tstart=40 / fr, maxstep=1 / fr / 200,
                                   vin_spec=f"SIN(0 {amp} {fr})", **kw)
            if fixed:
                with Fixed(G):
                    t, y, _ = run()
            else:
                t, y, _ = run()
            h = sim.spectrum(t, y["sec"], fr, 8)
            res.append((h[0], float(np.sqrt(sum(a * a for a in h[1:])) / h[0])))
        L.append(f"  {fr:.0f} Hz, {amp} V : {res[0][0]:.2f} V crête et {100 * res[0][1]:.1f} % aujourd'hui, "
                 f"{res[1][0]:.2f} V et {100 * res[1][1]:.1f} % proposé ({db(res[1][0] / res[0][0]):+.2f} dB)")
    # 3. track loading with the proposed level
    TR, BS, MD = np.meshgrid(ps.POS, ps.POS, ps.POS, indexing="ij")
    L.append("Charge des pistes (1 = à la limite) et tension de piste, pire cas sur toutes les positions :")
    for cfg, level, fr in (("preset", 0.3, 1000.0), ("preset", 0.3, 4000.0), ("poussé", 0.3, 100.0), ("poussé", 0.3, 1000.0),
                           ("poussé", 0.3, 4000.0)):
        row = []
        for fixed in (False, True):
            if fixed:
                with Fixed(G):
                    w = ps.amp_run(cfg, level, fr)
            else:
                w = ps.amp_run(cfg, level, fr)
            r = ps.stack(fr, w["ts"], TR, BS, MD, ps.CONFIGS[cfg]["master"], 0.3)
            row.append({p: (float(v.max()), float(ld.max())) for p, (v, ld) in r.items()})
        L.append(f"  {cfg}, {fr:.0f} Hz : " + " ; ".join(
            f"{p} {row[0][p][1]:.1f} -> {row[1][p][1]:.2f} ({row[0][p][0]:.0f} -> {row[1][p][0]:.0f} V)"
            for p in ("Treble", "Bass", "Mid", "Master OD")))
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(HERE, f"stack_level_{RSER}.txt"), "w").write(txt + "\n")
