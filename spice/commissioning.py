"""Expected DC voltages for the first power-up (table "Mise en route" of the design document).

python3 commissioning.py  -> commissioning_result.txt

Two supply models: the simple one (509 V behind 45 ohm, operating point) and the real rectifier
(transformer, two diodes per leg, choke), averaged over the last 0.5 s of a 4 s transient at idle, as in psu_test.py.
The table of the document uses the real rectifier; the simple model reads 4 to 6 V higher on every rail.
"""
import os

import numpy as np

import op
import sim

HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = [  # label, nodes
    ("B+1 (plaques 6L6GC)", ["b1"]), ("B+2 (écrans)", ["b2"]), ("B+3 / B+4 / B+5", ["b3", "b4", "b5"]),
    ("Cellules buffer / White CF / étage sup.", ["bf", "bw", "bx"]),
    ("V1B plaque / cathode", ["p1b", "k1b"]), ("V1A plaque / cathode", ["p1a", "k1a"]),
    ("V2A plaque / cathode", ["p2a", "k2a"]), ("V2B (cold clipper) plaque / cathode", ["p2b", "k2b"]),
    ("V6 buffer grille / cathode", ["g6a", "k6a"]), ("V6 étage sup. plaque / cathode", ["p6b", "k6b"]),
    ("V3B plaque / cathode", ["p3b", "k3b"]), ("V3A cathode", ["k3a"]),
    ("White CF : plaque haute / sortie / cathode basse", ["pw1", "ts", "kw2"]),
    ("Déphaseur : plaques / cathodes / queue", ["p5b", "p5a", "pk", "pt"]),
    ("6L6GC : courant de cathode (mV sur 1 ohm)", ["ksa1", "ksa2", "ksb1", "ksb2"]),
]
NODES = [n for _, ns in ROWS for n in ns]
KW = dict(bias_offsets={"a1": 0, "a2": 0, "b1": 0, "b2": 0}, gate_buf=True, depth=0.5, depth_net="lin100k")


def fmt(v):
    return f"{v:.1f}" if abs(v) < 20 else f"{v:.0f}"


if __name__ == "__main__":
    ideal = op.op("mod", NODES, **KW)
    t, y, _ = sim.tran("mod", 4.0, 20e-6, NODES, tstart=3.5, maxstep=50e-6, psu="real", **KW)
    # time-weighted mean: the simulator's samples cluster around diode conduction, where B+1 is at its ripple peak
    real = {n: float(np.sum((y[n][1:] + y[n][:-1]) * np.diff(t)) / 2 / (t[-1] - t[0])) for n in NODES}
    d, n = max((abs(real[n] - float(np.mean(y[n]))), n) for n in NODES)
    print(f"Moyenne des échantillons bruts : jusqu'à {d:.1f} V d'écart ({n})")
    lines = [f"{'Point':50s} {'redresseur réel':>22s} {'source simple':>22s}"]
    for label, ns in ROWS:
        k = 1000.0 if ns[0].startswith("ks") else 1.0
        lines.append(f"{label:50s} {' / '.join(fmt(real[n] * k) for n in ns):>22s} "
                     f"{' / '.join(fmt(ideal[n] * k) for n in ns):>22s}")
    out = "\n".join(lines)
    print(out)
    open(os.path.join(HERE, "commissioning_result.txt"), "w").write(out + "\n")
