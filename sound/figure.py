"""Figure of the return of path B: what the HM-2 does to the speaker voltage, mixed before or after the preamp.

python3 figure.py -> out/retour_hm2.png (needs out/analyse.json, written by analyse.py)
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
GREY, BLUE, ORANGE, LIGHT = "#6B6B6B", "#1F5FA8", "#C8581A", "#7FA8D6"


def style():
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 7,
        "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left",
        "axes.titleweight": "regular", "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False,
        "savefig.dpi": 400, "savefig.bbox": "tight", "axes.linewidth": 0.8, "lines.linewidth": 1.4, "lines.markersize": 3.5,
        "pdf.fonttype": 42, "ps.fonttype": 42})


def xaxis(ax):
    ax.set_xscale("log")
    ax.set_xlim(68, 7400)
    ax.set_xticks([100, 200, 500, 1000, 2000, 5000])
    ax.set_xticklabels(["100", "200", "500", "1 k", "2 k", "5 k"])
    ax.minorticks_off()
    ax.set_xlabel("Fréquence (Hz)")
    ax.grid(axis="y", color="#DDDDDD", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)


def draw(part="riff"):
    style()
    r = json.load(open(f"{OUT}/analyse.json"))
    fc = r["serre"]["fc"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.9, 3.5), layout="constrained")

    a.plot(fc, r["serre"][part], color=GREY, marker="o", label="SLO seul (TS808 → préampli)")
    a.plot(fc, r["scie_pre"][part], color=ORANGE, marker="s", linestyle="--", label="HM-2 seule, avant le préampli")
    a.plot(fc, r["scie"][part], color=BLUE, marker="^", label="HM-2 seule, après le préampli")
    xaxis(a)
    a.set_ylabel("Tension au HP par bande\nd'une octave (dB re 1 V)")
    a.set_yticks([0, 5, 10, 15, 20])
    a.set_title("Avant le préampli,\nla HM-2 prend l'aigu du SLO")
    a.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncols=1, handlelength=3.4)

    def d(n):
        return [x - y for x, y in zip(r[n][part], r["serre"][part])]

    b.axhline(0, color="#333333", linewidth=0.8, zorder=1)
    b.plot(fc, d("preset"), color=GREY, marker="o", linestyle=":", label="avant, réglage de départ (VCA B à −46 dB)")
    b.plot(fc, d("melange_pre"), color=ORANGE, marker="s", linestyle="--", label="avant, à niveaux égaux")
    b.plot(fc, d("melange_eq"), color=BLUE, marker="^", label="après, à niveaux égaux")
    xaxis(b)
    b.set_ylabel("Écart au SLO seul (dB)")
    b.set_title("Après le préampli,\nle mélange garde le grave serré")
    b.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncols=1, handlelength=3.4)
    for ax, letter in ((a, "a"), (b, "b")):
        ax.text(-0.19, 1.2, letter, transform=ax.transAxes, fontsize=10, fontweight="bold", va="top")
        ax.margins(y=0.06)
    return fig


if __name__ == "__main__":
    fig = draw()
    fig.savefig(f"{OUT}/retour_hm2.png")
    print(f"{OUT}/retour_hm2.png")
