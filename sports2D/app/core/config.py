"""Source unique des réglages : défauts de Sports2D + préréglage + choix de l'écran."""
import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA, RESULTS = ROOT / "data", ROOT / "results"

_BASE = {"mode": "balanced", "det_frequency": 4}
# Chaque préréglage : (personnes, sélection, réglages de pose)
PRESETS = {
    "1 seule personne": (1, "highest_likelihood", _BASE),
    "Plusieurs personnes bien distinctes": ("all", "on_click", _BASE),
    "Danse (personnes qui se croisent)": ("all", "on_click", {
        "mode": "performance", "det_frequency": 1,
        "match_by": "keypoints", "predict_displacement": False}),
    "Essai rapide": ("all", "on_click", {"mode": "lightweight", "det_frequency": 8}),
}


# Fréquence de coupure (Hz) du filtre de Butterworth : plus basse = plus lisse
SMOOTHING = {"Léger (6 Hz)": 6.0, "Moyen (4 Hz)": 4.0, "Fort (3 Hz)": 3.0, "Adaptatif (2 à 6 Hz)": 6.0}


def build_config(video, preset, *, persons=None, height=1.65, side="front",
                 ik=True, augmentation=False, smoothing="Léger (6 Hz)", time_range=(), device="auto", level_camera=True,
                 turning=False, use_depth=False):
    """Retourne la configuration COMPLÈTE transmise à Sports2D."""
    from Sports2D.Sports2D import DEFAULT_CONFIG  # import tardif (lent)

    cfg = copy.deepcopy(DEFAULT_CONFIG)
    video = Path(video).resolve()
    default_persons, ordering, settings = PRESETS[preset]
    cfg["base"].update(
        video_input=[str(video)], video_dir="", result_dir=str(RESULTS),
        nb_persons_to_detect=default_persons if persons is None else persons,
        person_ordering_method=ordering, first_person_height=float(height),
        # Une valeur par personne : le défaut ne traite pas la 3e en 3D
        visible_side=[side] * 20,
        time_range=[float(t) for t in time_range], save_img=False)
    # "auto" déduit l'horizon des appuis d'une seule personne : instable si elle bouge peu ou en profondeur
    cfg["px_to_meters_conversion"]["floor_angle"] = 0.0 if level_camera else "auto"
    cfg["pose"].update(settings, blur_faces=False, device=device)
    cfg["kinematics"].update(do_ik=ik, do_augmentation=augmentation, feet_on_floor=False,
                             parallel_workers_kinematics=False)  # erreurs lisibles par personne
    cfg["post-processing"].update(show_graphs=False, save_graphs=True, interp_gap_smaller_than=10)
    cfg["post-processing"]["butterworth"]["cut_off_frequency"] = SMOOTHING[smoothing]
    if smoothing.startswith("Adaptatif"):  # lu par app/core/launch.py
        cfg["post-processing"]["butterworth"]["adaptive"] = True
    if turning:  # la correction a besoin de la 3D et de l'augmentation ; lu par app/core/launch.py
        cfg["kinematics"].update(do_ik=True, do_augmentation=True)
        cfg["post-processing"]["turning"] = True
    if use_depth:
        from app.core import depth_step  # import tardif (numpy)

        # Sans fichiers de profondeur (webcam, extrait découpé), les choix de l'écran sont respectés
        if depth_step.files(video):  # la mesure est appliquée juste avant l'augmentation
            cfg["kinematics"].update(do_ik=True, do_augmentation=True)
            cfg["post-processing"]["use_depth"] = True
    return cfg


def output_dir(video):
    return RESULTS / f"{Path(video).stem}_Sports2D"


# Commentaire TOML : Sports2D plante sur toute clé qu'il ne connaît pas
ADAPTIVE_MARK = "# lissage = adaptatif"
TURNING_MARK = "# rotations = oui"
DEPTH_MARK = "# profondeur = oui"


def write_config(cfg):
    import rtoml

    folder = output_dir(cfg["base"]["video_input"][0])
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "reglages.toml"
    adaptive = cfg["post-processing"]["butterworth"].pop("adaptive", False)
    mark = f"\n{ADAPTIVE_MARK}\n" if adaptive else ""
    if cfg["post-processing"].pop("turning", False):
        mark += f"\n{TURNING_MARK}\n"
    if cfg["post-processing"].pop("use_depth", False):
        mark += f"\n{DEPTH_MARK}\n"
    path.write_text(rtoml.dumps(cfg) + mark, encoding="utf-8")
    return path
