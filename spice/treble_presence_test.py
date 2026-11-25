"""Treble and presence on the ALPS RK16812MG values still on sale: the 20 k lin is no longer made, the 100 k lin is.

Treble (divider in the scaled tone stack): a 100 k lin pot with a resistor Rp across its ends, against the
family of curves of the 20 k lin pot. For each position of the 100 k pot, finds the closest 20 k curve
(60 Hz - 6 kHz) at bass and mid on 5, then keeps that mapping and checks it at other bass / mid settings.

Presence (rheostat to ground in the feedback loop): 100 k lin across Rp covers exactly the same resistances
as the 20 k (0 to 100 k || Rp); only the position -> resistance law changes, which the motor control absorbs.
The script gives the treble lift at the speaker against the resistance, and the step in dB for a 0.5 %
positioning error of each pot.

python3 treble_presence_test.py
"""
import os
import subprocess
import tempfile

import numpy as np

import sim

HERE = os.path.dirname(os.path.abspath(__file__))


def log_taper(x):
    return (10 ** (2 * x) - 1) / 99


def stack(kind, x, bass=0.5, mid=0.5, rp=25e3):
    """Scaled tone stack fed by the White CF (150 ohm), loaded by the two masters (50 k)."""
    L = ["* stack", "V1 src 0 DC 0 AC 1", "Rsrc src ts 150",
         "Ctr ts tt 5.6n", "Rsl ts ta 4.7k", "Cbs ta tb 220n", "Cmd ta tmw 220n",
         f"Rbs tb tm {max(1, 100e3 * log_taper(bass))}",
         f"Rmu tm tmw {max(1, (1 - mid) * 2.5e3)}", f"Rmd tmw 0 {max(1, mid * 2.5e3)}", "Rload tw 0 50k"]
    if kind == "orig":
        L += [f"Rtru tt tw {max(1, (1 - x) * 20e3)}", f"Rtrd tw tb {max(1, x * 20e3)}"]
    else:
        L += [f"Rtru tt tw {max(1, (1 - x) * 100e3)}", f"Rtrd tw tb {max(1, x * 100e3)}", f"Rp tt tb {rp}"]
    out = tempfile.mktemp(suffix=".dat", dir=HERE)
    cir = tempfile.mktemp(suffix=".cir", dir=HERE)
    L += [".control", "set wr_singlescale", "ac dec 30 30 10k", f"wrdata {out} v(tw)", ".endc", ".end"]
    open(cir, "w").write("\n".join(L))
    subprocess.run(["ngspice", "-b", cir], capture_output=True)
    d = np.loadtxt(out)
    os.remove(out)
    os.remove(cir)
    return d[:, 0], 20 * np.log10(np.abs(d[:, 1] + 1j * d[:, 2]))


def treble():
    """For each position x of the 100 k pot (24.9 k across its ends), the closest 20 k curve t (shape only,
    level offset removed), the level offset and the remaining shape error; the mapping x -> t found at bass and
    mid on 5 is then checked at other settings."""
    rp = 24.9e3
    ts = np.linspace(0, 1, 81)
    f = stack("orig", 0.5)[0]
    sel = (f >= 60) & (f <= 6000)
    settings = ((0.5, 0.5), (0.2, 0.8), (0.8, 0.2), (1.0, 1.0), (0.0, 0.0))
    fam = {bm: {t: stack("orig", t, *bm)[1] for t in ts} for bm in settings}

    def fit(h, ref):
        d = (h - ref)[sel]
        off = float(np.mean(d))
        return off, float(np.max(np.abs(d - off)))

    print("Treble : 100 k lin avec 24,9 k entre les extrémités, contre le 20 k lin")
    print("  pos 100 k -> pos 20 k   niveau (dB)   forme à 5/5 (dB)   forme ailleurs (dB)")
    worst_shape, worst_other, worst_off = 0.0, 0.0, 0.0
    for x in np.linspace(0, 1, 21):
        h = stack("alt", x, rp=rp)[1]
        tb = min(ts, key=lambda t: fit(h, fam[(0.5, 0.5)][t])[1])
        off, sh = fit(h, fam[(0.5, 0.5)][tb])
        oth = max(fit(stack("alt", x, *bm, rp=rp)[1], fam[bm][tb])[1] for bm in settings[1:])
        worst_shape, worst_other, worst_off = max(worst_shape, sh), max(worst_other, oth), min(worst_off, off)
        print(f"  {x:4.2f} -> {tb:5.3f}   {off:+6.2f}   {sh:6.2f}   {oth:6.2f}")
    print(f"  forme : écart max {worst_shape:.2f} dB à 5/5, {worst_other:.2f} dB aux autres réglages ; "
          f"niveau : jusqu'à {worst_off:.2f} dB, à rattraper par le master")


def presence():
    rp = 24.9e3
    rs = np.array([0, 100, 250, 500, 1e3, 2e3, 4e3, 7e3, 10e3, 15e3, 19.9e3])
    lift = []
    for r in rs:
        p = 1 - r / 20e3
        f, H = sim.ac("mod", "sec", 300, 10e3, 20, drive_pi=True, load="spk", depth=0.5, depth_net="lin100k",
                      presence=float(max(p, 0.0)))
        db = 20 * np.log10(np.abs(H))
        lift.append(db[np.argmin(abs(f - 5000))] - db[np.argmin(abs(f - 500))])
    lift = np.array(lift)
    print("\nPresence : relief 5 kHz / 500 Hz au HP selon la résistance")
    for r, l in zip(rs, lift):
        print(f"  {r:7.0f} Ω  {l:+6.2f} dB")
    # position -> resistance for both pots, and the dB change for a 0.5 % positioning error
    for x in (0.0, 0.05, 0.25, 0.5, 0.75, 0.95):
        r20 = 20e3 * x
        r100 = (100e3 * x * rp) / (100e3 * x + rp) if x > 0 else 0.0
        x100 = None
        d20 = abs(np.interp(20e3 * min(x + 0.005, 1), rs, lift) - np.interp(r20, rs, lift))
        # 100 k position giving the same resistance r20, then its sensitivity
        if r20 < 100e3 * rp / (100e3 + rp):
            x100 = r20 * rp / (100e3 * (rp - r20)) if r20 > 0 else 0.0
            r_next = (100e3 * (x100 + 0.005) * rp) / (100e3 * (x100 + 0.005) + rp)
            d100 = abs(np.interp(r_next, rs, lift) - np.interp(r20, rs, lift))
            print(f"  20 k à {x:4.2f} ({r20:6.0f} Ω) = 100 k à {x100:5.3f} ; erreur pour 0,5 % de course : "
                  f"{d20:.2f} dB contre {d100:.2f} dB")


if __name__ == "__main__":
    treble()
    presence()
