"""Fit the DXF outline of each geometry on the laser-camera images (img1, img3–img6): orientation, scale and
position that put the outline on the specimen edges (chamfer matching). Writes part2/assets/dxf_fit.json."""
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'part1', 'scenes'))
import scenes_a as A  # noqa: E402

SRC = '/mnt/user-data/uploads/Josselin/videos'
IMAGES = {'img1': 'CHD48', 'img3': 'NT20', 'img4': 'UT40', 'img5': 'SHMD', 'img6': 'NT06'}
OUT = os.path.join(HERE, '..', 'assets', 'dxf_fit.json')


def rings(poly):
    out = [np.array(poly.exterior.coords)]
    out += [np.array(r.coords) for r in poly.interiors]
    return out


def transform(pts, rot, mirror, s):
    p = pts.copy()
    if mirror:
        p[:, 0] = -p[:, 0]
    c, si = np.cos(np.radians(rot)), np.sin(np.radians(rot))
    x, y = p[:, 0], -p[:, 1]                     # mm, y up -> image y down
    return np.stack([c * x - si * y, si * x + c * y], 1) * s


def template(rs, rot, mirror, s):
    tr = [transform(r, rot, mirror, s) for r in rs]
    allp = np.vstack(tr)
    lo = allp.min(0) - 4
    size = (allp.max(0) - lo + 4).astype(int)
    t = np.zeros((size[1], size[0]), np.float32)
    for r in tr:
        cv2.polylines(t, [np.round(r - lo).astype(np.int32)], True, 1.0, 1)
    return t, lo


def fit(img, poly):
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (3, 3), 0)
    e = cv2.Canny(g, 40, 120)
    d = cv2.distanceTransform(255 - e, cv2.DIST_L2, 3)
    prox = np.exp(-d / 1.5).astype(np.float32)
    rs = rings(poly)
    best = None
    for rot in (0, 90, 180, 270):
        for mirror in (False, True):
            for s in np.arange(2.9, 3.9, 0.025):
                t, lo = template(rs, rot, mirror, s)
                if t.shape[0] >= prox.shape[0] or t.shape[1] >= prox.shape[1]:
                    continue
                r = cv2.matchTemplate(prox, t, cv2.TM_CCORR) / t.sum()
                _, v, _, loc = cv2.minMaxLoc(r)
                if best is None or v > best[0]:
                    best = (v, rot, mirror, float(s), (loc[0] - lo[0], loc[1] - lo[1]))
    return best


def main():
    shapes = A.shapes()
    res = {}
    for name, geo in IMAGES.items():
        img = cv2.imread(os.path.join(SRC, name + '.jpg'))
        scores = {k: fit(img, p)[0] for k, p in shapes.items()}
        v, rot, mirror, s, off = fit(img, shapes[geo])
        res[name] = dict(geometry=geo, score=v, rot=rot, mirror=mirror, scale=s, offset=off,
                         best_geometry=max(scores, key=scores.get))
        print(name, geo, 'score %.3f' % v, 'rot', rot, 'mirror', mirror, 'scale %.3f' % s, 'off', off,
              'best by score:', res[name]['best_geometry'])
        # check image
        vis = img.copy()
        for r in rings(shapes[geo]):
            p = transform(r, rot, mirror, s) + np.array(off)
            cv2.polylines(vis, [np.round(p).astype(np.int32)], True, (255, 120, 0), 1)
        cv2.imwrite('/tmp/inv/fit_%s.png' % name, vis)
    json.dump(res, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
