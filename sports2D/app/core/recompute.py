"""Corrige les identités puis recalcule augmentation et cinématique, sans relancer la détection.

python -m app.core.recompute <dossier> rien
python -m app.core.recompute <dossier> echanger 00 01 12.5 [20]
python -m app.core.recompute <dossier> fusionner 00 02
python -m app.core.recompute <dossier> couper 01 3 4.5
python -m app.core.recompute <dossier> orienter          (expérimental : rotations)
Les instants sont en secondes de la vidéo analysée.
Plusieurs corrections à la suite se séparent par « + ».
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # lancé aussi comme script

from app.core import identity, summary  # noqa: E402

SETTINGS = "cinematique.json"  # écrit par launch.py pendant l'analyse
DERIVED = ("*.bvh", "*.osim", "*_ik.mot", "*_LSTM*", "*_m_person*.c3d", "*.sto", "opensim_logs.txt")


def parse(args, fps):
    kind, *values = args
    people = 2 if kind in ("echanger", "fusionner") else 1
    if kind not in ("echanger", "fusionner", "couper") or len(values) < people:
        raise ValueError(__doc__)
    times = [round(float(v.replace(",", ".")) * fps) for v in values[people:]]
    return (kind, *values[:people], *times)


def split(args):
    """["echanger", …, "+", "orienter"] -> (corrections d'identité, orienter ?)."""
    groups = [[]]
    for arg in args:
        if arg == "+":
            groups.append([])
        else:
            groups[-1].append(arg)
    identities = [g for g in groups if g and g[0] not in ("rien", "orienter")]
    return identities, ["orienter"] in groups


def load(folder, unit="px"):
    """({numéro: images}, {numéro: (chemin, en-tête, cadence)}) des .trc d'une unité."""
    people, files = {}, {}
    for path in sorted(folder.glob(f"*_{unit}_person*.trc")):
        if "LSTM" not in path.name:
            head, fps, frames = identity.read(path)
            people[path.stem[-2:]], files[path.stem[-2:]] = frames, (path, head, fps)
    if not files:
        raise ValueError(f"aucun fichier _{unit}_ dans {folder}")
    return people, files


def correct(folder, operations):
    """Applique les corrections, dans l'ordre, aux .trc en pixels et en mètres."""
    for unit in ("px", "m"):
        people, files = load(folder, unit)
        fps = next(iter(files.values()))[2]
        for args in operations:
            operation = parse(args, fps)
            wanted = operation[1:3 if operation[0] != "couper" else 2]
            missing = [p for p in wanted if p not in people]
            if missing:
                raise ValueError(f"personne inconnue : {', '.join(missing)} (présentes : {', '.join(sorted(people))})")
            identity.apply(people, operation)
        for number, (path, head, rate) in files.items():
            if number not in people:
                path.unlink()
                continue
            frames = identity.fill(people[number]) if unit == "m" else people[number]
            identity.write(path, head, rate, frames)


def is_oriented(folder):
    """Vrai si la profondeur a déjà été estimée d'après l'orientation."""
    people, _ = load(Path(folder), "m")
    for frames in people.values():
        depths = [row[2] for row in frames.values()]  # premier point : bassin
        if depths and max(depths) - min(depths) > 1e-4:
            return True
    return False


def orient(folder):
    """Estime la profondeur d'après l'orientation de chaque personne (points en mètres)."""
    import numpy as np

    from app.core import orientation

    for path in sorted(f for f in folder.glob("*_m_person*.trc") if "LSTM" not in f.name):
        head, fps, frames = identity.read(path)
        names = [name for name in head[3].split("\t")[2:] if name]
        order = sorted(frames)
        points = np.array([frames[k] for k in order]).reshape(len(order), -1, 3)
        points = orientation.apply(names, points).reshape(len(order), -1)
        identity.write(path, head, fps, {k: row.tolist() for k, row in zip(order, points)})


def kinematics(folder):
    """Rejoue la fin du traitement de Sports2D avec les réglages enregistrés."""
    from Pose2Sim.common import compute_height, read_trc

    config = json.loads((folder / SETTINGS).read_text(encoding="utf-8"))
    config["project"]["project_dir"] = str(folder)
    pose3d, kin = folder / "pose-3d", folder / "kinematics"
    pose3d.mkdir(exist_ok=True)
    kin.mkdir(exist_ok=True)
    files = sorted(f for f in folder.glob("*_m_person*.trc") if "LSTM" not in f.name)
    options = config["kinematics"]
    heights = []
    for path in files:
        coords = read_trc(path)[0]
        heights.append(float(compute_height(coords, large_hip_knee_angles=options.get("large_hip_knee_angles", 90),
                                            trimmed_extrema_percent=options.get("trimmed_extrema_percent", 50))))
        shutil.move(path, pose3d / path.name)
    masses = config["project"].get("participant_mass") or [70.0]
    config["project"]["participant_height"] = heights
    config["project"]["participant_mass"] = (masses + [masses[-1]] * len(files))[:len(files)]
    if options.get("do_augmentation"):
        from Pose2Sim.markerAugmentation import augment_markers_all

        augment_markers_all(config)
    if options.get("do_ik"):
        import opensim
        from Pose2Sim.kinematics import kinematics_all

        try:
            kinematics_all(config)
        finally:  # sans cela, Windows refuse de déplacer opensim_logs.txt
            opensim.Logger.removeFileSink()
        for mot in list(kin.glob("*.mot")):
            if not mot.stem.endswith("_ik"):
                mot.replace(mot.with_name(f"{mot.stem}_ik.mot"))
    for directory in (pose3d, kin):
        for item in list(directory.rglob("*")):
            if item.is_file():
                shutil.move(item, folder / item.name)
        shutil.rmtree(directory)
    missing = [f.stem for f in files if options.get("do_ik") and not list(folder.glob(f"{f.stem}*.bvh"))]
    if missing:
        raise RuntimeError(f"cinématique incomplète pour : {', '.join(missing)}")


def run(folder, args):
    """Travaille sur une copie : l'original n'est archivé qu'en cas de réussite."""
    folder = Path(folder).resolve()
    if not (folder / SETTINGS).is_file():
        raise ValueError(f"{SETTINGS} absent : relancez l'analyse de cette vidéo après ce patch.")
    work = folder.parent / f"_travail_{folder.name}"
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(folder, work)
    for pattern in DERIVED:
        for path in work.glob(pattern):
            path.unlink()
    try:
        operations, rotate = split(args)
        if operations:
            correct(work, operations)
        if rotate:
            orient(work)
        kinematics(work)
        old = summary.archive(folder)
        work.rename(folder)
    finally:  # en cas d'échec, la copie de travail ne reste pas
        shutil.rmtree(work, ignore_errors=True)
    return old


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    try:
        archived = run(sys.argv[1], sys.argv[2:])
    except (OSError, ValueError, RuntimeError) as error:
        sys.exit(f"Correction impossible : {error}")
    print(f"Terminé. Version précédente : {archived}")
