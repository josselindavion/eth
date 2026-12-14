# -*- coding: utf-8 -*-
"""
build_catalogue_261214.py -- Lab catalogue of the new geometries (key, 14/12/2026) in the format read by
make_templates.py: one DXF, one block per specimen, named <family>_<nn>, inserted in the model space.

    py cutting-sheets/scripts/build_catalogue_261214.py --key D:/Josselin \
        --cal cutting-sheets/catalogue/CTLG_261214/source/Testteil_ETH_Probe.dxf
    -> cutting-sheets/catalogue/specimen_templates_261214_barcoded.dxf

Content:
    - every block of barcoded_specimens/X_<type>_barcoded.dxf, N_MINA_barcoded.dxf, N_MIPU_barcoded.dxf, unchanged
      (outline with the 2 recesses R 1.5 mm, notch code, quality layers and colours of the key);
    - W_FULL (laser engraving strip) as block W_FULL_00, top-left corner chamfer 8 mm instead of 5 mm (user,
      14/12/2026; rolling direction up);
    - the waterjet calibration part of the workshop (Testteil_ETH_Probe.dxf, user 14/12/2026) as block WJ_CAL_00:
      its polyline exploded into lines and arcs, normal quality (colour 3).
The recesses stay closed half circles here: the Mikrostegs (opening + lead-in) are made by mikrosteg.py at the very
end of make_plan.py, after the checks of the plan.
"""
import argparse
import os
import sys

import ezdxf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_mikrosteg_catalogue import chamfer_top_left       # noqa: E402

OUT = os.path.join(HERE, '..', 'catalogue', 'specimen_templates_261214_barcoded.dxf')
FILES = ['X_CH05', 'X_NT06', 'X_NT20', 'X_UT40', 'X_UT100', 'X_UT15', 'X_SHHD', 'X_SHLD', 'X_SHMD', 'N_MINA', 'N_MIPU']
LAYERS = {3: 'Normal_Quality', 4: 'Medium_Quality', 5: 'High_Quality'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--key', default='D:/Josselin')
    ap.add_argument('--cal', required=True)
    a = ap.parse_args()
    out = ezdxf.new('R2010', setup=True)
    out.units = 4
    for c, n in LAYERS.items():
        out.layers.add(n, color=c)
    msp = out.modelspace()
    groups = []
    for f in FILES:
        doc = ezdxf.readfile(os.path.join(a.key, 'barcoded_specimens', f + '_barcoded.dxf'))
        groups.append(sorted(((b.name, list(b)) for b in doc.blocks if not b.name.startswith('*')),
                             key=lambda t: t[0]))
    doc = ezdxf.readfile(os.path.join(a.key, 'barcoded_specimens', 'W_FULL.dxf'))
    groups.append([('W_FULL_00', list(doc.blocks.get('W_FULL')))])
    cal = []
    for e in ezdxf.readfile(a.cal).modelspace():
        cal += list(e.virtual_entities()) if e.dxftype() == 'LWPOLYLINE' else [e]
    groups.append([('WJ_CAL_00', cal)])
    y = 0.0
    n = 0
    for g in groups:
        x = 0.0
        for name, ents in g:
            blk = out.blocks.new(name)
            for e in ents:
                c = e.copy()
                if name == 'WJ_CAL_00':
                    c.dxf.color = 3
                c.dxf.layer = LAYERS.get(c.dxf.get('color', 256), '0')
                blk.add_entity(c)
            if name == 'W_FULL_00':
                chamfer_top_left(blk)
            msp.add_blockref(name, (x, y))
            x += 200.0
            n += 1
        y -= 200.0
    out.saveas(OUT)
    print('written %s (%d blocks)' % (os.path.relpath(OUT), n))


if __name__ == '__main__':
    main()
