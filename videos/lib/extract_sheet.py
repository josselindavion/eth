"""Extract the real specimen outlines of the cutting template SLOWINTFAST_210 (900 x 1140 mm) into
videos/part1/work/large_sheet.pkl, used by eth_style.load_sheet(). Run once: python3 videos/lib/extract_sheet.py"""
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DXF = os.path.join(HERE, '..', '..', 'cutting-sheets', 'delivery', 'templates_2026-11-13', 'dxf',
                   'ETH_900x1140mm_SLOWINTFAST_210_1_SHEET_1_v20261113.dxf')
sys.path.insert(0, os.path.join(HERE, '..', '..', 'cutting-sheets', 'scripts'))
import sheetlib as sl  # noqa: E402

ALIAS = {'UT_L106': 'UT40', 'UT_L81': 'SHMD', 'CH_D4.8_L106': 'CHD48', 'NT_R6.67_L106': 'NT06',
         'NT_R20.00_L106': 'NT20', 'CH_D7.8_L80': 'MNAK_RECT_HOLE', 'BLANK_80x54': 'MNAK_RECT_FULL',
         'STRIP_140x30': 'LASER'}


def long_axis_deg(poly):
    """Angle (deg) of the long side of the minimum rotated rectangle."""
    import math
    pts = list(poly.minimum_rotated_rectangle.exterior.coords)
    e = [(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(2)]
    v = max(e, key=lambda d: d[0] ** 2 + d[1] ** 2)
    return math.degrees(math.atan2(v[1], v[0]))


def main():
    pcs = sl.pieces(sl.Drawing(DXF))
    out = []
    for p in pcs:
        out.append(dict(poly=p.poly, alias=ALIAS.get(p.kind, p.kind), angle='', rot=long_axis_deg(p.poly) - 90.0,
                        index='', kind=p.kind))
    dst = os.path.join(HERE, '..', 'part1', 'work', 'large_sheet.pkl')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    pickle.dump(out, open(dst, 'wb'))
    print(dst, len(out))


if __name__ == '__main__':
    main()
