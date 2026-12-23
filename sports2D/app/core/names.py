"""Noms des personnes (noms.json dans le dossier de résultats), indexés 00, 01…"""
import json
from pathlib import Path


def read(folder):
    try:
        return json.loads((Path(folder) / "noms.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write(folder, names):
    kept = {k: v.strip() for k, v in names.items() if v.strip()}
    (Path(folder) / "noms.json").write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")


def file_safe(name):
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
