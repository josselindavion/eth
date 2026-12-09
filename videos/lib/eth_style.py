"""ETH corporate-design constants and helpers shared by all video parts.

Colours: the 7 ETH CD colours (ethz.ch corporate design); at most two per scene; white text on colour.
Font: Arial (CD alternative to DIN Next); rendered here with Liberation Sans (same metrics as Arial).
"""
import pickle
import os

from shapely import affinity

W, H, FPS = 1920, 1080, 25

ETH = {
    'blue': '#215CAF', 'petrol': '#007894', 'green': '#627313', 'bronze': '#8E6713',
    'red': '#B7352D', 'purple': '#A7117A', 'grey': '#6F6F6F',
}
BLUE_LIGHT = '#D3DEEF'      # lighter shade of ETH Blue for fills (graphics only)
INK = '#000000'
MUTED = '#6F6F6F'
FONT = "'Liberation Sans', Arial, sans-serif"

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
