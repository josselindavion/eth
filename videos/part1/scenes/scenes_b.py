"""Part 1 – photo and video scenes: Sparrow, template -> cut sheet, cut specimens, CH chain + reaming, shear chain."""
import json
import math
import os
import subprocess
import sys

import cairo
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from engine import (BLUE, FPS, H, RED, W, Frame, Photo, cam_matrix, caption, chain_world, clamp, corner_tag,  # noqa
                    ease, ease_io, ease_out, es, label, ramp, rgb, text, zoom_path)
from scenes_a import GEO_S, geo_layout, draw_specimen  # noqa: E402

ASSETS = os.path.join(HERE, '..', 'assets')
RUSH = '/mnt/user-data/uploads/Josselin/videos'
OUTS = '/mnt/user-data/outputs'


def video_frames(path, ss, dur, vf, speed=1.0):
    """Decoded frames (BGR, 1920x1080) of a clip segment, time-remapped by speed, at 25 fps."""
    n = int(round(dur / speed * FPS))
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(ss), '-t', str(dur), '-i', path, '-vf',
           vf + ',setpts=PTS/%g,fps=%d' % (speed, FPS), '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    k = 0
    while k < n:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        k += 1
    p.stdout.close()
    p.wait()


# ------------------------------------------------------------------ S3 Sparrow
def sparrow(speed=2.4):
    clips = [(os.path.join(OUTS, 'sparrow_v3.mp4'), 'Real Sparrow run on 39 specimens',
              'The sheet shrinks, overlaps (red) are pushed apart'),
             (os.path.join(OUTS, 'sparrow_angles_v1.mp4'), 'Specimens at 0°, 30°, 45°, 60° and 90°',
              'to the rolling direction, as in the test campaigns')]
    s = 0.86
    for ci, (path, t1, t2) in enumerate(clips):
        d = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                           'csv=p=0', path]))
        vf = 'scale=%d:%d,pad=1920:1080:%d:%d:white' % (int(W * s), int(H * s), int(W * (1 - s) / 2) + 40,
                                                          int(H * (1 - s)) - 20)
        for i, img in enumerate(video_frames(path, 0, d, vf, speed)):
            t = i / FPS
            f = Frame()
            f.paste_bgr(img)
            corner_tag(f.ctx, 'AUTOMATIC NESTING · SPARROW')
            a = ease_out(ramp(t, 0.2, 0.9))
            text(f.ctx, t1, 96, 168, 30, True, alpha=a)
            text(f.ctx, t2, 96, 204, 24, color=es.MUTED, alpha=a)
            yield f


# ------------------------------------------------------------------ S4 template -> cut sheet
def sheet_geometry():
    sh = es.load_sheet()
    pieces = []
    for p in sh:                                         # DXF (x along 1140, y along 900) -> sheet photo frame
        from shapely import affinity
        q = affinity.affine_transform(p['poly'], [0, 1, 1, 0, 0, 0])          # X = y, Y = x (mm, Y down)
        pieces.append((q, p['alias']))
    return pieces


def template_to_sheet(dur=9.0):
    pieces = sheet_geometry()
    q = (H - 140) / 1140.0                               # px per mm
    ox, oy = 640 - 450 * q, 70
    order = sorted(range(len(pieces)), key=lambda k: pieces[k][0].centroid.y + 0.3 * pieces[k][0].centroid.x)
    rank = {k: r for r, k in enumerate(order)}
    # rectified photo (4 px/mm) -> template mm through the ECC homography (fitted at 2 px/mm)
    photo = cv2.imread(os.path.join(ASSETS, 'sheet_rect.png'))
    Wp = np.array(json.load(open(os.path.join(ASSETS, 'sheet_tpl_warp.json')))['template_to_rect_2pxmm'])
    half = np.diag([0.5, 0.5, 1.0])
    photo_to_mm = half @ np.linalg.inv(Wp) @ half
    small = cv2.resize(photo, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)   # 2 px/mm level
    # target of the final push-in: a CHD48 specimen near the centre
    chs = [pieces[k][0] for k in range(len(pieces)) if pieces[k][1] == 'CHD48']
    tgt = min(chs, key=lambda g: (g.centroid.x - 450) ** 2 + (g.centroid.y - 640) ** 2).centroid
    B = np.array([[q, 0, ox], [0, q, oy], [0, 0, 1.0]])            # mm -> screen at rest
    # outline of the real sheet: the photo boundary, in mm
    ph, pw = photo.shape[:2]
    quad = np.array([[0, 0, 1], [pw, 0, 1], [pw, ph, 1], [0, ph, 1.0]]) @ photo_to_mm.T
    quad = quad[:, :2] / quad[:, 2:]
    ptgt = B @ np.array([tgt.x, tgt.y, 1.0])
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        u = ease_io(ramp(t, 6.6, 9.0))                   # push-in on a CHD48 specimen at the end
        cc, z = zoom_path(np.array([W / 2, H / 2]), 1.0, ptgt[:2], 3.4, u)
        S = cam_matrix(cc, z) @ B
        corners = np.hstack([quad, np.ones((4, 1))]) @ S.T
        c.set_source_rgba(*rgb('#F2F2F2'))
        c.move_to(*corners[0, :2])
        for k in range(1, 4):
            c.line_to(*corners[k, :2])
        c.close_path()
        c.fill()
        pa = ease(ramp(t, 3.4, 4.8))
        if pa > 0:
            img, sc = (small, 2.0) if z < 1.8 else (photo, 1.0)
            Hs = S @ photo_to_mm @ np.diag([sc, sc, 1.0])
            warped = cv2.warpPerspective(img, Hs, (W, H), flags=cv2.INTER_LINEAR)
            msk = cv2.warpPerspective(np.full(img.shape[:2], 255, np.uint8), Hs, (W, H)).astype(np.float32) / 255
            f.paste_bgr(warped, pa, msk)
        oa = 1 - ease(ramp(t, 4.8, 5.8))                  # outlines fade out once the photo is in
        if oa > 0:
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            for k, (g, alias) in enumerate(pieces):
                a = ease_out(ramp(t, 0.4 + 2.0 * rank[k] / len(pieces), 0.75 + 2.0 * rank[k] / len(pieces)))
                if a <= 0:
                    continue
                for ring in [g.exterior] + list(g.interiors):
                    pts = np.array([[x, y, 1.0] for x, y in ring.coords]) @ S.T
                    c.move_to(*pts[0, :2])
                    for pt in pts[1:]:
                        c.line_to(*pt[:2])
                    c.close_path()
                c.set_source_rgba(*rgb(es.BLUE_LIGHT, a * oa * (1 - pa)))
                c.fill_preserve()
                c.set_source_rgba(*rgb(BLUE, a * oa))
                c.set_line_width(1.2)
                c.stroke()
        c.set_source_rgba(0, 0, 0, 1 - ease(ramp(t, 6.6, 7.4)))
        c.set_line_width(2)
        c.move_to(*corners[0, :2])
        for k in range(1, 4):
            c.line_to(*corners[k, :2])
        c.close_path()
        c.stroke()
        # labels on the right
        la = ease_out(ramp(t, 0.3, 1.0)) * (1 - ease(ramp(t, 3.4, 4.0)))
        lb = ease_out(ramp(t, 4.6, 5.3)) * (1 - ease(ramp(t, 6.6, 7.2)))
        corner_tag(c, 'CUTTING', 1 - ease(ramp(t, 6.6, 7.2)))
        if la > 0:
            label(c, 'Cutting template', 1180, 420, 34, alpha=la)
            text(c, 'SLOWINTFAST_210', 1180, 530, 30, True, alpha=la)
            text(c, '900 × 1140 mm · 210 specimens', 1180, 572, 28, color=es.MUTED, alpha=la)
        if lb > 0:
            label(c, 'Waterjet-cut sheet', 1180, 420, 34, alpha=lb)
            text(c, 'RA980 · 1.4 mm', 1180, 530, 30, True, alpha=lb)
            text(c, 'Material 2022_05_04_D', 1180, 572, 28, color=es.MUTED, alpha=lb)
        yield f


# ------------------------------------------------------------------ S5 cut specimens (photos, same places as S1)
def cut_specimens(dur=5.5):
    files = {'UT40': 'cut_raw_UT40', 'NT20': 'cut_raw_NT20', 'NT06': 'cut_raw_NT06', 'CHD48': 'cut_raw_CHD48',
             'SHMD': 'cut_raw_SH'}
    length = {'UT40': 106, 'NT20': 106, 'NT06': 106, 'CHD48': 106, 'SHMD': 81}
    lay = geo_layout()
    cuts = {}
    for t_, n in files.items():
        im = cv2.imread(os.path.join(ASSETS, n + '.png'), cv2.IMREAD_UNCHANGED)
        s = length[t_] * GEO_S / (im.shape[0] - 40)
        cuts[t_] = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    names = {'UT40': 'UT40', 'NT20': 'NT20', 'NT06': 'NT06', 'CHD48': 'CHD48', 'SHMD': 'SH'}
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        corner_tag(c, 'CUT SPECIMENS')
        text(c, 'Waterjet-cut specimens, ready for pre-treatment', 96, 190, 44, True, alpha=ease_out(ramp(t, 0.2, 0.9)))
        f.surf.flush()
        for k, (ty, im) in enumerate(cuts.items()):
            a = ease_out(ramp(t, 0.3 + 0.18 * k, 1.1 + 0.18 * k))
            if a <= 0:
                continue
            x, y = lay[ty]
            y = y + 40 * (1 - a)
            hh, ww = im.shape[:2]
            x0, y0 = int(x - ww / 2), int(y - hh / 2)
            # soft shadow
            sh = cv2.GaussianBlur(im[..., 3].astype(np.float32) / 255, (0, 0), 9) * 0.25 * a
            reg = f.a[y0 + 10:y0 + 10 + hh, x0 + 6:x0 + 6 + ww, :3].astype(np.float32)
            f.a[y0 + 10:y0 + 10 + hh, x0 + 6:x0 + 6 + ww, :3] = (reg * (1 - sh[..., None])).astype(np.uint8)
            al = im[..., 3:4].astype(np.float32) / 255 * a
            reg = f.a[y0:y0 + hh, x0:x0 + ww, :3].astype(np.float32)
            f.a[y0:y0 + hh, x0:x0 + ww, :3] = (im[..., :3] * al + reg * (1 - al)).astype(np.uint8)
            f.surf.mark_dirty()
            yb = lay[ty][1] + 0.5 * 106 * GEO_S + 70
            text(c, names[ty], lay[ty][0], yb, 34, True, alpha=a, anchor='c')
            f.surf.flush()
        yield f


# ------------------------------------------------------------------ zoom chains (CH, shear)
def chain(names, keys, captions, tag, dur):
    """names: images of the chain; keys: list of (t0, t1, index) camera moves to the view of image index, with the
    image cross-faded in during the last 40 % of the move; captions: list of (t0, t1, title, sub)."""
    align = json.load(open(os.path.join(ASSETS, 'align.json')))
    ph = chain_world(names, align, ASSETS)
    views = [ph[n].fit_view(cover=True) for n in names]
    for i in range(int(dur * FPS)):
        t = i / FPS
        # camera: true zoom between the upright views of successive images (rotation eased along)
        c0, z0, r0 = views[0]
        for (t0, t1, k) in keys:
            if t >= t0:
                cb, zb, rb = views[k]
                u = ease_io(ramp(t, t0, t1))
                c0, z0 = zoom_path(c0, z0, cb, zb, u)
                r0 = r0 + (rb - r0) * u
        cam = cam_matrix(c0, z0, r0)
        f = Frame((0, 0, 0))
        # images: base = last fully shown, overlay = next fading in
        alphas = [1.0] + [0.0] * (len(names) - 1)
        for (t0, t1, k) in keys:
            alphas[k] = ease(ramp(t, t0 + 0.6 * (t1 - t0), t1))
        top = max(j for j in range(len(names)) if alphas[j] > 0)
        start = max(j for j in range(top + 1) if alphas[j] >= 1.0)
        for j in range(start, top + 1):
            img, msk = ph[names[j]].render(cam)
            f.paste_bgr(img, alphas[j] if j > start else 1.0, msk if j > start else None)
        corner_tag(f.ctx, tag)
        for (t0, t1, ti, sub) in captions:
            if t0 <= t <= t1:
                a = min(ramp(t, t0, t0 + 0.6), 1 - ramp(t, t1 - 0.4, t1))
                caption(f.ctx, ti, sub, a)
        yield f


def ch_chain():
    return chain(['raw_CH', 'raw_CH_close', 'micro_specimen_body', 'micro_hole_pre_alesage'],
                 [(1.0, 3.2, 1), (3.2, 5.6, 2), (5.6, 8.2, 3)],
                 [(0.3, 3.0, 'Central-hole specimen (CHD48)', 'Waterjet-cut, as received'),
                  (8.4, 11.0, 'Waterjet cut', 'Rough, irregular hole edge')],
                 'PRE-TREATMENT · CHD48', 11.0)


def sh_chain():
    return chain(['raw_SH', 'raw_SH_close', 'micro_shear_global'],
                 [(1.0, 3.2, 1), (3.2, 5.8, 2)],
                 [(0.3, 3.0, 'Shear specimen (SH)', 'Gauge slots cut by wire EDM'),
                  (6.0, 8.0, 'Microscope', 'Shear gauge section')],
                 'PRE-TREATMENT · SH', 8.0)


def reaming(ss=12.0, dur=9.0, speed=2.0):
    vf = 'crop=2160:1215:0:1040,scale=1920:1080'
    for i, img in enumerate(video_frames(os.path.join(RUSH, 'IMG_2607.mov'), ss, dur, vf, speed)):
        t = i / FPS
        f = Frame()
        f.paste_bgr(img)
        corner_tag(f.ctx, 'PRE-TREATMENT · CHD48')
        caption(f.ctx, 'Reaming the hole', 'Removes the waterjet edge (×2 speed)', min(ramp(t, 0.2, 0.8), 1.0))
        yield f


def panel(img, w, h, centre=None, zoom=1.0):
    """Cover-crop img to w x h around centre (image px), with an extra zoom; centre (x, y, r): the radius r is
    shown at 0.3 h (same magnification for both panels of a hole comparison)."""
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih) * zoom
    if centre is not None and len(centre) == 3:
        s = max(s, 0.3 * h / centre[2] * zoom)
    cx, cy = centre[:2] if centre else (iw / 2, ih / 2)
    M = np.array([[s, 0, w / 2 - s * cx], [0, s, h / 2 - s * cy]])
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_AREA)


def compare(pairs, labels, tag, dur, rows=None, sub=None):
    """Side-by-side (or 2 x 2) comparison. Column headers on top (red = before / waterjet, blue = after), each
    column framed in its colour; slow push-in. pairs: rows of [(name, centre), (name, centre)]."""
    imgs = [[(cv2.imread(os.path.join(ASSETS, n + '.png')), c) for n, c in row] for row in pairs]
    nr = len(imgs)
    gut, top, bw = 24, 190, 6
    pw = (W - 3 * gut) // 2
    ph_ = (H - top - gut - gut * (nr - 1)) // nr
    cols = [RED, BLUE]
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        z = 1.0 + 0.05 * t / dur
        a = ease(ramp(t, 0, 0.5))
        corner_tag(f.ctx, tag)
        if sub:
            text(f.ctx, sub, W - 96, 104, 28, True, alpha=a, anchor='r')
        for k, lab in enumerate(labels):
            x0 = gut + k * (pw + gut)
            label(f.ctx, lab, x0 + pw / 2, top - 62, 30, alpha=a, fill=cols[k], anchor='c')
        for r, row in enumerate(imgs):
            for k, (im, cen) in enumerate(row):
                x0, y0 = gut + k * (pw + gut), top + r * (ph_ + gut)
                f.ctx.set_source_rgba(*rgb(cols[k], a))
                f.ctx.rectangle(x0 - bw, y0 - bw, pw + 2 * bw, ph_ + 2 * bw)
                f.ctx.fill()
                p = panel(im, pw, ph_, cen, z)
                f.surf.flush()
                f.a[y0:y0 + ph_, x0:x0 + pw, :3] = (p * a + 255 * (1 - a)).astype(np.uint8)
                f.surf.mark_dirty()
                if rows and k == 0:
                    label(f.ctx, rows[r], x0 + 16, y0 + 16, 20, alpha=a, fill='#000000')
        yield f


def hole_compare():
    import align as al
    pre = al.hole('micro_hole_pre_alesage')
    post = al.hole('micro_hole_post_alesage')
    return compare([[('micro_hole_pre_alesage', pre), ('micro_hole_post_alesage', post)]],
                   ['Waterjet cut', 'After reaming'], 'PRE-TREATMENT · CHD48', 4.5,
                   sub='Hole edge under the microscope, same magnification')


def shear_compare():
    return compare([[('micro_shear_cut_bad', None), ('micro_shear_cut_good', None)],
                    [('micro_shear_lat_cut_bad', None), ('micro_shear_lat_cut_good', None)]],
                   ['Waterjet cut', 'Wire EDM'], 'PRE-TREATMENT · SH', 5.5,
                   rows=['Cut edge, top view', 'Cut face, oblique'], sub='Shear slot edge under the microscope')
