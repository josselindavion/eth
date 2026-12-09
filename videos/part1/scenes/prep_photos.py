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
        if a > 1500 and x > 0 and y > 0:
            comp = (lab == i).astype(np.uint8)
            cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            per = cv2.arcLength(max(cs, key=cv2.contourArea), True)
            if 4 * np.pi * a / per ** 2 > 0.6 and 0.75 < w / h < 1.33:   # only round holes (CH)
                keep[lab == i] = 255
    return cv2.subtract(full, keep)


def soften_reflections(img, mask, delta=30, sigma=40):
    """Specular reflections on the metal: pixels clearly brighter than the metal's typical lightness are replaced by
    the surrounding metal colour (normalised convolution that ignores the bright pixels), keeping 35 % of the fine
    detail, with a feathered transition."""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    L = lab[..., 0].astype(np.float32)
    inside = mask > 0
    base = np.median(L[inside])
    hi = ((L > base + delta) & inside).astype(np.uint8)
    hi = cv2.dilate(hi, np.ones((7, 7), np.uint8))
    keep = (inside & (hi == 0)).astype(np.float32)
    k = 0.25                                            # work at quarter resolution for the large blur
    sm = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA).astype(np.float32)
    km = cv2.resize(keep, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    num = cv2.GaussianBlur(sm * km[..., None], (0, 0), sigma * k)
    den = cv2.GaussianBlur(km, (0, 0), sigma * k)[..., None] + 1e-4
    fill = cv2.resize(num / den, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    detail = img.astype(np.float32) - cv2.GaussianBlur(img, (0, 0), 2.5).astype(np.float32)
    rep = fill + 0.35 * detail
    w = cv2.GaussianBlur(hi.astype(np.float32), (0, 0), 5)[..., None] * inside[..., None]
    return np.clip(img * (1 - w) + rep * w, 0, 255).astype(np.uint8)


def white_balance(img, mask):
    """Neutral white balance: the background (paper, outside the specimen) is made grey, slightly lifted."""
    bg = img[mask == 0].reshape(-1, 3).astype(np.float32)
    med = np.median(bg, 0)
    gain = med.mean() / med
    out = img.astype(np.float32) * gain
    return np.clip(out, 0, 255).astype(np.uint8)


def body_angle(mask):
    """Angle (deg) of the specimen body edges from vertical: left and right edges fitted on the rows of the
    straight body only (width within 3 % of the median), so that teeth, notches and slots do not bias it."""
    h = mask.shape[0]
    rows = []
    for r in range(int(0.1 * h), int(0.9 * h), 3):
        xs = np.nonzero(mask[r])[0]
        if len(xs) > 10:
            rows.append((r, xs.min(), xs.max()))
    if len(rows) < 10:
        return 0.0
    rows = np.array(rows, float)
    wd = rows[:, 2] - rows[:, 1]
    med = np.median(wd)
    keep = np.abs(wd - med) < 0.03 * med
    if keep.sum() < 10:
        return 0.0
    r, l, rr = rows[keep, 0], rows[keep, 1], rows[keep, 2]
    a1 = np.polyfit(r, l, 1)[0]
    a2 = np.polyfit(r, rr, 1)[0]
    return float(np.degrees(np.arctan((a1 + a2) / 2)))


def rotate_keep(img, deg):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), -deg, 1.0)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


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
        m0 = mask_of(img)
        img = white_balance(soften_reflections(img, m0), m0)
        r, info = straighten(name, img, close=name.endswith('_close'))
        if name.endswith('_close'):                  # close-ups: straighten on the body edges
            a = body_angle(mask_of(r))
            r = rotate_keep(r, a)
            info['body_rot'] = a
        cv2.imwrite(os.path.join(OUT, name + '.png'), r)
        meta[name] = info
        print(name, info, r.shape)
    # cut sheet photo (HEIC)
    Image.open(os.path.join(SRC, 'IMG_2527.HEIC')).convert('RGB').save(os.path.join(OUT, 'sheet_photo.png'))
    # microscope photos: copies, the large one reduced
    for f in ['hole_pre_alesage', 'hole_post_alesage', 'specimen_body', 'shear_global', 'shear_cut_bad',
              'shear_cut_good', 'shear_lat_cut_bad', 'shear_lat_cut_good']:
        im = Image.open(os.path.join(SRC, f + '.jpg')).convert('RGB')
        if max(im.size) > 5000:
            im.thumbnail((5000, 5000), Image.LANCZOS)
        a = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
        if f == 'shear_global':                      # mirrored with respect to the photos (slots)
            a = cv2.flip(a, 1)
        if f in ('specimen_body', 'shear_global'):   # straighten on the body edges
            ang = body_angle(metal_mask(a))
            a = rotate_keep(a, ang)
            meta['micro_' + f] = {'body_rot': ang}
        cv2.imwrite(os.path.join(OUT, 'micro_' + f + '.png'), a)
    json.dump(meta, open(os.path.join(OUT, 'prep.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
