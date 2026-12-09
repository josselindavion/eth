"""ETH corporate-design constants and helpers shared by all video parts.

Colours: the 7 ETH CD colours (ethz.ch corporate design); at most two per scene; white text on colour.
Font: Calibri as in the IFC slide deck, rendered with Carlito (same metrics).
"""
import pickle
import os

from shapely import affinity

W, H, FPS = 1920, 1080, 25

# Palette of the IFC slide deck (IFC_slides_Josselin_v25.pptx), so the films match the presentation:
# navy titles and labels, orange accent, light-blue fills, grey specimens, red for "bad".
ETH = {
    'blue': '#1F497D', 'petrol': '#3F5F8F', 'green': '#627313', 'bronze': '#C8743C',
    'red': '#C00000', 'purple': '#7A40A1', 'grey': '#787A81',
}
ORANGE = '#C8743C'
BLUE_MID = '#849DC5'
BLUE_LIGHT = '#DCE6F2'      # light navy for fills (graphics only)
INK = '#000000'
MUTED = '#595959'
FONT_FACE = 'Carlito'       # metric clone of Calibri, the deck font
FONT = "'Carlito', 'Calibri', sans-serif"

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, '..', 'part1', 'work')

TYPE_INFO = {     # display name, short description (English, on screen)
    'UT40': ('UT40', 'Uniaxial tension'),
    'NT20': ('NT20', 'Notched, R 20 mm'),
    'NT06': ('NT06', 'Notched, R 6.67 mm'),
    'CHD48': ('CHD48', 'Central hole, Ø 4.8 mm'),
    'SHMD': ('SH', 'Shear'),
    'MNAK_RECT_HOLE': ('MNAK', 'Mini-Nakajima'),
}


def load_sheet():
    """Real specimens of the cutting template SLOWINTFAST_210 (900 x 1140 mm): list of dict(poly, alias, angle, rot)."""
    return pickle.load(open(os.path.join(WORK, 'large_sheet.pkl'), 'rb'))


def canonical(piece):
    """Specimen polygon rotated back to its catalogue pose (long axis horizontal), centred on (0, 0)."""
    p = affinity.rotate(piece['poly'], -piece['rot'], origin='centroid')
    c = p.minimum_rotated_rectangle.centroid
    p = affinity.translate(p, -c.x, -c.y)
    # notch code on top: the end with more outline vertices (the code notches) goes up
    y0, y1 = p.bounds[1], p.bounds[3]
    h = 0.12 * (y1 - y0)
    top = sum(1 for x, y in p.exterior.coords if y > y1 - h)
    bot = sum(1 for x, y in p.exterior.coords if y < y0 + h)
    if bot > top:
        p = affinity.rotate(p, 180, origin=(0, 0))
    return p


def svg_path(poly, sx=1.0, sy=-1.0, ox=0.0, oy=0.0):
    """SVG path (evenodd) of a shapely Polygon; y flipped by default (DXF y up -> SVG y down)."""
    def ring(r):
        pts = ['%.2f,%.2f' % (ox + sx * x, oy + sy * y) for x, y in r.coords]
        return 'M' + ' L'.join(pts) + ' Z'
    return ' '.join([ring(poly.exterior)] + [ring(i) for i in poly.interiors])
