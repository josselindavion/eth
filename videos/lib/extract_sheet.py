"""Extract the real specimen outlines of the cutting template SLOWINTFAST_210 (900 x 1140 mm) into
videos/part1/work/large_sheet.pkl, used by eth_style.load_sheet(). Run once: python3 videos/lib/extract_sheet.py"""
import csv
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, '..', '..', 'cutting-sheets', 'runs', 'MOD_A_LARGE_900x1140mm_WATERJET')
sys.path.insert(0, os.path.join(HERE, '..', '..', 'cutting-sheets', 'scripts'))
import sheetlib as sl  # noqa: E402


def main():
    pcs = sl.pieces(sl.Drawing(os.path.join(RUN, 'MOD_A_LARGE_900x1140mm_WATERJET.dxf')))
    reg = list(csv.DictReader(open(os.path.join(RUN, 'registry.csv'))))
    out = []
    for p in pcs:
        c = p.poly.centroid
        r = min(reg, key=lambda r: (float(r['x_on_sheet_mm']) - c.x) ** 2 + (float(r['y_on_sheet_mm']) - c.y) ** 2)
        out.append(dict(poly=p.poly, alias=r['alias'], angle=r['angle_deg'], rot=float(r['rotation_on_sheet_deg']),
                        index=r['index'], kind=p.kind))
    dst = os.path.join(HERE, '..', 'part1', 'work', 'large_sheet.pkl')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    pickle.dump(out, open(dst, 'wb'))
    print(dst, len(out))


if __name__ == '__main__':
    main()
