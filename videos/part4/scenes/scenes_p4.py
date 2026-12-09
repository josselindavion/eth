"""Part 4 – quasi-static test on the 50 kN machine.

One cycle, told with the two long takes "bien" (test UT40_030_003, slow test with DIC) and "bien2" (other angle,
next cycle): the robot takes the specimen from the rack, shows it to the cameras (QR code read, excerpt of the
machine software), places it in the grips, the test runs to fracture, the robot takes the two halves out. Then the
DIC result of the same test (UT40_030_003): strain field on the camera images next to the force-displacement curve
that builds up with them, and the high-speed images of the fracture.

Style (Parts 2 and 4): real footage, hard cuts on the action, few factual labels, no camera names or speed factors,
no iPhone footage."""
import os
import subprocess
import sys

import cv2
import numpy as np
from matplotlib import cm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'part1', 'scenes'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'part2', 'scenes'))
from engine import BLUE, FPS, H, W, Frame, es, font, logo, rgb, text  # noqa: E402
import scenes_p2 as P2  # noqa: E402
from scenes_p2 import frames, note, single  # noqa: E402
from vtkdic import read_mesh  # noqa: E402

KEY = '/mnt/user-data/uploads/Josselin'
PROXY = os.path.join(KEY, 'videos', '_proxy')
B1 = os.path.join(PROXY, 'bien.mp4')        # UT40_030_003, 2026-12-09 16:23
B2 = os.path.join(PROXY, 'bien2.mp4')       # UT40_075_001, next cycle, other angle
REC = os.path.join(KEY, 'videos', 'Recording 2026-12-08 173103.mp4')
TEST = os.path.join(KEY, '50KNTESTS', 'UT40_030', '2022_05_04_D_UT40_030_003')
PICS = os.path.join(TEST, '_pics')
MESH = os.path.join(TEST, 'DIC Processing', 'Outputs', '__processing', '__meshes')
DARK = (26, 26, 26)


# ------------------------------------------------------------------ title / end
def title(dur=3.0):
    lines = [('Part 4', 470, 30, False, es.MUTED), ('Quasi-static test, 50 kN machine', 545, 84, True, es.ETH['blue']),
             ('Robot loading, QR code check, test with DIC, unloading', 605, 34, False, es.MUTED)]
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        a = min(1.0, t / 0.4, (dur - t) / 0.4)
        logo(f, P2.LOGO, 60, 30, 130, a)
        for s, y, size, bold, col in lines:
            text(f.ctx, s, 96, y, size, bold, color=col, alpha=a)
        yield f


end_card = P2.end_card


def seq(*shots):
    for shot in shots:
        yield from single(*shot)


# ------------------------------------------------------------------ the cycle
D154 = os.path.join(KEY, 'videos', 'DSC_0154.MOV')   # close-up of the same rack, the gripper goes into a slot


def pick():
    """Close-up (DSC_0154): the gripper goes down into the slot and closes (green LED); cut to bien2 (wide) when
    its gripper LED turns green too, the specimen comes out of the rack and is carried to the machine."""
    return seq((D154, 11.0, 6.7, 2.5, '', 'Specimen taken from the rack'), (B2, 30.5, 21.5, 5.0))


def to_cameras():
    """bien2 brings the specimen under the upper grip; cut on the same move to bien (other angle), 1 s before it
    stops there, same speed on both sides of the cut. Robot moves sped up (v3). Then the lights flash (22.9-25.7 s in bien): the front and
    side cameras read the QR code."""
    return seq((B2, 52.0, 4.5, 2.5), (B1, 21.0, 1.8, 2.5), (B1, 22.8, 3.0, 1.0, '', 'QR code read'))


def qr_software():
    """Machine software at the same moment: the front and side camera images flash, the field
    'QR code read - Sample ID' is cleared and filled with the ID decoded from the engraved code."""
    n = int(6.0 * FPS)
    views = frames(REC, 48.5, 6.0, 383 * 2, 478 * 2, 'crop=383:478:1036:452', 1.0)
    field = frames(REC, 48.5, 6.0, 186 * 3, 52 * 3, 'crop=186:52:1462:934', 1.0)
    for i in range(n):
        f = Frame(DARK)
        img = f.bgr.copy()
        img[62:62 + 956, 180:180 + 766] = views[i]
        img[464:464 + 156, 1120:1120 + 558] = field[i]
        f.paste_bgr(img)
        note(f.ctx, 'QR code read: specimen ID')
        yield f


def to_grips():
    """bien: the robot carries the specimen to the open grips (wide), then close: it holds it between the grips,
    the grips close, the gripper opens and leaves."""
    return seq((B1, 25.8, 8.2, 2.5), (B1, 54.0, 52.0, 5.0, '', 'Specimen clamped in the grips'))


def test_run():
    """bien: the lights come on and the test starts; the 204 s of loading pass quickly; the lights go off after the
    fracture and the two halves are visible."""
    return seq((B1, 120.0, 6.0, 1.0, '', 'Tensile test'), (B1, 126.0, 204.0, 40.0, '', 'Tensile test'),
               (B1, 330.0, 9.0, 1.2, '', 'Fracture'))


def unload():
    """bien: the gripper takes the upper half out; cut to bien2 (other angle) for the lower half."""
    return seq((B1, 341.0, 24.0, 4.0, '', 'Broken halves taken out'),
               (B2, 443.0, 27.0, 4.0, '', 'Broken halves taken out'))


# ------------------------------------------------------------------ DIC + force-displacement
def _dic_data():
    """Rows of the DIC file = camera images: time [s], machine displacement [mm], force [N]."""
    rows = [l.split(';') for l in open(os.path.join(TEST, '2022_05_04_D_UT40_030_003_Front_DIC_File.txt'),
                                        encoding='latin1').read().splitlines()[4:]]
    t = np.array([float(r[0]) for r in rows])
    u = np.array([float(r[1]) for r in rows])
    F = np.array([float(r[4]) for r in rows]) / 1000.0
    return t, u, F


CROP = (540, 1880, 210, 670)             # x0, x1, y0, y1 in the 2560 x 1000 camera image
PANEL = (150, 50, 1000)                  # x, y, height of the rotated image on screen
EMAX = 0.6
_LUT = (cm.turbo(np.linspace(0, 1, 256))[:, :3] * 255).astype(np.uint8)[:, ::-1]   # BGR


def _gray(k):
    return cv2.cvtColor(cv2.imread(os.path.join(PICS, '%05d_0.tiff' % k), 0), cv2.COLOR_GRAY2BGR)


def _overlay(k, mk=None):
    """Camera image k (grey) with the equivalent strain field of mesh mk (default k) drawn on the deformed mesh.
    Mesh 396 serves the high-speed images 390-395, which differ by less than a pixel."""
    im = _gray(k)
    mp = os.path.join(MESH, 'mesh_%05d.vtk' % (k if mk is None else mk))
    if not os.path.exists(mp):
        return im
    _, tris, f = read_mesh(mp)
    x, y, e = f['x'] + f['u'], f['y'] + f['v'], f['e_eff']
    et = np.nanmean(e[tris], 1)
    ok = np.isfinite(et)
    tris, et = tris[ok], et[ok]
    q = np.clip((et / EMAX * 255).round(), 0, 255).astype(int)
    pts = np.stack([x[tris], y[tris]], 2).round().astype(np.int32)
    ov = im.copy()
    for b in np.unique(q):
        cv2.fillPoly(ov, list(pts[q == b]), _LUT[b].tolist())
    mask = np.zeros(im.shape[:2], np.uint8)
    cv2.fillPoly(mask, list(pts), 255)
    mask = cv2.erode(mask, np.ones((15, 15), np.uint8))          # drop the noisy fringe along the edges
    out = im.copy()
    sel = mask > 0
    out[sel] = (0.62 * ov[sel] + 0.38 * im[sel]).astype(np.uint8)
    return out


def _panel(img):
    x0, x1, y0, y1 = CROP
    r = cv2.rotate(img[y0:y1, x0:x1], cv2.ROTATE_90_CLOCKWISE)        # the machine is vertical
    h = PANEL[2]
    w = int(round(r.shape[1] * h / r.shape[0]))
    return cv2.resize(r, (w, h), interpolation=cv2.INTER_AREA)


def _plot(c, u, F, n, x0=900, y0=110, pw=940, ph=760, umax=7.0, fmax=15.0):
    X = lambda v: x0 + v / umax * pw                    # noqa: E731
    Y = lambda v: y0 + ph - v / fmax * ph               # noqa: E731
    c.set_line_width(1)
    c.set_source_rgba(*rgb('#D9D9D9', 1))
    for v in range(0, 8):
        c.move_to(X(v), y0)
        c.line_to(X(v), y0 + ph)
    for v in range(0, 16, 3):
        c.move_to(x0, Y(v))
        c.line_to(x0 + pw, Y(v))
    c.stroke()
    c.set_source_rgba(*rgb(es.MUTED, 1))
    c.set_line_width(2)
    c.move_to(x0, y0)
    c.line_to(x0, y0 + ph)
    c.line_to(x0 + pw, y0 + ph)
    c.stroke()
    for v in range(0, 8):
        text(c, str(v), X(v), y0 + ph + 40, 26, color=es.MUTED, anchor='c')
    for v in range(0, 16, 3):
        text(c, str(v), x0 - 18, Y(v) + 9, 26, color=es.MUTED, anchor='r')
    text(c, 'Displacement [mm]', x0 + pw / 2, y0 + ph + 86, 28, color=es.MUTED, anchor='c')
    c.save()
    c.translate(x0 - 70, y0 + ph / 2)
    c.rotate(-np.pi / 2)
    text(c, 'Force [kN]', 0, 0, 28, color=es.MUTED, anchor='c')
    c.restore()
    if n < 1:
        return
    i = int(np.floor(n))
    fr = n - i
    us, Fs = list(u[:i + 1]), list(F[:i + 1])
    if i + 1 < len(u) and fr > 0:
        us.append(u[i] + fr * (u[i + 1] - u[i]))
        Fs.append(F[i] + fr * (F[i + 1] - F[i]))
    c.set_source_rgba(*rgb(BLUE, 1))
    c.set_line_width(4)
    c.move_to(X(us[0]), Y(Fs[0]))
    for a, b in zip(us[1:], Fs[1:]):
        c.line_to(X(a), Y(b))
    c.stroke()
    c.set_source_rgba(*rgb(es.ORANGE, 1))
    c.arc(X(us[-1]), Y(Fs[-1]), 9, 0, 6.2832)
    c.fill()
    text(c, 'F = %.1f kN' % Fs[-1], x0 + pw - 10, y0 + 40, 30, True, color=BLUE, anchor='r')
    return X(us[-1]), Y(Fs[-1])


def _colorbar(c, x, y, h=420, w=26):
    for j in range(h):
        b = _LUT[int(255 * (1 - j / (h - 1)))]
        c.set_source_rgba(b[2] / 255, b[1] / 255, b[0] / 255, 1)
        c.rectangle(x, y + j, w, 1.2)
        c.fill()
    for v in (0.0, 0.2, 0.4, 0.6):
        yy = y + h - v / EMAX * h
        text(c, '%.1f' % v, x + w + 12, yy + 9, 24, color=es.MUTED)
    c.save()
    c.translate(x + w + 80, y + h / 2)
    c.rotate(-np.pi / 2)
    text(c, 'Equivalent strain', 0, 0, 24, color=es.MUTED, anchor='c')
    c.restore()


def dic():
    """Left: camera image of the test with the DIC strain field (machine vertical, as in the footage). Right: the
    force-displacement curve, drawn up to the current image. 1 image per second during the test (every second
    image shown), then the high-speed images, 1 ms apart, before and after the fracture (between images 396
    and 397)."""
    t, u, F = _dic_data()
    last = 396                                            # last image before the fracture
    valid = 395                                           # row 396 already holds the post-fracture jump of U1
    plan = [(0, 0.5)] + [(k, 2 / FPS) for k in range(0, 207, 2)] + [(k, 0.2) for k in range(390, 397)] + \
           [(k, 0.25) for k in range(397, 408)] + [(407, 1.6)]
    pan, shown = None, None
    for j, (k, d) in enumerate(plan):
        if k != shown:
            img = _overlay(k) if k <= 206 else _overlay(k, 396) if k <= last else _gray(k)
            pan, shown = _panel(img), k
        nf = int(round(d * FPS))
        for i in range(nf):
            f = Frame()
            base = f.bgr.copy()
            x, y, h = PANEL
            base[y:y + h, x:x + pan.shape[1]] = pan
            f.paste_bgr(base)
            c = f.ctx
            if k == 0 and j == 0:
                n = 0
            elif k <= 206:
                n = min(k + 2 * i / nf, 206)               # curve runs smoothly between two shown images
            else:
                n = min(k, valid)
            end = _plot(c, u, F, n)
            if k <= last:
                _colorbar(c, x + pan.shape[1] + 30, y + 290)
            if k > last and end:
                text(c, 'Fracture', end[0] - 20, end[1] - 30, 30, True, color=es.ETH['red'], anchor='r')
            note(c, 'DIC strain field and force, same test' if k <= 206 else 'High-speed images, 1 ms apart')
            yield f

