"""Two-word operations on the normal-range binary64 arrays of this fixed case."""

from dataclasses import dataclass

import numpy as np


def two_sum(a, b):
    s = a + b
    z = s - a
    return s, (a - (s - z)) + (b - z)


def split(a):
    t = 134217729.0 * a  # Dekker split for the 53-bit binary64 significand
    hi = t - (t - a)
    return hi, a - hi


@dataclass
class Words:
    hi: np.ndarray
    lo: np.ndarray

    @classmethod
    def of(cls, a):
        hi = np.asarray(a, dtype=np.float64)
        return cls(hi, np.zeros_like(hi))

    def __getitem__(self, index):
        return Words(self.hi[index], self.lo[index])

    def __setitem__(self, index, value):
        self.hi[index], self.lo[index] = value.hi, value.lo

    def reshape(self, *shape):
        return Words(self.hi.reshape(*shape), self.lo.reshape(*shape))

    def __neg__(self):
        return Words(-self.hi, -self.lo)

    def __add__(self, other):
        s, e = two_sum(self.hi, other.hi)
        t, f = two_sum(self.lo, other.lo)
        high, low = two_sum(s, e + t)
        return Words(*two_sum(high, low + f))

    def __sub__(self, other):
        return self + (-other)

    def __mul__(self, other):
        a, b = self.hi, other.hi
        p = a * b
        ah, al = split(a)
        bh, bl = split(b)
        err = ((ah * bh - p) + ah * bl + al * bh) + al * bl
        err += a * other.lo + self.lo * b
        return Words(*two_sum(p, err + self.lo * other.lo))

    def __truediv__(self, other):
        q = Words.of(self.hi / other.hi)
        residual = self - other * q
        return q + Words.of(residual.hi / other.hi)

    def sum_last(self):
        # Pairwise tree with an unpaired leaf carried forward on odd levels.
        w = self
        while w.hi.shape[-1] > 1:
            n = w.hi.shape[-1] // 2
            pairs = w[..., :n] + w[..., n : 2 * n]
            if 2 * n < w.hi.shape[-1]:
                pairs = Words(
                    np.concatenate((pairs.hi, w.hi[..., -1:]), axis=-1),
                    np.concatenate((pairs.lo, w.lo[..., -1:]), axis=-1),
                )
            w = pairs
        return w[..., 0]


def stack(items, axis=0):
    return Words(np.stack([v.hi for v in items], axis), np.stack([v.lo for v in items], axis))


def cross(a, b):
    return stack([a[..., i] * b[..., j] - a[..., j] * b[..., i] for i, j in ((1, 2), (2, 0), (0, 1))], -1)


def matvec(a, x):
    return (a * x).sum_last()
