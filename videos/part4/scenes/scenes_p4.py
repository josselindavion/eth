"""Part 4 – high strain rate test, v2: several cameras on the same cycle, the QR code read in front of the camera,
vertical grips (the Nikon DSC_0173–0176 shots and the high-speed images are turned 90° clockwise, as in the lab),
little text, hard cuts.

Test shown in slow motion: 2022_05_04_D_UT_00_005 (high-speed images, DIC, force)."""
import json
import os
import subprocess
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'part1', 'scenes'))
from engine import BLUE, FPS, H, RED, W, Frame, es, font, logo, rgb, text  # noqa: E402
from scenes_a import LOGO  # noqa: E402

KEY = '/mnt/user-data/uploads/Josselin'
RUSH = os.path.join(KEY, 'videos')
PROXY = os.path.join(RUSH, '_proxy')
TEST = '2022_05_04_D_UT_00_005'
TDIR = os.path.join(KEY, TEST)
SLOWMO = os.path.join(RUSH, '2022_05_04_D_videos', 'slowmo', 'UT', TEST + '_slowmo.mp4')
DICV = os.path.join(RUSH, '2022_05_04_D_videos', 'DIC', 'UT', TEST + '_DIC.mp4')
GUI = os.path.join(RUSH, 'Recording 2026-12-08 173103.mp4')
V155, V156 = os.path.join(PROXY, 'DSC_0155.mp4'), os.path.join(PROXY, 'DSC_0156.mp4')
V176 = os.path.join(RUSH, 'DSC_0176_proxy.mp4')
V166 = os.path.join(RUSH, 'DSC_0166.MOV')
INK = '#1A1A1A'
TURBO = ("30123b351e58392a733d358b4040a2424bb54456c74661d6466be34776ee4680f6458afc4294ff3d9efe37a8fa2fb2f427bee920c7df"
         "1bd0d518d7ca18dec01ae4b620eaac2aefa135f39443f78752fa7a61fc6c71fe5f80ff538fff499cfe40a9fb39b4f836bef434c8ef34d2"
         "e935dbe236e3db38ebd339f1cb3af6c33afaba39fcb136fea732fe9b2dfe9029fc8423f9751df56918f15d13ec530fe7490ce14109da39"
         "07d23105ca2a04c12302b71d02ac1701a11201950d018808027a0403")
# DSC_0173–0176 were filmed with the camera on its side: turn clockwise, crop around the specimen
ROT176 = 'crop=1400:830:260:105,transpose=1'


def turbo(u):
    t = np.array([[int(TURBO[6 * i + 2 * j:6 * i + 2 * j + 2], 16) for j in range(3)] for i in range(64)], float)
    k = np.clip(u, 0, 1) * 63
    i = np.minimum(k.astype(int), 62)
    f = (k - i)[..., None]
    return (t[i] * (1 - f) + t[i + 1] * f) / 255


# ------------------------------------------------------------------ helpers
def frames(path, ss, dur, w, h, pre='', speed=1.0):
    """Frames (BGR, w x h) of a clip segment: pre filter (crop / rotate), cover-scale to w x h, speed, 25 fps."""
    n = int(round(dur / speed * FPS))
    vf = (pre + ',' if pre else '') + ('scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,'
                                         'setpts=PTS/%g,fps=%d' % (w, h, w, h, speed, FPS))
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
    while out and len(out) < n:                       # pad a short read with the last frame
        out.append(out[-1])
    return out


def put(f, img, x, y):
    f.surf.flush()
    h, w = img.shape[:2]
    f.a[y:y + h, x:x + w, :3] = img
    f.surf.mark_dirty()


def note(ctx, s, x=48, y=None, size=24):
    """Small factual label, white on dark, bottom-left (no animation)."""
    y = H - 64 if y is None else y
    font(ctx, size)
    e = ctx.text_extents(s)
    ctx.set_source_rgba(0, 0, 0, 0.62)
    ctx.rectangle(x - 14, y - size - 8, e.x_advance + 28, size + 24)
    ctx.fill()
    text(ctx, s, x, y, size, color='#FFFFFF')


def tag(ctx, s, x, y, anchor='l'):
    """Speed or camera tag in a panel corner."""
    font(ctx, 20)
    e = ctx.text_extents(s)
    x0 = x if anchor == 'l' else x - e.x_advance - 20
    ctx.set_source_rgba(0, 0, 0, 0.55)
    ctx.rectangle(x0, y, e.x_advance + 20, 32)
    ctx.fill()
    text(ctx, s, x0 + 10, y + 23, 20, color='#FFFFFF')


def panels(specs, label=None, gap=6):
    """Side-by-side clips (one column each, cameras of the same step). specs: (path, ss, dur, pre, speed, tag)."""
    k = len(specs)
    w = (W - gap * (k - 1)) // k
    cols = [frames(p, ss, d, w, H, pre, sp) for p, ss, d, pre, sp, _ in specs]
    n = min(len(c) for c in cols)
    for i in range(n):
        f = Frame((0, 0, 0))
        for j, c in enumerate(cols):
            put(f, c[i], j * (w + gap), 0)
            if specs[j][5]:
                tag(f.ctx, specs[j][5], j * (w + gap) + w - 16, 20, 'r')
        if label:
            note(f.ctx, label)
        yield f


def single(path, ss, dur, speed=1.0, pre='', label=None, speed_tag=None):
    for img in frames(path, ss, dur, W, H, pre, speed):
        f = Frame()
        f.paste_bgr(img)
        if speed_tag:
            tag(f.ctx, speed_tag, W - 32, 28, 'r')
        if label:
            note(f.ctx, label)
        yield f


# ------------------------------------------------------------------ title / end
def slate(lines, dur):
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        a = min(1.0, t / 0.4, (dur - t) / 0.4)
        logo(f, LOGO, 60, 30, 130, a)
        for s, y, size, bold, col in lines:
            text(f.ctx, s, 96, y, size, bold, color=col, alpha=a)
        yield f


def title():
    return slate([('Part 4', 470, 30, False, es.MUTED), ('High strain rate testing', 545, 84, True, INK),
                  ('Automated cell: robot, QR code, high-speed camera', 605, 34, False, es.MUTED)], 3.0)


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


# ------------------------------------------------------------------ the cycle
# Main camera: DSC_0155 then DSC_0156 (same tripod, one continuous cycle). Other angles are cut in on the action
# (multi-camera edit) or shown side by side only where they are synchronised (light of the high-speed camera).
ASSETS = os.path.join(HERE, '..', 'assets')
S2673, S2677, S2678 = (os.path.join(ASSETS, 'stab_%s.mp4' % n) for n in ('IMG_2673', 'IMG_2677', 'IMG_2678'))
LIGHT_156, LIGHT_176 = 379.32, 360.44                # the high-speed camera light comes on (same event)


def seq(*shots):
    for path, ss, dur, speed, pre, label in shots:
        yield from single(path, ss, dur, speed, pre, label)


def rack():
    """Close-up: the gripper takes the specimen; cut on the lift to the wide shot, the robot carries it away."""
    return seq((V166, 1.0, 16.0, 3.0, '', None), (V155, 26.0, 16.0, 3.0, '', None))


def qr():
    """Same camera, closer: the specimen held in front of the QR camera, the light flashes (48–51 s)."""
    yield from single(V155, 43.5, 9.5, 1.0, 'crop=1280:720:200:0', 'QR code read')
    yield from gui_qr(46.0, 3.6)


def gui_qr(ss=44.0, dur=6.0):
    """The two camera views and the decoded sample ID, cropped from the machine software (screen recording)."""
    cams = frames(GUI, ss, dur, 395, 450, 'crop=395:450:1035:465')
    field = frames(GUI, ss, dur, 180, 44, 'crop=180:44:1465:938')
    n = min(len(cams), len(field))
    for i in range(n):
        f = Frame((236, 236, 236))
        big = cv2.resize(cams[i], (int(395 * 1.9), int(450 * 1.9)), interpolation=cv2.INTER_CUBIC)
        put(f, big, 160, (H - big.shape[0]) // 2)
        fl = cv2.resize(field[i], (180 * 4, 44 * 4), interpolation=cv2.INTER_CUBIC)
        put(f, fl, 1060, 452)
        yield f


def clamp():
    """Insertion and clamping: main camera, stabilised close-up, main camera again."""
    return seq((V155, 62.0, 22.0, 4.0, '', None), (S2673, 0.0, 20.0, 3.0, '', None),
               (V155, 100.0, 22.0, 4.0, '', None))


# ------------------------------------------------------------------ specimen check (high-speed camera)
def sample_id():
    return json.load(open(os.path.join(TDIR, 'Sample_ID.json')))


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


def check(dur=6.0):
    """High-speed camera before the test: detected edges and centre line, then the test record."""
    cap = cv2.VideoCapture(SLOWMO)
    ok, raw = cap.read()
    cap.release()
    rec = cv2.imread(os.path.join(TDIR, 'FeatureRecognition.tiff'))
    rec = cv2.resize(rec, (raw.shape[1], raw.shape[0]), interpolation=cv2.INTER_NEAREST)
    lines = ((rec[..., 1] > 150) & (rec[..., 2] < 120)) | ((rec[..., 2] > 150) & (rec[..., 1] < 100))
    raw, rec, lines = (cv2.rotate(a, cv2.ROTATE_90_CLOCKWISE) for a in (raw, rec, lines.astype(np.uint8)))
    ph = 900
    pw = int(raw.shape[1] * ph / raw.shape[0])
    x0, y0 = 300, 120
    raw_s = cv2.resize(raw, (pw, ph), interpolation=cv2.INTER_AREA)
    rec_s = cv2.resize(rec, (pw, ph), interpolation=cv2.INTER_NEAREST)
    ln = cv2.dilate(cv2.resize(lines, (pw, ph), interpolation=cv2.INTER_NEAREST), np.ones((3, 3), np.uint8)) > 0
    g = sample_id()['General Info']
    rows = [('Test', TEST), ('Geometry', 'UT40, %d° to rolling' % g['Orientation']),
            ('Striker pressure', '%g bar' % g['Pressure [bar]'])]
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        img = raw_s.copy()
        if t > 1.2:
            img[ln] = rec_s[ln]
        put(f, img, x0, y0)
        text(f.ctx, 'High-speed camera, before the test', x0, 80, 26, color=es.MUTED)
        if t > 1.2:
            text(f.ctx, 'Edges and centre line detected', x0 + pw + 60, 200, 30, True, color=INK)
        if t > 2.4:
            for k, (a, b) in enumerate(rows):
                text(f.ctx, a, x0 + pw + 60, 300 + 90 * k, 22, color=es.MUTED)
                text(f.ctx, b, x0 + pw + 60, 334 + 90 * k, 30, color=INK)
        yield f


# ------------------------------------------------------------------ real speed, slow motion, fracture, removal
def real_speed(before=1.4, dur=4.2):
    """Two cameras side by side, synchronised on the light of the high-speed camera."""
    return panels([(V156, LIGHT_156 - before, dur, 'crop=960:1080:150:0', 1.0, None),
                   (V176, LIGHT_176 - before, dur, ROT176, 1.0, None)], label='Real speed: the test lasts 2 ms')


def test_data():
    L = open(os.path.join(TDIR, TEST + '_Front_DIC_File.txt'), encoding='latin1').read().splitlines()[4:]
    d = np.array([[float(v) if v else np.nan for v in l.split(';')[:5]] for l in L if l.strip()])
    return d[:, 0] * 1e3, d[:, 1], d[:, 4]                          # time [ms], U1 [mm], force [kN]


def slowmo(hold=1.6):
    raw = [cv2.rotate(a, cv2.ROTATE_90_CLOCKWISE) for a in read_video(SLOWMO)]
    dic = [cv2.rotate(a, cv2.ROTATE_90_CLOCKWISE) for a in read_video(DICV, 72, 632)]
    tm, u, F = test_data()
    n = min(len(raw), len(dic), len(tm))
    brk = int(np.argmax((F < 0.3 * np.nanmax(F)) & (np.arange(len(F)) > np.nanargmax(F))))
    ph = 900
    pw = int(raw[0].shape[1] * ph / raw[0].shape[0])                # 394
    xr, xd, y0 = 96, 96 + pw + 24, 120
    gx, gy, gw, gh = 1180, 200, 640, 640
    umax, fmax = 8.0, 16.0
    X = lambda v: gx + gw * v / umax                                  # noqa: E731
    Y = lambda v: gy + gh - gh * v / fmax                             # noqa: E731
    bar = (turbo(np.linspace(1, 0, ph))[:, None].repeat(16, 1) * 255).astype(np.uint8)[..., ::-1]
    for i in range(n + int(hold * FPS)):
        k = min(i, n - 1)
        f = Frame()
        c = f.ctx
        put(f, cv2.resize(raw[k], (pw, ph), interpolation=cv2.INTER_AREA), xr, y0)
        put(f, cv2.resize(dic[k], (pw, ph), interpolation=cv2.INTER_AREA), xd, y0)
        put(f, np.ascontiguousarray(bar), xd + pw + 14, y0)
        for v in (0, 0.2, 0.4, 0.6):
            text(c, '%g' % v, xd + pw + 38, y0 + ph - ph * v / 0.6 + 7, 18, color=es.MUTED)
        text(c, 'High-speed camera, 100 000 images/s', xr, 80, 24, color=es.MUTED)
        text(c, 'Image', xr, y0 + ph + 34, 18, color=es.MUTED)
        text(c, 'Axial strain (DIC)', xd, y0 + ph + 34, 18, color=es.MUTED)
        tag(c, '%.2f ms' % tm[k], xr + 12, y0 + 12)
        # force – displacement
        c.set_line_width(1)
        for v in range(0, 17, 4):
            c.set_source_rgba(0, 0, 0, 0.10)
            c.move_to(gx, Y(v))
            c.line_to(gx + gw, Y(v))
            c.stroke()
            text(c, '%d' % v, gx - 14, Y(v) + 7, 20, color=es.MUTED, anchor='r')
        for v in range(0, 9, 2):
            text(c, '%d' % v, X(v), gy + gh + 30, 20, color=es.MUTED, anchor='c')
        c.set_source_rgba(0, 0, 0, 0.6)
        c.set_line_width(2)
        c.move_to(gx, gy)
        c.line_to(gx, gy + gh)
        c.line_to(gx + gw, gy + gh)
        c.stroke()
        text(c, 'Force [kN]', gx, gy - 28, 22, color=INK)
        text(c, 'Displacement, 24 mm extensometer [mm]', gx + gw, gy + gh + 70, 22, color=INK, anchor='r')
        text(c, 'Played 4000× slower', gx, 80, 24, color=es.MUTED)
        end = min(k, brk)
        c.set_source_rgba(*rgb(BLUE, 1))
        c.set_line_width(3)
        for j in range(end + 1):
            (c.move_to if j == 0 else c.line_to)(X(u[j]), Y(max(F[j], 0)))
        c.stroke()
        c.set_source_rgba(*rgb(RED, 1))
        c.arc(X(u[end]), Y(max(F[end], 0)), 8, 0, 6.2832)
        c.fill()
        yield f


def fracture():
    """Closer view (turned upright): the two halves separate."""
    return single(V176, 368.8, 4.4, 1.0, 'crop=608:1080:346:0,transpose=1')


def removal():
    """Main camera, close-ups of the upper then the lower half being taken out, main camera to the empty grips."""
    return seq((V156, 405.5, 10.5, 3.0, '', None), (S2677, 1.5, 9.5, 2.0, '', None),
               (V156, 440.0, 20.0, 4.0, '', None), (S2678, 0.0, 10.5, 2.0, '', None),
               (V156, 478.0, 10.0, 2.0, '', None))
