"""Illustrative nesting (sampling + bottom-left sliding), recorded step by step for the animation.

Same principle as the constructive phase of Sparrow: many candidate positions are sampled for each specimen,
colliding ones are rejected, the best free one slides into place. The final cutting layouts of the project are
computed with Sparrow / PackingSolver (cutting-sheets/scripts/placement.py); this script only serves the video.
"""
import random

from shapely import affinity
from shapely.geometry import box
from shapely.strtree import STRtree


def posed(poly, rot, x, y):
    return affinity.translate(affinity.rotate(poly, rot, origin=(0, 0)), x, y)


class Placer:
    def __init__(self, W, H, margin=6.0, gap=3.0, obstacles=(), seed=3):
        self.W, self.H, self.gap = W, H, gap
        self.inner = box(margin, margin, W - margin, H - margin)
        self.obst = [o.buffer(gap / 2) for o in obstacles]
        self.placed = []          # collision shapes (buffered)
        self.rng = random.Random(seed)

    def free(self, shape):
        if not self.inner.contains(shape):
            return False
        cands = self.placed + self.obst
        if not cands:
            return True
        tree = STRtree(cands)
        return not any(cands[i].intersects(shape) for i in tree.query(shape))

    def slide(self, cpoly, rot, x, y):
        path = [(x, y)]
        for step in (16, 8, 4, 2, 1, 0.5):
            moved = True
            while moved:
                moved = False
                for dx, dy in ((0, -step), (-step, 0)):
                    if self.free(posed(cpoly, rot, x + dx, y + dy)):
                        x, y = x + dx, y + dy
                        moved = True
                        path.append((x, y))
                        break
        return x, y, path

    def place(self, poly, n_samples=60, rots=(0, 90, 180, 270)):
        """Returns dict(tries=[(rot, x, y, ok)], path=[(x, y)], rot, x, y) or None."""
        cpoly = poly.simplify(0.3).buffer(self.gap / 2, join_style=2)
        tries, best = [], None
        for k in range(n_samples * 4):
            rot = self.rng.choice(rots)
            r = posed(cpoly, rot, 0, 0).bounds
            x = self.rng.uniform(-r[0], self.W - r[2])
            y = self.rng.uniform(-r[1], self.H - r[3])
            ok = self.free(posed(cpoly, rot, x, y))
            tries.append((rot, x, y, ok))
            if ok:
                fx, fy, path = self.slide(cpoly, rot, x, y)
                b = posed(cpoly, rot, fx, fy).bounds
                score = b[3] + 0.25 * b[2]                  # lowest top edge, then leftmost
                if best is None or score < best[0]:
                    best = (score, rot, fx, fy, path, len(tries) - 1)
            if k + 1 >= n_samples and best is not None:
                break
        if best is None:
            return None
        _, rot, fx, fy, path, kbest = best
        self.placed.append(posed(cpoly, rot, fx, fy))
        return dict(tries=tries, kbest=kbest, path=path, rot=rot, x=fx, y=fy)


# ---------------------------------------------------------------- raster version (dense, used for the video)
import numpy as np                                # noqa: E402
from scipy.signal import fftconvolve              # noqa: E402
from PIL import Image, ImageDraw                  # noqa: E402


def _mask(poly, res, pad=0):
    """Binary mask of a polygon (pixels of res mm), origin at the polygon's min bounds - pad."""
    x0, y0, x1, y1 = poly.bounds
    w, h = int(np.ceil((x1 - x0) / res)) + 2 * pad + 1, int(np.ceil((y1 - y0) / res)) + 2 * pad + 1
    im = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(im)
    tr = lambda r: [((x - x0) / res + pad, (y - y0) / res + pad) for x, y in r.coords]  # noqa: E731
    d.polygon(tr(poly.exterior), fill=1)
    for r in poly.interiors:
        d.polygon(tr(r), fill=0)
    return np.array(im, dtype=np.float32), x0 - pad * res, y0 - pad * res


class RasterPlacer:
    """Bottom-left placement on an occupancy grid: all positions of a piece are tested at once (FFT)."""

    def __init__(self, W, H, margin=6.0, gap=3.0, obstacles=(), res=1.0, seed=3):
        self.W, self.H, self.res, self.gap = W, H, res, gap
        self.nx, self.ny = int(W / res), int(H / res)
        self.occ = np.zeros((self.ny, self.nx), np.float32)        # row = y
        m = int(round(margin / res))
        self.occ[:m, :] = self.occ[-m:, :] = 1
        self.occ[:, :m] = self.occ[:, -m:] = 1
        for o in obstacles:
            self._paint(o.buffer(gap / 2))
        self.rng = random.Random(seed)

    def _paint(self, poly):
        msk, ox, oy = _mask(poly, self.res)
        i0, j0 = int(round(oy / self.res)), int(round(ox / self.res))
        h, w = msk.shape
        a0, b0 = max(i0, 0), max(j0, 0)
        a1, b1 = min(i0 + h, self.ny), min(j0 + w, self.nx)
        if a1 > a0 and b1 > b0:
            self.occ[a0:a1, b0:b1] = np.maximum(self.occ[a0:a1, b0:b1], msk[a0 - i0:a1 - i0, b0 - j0:b1 - j0])

    def place(self, poly, rots=(0, 90, 180, 270), n_tries=24):
        best = None
        cand = {}
        self.evaluated = 0
        for rot in rots:
            p = affinity.rotate(poly, rot, origin=(0, 0)).buffer(self.gap / 2, join_style=2)
            msk, ox, oy = _mask(p, self.res)
            h, w = msk.shape
            if h >= self.ny or w >= self.nx:
                continue
            hit = fftconvolve(self.occ, msk[::-1, ::-1], mode='valid')     # hit[i, j]: mask at row i, col j
            free = hit < 0.5
            self.evaluated += free.size
            cand[rot] = (free, ox, oy, h, w)
            if not free.any():
                continue
            ii, jj = np.nonzero(free)
            score = (ii + h) + 0.25 * (jj + w)                           # top edge, then right edge (bottom-left)
            k = int(np.argmin(score))
            if best is None or score[k] < best[0]:
                best = (score[k], rot, ii[k], jj[k], ox, oy)
        if best is None:
            return None
        _, rot, i, j, ox, oy = best
        x, y = j * self.res - ox, i * self.res - oy                     # translation of the rotated piece
        # random tries for the animation (looked up in the same maps)
        tries = []
        rl = [r for r in cand]
        for _ in range(n_tries):
            r = self.rng.choice(rl)
            free, ox2, oy2, h, w = cand[r]
            fi, fj = self.rng.randrange(free.shape[0]), self.rng.randrange(free.shape[1])
            tries.append((r, fj * self.res - ox2, fi * self.res - oy2, bool(free[fi, fj])))
        oks = [t for t in tries if t[3] and t[0] == rot]
        start = oks[-1][1:3] if oks else (x, min(y + 60, self.H))
        tries.append((rot, x, y, True))
        self._paint(posed(poly, rot, x, y).buffer(self.gap / 2, join_style=2))
        return dict(tries=tries, kbest=len(tries) - 1, path=[start, (x, y)], rot=rot, x=x, y=y, evaluated=self.evaluated)
