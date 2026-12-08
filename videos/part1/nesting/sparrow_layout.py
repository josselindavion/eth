"""Real Sparrow layouts (through the project's wrapper cutting-sheets/scripts/placement.py) for the nesting video."""
import json
import os
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'lib'))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'cutting-sheets', 'scripts'))
import eth_style as es   # noqa: E402
import placement         # noqa: E402

TYPES = ['UT40', 'NT20', 'NT06', 'CHD48', 'SHMD', 'MNAK_RECT_HOLE']
MIX = ['UT40', 'NT20', 'UT40', 'SHMD', 'NT06', 'CHD48', 'SHMD', 'UT40', 'NT20', 'NT06', 'CHD48', 'SHMD']


def run(W, H, n, n_mnak=2, gap=3.0, margin=6.0, seconds=25, seed=1, keepouts=None, forbidden=None):
    sh = es.load_sheet()
    polys = {t: es.canonical([x for x in sh if x['alias'] == t][0]) for t in TYPES}
    kinds = ['MNAK_RECT_HOLE'] * n_mnak + [MIX[i % len(MIX)] for i in range(n)]
    specs = [dict(T=SimpleNamespace(kind=k, alias=k), rot=(0.0 if k == 'MNAK_RECT_HOLE' else 90.0), angle=0)
             for k in kinds]
    m = dict(left=margin, bottom=margin, right=margin, top=margin)
    lim = H - margin
    free = None
    if forbidden:
        from shapely.geometry import box
        from shapely.ops import unary_union
        free = box(margin, margin, W - margin, H - margin).difference(unary_union(list(forbidden) + list(keepouts or [])))
    placed, top = placement.sparrow(specs, polys, W, gap, m, seconds, seed=seed, target=lim, keepouts=keepouts,
                                    lim=lim, forbidden=forbidden, free=free)
    return placed, top, lim


if __name__ == '__main__':
    W, H = 420.0, 330.0
    for n in (int(a) for a in sys.argv[1:]):
        placed, top, lim = run(W, H, n)
        print(n, 'top', round(top, 1), 'lim', lim, 'OK' if top <= lim else 'too long')
        if placed and top <= lim:
            print(placed[0])
