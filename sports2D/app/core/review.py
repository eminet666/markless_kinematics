"""Contrôle qualité par personne, à partir des fichiers d'un dossier de résultats."""
import math
import re
from pathlib import Path
from statistics import median

from app.core import names, vibration

FROZEN_PX = 0.05      # mouvement maximal (px) d'une image « figée »
FROZEN_FRAMES = 5     # durée minimale d'une perte
JUMP_RATIO = 0.15     # saut du bassin, en fraction de la hauteur du corps
ERROR_LIMIT = 0.06    # erreur IK (m) jugée élevée


def read_trc(path):
    """Retourne (temps, noms des marqueurs, lignes de coordonnées)."""
    names, times, rows = [], [], []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        cells = line.split("\t")
        if cells[0] == "Frame#":
            names = [c for c in cells[2:] if c]
        elif cells[0].isdigit() and names:
            values = [float(c) if c else math.nan for c in cells[2:]]
            values += [math.nan] * (3 * len(names) - len(values))
            times.append(float(cells[1]))
            rows.append(values)
    return times, names, rows


def ranges(times, flags, min_frames=1):
    """Transforme des images signalées en plages (début, fin) en secondes."""
    found, start = [], None
    for i, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if i - start >= min_frames:
                found.append((times[start], times[i - 1]))
            start = None
    return found


def analyse_person(trc):
    times, names, rows = read_trc(trc)
    xy = [[(r[i], r[i + 1]) for i in range(0, 3 * len(names), 3)] for r in rows]
    heights = []
    for frame in xy:
        ys = [y for _, y in frame if not math.isnan(y)]
        if ys:
            heights.append(max(ys) - min(ys))
    height = median(heights) if heights else 0
    lost, jumps = [], []
    hip = names.index("Hip") if "Hip" in names else 0
    for i, frame in enumerate(xy):
        empty = all(math.isnan(x) for x, _ in frame)
        moves = [math.dist(a, b) for a, b in zip(frame, xy[i - 1])] if i else []
        moves = [m for m in moves if not math.isnan(m)]
        lost.append(empty or bool(moves) and max(moves) < FROZEN_PX)
        step = math.dist(frame[hip], xy[i - 1][hip]) if i else 0
        jumps.append(height > 0 and step > JUMP_RATIO * height)
    losses = ranges(times, lost, FROZEN_FRAMES)
    lost_frames = sum(sum(a <= t <= b for t in times) for a, b in losses)
    return {"frames": len(times), "times": times, "losses": losses,
            "jumps": [a for a, _ in ranges(times, jumps)],
            "tracked": 100 * (1 - lost_frames / len(times)) if times else 0}


def read_ik_errors(log):
    """Erreurs image par image, un bloc par personne (calcul séquentiel)."""
    blocks = []
    if Path(log).is_file():
        text = Path(log).read_text(encoding="utf-8", errors="replace")
        for frame, rms in re.findall(r"Frame (\d+) \(t = .*?RMS = ([\d.]+)", text):
            if frame == "0" or not blocks:
                blocks.append([])
            blocks[-1].append(float(rms))
    return blocks


def analyse_folder(folder):
    folder = Path(folder)
    people = []
    # Ignore les fichiers laissés par un lancement précédent
    settings = folder / "reglages.toml"
    since = settings.stat().st_mtime - 1 if settings.is_file() else 0
    for trc in sorted(folder.glob("*_px_person*.trc")):
        if trc.stat().st_mtime < since:
            continue
        person = analyse_person(trc)
        person["name"] = names.read(folder).get(trc.stem[-2:]) or "Personne " + trc.stem[-2:]
        # L’IK porte sur le TRC en mètres, qui peut être plus court que celui en pixels
        metres = folder / trc.name.replace("_px_", "_m_")
        ik_times, _, rows = read_trc(metres) if metres.is_file() else (person["times"], [], [])
        person["ik_times"] = ik_times
        # Avec augmentation, les angles exportés sont ceux du fichier _LSTM
        mots = [folder / sub / f"{metres.stem}{suffix}_ik.mot"
                for suffix in ("_LSTM", "") for sub in ("", "kinematics")]
        mot = next((m for m in mots if m.is_file()), None)
        person["shake_mm"], person["shake_deg"] = vibration.measure(rows, mot)
        people.append(person)
    blocks = read_ik_errors(folder / "opensim_logs.txt"
                            if (folder / "opensim_logs.txt").is_file()
                            else folder / "kinematics" / "opensim_logs.txt")[-len(people):] if people else []
    reliable = len(blocks) == len(people) and all(
        len(b) == len(p["ik_times"]) for b, p in zip(blocks, people))
    for i, person in enumerate(people):
        errors = blocks[i] if reliable else []
        person["median"] = median(errors) if errors else None
        person["max"] = max(errors) if errors else None
        ordered = sorted(errors)
        person["p95"] = ordered[int(0.95 * (len(ordered) - 1))] if errors else None
        person["share_bad"] = sum(e > ERROR_LIMIT for e in errors) / len(errors) if errors else None
        person["bad"] = ranges(person["ik_times"], [e > ERROR_LIMIT for e in errors], 5)
    return people


def text_ranges(found):
    return ", ".join(f"{a:.1f}-{b:.1f} s" for a, b in found) or "aucune"


def report(people):
    lines = []
    for p in people:
        jumps = ", ".join(f"{t:.1f} s" for t in p["jumps"]) or "aucun"
        lines += [p["name"], f"  Pertes de suivi probables : {text_ranges(p['losses'])}",
                  f"  Sauts (échange d’identité possible) : {jumps}",
                  f"  Erreur IK élevée : {text_ranges(p['bad']) if p['median'] is not None else 'non disponible'}", ""]
    return "\n".join(lines)
