"""Make a 2-page A4 guide for reading the notch code (Interleaved 2 of 5) of a specimen by eye.

Output: cutting-sheets/guides/notch_code_reading_guide.pdf
Run:    py -3.1 make_notch_guide.py
"""
import os
import sys

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from notchcode import ANGLE_STEP, PATTERNS, WEIGHTS, elements   # noqa: E402

OUT = os.path.join(HERE, '..', 'guides', 'notch_code_reading_guide.pdf')

FONT, BOLD = 'Helvetica', 'Helvetica-Bold'
found = []
for name, f in (('Sans', 'DejaVuSans.ttf'), ('Sans-Bold', 'DejaVuSans-Bold.ttf')):
    for d in ('/usr/share/fonts/truetype/dejavu', 'C:/Windows/Fonts'):
        if os.path.exists(os.path.join(d, f)):
            pdfmetrics.registerFont(TTFont(name, os.path.join(d, f)))
            found.append(name)
            break
if len(found) == 2:
    FONT, BOLD = 'Sans', 'Sans-Bold'

INK = HexColor('#1f2328')
MUTED = HexColor('#6b7280')
METAL = HexColor('#9aa3ad')
METAL_D = HexColor('#5b6670')
NOTCH = HexColor('#e8590c')     # wide notch highlight (index)
LAND = HexColor('#1c6dd0')      # wide land highlight (angle)
PALE = HexColor('#f3f4f6')

W, H = A4
M = 42


def text(c, x, y, s, size=10, bold=False, color=INK, anchor='l'):
    c.setFont(BOLD if bold else FONT, size)
    c.setFillColor(color)
    {'l': c.drawString, 'c': c.drawCentredString, 'r': c.drawRightString}[anchor](x, y, s)


def para(c, x, y, lines, size=10, lead=14, color=INK):
    """Lines may be (str, bold) tuples or plain strings."""
    for ln in lines:
        s, b = (ln, False) if isinstance(ln, str) else ln
        text(c, x, y, s, size, b, color)
        y -= lead
    return y


def digit(widths):
    wide = [WEIGHTS[i] for i, w in enumerate(widths) if w > 1.5]
    return sum(wide) % 11


def draw_code(c, x0, ytop, a_digit, index, s, labels=True, weights=True):
    """Draw a head edge with its code. x0 = left of E1, ytop = top edge, s = pt per mm."""
    els = elements(a_digit, index)
    depth, body = 3.0, 7.0
    length = sum(w for _, w in els)
    left, right = x0 - 5 * s, x0 + (length + 5) * s
    ybot = ytop - body * s
    ch = 2.0 * s                       # chamfer on the left corner
    # metal outline with notches
    p = c.beginPath()
    p.moveTo(left, ybot)
    p.lineTo(left, ytop - ch)
    p.lineTo(left + ch, ytop)
    x = x0
    p.lineTo(x, ytop)
    for kind, w in els:
        if kind == 'E':
            p.lineTo(x, ytop)
            p.lineTo(x, ytop - depth * s)
            p.lineTo(x + w * s, ytop - depth * s)
            p.lineTo(x + w * s, ytop)
        x += w * s
    p.lineTo(right, ytop)
    p.lineTo(right, ybot)
    p.close()
    c.setFillColor(METAL)
    c.setStrokeColor(METAL_D)
    c.setLineWidth(1)
    c.drawPath(p, fill=1, stroke=1)
    # break line at the bottom (the head continues)
    c.setStrokeColor(white)
    c.setLineWidth(3)
    c.line(left - 1, ybot, right + 1, ybot)
    c.setStrokeColor(METAL_D)
    c.setLineWidth(0.8)
    c.setDash(3, 2)
    c.line(left, ybot, right, ybot)
    c.setDash()

    if not labels:
        return els
    # element highlight + labels
    x = x0
    ne = nl = 0
    for kind, w in els:
        wpt = w * s
        wide = w > 1.5
        if kind == 'E':
            ne += 1
            if wide:
                c.setFillColor(NOTCH)
                c.rect(x + 1, ytop - depth * s + 1, wpt - 2, depth * s - 1, stroke=0, fill=1)
            text(c, x + wpt / 2, ytop + 6, 'E%d' % ne, 9, True, NOTCH if wide else INK, 'c')
            text(c, x + wpt / 2, ytop + 18, '%g mm' % w, 7, False, MUTED, 'c')
            if weights:
                text(c, x + wpt / 2, ytop - depth * s + 4, str(WEIGHTS[ne - 1]), 8, True,
                     white if wide else MUTED, 'c')
        else:
            nl += 1
            if wide:
                c.setFillColor(LAND)
                c.rect(x + 1, ytop - depth * s, wpt - 2, depth * s - 1, stroke=0, fill=1)
            text(c, x + wpt / 2, ytop - depth * s - 12, 'P%d' % nl, 9, True, LAND if wide else INK, 'c')
            text(c, x + wpt / 2, ytop - depth * s - 23, '%g mm' % w, 7, False, MUTED, 'c')
            if weights:
                text(c, x + wpt / 2, ytop - depth * s + 4, str(WEIGHTS[nl - 1]), 8, True,
                     white if wide else MUTED, 'c')
        x += wpt
    # implicit P5
    text(c, x + 2.5 * s, ytop - depth * s - 12, 'P5', 9, True, MUTED, 'c')
    text(c, x + 2.5 * s, ytop - depth * s - 23, 'rest of head', 7, False, MUTED, 'c')
    text(c, x + 2.5 * s, ytop - depth * s + 4, '0', 8, True, MUTED, 'c')
    return els


def page1(c):
    text(c, M, H - M - 10, 'How to read a specimen notch code', 20, True)
    text(c, M, H - M - 30, 'A small barcode of notches on the edge of one head gives the index and the angle.', 10, color=MUTED)

    # step 1
    y = H - M - 66
    text(c, M, y, '1   Hold the specimen right', 13, True)
    y = para(c, M + 18, y - 18, [
        'Code on top, chamfered corner on the left. Read from left to right.',
        'Backlit, notches look white and lands (metal) look black.',
    ])

    # big example
    s = 24
    x0 = M + 95
    ytop = y - 48
    els = draw_code(c, x0, ytop, 3, 5, s)
    text(c, M, ytop - 7.5 * s - 18, 'Example drawn enlarged (the real code is 12 to 13 mm long, notches 3 mm deep).',
         8, color=MUTED)

    # step 2
    y = ytop - 7.5 * s - 48
    text(c, M, y, '2   Look at each element: narrow (1 mm) or wide (2 mm)?', 13, True)
    y = para(c, M + 18, y - 18, [
        'There are 5 notches (E1 to E5) and 5 lands (P1 to P5). P5 is not cut: it is the rest of the head.',
        ('In each group exactly 2 elements are wide.', True),
        'Wide is easy to see: it is twice the narrow one.',
    ])

    # step 3
    y -= 14
    text(c, M, y, '3   Add the weights of the 2 wide elements', 13, True)
    y = para(c, M + 18, y - 18, [
        'Weights, from left to right:   1   2   4   7   0',
        'Sum of the 2 wide weights = the digit.   Special case: 4 + 7 = 11 means 0.',
    ])
    # result boxes
    y -= 10
    bw, bh = (W - 2 * M - 16) / 2, 78
    eN = [w for k, w in els if k == 'E']
    lN = [w for k, w in els if k == 'P'] + [1.0]
    for i, (col, title, wid, res) in enumerate((
            (NOTCH, 'Notches  \u2192  INDEX', eN, 'index'),
            (LAND, 'Lands  \u2192  ANGLE', lN, 'angle'))):
        bx = M + i * (bw + 16)
        c.setFillColor(PALE)
        c.setStrokeColor(col)
        c.setLineWidth(1.5)
        c.roundRect(bx, y - bh, bw, bh, 6, stroke=1, fill=1)
        text(c, bx + 12, y - 18, title, 11, True, col)
        wide_i = [j for j, w in enumerate(wid) if w > 1.5]
        names = ['%s%d' % ('E' if i == 0 else 'P', j + 1) for j in wide_i]
        wsum = ' + '.join(str(WEIGHTS[j]) for j in wide_i)
        d = digit(wid)
        text(c, bx + 12, y - 38, 'Wide: %s   \u2192   %s = %d' % (', '.join(names), wsum, d), 10)
        if i == 0:
            text(c, bx + 12, y - 60, 'Index = %d' % d, 14, True)
        else:
            text(c, bx + 12, y - 60, 'Angle = %d \u00d7 15\u00b0 = %d\u00b0' % (d, d * ANGLE_STEP), 14, True)
    y -= bh + 26

    # tip
    c.setFillColor(HexColor('#fff4e6'))
    c.setStrokeColor(NOTCH)
    c.setLineWidth(1)
    c.roundRect(M, y - 58, W - 2 * M, 58, 6, stroke=1, fill=1)
    para(c, M + 12, y - 18, [
        ('Only ONE wide land among P1 to P4?', True),
        'Then the second wide one is P5 (rest of the head, weight 0): angle digit = weight of the one you see.',
        'Same for notches: if E5 is wide, it adds 0.',
    ], size=9.5, lead=13)
    text(c, M, M - 10, 'Decoder card on page 2.  Source: notchcode.py (lab document "Specimen ID").', 8,
         color=MUTED)


def bars(c, x, y, widths, s, col):
    """Small bar pattern: wide elements are filled, narrow ones outlined."""
    for w in widths:
        c.setStrokeColor(col)
        c.setLineWidth(0.8)
        c.setFillColor(col if w > 1.5 else white)
        c.rect(x, y, w * s - 2, 14, stroke=1, fill=1)
        x += w * s + 2


def page2(c):
    text(c, M, H - M - 10, 'Decoder card', 20, True)
    text(c, M, H - M - 30, 'Match the narrow / wide pattern, read the digit. Same table for notches and lands (P5 included).', 10, color=MUTED)

    y = H - M - 62
    cols = [M, M + 50, M + 190, M + 300]
    for x, h in zip(cols, ('Digit', 'Pattern (1st \u2192 5th)', 'Wide elements', 'Weights')):
        text(c, x, y, h, 9, True, MUTED)
    y -= 8
    for d in range(10):
        y -= 26
        if d % 2 == 0:
            c.setFillColor(PALE)
            c.rect(M - 6, y - 7, 380, 26, stroke=0, fill=1)
        text(c, cols[0] + 10, y, str(d), 14, True)
        bars(c, cols[1], y - 2, PATTERNS[d], 13, INK)
        wide = [i for i, w in enumerate(PATTERNS[d]) if w > 1.5]
        text(c, cols[2], y + 2, '%d and %d' % (wide[0] + 1, wide[1] + 1), 10)
        ws = ' + '.join(str(WEIGHTS[i]) for i in wide)
        text(c, cols[3], y + 2, ws + ('  (= 11 \u2192 0)' if d == 0 else ''), 10)

    # angle table (right)
    rx = M + 400
    ty = H - M - 62
    text(c, rx, ty, 'Angle digit', 9, True, MUTED)
    text(c, rx + 75, ty, 'Angle', 9, True, MUTED)
    ty -= 8
    for d in range(10):
        ty -= 26
        if d % 2 == 0:
            c.setFillColor(PALE)
            c.rect(rx - 6, ty - 7, 120, 26, stroke=0, fill=1)
        text(c, rx + 20, ty, str(d), 12, True, LAND)
        text(c, rx + 75, ty, '%d\u00b0' % (d * ANGLE_STEP), 12)
    text(c, rx, ty - 22, '150\u00b0, 165\u00b0: not codable', 8, color=MUTED)

    # index table
    y -= 50
    text(c, M, y, 'Index  \u2192  strain rate and repeat', 13, True)
    y -= 22
    rows = [('Index', 'Strain rate', 'Repeat'),
            ('1, 2, 3', 'slow', '1st, 2nd, 3rd'),
            ('4, 5, 6', 'medium (int)', '1st, 2nd, 3rd'),
            ('7, 8, 9', 'high (fast)', '1st, 2nd, 3rd')]
    for k, r in enumerate(rows):
        if k and k % 2:
            c.setFillColor(PALE)
            c.rect(M - 6, y - 7, 380, 22, stroke=0, fill=1)
        for x, v in zip((M, M + 90, M + 220), r):
            text(c, x, y, v, 10 if k else 9, k == 0 or x == M, MUTED if k == 0 else (NOTCH if x == M else INK))
        y -= 22
    y = para(c, M, y - 6, [
        'Shear specimens have 2 repeats: 1-2 slow, 4-5 medium, 7-8 high.',
        'Codes are unique per specimen type within a material;',
        'two types with the same code are told apart by their shape.',
    ], size=9, lead=13, color=MUTED)

    # second example to practise
    y -= 18
    text(c, M, y, 'Try it', 13, True)
    s = 16
    draw_code(c, M + 90, y - 40, 2, 2, s, labels=False)
    c.saveState()
    c.translate(W - M, M + 12)
    c.rotate(180)
    text(c, 0, 0, 'Answer: wide notches E2, E5 \u2192 2 + 0 = index 2;  only wide land P2 (P5 is the other) '
         '\u2192 2 \u00d7 15\u00b0 = 30\u00b0', 9, color=MUTED)
    c.restoreState()
    text(c, M + 90, y - 40 - 7 * s - 16, 'Answer upside down at the bottom of the page.', 8, color=MUTED)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    c = canvas.Canvas(OUT, pagesize=A4)
    c.setTitle('Notch code reading guide')
    page1(c)
    c.showPage()
    page2(c)
    c.showPage()
    c.save()
    print('wrote', os.path.normpath(OUT))


if __name__ == '__main__':
    main()
