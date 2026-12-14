"""Acquisition-mode analysis of the VR-1 list-mode data (tables and figure for the noise section).

The pulse trains alternate between two acquisition modes with a 2.000 s period (about 1 s each):
  Mode I : channel B re-triggers 12-13 us after a large fraction of its pulses; channel A shows no
           measurable dead time.
  Mode II: no 12-13 us re-triggers; both channels show a dead time of about 25 us, a re-trigger
           excess at 30-46 us, and a deficit of A-B pairs at 20-40 us lags.
The mode is read from the data alone: the number of 12-13 us B pairs in 20 ms bins.  Each mode's
intervals lose GUARD_BINS bins (40 ms) at both ends; pairs and gates never cross an interval edge,
and the accidental level is computed per interval from that interval's own counts.

Usage (one height per call keeps each run short; then assemble):
    python mode_analysis.py height H --data DIR     # H in 0 200 350 425; writes mode_analysis_results/H.json
    python mode_analysis.py assemble --data DIR     # writes tables/*.tex and figures/fig_acq_modes.{pdf,png}
DIR holds noise_analysis.py and the timestamp-*.csv files.  Nothing is written to DIR.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'mode_analysis_results')
HEIGHTS = (0, 200, 350, 425)
DT_WIN = 20_000          # us, bin for the mode detection
GUARD_BINS = 2           # 40 ms guard at each end of every mode interval
NG = 10                  # jackknife groups
OUTERS = (20_000, 30_000, 40_000, 100_000)
VETO = [(12, 13)]


def load_module(data):
    sys.dont_write_bytecode = True
    sys.path.insert(0, data)
    import noise_analysis as na
    return na


def double_triggers(b):
    return b[np.searchsorted(b, b - 12, 'right') > np.searchsorted(b, b - 13, 'left')]


def modes(a, b):
    """Mode-I flags per 20 ms bin, the intervals (start, end, is_mode_I) with guards, and T0."""
    T0, T1 = max(a[0], b[0]), min(a[-1], b[-1])
    nb = int((T1 - T0) // DT_WIN)
    cnt = np.bincount((double_triggers(b) - T0) // DT_WIN, minlength=nb)[:nb]
    thr = np.sqrt(max(np.percentile(cnt, 90), 1) * max(np.percentile(cnt, 10), 0.05))
    on = cnt > thr
    runs = np.split(np.arange(nb), np.flatnonzero(np.diff(on.astype(int))) + 1)
    iv = [(T0 + (r[0] + GUARD_BINS) * DT_WIN, T0 + (r[-1] + 1 - GUARD_BINS) * DT_WIN, bool(on[r[0]]))
          for r in runs if len(r) > 2 * GUARD_BINS + 1 and r[0] > 0 and r[-1] < nb - 1]
    starts = np.array([T0 + r[0] * DT_WIN for r in runs if on[r[0]] and r[0] > 0])
    return T0, nb, cnt, on, iv, starts


def seg_corr(x, y, s, e, dt, K, auto):
    k = np.arange(-K, K + 1)
    n = (e - s) // dt
    N = 1 << int(np.ceil(np.log2(2 * n)))
    xs = x[np.searchsorted(x, s):np.searchsorted(x, s + n * dt)] - s
    ys = y[np.searchsorted(y, s):np.searchsorted(y, s + n * dt)] - s
    hx = np.bincount(xs // dt, minlength=n).astype(float)
    hy = hx if auto else np.bincount(ys // dt, minlength=n).astype(float)
    cc = np.fft.irfft(np.conj(np.fft.rfft(hx, N)) * np.fft.rfft(hy, N), N)[k % N]
    L = n * dt
    return np.rint(cc), len(xs) * len(ys) / L**2 * dt * np.clip(L - np.abs(k * dt), 0, None)


def rossi_fit(na, tau, C, A, lo, hi, auto):
    m = (np.abs(tau) >= lo) & (np.abs(tau) <= hi) & ((tau > 0) if auto else True)
    p, e, chi2, fl = na.fit_curve(na.rossi_model, tau[m], (C / A)[m],
                                  (np.sqrt(np.maximum(C, 1.0)) / A)[m], [0.01, 300., 1.0])
    return p, e, chi2, fl


def jack(values):
    v = np.asarray(values)
    return float(np.sqrt((len(v) - 1) / len(v) * ((v - v.mean())**2).sum()))


def rossi_grouped(na, Cg, Ag, tau, lo, hi, auto):
    C, A = Cg.sum(0), Ag.sum(0)
    p, e, chi2, fl = rossi_fit(na, tau, C, A, lo, hi, auto)
    jj = [rossi_fit(na, tau, C - Cg[q], A - Ag[q], lo, hi, auto)[0][1] for q in range(len(Cg))]
    return dict(alpha=float(p[1]), formal=float(e[1]), jack=jack(jj), chi2=float(chi2), flag=fl,
                A_over_C=float(p[0] / p[2]), C0=float(p[2]))


def next_interval_ratio(t, state, rate, lo, hi):
    d = np.diff(t)
    st = state[:-1]
    out = {}
    for s, lab in ((True, 'I'), (False, 'II')):
        dd = d[st == s]
        exp = np.exp(-rate[lab] * lo) - np.exp(-rate[lab] * hi)
        out[lab] = float(np.mean((dd >= lo) & (dd < hi)) / exp)
    return out


def height(na, h):
    a, b = na.load(h, 'A'), na.load(h, 'B')
    bv = na.veto_double_triggers(b, VETO)
    T0, nb, cnt, on, iv, starts = modes(a, b)
    res = {'height_mm': h, 'n_intervals': {'I': sum(v[2] for v in iv), 'II': sum(not v[2] for v in iv)},
           'period_s': float(np.median(np.diff(starts)) / 1e6),
           'mode_I_fraction': float(on.mean())}
    # rates and double-trigger fraction per mode (guarded intervals)
    rates = {}
    for lab, flag in (('I', True), ('II', False)):
        sel = [(s, e) for s, e, o in iv if o == flag]
        live = sum(e - s for s, e in sel) / 1e6
        n = {nm: sum(np.searchsorted(t, e) - np.searchsorted(t, s) for s, e in sel)
             for nm, t in (('A', a), ('B', b), ('Bv', bv))}
        rates[lab] = {'live_s': live, 'A': n['A'] / live, 'B': n['B'] / live, 'Bv': n['Bv'] / live,
                      'dt_fraction': 1 - n['Bv'] / n['B']}
    res['rates'] = rates
    # slow-noise diagnostics per mode: spread of interval totals and mean periodogram excess at 4-8 Hz (first 0.8 s of each interval)
    M = 800
    fr = np.fft.rfftfreq(M, 1e-3)
    band = (fr >= 3.7) & (fr <= 8.0)
    win = np.hanning(M)
    U = (win**2).sum()
    slow = {}
    for lab, flag in (('I', True), ('II', False)):
        sel = [(s, e) for s, e, o in iv if o == flag and e - s >= M * 1000]
        tot = {'A': [], 'Bv': []}
        P = {'A': 0, 'Bv': 0, 'x': 0}
        mean = {'A': 0, 'Bv': 0}
        for s, e in sel:
            H = {}
            for nm, t in (('A', a), ('Bv', bv)):
                x = t[np.searchsorted(t, s):np.searchsorted(t, s + M * 1000)] - s
                c = np.bincount(x // 1000, minlength=M)[:M].astype(float)
                tot[nm].append(c.sum())
                mean[nm] += c.mean()
                H[nm] = np.fft.rfft((c - c.mean()) * win)
            P['A'] = P['A'] + np.abs(H['A'])**2
            P['Bv'] = P['Bv'] + np.abs(H['Bv'])**2
            P['x'] = P['x'] + np.real(H['A'] * np.conj(H['Bv']))
        n = len(sel)
        mA, mB = mean['A'] / n, mean['Bv'] / n
        d = {}
        for nm in ('A', 'Bv'):
            L = np.array(tot[nm])
            i = np.arange(len(L))
            d[f'spread_{nm}'] = float((L - np.polyval(np.polyfit(i, L, 2), i)).std() / np.sqrt(L.mean()))
        d['excess_4_8Hz_A'] = float((P['A'] / n / U / mA - 1)[band].mean())
        d['excess_4_8Hz_Bv'] = float((P['Bv'] / n / U / mB - 1)[band].mean())
        d['excess_4_8Hz_cross'] = float((P['x'] / n / U / np.sqrt(mA * mB))[band].mean())
        d['excess_15_50Hz_cross'] = float((P['x'] / n / U / np.sqrt(mA * mB))[(fr >= 15) & (fr <= 50)].mean())
        slow[lab] = d
    res['slow_noise'] = slow
    # next-pulse interval structure per mode (us), every pulse inside the mode-detection range
    ivs = {}
    for nm, t in (('A', a), ('B', b)):
        t = t[(t >= T0) & (t < T0 + nb * DT_WIN)]
        state = on[(t - T0) // DT_WIN]
        r = {lab: (state == f).sum() / (np.sum(on == f) * DT_WIN) for lab, f in (('I', True), ('II', False))}
        ivs[nm] = {f'{lo}-{hi}': next_interval_ratio(t, state, r, lo, hi)
                   for lo, hi in ((1, 11), (11, 14), (14, 25), (30, 46))}
        if h == 425:   # curves for the figure, 1 us resolution
            d = np.diff(t)
            st = state[:-1]
            curve = {}
            for lab, f in (('I', True), ('II', False)):
                dd = d[st == f]
                hist = np.bincount(dd[dd < 80], minlength=80)[:80] / len(dd)
                lo = np.arange(80)
                curve[lab] = (hist / (np.exp(-r[lab] * lo) - np.exp(-r[lab] * (lo + 1)))).tolist()
            ivs[nm]['curve_0_80us'] = curve
    res['next_interval'] = ivs
    if h == 425:
        sl = slice(0, 600)    # first 12 s
        a100 = np.bincount((a[(a >= T0) & (a < T0 + 12_000_000)] - T0) // 100_000, minlength=120)[:120]
        first = [(s, e, o) for s, e, o in iv if e <= T0 + 12_000_000]
        res['trace'] = {'dt_per_20ms': cnt[sl].tolist(), 'A_per_100ms': a100.tolist(),
                        'A_per_interval': [((s - T0) / 1e6, (e - T0) / 1e6, (np.searchsorted(a, e) - np.searchsorted(a, s)) / ((e - s) / 1e6))
                                           for s, e, o in first]}
    # A x B pairs at 20-40 us lags per mode (shared dead time) and the full-run draft protocol with a jackknife
    dt, K = 20, 40_000 // 20
    tau = np.arange(-K, K + 1) * dt
    edges = np.linspace(T0, min(a[-1], b[-1]), NG + 1).astype(np.int64)
    full = {}
    for nm, x, y, auto in (('AxB', a, b, False), ('AxBv', a, bv, False), ('AxA', a, a, True)):
        S = [seg_corr(x, y, edges[i], edges[i + 1], dt, K, auto) for i in range(NG)]
        Cg, Ag = np.array([s[0] for s in S]), np.array([s[1] for s in S])
        for lo in (100, 200):
            for hi in (20_000, 30_000, 40_000):
                full[f'{nm}_in{lo}_out{hi // 1000}'] = rossi_grouped(na, Cg, Ag, tau, lo, hi, auto)
    res['full_run'] = full
    # mode-gated Rossi, inner 200 us, per-interval accidentals, jackknife over interval groups
    K = 100_000 // dt
    tau = np.arange(-K, K + 1) * dt
    gated = {}
    for nm, x, y, auto in (('AxB', a, b, False), ('AxBv', a, bv, False), ('AxA', a, a, True)):
        per = {}
        for flag in (True, False):
            sel = [v for v in iv if v[2] == flag]
            Cg, Ag = np.zeros((NG, 2 * K + 1)), np.zeros((NG, 2 * K + 1))
            for i, (s, e, _) in enumerate(sel):
                C, A = seg_corr(x, y, s, e, dt, K, auto)
                Cg[i * NG // len(sel)] += C
                Ag[i * NG // len(sel)] += A
            per[flag] = (Cg, Ag)
            if nm == 'AxB':
                m = (np.abs(tau) >= 20) & (np.abs(tau) < 40)
                gated[f'short_20_40us_{"I" if flag else "II"}'] = float(Cg.sum(0)[m].sum() / Ag.sum(0)[m].sum())
        for lab, flags in (('I', [True]), ('II', [False]), ('both', [True, False])):
            Cg = sum(per[f][0] for f in flags)
            Ag = sum(per[f][1] for f in flags)
            for hi in OUTERS:
                gated[f'{nm}_{lab}_out{hi // 1000}'] = rossi_grouped(na, Cg, Ag, tau, 200, hi, auto)
    res['gated_rossi'] = gated
    # mode-gated Feynman: gates tiled inside intervals; jackknife over interval groups
    gates = np.unique(np.logspace(np.log10(200), np.log10(400_000), 40).astype(int))
    feyn = {}
    for lab, flag in (('I', True), ('II', False)):
        sel = [v for v in iv if v[2] == flag]
        grp = np.arange(len(sel)) * NG // len(sel)
        Y = {'A': [], 'x': []}
        Yj = {'A': [], 'x': []}
        dY = {'A': [], 'x': []}
        G = []
        for T in gates:
            rows_a, rows_b, g = [], [], []
            for i, (s, e, _) in enumerate(sel):
                n = (e - s) // T
                if n:
                    rows_a.append(na.gate_counts(a, s, T, n))
                    rows_b.append(na.gate_counts(b, s, T, n))
                    g.append(np.full(n, grp[i]))
            if not rows_a or sum(len(r) for r in rows_a) < 20:
                continue
            nA, nB, g = np.concatenate(rows_a), np.concatenate(rows_b), np.concatenate(g)
            G.append(int(T))
            f = {'A': lambda u, v: u.var(ddof=1) / u.mean() - 1,
                 'x': lambda u, v: np.cov(u, v)[0, 1] / np.sqrt(u.mean() * v.mean())}
            for kind in ('A', 'x'):
                Y[kind].append(f[kind](nA, nB))
                jj = np.array([f[kind](nA[g != q], nB[g != q]) for q in range(NG)])
                Yj[kind].append(jj)
                dY[kind].append(jack(jj))
        G = np.array(G)
        m = G >= 500
        for kind in ('A', 'x'):
            y, e, yj = np.array(Y[kind]), np.array(dY[kind]), np.array(Yj[kind]).T
            out = {'gates_us': G.tolist(), 'Y': y.tolist(), 'dY': e.tolist()}
            for wc in (False, True):
                if wc:
                    fn, p0 = (lambda T, Yi, al, c: na.feynman_shape(T, Yi, al, c)), [max(y.max(), 1e-3), 300., 0.0]
                else:
                    fn, p0 = (lambda T, Yi, al: na.feynman_shape(T, Yi, al, 0.0)), [max(y.max(), 1e-3), 300.]
                p, pe, chi2, fl = na.fit_curve(fn, G[m], y[m], np.maximum(e[m], 1e-12), p0, yj[:, m])
                out['const' if wc else 'plain'] = dict(alpha=float(p[1]), err=float(pe[1]), chi2=float(chi2), flag=fl)
            feyn[f'{kind}_{lab}'] = out
    res['gated_feynman'] = feyn
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, f'{h}.json'), 'w') as fh:
        json.dump(res, fh, indent=1)
    print(h, 'written', os.path.join(RES, f'{h}.json'))


def pm(v, err, flag='ok'):
    v = 0.0 if abs(v) < 0.5 else v
    return f'${v:.0f} \\pm {err:.0f}$' + ('$^\\dagger$' if flag != 'ok' else '')


def assemble():
    R = {h: json.load(open(os.path.join(RES, f'{h}.json'))) for h in HEIGHTS}
    T = os.path.join(HERE, 'tables')
    # acquisition modes
    L = [r'\begin{tabular}{rccccccc}', r'\hline',
         r' & & \multicolumn{2}{c}{$r_A$ (s$^{-1}$)} & \multicolumn{2}{c}{$r_B$ raw (s$^{-1}$)} & B pulses & A pulses \\',
         r'\cline{3-4}\cline{5-6}',
         r'R1 (mm) & Period (s) & Mode I & Mode II & Mode I & Mode II & 12--13\,$\mu$s, I & $<11\,\mu$s, II \\', r'\hline']
    for h in HEIGHTS:
        r = R[h]
        L.append(f"{h} & {r['period_s']:.4f} & {r['rates']['I']['A']:.0f} & {r['rates']['II']['A']:.0f} & "
                 f"{r['rates']['I']['B']:.0f} & {r['rates']['II']['B']:.0f} & {100 * r['rates']['I']['dt_fraction']:.0f}\\% & "
                 f"{r['next_interval']['A']['1-11']['II']:.2f} \\\\")
    L += [r'\hline', r'\end{tabular}']
    open(os.path.join(T, 'acq_modes.tex'), 'w').write('\n'.join(L) + '\n')
    # mode-gated Rossi
    L = [r'\begin{tabular}{llccccc}', r'\hline',
         r' & & \multicolumn{4}{c}{A$\times$B, outer limit} & A$\times$A \\', r'\cline{3-6}',
         r'R1 (mm) & Mode & 20 ms & 30 ms & 40 ms & 100 ms & 30 ms \\', r'\hline']
    for h in HEIGHTS:
        for lab, name in (('I', 'I'), ('II', 'II'), ('both', 'I+II')):
            g = R[h]['gated_rossi']
            cells = [pm(g[f'AxB_{lab}_out{o}']['alpha'], g[f'AxB_{lab}_out{o}']['jack'], g[f'AxB_{lab}_out{o}']['flag'])
                     for o in (20, 30, 40, 100)]
            aa = g[f'AxA_{lab}_out30']
            L.append(f"{h if lab == 'I' else ''} & {name} & " + ' & '.join(cells) + f" & {pm(aa['alpha'], aa['jack'], aa['flag'])} \\\\")
    L += [r'\hline', r'\end{tabular}']
    open(os.path.join(T, 'rossi_modes.tex'), 'w').write('\n'.join(L) + '\n')
    # mode-gated Feynman
    L = [r'\begin{tabular}{llcccc}', r'\hline', r'Mode & Estimator & 0 mm & 200 mm & 350 mm & 425 mm \\', r'\hline']
    for lab in ('I', 'II'):
        for kind, fit, name in (('A', 'const', 'A, $Y(T)$ + const.'), ('x', 'plain', r'A$\times$B cross covariance'),
                                ('x', 'const', r'A$\times$B cross covariance + const.')):
            cells = []
            for h in HEIGHTS:
                v = R[h]['gated_feynman'][f'{kind}_{lab}'][fit]
                cells.append(pm(v['alpha'], v['err'], v['flag']) + f" ({v['chi2']:.1f})")
            L.append(f"{lab if (kind, fit) == ('A', 'const') else ''} & {name} & " + ' & '.join(cells) + r' \\')
    L += [r'\hline', r'\end{tabular}']
    open(os.path.join(T, 'feynman_modes.tex'), 'w').write('\n'.join(L) + '\n')
    # figure
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    r = R[425]
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.4))
    tr = np.array(r['trace']['dt_per_20ms'])
    t = (np.arange(len(tr)) + 0.5) * 0.02
    ax[0].step(t, tr, where='mid', lw=0.8, color='C1', label='B pairs at 12--13 $\\mu$s per 20 ms')
    ax[0].set_xlabel('time from start of record (s)')
    ax[0].set_ylabel('12--13 $\\mu$s B pairs per 20 ms', color='C1')
    ivA = r['trace']['A_per_interval']
    mA = np.mean([v[2] for v in ivA])
    ax0 = ax[0].twinx()
    for s0, e0, ra in ivA:
        ax0.plot([s0, e0], [ra / mA, ra / mA], color='C0', lw=1.6)
    ax0.set_ylim(0.9, 1.1)
    ax0.set_ylabel('A rate in each half-cycle / mean', color='C0')
    ax[0].set_title('(a) 425 mm, first 12 s', fontsize=10)
    x = np.arange(80) + 0.5
    for i, nm in enumerate(('A', 'B')):
        for lab, c in (('I', 'C0'), ('II', 'C3')):
            yv = np.maximum(np.array(r['next_interval'][nm]['curve_0_80us'][lab]), 1.2e-2)
            ax[i + 1].plot(x, yv, drawstyle='steps-mid', color=c, lw=0.9, label=f'Mode {lab}')
        ax[i + 1].axhline(1, ls='--', color='k', lw=0.6)
        ax[i + 1].set_yscale('log')
        ax[i + 1].set_ylim(1e-2, 60)
        ax[i + 1].set_xlabel('interval to next pulse ($\\mu$s)')
        ax[i + 1].set_ylabel('observed / Poisson')
        ax[i + 1].set_title(f'({"bc"[i]}) channel {nm}, 425 mm', fontsize=10)
        ax[i + 1].legend(fontsize=8, frameon=False)
    fig.tight_layout()
    for ext in ('pdf', 'png'):
        fig.savefig(os.path.join(HERE, 'figures', f'fig_acq_modes.{ext}'), dpi=200)
    print('tables and figure written')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('height')
    p.add_argument('h', type=int, choices=HEIGHTS)
    p.add_argument('--data', required=True)
    p = sp.add_parser('assemble')
    p.add_argument('--data', required=False)
    args = ap.parse_args()
    if args.cmd == 'height':
        height(load_module(args.data), args.h)
    else:
        assemble()


if __name__ == '__main__':
    main()
