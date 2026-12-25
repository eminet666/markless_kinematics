"""Indicateur de vibration au repos, pour comparer des analyses d'une même vidéo.

Vibration = écart efficace à la moyenne glissante, sur le quart le plus calme du clip.
"""
from pathlib import Path

import numpy as np

WINDOW = 9  # images (0,3 s à 30 i/s)


def _smooth(data):
    kernel = np.ones(WINDOW) / WINDOW
    return np.stack([np.convolve(column, kernel, "valid") for column in data.T], axis=1)


def _fill(data):
    """Comble les trous ; une colonne entièrement vide devient nulle."""
    data, index = data.copy(), np.arange(len(data))
    for column in data.T:
        valid = np.isfinite(column)
        column[:] = np.interp(index, index[valid], column[valid]) if valid.any() else 0
    return data


def calm_frames(data):
    """Masque du quart le plus calme, d'après la vitesse de la courbe lissée."""
    speed = np.abs(np.diff(_smooth(data), axis=0)).mean(axis=1)
    speed = np.append(speed, speed[-1])
    return speed <= np.percentile(speed, 25)


def jitter(data, calm, size=1):
    """Médiane des vibrations par point (size=3) ou par angle (size=1)."""
    residual = data[WINDOW // 2:-(WINDOW // 2)] - _smooth(data)
    values = [np.sqrt(np.mean(np.sum(residual[calm, i:i + size] ** 2, axis=1)))
              for i in range(0, data.shape[1], size)]
    return float(np.median(values))


def read_angles(mot):
    """Angles (degrés) d'un .mot, sans les translations ni les valeurs constantes."""
    lines = Path(mot).read_text(encoding="utf-8", errors="replace").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "endheader") + 1
    names = lines[start].split()
    data = np.array([line.split() for line in lines[start + 1:] if line.strip()], dtype=float)
    keep = [i for i, name in enumerate(names)
            if name != "time" and not name.endswith(("_tx", "_ty", "_tz")) and np.ptp(data[:, i]) > 1e-6]
    return np.unwrap(data[:, keep], axis=0, period=360)


def measure(rows, mot=None):
    """(vibration des points en mm, des angles en degrés) ; None si non mesurable.

    rows : coordonnées du .trc en mètres, une ligne par image (x, y, z par point).
    """
    if len(rows) < 3 * WINDOW:
        return None, None
    points = _fill(np.array(rows, dtype=float))
    calm = calm_frames(points)
    positions, angles = 1000 * jitter(points, calm, 3), None
    if mot and Path(mot).is_file():
        try:
            data = read_angles(mot)
            if len(data) == len(points) and data.shape[1]:
                angles = jitter(data, calm)
        except (ValueError, StopIteration, IndexError):
            pass
    return positions, angles
