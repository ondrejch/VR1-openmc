# Noise analysis scripts

Analysis code for *Rossi-Alpha and Feynman-Alpha Analysis of VR-1
Approach-to-Criticality Data* (Gudala, Huml, Chvala). The scripts take
list-mode timestamp files from the two LND 25185 ³He channels (A at G4,
B at C4 in the C1-B core of 2026) recorded during the R1
approach-to-criticality run at 0, 200, 350, and 425 mm, and produce every
number in the paper: Rossi-α and Feynman-α decay constants and
amplitudes, the acquisition-mode split, and the reactivity comparison
against the OpenMC full-order model (FOM) in the parent of this folder.

Input files are not in git (they are ~10⁸ pulses per run): one CSV per
rod height and channel, named `*R1-<h>-<A|B>.csv`, holding integer
timestamps in 1 µs ticks, non-decreasing. Put them next to
`noise_analysis.py`.

Requires the `vr1-openmc` conda env (numpy, scipy, matplotlib).

## Pipeline

1. **`noise_analysis.py`** — Rossi-α (A×B cross-correlation) and
   Feynman-α (auto, cross, and adjacent-gate-difference estimators) per
   rod height, with delete-one-segment jackknife errors.
   ```
   python noise_analysis.py            # writes noise_outputs/
   python noise_analysis.py --veto     # noise_outputs_veto/, drops B double triggers
   ```
   Outputs: `alpha_summary.csv` (one row per height × estimator, with a
   quality `flag` column; only `ok` rows are plotted), `rossi_<h>.png`,
   `feynman_<h>.png`, `feynman_diff_<h>.png`, `alpha_vs_rod.png`.
   Channel B double-triggers ~23% of pulses at 12–13 µs; `--veto` removes
   them and first-order-corrects B's Feynman Y. The header comment block
   records the 2026-10-01 code review and the fixes applied.

2. **`mode_analysis.py`** — splits each record into the two acquisition
   modes the DAQ alternates between every 2.000 s (Mode I: B re-triggers
   at 12–13 µs, no A dead time; Mode II: ~25 µs dead time on both
   channels). The mode is read from the data itself (12–13 µs B-pair
   density in 20 ms bins). Pairs and gates never cross an interval edge.
   ```
   python mode_analysis.py height H --data DIR     # H in 0 200 350 425 -> mode_analysis_results/H.json
   python mode_analysis.py assemble --data DIR     # tables/*.tex, figures/fig_acq_modes.{pdf,png}
   ```
   `DIR` holds `noise_analysis.py` and the timestamp CSVs; results go to
   the working directory. The per-height JSONs are the source of the
   live-time-weighted count rates used in the reactivity comparison.

3. **`fig_alpha_rho.py`** — regenerates `fig_alpha_vs_rod` and
   `fig_reactivity_comparison` plus the FOM tables
   (`fom_params.tex`, `reactivity_comparison.tex`). Rossi results, FOM
   kinetics parameters, and count rates are read as documented in the
   file header (from `rossi_results.tex`, OpenMC IFP solves, and
   `mode_analysis_results/<h>.json`). The common FOM offset Δ = −945 ± 17
   pcm is fitted from the count rates. Usage: `python -B fig_alpha_rho.py`.

4. **`fig_core_map.py`** — draws the C1-B core map with the detector
   channels (`fig_core_map`). `DET` at the top maps channels to labels;
   edit it when detector positions are confirmed. Usage:
   `python -B fig_core_map.py`.

The paper sources, generated tables, and publication figures live in the
Overleaf project (git-overleaf remote `VR1-Noise`); the FOM itself is the
`vr1` package one directory up.
