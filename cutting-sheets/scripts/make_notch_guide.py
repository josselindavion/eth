"""One-page lookup card: read the INDEX of a specimen from its notch code.

Output: cutting-sheets/guides/notch_code_reading_guide.pdf
Run:    py -3.1 make_notch_guide.py
"""
import os
import sys

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from notchcode import PATTERNS   # noqa: E402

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
WIDE = HexColor('#e8590c')
RATE = {1: 'slow', 4: 'medium', 7: 'high'}

W, H = A4
M = 40


def text(c, x, y, s, size=10, bold=False, color=INK, anchor='l'):
    c.setFont(BOLD if bold else FONT, size)
    c.setFillColor(color)
    {'l': c.drawString, 'c': c.drawCentredString, 'r': c.drawRightString}[anchor](x, y, s)


def edge(c, x0, ytop, notches, s, land=1.5):
    """Head edge with 5 notches; lands drawn equal (their width does not matter for the index)."""
    depth, body = 3.0, 4.5
    length = sum(notches) + 4 * land
    left, right = x0 - 3 * s, x0 + (length + 3) * s
    ybot = ytop - body * s
    p = c.beginPath()
    p.moveTo(left, ybot)
    p.lineTo(left, ytop - 1.5 * s)
    p.lineTo(left + 1.5 * s, ytop)
    x = x0
    for w in notches:
        p.lineTo(x, ytop)
        p.lineTo(x, ytop - depth * s)
        p.lineTo(x + w * s, ytop - depth * s)
        p.lineTo(x + w * s, ytop)
        x += (w + land) * s
    p.lineTo(right, ytop)
    p.lineTo(right, ybot)
    p.close()
    c.setFillColor(METAL)
    c.setStrokeColor(METAL_D)
    c.setLineWidth(1)
    c.drawPath(p, fill=1, stroke=1)
    x = x0
    for w in notches:                      # colour the wide notches
        if w > 1.5:
            c.setFillColor(WIDE)
            c.rect(x + 1, ytop - depth * s + 1, w * s - 2, depth * s - 1, stroke=0, fill=1)
        x += (w + land) * s


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    c = canvas.Canvas(OUT, pagesize=A4)
    c.setTitle('Notch code - index lookup')
    text(c, M, H - M - 12, 'Specimen index: lookup card', 22, True)
    text(c, M, H - M - 36, 'Code on top, chamfered corner on the left. Look only at the 5 notches:', 11)
    text(c, M, H - M - 52, 'which 2 are wide (orange)? Find the same picture below.', 11)

    s = 8
    cw, ch = (W - 2 * M) / 3, 200
    top = H - M - 76
    for k, idx in enumerate(range(1, 10)):
        row, col = divmod(k, 3)
        x, y = M + col * cw, top - row * ch
        c.setStrokeColor(HexColor('#d0d4d9'))
        c.setLineWidth(0.8)
        c.roundRect(x + 4, y - ch + 10, cw - 8, ch - 10, 8, stroke=1, fill=0)
        if col == 0:
            text(c, x + 14, y - 24, RATE[idx].upper(), 9, True, MUTED)
        text(c, x + cw / 2, y - 72, str(idx), 44, True, INK, 'c')
        notches = PATTERNS[idx]
        width = (sum(notches) + 4 * 1.5 + 6) * s
        edge(c, x + (cw - width) / 2 + 3 * s, y - 104, notches, s)
        wide = tuple(str(i + 1) for i, w in enumerate(notches) if w > 1.5)
        text(c, x + cw / 2, y - 172, 'wide notches: %s and %s' % wide, 9, False, MUTED, 'c')

    y = top - 3 * ch - 10
    text(c, M, y, 'Index 1-3 = slow, 4-6 = medium, 7-9 = high (1st, 2nd, 3rd repeat).', 10, True)
    text(c, M, y - 16, 'Gaps between the notches can look different: ignore them, only the notches count.',
         9, color=MUTED)
    c.showPage()
    c.save()
    print('wrote', os.path.normpath(OUT))


if __name__ == '__main__':
    main()
