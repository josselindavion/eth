"""Part 2 – laser engraving. Robot loads the raw specimen into the engraver drawer, the laser camera finds the
geometry (DXF outlines), the speckle pattern and the two QR codes are engraved, the robot takes the specimen out,
close-up of an engraved specimen with its zones.

Style (agreed for Parts 2 and 4): real footage, hard cuts, few factual labels, no camera names or speed factors,
no iPhone footage."""
import json
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'part1', 'scenes'))
from engine import BLUE, FPS, H, W, Frame, es, font, logo, rgb, text  # noqa: E402
import scenes_a as A  # noqa: E402

KEY = '/mnt/user-data/uploads/Josselin/videos'
PROXY = os.path.join(KEY, '_proxy')
ASSETS = os.path.join(HERE, '..', 'assets')
V149 = os.path.join(PROXY, 'DSC_0149.mp4')
V150 = os.path.join(KEY, 'DSC_0150.MOV')
V151 = os.path.join(PROXY, 'DSC_0151.mp4')
REC_DRAWER = os.path.join(KEY, 'Screen Recording 2026-12-09 165722.mp4')
REC_LASER = os.path.join(KEY, 'Screen Recording 2026-12-09 171450.mp4')
CAM = 'crop=870:489:400:250'                 # laser camera image inside the marking software window
INK = '#1A1A1A'
LOGO = A.LOGO


# ------------------------------------------------------------------ helpers
def frames(path, ss, dur, w=W, h=H, pre='', speed=1.0):
    """Frames (BGR, w x h) of a clip segment: pre filter, cover-scale to w x h, speed, 25 fps."""
    n = int(round(dur / speed * FPS))
    vf = (pre + ',' if pre else '') + ('scale=%d:%d:force_original_aspect_ratio=increase:flags=lanczos,'
                                         'crop=%d:%d,setpts=PTS/%g,fps=%d' % (w, h, w, h, speed, FPS))
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(ss), '-t', str(dur), '-i', path, '-vf', vf, '-f', 'rawvideo',
           '-pix_fmt', 'bgr24', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    out = []
    while len(out) < n:
        buf = p.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        out.append(np.frombuffer(buf, np.uint8).reshape(h, w, 3))
    p.stdout.close()
    p.wait()
    while out and len(out) < n:
        out.append(out[-1])
    return out


def note(ctx, s, x=48, y=None, size=26):
    """Small factual label, white on dark, bottom-left."""
    y = H - 64 if y is None else y
    font(ctx, size)
    e = ctx.text_extents(s)
    ctx.set_source_rgba(0, 0, 0, 0.62)
    ctx.rectangle(x - 14, y - size - 8, e.x_advance + 28, size + 24)
    ctx.fill()
    text(ctx, s, x, y, size, color='#FFFFFF')


def single(path, ss, dur, speed=1.0, pre='', label=None):
    for img in frames(path, ss, dur, W, H, pre, speed):
        f = Frame()
        f.paste_bgr(img)
        if label:
            note(f.ctx, label)
        yield f


def clean_ui(img):
    """Remove the blue measurement marker (dot, leader line, "3.9mm" label with its white box) that the marking
    software draws over the camera image: mask it and inpaint. The camera image is grey, so blue = software."""
    b, g, r = (img[..., k].astype(int) for k in range(3))
    blue = ((b - np.maximum(r, g)) > 30).astype(np.uint8)
    if not blue.any():
        return img
    m = cv2.dilate(blue, np.ones((5, 5), np.uint8))
    ys, xs = np.nonzero(blue)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    sel = (xs > x0 + 0.45 * (x1 - x0)) & (ys < y0 + 0.45 * (y1 - y0) + 3)          # the label, upper right
    if sel.any():
        m[max(ys[sel].min() - 4, 0):ys[sel].max() + 5, max(xs[sel].min() - 4, 0):xs[sel].max() + 5] = 1
    return cv2.inpaint(img, m * 255, 5, cv2.INPAINT_TELEA)


def single_clean(path, ss, dur, speed=1.0, label=None):
    """Laser camera segment cleaned at the native size of the camera crop (870 x 489), then scaled up."""
    for img in frames(path, ss, dur, 870, 489, 'crop=870:489:400:250', speed):
        f = Frame()
        f.paste_bgr(cv2.resize(clean_ui(img), (W, H), interpolation=cv2.INTER_LANCZOS4))
        if label:
            note(f.ctx, label)
        yield f


def seq(*shots):
    for shot in shots:
        yield from single(*shot)


def still(img, dur, label=None):
    for _ in range(int(round(dur * FPS))):
        f = Frame()
        f.paste_bgr(img)
        if label:
            note(f.ctx, label)
        yield f


# ------------------------------------------------------------------ title / end
def title(dur=3.0):
    lines = [('Part 2', 470, 30, False, es.MUTED), ('Laser engraving', 545, 84, True, es.ETH['blue']),
             ('Speckle pattern and QR codes, loaded by the robot', 605, 34, False, es.MUTED)]
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        a = min(1.0, t / 0.4, (dur - t) / 0.4)
        logo(f, LOGO, 60, 30, 130, a)
        for s, y, size, bold, col in lines:
            text(f.ctx, s, 96, y, size, bold, color=col, alpha=a)
        yield f


def end_card(dur=3.0):
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        a = min(1.0, t / 0.4)
        h = 150
        wlog = int(LOGO.shape[1] * h / LOGO.shape[0])
        logo(f, LOGO, (W - wlog) // 2, 380, h, a)
        text(f.ctx, 'Mohr Lab · ETH Zurich', W / 2, 640, 34, alpha=a, anchor='c', color=es.MUTED)
        yield f


# ------------------------------------------------------------------ robot and drawer
# New shots of one CH specimen (2026-12-09 evening): plamgrosdebut (wide, rack), planrapprochedebut (close, rack),
# planrapprocheavantgravure (close, drawer), drawerin, drawerout, planrapprochefin (close, rack).
# Older shots fill the two gaps: the push-in on the camera above the drawer (DSC_0150) and the robot taking the
# specimen out of the drawer (DSC_0151); the wide view of the put-back is DSC_0149.
NEW = lambda n: os.path.join(KEY, n + '.MOV')         # noqa: E731
CAM_XY = (360, 95)                                    # lens of the camera above the drawer, in DSC_0150


def rack_pick():
    """Wide: the robot reaches the rack; close: the gripper takes the CH; wide: it lifts it and leaves."""
    return seq((NEW('plamgrosdebut'), 13.0, 9.0, 2.5), (NEW('planrapprochedebut'), 37.0, 14.0, 2.0),
               (NEW('plamgrosdebut'), 25.0, 9.0, 2.5))


def drawer_in():
    """The robot lays the specimen on the jig of the drawer, then push-in on the camera above the drawer."""
    yield from single(NEW('planrapprocheavantgravure'), 4.0, 33.0, 4.0)
    fr = frames(V150, 33.5, 2.6, W, H, '', 1.0)
    n = len(fr)
    nz = int(1.3 * FPS)
    for i, img in enumerate(fr):
        k = max(0, i - (n - nz))
        if k:
            u = (k / nz) ** 2
            z = 1 + 2.6 * u
            cx = W / 2 + (CAM_XY[0] - W / 2) * min(1.0, 1.4 * u)
            cy = H / 2 + (CAM_XY[1] - H / 2) * min(1.0, 1.4 * u)
            M = np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]])
            img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        f = Frame()
        f.paste_bgr(img)
        yield f


def drawer_close():
    """The drawer slides into the engraver."""
    return single(NEW('drawerin'), 3.0, 10.5, 1.5)


def drawer_out():
    """The drawer opens with the engraved specimen; the robot takes it out."""
    return seq((NEW('drawerout'), 7.5, 8.1, 1.2), (V151, 173.0, 34.0, 5.0))


def rack_back():
    """The robot brings the engraved specimen back (wide) and sets it in the rack (close)."""
    return seq((V149, 332.0, 9.0, 3.0), (NEW('planrapprochefin'), 13.0, 17.0, 2.0))


# ------------------------------------------------------------------ geometry recognition
RECOG = [('img4', 'UT40'), ('img3', 'NT20'), ('img6', 'NT06'), ('img5', 'SH')]


def _rings(poly):
    return [np.array(poly.exterior.coords)] + [np.array(r.coords) for r in poly.interiors]


def _place(pts, fit, k):
    p = pts.copy()
    if fit['mirror']:
        p[:, 0] = -p[:, 0]
    c, s = np.cos(np.radians(fit['rot'])), np.sin(np.radians(fit['rot']))
    x, y = p[:, 0], -p[:, 1]
    q = np.stack([c * x - s * y, s * x + c * y], 1) * fit['scale'] + np.array(fit['offset'])
    return q * k


def recognition(first=1.8, each=0.5):
    """Laser camera images of the raw specimens: the DXF outline of the geometry snaps onto each one."""
    fits = json.load(open(os.path.join(ASSETS, 'dxf_fit.json')))
    shapes = A.shapes()
    key = {'SH': 'SHMD'}
    for j, (name, geo) in enumerate(RECOG):
        img = cv2.imread(os.path.join(KEY, name + '.jpg'))
        k = W / img.shape[1]
        big = cv2.resize(img, (W, H), interpolation=cv2.INTER_LANCZOS4)
        rings = [_place(r, fits[name], k) for r in _rings(shapes[key.get(geo, geo)])]
        allp = np.vstack(rings)
        x0, y0 = allp[:, 0].min(), allp[:, 1].min()
        dur = first if j == 0 else each
        for i in range(int(round(dur * FPS))):
            t = i / FPS
            f = Frame()
            f.paste_bgr(big)
            c = f.ctx
            # first image: the outline is traced; the others: it is there at once
            frac = min(1.0, max(0.0, (t - 0.3) / 0.7)) if j == 0 else 1.0
            c.set_source_rgba(*rgb(es.ORANGE, 1))
            c.set_line_width(4)
            for r in rings:
                m = max(2, int(len(r) * frac))
                c.move_to(*r[0])
                for p in r[1:m]:
                    c.line_to(*p)
                if frac >= 1:
                    c.close_path()
                c.stroke()
            if frac >= 1:
                font(c, 34, True)
                e = c.text_extents(geo)
                c.set_source_rgba(*rgb(BLUE, 1))
                c.rectangle(x0, y0 - 64, e.x_advance + 28, 52)
                c.fill()
                text(c, geo, x0 + 14, y0 - 24, 34, True, color='#FFFFFF')
            note(c, 'Geometry recognised: DXF outline')
            yield f


# ------------------------------------------------------------------ engraving (laser camera)
def engraving():
    """Laser camera, real specimen only: in place, the speckle pattern being engraved, then the two QR codes
    (only the moments the laser is on; the placement of the codes in the software is cut)."""
    yield from single(REC_LASER, 20.0, 1.6, 1.0, CAM)
    yield from single(REC_LASER, 357.0, 105.0, 20.0, CAM, 'Speckle pattern')   # the laser spot fills the gauge
    yield from single_clean(REC_LASER, 628.6, 5.1, 1.5, 'QR codes')        # left code
    yield from single_clean(REC_LASER, 665.7, 5.3, 1.5, 'QR codes')        # right code


# ------------------------------------------------------------------ close-up with the zones
# points in DSC_0162 (6000 x 4000): an engraved CH specimen
ZONES = [  # label, label anchor (x, y) in the photo, anchor side, target points
    ('Speckle pattern for DIC', (1500, 1150), 'l', [(2450, 1760)]),
    ('1 mm scale marks', (4250, 1150), 'l', [(4090, 1960)]),
    ('Material and specimen ID', (380, 3150), 'l', [(690, 2300)]),
    ('QR codes: specimen ID', (2350, 3150), 'l', [(1300, 2400), (4640, 2400)]),
    ('Notch code: index and angle', (4500, 3150), 'l', [(5500, 2330)]),
]


def closeup(step=0.9, hold=2.6):
    im = ImageOps.exif_transpose(Image.open(os.path.join(KEY, 'DSC_0162.JPG'))).convert('RGB')
    x0, y0, cw = 300, 565, 5460
    ch = int(cw * H / W)
    s = W / cw
    img = cv2.cvtColor(np.array(im.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)),
                       cv2.COLOR_RGB2BGR)
    P = lambda p: ((p[0] - x0) * s, (p[1] - y0) * s)                       # noqa: E731
    total = 0.6 + step * len(ZONES) + hold
    for i in range(int(total * FPS)):
        t = i / FPS
        f = Frame()
        f.paste_bgr(img)
        c = f.ctx
        for k, (lab, anchor, side, targets) in enumerate(ZONES):
            a = min(1.0, max(0.0, (t - 0.6 - step * k) / 0.25))
            if a <= 0:
                continue
            ax, ay = P(anchor)
            font(c, 30, True)
            e = c.text_extents(lab)
            bw, bh = e.x_advance + 32, 52
            bx, by = ax, ay - bh / 2
            up = ay < H / 2
            for tg in targets:
                tx, ty = P(tg)
                sx = min(max(tx, bx + 16), bx + bw - 16)
                sy = by + bh if up else by
                c.set_source_rgba(*rgb(BLUE, a))
                c.set_line_width(3)
                c.move_to(sx, sy)
                c.line_to(tx, ty)
                c.stroke()
                c.arc(tx, ty, 7, 0, 6.2832)
                c.fill()
            c.set_source_rgba(*rgb(BLUE, a))
            c.rectangle(bx, by, bw, bh)
            c.fill()
            text(c, lab, bx + 16, by + 36, 30, True, color='#FFFFFF', alpha=a)
        yield f
