import os
import re
import tomllib
from pathlib import Path

from app.core import config, names, placement, summary

EXPORTS = config.ROOT / "exports"
SCRIPT = config.ROOT / "app" / "blender" / "export_scene.py"


def find_bvh(folder):
    """{numéro: fichier .bvh} du dernier traitement."""
    folder = Path(folder)
    settings = folder / "reglages.toml"
    since = settings.stat().st_mtime - 1 if settings.is_file() else 0
    found = {}
    for path in sorted([*folder.glob("*.bvh"), *folder.glob("kinematics/*.bvh")]):
        match = re.search(r"_person(\d+)", path.stem)
        if match and "filt" not in path.stem and path.stat().st_mtime >= since:
            found.setdefault(match.group(1), path)
    return found


def find_blender():
    base = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
    path = base / "Blender 4.5" / "blender.exe"
    return str(path) if path.is_file() else ""


def video_timing(folder):
    """(cadence réelle de la vidéo, début de l'analyse en s) ; cadence None si illisible."""
    try:
        base = tomllib.loads((folder / "reglages.toml").read_text(encoding="utf-8"))["base"]
        import cv2  # import tardif (lent)

        capture = cv2.VideoCapture(base["video_input"][0])
        fps = capture.get(cv2.CAP_PROP_FPS)
        capture.release()
        time_range = base.get("time_range") or [0]
        return (fps if fps > 0 else None), float(time_range[0])
    except (OSError, ValueError, KeyError, IndexError, ImportError):
        return None, 0.0


def synchronise(people, folder):
    """Ajoute à chaque personne son décalage en images ; retourne (cadence, avertissements)."""
    fps, clip_start = video_timing(folder)
    warnings = []
    if not fps:
        warnings.append("vidéo source illisible : cadence du .bvh conservée, à vérifier")
    times = [placement.start_time(p["bvh"]) for p in people]
    if not fps:  # sans vidéo : écarts relatifs, sur une base de 30 i/s
        clip_start = min((t for t in times if t is not None), default=0.0)
    for person, time in zip(people, times):
        if time is None:
            warnings.append(f"{person['name']} : temps de départ introuvable, non synchronisé")
        person["clip_start"] = clip_start
        person["offset"] = 0 if time is None else placement.frame_offset(time, clip_start, fps or 30)
    return fps, warnings


def build_job(folder, person_names, formats, separate, mannequin, mode="reelle", tpose=False, ground=True):
    folder = Path(folder)
    people = [{"name": names.file_safe(person_names.get(i, "").strip() or f"Personne_{i}"), "bvh": str(p)}
              for i, p in sorted(find_bvh(folder).items(), key=lambda item: int(item[0]))]
    if not people:
        raise ValueError("aucun .bvh : lancez l’analyse avec « Squelette 3D » coché")
    used = set()
    for person in people:  # deux noms identiques écraseraient leurs fichiers
        base, number = person["name"], 2
        while person["name"].lower() in used:
            person["name"], number = f"{base}_{number}", number + 1
        used.add(person["name"].lower())
    fps, warnings = synchronise(people, folder)
    out = EXPORTS / folder.name
    summary.archive(out)  # l'ancien export part dans exports/_archives
    out.mkdir(parents=True)
    return {"people": people, "out": str(out), "stem": folder.name.removesuffix("_Sports2D"),
            "formats": formats, "separate": separate, "mannequin": mannequin,
            "placement": mode, "tpose": tpose, "ground": ground, "fps": fps, "warnings": warnings}
