"""Applique la profondeur d'un .bag aux .trc en mètres, pendant l'analyse."""
import json
from pathlib import Path

import numpy as np

from app.core import depth, review

REPORT = "profondeur.txt"


def files(video):
    """(profondeur .npz, calibration .json) d'une vidéo extraite d'un .bag, ou None."""
    video = Path(video)
    base = video.parent / "depth" / video.stem.removesuffix("_rgb")
    found = Path(f"{base}_depth_mm.npz"), Path(f"{base}_calib.json")
    return found if all(p.is_file() for p in found) else None


def _rewrite(path, z_by_name, names):
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.startswith("Frame#")) + 2
    rows = [i for i in range(start, len(lines)) if lines[i].strip()]
    for index, number in enumerate(rows):
        cells = lines[number].rstrip("\r\n").split("\t")
        for name, values in z_by_name.items():
            column = 2 + 3 * names.index(name) + 2
            if np.isfinite(values[index]):
                cells[column] = repr(float(values[index]))
        lines[number] = "\t".join(cells) + lines[number][len(lines[number].rstrip("\r\n")):]
    path.write_text("".join(lines), encoding="utf-8", newline="")


def run(video, project):
    """Modifie pose-3d/*_m_person*.trc d'après les points en pixels du dossier de résultats."""
    found = files(video)
    if not found:
        raise ValueError("pas de profondeur pour cette vidéo (réextraire le .bag, sans découpe)")
    calib = json.loads(found[1].read_text(encoding="utf-8"))
    images = np.load(found[0])["depth_mm"]
    color = np.array(calib["times_ms"]["rgb"])
    nearest = np.abs(np.array(calib["times_ms"]["depth"])[None, :] - color[:, None]).argmin(axis=1)
    project = Path(project)
    for path in sorted((project / "pose-3d").glob("*_m_person*.trc")):
        pixels_path = project / path.name.replace("_m_person", "_px_person")
        times, names, rows = review.read_trc(path)
        px_times, px_names, px_rows = review.read_trc(pixels_path)
        rate = float(path.read_text(encoding="utf-8").splitlines()[2].split("\t")[0])
        video_frames = np.clip(np.round(np.array(times) * rate).astype(int), 0, len(nearest) - 1)
        points = np.array(rows).reshape(len(times), len(names), 3)
        # Le .trc en mètres est raccourci quand la personne manque au début ou à la fin : on associe par l'instant
        same = np.abs(np.array(px_times)[None, :] - np.array(times)[:, None])
        if same.min(axis=1).max() > 0.5 / rate:
            raise ValueError(f"{pixels_path.name} ne couvre pas les instants de {path.name}")
        pixels = np.array(px_rows).reshape(len(px_rows), len(px_names), 3)[same.argmin(axis=1)]
        joints = list(depth.RADIUS)
        distances = depth.measure(lambda i: images[nearest[video_frames[i]]], calib,
                                  {n: pixels[:, px_names.index(n), :2] for n in joints})
        z, share = depth.apply({n: points[:, names.index(n)] for n in joints}, distances)
        _rewrite(path, z, names)
        with (project / REPORT).open("a", encoding="utf-8") as report:  # repris dans le bilan
            report.write(f"{100 * share:.0f} %\n")
        print(f"Profondeur mesurée : {100 * share:.0f} % des épaules, coudes et poignets ({path.stem[-8:]})")
