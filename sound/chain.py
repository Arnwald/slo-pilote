"""Signal chain for listening tests: DI -> TS808 and HM-2 models -> VCA mix -> head model -> speaker voltage.

All three circuits are simulated in ngspice from a file source; outputs are resampled to 48 kHz through a
192 kHz grid so that the harmonics created by the clipping stages do not fold back into the audio band.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np
from scipy.signal import resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
SPICE = os.path.join(HERE, "..", "spice")
TMP = tempfile.mkdtemp(prefix="slo_sound_")          # netlists, sources and raw outputs, removed after each run
sys.path.insert(0, SPICE)
import hm2      # noqa: E402
import slo      # noqa: E402
import ts       # noqa: E402

FS = 48000
STEPS = json.load(open(os.path.join(SPICE, "steps.json")))


def source(node, t, v, files):
    """XSPICE file source driving `node` (ngspice reads a PWL point list with a linear search, which makes a few
    seconds of audio take hours; the file source reads its samples in order). Returns the netlist lines."""
    path = tempfile.mktemp(suffix=".src", dir=TMP)
    np.savetxt(path, np.column_stack([t, v]), fmt="%.9g")
    files.append(path)
    k = len(files)
    return (f"afs{k} %v([{node}]) fsrc{k}\n.model fsrc{k} filesource (file=\"{path}\" amploffset=[0] amplscale=[1] "
            f"timeoffset=0 timescale=1 timerelative=false amplstep=false)")


def run(net, probes, tstop, maxstep, files=()):
    out = tempfile.mktemp(suffix=".dat", dir=TMP)
    vec = " ".join(p if p.startswith("v(") else f"v({p})" for p in probes)
    an = (f".control\nset wr_singlescale\nset wr_vecnames\ntran {maxstep:.6g} {tstop:.6g} 0 {maxstep:.6g}\n"
          f"wrdata {out} {vec}\n.endc")
    net = net.replace("__ANALYSIS__", an)
    cir = tempfile.mktemp(suffix=".cir", dir=TMP)
    open(cir, "w").write(net)
    t0 = time.time()
    r = subprocess.run(["ngspice", "-b", cir], cwd=SPICE, capture_output=True, text=True)
    os.remove(cir)
    for f in files:
        os.remove(f)
    if not os.path.exists(out):
        raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    d = np.loadtxt(out, skiprows=1)
    os.remove(out)
    return d[:, 0], {p: d[:, 1 + i] for i, p in enumerate(probes)}, time.time() - t0


def to48k(t, y, n, over=4):
    """Non-uniform simulator samples -> uniform grid at over x 48 kHz (linear) -> band-limited 48 kHz."""
    tu = np.arange(n * over) / (FS * over)
    yu = np.interp(tu, t, y)
    return resample_poly(yu, 1, over)[:n]


def pedal_ts(v, drive_pos=1, tone_pos=2):
    """TS808 as built: drive and tone on their ladders (positions), multiplexers included; level at maximum."""
    t = np.arange(len(v)) / FS
    cum = STEPS["ts_tone"]["cum"]
    net = ts.netlist(version="ts808", rdrv=STEPS["ts_drive"]["cum"][drive_pos], tone=cum[tone_pos] / cum[-1], level=1.0,
                     ron=50.0, r8=169.0, vin_spec="__SRC__", analysis="__ANALYSIS__")
    files = []
    net = net.replace("Vin in 0 __SRC__", source("in", t, v, files))
    tt, y, dt = run(net, ["out", "vb"], t[-1], 1 / (4 * FS), files)
    return to48k(tt, y["out"] - y["vb"], len(v)), dt


def pedal_hm(v, dist_pos=12):
    """HM-2 clone as built: Dist on its ladder, Color Mix at maximum (both), level at maximum."""
    t = np.arange(len(v)) / FS
    cum = STEPS["hm_dist"]["cum"]
    net = hm2.netlist(rpots={"dist": (cum[dist_pos], cum[-1] - cum[dist_pos])}, low=1.0, high=1.0, level=1.0,
                      ron=50.0, rgyr=270.0, r49=100.0, kb=330.0 / 270.0, vin_spec="__SRC__", analysis="__ANALYSIS__")
    files = []
    net = net.replace("Vin in 0 __SRC__", source("in", t, v, files))
    tt, y, dt = run(net, ["out"], t[-1], 1 / (4 * FS), files)
    return to48k(tt, y["out"], len(v)), dt


def amp(vin, post=None, pre_gain=1.0, probes=("sec", "pidr"), over=2, **kw):
    """Head model. vin: voltage at the grid of V1B (output of the mixer), 48 kHz. post: voltage of the return of
    path B after the preamp (RET_OUT), 48 kHz, or None: it enters the second cell of the gate VCA and adds to the
    preamp path at the current-to-voltage stage (U807B), which swings +/-13 V like the stage before it.
    pre_gain scales the preamp path between the masters and the make-up stage (U807A), which is what turning
    the master down does."""
    t = np.arange(len(vin)) / FS
    net = slo.netlist("mod", vin_spec="__SRC__", analysis="__ANALYSIS__", **kw)
    # a saturated high-gain preamp fed with a real signal costs about 250 times real time at the campaign's
    # tolerances; these looser ones cost a little less and change the output by about -28 dB (rms of the difference)
    tight = ".options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-5 gmin=1e-12 itl4=200"
    assert tight in net
    net = net.replace(tight, ".options method=gear reltol=5e-3 abstol=1e-8 vntol=1e-4 gmin=1e-12 itl4=200")
    files = []
    assert "Vin in 0 __SRC__" in net
    net = net.replace("Vin in 0 __SRC__", source("in", t, vin, files))
    if pre_gain != 1.0:
        rgin = "Rgin piin gin 10k"
        assert rgin in net
        net = net.replace(rgin, f"Egin gsc 0 piin 0 {pre_gain:.6g}\nRgin gsc gin 10k")
    if post is not None:
        clip = slo.GATE_CLIP
        gate = f"Bgate pidr 0 V = max(min(V(gvb), {clip:g}), -{clip:g})"
        assert gate in net
        net = net.replace(gate, source("hmp", t, post, files)
                          + f"\nBgate pidr 0 V = max(min(V(gvb) + V(hmp), {clip:g}), -{clip:g})")
    tt, y, dt = run(net, list(probes), t[-1], 1 / (over * FS), files)
    return {p: to48k(tt, y[p], len(vin), over=4) for p in probes}, dt
