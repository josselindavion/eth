"""Part 3 – engraving test. The laser engraves a test grid (power x speed), the grids under the microscope, then the
speckle pattern at three densities (15, 20, 25 %) on engraved specimens, and the choice of 20 %.

Style (Parts 2-4): real footage and photos, hard cuts between scenes, zoom-dissolves between the microscope views,
few factual labels."""
import os
import sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'part1', 'scenes'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'part2', 'scenes'))
from engine import FPS, H, W, Frame, ease_io, es, logo, rgb, text  # noqa: E402
import scenes_p2 as P2  # noqa: E402
from scenes_p2 import frames, note  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
KEY = '/mnt/user-data/uploads/Josselin/videos'
ASSETS = os.path.join(HERE, '..', 'assets')
REC_GRID = os.path.join(KEY, 'Screen Recording 2026-12-09 170009.mp4')   # laser camera, 532 x 284
DARK = (17, 17, 17)
end_card = P2.end_card


def title(dur=3.0):
    lines = [('Part 3', 470, 30, False, es.MUTED), ('Engraving test', 545, 84, True, es.ETH['blue']),
             ('Laser parameters and speckle density', 605, 34, False, es.MUTED)]
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        a = min(1.0, t / 0.4, (dur - t) / 0.4)
        logo(f, P2.LOGO, 60, 30, 130, a)
        for s, y, size, bold, col in lines:
            text(f.ctx, s, 96, y, size, bold, color=col, alpha=a)
        yield f


# ------------------------------------------------------------------ the grid on the laser camera
MARK = (262, 132, 334, 172)               # x0, y0, x1, y1 of the "4.9 mm" measuring marker (native pixels)


def _clean_marker(img, full):
    """Remove the measuring marker of the marking software. full (grid overlay hidden): inpaint the marker box.
    Otherwise the overlay grid is regular (pitch 14.2 px), so the box is replaced by the same rows five cells to the
    left (71 px), which carry no marker."""
    x0, y0, x1, y1 = MARK
    out = img.copy()
    if full:
        m = np.zeros(img.shape[:2], np.uint8)
        m[y0:y1, x0:x1] = 255
        return cv2.inpaint(img, m, 3, cv2.INPAINT_TELEA)
    out[y0:y1, x0:x1] = img[y0:y1, x0 - 71:x1 - 71]
    return out


def grid_engraving():
    """The test grid planned in the software (7 powers in rows, 20 speeds in columns), then engraved."""
    for img in frames(REC_GRID, 7.6, 2.4, 532, 284, '', 1.0):
        f = Frame()
        f.paste_bgr(cv2.resize(_clean_marker(img, False), (W, H), interpolation=cv2.INTER_CUBIC))
        note(f.ctx, 'Test grid: power 20-80 % (rows) x speed 100-2000 mm/s (columns)')
        yield f
    for img in frames(REC_GRID, 22.0, 15.0, 532, 284, '', 2.0):
        f = Frame()
        f.paste_bgr(cv2.resize(_clean_marker(img, True), (W, H), interpolation=cv2.INTER_CUBIC))
        note(f.ctx, 'Test grid engraved')
        yield f


# ------------------------------------------------------------------ microscope views (zoom-dissolves)
def _fit(img, bg=DARK, cover=False):
    h, w = img.shape[:2]
    k = max(W / w, H / h) if cover else min(W / w, H / h)
    r = cv2.resize(img, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
    out = np.empty((H, W, 3), np.uint8)
    out[:] = bg[::-1]
    y, x = (H - r.shape[0]) // 2, (W - r.shape[1]) // 2
    sy, sx = max(0, -y), max(0, -x)
    r = r[sy:sy + H, sx:sx + W]
    out[max(0, y):max(0, y) + r.shape[0], max(0, x):max(0, x) + r.shape[1]] = r
    return out


def _zoomed(img, z):
    """Frame-size image zoomed by z about its centre."""
    if z == 1:
        return img
    M = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def _view(img, cx, cy, vw):
    """Window of width vw (source pixels) centred on (cx, cy), scaled to the frame."""
    k = W / vw
    M = np.float32([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=(200, 200, 200))


def microscope():
    """Whole grid under the microscope: from the full view, a slow push along the grid from the light to the dark
    cells; then three single cells, each entering with a zoom-dissolve."""
    grid = cv2.imread(os.path.join(ASSETS, 'grid_all.jpg'))
    gh, gw = grid.shape[:2]
    n = int(5.0 * FPS)
    last = None
    for i in range(n):
        u = ease_io(i / (n - 1))
        vw = gw * (1 - 0.62 * u)                       # full width -> about 7 columns
        cx = gw / 2 + (gw - vw / 2 - gw / 2) * u        # ends on the right (darkest) columns
        cy = gh / 2
        img = _view(grid, cx, cy, vw)
        last = img
        f = Frame()
        f.paste_bgr(img)
        note(f.ctx, 'Test grid under the microscope')
        yield f
    cells = ['mid_white_laser_from_over', 'worst_white_laser_from_over', 'worst_black_laser_from_over']
    for name in cells:
        img = _fit(cv2.imread(os.path.join(KEY, name + '.jpg')), (200, 200, 200), cover=True)
        yield from _zoom_dissolve(last, img, 0.6, 'Microscope: single cells')
        hold = int(1.6 * FPS)
        for i in range(hold):
            f = Frame()
            f.paste_bgr(_zoomed(img, 1.0 + 0.03 * i / hold))
            note(f.ctx, 'Microscope: single cells')
            yield f
        last = _zoomed(img, 1.03)


def _zoom_dissolve(a, b, dur, label=None):
    """a pushes in and fades out while b settles from a slight zoom: a short zoom-dissolve."""
    n = int(round(dur * FPS))
    for i in range(n):
        u = ease_io((i + 1) / n)
        img = cv2.addWeighted(_zoomed(a, 1 + 0.35 * u), 1 - u, _zoomed(b, 1.18 - 0.18 * u), u, 0)
        f = Frame()
        f.paste_bgr(img)
        if label:
            note(f.ctx, label)
        yield f


# ------------------------------------------------------------------ speckle densities
DENS = ['15', '20', '25']


def _align(d):
    """Similarity transform speckle close-up -> overall photo of the same specimen (SIFT + RANSAC), both at full
    size of the files used here."""
    o = cv2.imread(os.path.join(KEY, 'overall_%sperc.jpg' % d), 0)
    s = cv2.imread(os.path.join(ASSETS, 'speckle_%s.jpg' % d), 0)
    ko, ks = 1600 / max(o.shape), 1600 / max(s.shape)
    O = cv2.resize(o, None, fx=ko, fy=ko, interpolation=cv2.INTER_AREA)
    S = cv2.resize(s, None, fx=ks, fy=ks, interpolation=cv2.INTER_AREA)
    sift = cv2.SIFT_create(8000)
    k1, d1 = sift.detectAndCompute(S, None)
    k2, d2 = sift.detectAndCompute(O, None)
    good = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < 0.75 * b.distance]
    src = np.float32([k1[g.queryIdx].pt for g in good]) / ks
    dst = np.float32([k2[g.trainIdx].pt for g in good]) / ko
    M, _ = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=8)
    return M                                           # speckle px -> overall px


def _screen(cx, cy, vh):
    """Affine overall px -> screen: window of height vh centred on (cx, cy)."""
    k = H / vh
    return np.float64([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])


def _compose(A, B):
    """A o B for 2x3 affine matrices."""
    A3 = np.vstack([A, [0, 0, 1]])
    B3 = np.vstack([B, [0, 0, 1]])
    return (A3 @ B3)[:2]


def speckle_one(d, t_over=1.2, t_zoom=1.8, t_hold=1.3):
    """Overall photo of the engraved specimen, push-in to the gauge, the microscope close-up dissolves in exactly
    on top (aligned on the scale marks and the speckle)."""
    o = cv2.imread(os.path.join(KEY, 'overall_%sperc.jpg' % d))
    s = cv2.imread(os.path.join(ASSETS, 'speckle_%s.jpg' % d))
    M = _align(d)
    oh, ow = o.shape[:2]
    corners = np.float64([[0, 0, 1], [s.shape[1], 0, 1], [0, s.shape[0], 1], [s.shape[1], s.shape[0], 1]]) @ M.T
    x0, y0 = corners.min(0)
    x1, y1 = corners.max(0)
    y1 = min(y1, oh)                                   # the close-up runs past the bottom of the overall photo
    start = (ow / 2, oh / 2, oh)
    vh_end = (y1 - y0) * 1.0
    vh_end = max(vh_end, (x1 - x0) * H / W)
    end = ((x0 + x1) / 2, y0 + vh_end / 2, vh_end)
    lab = 'Speckle density %s %%' % d
    n0, n1, n2 = (int(round(t * FPS)) for t in (t_over, t_zoom, t_hold))
    for i in range(n0 + n1 + n2):
        if i < n0:
            u = 0.0
        elif i < n0 + n1:
            u = ease_io((i - n0) / (n1 - 1))
        else:
            u = 1.0
        # interpolate the window geometrically in size, linearly in centre
        vh = start[2] * (end[2] / start[2]) ** u
        cx = start[0] + (end[0] - start[0]) * u
        cy = start[1] + (end[1] - start[1]) * u
        S = _screen(cx, cy, vh)
        img = cv2.warpAffine(o, S, (W, H), flags=cv2.INTER_AREA if H / vh < 1 else cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=DARK[::-1])
        a = min(1.0, max(0.0, (u - 0.55) / 0.4))
        if a > 0:
            SS = _compose(S, M)
            ws = cv2.warpAffine(s, SS, (W, H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_CONSTANT,
                                borderValue=(0, 0, 0))
            mk = cv2.warpAffine(np.full(s.shape[:2], 255, np.uint8), SS, (W, H), flags=cv2.INTER_NEAREST)
            m = (mk > 0)[..., None] * a
            img = (ws * m + img * (1 - m)).astype(np.uint8)
        f = Frame()
        f.paste_bgr(img)
        note(f.ctx, lab)
        yield f


def speckles():
    for d in DENS:
        yield from speckle_one(d)


def _gauge_crop(d, size):
    """Centre of the gauge section of the close-up: 75 % of the gauge width (so the same physical size for the
    three densities, whatever the magnification), square, at the bottom of the photo (straight gauge)."""
    s = cv2.imread(os.path.join(ASSETS, 'speckle_%s.jpg' % d))
    g = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).astype(float)
    hh = g.shape[0]
    col = g[int(hh * 0.55):int(hh * 0.9)].mean(0)
    thr = (np.percentile(col, 10) + np.percentile(col, 90)) / 2
    inside = np.nonzero(col > thr)[0]
    xa, xb = inside.min(), inside.max()
    w = int(0.75 * (xb - xa))
    xc = (xa + xb) // 2
    yb = int(hh * 0.97)
    return cv2.resize(s[yb - w:yb, xc - w // 2:xc - w // 2 + w], (size, size), interpolation=cv2.INTER_AREA)


def choice(dur=4.5):
    """The three densities side by side at the same scale; 15 and 25 % fade back, 20 % is framed: chosen."""
    pw = ph = 560
    gap = 70
    x0 = (W - 3 * pw - 2 * gap) // 2
    y0 = 230
    crops = [_gauge_crop(d, pw) for d in DENS]
    for i in range(int(dur * FPS)):
        t = i / FPS
        u = ease_io((t - 1.2) / 0.6) if t > 1.2 else 0.0
        f = Frame()
        base = f.bgr.copy()
        for j, c in enumerate(crops):
            x = x0 + j * (pw + gap)
            dim = 0.0 if DENS[j] == '20' else 0.65 * u
            base[y0:y0 + ph, x:x + pw] = (c * (1 - dim) + 255 * dim).astype(np.uint8)
        f.paste_bgr(base)
        cx = f.ctx
        for j, d in enumerate(DENS):
            x = x0 + j * (pw + gap)
            col = es.ETH['blue'] if d == '20' else es.MUTED
            alpha = 1.0 if d == '20' else 1 - 0.6 * u
            text(cx, '%s %%' % d, x + pw / 2, y0 - 34, 44, True, color=col, alpha=alpha, anchor='c')
            if d == '20' and u > 0:
                cx.set_source_rgba(*rgb(es.ORANGE, u))
                cx.set_line_width(8)
                cx.rectangle(x - 6, y0 - 6, pw + 12, ph + 12)
                cx.stroke()
                text(cx, 'Chosen', x + pw / 2, y0 + ph + 62, 40, True, color=es.ORANGE, alpha=u, anchor='c')
        note(cx, 'Speckle density: 15, 20 and 25 %, same scale')
        yield f
