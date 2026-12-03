# -*- coding: utf-8 -*-
"""
ut40_sheet.py -- One-sheet summary of Task I for the UT40 (DP1000): main results and the strain-rate window.

Question answered:
    - minimum rate: the strain must reach 30 % before the end of the loading pulse (5 m striker, 2.12 ms);
    - maximum rate: the specimen must stay in force equilibrium (|R| < 5 % after 5 % strain).
Data: every UT40 simulation of Task I (studies taskI_20261023-1140 and taskI_20261023-1518).

Run (PC, Python 3), repo root:
    py -3.1 shpb-ut-equilibrium/scripts/post/ut40_sheet.py
Output: shpb-ut-equilibrium/results/taskI_final/UT40_sheet/ (UT40_key_results.pdf + figures)
"""
import glob
import os
import sys

import numpy as np

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)
import report_taskI as rt                 # noqa: E402
import report_taskI_final as rf           # noqa: E402

from reportlab.lib.colors import HexColor  # noqa: E402
from reportlab.lib.enums import TA_LEFT    # noqa: E402
from reportlab.lib.pagesizes import A4     # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm         # noqa: E402
from reportlab.pdfbase import pdfmetrics   # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,  # noqa: E402
                                TableStyle)

plt = rt.plt
OUT = os.path.join(rf.RESULTS, 'taskI_final', 'UT40_sheet')
STUDIES = ['taskI_20261023-1140', 'taskI_20261023-1518']
EPS30 = 0.30
EQ_LIM = 0.05
PULSE = rt.PULSE_MS
COL = {'ok': '#1baf7a', 'no': '#eb6834', 'excl': '#9a9994'}
BLUE = '#2a78d6'


# ------------------------------------------------------------------ data
def load_runs():
    runs = []
    for st in STUDIES:
        for csv in sorted(glob.glob(os.path.join(rf.RESULTS, st, 'UT40_*', '*_history.csv'))):
            r, c = rt.analyse(csv)
            r['study'] = st
            # localisation outside the extensometer (first UT40 run at 1000 s-1): strain not representative
            r['excluded'] = (st == 'taskI_20261023-1140' and r['target_rate'] == 1000)
            runs.append((r, c))
    runs.sort(key=lambda rc: rc[0]['achieved_rate'])
    return runs


def eq_ok_full(r):
    return not np.isnan(r['eps_eq'])


def analysis(runs):
    valid = [(r, c) for r, c in runs if not r['excluded']]
    # time to 30 %: t30 = a / rate + b (least squares on the runs that reach 30 %)
    pts = [(r['achieved_rate'], r['time_to_30_ms']) for r, _ in valid if r['reached_30']]
    x = np.array([1.0 / p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    a, b = np.linalg.lstsq(np.vstack([x, np.ones_like(x)]).T, y, rcond=None)[0]
    rate_min = a / (PULSE - b)
    # equilibrium: linear interpolation of max |R| after 5 % between the fastest run in equilibrium
    # and the slowest run out of equilibrium (localisation after the force maximum excluded: no drop)
    ok = [r for r, _ in valid if eq_ok_full(r)]
    no = [r for r, _ in valid if not eq_ok_full(r) and np.isnan(r['drop_eps'])]
    r1, r2 = max(ok, key=lambda r: r['achieved_rate']), min(no, key=lambda r: r['achieved_rate'])
    x1, y1, x2, y2 = r1['achieved_rate'], r1['R_max_after5'], r2['achieved_rate'], r2['R_max_after5']
    rate_max = x1 + (EQ_LIM - y1) * (x2 - x1) / (y2 - y1)
    # same with R_mod (relative to the max force): less strict
    ym1, ym2 = r1['Rmod_max_after5'], r2['Rmod_max_after5']
    rate_max_mod = x1 + (EQ_LIM - ym1) * (x2 - x1) / (ym2 - ym1)
    # striker formula refitted on all valid UT40 runs
    L, F = rf.refit([(r['achieved_rate'], r['v_striker']) for r, _ in valid])
    return dict(a=a, b=b, rate_min=rate_min, rate_max=rate_max, rate_max_mod=rate_max_mod,
                r_ok=r1, r_no=r2, L=L, F=F)


# ------------------------------------------------------------------ figures
def label(r):
    return '%.0f s$^{-1}$' % r['achieved_rate']


def colors(runs):
    cm = plt.get_cmap('viridis')
    v = [r for r, _ in runs if not r['excluded']]
    return {id(r): cm(0.1 + 0.75 * i / max(1, len(v) - 1)) for i, r in enumerate(v)}


def fig_window(runs, A, out):
    fig, axs = rt.new_axes(2, w=3.6, h=3.0)
    rr = np.linspace(60, 1050, 300)
    lo, hi = A['rate_min'], A['rate_max']
    for ax in axs:
        ax.axvspan(lo, hi, color='#1baf7a', alpha=0.15, zorder=0)
        ax.set_xlim(0, 1050)
        ax.set_xlabel('achieved strain rate (s$^{-1}$)')
    # left: time to 30 %
    ax = axs[0]
    ax.plot(rr, A['a'] / rr + A['b'], color=BLUE, lw=1.6, label='fit  t$_{30}$ = %.3f / rate + %.2f ms'
            % (A['a'] / 1e3, A['b']))
    ax.axhline(PULSE, color=rt.INK, lw=1.0, ls='--')
    ax.text(1040, PULSE + 0.08, 'end of the loading pulse (%.2f ms)' % PULSE, ha='right', fontsize=7)
    for r, _ in runs:
        if r['excluded']:
            continue
        if r['reached_30']:
            ax.plot(r['achieved_rate'], r['time_to_30_ms'], 'o', color=BLUE, mec='white', ms=7)
        else:
            ax.plot(r['achieved_rate'], PULSE, 'x', color=COL['no'], ms=8, mew=2)
            ax.annotate('stops at %.0f %%' % (100 * r['eps_max']), (r['achieved_rate'], PULSE),
                        xytext=(4, -16), textcoords='offset points', fontsize=7, color=COL['no'])
    ax.axvline(lo, color='#1baf7a', lw=1.2)
    ax.annotate('min ≈ %.0f s$^{-1}$' % lo, (lo, 3.2), xytext=(6, 0), textcoords='offset points',
                fontsize=8, color='#127a55', fontweight='bold')
    ax.set_ylim(0, 3.6)
    ax.set_ylabel('time to reach 30 % strain (ms)')
    ax.set_title('Minimum rate: 30 % within the pulse', loc='left', fontsize=9)
    ax.legend(loc='upper right', fontsize=7, bbox_to_anchor=(1, 0.86))
    # right: equilibrium
    ax = axs[1]
    for r, _ in runs:
        if r['excluded']:
            continue
        ok = eq_ok_full(r)
        y = 100 * r['R_max_after5']
        ax.plot(r['achieved_rate'], min(y, 29), '^' if y > 29 else 'o', ms=7, mec='white',
                color=COL['ok'] if ok else COL['no'])
        txt = 'localisation' if not np.isnan(r['drop_eps']) else ''
        if txt:
            ax.annotate('83 %%, after\n%s' % txt if r['R_max_after5'] > 0.4 else txt,
                        (r['achieved_rate'], min(100 * r['R_max_after5'], 29)),
                        xytext=(8, -22), textcoords='offset points', fontsize=7, color=rt.INK2)
    x1, x2 = A['r_ok']['achieved_rate'], A['r_no']['achieved_rate']
    ax.plot([x1, x2], [100 * A['r_ok']['R_max_after5'], 100 * A['r_no']['R_max_after5']], color=rt.INK2,
            lw=0.8, ls=':')
    ax.axhline(100 * EQ_LIM, color=rt.INK, lw=1.0, ls='--')
    ax.text(1040, 100 * EQ_LIM + 0.6, '5 % criterion', ha='right', fontsize=7)
    ax.axvline(hi, color='#1baf7a', lw=1.2)
    ax.annotate('max ≈ %.0f s$^{-1}$' % hi, (hi, 26), xytext=(6, 0), textcoords='offset points',
                fontsize=8, color='#127a55', fontweight='bold')
    ax.set_ylim(0, 30)
    ax.set_ylabel('max |R| after 5 % strain (%)')
    ax.set_title('Maximum rate: force equilibrium', loc='left', fontsize=9)
    ax.plot([], [], 'o', color=COL['ok'], label='equilibrium to the end')
    ax.plot([], [], 'o', color=COL['no'], label='equilibrium lost')
    ax.legend(loc='upper right', fontsize=7, bbox_to_anchor=(1, 0.86))
    rt.save(fig, out, 'W_rate_window')


def fig_curves(runs, out):
    cols = colors(runs)
    fig, axs = rt.new_axes(3, w=2.45, h=2.7)
    for r, c in runs:
        if r['excluded']:
            continue
        col = cols[id(r)]
        m = c['win'] & np.isfinite(c['R_mod'])
        axs[0].plot(100 * c['eps'][m], 100 * np.clip(c['R_mod'][m], -0.3, 0.3), color=col, lw=1.1, label=label(r))
        t = c['t_ms'] >= -0.05
        axs[1].plot(c['t_ms'][t], 100 * c['eps'][t], color=col, lw=1.3, label=label(r))
        w = c['win']
        sig = 0.5 * (c['Fi'] + c['Fo']) / 1e3
        axs[2].plot(100 * c['eps'][w], sig[w], color=col, lw=1.2, label=label(r))
    ax = axs[0]
    ax.axhspan(-5, 5, color='#1baf7a', alpha=0.15, zorder=0)
    ax.set_ylim(-20, 20)
    ax.set_xlim(0, 30)
    ax.set_xlabel('engineering strain (%)')
    ax.set_ylabel('R$_{mod}$ = (F$_{in}$ − F$_{out}$) / F$_{max}$ (%)')
    ax.set_title('Force difference', loc='left', fontsize=9)
    ax = axs[1]
    ax.axhline(30, color=rt.INK2, lw=0.8, ls=':')
    ax.axvline(PULSE, color=rt.INK, lw=0.9, ls='--')
    ax.text(PULSE - 0.05, 22, 'end of\npulse', ha='right', fontsize=7)
    ax.axhline(100 * rt.DP1000_UT_FRACTURE_EPS, color=COL['no'], lw=0.9, ls='-.')
    ax.text(2.55, 9, 'DP1000 fracture\n(QS, UT40)', fontsize=6.5, color=COL['no'], ha='right', va='top')
    ax.set_xlim(-0.05, 2.6)
    ax.set_ylim(0, 35)
    ax.set_xlabel('time from loading start (ms)')
    ax.set_ylabel('extensometer strain (%)')
    ax.set_title('Strain vs time', loc='left', fontsize=9)
    ax = axs[2]
    ax.set_xlim(0, 30)
    ax.set_xlabel('engineering strain (%)')
    ax.set_ylabel('mean specimen force (kN)')
    ax.set_title('Force vs strain', loc='left', fontsize=9)
    axs[2].legend(loc='upper right', fontsize=7)
    rt.save(fig, out, 'C_curves')


# ------------------------------------------------------------------ pdf
def register_fonts():
    for name, f in (('Sans', 'DejaVuSans.ttf'), ('Sans-Bold', 'DejaVuSans-Bold.ttf')):
        for d in ('/usr/share/fonts/truetype/dejavu', 'C:/Windows/Fonts'):
            if os.path.exists(os.path.join(d, f)):
                pdfmetrics.registerFont(TTFont(name, os.path.join(d, f)))
                break
        else:
            return 'Helvetica', 'Helvetica-Bold'
    pdfmetrics.registerFontFamily('Sans', normal='Sans', bold='Sans-Bold', italic='Sans', boldItalic='Sans-Bold')
    return 'Sans', 'Sans-Bold'


def pdf(runs, A, out):
    FONT, BOLD = register_fonts()
    ink, muted = HexColor('#1f1f1d'), HexColor('#6b6a66')
    st = lambda size=8.5, color=ink, bold=False, lead=None: ParagraphStyle(   # noqa: E731
        'x', fontName=BOLD if bold else FONT, fontSize=size, leading=lead or size * 1.3, textColor=color,
        alignment=TA_LEFT)
    v = lambda rate: rf.v_formula(rate, A['L'], A['F'])  # noqa: E731
    lo, hi, him = A['rate_min'], A['rate_max'], A['rate_max_mod']
    target = 0.5 * (lo + hi)
    story = [
        Paragraph('UT40 (DP1000) – Task I key results', st(16, bold=True, lead=20)),
        Paragraph('SHPB with load inversion device, 5 m striker, Abaqus/Explicit model of the whole bench. '
                  'All 6 UT40 simulations of Task I (studies taskI_20261023-1140 and -1518).', st(8.5, muted)),
        Spacer(1, 3 * mm),
    ]
    # answer box
    box = [[Paragraph('<b>Strain-rate window for the UT40</b>', st(11, HexColor('#127a55')))],
           [Paragraph('<b>Minimum ≈ %.0f s<super>-1</super></b> (striker ≈ %.1f m/s): below, the loading pulse '
                      '(%.2f ms) ends before 30 %% strain.' % (lo, v(lo), PULSE), st(9.5))],
           [Paragraph('<b>Maximum ≈ %.0f s<super>-1</super></b> (striker ≈ %.1f m/s): above, |R| exceeds 5 %% '
                      'after 5 %% strain (≈ %.0f s<super>-1</super> with the looser R<sub>mod</sub> criterion).'
                      % (hi, v(hi), him), st(9.5))],
           [Paragraph('→ Aim for <b>≈ %.0f s<super>-1</super>, striker ≈ %.1f m/s</b>.' % (target, v(target)),
                      st(9.5))]]
    t = Table(box, colWidths=[180 * mm])
    t.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 1.2, HexColor('#1baf7a')),
                           ('BACKGROUND', (0, 0), (-1, -1), HexColor('#eef8f3')),
                           ('LEFTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 2.5),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5)]))
    story += [t, Spacer(1, 3 * mm)]
    story += [Image(os.path.join(out, 'W_rate_window.png'), width=180 * mm, height=180 * mm * 3.0 / 7.6)]
    story += [Paragraph(
        'Left: time from the loading start to 30 %% strain; dots = simulations, line = fit, crosses = runs '
        'stopped by the end of the pulse. Right: largest |R| after 5 %% strain; between the fastest run in '
        'equilibrium (%.0f s<super>-1</super>) and the slowest one out of it (%.0f s<super>-1</super>) the limit '
        'is interpolated linearly. Green band: usable window.'
        % (A['r_ok']['achieved_rate'], A['r_no']['achieved_rate']), st(7.5, muted)), Spacer(1, 3 * mm)]
    # table
    head = ['Striker (m/s)', 'Achieved rate (s⁻¹)', '30 % reached', 'Max |R| after 5 %', 'Equilibrium',
            'Gauge error']
    rows = [head]
    for r, _ in runs:
        if r['excluded']:
            eq = 'not valid (localises outside extensometer)'
        elif eq_ok_full(r):
            eq = 'yes, from %.1f %%' % (100 * r['eps_eq'])
        else:
            eq = 'partial, %.1f–%.1f %%' % (100 * r['eq_from'], 100 * r['eq_to'])
        rows.append(['%.2f' % r['v_striker'], '%.0f' % r['achieved_rate'],
                     ('in %.2f ms' % r['time_to_30_ms']) if r['reached_30'] else 'no (%.0f %%)' % (100 * r['eps_max']),
                     '%.1f %%' % (100 * r['R_max_after5']), eq, '%.1f %%' % (100 * r['gauge_err_after5'])])
    rows = [[Paragraph(c, st(7.5, bold=(i == 0))) for c in row] for i, row in enumerate(rows)]
    t = Table(rows, colWidths=[20 * mm, 24 * mm, 25 * mm, 24 * mm, 62 * mm, 20 * mm])
    t.setStyle(TableStyle([('LINEBELOW', (0, 0), (-1, 0), 0.8, ink),
                           ('ROWBACKGROUNDS', (0, 1), (-1, -1), [HexColor('#ffffff'), HexColor('#f4f4f2')]),
                           ('TOPPADDING', (0, 0), (-1, -1), 1.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5)]))
    story += [t, Spacer(1, 3 * mm)]
    story += [Image(os.path.join(out, 'C_curves.png'), width=180 * mm, height=180 * mm * 2.7 / 7.75)]
    story += [Paragraph('Valid runs only, coloured by achieved rate. Left: force difference between the two ends of the parallel section relative to the max force (cut at ±20 %; green band: ±5 %).',
                        st(7.5, muted)), Spacer(1, 2.5 * mm)]
    notes = [
        '<b>Caveats.</b> (1) The maximum is an interpolation between two runs (%.0f and %.0f s<super>-1</super>): '
        'confirm with one simulation at ≈ %.0f s<super>-1</super>. (2) The model has no fracture: DP1000 breaks at '
        '≈ 11 %% on the UT40 (quasi-static, Beerli 2026), so for DP1000 30 %% will not be reached anyway; the '
        'window matters for more ductile materials. (3) Striker velocity from the formula refitted on the 5 '
        'valid UT40 runs (L<sub>eff</sub> = %.1f mm, F = %.1f kN); the measurement window of the output bar '
        '(2.33 ms) is longer than the pulse, so the pulse sets the minimum (the 138 s<super>-1</super> run reaches 30 %% '
        'only at 2.37 ms, after the end of the pulse).'
        % (A['r_ok']['achieved_rate'], A['r_no']['achieved_rate'], target, A['L'], A['F'] / 1e3)]
    story += [Paragraph(n, st(7.8)) for n in notes]
    doc = SimpleDocTemplate(os.path.join(out, 'UT40_key_results.pdf'), pagesize=A4, leftMargin=15 * mm,
                            rightMargin=15 * mm, topMargin=12 * mm, bottomMargin=10 * mm,
                            title='UT40 - Task I key results')
    doc.build(story)


def main():
    os.makedirs(OUT, exist_ok=True)
    runs = load_runs()
    A = analysis(runs)
    for k in ('a', 'b', 'rate_min', 'rate_max', 'rate_max_mod', 'L', 'F'):
        print(k, A[k])
    fig_window(runs, A, OUT)
    fig_curves(runs, OUT)
    pdf(runs, A, OUT)
    print('wrote', os.path.join(OUT, 'UT40_key_results.pdf'))


if __name__ == '__main__':
    main()
