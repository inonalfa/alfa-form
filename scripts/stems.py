"""Measure vertical stem widths of an outline by horizontal scanlines."""
import statistics

import pathops
from fontTools.pens.basePen import BasePen


class _Flatten(BasePen):
    def __init__(self):
        super().__init__(None)
        self.contours = []

    def _moveTo(self, p):
        self.c = [p]

    def _lineTo(self, p):
        self.c.append(p)

    def _curveToOne(self, a, b, c):
        p0 = self.c[-1]
        for i in range(1, 17):
            t = i / 16
            m = 1 - t
            self.c.append((m**3*p0[0] + 3*m*m*t*a[0] + 3*m*t*t*b[0] + t**3*c[0],
                           m**3*p0[1] + 3*m*m*t*a[1] + 3*m*t*t*b[1] + t**3*c[1]))

    def _qCurveToOne(self, a, b):
        p0 = self.c[-1]
        for i in range(1, 17):
            t = i / 16
            m = 1 - t
            self.c.append((m*m*p0[0] + 2*m*t*a[0] + t*t*b[0], m*m*p0[1] + 2*m*t*a[1] + t*t*b[1]))

    def _closePath(self):
        self.contours.append(self.c)

    _endPath = _closePath


def scan(draw, ys):
    """Ink run widths along each horizontal line y; draw(pen) supplies outlines."""
    path = pathops.Path()
    draw(path.getPen())
    path.simplify(fix_winding=True)
    flat = _Flatten()
    path.draw(flat)
    widths = []
    for y in ys:
        xs = []
        for c in flat.contours:
            for i in range(len(c)):
                (x1, y1), (x2, y2) = c[i - 1], c[i]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        widths += [xs[i + 1] - xs[i] for i in range(0, len(xs) - 1, 2)]
    return widths


def stem(draw, ys, lo=20, hi=400):
    """Median run width, ignoring horizontals and very thin features."""
    runs = [w for w in scan(draw, ys) if lo <= w <= hi]
    return statistics.median(runs) if runs else None


def thinnest(draw, ys, lo=20, hi=400):
    """Median over scanlines of the thinnest run: the vertical stem.

    Diagonals and bars cut horizontally are wider than the stem, so the
    minimum per line ignores them in letters such as K, N, k and t.
    """
    values = []
    for y in ys:
        runs = [w for w in scan(draw, [y]) if lo <= w <= hi]
        if runs:
            values.append(min(runs))
    return statistics.median(values) if values else None
