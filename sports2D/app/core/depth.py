"""Profondeur d'un .bag alignée sur la couleur, et mesure à un point de l'image (NumPy + OpenCV)."""
import cv2
import numpy as np


def camera(profile):
    """(matrice, distorsion au format OpenCV) d'après la calibration enregistrée par bag.py."""
    fx, fy, cx, cy = profile["intrinsic"]
    k1, k2, k3, k4, k5, k6, p1, p2 = profile["distortion"]  # ordre Orbbec
    return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]]), np.array([k1, k2, p1, p2, k3, k4, k5, k6])


def rays(profile):
    """Direction de chaque pixel de profondeur (à calculer une seule fois)."""
    matrix, distortion = camera(profile)
    u, v = np.meshgrid(np.arange(profile["width"], dtype=float), np.arange(profile["height"], dtype=float))
    pixels = np.stack([u.ravel(), v.ravel()], 1)[:, None]
    return cv2.undistortPoints(pixels, matrix, distortion)[:, 0]


def align(depth, directions, calib, scale=0.5):
    """Image de profondeur (mm) vue par la caméra couleur, à l'échelle donnée ; inf = pas de mesure."""
    color = calib["color"]
    matrix, distortion = camera(color)
    height, width = int(color["height"] * scale), int(color["width"] * scale)
    out = np.full((height, width), np.inf)
    z = depth.ravel().astype(float)
    valid = z > 0
    if not valid.any():
        return out
    rotation = np.array(calib["depth_to_color"]["rotation"]).reshape(3, 3)
    points = np.c_[directions[valid] * z[valid, None], z[valid]] @ rotation.T + calib["depth_to_color"]["translation"]
    pixels = cv2.projectPoints(points, np.zeros(3), np.zeros(3), matrix, distortion)[0][:, 0]
    u, v = np.floor(pixels * scale).astype(int).T
    inside = (u >= 0) & (u < width - 1) & (v >= 0) & (v < height - 1)
    for du in (0, 1):  # bouche les trous dus au changement de résolution ; le plus proche gagne
        for dv in (0, 1):
            np.minimum.at(out, (v[inside] + dv, u[inside] + du), points[inside, 2])
    return out


def sample(aligned, u, v, radius=4):
    """Profondeur (mm) au point (u, v) de l'image alignée : surface la plus proche autour ; NaN sinon."""
    window = aligned[max(0, v - radius):v + radius + 1, max(0, u - radius):u + radius + 1]
    values = window[np.isfinite(window)]
    if len(values) < 8:
        return np.nan
    near = np.percentile(values, 10)
    return float(np.median(values[values < near + 120]))  # écarte le fond visible à côté du membre


# Demi-épaisseur entre la surface mesurée et le centre de l'articulation (m)
RADIUS = {"RShoulder": 0.07, "LShoulder": 0.07, "RElbow": 0.04, "LElbow": 0.04, "RWrist": 0.03, "LWrist": 0.03}
CHAINS = (("RShoulder", "RElbow", "RWrist"), ("LShoulder", "LElbow", "LWrist"))


def measure(frames, calib, pixels):
    """Distance (m) de chaque articulation à la caméra. pixels : {nom: (images, 2)} ; NaN = pas de mesure.

    frames(i) retourne l'image de profondeur de la i-ème ligne du .trc.
    """
    directions = rays(calib["depth"])
    count = len(next(iter(pixels.values())))
    found = {name: np.full(count, np.nan) for name in pixels}
    for i in range(count):
        aligned = align(frames(i), directions, calib)
        for name, points in pixels.items():
            if np.isfinite(points[i]).all():
                u, v = (points[i] * 0.5).astype(int)  # alignement à l'échelle 1/2
                found[name][i] = sample(aligned, u, v) / 1000 + RADIUS[name]
    return found


def _median(values, window=2):
    return np.array([np.median(values[max(0, i - window):i + window + 1]) for i in range(len(values))])


def apply(points, distances):
    """Remplace la profondeur estimée par la mesure quand elle est vraisemblable.

    points : {nom: (images, 3)} en mètres, Z vers la caméra. Retourne ({nom: Z}, part des mesures retenues).
    Une mesure est rejetée si le membre devient trop long (fond vu à côté) ou trop court (objet devant).
    """
    def length(a, b):  # longueur du membre : presque sa plus grande longueur vue à plat
        return np.nanpercentile(np.linalg.norm(points[a][:, :2] - points[b][:, :2], axis=1), 90)

    z = {name: points[name][:, 2].copy() for name in RADIUS}
    kept, total = 0, 0
    right, left = "RShoulder", "LShoulder"
    width = length(right, left)
    anchor = (z[right] + z[left]) / 2
    flat = np.linalg.norm(points[right][:, :2] - points[left][:, :2], axis=1)
    gap = distances[left] - distances[right]  # > 0 : épaule droite plus proche
    full = np.hypot(flat, gap)
    good = np.isfinite(gap) & (full > 0.6 * width) & (full < 1.3 * width)
    z[right] = np.where(good, anchor + gap / 2, z[right])
    z[left] = np.where(good, anchor - gap / 2, z[left])
    kept, total = kept + 2 * good.sum(), total + 2 * len(good)
    for chain in CHAINS:
        for parent, child in zip(chain, chain[1:]):
            size = length(parent, child)
            flat = np.linalg.norm(points[parent][:, :2] - points[child][:, :2], axis=1)
            step = distances[parent] - distances[child]  # > 0 : devant son parent
            full = np.hypot(flat, step)
            good = np.isfinite(step) & (full > 0.7 * size) & (full < 1.3 * size)
            estimate = points[child][:, 2] - points[parent][:, 2]
            z[child] = z[parent] + np.where(good, step, estimate)
            kept, total = kept + good.sum(), total + len(good)
    return {name: _median(values) for name, values in z.items()}, kept / total
