"""Voltage and track loading of the nine motorised pots of the amplifier.

ALPS RK168 limits: 50 V AC across a track and 0.05 W per track. A track that carries a current through only part
of its length (rheostat, or divider with a loaded wiper) must stay below the same power per unit length, so the
figure that matters is, for each segment of track between two terminals:

    loading = I_rms^2 x R_segment / (0.05 W x fraction of the track length)        (1 = at the rating)

The original SLO-100 has ordinary 0.25 W pots of 250 k to 1 M that do not care. Here the tone stack is divided by
10 and sits on a cathode follower that swings tens of volts, so its currents are ten times larger.

python3 pots_stress.py           -> pots_stress.json, pots_stress_result.txt     (about 35 minutes on one core)
python3 pots_stress.py part CFG  -> pots_stress.CFG.part.json, to run the two configurations side by side ;
python3 pots_stress.py merge     -> the same two files from the parts

The files pots_stress_rev03.* hold the same computation for revision 0.3 of the schematic, before the tone stack
was lowered by 17.5 dB (slo.netlist(stack_att=False)): the mid track carried ten times its rating.

1. Full non-linear model: sine at the grid of V1B (node "in", the output of the input box). 0.3 V peak is a hard
   attack with the reference preset (TS at -7 dBu, VCA A at -4 dB); 3 V peak is the most the input box can
   deliver (HM-2 at +3 dBu, VCA wide open). Gives the voltage waveform at the tone stack input and the stress of
   the gain, presence and depth pots.
2. Tone stack and masters: linear network, solved harmonic by harmonic from that waveform, for every position of
   treble, bass and mid (11 x 11 x 11), with the pots as fitted (100 k lin + 24.9 k, 100 k log, 10 k log + 3.3 k).
"""
import itertools
import json
import os

import numpy as np

import sim
import slo

HERE = os.path.dirname(os.path.abspath(__file__))
V_MAX, P_MAX = 50.0, 0.05
LEVELS = [0.1, 0.3, 1.0, 3.0]
FREQS = [100.0, 1000.0, 4000.0]
CONFIGS = {
    "preset": dict(gain_od=0.7, clipper="39k", extra=False, push=False, master=0.5),
    "poussé": dict(gain_od=1.0, clipper="4k4", extra=True, push=True, master=1.0),
}
POS = np.linspace(0, 1, 11)
taper = slo.log_taper


def amp_run(cfg, level, f, presence=0.9, depth=0.3):
    """Full model; returns the periodic waveforms needed (uniform grid, whole periods)."""
    kw = dict(CONFIGS[cfg], presence=presence, depth=depth, depth_net="lin100k", load="spk",
              master_n=CONFIGS[cfg]["master"])
    probes = ["ts", "v(odt)", "v(cnt)", "v(tw)", "v(pr)", "v(sec,nd)", "sec"]
    nper = max(4, int(round(0.02 * f)))
    tstop = 0.1
    t, y, _ = sim.tran("mod", tstop, 1 / f / 100, probes, tstart=tstop - (nper + 1) / f, maxstep=1 / f / 100,
                       vin_spec=f"SIN(0 {level} {f})", **kw)
    m = 256
    tu = t[-1] - nper / f + np.arange(nper * m) / (f * m)
    out = {p: np.interp(tu, t, y[p]).reshape(nper, m).mean(axis=0) for p in probes}
    return {p: v - v.mean() for p, v in out.items()}


def rms(v):
    return float(np.sqrt(np.mean(v * v)))


def stack(f0, vts, tr, bs, md, mv_od, mv_n, sel_od=True, att=1.0):
    """Tone stack and masters driven by the periodic voltage vts (one period, uniform). Positions are arrays
    broadcast together. Returns {pot: (track voltage rms, loading)}."""
    sp = np.fft.rfft(vts) / len(vts) * 2 / att
    kmax = min(len(sp) - 1, int(20e3 / f0))
    shape = np.broadcast(tr, bs, md, mv_od, mv_n).shape
    b = lambda x: np.broadcast_to(np.asarray(x, float), shape)
    tr, bs, md, mv_od, mv_n = b(tr), b(bs), b(md), b(mv_od), b(mv_n)
    clamp = lambda r: np.maximum(r, 1.0)
    # element: (node a, node b, resistance or None, capacitance or None, pot, fraction of track length)
    N = dict(tt=0, ta=1, tb=2, tm=3, tmw=4, tw=5, mw=6, mnw=7, pi=8)
    R = {
        "Rtru": ("tt", "tw", clamp(100e3 * (1 - tr)), "Treble", 1 - tr), "Rtrd": ("tw", "tb", clamp(100e3 * tr), "Treble", tr),
        "R318": ("tt", "tb", b(24.9e3), None, None),
        "Rbs": ("tb", "tm", clamp(100e3 * taper(bs)), "Bass", bs),
        "Rmdu": ("tm", "tmw", clamp(10e3 * (1 - taper(md))), "Mid", 1 - md), "Rmdd": ("tmw", "0", clamp(10e3 * taper(md)), "Mid", md),
        "R317": ("tm", "0", b(3.3e3), None, None),
        "Rmodu": ("tw", "mw", clamp(100e3 * (1 - taper(mv_od))), "Master OD", 1 - mv_od),
        "Rmodd": ("mw", "0", clamp(100e3 * taper(mv_od)), "Master OD", mv_od),
        "Rmnu": ("tw", "mnw", clamp(100e3 * (1 - taper(mv_n))), "Master Normal", 1 - mv_n),
        "Rmnd": ("mnw", "0", clamp(100e3 * taper(mv_n)), "Master Normal", mv_n),
        "Rl3": ("mw", "pi", b(1e3 if sel_od else 50e6), None, None), "Rl4": ("mnw", "pi", b(50e6 if sel_od else 1e3), None, None),
        "Rpi": ("pi", "0", b(1e6), None, None),
    }
    C = {"Ctr": ("ts", "tt", 5.6e-9), "Cbs": ("ta", "tb", 220e-9), "Cmd": ("ta", "tmw", 220e-9)}
    G = {"Rsl": ("ts", "ta", 4.7e3)}
    i2 = {k: np.zeros(shape) for k in R}        # sum over harmonics of |I|^2 / 2
    v2 = {p: np.zeros(shape) for p in ("Treble", "Bass", "Mid", "Master OD", "Master Normal")}
    for k in range(1, kmax + 1):
        w = 2 * np.pi * f0 * k
        Y = np.zeros(shape + (9, 9), complex)
        I = np.zeros(shape + (9,), complex)

        def stamp(a, c, y):
            for n1, n2 in ((a, c), (c, a)):
                if n1 in N:
                    Y[..., N[n1], N[n1]] += y
                    if n2 in N:
                        Y[..., N[n1], N[n2]] -= y
                    elif n2 == "ts":
                        I[..., N[n1]] += y * sp[k]
        for a, c, r, _, _ in R.values():
            stamp(a, c, 1.0 / r)
        for a, c, cap in C.values():
            stamp(a, c, 1j * w * cap)
        for a, c, r in G.values():
            stamp(a, c, 1.0 / r)
        V = np.linalg.solve(Y, I[..., None])[..., 0]
        vn = lambda n: 0.0 if n == "0" else V[..., N[n]]
        for name, (a, c, r, _, _) in R.items():
            i2[name] += np.abs((vn(a) - vn(c)) / r) ** 2 / 2
        for pot, (a, c) in {"Treble": ("tt", "tb"), "Bass": ("tb", "tm"), "Mid": ("tm", "0"), "Master OD": ("tw", "0"),
                            "Master Normal": ("tw", "0")}.items():
            v2[pot] += np.abs(vn(a) - vn(c)) ** 2 / 2
    rt = {"Treble": 100e3, "Bass": 100e3, "Mid": 10e3, "Master OD": 100e3, "Master Normal": 100e3}
    load = {p: np.zeros(shape) for p in rt}
    for name, (a, c, r, pot, frac) in R.items():
        if pot is None:
            continue
        seg = np.where(frac > 1e-6, i2[name] * r / (P_MAX * np.maximum(frac, 1e-6)), 0.0)
        load[pot] = np.maximum(load[pot], seg)
    return {p: (np.sqrt(v2[p]), load[p]) for p in rt}


def fmt_pos(idx, grids):
    return ", ".join(f"{n} {g.flat[idx]:.1f}" for n, g in grids)


def compute(cfgs):
    TR, BS, MD = np.meshgrid(POS, POS, POS, indexing="ij")
    rows = []
    for cfg, level, f in itertools.product(cfgs, LEVELS, FREQS):
        w = amp_run(cfg, level, f)
        row = {"cfg": cfg, "level": level, "f": f, "ts_pk": float(np.max(np.abs(w["ts"]))), "ts_rms": rms(w["ts"]),
               "sec_rms": rms(w["sec"]), "pots": {}}
        # gain pots: dividers with an unloaded wiper (470 k grid stoppers), the whole track carries V / 100 k
        for pot, p in (("OD Gain", "v(odt)"), ("Normal Gain", "v(cnt)")):
            row["pots"][pot] = {"v": rms(w[p]), "load": rms(w[p]) ** 2 / 100e3 / P_MAX}
        # presence (rheostat at 10 k of its 100 k track, beside 24.9 k) and depth (30 k of 100 k)
        ip = rms(w["v(pr)"]) / (100e3 * (1 - 0.9))
        row["pots"]["Presence"] = {"v": rms(w["v(pr)"]), "load": ip * ip * 100e3 / P_MAX}
        idp = rms(w["v(sec,nd)"]) / (100e3 * 0.3)
        row["pots"]["Depth"] = {"v": rms(w["v(sec,nd)"]), "load": idp * idp * 100e3 / P_MAX}
        res = stack(f, w["ts"], TR, BS, MD, CONFIGS[cfg]["master"], 0.3)
        for pot, (v, ld) in res.items():
            k = int(np.argmax(ld))
            row["pots"][pot] = {"v": float(v.max()), "load": float(ld.max()),
                                "at": fmt_pos(k, (("treble", TR), ("bass", BS), ("mid", MD)))}
        rows.append(row)
        print(cfg, level, f, "ts", round(row["ts_pk"], 1), "V crête ;",
              {p: (round(d["v"], 1), round(d["load"], 2)) for p, d in row["pots"].items()}, flush=True)
    return rows


ORDER = ["OD Gain", "Normal Gain", "Treble", "Bass", "Mid", "Master OD", "Master Normal", "Presence", "Depth"]
STACK = ("Treble", "Bass", "Mid", "Master OD", "Master Normal")


def report(rows):
    json.dump(rows, open(os.path.join(HERE, "pots_stress.json"), "w"), indent=1, ensure_ascii=False)
    old_path = os.path.join(HERE, "pots_stress_rev03.json")
    old = json.load(open(old_path)) if os.path.exists(old_path) else []
    lines = ["Pots motorisés ALPS RK168 : tension de piste (limite 50 V AC) et charge de piste (1 = 0,05 W ramené",
             "à la longueur de piste parcourue). Pire cas sur 100 Hz, 1 kHz et 4 kHz et sur toutes les positions du",
             "treble, du bass et du mid ; presence à 9/10, depth à 3/10. Entre parenthèses : la révision 0.3, avant",
             "l'abaissement du tone stack.", ""]
    for cfg in CONFIGS:
        for level in LEVELS:
            sub = [r for r in rows if r["cfg"] == cfg and r["level"] == level]
            osub = [r for r in old if r["cfg"] == cfg and r["level"] == level]
            if not sub:
                continue
            lines.append(f"{cfg}, {level:g} V crête sur la grille de V1B : entrée du tone stack "
                         f"{max(r['ts_pk'] for r in sub):.0f} V crête, {max(r['ts_rms'] for r in sub):.0f} V eff.")
            for pot in ORDER:
                v = max(r["pots"][pot]["v"] for r in sub)
                worst = max(sub, key=lambda r: r["pots"][pot]["load"])
                ld = worst["pots"][pot]["load"]
                flag = "  <-- hors limite" if v > V_MAX or ld > 1 else ""
                where = f"   ({worst['pots'][pot]['at']})" if "at" in worst["pots"][pot] and ld > 1 else ""
                was = ""
                if osub:
                    was = (f"   ({max(r['pots'][pot]['v'] for r in osub):.1f} V, "
                           f"{max(r['pots'][pot]['load'] for r in osub):.2f})")
                lines.append(f"  {pot:14s} {v:6.1f} V eff.   charge {ld:6.2f}{was}{flag}{where}")
            lines.append("")
    for name in CONFIGS:
        sub = [r for r in rows if r["cfg"] == name]
        if not sub:
            continue
        x = max(max(r["pots"][p]["load"] for p in STACK) for r in sub)
        v = max(max(r["pots"][p]["v"] for p in ORDER) for r in sub)
        lines.append(f"{name} : pire charge du tone stack et des masters {x:.2f}, pire tension de piste {v:.0f} V eff. "
                     f"sur les neuf pots.")
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(HERE, "pots_stress_result.txt"), "w").write(txt + "\n")


if __name__ == "__main__":
    import sys
    part = lambda c: os.path.join(HERE, f"pots_stress.{c}.part.json")
    if sys.argv[1:2] == ["part"]:
        json.dump(compute([sys.argv[2]]), open(part(sys.argv[2]), "w"), ensure_ascii=False)
    elif sys.argv[1:2] == ["merge"]:
        report([r for c in CONFIGS for r in json.load(open(part(c)))])
        for c in CONFIGS:
            os.remove(part(c))
    else:
        report(compute(list(CONFIGS)))
