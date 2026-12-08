"""Sparrow instances for the video: eth_sheet (all specimens along the strip) and eth_sheet_angles (specimens cut
at different angles to the rolling direction, as in the campaigns). Writes <name>.json and <name>_meta.json."""
import json
import os
import sys

from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'lib'))
import eth_style as es  # noqa: E402

SETS = {
    'eth_sheet': [('UT40', 90, 10), ('NT20', 90, 6), ('NT06', 90, 6), ('CHD48', 90, 5), ('SHMD', 90, 10),
                  ('MNAK_RECT_HOLE', 90, 2)],
    # (type, angle of the specimen axis to the strip, count): 0 = along, 90 = across, 45 / 30 / 60 = inclined
    'eth_sheet_angles': [('UT40', 90, 5), ('UT40', 45, 3), ('UT40', 0, 2), ('NT20', 90, 4), ('NT20', 30, 2),
                         ('NT06', 90, 4), ('NT06', 60, 2), ('CHD48', 90, 3), ('CHD48', 0, 2), ('SHMD', 90, 5),
                         ('SHMD', 45, 3), ('SHMD', 0, 2), ('MNAK_RECT_HOLE', 90, 2)],
}


def main(name):
    sh = es.load_sheet()
    items, meta = [], []
    for i, (t, a, n) in enumerate(SETS[name]):
        p = affinity.rotate(es.canonical([x for x in sh if x['alias'] == t][0]), a, origin=(0, 0))
        b = p.buffer(1.5, join_style=2).simplify(0.2)
        ang = [0, 90, 180, 270] if t == 'MNAK_RECT_HOLE' else [0, 180]
        items.append(dict(id=i, demand=n, orientation={'rotation': {'mode': 'discrete', 'angles': ang}},
                          shape={'type': 'simple_polygon', 'data': [[round(x, 3), round(y, 3)]
                                                                     for x, y in b.exterior.coords[:-1]]}))
        meta.append(dict(type=t, pre_rot=a, demand=n))
    json.dump(dict(name=name, items=items, strip_height=318.0), open(os.path.join(HERE, name + '.json'), 'w'))
    json.dump(meta, open(os.path.join(HERE, name + '_meta.json'), 'w'), indent=1)
    print(name, sum(m['demand'] for m in meta), 'specimens')


if __name__ == '__main__':
    for n in sys.argv[1:] or SETS:
        main(n)
