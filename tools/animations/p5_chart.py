"""Chart helpers for the phase 5 and project animations (not an animation itself).

Keeps line charts inside GIFs consistent: a plot box, data-to-pixel mapping,
grid lines with labels, polylines, dots and shaded bands. Built on anim.py.
"""

from __future__ import annotations

from anim import *


class Axes:
    def __init__(self, box_px, xlim, ylim):
        self.x0, self.y0, self.x1, self.y1 = box_px
        self.xmin, self.xmax = xlim
        self.ymin, self.ymax = ylim

    def px(self, x, y):
        tx = (x - self.xmin) / (self.xmax - self.xmin)
        ty = (y - self.ymin) / (self.ymax - self.ymin)
        return (self.x0 + tx * (self.x1 - self.x0), self.y1 - ty * (self.y1 - self.y0))

    def clip_y(self, y):
        return max(self.ymin, min(self.ymax, y))

    def frame(self, d, xticks=(), yticks=(), xfmt=str, yfmt=str, xlabel=None, ylabel=None):
        d.rectangle((self.x0, self.y0, self.x1, self.y1), fill=PANEL, outline=LINE, width=2)
        for y in yticks:
            _, py = self.px(self.xmin, y)
            d.line((self.x0, py, self.x1, py), fill=GREY_SOFT, width=1)
            text(d, (self.x0 - 8, py), yfmt(y), 16, MUTED, anchor="rm")
        for x in xticks:
            px, _ = self.px(x, self.ymin)
            d.line((px, self.y1, px, self.y1 + 6), fill=LINE, width=2)
            text(d, (px, self.y1 + 10), xfmt(x), 16, MUTED, anchor="ma")
        if xlabel:
            text(d, (self.x1, self.y1 + 34), xlabel, 16, MUTED, anchor="ra")
        if ylabel:
            text(d, (self.x0, self.y0 - 10), ylabel, 16, MUTED, anchor="ld")

    def line(self, d, xs, ys, color=BLUE, width=3, clip=True):
        pts = [self.px(x, self.clip_y(y) if clip else y) for x, y in zip(xs, ys) if y == y]
        if len(pts) >= 2:
            d.line(pts, fill=color, width=width, joint="curve")

    def dashed(self, d, xs, ys, color=MUTED, width=2, dash=10):
        pts = [self.px(x, self.clip_y(y)) for x, y in zip(xs, ys)]
        for (a, b) in zip(pts, pts[1:]):
            n = max(1, int(math.dist(a, b) // dash))
            for i in range(0, n, 2):
                d.line([lerp_pt(a, b, i / n), lerp_pt(a, b, min(1, (i + 1) / n))], fill=color, width=width)

    def hline(self, d, y, color=RED, width=2, dashed=True, label=None, label_side="r"):
        a, b = self.px(self.xmin, y), self.px(self.xmax, y)
        if dashed:
            self.dashed(d, [self.xmin, self.xmax], [y, y], color, width)
        else:
            d.line([a, b], fill=color, width=width)
        if label:
            if label_side == "r":
                text(d, (b[0] - 6, b[1] - 6), label, 16, color, bold=True, anchor="rd")
            else:
                text(d, (a[0] + 6, a[1] - 6), label, 16, color, bold=True, anchor="ld")

    def band(self, d, xs, lo, hi, fill=BLUE_SOFT):
        top = [self.px(x, self.clip_y(y)) for x, y in zip(xs, hi) if y == y]
        bot = [self.px(x, self.clip_y(y)) for x, y in zip(xs, lo) if y == y]
        if len(top) >= 2:
            d.polygon(top + bot[::-1], fill=fill)

    def dot(self, d, x, y, r=4, fill=BLUE, outline=None):
        px, py = self.px(x, self.clip_y(y))
        d.ellipse((px - r, py - r, px + r, py + r), fill=fill, outline=outline, width=2)

    def vline(self, d, x, color=MUTED, width=2):
        px, _ = self.px(x, self.ymin)
        d.line((px, self.y0, px, self.y1), fill=color, width=width)


def legend(d, x, y, items, size=16):
    """items: list of (colour, label, kind) where kind is 'line', 'dot' or 'band'."""
    for color, label, kind in items:
        if kind == "line":
            d.line((x, y, x + 26, y), fill=color, width=4)
        elif kind == "dash":
            d.line((x, y, x + 9, y), fill=color, width=3)
            d.line((x + 17, y, x + 26, y), fill=color, width=3)
        elif kind == "band":
            d.rectangle((x, y - 8, x + 26, y + 8), fill=color)
        else:
            d.ellipse((x + 7, y - 6, x + 19, y + 6), fill=color)
        text(d, (x + 34, y), label, size, INK, anchor="lm")
        x += 34 + d.textlength(label, font=font(size)) + 26
