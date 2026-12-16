# -*- coding: utf-8 -*-
"""
make_workshop_package.py -- Package for the waterjet workshop (Qualicut), from a delivery folder of make_delivery.py.

    py cutting-sheets/scripts/make_workshop_package.py cutting-sheets/delivery/templates_2026-12-16
    -> cutting-sheets/delivery/ETH_Qualicut_<version>/ and ETH_Qualicut_<version>.zip

Content (numbered in reading order):
    00_README.txt
    01_Order_Specification.pdf   what to cut, DXF conventions, Mikrostegs, spacing, clamping zones, positioning,
                                 calibration part, points to confirm, revision history
    02_Cutting_List.pdf          materials in the cutting order, the DXF of every sheet          (cutting_list.pdf)
    03_Sheet_Assignment.pdf      for every material: which physical sheet gets which DXF       (instructions.pdf)
    04_Template_Content.pdf      content of every template                                      (templates.pdf)
    DXF/                         the cutting plans
    DXF_drawings/                one PDF drawing per DXF (same name)
"""
import collections
import glob
import math
import os
import shutil
import sys
import zipfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt                                     # noqa: E402
from matplotlib.patches import Rectangle                            # noqa: E402
from reportlab.lib import colors                                    # noqa: E402
from reportlab.lib.pagesizes import A4                              # noqa: E402
from reportlab.lib.styles import ParagraphStyle                     # noqa: E402
from reportlab.lib.units import mm                                  # noqa: E402
from reportlab.pdfbase import pdfmetrics                            # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont                        # noqa: E402
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,  # noqa: E402
                                Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_templates as mt                                         # noqa: E402
import mikrosteg as ms                                              # noqa: E402
from materials_data import MATERIALS, VERSION, assign, dxf_name, pieces   # noqa: E402

DATE = '16/12/2026'
CONTACT = 'Josselin Davion, Mohr lab, ETH Zurich'
NAVY, ORANGE, LIGHT, GREY = '#1F497D', '#C8743C', '#DCE6F2', '#595959'
CLAMPS = [(0, 0, 20, 100), (100, 0, 50, 50), (400, 0, 50, 50)]      # x, y, width, height (mm), sheet frame
TEMPLATES = os.path.join(HERE, '..', 'catalogue', 'CTLG_261214T')

for name, f in (('Carlito', 'Carlito-Regular.ttf'), ('Carlito-Bold', 'Carlito-Bold.ttf')):
    for d in ('/usr/share/fonts/truetype/crosextra', 'C:/Windows/Fonts'):
        if os.path.exists(os.path.join(d, f)):
            pdfmetrics.registerFont(TTFont(name, os.path.join(d, f)))
            break
FONT, BOLD = ('Carlito', 'Carlito-Bold') if 'Carlito' in pdfmetrics.getRegisteredFontNames() else \
    ('Helvetica', 'Helvetica-Bold')
plt.rcParams['font.family'] = 'Carlito'


# ------------------------------------------------------------------ figures
def fig_clamps(path):
    fig, ax = plt.subplots(figsize=(4.6, 5.2))
    ax.add_patch(Rectangle((0, 0), 500, 600, fill=False, ec='black', lw=1.2))
    ax.add_patch(Rectangle((10, 10), 480, 580, fill=False, ec=NAVY, lw=0.8, ls='--'))
    for x, y, w, h in CLAMPS:
        ax.add_patch(Rectangle((x, y), w, h, fc=ORANGE, ec=ORANGE, alpha=0.55, hatch='///'))
        ax.add_patch(Rectangle((x - 10 if x else x, y), w + (20 if x else 10), h + 10, fill=False, ec=ORANGE,
                               lw=0.7, ls=':'))
    ax.annotate('', (0, -18), (20, -18), arrowprops=dict(arrowstyle='<->', lw=0.6))
    ax.text(10, -34, '20', ha='center', fontsize=8)
    ax.annotate('', (-18, 0), (-18, 100), arrowprops=dict(arrowstyle='<->', lw=0.6))
    ax.text(-30, 50, '100', ha='center', va='center', rotation=90, fontsize=8)
    for x in (100, 400):
        ax.annotate('', (x, -18), (x + 50, -18), arrowprops=dict(arrowstyle='<->', lw=0.6))
        ax.text(x + 25, -34, '50', ha='center', fontsize=8)
        ax.annotate('', (x + 60, 0), (x + 60, 50), arrowprops=dict(arrowstyle='<->', lw=0.6))
        ax.text(x + 72, 25, '50', va='center', rotation=90, fontsize=8)
        ax.text(x + 25, 75, 'x = %d-%d' % (x, x + 50), ha='center', fontsize=7.5, color=GREY)
    ax.annotate('', (520, 0), (520, 600), arrowprops=dict(arrowstyle='->', lw=1.6, color=NAVY))
    ax.text(535, 300, 'RD (rolling direction)', rotation=90, va='center', color=NAVY, fontsize=9)
    ax.text(250, 300, 'template 600 (RD) × 500 mm\norigin (0, 0) = bottom-left corner\nof the sheet',
            ha='center', va='center', fontsize=9, color=GREY)
    ax.plot(0, 0, 'o', color=NAVY, ms=5)
    ax.set_xlim(-50, 570)
    ax.set_ylim(-50, 620)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def fig_mikrosteg(path):
    T = mt.load_templates(TEMPLATES)['UT40']
    prims = ms.specimen_prims(T, 0, 1, mikrostegs=True)
    fig, ax = plt.subplots(figsize=(4.4, 2.45))
    col = {3: 'green', 4: 'deepskyblue', 5: 'blue'}
    for p in prims:
        if p[0] == 'L':
            ax.plot([p[1][0], p[2][0]], [p[1][1], p[2][1]], color=col.get(p[3], 'k'), lw=1.4)
        elif p[0] == 'A':
            (cx, cy), r, a0, a1, c = p[1], p[2], p[3], p[4], p[5]
            a1 = a1 if a1 > a0 else a1 + 360
            t = [math.radians(a0 + (a1 - a0) * k / 60) for k in range(61)]
            ax.plot([cx + r * math.cos(v) for v in t], [cy + r * math.sin(v) for v in t], color=col.get(c, 'k'),
                    lw=1.4)
    y0 = -52.844
    ax.annotate('', (-0.6, y0 + 2.3), (0.6, y0 + 2.3), arrowprops=dict(arrowstyle='<->', lw=0.6, shrinkA=0,
                                                                         shrinkB=0))
    ax.plot([-0.6, -0.6], [y0 + 1.35, y0 + 2.5], color=GREY, lw=0.4)
    ax.plot([0.6, 0.6], [y0 + 1.4, y0 + 2.5], color=GREY, lw=0.4)
    ax.text(0, y0 + 2.7, 'opening 1.2', ha='center', va='bottom', fontsize=8)
    ax.annotate('', (1.5, y0 + 1.375), (1.5, y0 - 2.125), arrowprops=dict(arrowstyle='<->', lw=0.6, shrinkA=0,
                                                                          shrinkB=0))
    ax.text(1.9, y0 - 0.4, 'lead-in 3.5\n(2.1 outside the part)', fontsize=8, va='center')
    ax.text(-4.0, y0 + 0.5, 'recess R 1.5', fontsize=8, ha='center', color=GREY)
    ax.text(-4.0, y0 + 3.2, 'part', ha='center', fontsize=9, color=GREY)
    ax.text(-4.0, y0 - 2.0, 'outside', ha='center', fontsize=9, color=GREY)
    ax.set_xlim(-6.5, 7.5)
    ax.set_ylim(y0 - 3.5, y0 + 4.2)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)


def fig_cal(path):
    T = mt.load_templates(TEMPLATES)['WJ_CAL']
    P = mt.template_polygon(T, closed=True)
    fig, ax = plt.subplots(figsize=(2.6, 3.0))
    for ring in [P.exterior] + list(P.interiors):
        x, y = ring.xy
        ax.plot(x, y, color='green', lw=1.2)
    b = P.bounds
    ax.text((b[0] + b[2]) / 2, b[3] + 1.5, '%.0f × %.0f mm' % (b[2] - b[0], b[3] - b[1]), ha='center', fontsize=8)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)


def fig_dummies(path):
    T = mt.load_templates(TEMPLATES)
    fig, axs = plt.subplots(1, 3, figsize=(6.4, 2.2))
    for ax, k in zip(axs, (10, 11, 12)):
        for p in ms.specimen_prims(T['DUMMY_%d' % k], 0, 0, mikrostegs=True):
            if p[0] == 'L':
                ax.plot([p[1][0], p[2][0]], [p[1][1], p[2][1]], color='green' if p[3] == 3 else 'deepskyblue',
                        lw=1.2)
            elif p[0] == 'A':
                (cx, cy), r, a0, a1 = p[1], p[2], p[3], p[4]
                a1 = a1 if a1 > a0 else a1 + 360
                t = [math.radians(a0 + (a1 - a0) * j / 40) for j in range(41)]
                ax.plot([cx + r * math.cos(v) for v in t], [cy + r * math.sin(v) for v in t], color='green', lw=1.2)
        ax.set_xlim(-12, 12)
        ax.set_ylim(-58, -44)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title('DUMMY_%d' % k, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)


# ------------------------------------------------------------------ specification
def spec(out, files, tmp):
    st = {'t': ParagraphStyle('t', fontName=BOLD, fontSize=20, leading=24, textColor=colors.HexColor(NAVY)),
          'st': ParagraphStyle('st', fontName=FONT, fontSize=11, leading=14, textColor=colors.HexColor(GREY)),
          'h': ParagraphStyle('h', fontName=BOLD, fontSize=12.5, leading=16, spaceBefore=9, spaceAfter=3,
                              textColor=colors.HexColor(NAVY)),
          'p': ParagraphStyle('p', fontName=FONT, fontSize=9.5, leading=12.5, spaceAfter=3),
          'b': ParagraphStyle('b', fontName=FONT, fontSize=9.5, leading=12.5, leftIndent=10, bulletIndent=0),
          'c': ParagraphStyle('c', fontName=FONT, fontSize=8, leading=10, textColor=colors.HexColor(GREY))}
    P = lambda t, s='p': Paragraph(t, st[s])                                          # noqa: E731
    B = lambda t: Paragraph(t, st['b'], bulletText='•')                               # noqa: E731

    def table(rows, widths, head=True):
        t = Table(rows, colWidths=[w * mm for w in widths], repeatRows=1 if head else 0)
        s = [('FONT', (0, 0), (-1, -1), FONT, 8.8), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
             ('LINEBELOW', (0, 0), (-1, -1), 0.3, colors.HexColor('#BFBFBF')),
             ('TOPPADDING', (0, 0), (-1, -1), 2.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5)]
        if head:
            s += [('FONT', (0, 0), (-1, 0), BOLD, 8.8), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(NAVY)),
                  ('TEXTCOLOR', (0, 0), (-1, 0), colors.white)]
        t.setStyle(TableStyle(s))
        return t

    # data
    rows, n_sheets, n_pieces = [], 0, 0
    per_dxf = collections.OrderedDict()
    for m in MATERIALS:
        use, missing = assign(m)
        assert not missing, m[0]
        for i, put in use:
            for p in put:
                name = dxf_name(p[0] if isinstance(p[0], tuple) else (p[0], None, None, 600, 500))
                n = len(pieces(p[1], p[2]))
                rows.append([str(len(rows) + 1), m[0], m[1] + '-%d' % (i + 1), m[2] + ' mm', name[:-4], str(n)])
                per_dxf.setdefault(name, [n, []])[1].append(m[1] + '-%d' % (i + 1))
                n_sheets += 1
                n_pieces += n
    story = [P('Waterjet cutting of test specimens', 't'),
             P('Order specification  ·  Mohr lab, ETH Zurich  ·  version %s  ·  %s' % (VERSION, DATE), 'st'),
             Spacer(1, 8),
             table([['Materials', 'Sheets to cut', 'Cutting plans (DXF)', 'Pieces in all', 'Contact'],
                    [str(len(MATERIALS)), str(n_sheets), str(len(per_dxf)), str(n_pieces), Paragraph(CONTACT, st['p'])]],
                   [22, 24, 32, 24, 72]),
             Spacer(1, 4),
             P('This version <b>replaces all earlier versions</b> (v20261113). Please use only the files of this package '
               '(file names ending in <b>_%s</b>).' % VERSION),
             P('1. Content of the package', 'h'),
             table([['File', 'Content']] + [[a, Paragraph(b, st['p'])] for a, b in files], [55, 119]),
             P('2. What to cut', 'h'),
             P('One row per physical sheet, in the cutting order. The sheet ID (e.g. 2020_06_03_A-1) is written on '
               'the sheet. The same DXF is cut on several materials.'),
             table([['#', 'Material', 'Sheet ID', 'Thickness', 'Cutting plan (DXF)', 'Pieces']] + rows,
                   [8, 24, 30, 16, 82, 14]),
             PageBreak(),
             P('3. DXF conventions', 'h'),
             table([['Item', 'Convention'],
                    ['Format, units', Paragraph('AutoCAD 2000 DXF (AC1015), millimetres; checked with an audit: no '
                                                'error', st['p'])],
                    ['Sheet frame', Paragraph('layer SHEET (colour 7): rectangle 500 × 600 mm, origin (0, 0) = '
                                              'bottom-left corner; the 600 mm side (vertical) is the rolling '
                                              'direction (RD)', st['p'])],
                    ['Pieces', Paragraph('one block (INSERT) per piece; explode the blocks if your CAM needs it',
                                         st['p'])],
                    [Paragraph('Cutting quality', st['p']),
                     Paragraph('layer <b>Q3_NORMAL</b> (colour 3, green): outline, normal quality<br/>'
                               'layer <b>Q4_MEDIUM</b> (colour 4, cyan): gauge sections, medium quality<br/>'
                               'layer <b>Q5_HIGH</b> (colour 5, blue): notch codes and notch radii, highest quality',
                               st['p'])],
                    ['Drawings', Paragraph('DXF_drawings/: one PDF per DXF, same name, with RD, qualities, clamping '
                                           'zones', st['p'])]],
                  [34, 140]),
             P('4. Mikrostegs and lead-ins', 'h'),
             Table([[Image(os.path.join(tmp, 'mikrosteg.png'), width=72 * mm, height=40 * mm),
                     [P('Made <b>exactly as on your sample Muster_Anschnitt.dxf</b>: every specimen has 2 recesses '
                        'R 1.5 mm; each recess is opened over <b>1.2 mm</b> at its bottom (Mikrosteg) and a straight '
                        '<b>lead-in of 3.5 mm</b> starts at one end of the opening, 2.1 mm outside the part.'),
                      P('The Mikrostegs and lead-ins are drawn in the DXF: no micro-joint or lead-in to add. '
                        'Checked against your sample: 0.0003 mm.'),
                      P('The calibration part WJ_CAL has no Mikrosteg (your file as received, see 7).')]]],
                   colWidths=[76 * mm, 98 * mm], style=[('VALIGN', (0, 0), (-1, -1), 'TOP')]),
             P('5. Spacing and clamping zones', 'h'),
             Table([[Image(os.path.join(tmp, 'clamps.png'), width=66 * mm, height=75 * mm),
                     [P('<b>Clamping zones</b> as marked by you on INT66_1_SHEET_1_v20261113 (magenta), kept free '
                        'on every plan:'),
                      B('band 20 × 100 mm in the bottom-left corner, along the left edge;'),
                      B('50 × 50 mm on the bottom edge, x = 100-150 mm;'),
                      B('50 × 50 mm on the bottom edge, x = 400-450 mm.'),
                      P('Every piece is at least <b>10 mm</b> from these zones.'),
                      P('<b>Between two pieces</b>: at least <b>5 mm</b>, also in front of every lead-in.'),
                      P('<b>To the sheet edges</b>: at least 10 mm (INT66, FAST66) or 20 mm (SLOW78, INTFAST36).'),
                      P('All plans checked by reading the DXF back: gaps, margins, empty clamping zones, every '
                        'specimen and its code.')]]],
                   colWidths=[70 * mm, 104 * mm], style=[('VALIGN', (0, 0), (-1, -1), 'TOP')]),
             PageBreak(),
             P('6. Positioning on the sheet', 'h'),
             B('Lay the plan in the <b>bottom-left corner</b> of the sheet (origin of the DXF), with the <b>600 mm '
               'side of the plan along the rolling direction (RD) of the sheet</b>. The RD is the first dimension of '
               'every size in the lists (RD × TD).'),
             B('The real sheets differ by a few mm from 600 × 500 mm (sizes per sheet in 03_Sheet_Assignment.pdf); '
               'the plans keep at least 10 mm to every edge of a 600 × 500 mm sheet.'),
             B('Some sheets have edges that are not straight (noted in 03_Sheet_Assignment.pdf): please take the '
               'reference on the straight corner.'),
             B('The pieces must not be turned or mirrored: their orientation to the RD is part of the test.'),
             P('7. Waterjet calibration part (WJ_CAL)', 'h'),
             Table([[Image(os.path.join(tmp, 'cal.png'), width=34 * mm, height=40 * mm),
                     [P('Your file <b>Testteil_ETH_Probe.dxf</b>, unchanged (20 × 25 mm, layer Q3_NORMAL): '
                        '<b>1 per sheet</b>, placed in the free room of the plan.')]]],
                   colWidths=[40 * mm, 134 * mm], style=[('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]),
             P('8. Pieces to note', 'h'),
             table([['Piece', 'Where', 'Note'],
                    ['W_FULL (strip 30 × 140 mm)', 'SLOW78-1', Paragraph(
                        'top-left corner chamfered 8 mm (other corners 5 mm): marks the RD, keep as drawn', st['p'])],
                    ['DUMMY_10 / 11 / 12', 'INT66, INTFAST36', Paragraph(
                        'specimens with a notch at the foot beside the Mikrosteg (left, right, both): cut as drawn',
                        st['p'])],
                    ['Notch codes', 'every specimen', Paragraph(
                        '5 small notches at one end: they identify the specimen; highest quality (Q5)',
                        st['p'])]],
                   [44, 34, 96]),
             Spacer(1, 3),
             Image(os.path.join(tmp, 'dummies.png'), width=120 * mm, height=41 * mm),
             P('9. After cutting', 'h'),
             B('Please keep the pieces of each sheet together and label them with the sheet ID.'),
             P('10. Points to confirm', 'h'),
             table([['#', 'Question'],
                    ['1', Paragraph('Clamping zones: are the 3 zones of section 5 the ones you marked? (read on your PDF, '
                                    '±1 mm)', st['p'])],
                    ['2', Paragraph('Calibration part WJ_CAL: cut as in your file, without Mikrosteg?', st['p'])]],
                   [10, 164]),
             P('11. Revision history', 'h'),
             table([['Version', 'Date', 'Change'],
                    ['v20261113', '13/11/2026', 'first templates'],
                    [VERSION, DATE, Paragraph('new specimen geometries with Mikrosteg and lead-in (your sample), your '
                                              'clamping zones, 1 calibration part per sheet, added specimens and '
                                              'dummies; large sheets 900 × 1140 not part of this order', st['p'])]],
                   [24, 24, 126])]

    def footer(c, doc):
        c.saveState()
        c.setFont(FONT, 7.5)
        c.setFillColor(colors.HexColor(GREY))
        c.drawString(18 * mm, 10 * mm, 'Mohr lab, ETH Zurich  ·  waterjet order specification  ·  %s' % VERSION)
        c.drawRightString(A4[0] - 18 * mm, 10 * mm, 'page %d' % doc.page)
        c.restoreState()

    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title='Waterjet order specification %s' % VERSION,
                            author='Mohr lab, ETH Zurich')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return per_dxf, n_sheets, n_pieces


def main():
    src = os.path.abspath(sys.argv[1])
    name = 'ETH_Qualicut_%s' % VERSION
    out = os.path.join(os.path.dirname(src), name)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, 'DXF'))
    os.makedirs(os.path.join(out, 'DXF_drawings'))
    tmp = os.path.join(out, '_tmp')
    os.makedirs(tmp)
    fig_clamps(os.path.join(tmp, 'clamps.png'))
    fig_mikrosteg(os.path.join(tmp, 'mikrosteg.png'))
    fig_cal(os.path.join(tmp, 'cal.png'))
    fig_dummies(os.path.join(tmp, 'dummies.png'))
    for f in sorted(glob.glob(os.path.join(src, 'dxf', '*.dxf'))):
        shutil.copy(f, os.path.join(out, 'DXF'))
        shutil.copy(f[:-4] + '.pdf', os.path.join(out, 'DXF_drawings'))
    for a, b in (('cutting_list.pdf', '02_Cutting_List.pdf'), ('instructions.pdf', '03_Sheet_Assignment.pdf'),
                 ('templates.pdf', '04_Template_Content.pdf')):
        shutil.copy(os.path.join(src, a), os.path.join(out, b))
    files = [('01_Order_Specification.pdf', 'this document'),
             ('02_Cutting_List.pdf', 'materials in the cutting order, thickness, DXF of every sheet'),
             ('03_Sheet_Assignment.pdf', 'per material: which physical sheet (ID, real size) gets which DXF, drawn '
                                         'on the real sheets'),
             ('04_Template_Content.pdf', 'content of every cutting plan (for information)'),
             ('DXF/', '%d cutting plans (DXF)' % len(glob.glob(os.path.join(out, 'DXF', '*.dxf')))),
             ('DXF_drawings/', 'one PDF drawing per DXF, same name'),
             ('00_README.txt', 'short version of this list')]
    per_dxf, n_sheets, n_pieces = spec(os.path.join(out, '01_Order_Specification.pdf'), files, tmp)
    shutil.rmtree(tmp)
    with open(os.path.join(out, '00_README.txt'), 'w', encoding='utf-8') as f:
        f.write('Waterjet cutting of test specimens - Mohr lab, ETH Zurich - version %s (%s)\n' % (VERSION, DATE))
        f.write('Replaces all earlier versions. Contact: %s\n\n' % CONTACT)
        f.write('%d materials, %d sheets to cut, %d cutting plans, %d pieces in all.\n\n'
                % (len(MATERIALS), n_sheets, len(per_dxf), n_pieces))
        for a, b in files[:-1]:
            f.write('%-26s %s\n' % (a, b))
        f.write('\nCutting plans and the sheets they are cut on:\n')
        for d, (n, ids) in per_dxf.items():
            f.write('  %s  (%d pieces)\n      %s\n' % (d, n, ', '.join(ids)))
        f.write('\nStart with 01_Order_Specification.pdf (conventions, Mikrostegs, clamping zones, points to '
                'confirm).\n')
    z = out + '.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for root, _, fs in os.walk(out):
            for f in sorted(fs):
                p = os.path.join(root, f)
                zf.write(p, os.path.relpath(p, os.path.dirname(out)))
    print('written %s and %s (%d sheets, %d DXF, %d pieces)' % (out, z, n_sheets, len(per_dxf), n_pieces))


if __name__ == '__main__':
    main()
