"""Shear specimen outline WITH its wire-EDM slots (not in the waterjet DXF): the slots are traced on the
microscope photo of the shear gauge (straightened, mirrored like the photos) and placed on the DXF outline by
matching the metal silhouette (scale from the gauge width, shift by correlation). Output: part1/work/sh_slots.pkl"""
import os
import pickle
import sys

import cv2
import numpy as np
from scipy.signal import fftconvolve
from shapely import affinity
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'lib'))
sys.path.insert(0, HERE)
import eth_style as es  # noqa: E402
import prep_photos as pp  # noqa: E402

A = os.path.join(HERE, '..', 'assets')


def main():
    sh = es.load_sheet()
    poly = es.canonical([x for x in sh if x['alias'] == 'SHMD'][0])
    img = cv2.imread(os.path.join(A, 'micro_shear_global.png'))
    m = pp.metal_mask(img)                               # filled silhouette (slots filled)
    # slots: inside the straight gauge body (rows where the width is the body width), not metal
    h = m.shape[0]
    rows = [r for r in range(h) if np.count_nonzero(m[r])]
    wr = {r: np.ptp(np.nonzero(m[r])[0]) for r in rows}
    wmed = np.median([wr[r] for r in rows if 0.35 * h < r < 0.65 * h])
    xl = np.median([np.nonzero(m[r])[0].min() for r in rows if 0.35 * h < r < 0.65 * h])
    xr = np.median([np.nonzero(m[r])[0].max() for r in rows if 0.35 * h < r < 0.65 * h])
    body = [r for r in rows if wr[r] < 1.06 * wmed]
    r0, r1 = min(r for r in body if r > 0.15 * h), max(r for r in body if r < 0.85 * h)
    box = np.zeros_like(m)
    box[r0:r1, int(xl) + 3:int(xr) - 3] = 255
    slots = cv2.bitwise_and(box, cv2.bitwise_not(m))
    slots = cv2.morphologyEx(slots, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    # scale: gauge width (mm, DXF) vs px (photo), central rows
    def width_px(mask):
        h = mask.shape[0]
        ws = [np.ptp(np.nonzero(mask[r])[0]) for r in range(int(0.35 * h), int(0.65 * h), 5)
              if np.count_nonzero(mask[r])]
        return np.median(ws)
    ys = np.linspace(poly.bounds[1], poly.bounds[3], 400)
    from shapely.geometry import LineString
    wmm = []
    for y in ys[150:250]:
        seg = poly.intersection(LineString([(-100, y), (100, y)]))
        if not seg.is_empty:
            b = seg.bounds
            wmm.append(b[2] - b[0])
    k = width_px(m) / np.median(wmm)                     # px per mm
    # rasterise the DXF outline at k px/mm and find the shift by correlation
    x0, y0, x1, y1 = poly.bounds
    Wd, Hd = int((x1 - x0) * k) + 2, int((y1 - y0) * k) + 2
    ras = np.zeros((Hd, Wd), np.uint8)
    pts = np.int32([((x - x0) * k, (y1 - y) * k) for x, y in poly.exterior.coords])
    cv2.fillPoly(ras, [pts], 255)
    s = 0.25
    A_ = np.where(cv2.resize(ras, None, fx=s, fy=s) > 127, 1.0, -1.0)
    B_ = np.where(cv2.resize(m, None, fx=s, fy=s) > 127, 1.0, -1.0)
    c = fftconvolve(np.pad(A_, ((B_.shape[0],) * 2, (B_.shape[1],) * 2), constant_values=-1), B_[::-1, ::-1],
                    mode='valid')
    i, j = np.unravel_index(np.argmax(c), c.shape)
    dy, dx = (i - B_.shape[0]) / s, (j - B_.shape[1]) / s   # photo px (0, 0) -> raster px (dx, dy)
    cs, _ = cv2.findContours(slots, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cut = []
    for cc in sorted(cs, key=cv2.contourArea, reverse=True)[:2]:
        p = [(x0 + (px + dx) / k, y1 - (py + dy) / k) for px, py in cc[:, 0, :]]
        cut.append(Polygon(p).buffer(0.05).simplify(0.03))
    out = poly
    for q in cut:
        out = out.difference(q)
    if out.geom_type != 'Polygon':
        out = max(out.geoms, key=lambda gg: gg.area)
    pickle.dump(out, open(os.path.join(HERE, '..', 'work', 'sh_slots.pkl'), 'wb'))
    print('px/mm %.1f, slots %d, area %.0f -> %.0f mm2' % (k, len(cut), poly.area, out.area))


if __name__ == '__main__':
    main()
