"""Shot list (PDF checklist) of the photos and videos still to take for the 4 lab video parts."""
import os
import sys

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'shot_list.pdf')
for n, f in (('Sans', 'LiberationSans-Regular.ttf'), ('Sans-Bold', 'LiberationSans-Bold.ttf')):
    pdfmetrics.registerFont(TTFont(n, '/usr/share/fonts/truetype/liberation/' + f))
pdfmetrics.registerFontFamily('Sans', normal='Sans', bold='Sans-Bold')
BLUE, GREY = HexColor('#215CAF'), HexColor('#6F6F6F')

M, C, O = 'MISSING', 'CHECK', 'OPTIONAL'
PARTS = [
    ('Part 1 – Specimen manufacturing', [
        ('1.1', M, 'Photos of RAW (not engraved) specimens, one of each type: UT40, NT20, NT06, CHD48, SH, MNAK',
         'Nikon on tripod, top-down, same neutral background, same framing and light for all'),
        ('1.2', O, 'Top-down photo of the whole cut sheet, all 4 corners visible, no reflections',
         'For the template → real sheet transition (IMG_2527 is usable but taken at an angle)'),
        ('1.3', M, 'Video of the reaming of the CH hole (pre-treatment)', 'One wide shot + one close-up, 10–20 s each'),
        ('1.4', C, 'Macro photo of the raw CH specimen around the hole', 'Same orientation as the microscope photo hole_pre_alesage'),
        ('1.5', C, 'Macro photo of a raw shear specimen, cut zone visible', 'shear_global may do: same orientation as the micro photos'),
        ('1.6', C, 'Tell which shear micro photos are waterjet and which are after EDM',
         'shear_cut_bad / _good / _diff, shear_lat_cut_bad / _good: name or list'),
    ]),
    ('Part 2 – Specimen engraving', [
        ('2.1', O, 'One clean continuous take: robot takes a specimen in the rack and brings it to the laser',
         'Nikon on tripod, side view; existing takes already give several angles'),
        ('2.2', M, 'Cam 1 (outside camera of the laser): one photo of each specimen geometry',
         'Same camera position for all; for the simulated recognition (DXF overlay)'),
        ('2.3', M, 'Cam 1 video: specimen entering the laser', 'Start 5 s before, stop 5 s after'),
        ('2.4', M, 'Cam 2 (inside the laser) video: engraving of one specimen, start to end',
         'Real speed; check laser safety (filter, closed cover) with the person in charge'),
        ('2.5', M, 'Cam 1 video: engraved specimen leaving the laser', ''),
        ('2.6', C, 'Robot puts the engraved specimen back in the rack', 'Nikon on tripod; IMG_2682/2683 are partial'),
        ('2.7', O, 'Top-down photos of engraved specimens, all types, same framing as 1.1',
         'DSC_0159–0163 exist; same framing as the raw ones gives a raw → engraved transition'),
    ]),
    ('Part 3 – Engraving test', [
        ('3.1', M, 'Cam 2 video: engraving of the test grid sample', 'Whole grid, real speed'),
        ('3.2', M, 'Parameter map of the grid (power, speed, … of each cell)', 'Table or photo with notes: needed for the labels'),
        ('3.3', C, 'Micro photos: whole grid + extreme cells, engraved specimens',
         'Exist: white_laser_all, mid_/worst_*, overall_*, speckle_*; tell which cell each photo is'),
    ]),
    ('Part 4 – Test', [
        ('4.1', M, 'One test filmed from A to Z from 2–3 angles at the same time (same test)',
         'Wide, medium on the grips, close-up on the gauge section; tripods; start before the robot moves'),
        ('4.2', M, 'Machine cameras: images of the QR code recognition', 'Raw camera images + screenshot of the software'),
        ('4.3', C, 'Robot places the specimen, clamping', 'Exists (DSC_0155/0156, IMG_2677); a clean take of the test of 4.1'),
        ('4.4', M, 'Slow-motion video of the test (fracture)', 'Machine high-speed camera or phone slow-mo; same test as 4.1'),
        ('4.5', M, 'Force–displacement data file of the filmed test + its test reference',
         'Plus a sync event visible in video and data (e.g. fracture time)'),
        ('4.6', C, 'Robot removes the broken halves and puts them back', 'Exists (DSC_0157); a take of the test of 4.1'),
    ]),
]

st = lambda size=9, color=HexColor('#000000'), bold=False: ParagraphStyle(  # noqa: E731
    'x', fontName='Sans-Bold' if bold else 'Sans', fontSize=size, leading=size * 1.3, textColor=color)


def main():
    story = [Paragraph('Lab videos – shot list', st(18, bold=True)),
             Paragraph('Photos and videos still to take or to check. Tick when shot, then when sent.', st(9.5, GREY)),
             Spacer(1, 4 * mm)]
    rules = ('<b>Shooting rules.</b> Nikon on a tripod whenever possible · exposure, focus and white balance in manual · '
             'start 5 s before and stop 5 s after each action · for photo → microscope zooms: wide photo, then the '
             'SAME area, same orientation (note which area) · one test = video + data of the same test.')
    t = Table([[Paragraph(rules, st(9))]], colWidths=[267 * mm])
    t.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 1, BLUE), ('BACKGROUND', (0, 0), (-1, -1), HexColor('#EEF2F9')),
                           ('LEFTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 5),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
    story += [t, Spacer(1, 5 * mm)]
    cw = [12 * mm, 22 * mm, 100 * mm, 95 * mm, 19 * mm, 19 * mm]
    for title, rows in PARTS:
        head = ['#', 'Status', 'Shot', 'How / notes', 'Shot', 'Sent']
        data = [[Paragraph(h, st(8.5, white, True)) for h in head]]
        for i, s, shot, note in rows:
            data.append([Paragraph(i, st(9, bold=True)), Paragraph(s, st(8, BLUE if s == M else GREY, True)),
                         Paragraph(shot, st(9)), Paragraph(note, st(8.5, GREY)), '☐', '☐'])
        tb = Table(data, colWidths=cw, repeatRows=1)
        tb.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), BLUE), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                                ('FONTNAME', (4, 1), (5, -1), 'Sans'), ('FONTSIZE', (4, 1), (5, -1), 16),
                                ('ALIGN', (4, 0), (5, -1), 'CENTER'),
                                ('LINEBELOW', (0, 1), (-1, -1), 0.4, HexColor('#D9D9D9')),
                                ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
        story += [KeepTogether([Paragraph(title, st(13, bold=True)), Spacer(1, 2 * mm), tb]), Spacer(1, 6 * mm)]
    story.append(Paragraph('Status: MISSING = to shoot · CHECK = something exists, check or redo it · '
                           'OPTIONAL = nice to have.', st(8.5, GREY)))
    SimpleDocTemplate(OUT, pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm,
                      bottomMargin=12 * mm, title='Lab videos - shot list').build(story)
    print(OUT)


if __name__ == '__main__':
    main()
