"""Draw figures/fig_core_map: the VR-1 C1-B core loading of the noise measurement, with the detector channels.

Layout follows the C1-B configuration map of 2026 and the OpenMC lattice used for the FOM (rows 8..1 top to bottom).
DET maps a channel to its label; edit it when the detector positions are confirmed.

Usage: python -B fig_core_map.py
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
C1B = [['w',   'w', 'w',     'w',  'w',   'w',  'w',   'w'],    # row 8
       ['w',   'w', 'v56',   'w',  'v32', 'w',  'w',   'w'],    # row 7
       ['M2',  'w', 'v12_6', '8',  'R1',  '8',  'w',   'M3'],   # row 6
       ['w',   'w', 'rt',    'B3', '8',   'E1', 'w',   'w'],    # row 5
       ['v56', 'w', 'v25_6', '8',  'B2',  '8',  'v32', 'w'],    # row 4
       ['w',   'w', 'v25_d', 'B1', 'd',   '8',  'w',   'w'],    # row 3
       ['M1',  'w', '6',     '8',  'R2',  '8',  'w',   'M4'],   # row 2
       ['w',   'w', 'w',     'w',  'w',   'w',  'w',   'w']]    # row 1
COLS = "ABCDEFGH"
DET = {"G4": "A", "C4": "B"}

FUEL6, FUEL8, DUMMY, CHAN, ROD, MON, DETC = "#cfe0f5", "#8fb6e6", "#eeeeee", "#9a9a9a", "#e4572e", "#5aa864", "#f2c12e"


def draw(ax):
    p = 1.0
    for r, row in enumerate(C1B):
        y = 7 - r
        for c, code in enumerate(row):
            x = c
            cx, cy = x + 0.5, y + 0.5
            name = f"{COLS[c]}{8 - r}"
            if code in ("8", "6", "v12_6", "v25_6") or code in ("R1", "R2", "E1", "B1", "B2", "B3"):
                fc = FUEL8 if code == "8" else FUEL6
                ax.add_patch(FancyBboxPatch((x + 0.07, y + 0.07), 0.86, 0.86, boxstyle="round,pad=0,rounding_size=0.08",
                                            fc=fc, ec="k", lw=0.8))
            if code in ("d", "rt", "v25_d"):
                ax.add_patch(FancyBboxPatch((x + 0.07, y + 0.07), 0.86, 0.86, boxstyle="round,pad=0,rounding_size=0.08",
                                            fc=DUMMY, ec="k", lw=0.8))
            if code in ("R1", "R2", "E1", "B1", "B2", "B3"):
                ax.add_patch(Circle((cx, cy), 0.2, fc=ROD, ec="k", lw=0.6))
                ax.text(cx, cy, code, ha="center", va="center", fontsize=7, weight="bold")
            if code == "v56":
                ax.add_patch(Circle((cx, cy), 0.40, fc=CHAN, ec="k", lw=0.7))
            if code == "v32":
                ax.add_patch(Circle((cx, cy), 0.24, fc=CHAN, ec="k", lw=0.7))
            if code in ("v25_6", "v25_d"):
                ax.add_patch(Circle((cx, cy), 0.17, fc=CHAN, ec="k", lw=0.7))
            if code == "v12_6":
                ax.add_patch(Circle((cx, cy), 0.08, fc=CHAN, ec="k", lw=0.6))
            if code == "rt":
                ax.add_patch(Rectangle((cx - 0.12, cy - 0.12), 0.24, 0.24, fc=CHAN, ec="k", lw=0.6))
            if code.startswith("M"):
                ax.add_patch(Circle((cx, cy), 0.40, fc=MON, ec="k", lw=0.7))
                ax.text(cx, cy, code, ha="center", va="center", fontsize=7, weight="bold")
            if name in DET:
                rad = {"v32": 0.24, "v25_6": 0.17, "v25_d": 0.17}[code]
                ax.add_patch(Circle((cx, cy), rad, fc=DETC, ec="k", lw=1.2))
                ax.text(cx + 0.30, cy + 0.30, DET[name], ha="center", va="center", fontsize=8, weight="bold")
    ax.add_patch(Rectangle((2.5, 0.05), 3.0, 0.9, fc="#c9b28f", ec="k", lw=0.8))
    ax.text(4.0, 0.5, "radial channel", ha="center", va="center", fontsize=8)
    for i in range(9):
        ax.plot([i, i], [0, 8], color="0.85", lw=0.5, zorder=0)
        ax.plot([0, 8], [i, i], color="0.85", lw=0.5, zorder=0)
    for c in range(8):
        ax.text(c + 0.5, 8.18, COLS[c], ha="center", va="center", fontsize=9)
        ax.text(-0.18, c + 0.5, str(c + 1), ha="center", va="center", fontsize=9)
    ax.set_xlim(-0.35, 8.05); ax.set_ylim(-0.05, 8.35); ax.set_aspect("equal"); ax.axis("off")


if __name__ == "__main__":
    plt.rcParams.update({"font.family": "serif", "font.serif": ["DejaVu Serif"]})
    fig, ax = plt.subplots(figsize=(4.4, 4.5), dpi=200)
    draw(ax)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(HERE, "figures", f"fig_core_map.{ext}"))
