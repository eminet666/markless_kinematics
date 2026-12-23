import os
import re
from pathlib import Path

from app.core import config, names, summary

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


def build_job(folder, person_names, formats, separate, mannequin):
    folder = Path(folder)
    people = [{"name": names.file_safe(person_names.get(i, "").strip() or f"Personne_{i}"), "bvh": str(p)}
              for i, p in find_bvh(folder).items()]
    if not people:
        raise ValueError("aucun .bvh : lancez l’analyse avec « Squelette 3D » coché")
    out = EXPORTS / folder.name
    summary.archive(out)  # l'ancien export part dans exports/_archives
    out.mkdir(parents=True)
    return {"people": people, "out": str(out), "stem": folder.name.removesuffix("_Sports2D"),
            "formats": formats, "separate": separate, "mannequin": mannequin}
