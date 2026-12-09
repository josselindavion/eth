"""Straighten and crop the specimen photos for Part 1 (specimen axis vertical, notch code on top).

Input: rushes on the USB key (staged copy). Output: part1/assets/<name>.png (+ prep.json: angle, crop).
"""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

import pillow_heif
pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = None

SRC = '/mnt/user-data/uploads/Josselin/videos'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'assets')

RAW = {'DSC_0177': 'raw_NT06', 'DSC_0178': 'raw_UT40', 'DSC_0179': 'raw_NT20', 'DSC_0180': 'raw_CHD48',
       'DSC_0181': 'raw_CH', 'DSC_0182': 'raw_CH_close', 'DSC_0183': 'raw_SH', 'DSC_0184': 'raw_SH_close'}


def mask_of(img):
    """Specimen mask: pixels far from the background colour (estimated on the border)."""
    a = cv2.GaussianBlur(img, (0, 0), 3).astype(np.float32)
    b = np.concatenate([a[:40].reshape(-1, 3), a[-40:].reshape(-1, 3), a[:, :40].reshape(-1, 3),
                        a[:, -40:].reshape(-1, 3)])
    bg = np.median(b, 0)
    d = np.linalg.norm(a - bg, axis=2)
    t, m = cv2.threshold(d.astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    m = (lab == k).astype(np.uint8) * 255
    # fill the outline, then re-open only true holes (pixels very close to the background colour)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    full = np.zeros_like(m)
    cv2.drawContours(full, [max(cnts, key=cv2.contourArea)], -1, 255, -1)
    holes = ((d < 0.45 * t) & (full > 0)).astype(np.uint8) * 255
    holes = cv2.morphologyEx(holes, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(holes)
    keep = np.zeros_like(m)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a > 1500 and a / (w * h) > 0.25 and x > 0 and y > 0:
            keep[lab == i] = 255
    return cv2.subtract(full, keep)


def straighten(name, img, close=False):
    m = mask_of(img)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cnts, key=cv2.contourArea)
    (cx, cy), (w, h), ang = cv2.minAreaRect(c)
    # rotation that makes the long side vertical
    rot = ang if h >= w else ang - 90
    if close:                          # close-ups: only straighten the edges, keep the framing
        rot = ((ang + 45) % 90) - 45
    M = cv2.getRotationMatrix2D((cx, cy), rot, 1.0)
    H, W = img.shape[:2]
    cos, sin = abs(M[0, 0]), abs(M[0, 1])
    nW, nH = int(H * sin + W * cos), int(H * cos + W * sin)
    M[0, 2] += nW / 2 - cx
    M[1, 2] += nH / 2 - cy
    r = cv2.warpAffine(img, M, (nW, nH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    rm = cv2.warpAffine(m, M, (nW, nH), flags=cv2.INTER_NEAREST)
    ys, xs = np.nonzero(rm)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    if not close:
        # notch code on top: more contour detail (edge pixels) in the top fifth than in the bottom fifth
        def runs(rows):
            return np.mean([np.count_nonzero(np.diff((rm[r, x0:x1 + 1] > 0).astype(np.int8)) == 1) for r in rows])
        band = max(3, int(0.012 * (y1 - y0)))
        top = runs(range(y0 + band, y0 + 3 * band))
        bot = runs(range(y1 - 3 * band, y1 - band))
        if bot > top:
            r, rm = cv2.rotate(r, cv2.ROTATE_180), cv2.rotate(rm, cv2.ROTATE_180)
            ys, xs = np.nonzero(rm)
            x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        # crop: 16:9 frame around the specimen with margin
        sh = (y1 - y0) * 1.18
        sw = sh * 16 / 9
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        # cut-out of the specimen (RGBA, tight crop), for the clean line-ups
        alpha = cv2.GaussianBlur(cv2.erode(rm, np.ones((3, 3), np.uint8)), (0, 0), 1.2)
        cut = np.dstack([r, alpha])[max(0, y0 - 20):y1 + 20, max(0, x0 - 20):x1 + 20]
        cv2.imwrite(os.path.join(OUT, 'cut_' + name + '.png'), cut)
        # 16:9 frame kept inside the photo (no padding): as tall as possible around the specimen
        sh = min((y1 - y0) * 1.18, r.shape[0], r.shape[1] * 9 / 16)
        sw = sh * 16 / 9
        X0 = int(min(max(0, mx - sw / 2), r.shape[1] - sw))
        Y0 = int(min(max(0, my - sh / 2), r.shape[0] - sh))
        X1, Y1 = int(X0 + sw), int(Y0 + sh)
    else:
        bw = int(0.04 * min(r.shape[:2]))         # trim the replicated border left by the rotation
        X0, Y0, X1, Y1 = bw, bw, r.shape[1] - bw, r.shape[0] - bw
    r = r[Y0:Y1, X0:X1]
    return r, dict(rot=float(rot), crop=[int(X0), int(Y0), int(X1), int(Y1)])


def main():
    os.makedirs(OUT, exist_ok=True)
    meta = {}
    for src, name in RAW.items():
        img = cv2.imread(os.path.join(SRC, src + '.JPG'), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        r, info = straighten(name, img, close=name.endswith('_close'))
        cv2.imwrite(os.path.join(OUT, name + '.png'), r)
        meta[name] = info
        print(name, info, r.shape)
    # cut sheet photo (HEIC), kept as it is for now
    Image.open(os.path.join(SRC, 'IMG_2527.HEIC')).convert('RGB').save(os.path.join(OUT, 'sheet_photo.png'))
    # microscope photos: copies, the large one reduced
    for f in ['hole_pre_alesage', 'hole_post_alesage', 'specimen_body', 'shear_global', 'shear_cut_bad',
              'shear_cut_good', 'shear_lat_cut_bad', 'shear_lat_cut_good']:
        im = Image.open(os.path.join(SRC, f + '.jpg')).convert('RGB')
        if max(im.size) > 5000:
            im.thumbnail((5000, 5000), Image.LANCZOS)
        im.save(os.path.join(OUT, 'micro_' + f + '.png'))
    json.dump(meta, open(os.path.join(OUT, 'prep.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
