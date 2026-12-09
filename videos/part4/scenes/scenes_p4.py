"""Part 4 – high strain rate test on the split Hopkinson bar: robot, specimen check, slow motion with DIC and the
force–displacement curve of the same test (2022_05_04_D_UT_00_005)."""
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
P1 = os.path.join(HERE, '..', '..', 'part1', 'scenes')
sys.path.insert(0, P1)
from engine import (BLUE, FPS, H, RED, W, Frame, caption, corner_tag, ease, ease_out, es, label, logo, ramp,  # noqa
                    rgb, text)
from scenes_a import LOGO  # noqa: E402
from scenes_b import video_frames  # noqa: E402

KEY = '/mnt/user-data/uploads/Josselin'
RUSH = os.path.join(KEY, 'videos')
TEST = '2022_05_04_D_UT_00_005'
TDIR = os.path.join(KEY, TEST)
SLOWMO = os.path.join(RUSH, '2022_05_04_D_videos', 'slowmo', 'UT', TEST + '_slowmo.mp4')
DICV = os.path.join(RUSH, '2022_05_04_D_videos', 'DIC', 'UT', TEST + '_DIC.mp4')
TAG = 'TESTING · HOPKINSON BAR'
CAMERA = 100_000                                    # Photron images per second
TURBO = ("30123b351e58392a733d358b4040a2424bb54456c74661d6466be34776ee4680f6458afc4294ff3d9efe37a8fa2fb2f427bee920c7df"
         "1bd0d518d7ca18dec01ae4b620eaac2aefa135f39443f78752fa7a61fc6c71fe5f80ff538fff499cfe40a9fb39b4f836bef434c8ef34d2"
         "e935dbe236e3db38ebd339f1cb3af6c33afaba39fcb136fea732fe9b2dfe9029fc8423f9751df56918f15d13ec530fe7490ce14109da39"
         "07d23105ca2a04c12302b71d02ac1701a11201950d018808027a0403")


def turbo(u):
    t = np.array([[int(TURBO[6 * i + 2 * j:6 * i + 2 * j + 2], 16) for j in range(3)] for i in range(64)], float)
    k = np.clip(u, 0, 1) * 63
    i = np.minimum(k.astype(int), 62)
    f = (k - i)[..., None]
    return (t[i] * (1 - f) + t[i + 1] * f) / 255


# ------------------------------------------------------------------ title / end
def title(dur=3.4):
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        logo(f, LOGO, 60, 30, 130)
        a1, a2, a3 = ease_out(ramp(t, 0.2, 0.9)), ease_out(ramp(t, 0.45, 1.2)), ease_out(ramp(t, 0.75, 1.5))
        label(c, 'PART 4', 96 - 30 * (1 - a1), 390, 28, alpha=a1)
        text(c, 'High strain rate testing', 96 - 30 * (1 - a2), 545, 100, True, alpha=a2)
        text(c, 'Split Hopkinson bar, loaded by a robot', 96 - 30 * (1 - a3), 615, 38, color=es.MUTED, alpha=a3)
        c.set_source_rgba(*rgb(BLUE, a3))
        c.rectangle(96, 665, 140 * a3, 9)
        c.fill()
        text(c, 'Mohr Lab · ETH Zurich', 96, H - 64, 22, color=es.MUTED, alpha=a3)
        yield f


def end_card(dur=3.5):
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        h = 150
        wlog = int(LOGO.shape[1] * h / LOGO.shape[0])
        logo(f, LOGO, (W - wlog) // 2, 380, h, ease_out(ramp(t, 0.1, 0.9)))
        text(f.ctx, 'Mohr Lab · ETH Zurich', W / 2, 640, 34, alpha=ease_out(ramp(t, 0.5, 1.3)), anchor='c',
             color=es.MUTED)
        yield f


# ------------------------------------------------------------------ footage
def clip(path, ss, dur, speed, cap, sub, cap_t=(0.3, None), zoom=(1.0, 1.0), crop=None):
    """A clip segment with the corner tag and a lower third; zoom: slow push-in (start, end scale)."""
    vf = (crop + ',' if crop else '') + 'scale=1920:1080'
    frames = list(video_frames(path, ss, dur, vf, speed))
    n = len(frames)
    t1 = cap_t[1] if cap_t[1] is not None else n / FPS - 0.3
    for i, img in enumerate(frames):
        t = i / FPS
        s = zoom[0] + (zoom[1] - zoom[0]) * ease(i / max(n - 1, 1))
        if s != 1.0:
            M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
            img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR)
        f = Frame()
        f.paste_bgr(img)
        corner_tag(f.ctx, TAG)
        a = min(ramp(t, cap_t[0], cap_t[0] + 0.6), 1 - ramp(t, t1 - 0.4, t1))
        if a > 0:
            caption(f.ctx, cap, sub, a)
        yield f


def rack_pick():
    return clip(os.path.join(RUSH, 'DSC_0166.MOV'), 1.0, 20.0, 3.0, 'The robot takes the next specimen',
                'Engraved specimens in the rack (×3 speed)')


def bars():
    return clip(os.path.join(RUSH, 'DSC_0173.MOV'), 2.0, 5.0, 1.0, 'Split Hopkinson bar',
                'The specimen is clamped between two steel bars', zoom=(1.0, 1.06))


BAR = os.path.join(RUSH, 'DSC_0176_proxy.mp4')       # DSC_0176 re-encoded on the lab PC (same timing)


def place():
    return clip(BAR, 88.0, 38.0, 4.0, 'Placed and clamped between the two bars', 'Split Hopkinson bar (×4 speed)')


def test_real():
    return clip(BAR, 359.0, 3.2, 1.0, 'The test, at real speed', 'Over in about 2 ms', cap_t=(0.1, None))


def broken():
    return clip(BAR, 369.0, 4.0, 1.0, 'Slant fracture', 'The same crack as in the high-speed images',
                cap_t=(0.2, None))


def removal():
    return clip(BAR, 381.0, 62.0, 6.0, 'Both halves are removed by the robot', 'Ready for the next specimen '
                '(×6 speed)')


# ------------------------------------------------------------------ specimen check
def sample_id():
    return json.load(open(os.path.join(TDIR, 'Sample_ID.json')))


def first_slowmo_frame():
    cap = cv2.VideoCapture(SLOWMO)
    ok, img = cap.read()
    cap.release()
    return img


def check(dur=7.0):
    """High-speed camera view of the clamped specimen, the detected edges and centre, then the test card."""
    raw = first_slowmo_frame()                                       # 1280 x 560
    rec = cv2.imread(os.path.join(TDIR, 'FeatureRecognition.tiff'))  # 640 x 280, edges (red), centre (green)
    rec = cv2.resize(rec, (raw.shape[1], raw.shape[0]), interpolation=cv2.INTER_NEAREST)
    lines = ((rec[..., 1] > 150) & (rec[..., 2] < 120)) | ((rec[..., 2] > 150) & (rec[..., 1] < 100))
    lines = cv2.dilate(lines.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    sid = sample_id()
    g = sid['General Info']
    pw, ph = 1248, 546                                               # image panel
    x0, y0 = 96, 300
    raw_s = cv2.resize(raw, (pw, ph), interpolation=cv2.INTER_AREA)
    ln_s = cv2.resize(lines.astype(np.uint8), (pw, ph), interpolation=cv2.INTER_NEAREST) > 0
    rec_col = cv2.resize(rec, (pw, ph), interpolation=cv2.INTER_NEAREST)
    rows = [('Material', g['Material']), ('Geometry', 'UT40 (uniaxial tension)'),
            ('Orientation', '%d° to rolling' % g['Orientation']), ('Test', 'no. %d' % g['Test Number']),
            ('Striker pressure', '%g bar' % g['Pressure [bar]'])]
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        corner_tag(c, TAG)
        a = ease_out(ramp(t, 0.0, 0.6))
        text(c, 'Specimen check before the test', 96, 150, 40, True, alpha=a)
        text(c, 'High-speed camera, 100 000 images per second', 96, 196, 26, color=es.MUTED, alpha=a)
        img = raw_s.copy()
        b = ease(ramp(t, 1.0, 1.8))                                  # detected edges and centre line
        if b > 0:
            img[ln_s] = (img[ln_s] * (1 - b) + rec_col[ln_s] * b).astype(np.uint8)
        f.surf.flush()
        f.a[y0:y0 + ph, x0:x0 + pw, :3] = (img * a + 255 * (1 - a)).astype(np.uint8)
        f.surf.mark_dirty()
        if b > 0:
            label(c, 'Edges and centre detected', x0 + 24, y0 + ph - 70, 24, alpha=b, fill=BLUE)
        # test card
        cx, cy = 1440, 300
        for k, (key, val) in enumerate(rows):
            ak = ease_out(ramp(t, 2.2 + 0.25 * k, 2.8 + 0.25 * k))
            if ak <= 0:
                continue
            yy = cy + 40 + 104 * k
            text(c, key, cx + 30 * (1 - ak), yy, 24, color=es.MUTED, alpha=ak)
            text(c, val, cx + 30 * (1 - ak), yy + 40, 34, True, alpha=ak)
        ah = ease_out(ramp(t, 2.0, 2.6))
        if ah > 0:
            c.set_source_rgba(*rgb(BLUE, ah))
            c.rectangle(cx - 28, cy, 6, 104 * len(rows) - 10)
            c.fill()
        yield f


# ------------------------------------------------------------------ slow motion + curve
def test_data():
    L = open(os.path.join(TDIR, TEST + '_Front_DIC_File.txt'), encoding='latin1').read().splitlines()[4:]
    d = np.array([[float(v) if v else np.nan for v in l.split(';')[:5]] for l in L if l.strip()])
    return d[:, 0] * 1e3, d[:, 1], d[:, 4]                         # time [ms], U1 [mm], force [kN]


def read_video(path, y0=0, y1=None):
    cap = cv2.VideoCapture(path)
    out = []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        out.append(img[y0:y1])
    cap.release()
    return out


def slowmo(hold=2.0):
    raw = read_video(SLOWMO)
    dic = read_video(DICV, 72, 632)
    tm, u, F = test_data()
    n = min(len(raw), len(dic), len(tm))
    brk = int(np.argmax((F < 0.3 * np.nanmax(F)) & (np.arange(len(F)) > np.nanargmax(F))))   # fracture index
    start = int(np.argmax(F > 0.5))                                   # load arrives
    # layout
    pw, ph = 1200, 525
    x0, y0 = 96, 290
    gx, gy, gw, gh = 1420, 290, 430, 525                              # graph box (axes area)
    umax, fmax = 8.0, 16.0
    X = lambda v: gx + gw * v / umax                                  # noqa: E731
    Y = lambda v: gy + gh - gh * v / fmax                             # noqa: E731
    total = n + int(hold * FPS)
    for i in range(total):
        k = min(i, n - 1)
        t = i / FPS
        f = Frame()
        c = f.ctx
        corner_tag(c, TAG)
        text(c, 'The test, 4000× slower', 96, 150, 40, True)
        text(c, 'High-speed camera images with the strain field (DIC), and the measured force', 96, 196, 26,
             color=es.MUTED)
        m = ease(ramp(k, start - 4, start + 8))                       # raw -> DIC overlay as the load arrives
        img = raw[k].astype(np.float32) * (1 - m) + dic[k].astype(np.float32) * m
        img = cv2.resize(img.astype(np.uint8), (pw, ph), interpolation=cv2.INTER_AREA)
        f.surf.flush()
        f.a[y0:y0 + ph, x0:x0 + pw, :3] = img
        f.surf.mark_dirty()
        # time counter on the image
        label(c, '%.2f ms' % tm[k], x0 + pw - 24, y0 + 24, 28, anchor='r')
        # strain colour bar under the image
        bx, by, bw, bh = x0 + 330, y0 + ph + 34, 520, 18
        bar = (turbo(np.linspace(0, 1, bw))[None].repeat(bh, 0) * 255).astype(np.uint8)[..., ::-1]
        f.surf.flush()
        f.a[by:by + bh, bx:bx + bw, :3] = (bar * m + 255 * (1 - m)).astype(np.uint8)
        f.surf.mark_dirty()
        text(c, 'Axial strain', x0, by + 16, 24, color='#000000', alpha=m)
        for v in (0, 0.2, 0.4, 0.6):
            text(c, '%g' % v, bx + bw * v / 0.6, by + bh + 28, 20, color=es.MUTED, alpha=m, anchor='c')
        # graph: axes, grid, full curve faint, drawn part bold, pointer
        c.set_line_width(1)
        for v in range(0, 17, 4):
            c.set_source_rgba(*rgb('#000000', 0.10))
            c.move_to(gx, Y(v))
            c.line_to(gx + gw, Y(v))
            c.stroke()
            text(c, '%d' % v, gx - 14, Y(v) + 7, 20, color=es.MUTED, anchor='r')
        for v in range(0, 9, 2):
            text(c, '%d' % v, X(v), gy + gh + 30, 20, color=es.MUTED, anchor='c')
        c.set_source_rgba(*rgb('#000000', 0.6))
        c.set_line_width(2)
        c.move_to(gx, gy)
        c.line_to(gx, gy + gh)
        c.line_to(gx + gw, gy + gh)
        c.stroke()
        text(c, 'Force [kN]', gx - 14, gy - 24, 22, True, anchor='l')
        text(c, 'Displacement [mm]', gx + gw, gy + gh + 66, 22, True, anchor='r')
        end = min(k, brk)
        c.set_source_rgba(*rgb(BLUE, 1))
        c.set_line_width(4)
        for j in range(0, end + 1):
            uu, ff = u[j], max(F[j], 0)
            (c.move_to if j == 0 else c.line_to)(X(uu), Y(ff))
        c.stroke()
        pu, pf = u[end], max(F[end], 0)
        c.set_source_rgba(*rgb(RED, 1))
        c.arc(X(pu), Y(pf), 9, 0, 6.2832)
        c.fill()
        if k >= brk:                                                  # fracture
            af = ease_out(ramp(i, brk, brk + 10))
            label(c, 'Fracture', X(pu) - 20, Y(pf) - 70, 24, alpha=af, fill=RED, anchor='r')
        else:
            text(c, '%.1f kN' % pf, X(pu) + 16, Y(pf) - 14, 22, True, color=RED)
        yield f
