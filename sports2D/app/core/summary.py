"""Bilan par personne, archivage et comparaison des analyses d'une même vidéo."""
import tomllib
from datetime import datetime
from pathlib import Path

from app.core import config, review

ARCHIVES = "_archives"


def archive(folder):
    """Déplace un dossier de résultats existant vers results/_archives/, sans rien supprimer."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    target = folder.parent / ARCHIVES / f"{folder.name}_{datetime.now():%Y%m%d-%H%M%S-%f}"
    target.parent.mkdir(exist_ok=True)
    folder.rename(target)  # tout ou rien : échoue si un fichier est ouvert sous Windows
    return target


def verdict(p):
    share = p["share_bad"]
    if p["tracked"] < 70 or (share is not None and share > 0.5):
        return "à refaire"
    if share is not None and share <= 0.1 and p["tracked"] >= 95 and not p["jumps"]:
        return "exploitable"
    return "à vérifier"


def cm(value):
    return "—" if value is None else f"{100 * value:.1f} cm"


def percent(value):
    return "—" if value is None else f"{100 * value:.0f} %"


def shake(value):
    return "—" if value is None else f"{value:.2f}"


def settings_label(folder):
    path = Path(folder) / "reglages.toml"
    if not path.is_file():
        return "réglages inconnus"
    text = path.read_text(encoding="utf-8")
    cfg = tomllib.loads(text)
    pose, kin = cfg["pose"], cfg["kinematics"]
    augmented = ", augmentation" if kin["do_augmentation"] else ""
    cut = cfg["post-processing"]["butterworth"]["cut_off_frequency"]
    smoothing = "adaptatif" if config.ADAPTIVE_MARK in text else f"{cut:g} Hz"
    measured = ""
    if config.DEPTH_MARK in text:  # le fichier n'existe que si la mesure a réellement été appliquée
        report = path.with_name("profondeur.txt")
        measured = (f", profondeur {' / '.join(report.read_text(encoding='utf-8').splitlines())}"
                    if report.is_file() else ", profondeur NON utilisée")
    return f"{pose['mode']}, détection 1/{pose['det_frequency']}, lissage {smoothing}{augmented}{measured}"


HEADER = ["Personne", "Verdict", "Suivi", "Médiane", "95 % sous", "Max", "> 6 cm", "Vibr. mm", "Vibr. °"]


def table(people):
    """Tableau Markdown aux colonnes alignées, lisible aussi en texte brut."""
    rows = [HEADER] + [[p["name"].removeprefix("Personne "), verdict(p), f"{p['tracked']:.0f} %", cm(p["median"]),
                        cm(p["p95"]), cm(p["max"]), percent(p["share_bad"]),
                        shake(p["shake_mm"]), shake(p["shake_deg"])] for p in people]
    widths = [max(len(row[i]) for row in rows) for i in range(len(HEADER))]
    lines = ["| " + " | ".join(c.ljust(w) for c, w in zip(row, widths)) + " |" for row in rows]
    lines.insert(1, "|" + "|".join("-" * (w + 2) for w in widths) + "|")
    return lines


def write_summary(folder, people):
    folder = Path(folder)
    text = "\n".join([f"# Bilan : {folder.name}", "", f"Réglages : {settings_label(folder)}", "",
                      *table(people), "", review.report(people),
                      "Verdicts indicatifs : à confirmer sur la vidéo annotée."])
    (folder / "bilan.md").write_text(text, encoding="utf-8")
    return text


def compare(folder):
    """Tableaux de l'analyse courante et de ses archives, la plus récente d'abord."""
    folder = Path(folder)
    old = sorted((folder.parent / ARCHIVES).glob(f"{folder.name}_[0-9]*"), reverse=True)
    lines = [f"Comparaison : {folder.name}", ""]
    for run in [folder, *old]:
        title = "Analyse actuelle" if run == folder else f"Archive {run.name[len(folder.name) + 1:][:15]}"
        people = review.analyse_folder(run)
        lines += [f"{title} ({settings_label(run)})", *(table(people) if people else ["Aucun résultat."]), ""]
    lines.append("Les numéros de personne dépendent de l’ordre des clics : vérifiez la correspondance.")
    return "\n".join(lines)
