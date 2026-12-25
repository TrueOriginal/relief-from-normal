# SPDX-License-Identifier: GPL-3.0-or-later
"""
Normal map -> bas-relief height, numpy only (Blender ships numpy but not scipy / OpenCV).
Same algorithm as nt_core.height_from_normal: Poisson integration with Neumann borders, every filter done
in the DCT domain (DCT-II = mirrored borders, so blurs and the solve need no padding).
Normals: float HxWx3, OpenGL (X right, Y up), rows top -> bottom.
"""
import numpy as np


def _dct(x, axis):
    """DCT-II along `axis` (= scipy.fft.dct type 2, norm=None) with one FFT (Makhoul)."""
    x = np.moveaxis(x, axis, -1)
    n = x.shape[-1]
    v = np.concatenate([x[..., ::2], x[..., 1::2][..., ::-1]], axis=-1)
    y = 2 * np.real(np.fft.fft(v, axis=-1) * np.exp(-1j * np.pi * np.arange(n) / (2 * n)))
    return np.moveaxis(y, -1, axis)


def _idct(y, axis):
    """Exact inverse of _dct."""
    y = np.moveaxis(y, axis, -1)
    n = y.shape[-1]
    y_rev = np.concatenate([np.zeros_like(y[..., :1]), y[..., :0:-1]], axis=-1)  # y[N-k], y[N] = 0
    v = np.real(np.fft.ifft((y - 1j * y_rev) * np.exp(1j * np.pi * np.arange(n) / (2 * n)) / 2, axis=-1))
    x = np.empty_like(v)
    half = (n + 1) // 2
    x[..., ::2] = v[..., :half]
    x[..., 1::2] = v[..., half:][..., ::-1]
    return np.moveaxis(x, -1, axis)


def dct2(x):
    return _dct(_dct(x, 0), 1)


def idct2(y):
    return _idct(_idct(y, 1), 0)


def decode(rgb, directx=False):
    n = rgb[..., :3].astype(np.float64) * 2 - 1
    if directx:
        n[..., 1] *= -1
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)


def _detrend(h):
    """Remove overall tilt and bowl/saddle (2nd-order polynomial) — even base height."""
    H, W = h.shape
    yy, xx = np.mgrid[0:H, 0:W]
    x, y = xx / W - 0.5, yy / H - 0.5
    terms = [np.ones_like(x), x, y, x * x, x * y, y * y]
    A = np.stack([t.ravel() for t in terms], 1)[::97]
    c, *_ = np.linalg.lstsq(A, h.ravel()[::97], rcond=None)
    return h - sum(ci * t for ci, t in zip(c, terms))


def resize_area(a, tw, th):
    """Area-average resize (exact fractional box filter via integral images) of HxW or HxWxC."""
    def axis(x, n_out, ax):
        n_in = x.shape[ax]
        if n_in == n_out:
            return x
        cs = np.cumsum(x, axis=ax, dtype=np.float64)
        cs = np.concatenate([np.zeros_like(np.take(cs, [0], axis=ax)), cs], axis=ax)
        pos = np.linspace(0, n_in, n_out + 1)
        i0 = np.minimum(np.floor(pos).astype(int), n_in - 1)
        frac = (pos - i0).reshape([-1 if d == ax else 1 for d in range(x.ndim)])
        at = np.take(cs, i0, axis=ax) * (1 - frac) + np.take(cs, i0 + 1, axis=ax) * frac
        return np.diff(at, axis=ax) / (n_in / n_out)
    return axis(axis(a, th, 0), tw, 1)


def freq2(H, W):
    """Squared angular frequency of every DCT coefficient (for Gaussian filters in the DCT domain)."""
    wy, wx = np.pi * np.arange(H) / H, np.pi * np.arange(W) / W
    return wy[:, None] ** 2 + wx[None, :] ** 2


def integrate(n, slope_limit=0.15, border_px=96):
    """Normals -> detrended height in px (Poisson, Neumann borders). The slow, cacheable stage."""
    H, W = n.shape[:2]
    nz = np.maximum(n[..., 2], slope_limit)
    p = -n[..., 0] / nz  # dh/dx, x right
    q = n[..., 1] / nz   # dh/drow: rows go down, Y is up
    if border_px > 0:
        ty = np.clip(np.minimum(np.arange(H), H - 1 - np.arange(H)) / border_px, 0, 1)
        tx = np.clip(np.minimum(np.arange(W), W - 1 - np.arange(W)) / border_px, 0, 1)
        t = np.minimum(ty[:, None], tx[None, :])
        t = t * t * (3 - 2 * t)
        p, q = p * t, q * t
    f = np.zeros((H, W))
    f[:, 0] += p[:, 0]
    f[:, 1:] += p[:, 1:] - p[:, :-1]
    f[0, :] += q[0, :]
    f[1:, :] += q[1:, :] - q[:-1, :]
    del p, q
    wy, wx = np.pi * np.arange(H) / H, np.pi * np.arange(W) / W
    denom = (2 * np.cos(wy) - 2)[:, None] + (2 * np.cos(wx) - 2)[None, :]
    denom[0, 0] = 1
    F = dct2(f) / denom
    F[0, 0] = 0
    return _detrend(idct2(F))


def finish(h_dct, w2, forms_px=200.0, forms_weight=0.35, fine_boost=2.0, fine_px=4.0, aa_px=0.0,
           clip_low=1.0, clip_high=99.9):
    """DCT of a raw height -> (height 0..1 float32, relief range in px). The fast stage, re-run per slider move.
    forms_px / forms_weight: forms bigger than forms_px kept at forms_weight (0 flat .. 1 untouched)
    fine_boost / fine_px:    extra gain for details smaller than ~fine_px
    aa_px:                   blur before sampling on a coarser mesh (anti-aliasing)"""
    gain = np.ones(w2.shape)
    if forms_px > 0 and forms_weight < 1:
        gain *= 1 - (1 - forms_weight) * np.exp(-0.5 * forms_px ** 2 * w2)
    if fine_boost > 0:
        gain *= 1 + fine_boost * (1 - np.exp(-0.5 * fine_px ** 2 * w2))
    if aa_px > 0:
        gain *= np.exp(-0.5 * aa_px ** 2 * w2)
    h = idct2(h_dct * gain)
    lo, hi = np.percentile(h[::2, ::2], [clip_low, clip_high])
    return np.clip((h - lo) / max(hi - lo, 1e-9), 0, 1).astype(np.float32), float(hi - lo)


def height_from_normal(n, slope_limit=0.15, forms_px=200.0, forms_weight=0.35, fine_boost=2.0, fine_px=4.0,
                       border_px=96, clip_low=1.0, clip_high=99.9, aa_px=0.0):
    """-> (height 0..1 float32 HxW, relief range in px). Same result as nt_core.height_from_normal."""
    h = integrate(n, slope_limit, border_px)
    return finish(dct2(h), freq2(*h.shape), forms_px, forms_weight, fine_boost, fine_px, aa_px, clip_low, clip_high)


def sample_grid(h, ny, nx):
    """Bilinear samples of h on an ny x nx grid spanning the whole picture (row 0 = top)."""
    H, W = h.shape
    ys, xs = np.linspace(0, H - 1, ny), np.linspace(0, W - 1, nx)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    y1, x1 = np.minimum(y0 + 1, H - 1), np.minimum(x0 + 1, W - 1)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    top = h[y0][:, x0] * (1 - fx) + h[y0][:, x1] * fx
    bot = h[y1][:, x0] * (1 - fx) + h[y1][:, x1] * fx
    return (top * (1 - fy) + bot * fy).astype(np.float32)
