"""Géométrie de l'écartement des bras : rotation d'épaule qui ramène avant-bras et main DEVANT le torse.

Une seule caméra ne mesure pas la profondeur : un bras qui croise le buste est supposé passer devant.
"""
import numpy as np

LEVELS = {"Non": None, "Léger": 0.0, "Moyen": 0.02, "Fort": 0.04}  # marge ajoutée autour du torse (m)
MAX_ANGLE = np.radians(75)
THICKNESS = 0.035  # rayon d'un avant-bras (m)
WINDOW = 3  # images de part et d'autre, pour éviter les à-coups


def _rotation(vector):
    angle = np.linalg.norm(vector)
    if angle < 1e-9:
        return np.eye(3)
    x, y, z = vector / angle
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k


def _vector(a, b):
    """Rotation (axe × angle) qui amène la direction a sur la direction b."""
    axis = np.cross(a, b)
    norm = np.linalg.norm(axis)
    if norm < 1e-9:
        return np.zeros(3)
    return axis / norm * np.arctan2(norm, a @ b)


def correction(shoulder, elbow, hand, pelvis, left, right, margin):
    """Rotation (axe × angle, repère du monde) à appliquer à l'épaule ; zéro si le bras est dégagé.

    Le torse est un cylindre à section ovale entre le bassin et les épaules.
    """
    up = (left + right) / 2 - pelvis
    length = np.linalg.norm(up)
    up = up / length
    side = right - left
    width = np.linalg.norm(side)
    side = side - up * (side @ up)
    side /= np.linalg.norm(side)
    front = np.cross(up, side)
    half_side = 0.48 * width + THICKNESS + margin
    half_front = 0.36 * width + THICKNESS + margin
    total = np.eye(3)
    for _ in range(4):
        worst, fix = 0.0, None
        tip = hand + 0.4 * (hand - elbow)  # doigts
        for part in (0.35, 0.65, 1.0, 1.4):
            point = elbow + part * (hand - elbow) if part <= 1 else tip
            moved = shoulder + total @ (point - shoulder)
            rel = moved - pelvis
            if not -0.15 * length < rel @ up < 0.95 * length:  # hanches comprises, pas la tête
                continue
            x, y = rel @ side, rel @ front
            if abs(x) >= half_side:
                continue
            # surface avant du torse à cet endroit : la position vue par la caméra est conservée
            surface = half_front * np.sqrt(1 - (x / half_side) ** 2)
            if y >= surface - 1e-4:
                continue
            push = (surface - y) * front
            if np.linalg.norm(push) > worst:
                worst, fix = np.linalg.norm(push), _vector(moved - shoulder, moved + push - shoulder)
        if fix is None:
            break
        total = _rotation(fix) @ total
    angle = np.arccos(np.clip((np.trace(total) - 1) / 2, -1, 1))
    if angle < 1e-6:
        return np.zeros(3)
    axis = np.array([total[2, 1] - total[1, 2], total[0, 2] - total[2, 0], total[1, 0] - total[0, 1]])
    return axis / np.linalg.norm(axis) * min(angle, MAX_ANGLE)


def smooth(vectors):
    """Garde les plus fortes corrections voisines, puis moyenne : entrée et sortie progressives."""
    vectors = np.asarray(vectors, dtype=float)
    n = len(vectors)
    norms = np.linalg.norm(vectors, axis=1)
    wide = np.array([vectors[max(0, i - WINDOW) + np.argmax(norms[max(0, i - WINDOW):i + WINDOW + 1])]
                     for i in range(n)])
    return np.array([wide[max(0, i - WINDOW):i + WINDOW + 1].mean(axis=0) for i in range(n)])


matrix = _rotation
