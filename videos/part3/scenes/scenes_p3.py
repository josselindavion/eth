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


PLATE_TILT = 0.7      # deg, plate edges in the laser camera (top 0.4, bottom 1.0): rotated back


def _rot(img, ang, zoom=1.0):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, zoom)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def grid_engraving():
    """The test grid planned in the software (7 powers in rows, 20 speeds in columns), then engraved."""
    for img in frames(REC_GRID, 7.9, 2.0, 532, 284, '', 1.0):
        f = Frame()
        f.paste_bgr(_rot(cv2.resize(_clean_marker(img, False), (W, H), interpolation=cv2.INTER_CUBIC), PLATE_TILT, 1.03))
        note(f.ctx, 'Test grid: power 20-80 % (rows) x speed 100-2000 mm/s (columns)')
        yield f
    for img in frames(REC_GRID, 23.7, 13.3, 532, 284, '', 2.5):    # grid overlay hidden from 23.6 s
        f = Frame()
        f.paste_bgr(_rot(cv2.resize(_clean_marker(img, True), (W, H), interpolation=cv2.INTER_CUBIC), PLATE_TILT, 1.03))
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
    n = int(3.5 * FPS)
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
        img = _fit(_straight_cell(cv2.imread(os.path.join(KEY, name + '.jpg'))), (200, 200, 200), cover=True)
        yield from _zoom_dissolve(last, img, 0.5, 'Microscope: single cells')
        hold = int(0.9 * FPS)
        for i in range(hold):
            f = Frame()
            f.paste_bgr(_zoomed(img, 1.0 + 0.03 * i / hold))
            note(f.ctx, 'Microscope: single cells')
            yield f
        last = _zoomed(img, 1.03)


def _straight_cell(img):
    """Rotate a microscope photo of one cell so that the engraved square is straight (top edge of its
    minimum-area rectangle), zoomed a little so that no corner shows."""
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (0, 0), 6)
    t = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    t = cv2.morphologyEx(t, cv2.MORPH_OPEN, np.ones((25, 25), np.uint8))
    cs, _ = cv2.findContours(t, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    box = cv2.boxPoints(cv2.minAreaRect(max(cs, key=cv2.contourArea)))
    top = box[np.argsort(box[:, 1])[:2]]
    top = top[np.argsort(top[:, 0])]
    ang = np.degrees(np.arctan2(top[1, 1] - top[0, 1], top[1, 0] - top[0, 0]))
    return _rot(img, ang, 1.06)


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


def _qr_tilt(o):
    """Tilt of the overall photo (deg, atan2 of the should-be-horizontal direction), from the four edges of the
    engraved QR code, which is square to the specimen axis."""
    k = 0.5
    ok, pts = cv2.QRCodeDetector().detect(cv2.resize(o, None, fx=k, fy=k, interpolation=cv2.INTER_AREA))
    p = pts[0] / k
    e = [np.degrees(np.arctan2(p[(j + 1) % 4, 1] - p[j, 1], p[(j + 1) % 4, 0] - p[j, 0])) for j in range(4)]
    ref = [-90, 0, 90, 180]
    return float(np.mean([((a - r + 180) % 360) - 180 for a, r in zip(e, ref)]))


# Tilt of the overall photos (deg): median of the left, right and bottom QR edges (cv2 detector) and of the
# finder squares (minimum-area rectangles); the top edge of the detector is unreliable here.
TILT = {'15': -1.2, '20': -1.4, '25': -1.0}


class Density:
    """One density: overall photo + microscope close-up placed on it (SIFT similarity), straightened with the QR
    tilt, with the start and end windows of the push-in (end: a fixed fraction of the gauge width, so the same physical
    scale for the three densities)."""

    def __init__(self, d):
        self.d = d
        self.o = cv2.imread(os.path.join(KEY, 'overall_%sperc.jpg' % d))
        self.s = cv2.imread(os.path.join(ASSETS, 'speckle_%s.jpg' % d))
        self.M = _align(d)
        self.tilt = TILT[d]
        oh, ow = self.o.shape[:2]
        sh, sw = self.s.shape[:2]
        g = cv2.cvtColor(self.s, cv2.COLOR_BGR2GRAY).astype(float)
        col = g[int(sh * 0.55):int(sh * 0.9)].mean(0)
        thr = (np.percentile(col, 10) + np.percentile(col, 90)) / 2
        inside = np.nonzero(col > thr)[0]
        xa, xb = inside.min(), inside.max()
        P = lambda x, y: self.M @ np.array([x, y, 1.0])           # noqa: E731
        c = P((xa + xb) / 2, sh * 0.5)
        k = np.hypot(self.M[0, 0], self.M[1, 0])
        self.gw = (xb - xa) * k                                   # gauge width (overall px)
        self.c = c
        self.set_end(0.62)
        self.start = (ow / 2, oh / 2, ow * 1.0)

    def set_end(self, f):
        """End window: f x the gauge width, centred on the close-up (0.62 keeps the tall third-of-frame window
        inside the shortest close-up, the 20 % one)."""
        self.end = (self.c[0], self.c[1], f * self.gw)

    def render(self, u, pw, ph, a_close):
        """View at progress u (0 = whole photo, 1 = gauge) in a pw x ph viewport; a_close: opacity of the
        close-up."""
        (x0, y0, w0), (x1, y1, w1) = self.start, self.end
        vw = w0 * (w1 / w0) ** u
        cx, cy = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        k = pw / vw
        R = np.vstack([cv2.getRotationMatrix2D((cx, cy), self.tilt, 1.0), [0, 0, 1]])
        T = np.array([[k, 0, pw / 2 - k * cx], [0, k, ph / 2 - k * cy], [0, 0, 1]])
        S = (T @ R)[:2]
        img = cv2.warpAffine(self.o, S, (pw, ph), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=DARK[::-1])
        if a_close > 0:
            SS = _compose(S, self.M)
            ws = cv2.warpAffine(self.s, SS, (pw, ph), flags=cv2.INTER_AREA)
            mk = cv2.warpAffine(np.full(self.s.shape[:2], 255, np.uint8), SS, (pw, ph), flags=cv2.INTER_NEAREST)
            m = (mk > 0)[..., None] * a_close
            img = (ws * m + img * (1 - m)).astype(np.uint8)
        return img


def speckles(t_over=1.0, t_zoom=2.4, t_hold=1.4):
    """The three densities side by side, each in a third of the frame: the three push-ins run at the same time,
    from the whole engraved specimen to the gauge, where the microscope close-up dissolves in on top."""
    dens = [Density(d) for d in DENS]
    pw = W // 3
    n0, n1, n2 = (int(round(t * FPS)) for t in (t_over, t_zoom, t_hold))
    for i in range(n0 + n1 + n2):
        u = 0.0 if i < n0 else (ease_io((i - n0) / (n1 - 1)) if i < n0 + n1 else 1.0)
        a = min(1.0, max(0.0, (u - 0.55) / 0.4))
        img = np.hstack([dd.render(u, pw, H, a) for dd in dens])
        img[:, pw - 1:pw + 1] = 255
        img[:, 2 * pw - 1:2 * pw + 1] = 255
        f = Frame()
        f.paste_bgr(img)
        for j, dd in enumerate(dens):
            note(f.ctx, 'Speckle %s %%' % dd.d, x=j * pw + 40)
        yield f


def kept(dur=2.2):
    """Hard cut to the 20 % close-up, full frame: the density used on all specimens."""
    dd = Density('20')
    dd.set_end(1.3)
    img = dd.render(1.0, W, H, 1.0)
    for i in range(int(dur * FPS)):
        f = Frame()
        f.paste_bgr(img)
        note(f.ctx, 'Speckle 20 %: used on all specimens')
        yield f
