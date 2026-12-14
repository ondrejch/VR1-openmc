"""Regenerate figures/fig_alpha_vs_rod, figures/fig_reactivity_comparison, tables/fom_params.tex, and
tables/reactivity_comparison.tex.

Inputs typed in below:
  * Rossi-alpha (A x B, inner 100 us, outer 30 ms) and its jackknife uncertainty: tables/rossi_results.tex.
  * FOM k_eff, beta_eff, Lambda_eff (IFP, 10 generations): OpenMC 0.16.0, ENDF/B-VIII.0, core C1-B,
    R2 = 493 mm, E1 = 268 mm, safety rods withdrawn; 1e5 histories x 400 active batches, 50 inactive batches.
The channel-A count rates come from mode_analysis_results/<h>.json (live-time weighted over both modes).

The FOM eigenvalue reactivities carry a common offset Delta. Delta is fitted from the count rates alone:
with a fixed source and detector, r_A(h) |rho(h)| is constant, so rho_FOM(h) = Delta + c/r_A(h)
(weighted least squares in Delta and c, weights from the k_eff uncertainties).

Usage: python -B fig_alpha_rho.py
"""
import json
import os

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
H = np.array([0.0, 200.0, 350.0, 425.0])  # R1 position, mm

# Rossi-alpha, A x B, inner 100 us, outer 30 ms (tables/rossi_results.tex)
ALPHA_RAW = np.array([487.0, 293.0, 216.0, 210.0])
JACK_RAW = np.array([107.0, 56.0, 55.0, 29.0])
ALPHA_VETO = np.array([476.0, 300.0, 241.0, 251.0])
JACK_VETO = np.array([142.0, 58.0, 64.0, 34.0])
BAND_425 = (165.0, 242.0)  # alpha over outer limits 20-40 ms, raw B
ALPHA_MODE1_425, DALPHA_MODE1_425 = 302.0, 60.0

# FOM (OpenMC IFP)
K = np.array([0.9833983, 0.98480877, 0.98754069, 0.98923011])
DK = np.array([0.00015749, 0.00015911, 0.00015380, 0.00015128])
BETA = np.array([0.00772793, 0.00775211, 0.00780494, 0.00779989])
DBETA = np.array([0.00005212, 0.00005160, 0.00005414, 0.00005401])
LAM = np.array([48.5502, 48.6104, 48.4161, 48.3787]) * 1e-6
DLAM = np.array([0.0485, 0.0484, 0.0468, 0.0473]) * 1e-6
HIST = ["$10^5\\times400$"] * 4

RHO_FOM = (K - 1.0) / K
DRHO_FOM = DK / K**2
BOUND = BETA / LAM


def rate_A(h):
    r = json.load(open(os.path.join(HERE, "mode_analysis_results", f"{int(h)}.json")))["rates"]
    return (r["I"]["A"] * r["I"]["live_s"] + r["II"]["A"] * r["II"]["live_s"]) / (r["I"]["live_s"] + r["II"]["live_s"])


RATE = np.array([rate_A(h) for h in H])
X = np.c_[np.ones(4), 1.0 / RATE]
W = np.diag(1.0 / DRHO_FOM**2)
COV = np.linalg.inv(X.T @ W @ X)
DELTA, C_RATE = COV @ X.T @ W @ RHO_FOM
DDELTA = np.sqrt(COV[0, 0])
CHI2_RATE = float(((RHO_FOM - X @ np.array([DELTA, C_RATE])) ** 2 / DRHO_FOM**2).sum())
RHO_RATE = C_RATE / RATE                  # count-rate reactivity, scale fixed by the FOM worths
RHO_COR = RHO_FOM - DELTA                 # FOM with the common offset removed
ALPHA_FOM = (BETA - RHO_COR) / LAM

RHO_MEAS = BETA - ALPHA_RAW * LAM
DRHO_MEAS = np.sqrt(DBETA**2 + (JACK_RAW * LAM) ** 2 + (ALPHA_RAW * DLAM) ** 2)
RHO_BAND = (BETA[3] - BAND_425[1] * LAM[3], BETA[3] - BAND_425[0] * LAM[3])
RHO_MODE1 = BETA[3] - ALPHA_MODE1_425 * LAM[3]
DRHO_MODE1 = np.hypot(DBETA[3], DALPHA_MODE1_425 * LAM[3])

# offset from the Rossi-alpha reactivities alone, for comparison
D_A = RHO_FOM - RHO_MEAS
S_A = np.hypot(DRHO_MEAS, DRHO_FOM)
DELTA_A = (D_A / S_A**2).sum() / (1 / S_A**2).sum()
DDELTA_A = 1 / np.sqrt((1 / S_A**2).sum())
CHI2_A = float((((D_A - DELTA_A) / S_A) ** 2).sum())


def tables():
    pcm = lambda v: f"{v * 1e5:.0f}"
    L = ["\\begin{tabular}{rccccc}", "\\hline",
         "R1 (mm) & $k_\\mathrm{eff}$ & $\\beta_\\text{eff}$ (pcm) & $\\Lambda_\\text{eff}$ ($\\mu$s) & "
         "$\\beta_\\text{eff}/\\Lambda_\\text{eff}$ (s$^{-1}$) & histories \\\\", "\\hline"]
    for i, h in enumerate(H):
        L.append(f"{h:.0f} & ${K[i]:.5f} \\pm {DK[i]:.5f}$ & ${pcm(BETA[i])} \\pm {pcm(DBETA[i])}$ & "
                 f"${LAM[i] * 1e6:.2f} \\pm {DLAM[i] * 1e6:.2f}$ & {BOUND[i]:.1f} & {HIST[i]} \\\\")
    L += ["\\hline", "\\end{tabular}"]
    open(os.path.join(HERE, "tables", "fom_params.tex"), "w").write("\n".join(L) + "\n")
    L = ["\\begin{tabular}{rccccc}", "\\hline",
         "R1 (mm) & $\\rho_\\text{meas}$ & $\\rho_\\text{FOM}$ & $\\rho_\\text{FOM}-\\Delta$ & $\\rho_\\text{rate}$ & "
         "$\\rho_\\text{meas}-(\\rho_\\text{FOM}-\\Delta)$ \\\\", "\\hline"]
    for i, h in enumerate(H):
        d = RHO_MEAS[i] - RHO_COR[i]
        L.append(f"{h:.0f} & ${pcm(RHO_MEAS[i])} \\pm {pcm(DRHO_MEAS[i])}$ & ${pcm(RHO_FOM[i])} \\pm {pcm(DRHO_FOM[i])}$ & "
                 f"${pcm(RHO_COR[i])} \\pm {pcm(DRHO_FOM[i])}$ & ${pcm(RHO_RATE[i])}$ & "
                 f"${pcm(d)} \\pm {pcm(np.hypot(DRHO_MEAS[i], DRHO_FOM[i]))}$ \\\\")
    L += ["\\hline", "\\end{tabular}"]
    open(os.path.join(HERE, "tables", "reactivity_comparison.tex"), "w").write("\n".join(L) + "\n")


BLUE, ORANGE, GREEN = "#2a78d6", "#eb6a2e", "#2e9e5b"
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["DejaVu Serif"],
    "mathtext.fontset": "cm",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e6e6e6",
    "axes.axisbelow": True,
    "xtick.color": "#666666",
    "ytick.color": "#666666",
})
EB = dict(capsize=3, ms=6, lw=1.3, elinewidth=1.2)


def fig_alpha():
    fig, ax = plt.subplots(figsize=(4.3, 3.1), dpi=200)
    ax.fill_between([H[3] - 12, H[3] + 12], *BAND_425, color="#f4b6cc", alpha=0.55,
                    lw=0, label="425 mm: 20–40 ms fit windows")
    ax.plot(H, BOUND, "--", color="0.35", lw=1.2,
            label=r"$\beta_\mathrm{eff}/\Lambda_\mathrm{eff}$")
    ax.plot(H, ALPHA_FOM, "-", color="k", lw=1.4, marker="D", ms=4,
            label=r"FOM, offset $\Delta$ removed")
    ax.errorbar(H - 5, ALPHA_RAW, JACK_RAW, fmt="o-", color=BLUE, label="raw channel B", **EB)
    ax.errorbar(H + 5, ALPHA_VETO, JACK_VETO, fmt="s-", color=ORANGE, label="B with veto", **EB)
    ax.set_xlabel("R1 position (mm)")
    ax.set_ylabel(r"$\alpha$ (s$^{-1}$)")
    ax.set_ylim(0, 650)
    ax.legend(loc="upper right", fontsize=8, frameon=False)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(HERE, "figures", f"fig_alpha_vs_rod.{ext}"))
    plt.close(fig)


def fig_rho():
    fig, ax = plt.subplots(figsize=(4.3, 3.4), dpi=200)
    ax.axhline(0.0, ls="--", color="0.4", lw=1.0)
    ax.fill_between([H[3] - 12, H[3] + 12], RHO_BAND[0] * 1e5, RHO_BAND[1] * 1e5,
                    color="#b9d3f2", alpha=0.6, lw=0)
    ax.errorbar(H, RHO_FOM * 1e5, DRHO_FOM * 1e5, fmt="s--", color="0.55", mfc="none",
                label=r"FOM $\rho_\mathrm{FOM}$", **EB)
    ax.errorbar(H - 8, RHO_MEAS * 1e5, DRHO_MEAS * 1e5, fmt="o-", color=BLUE,
                label=r"measured (Rossi-$\alpha$)", **EB)
    ax.errorbar(H + 4, RHO_COR * 1e5, DRHO_FOM * 1e5, fmt="s-", color=ORANGE,
                label=r"$\rho_\mathrm{FOM}-\Delta$", **EB)
    ax.plot(H + 16, RHO_RATE * 1e5, "^", color=GREEN, ms=7, label="count rate")
    ax.set_xlabel("R1 position (mm)")
    ax.set_ylabel(r"$\rho$ (pcm)")
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(HERE, "figures", f"fig_reactivity_comparison.{ext}"))
    plt.close(fig)


if __name__ == "__main__":
    p = lambda a: np.round(np.asarray(a) * 1e5).astype(int)
    print("bound beta/Lambda", np.round(BOUND, 1), " beta pcm", p(BETA), " Lambda us", np.round(LAM * 1e6, 2))
    print("rho_FOM", p(RHO_FOM), "+-", p(DRHO_FOM), " worths 0-200, 200-350, 350-425, 0-425:",
          p(np.diff(RHO_FOM)), p(RHO_FOM[3] - RHO_FOM[0]), "+-",
          p(np.hypot(DRHO_FOM[1:], DRHO_FOM[:-1])))
    print(f"rate fit: Delta = {DELTA * 1e5:.0f} +- {DDELTA * 1e5:.0f} pcm, chi2 = {CHI2_RATE:.2f} (2 dof), residuals",
          p(RHO_FOM - X @ np.array([DELTA, C_RATE])), " rate ratios", np.round(RATE / RATE[0], 2))
    print("rho_rate", p(RHO_RATE), " rho_FOM - Delta", p(RHO_COR))
    print("rho_meas", p(RHO_MEAS), "+-", p(DRHO_MEAS), " band 425", p(RHO_BAND),
          f" Mode I 425: {RHO_MODE1 * 1e5:.0f} +- {DRHO_MODE1 * 1e5:.0f}")
    print("rho_meas - (rho_FOM - Delta)", p(RHO_MEAS - RHO_COR), " sigma", np.round((RHO_MEAS - RHO_COR) / S_A, 2),
          f" Mode I 425 diff {(RHO_MODE1 - RHO_COR[3]) * 1e5:.0f} ({(RHO_MODE1 - RHO_COR[3]) / np.hypot(DRHO_MODE1, DRHO_FOM[3]):.1f} sigma)")
    print(f"offset from Rossi-alpha alone: {DELTA_A * 1e5:.0f} +- {DDELTA_A * 1e5:.0f} pcm, chi2 {CHI2_A:.1f} (3 dof)")
    print("alpha_FOM (offset removed)", np.round(ALPHA_FOM, 1), " (alpha_raw - alpha_FOM)/jack",
          np.round((ALPHA_RAW - ALPHA_FOM) / JACK_RAW, 2))
    tables()
    fig_alpha()
    fig_rho()
