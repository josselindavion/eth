# -*- coding: utf-8 -*-
"""
make_module_orders.py -- Orders of the MODULES, waterjet (supervisor's modular strategy, user 12/11/2026). A module
= the specimens of one campaign at one strain rate, cut on its own sheet(s) and reused as it is; a material then gets
a combination of modules.

    py cutting-sheets/scripts/make_module_orders.py        -> cutting-sheets/orders/modules/MOD_<NAME>_<size>mm_WATERJET.yaml

Changes of 12/11/2026 afternoon (user): every UT19 replaced by UT40, so medium and high rate have the same
specimens; they stay separate templates (MEDIUM66 / HIGH66) so that every specimen of a material
keeps a unique notch code (index 4-6 medium, 7-9 high). SLOW70 removed; MEDIUM54 / HIGH54 (campaign B) removed
on 13/11/2026 (not needed). Clamping per module (see CLAMPS).
(A single MEDHIGH template for both rates was tried on 12/11 and dropped: same codes on the medium and high cuts.)

Modules (specimens; shear 2 repeats, the others 3):
    SLOW78     campaign A, slow: 60 tension-type + 18 shear (SHLD, SHMD, SHHD at 0/45/90) + 4 LASER;
               full L clamping 60 mm, edge margin 15 mm
    MEDIUM66   campaign A, medium: 48 tension-type (UT40) + 18 shear; 4 clamps 50 x 40, edge margin 5 mm
    HIGH66     campaign A, high: the same specimens with the high codes (7-9); same clamping
    MH18       campaign C, medium + high on one sheet: 2 x (12 tension-type at 0 deg + 6 shear at 0 deg) = 36 (medium
               codes 4-6, high codes 7-9: both on the same sheet); full L clamping 60 mm, edge margin 15 mm
    A_LARGE    campaign A on one sheet of 900 x 1140 (large sheets): slow 78 + medium 66 + high 66 = 210 + 4 LASER
               (medium 4-6, high 7-9: on the same sheet); 7 clamps 50 x 40: 2 on each short side (left and right,
               at 300 and 600) and 3 on the long bottom side (at 285, 570, 855)
Index of the notch code = strain rate: slow 1-3, medium 4-6, high 7-9 (shear: 1-2, 4-5, 7-8).

Changes of 14/12/2026 (user), small sheets 600 x 500 only (A_LARGE, cut on RA980, RA1200 and 2022_05_04_G, is not
redone: its order is not written again):
    - new geometries of the key (templates CTLG_261214T: build_catalogue_261214.py + make_templates.py), with the
      Mikrostegs and lead-ins of the workshop sample; names of the key: CH05 (was CHD48), N_MINA (MNAK_RECT_HOLE),
      N_MIPU (MNAK_RECT_FULL), W_FULL (LASER, top-left corner chamfer 8 mm);
    - clamping zones of the waterjet of Qualicut (their marks on INT66_1_SHEET_1_v20261113, 18/11/2026): a band of
      20 x 100 mm in the bottom-left corner along the left edge and two zones of 50 x 50 mm on the bottom edge
      (x 100-150 and 400-450 mm);
    - 10 test samples per material (UT40, 0 deg, mark 1 to 10 instead of the code), spread over its sheets:
      [16/12/2026: replaced by the dummies, see below] INT66 tests 1-5, FAST66 tests 6-10; SLOW78T = SLOW78 + tests 1-10
      (AAG111; DP980 keeps SLOW78 without tests: it has its 10 tests on INT66 + FAST66); INTFAST36 tests 1-10 (DC01);
    - modules renamed like the DXF files (user, 16/12/2026): MEDIUM66 -> INT66, HIGH66 -> FAST66, MH18 -> INTFAST36
      (rates: slow, intermediate, fast);
    - 16/12/2026 (user): + 3 UT100 at 0 deg on SLOW78 (slow 1-3), + 2 UT19 at 0/45/90 deg on FAST66 (fast 7-8);
      the test samples are replaced by 3 dummies (DUMMY_10 slow, DUMMY_11 int, DUMMY_12 fast: UT40 0 deg, code
      orientation 0 index 0, foot notches) on INT66 and INTFAST36; none on FAST66 (no room) nor SLOW78 (one SLOW78
      only, user: AAG111 gets no dummy; DP980 has its dummies on INT66). SLOW78T is dropped.
    - 1 waterjet calibration part WJ_CAL per sheet (order field per_sheet).
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'orders', 'modules')
BASE = os.path.join(HERE, '..', 'orders', 'CAMPAIGN_600x500mm_WATERJET.yaml')

ALL7 = (0, 15, 30, 45, 60, 75, 90)
A3 = (0, 45, 90)
SH_ALL = [(g, a) for g in ('SHLD', 'SHMD', 'SHHD') for a in A3]
SH_C_FAST = [(g, 0) for g in ('SHLD', 'SHMD', 'SHHD')]
FIRST = {'slow': 1, 'medium': 4, 'high': 7}


def part(rate, shear, angles7=ALL7, angles3=A3):
    """[(rate, type, angle, count)] of one strain rate (UT40 at every rate since 12/11/2026)."""
    out = [(rate, 'UT40', a, 3) for a in angles7]
    out += [(rate, t, a, 3) for t in ('NT20', 'NT06', 'CH05') for a in angles3]
    if rate == 'slow':
        out += [(rate, 'N_MIPU', 0, 3)] + [(rate, 'N_MINA', a, 3) for a in A3]
    out += [(rate, g, a, 2) for g, a in shear]
    return out


def single(clamps, width, depth=40):
    return ''.join('  - {side: %-7s at: %d, width: %d, depth: %d}\n' % (s + ',', a, width, depth) for s, a in clamps)


L4 = [('left', 175), ('left', 475), ('bottom', 140), ('bottom', 375)]
CLAMPS = {   # clamping block of each module: (YAML text, edge_margin)
    'L60': ("clamping: {left: 60, bottom: 60}   # full L clamping, 60 mm wide on the left and bottom edges (user,\n"
            "                                   #   12/11/2026: there is room on this module)\n", 15),
    'C50': ("clamps:                # single clamps of the L (user, 10/11/2026): 2 on the left edge, 2 on the bottom edge\n"
            "                       #   at = centre of the clamp, in mm from the bottom-left corner along that edge;\n"
            "                       #   width = along the edge, depth = into the sheet (40 = depth of the L)\n"
            + single(L4, 50), 5),
    'QC': ("clamps:                # clamping zones of the waterjet (Qualicut, marks on INT66_1_SHEET_1_v20261113,\n"
           "                       #   18/11/2026): band 20 x 100 mm in the bottom-left corner along the left edge,\n"
           "                       #   two zones 50 x 50 mm on the bottom edge (x 100-150 and 400-450 mm)\n"
           "                       #   at = centre of the zone from the bottom-left corner along that edge;\n"
           "                       #   width = along the edge, depth = into the sheet\n"
           "  - {side: left,   at: 50,  width: 100, depth: 20}\n"
           "  - {side: bottom, at: 125, width: 50,  depth: 50}\n"
           "  - {side: bottom, at: 425, width: 50,  depth: 50}\n", 5),
    'LARGE': ("clamps:                # 7 single clamps 50 x 40 (user, 12/11/2026): 2 on each short side (left, right),\n"
              "                       #   spread at 300 and 600 mm; 3 on the long bottom side, spread at 285, 570, 855 mm\n"
              + single([('left', 300), ('left', 600), ('right', 300), ('right', 600), ('bottom', 285),
                        ('bottom', 570), ('bottom', 855)], 50), 5),
}

# additions of 16/12/2026 (user): lines added to the module (comment, [order lines])
UT100_SLOW = ('UT100 at 0 deg, slow (user, 16/12/2026)',
              ['{type: UT100,           angle: 0,   count: 3, first_index: 1}'])
UT19_FAST = ('UT19 at 0, 45, 90 deg, fast (user, 16/12/2026; FAST66 has no dummy to make room)',
             ['{type: UT19,            angle: %d,%s count: 2, first_index: 7}' % (a, ' ' * (3 - len(str(a))))
              for a in (0, 45, 90)])
DUMMY_LINES = ('dummies (user, 16/12/2026): UT40 at 0 deg, real code orientation 0 index 0, foot notch beside the '
               'Mikrosteg: left = 10 slow, right = 11 int, both = 12 fast',
               ['{type: DUMMY_%d,        angle: 0,   count: 1, first_index: 0}' % k for k in (10, 11, 12)])
# name: (title, rows, LASER, expected number of coded specimens, sheet, clamping, edge margin, additions)
MODULES = {
    'SLOW78': ('campaign A, slow rate', part('slow', SH_ALL), 4, 78, '600x500', 'QC', 25, UT100_SLOW),
    'INT66': ('campaign A, intermediate rate', part('medium', SH_ALL), 0, 66, '600x500', 'QC', 5, DUMMY_LINES),
    'FAST66': ('campaign A, fast rate', part('high', SH_ALL), 0, 66, '600x500', 'QC', 5, UT19_FAST),
    'INTFAST36': ('campaign C, intermediate + fast on one sheet',
             part('medium', SH_C_FAST, (0,), (0,)) + part('high', SH_C_FAST, (0,), (0,)), 0, 36, '600x500', 'QC', 15,
             DUMMY_LINES),
}
TEMPLATES = 'catalogue/CTLG_261214T'
DENSE = ('INT66', 'FAST66')
# larger margins where there is room (user, 16/12/2026): name -> (edge margin, clamp margin); + placement margin 5 mm:
# SLOW78 pieces >= 30 mm from the sheet edges and >= 20 mm from the clamping zones
WIDE = {'SLOW78': (25, 15)}          # full sheets (14/12/2026: 72 pieces on 600 x 500)    # new geometries (14/12/2026)
# large sheets (user, 12/11/2026): the whole campaign A on one plan of 900 (RD) x 1140 (TD) mm, which fits on the
# three large sheets (900 x 1200, 913 x 1146, 916 x 1267)
LARGE = {'A_LARGE': ('campaign A on one large sheet (= SLOW78 + MEDIUM66 + HIGH66)',
                     part('slow', SH_ALL) + part('medium', SH_ALL) + part('high', SH_ALL), 4, 210, '900x1140', 'LARGE')}


def write(name, title, rows, n_laser, expected, sheet, clamping, edge=None, tests=()):
    n = sum(r[3] for r in rows)
    assert n == expected, (name, n, expected)
    base = open(BASE, encoding='utf-8').read()
    i0, i1, i2 = base.index('templates:'), base.index('# ---------- Specimens: one line'), base.index('specimens:\n')
    order = 'MOD_%s_%smm_WATERJET' % (name, sheet)
    rd, td = (int(v) for v in sheet.split('x'))
    head = ("# Module %s: %s, waterjet, sheets of %d (RD) x %d (TD) mm.\n"
            "# Written by scripts/make_module_orders.py (modular strategy, user 12/11/2026; new geometries, Qualicut\n"
            "# clamping, test samples and calibration part of 14/12/2026): %d specimens + %d W_FULL + %d added\n"
            "# + 1 WJ_CAL per sheet (additions of 16/12/2026: UT100 slow, UT19 fast, dummies).\n"
            "# Index of the notch code = strain rate: slow 1-3, medium 4-6, high 7-9 (shear: 1-2, 4-5, 7-8).\n"
            "# Run from the repository root:\n"
            "#   py cutting-sheets/scripts/make_plan.py cutting-sheets/orders/modules/%s.yaml\n\nname: %s\n"
            % (name, title, rd, td, n, n_laser, len(tests[1]) if tests else 0, order, order))
    body = base[i0:i1].replace("spread_tries: 3        # 3 here: seed 1, 2, 3 tried (seed 2 left 1 pair on 10/11)",
                               "spread_tries: 3        # 3 placements tried: seed 1, 2, 3")
    block, edge0 = CLAMPS[clamping]
    edge = edge0 if edge is None else edge
    body = re.sub(r'templates: .*?\n', 'templates: %s           # new geometries (key, 14/12/2026), Mikrostegs\n'
                  % TEMPLATES, body, count=1)
    body = re.sub(r'clamps:.*?\n(?=clamp_margin:)', lambda m: block, body, flags=re.S)
    body = re.sub(r'edge_margin: 5 ', 'edge_margin: %-2d' % edge, body)
    body = re.sub(r'# -> effective area.*?\n(?=\n)', '# -> effective area: see preview.png (zones of the sheet)\n', body,
                  flags=re.S)
    if sheet != '600x500':
        a = 'sheet: 600x500         # complete sheet, RD x TD: rolling direction first (required)'
        assert body.count(a) == 1
        body = body.replace(a, 'sheet: %-15s# complete sheet, RD x TD: rolling direction first (required)' % sheet)
        body = body.replace('time: 10               #', 'time: 30               #')
    if name in WIDE:                      # room on the sheets: larger margins to the sheet edges and the clamps
        body = re.sub(r'clamp_margin: \d+ ', 'clamp_margin: %d ' % WIDE[name][1], body, count=1)
    if name in DENSE:                     # 66 + 5 tests + 1 WJ_CAL on one sheet: more time to empty the 2nd sheet
        body = body.replace('fill_tries: 8          #', 'fill_tries: 12         #')
        body = body.replace('fill_time: 10          #', 'fill_time: 30          #')
    lines = ['specimens:']
    for rate in ('slow', 'medium', 'high'):
        rr = [r for r in rows if r[0] == rate]
        if rr:
            lines.append('  # %s rate' % rate)
        for r, t, a, c in rr:
            lines.append('  - {type: %-16s angle: %-4s count: %d, first_index: %d}' % (t + ',', '%d,' % a, c,
                                                                                       FIRST[rate]))
    if n_laser:
        lines.append('  # laser engraving strips W_FULL (no code; top-left chamfer 8 mm, kept top left)')
        lines.append('  - {type: W_FULL,          angle: 0,   count: %d}' % n_laser)
    if tests:
        lines.append('  # ' + tests[0])
        for t in tests[1]:
            lines.append('  - ' + t)
    lines.append('per_sheet:              # on every sheet, in the room left by the placement (user, 14/12/2026)')
    lines.append('  - {type: WJ_CAL,          angle: 0,   count: 1}    # waterjet calibration part (Qualicut)')
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, order + '.yaml')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(head + body + base[i1:i2] + '\n'.join(lines) + '\n')
    print('written %s (%d specimens + %d LASER)' % (os.path.relpath(path), n, n_laser))


if __name__ == '__main__':
    for k, v in MODULES.items():          # A_LARGE (large sheets) is not redone (user, 14/12/2026)
        write(k, *v)
