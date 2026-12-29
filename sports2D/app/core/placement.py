"""Placement à l'export : décalages au sol et synchronisation. Sans dépendance à Blender."""
from pathlib import Path

MODES = {"reelle": "Position réelle", "origine": "Départ en 0,0", "place": "Sur place"}
FEET = ("calcn_r", "calcn_l", "toes_r", "toes_l")
SOLE = 0.015  # hauteur des articulations du pied au-dessus de la semelle (m)


def start_time(bvh):
    """Temps (s) de la première image d'une personne, lu dans le .mot ou le .trc voisin."""
    bvh = Path(bvh)
    for name in (f"{bvh.stem}_ik.mot", f"{bvh.stem}.mot"):
        path = bvh.with_name(name)
        if path.is_file():
            lines = iter(path.read_text(encoding="utf-8", errors="replace").splitlines())
            for line in lines:
                if line.strip().lower() == "endheader":
                    next(lines, "")  # noms des colonnes
                    cells = next(lines, "").split()
                    return float(cells[0]) if cells else None
    path = bvh.with_name(f"{bvh.stem}.trc")
    if path.is_file():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            cells = line.split("\t")
            if cells[0].isdigit() and len(cells) > 2:
                return float(cells[1])
    return None


def frame_offset(time, clip_start, video_fps):
    """Images entre le début de l'analyse et l'entrée d'une personne.

    Sports2D date les images avec une cadence arrondie (29,97 devient 30).
    """
    rounded = round(video_fps)
    return max(0, round(time * rounded) - int(clip_start * video_fps))


def ground_lifts(heights, radius, sole=0.0):
    """Décalages verticaux, image par image, qui gardent les appuis au sol.

    heights : hauteur du pied le plus bas. L'enveloppe basse (min puis max glissants)
    suit les dérives lentes dues à la profondeur, mais conserve les sauts plus courts
    que la fenêtre (2 × radius + 1 images).
    """
    def slide(values, size, function):
        return [function(values[max(0, i - size):i + size + 1]) for i in range(len(values))]

    def slope(values):  # pente typique par image ; la médiane ignore les sauts
        steps = sorted(b - a for a, b in zip(values, values[1:]))
        return steps[len(steps) // 2] if steps else 0.0

    # Prolonge les deux extrémités, sinon une dérive fait flotter la première ou la dernière image
    before, after = slope(heights[:2 * radius]), slope(heights[-2 * radius:])
    extended = [heights[0] - before * k for k in range(radius, 0, -1)] + list(heights)
    extended += [heights[-1] + after * k for k in range(1, radius + 1)]
    envelope = slide(slide(extended, radius, min), radius, max)
    envelope = slide(envelope, radius // 4, lambda part: sum(part) / len(part))  # adoucit
    return [sole - h for h in envelope[radius:radius + len(heights)]]


def shifts(tracks, mode, separate=False):
    """Décalages (dx, dy) à ajouter au bassin, image par image.

    tracks : une liste de positions (x, y, …) par personne ; la première est la référence.
    """
    if mode not in MODES:
        raise ValueError(f"mode de placement inconnu : {mode}")
    if mode == "reelle":
        return [[(0.0, 0.0)] * len(track) for track in tracks]
    x0, y0 = tracks[0][0][:2]
    if mode == "origine":  # même décalage pour tous : les écarts sont conservés
        return [[(-x0, -y0)] * len(track) for track in tracks]
    found = []
    for track in tracks:
        ax, ay = (0.0, 0.0) if separate else (track[0][0] - x0, track[0][1] - y0)
        found.append([(ax - p[0], ay - p[1]) for p in track])
    return found


def offsets(tracks, feet, mode, separate, ground, fps):
    """Règle commune à Blender et aux exports de données : (décalages au sol, décalages verticaux)."""
    radius = round(0.6 * (fps or 30))  # les sauts de moins de 1,2 s sont conservés
    lifts = [ground_lifts(h, radius, SOLE) if ground else [0.0] * len(h) for h in feet]
    return shifts(tracks, mode, separate), lifts
