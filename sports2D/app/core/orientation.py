"""Expérimental : profondeur des points estimée à partir de l'orientation, image par image.

Repère du .trc : X vers la droite de l'image, Z vers la caméra. Sports2D suppose tout le monde
de face. Une rotation réduit la largeur apparente des épaules et des hanches :
    XD - XG = -largeur · cos(angle)        ZD - ZG = largeur · sin(angle)
Le signe du sinus (profil gauche ou droit) vient du nez et des pieds.
"""
import numpy as np

UPPER = ("Neck", "Head", "Nose", "Shoulder", "Elbow", "Wrist")
WINDOW = 9  # lissage de l'angle, en images


def _smooth(values):
    padded = np.pad(values, WINDOW // 2, mode="edge")
    return np.convolve(padded, np.ones(WINDOW) / WINDOW, "valid")


def yaw(right_x, left_x, forward_x):
    """(cos, sin, largeur) de l'orientation ; 0 = de face."""
    spread = right_x - left_x
    width = np.percentile(np.abs(spread), 90)
    cos = np.clip(-spread / width, -1, 1)
    sin = np.sqrt(1 - cos ** 2) * np.tanh(forward_x / 0.03)  # signe adouci autour de zéro
    cos, sin = _smooth(cos), _smooth(sin)
    norm = np.maximum(np.hypot(cos, sin), 1e-6)
    return cos / norm, sin / norm, width


def apply(names, points):
    """points : (images, points, 3). Retourne une copie avec Z recalculé."""
    if np.ptp(points[:, :, 2], axis=0).max() > 1e-4:
        raise ValueError("ces points ont déjà une profondeur variable : orientation déjà appliquée ?")
    at = {name: i for i, name in enumerate(names)}
    x = lambda name: points[:, at[name], 0]
    forward = x("Nose") - x("Neck")
    for side in "RL":
        forward = forward + (x(f"{side}BigToe") - x(f"{side}Heel")) / 2
    upper = yaw(x("RShoulder"), x("LShoulder"), forward)
    lower = yaw(x("RHip"), x("LHip"), forward)
    found = points.copy()
    for name, i in at.items():
        cos, sin, width = upper if name.endswith(UPPER) else lower
        side = 1 if name.startswith("R") else -1 if name.startswith("L") else 0
        found[:, i, 2] = points[:, i, 2] * cos + side * sin * width / 2
    return found
