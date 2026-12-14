# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
# -----------------------------------------------------------------------------
# Bildanpassung (Helligkeit, Kontrast, Sättigung, Farbton) mit reinem numpy.
# File: image_tune.py
# -----------------------------------------------------------------------------
import numpy as np


def rgb_to_hsv(rgb):
    """float array (..., 3) in 0..1 -> hsv in 0..1."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    maxc = rgb.max(axis=-1)
    delta = maxc - rgb.min(axis=-1)
    safe_max = np.where(maxc > 0, maxc, 1.0)
    safe_delta = np.where(delta > 0, delta, 1.0)
    rc, gc, bc = (maxc - r) / safe_delta, (maxc - g) / safe_delta, (maxc - b) / safe_delta
    hue = np.where(r == maxc, bc - gc, np.where(g == maxc, 2.0 + rc - bc, 4.0 + gc - rc))
    hue = np.where(delta > 0, (hue / 6.0) % 1.0, 0.0)
    return np.stack((hue, delta / safe_max, maxc), axis=-1)


def hsv_to_rgb(hsv):
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    sector = np.floor(h * 6.0)
    f = h * 6.0 - sector
    p, q, t = v * (1.0 - s), v * (1.0 - s * f), v * (1.0 - s * (1.0 - f))
    i = sector.astype(np.int64) % 6
    conditions = [i == n for n in range(6)]
    r = np.select(conditions, [v, q, p, p, t, v])
    g = np.select(conditions, [t, v, v, q, p, p])
    b = np.select(conditions, [p, p, t, v, v, q])
    return np.stack((r, g, b), axis=-1)


def adjust(rgb, brightness=0, contrast=0, saturation=0, hue=0):
    """uint8 array (..., 3) -> uint8 array.
    brightness / contrast / saturation: -100..100, hue: -180..180 degrees. All zero = unchanged."""
    if not (brightness or contrast or saturation or hue):
        return rgb
    data = rgb.astype(np.float32) / 255.0
    if hue or saturation:
        hsv = rgb_to_hsv(data)
        hsv[..., 0] = (hsv[..., 0] + hue / 360.0) % 1.0
        hsv[..., 1] = np.clip(hsv[..., 1] * (1.0 + saturation / 100.0), 0.0, 1.0)
        data = hsv_to_rgb(hsv)
    if contrast:
        data = (data - 0.5) * (1.0 + contrast / 100.0) + 0.5
    if brightness:
        data = data + brightness / 250.0
    return (np.clip(data, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
