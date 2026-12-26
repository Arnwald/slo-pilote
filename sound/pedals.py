"""Runs the synthetic riff through the TS808 and HM-2 models as built (ladder positions, multiplexers included).

python3 pedals.py -> di.npy, ts.npy, hm.npy (48 kHz, volts) ; about one minute
"""
import os

import numpy as np

import chain
import riff

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    t, di = riff.riff()
    np.save(f"{HERE}/di.npy", di)
    ts, dt = chain.pedal_ts(di)
    np.save(f"{HERE}/ts.npy", ts)
    print("TS808 :", round(dt), "s ; crête", round(float(np.max(np.abs(ts))), 2), "V ; eff.", round(float(np.sqrt(np.mean(ts * ts))), 3), "V")
    hm, dt = chain.pedal_hm(di)
    np.save(f"{HERE}/hm.npy", hm)
    print("HM-2  :", round(dt), "s ; crête", round(float(np.max(np.abs(hm))), 2), "V ; eff.", round(float(np.sqrt(np.mean(hm * hm))), 3), "V")
