"""Export CSV / JSON des marqueurs, du squelette et des angles, placés comme dans Blender.

Repère des fichiers : mètres, Y vers le haut, main droite (celui du .trc).
Blender (X, Y, Z) = fichier (x, -z, y).
"""
import csv
import json
from pathlib import Path

import numpy as np

from app.core import bvh, placement, review

FORMATS = ("csv", "json")
AXES = "Y vers le haut, main droite ; Blender (X, Y, Z) = (x, -z, y)"


def read_mot(path):
    """(temps, noms, valeurs) d'un .mot, sans les translations (elles ne sont pas replacées)."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().lower() == "endheader"), None)
    if start is None:
        raise ValueError(f"{path.name} : en-tête « endheader » absent")
    names = lines[start + 1].split()
    data = np.array([line.split() for line in lines[start + 2:] if line.strip()], dtype=float)
    keep = [i for i, n in enumerate(names) if n != "time" and not n.endswith(("_tx", "_ty", "_tz"))]
    return data[:, names.index("time")], [names[i] for i in keep], data[:, keep]


def match(times, other_times, rows):
    """Lignes de rows alignées sur times ; NaN là où aucun instant ne correspond."""
    other_times, rows = np.asarray(other_times), np.asarray(rows, dtype=float)
    steps = np.diff(times)
    tolerance = 0.5 * float(np.median(steps)) if len(steps) else 0.01
    nearest = np.abs(other_times[None, :] - times[:, None]).argmin(axis=1)
    found = rows[nearest]
    found[np.abs(other_times[nearest] - times) > tolerance] = np.nan
    return found


def find(folder, near, name):
    for directory in (near, folder, folder / "kinematics", folder / "pose-3d"):
        if (directory / name).is_file():
            return directory / name
    return None


def load(person, folder, warnings):
    """Données d'une personne, avant placement (images de mouvement seules)."""
    path = Path(person["bvh"])
    joints, positions = bvh.read(path)
    positions = positions[1:]  # l'image 0 est la T-pose
    if not len(positions):
        raise ValueError(f"{path.name} ne contient aucune image de mouvement")
    found = {"joints": joints, "skeleton": positions, "markers": None, "angles": None}
    mot = find(folder, path.parent, f"{path.stem}_ik.mot") or find(folder, path.parent, f"{path.stem}.mot")
    times, angle_names, angles = read_mot(mot) if mot else ([], [], [])
    if len(times) != len(positions):
        warnings.append(f"{person['name']} : angles et marqueurs ignorés (.mot absent ou décalé)")
        return found
    found["angles"] = (angle_names, angles)
    # Marqueurs détectés, et non ceux ajoutés par l'augmentation (_LSTM)
    trc = find(folder, path.parent, f"{path.stem.removesuffix('_LSTM')}.trc")
    if not trc:
        warnings.append(f"{person['name']} : marqueurs ignorés (.trc absent)")
        return found
    trc_times, names, rows = review.read_trc(trc)
    found["markers"] = (names, match(times, trc_times, rows).reshape(len(times), len(names), 3))
    return found


def place(people, job):
    """Applique le placement choisi au squelette et aux marqueurs (en place)."""
    tracks, feet = [], []
    for data in people:
        skeleton = data["skeleton"]
        tracks.append([(p[0], -p[2]) for p in skeleton[:, 0]])  # sol de Blender : (x, -z)
        lows = [i for i, n in enumerate(data["joints"]) if n in placement.FEET]
        feet.append(skeleton[:, lows or slice(None), 1].min(axis=1).tolist())
    deltas, lifts = placement.offsets(tracks, feet, job["placement"], job["separate"], job["ground"], job["fps"])
    for data, delta, lift in zip(people, deltas, lifts):
        move = np.array([(dx, up, -dy) for (dx, dy), up in zip(delta, lift)])[:, None, :]
        data["skeleton"] = data["skeleton"] + move
        if data["markers"]:
            names, points = data["markers"]
            data["markers"] = (names, points + move)


def clean(array, digits):
    """Listes Python arrondies ; None pour les valeurs manquantes."""
    rounded = np.round(array, digits).astype(object)
    rounded[~np.isfinite(array)] = None
    return rounded.tolist()


def tables(data):
    """{type: (noms, colonnes, tableau (images, colonnes), décimales)}."""
    found = {}
    for key, values in (("marqueurs", data["markers"]), ("squelette", (data["joints"], data["skeleton"]))):
        if values:
            names, points = values
            columns = [f"{n}_{axis}" for n in names for axis in "xyz"]
            found[key] = (names, columns, points.reshape(len(points), -1), 5)
    if data["angles"]:
        names, values = data["angles"]
        found["angles"] = (names, names, values, 3)
    return found


def write(job, folder):
    """Écrit les fichiers demandés dans job['out'] ; retourne (chemins, avertissements)."""
    folder, out = Path(folder), Path(job["out"])
    warnings = []
    people = [load(person, folder, warnings) for person in job["people"]]
    place(people, job)
    fps, written, records = job["fps"] or 30, [], []
    for person, data in zip(job["people"], people):
        count = len(data["skeleton"])
        frames = person["offset"] + 1 + np.arange(count)  # numéro d'image dans Blender
        times = (frames - 1) / fps
        video = times + int(person["clip_start"] * fps) / fps
        record = {"nom": person["name"], "images": frames.tolist(),
                  "temps": clean(times, 5), "temps_video": clean(video, 5)}
        for key, (names, columns, values, digits) in tables(data).items():
            if "csv" in job["formats"]:
                path = out / f"{job['stem']}_{person['name']}_{key}.csv"
                with path.open("w", encoding="utf-8", newline="") as file:
                    writer = csv.writer(file)
                    writer.writerow(["image", "temps", "temps_video", *columns])
                    for row in zip(record["images"], record["temps"], record["temps_video"], clean(values, digits)):
                        writer.writerow([*row[:3], *row[3]])
                written.append(path)
            shape = values if key == "angles" else values.reshape(count, -1, 3)
            record[key] = {"noms": names, "valeurs": clean(shape, digits)}
        records.append(record)
    if "json" in job["formats"]:
        head = {"format": "sports2d-mouvement", "version": 1, "cadence": fps,
                "unites": {"positions": "m", "angles": "deg", "temps": "s"}, "axes": AXES,
                "placement": job["placement"], "poser_au_sol": job["ground"]}
        groups = [(f"{job['stem']}_{r['nom']}", [r]) for r in records] if job["separate"] else [
            (job["stem"], records)]
        for name, group in groups:
            path = out / f"{name}.json"
            path.write_text(json.dumps({**head, "personnes": group}, ensure_ascii=False,
                                       allow_nan=False, separators=(",", ":")), encoding="utf-8")
            written.append(path)
    return written, warnings
