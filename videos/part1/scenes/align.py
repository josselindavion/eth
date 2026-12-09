"""Alignments between successive photos of the zoom chains (each: child image -> parent image, x' = s*R*x + t).
Same camera: SIFT + RANSAC; photo -> microscope: specimen-mask matching (scale + shift, FFT); microscope zooms of
a hole: hole circles. Writes part1/assets/align.json."""
import json
import os
import sys

import cv2
import numpy as np
from scipy.signal import fftconvolve

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, '..', 'assets')
sys.path.insert(0, HERE)
import prep_photos as pp  # noqa: E402


def im(n):
    return cv2.imread(os.path.join(A, n + '.png'))


def sift(parent, child, maxs=2000):
    a, b = im(parent), im(child)
    sa, sb = maxs / max(a.shape[:2]), maxs / max(b.shape[:2])
    ga = cv2.cvtColor(cv2.resize(a, None, fx=sa, fy=sa), cv2.COLOR_BGR2GRAY)
    gb = cv2.cvtColor(cv2.resize(b, None, fx=sb, fy=sb), cv2.COLOR_BGR2GRAY)
    s = cv2.SIFT_create(8000)
    ka, da = s.detectAndCompute(ga, None)
    kb, db = s.detectAndCompute(gb, None)
    m = [x for x, y in cv2.BFMatcher().knnMatch(db, da, k=2) if x.distance < 0.75 * y.distance]
    src = np.float32([kb[g.queryIdx].pt for g in m]) / sb
    dst = np.float32([ka[g.trainIdx].pt for g in m]) / sa
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=8)
    print(parent, '<-', child, 'inliers', int(inl.sum()))
    return M


def metal_mask(img):
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (0, 0), 3)
    t, m = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    k = 1 + int(np.argmax(st[1:, 4]))
    m = (lab == k).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    f = np.zeros_like(m)
    cv2.drawContours(f, [max(cnts, key=cv2.contourArea)], -1, 255, -1)
    return f


def mask_match(parent, child, scales, k1=0.25, child_photo=False):
    a, b = im(parent), im(child)
    A_ = cv2.resize(pp.mask_of(a), None, fx=k1, fy=k1, interpolation=cv2.INTER_NEAREST) > 0
    mb = pp.mask_of(b) if child_photo else metal_mask(b)
    best = None
    for s in scales:
        B = cv2.resize(mb, None, fx=s * k1, fy=s * k1, interpolation=cv2.INTER_NEAREST) > 0
        Af, Bf = np.where(A_, 1.0, -1.0), np.where(B, 1.0, -1.0)
        c = fftconvolve(np.pad(Af, ((B.shape[0],) * 2, (B.shape[1],) * 2), constant_values=-1), Bf[::-1, ::-1],
                        mode='valid')
        i, j = np.unravel_index(np.argmax(c), c.shape)
        sc = c[i, j] / B.size
        if best is None or sc > best[0]:
            best = (sc, s, (j - B.shape[1]) / k1, (i - B.shape[0]) / k1)
    sc, s, tx, ty = best
    print(parent, '<-', child, 'mask score %.3f scale %.3f' % (sc, s))
    return np.float32([[s, 0, tx], [0, s, ty]])


def hole(n, dark=True, maxs=1600):
    img = im(n)
    s = maxs / max(img.shape[:2])
    g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(img, None, fx=s, fy=s), cv2.COLOR_BGR2GRAY), (0, 0), 3)
    t, _ = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = ((g < t) if dark else (g > t)).astype(np.uint8)
    n_, lab, st, cen = cv2.connectedComponentsWithStats(m)
    best = None
    for i in range(1, n_):
        x, y, w, h, a = st[i]
        if x == 0 or y == 0 or x + w >= g.shape[1] or y + h >= g.shape[0]:
            continue
        if a > 200 and 0.7 < a / (np.pi * (max(w, h) / 2) ** 2) < 1.15 and 0.8 < w / h < 1.25:
            if best is None or a > best[0]:
                best = (a, cen[i], (w + h) / 4)
    return best[1][0] / s, best[1][1] / s, best[2] / s


def hole_match(parent, child):
    xa, ya, ra = hole(parent)
    xb, yb, rb = hole(child)
    s = ra / rb
    print(parent, '<-', child, 'hole scale %.4f' % s)
    return np.float32([[s, 0, xa - s * xb], [0, s, ya - s * yb]])


def hole_centre(M, parent, child):
    """Keep the scale of M (outline match) but put the child's hole on the parent's hole (the body is straight,
    so the outline alone does not fix the position along the specimen)."""
    xa, ya, _ = hole(parent, dark=False)
    xb, yb, _ = hole(child)
    s = float(M[0, 0])
    return np.float32([[s, 0, xa - s * xb], [0, s, ya - s * yb]])


def grade(names, al):
    """Match the lightness (mean, std in Lab L) and the colour cast of each child image to the part of its parent
    that it covers, so that the cross-fades do not jump in colour. Writes <name>_g.png."""
    out = {names[0]: im(names[0])}
    cv2.imwrite(os.path.join(A, names[0] + '_g.png'), out[names[0]])
    for n in names[1:]:
        p, M = al[n]
        par, ch = out[p], im(n)
        # parent pixels seen through the child's footprint, resampled in the child's frame
        Minv = cv2.invertAffineTransform(np.float32(M))
        Mfull = cv2.invertAffineTransform(Minv)
        ref = cv2.warpAffine(par, cv2.invertAffineTransform(Mfull), (ch.shape[1], ch.shape[0]),
                             flags=cv2.INTER_AREA, borderValue=(0, 0, 0))
        valid = cv2.warpAffine(np.full(par.shape[:2], 255, np.uint8), cv2.invertAffineTransform(Mfull),
                               (ch.shape[1], ch.shape[0])) > 0
        a = cv2.cvtColor(ch, cv2.COLOR_BGR2LAB).astype(np.float32)
        b = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB).astype(np.float32)
        for c in range(3):
            ma, sa = a[..., c][valid].mean(), a[..., c][valid].std() + 1e-3
            mb, sb = b[..., c][valid].mean(), b[..., c][valid].std() + 1e-3
            k = 0.7                                   # partial match: keep part of the microscope look
            if c == 0:
                a[..., c] = (a[..., c] - ma) * (1 + k * (sb / sa - 1)) + ma + k * (mb - ma)
            else:
                a[..., c] = a[..., c] + k * (mb - ma)
        g = cv2.cvtColor(np.clip(a, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
        out[n] = g
        cv2.imwrite(os.path.join(A, n + '_g.png'), g)
        print('graded', n)


def main():
    al = {
        'raw_CH_close': ['raw_CH', mask_match('raw_CH', 'raw_CH_close', np.arange(0.48, 0.58, 0.004),
                                              child_photo=True)],
        'micro_specimen_body': ['raw_CH_close', hole_centre(mask_match('raw_CH_close', 'micro_specimen_body',
                                                                       np.arange(0.70, 1.05, 0.01)),
                                                            'raw_CH_close', 'micro_specimen_body')],
        'micro_hole_pre_alesage': ['micro_specimen_body', hole_match('micro_specimen_body', 'micro_hole_pre_alesage')],
        'micro_hole_post_alesage': ['micro_hole_pre_alesage', hole_match('micro_hole_pre_alesage',
                                                                          'micro_hole_post_alesage')],
        'raw_SH_close': ['raw_SH', mask_match('raw_SH', 'raw_SH_close', np.arange(0.48, 0.58, 0.004),
                                              child_photo=True)],
        'micro_shear_global': ['raw_SH_close', mask_match('raw_SH_close', 'micro_shear_global',
                                                          np.arange(0.86, 0.95, 0.005))],
    }
    al = {k: [p, np.asarray(M).tolist()] for k, (p, M) in al.items()}
    json.dump(al, open(os.path.join(A, 'align.json'), 'w'), indent=1)
    grade(['raw_CH', 'raw_CH_close', 'micro_specimen_body', 'micro_hole_pre_alesage'], al)
    grade(['raw_SH', 'raw_SH_close', 'micro_shear_global'], al)


if __name__ == '__main__':
    main()
