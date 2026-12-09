"""Small rendering engine for the lab videos: frames as numpy arrays, vector drawing with cairo, photo cameras with
aligned zoom chains, streamed to ffmpeg (1920x1080, 25 fps, ETH corporate design)."""
import math
import os
import subprocess
import sys

import cairo
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'lib'))
import eth_style as es  # noqa: E402

W, H, FPS = es.W, es.H, es.FPS
BLUE, GREY, RED = es.ETH['blue'], es.ETH['grey'], es.ETH['red']


def rgb(h, a=1.0):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


# ------------------------------------------------------------------ timing helpers
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(t):                    # smooth in-out
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_io(t):                 # stronger in-out (quintic)
    t = clamp(t)
    return t * t * t * (t * (6 * t - 15) + 10)


def ramp(t, t0, t1):
    return clamp((t - t0) / max(1e-9, t1 - t0))


# ------------------------------------------------------------------ frames
class Frame:
    """BGRA uint8 buffer shared with a cairo surface."""

    def __init__(self, bg=(255, 255, 255)):
        self.a = np.empty((H, W, 4), np.uint8)
        self.a[..., 0], self.a[..., 1], self.a[..., 2], self.a[..., 3] = bg[2], bg[1], bg[0], 255
        self.surf = cairo.ImageSurface.create_for_data(memoryview(self.a), cairo.FORMAT_ARGB32, W, H, W * 4)
        self.ctx = cairo.Context(self.surf)

    @property
    def bgr(self):
        return self.a[..., :3]

    def paste_bgr(self, img, alpha=1.0, mask=None):
        """Composite a full-frame BGR image (and optional float mask HxW) onto the frame."""
        self.surf.flush()
        if mask is None and alpha >= 1.0:
            self.a[..., :3] = img
        else:
            m = alpha if mask is None else (mask * alpha)[..., None]
            self.a[..., :3] = (img.astype(np.float32) * m + self.a[..., :3].astype(np.float32) * (1 - m)).astype(np.uint8)
        self.surf.mark_dirty()

    def rgb24(self):
        self.surf.flush()
        return np.ascontiguousarray(self.a[..., 2::-1])


class Writer:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s',
                                   '%dx%d' % (W, H), '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium',
                                   '-crf', '16', '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
        self.n = 0
        self.last = None

    def write(self, frame):
        buf = frame.rgb24() if isinstance(frame, Frame) else frame
        self.p.stdin.write(buf.tobytes())
        self.last = buf
        self.n += 1

    def close(self):
        self.p.stdin.close()
        self.p.wait()
        return self.n


# ------------------------------------------------------------------ text and labels (ETH CD: Arial / Liberation Sans)
def font(ctx, size, bold=False):
    ctx.select_font_face('Liberation Sans', cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def text(ctx, s, x, y, size, bold=False, color='#000000', alpha=1.0, anchor='l'):
    font(ctx, size, bold)
    e = ctx.text_extents(s)
    if anchor == 'c':
        x -= e.x_advance / 2
    elif anchor == 'r':
        x -= e.x_advance
    ctx.set_source_rgba(*rgb(color, alpha))
    ctx.move_to(x, y)
    ctx.show_text(s)
    return e.x_advance


def label(ctx, s, x, y, size=26, alpha=1.0, fill=BLUE, color='#FFFFFF', anchor='l'):
    """ETH label: white bold text on a colour box; (x, y) = top-left corner (anchor 'c': top-centre)."""
    font(ctx, size, True)
    e = ctx.text_extents(s)
    w, h = e.x_advance + 0.7 * size * 2, size * 1.85
    if anchor == 'c':
        x -= w / 2
    elif anchor == 'r':
        x -= w
    ctx.set_source_rgba(*rgb(fill, alpha))
    ctx.rectangle(x, y, w, h)
    ctx.fill()
    ctx.set_source_rgba(*rgb(color, alpha))
    ctx.move_to(x + 0.7 * size, y + h / 2 + 0.36 * size)
    ctx.show_text(s)
    return w, h


def caption(ctx, title, sub=None, t=1.0, x=96, y=None):
    """Lower third: blue title box (+ white sub box), slides in with t in [0, 1]."""
    a = ease_out(t)
    y = H - 96 - (150 if sub else 92) if y is None else y
    dx = -40 * (1 - a)
    w, h = label(ctx, title, x + dx, y, 38, alpha=a)
    if sub:
        font(ctx, 26)
        e = ctx.text_extents(sub)
        ctx.set_source_rgba(1, 1, 1, 0.94 * a)
        ctx.rectangle(x + dx, y + h, e.x_advance + 52, 50)
        ctx.fill()
        text(ctx, sub, x + dx + 26, y + h + 34, 26, alpha=a)


def corner_tag(ctx, s, alpha=1.0):
    """Small section tag, top-left (identifies the sequence on every shot)."""
    label(ctx, s, 96, 72, 22, alpha=alpha)


def logo(frame, img, x, y, h, alpha=1.0):
    """Paste the ETH logo (black on white, from the official file) at (x, y) with height h, multiply blend."""
    s = h / img.shape[0]
    lg = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    frame.surf.flush()
    hh, ww = lg.shape[:2]
    reg = frame.a[y:y + hh, x:x + ww, :3].astype(np.float32)
    out = reg * (1 - alpha + alpha * lg[..., :3])
    frame.a[y:y + hh, x:x + ww, :3] = out.astype(np.uint8)
    frame.surf.mark_dirty()


# ------------------------------------------------------------------ photo camera with zoom chains
class Photo:
    def __init__(self, path, world=None):
        img = cv2.imread(path, cv2.IMREAD_COLOR)
        self.levels = [img]                               # mip pyramid
        while max(self.levels[-1].shape[:2]) > 1200:
            self.levels.append(cv2.pyrDown(self.levels[-1]))
        self.h, self.w = img.shape[:2]
        self.T = np.eye(3) if world is None else world    # image px -> world (3x3)

    def render(self, cam):
        """cam: 3x3 world -> screen. Returns the warped BGR image and its coverage mask."""
        M = cam @ self.T
        s = math.sqrt(abs(np.linalg.det(M[:2, :2])))     # screen px per image px
        k = 0
        while k + 1 < len(self.levels) and s < 0.5 ** (k + 1) * 1.0:
            k += 1
        f = 2 ** k
        Mk = M @ np.diag([f, f, 1.0])
        img = self.levels[k]
        out = cv2.warpAffine(img, Mk[:2], (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        msk = cv2.warpAffine(np.full(img.shape[:2], 255, np.uint8), Mk[:2], (W, H), flags=cv2.INTER_LINEAR)
        return out, msk.astype(np.float32) / 255

    def fit_view(self, cover=True, margin=1.0):
        """Camera (centre in world, zoom, rotation) that shows the whole image upright (cover: fill the frame)."""
        c = self.T @ np.array([self.w / 2, self.h / 2, 1.0])
        sc = math.sqrt(abs(np.linalg.det(self.T[:2, :2])))
        z = (max if cover else min)(W / self.w, H / self.h) / sc * margin
        rot = -math.degrees(math.atan2(self.T[1, 0], self.T[0, 0]))
        return np.array([c[0], c[1]]), z, rot


def cam_matrix(c, z, rot=0.0):
    a = math.radians(rot)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) * z
    M = np.eye(3)
    M[:2, :2] = R
    M[:2, 2] = np.array([W / 2, H / 2]) - R @ c
    return M


def zoom_path(ca, za, cb, zb, t):
    """Camera at t in [0, 1] going from (ca, za) to (cb, zb) with a fixed screen point (a true zoom), log-scale."""
    z = za * (zb / za) ** t
    r = za / zb
    if abs(1 - r) < 1e-6:
        return ca + (cb - ca) * t, z
    p = (cb - ca * r) / (1 - r)                          # world point that stays still on screen
    c = p + (ca - p) * (za / z)
    return c, z


def chain_world(names, align, assets):
    """World transforms of a zoom chain: first image = world; each next one through align[name] = [parent, 2x3]."""
    photos = {}
    for n in names:
        if n in align and align[n][0] in photos:
            M = np.vstack([np.array(align[n][1]), [0, 0, 1]])
            T = photos[align[n][0]].T @ M
        else:
            T = np.eye(3)
        g = os.path.join(assets, n + '_g.png')               # colour-graded version when it exists
        photos[n] = Photo(g if os.path.exists(g) else os.path.join(assets, n + '.png'), T)
    return photos
