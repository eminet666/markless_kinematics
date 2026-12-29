"""Lance Sports2D en habillant le bouton OK de sa fenêtre de sélection (sans modifier la bibliothèque)."""
import runpy
import sys
import tomllib
from pathlib import Path

from matplotlib.widgets import Button

ACCENT, HOVER = "#1a73e8", "#1765cc"
_init = Button.__init__


def _styled(self, ax, label, *args, **kwargs):
    if label == "OK":
        kwargs.update(color=ACCENT, hovercolor=HOVER)
    _init(self, ax, label, *args, **kwargs)
    if label == "OK":
        self.label.set(color="white", fontweight="bold", fontsize=9, fontfamily=["Segoe UI", "sans-serif"])
        box = ax.get_position()  # plus étroit et plus haut, aligné à droite
        ax.set_position([box.x1 - 0.09, box.y0 - 0.01, 0.09, 0.05])
        for spine in ax.spines.values():
            spine.set_visible(False)


def ask_names(persons, folder):
    """Fenêtre de saisie ; la numérotation suit l’écran, pas l’ordre des clics."""
    import tkinter as tk

    from app.core import names

    root = tk.Tk()
    root.title("Nommer les personnes (facultatif)")
    root.configure(padx=16, pady=12, bg="#ffffff")
    entries = {}
    for row, person in enumerate(persons):
        tk.Label(root, text=f"Personne {person} à l’écran", bg="#ffffff").grid(row=row, column=0, sticky="w")
        entries[f"{row:02d}"] = tk.Entry(root, width=24)
        entries[f"{row:02d}"].grid(row=row, column=1, padx=10, pady=3)
    values = {}

    def validate(*_):
        values.update({k: e.get() for k, e in entries.items()})
        root.destroy()

    tk.Button(root, text="OK", command=validate, bg=ACCENT, fg="white", relief="flat",
              padx=18, pady=4).grid(row=len(persons), column=1, sticky="e", pady=(8, 0))
    root.bind("<Return>", validate)
    root.attributes("-topmost", True)
    root.mainloop()
    names.write(folder, values)


def patch_selection(argv):
    from Sports2D import process

    base = tomllib.loads(Path(argv[argv.index("--config") + 1]).read_text(encoding="utf-8"))["base"]
    folder = Path(base["result_dir"]) / f"{Path(base['video_input'][0]).stem}_Sports2D"
    original = process.select_persons_on_vid

    def select(*args, **kwargs):
        persons = sorted(int(p) for p in original(*args, **kwargs))
        try:
            ask_names(persons, folder)
        except Exception as error:  # le nommage ne doit jamais interrompre l’analyse
            print(f"Nommage ignoré : {error}")
        return persons

    process.select_persons_on_vid = select


def patch_filter(argv):
    """Active le lissage adaptatif, absent de Pose2Sim, si les réglages le demandent."""
    from app.core import config

    text = Path(argv[argv.index("--config") + 1]).read_text(encoding="utf-8")
    if config.ADAPTIVE_MARK not in text:
        return
    settings = tomllib.loads(text)
    import cv2
    from Pose2Sim import filtering

    from app.core import adaptive

    capture = cv2.VideoCapture(settings["base"]["video_input"][0])
    height = capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080
    capture.release()
    filtering.butterworth_filter_1d = adaptive.wrap(filtering.butterworth_filter_1d, height)
    print("Lissage adaptatif actif")


def record_kinematics():
    """Enregistre les réglages exacts de la cinématique, pour la rejouer après une correction."""
    import json

    def recording(function):
        def wrapped(config_dict):
            target = Path(config_dict["project"]["project_dir"]) / "cinematique.json"
            target.write_text(json.dumps(config_dict, default=float), encoding="utf-8")
            return function(config_dict)

        return wrapped

    try:
        from Pose2Sim import kinematics, markerAugmentation
    except ImportError:  # sans OpenSim, pas de cinématique à rejouer
        return
    markerAugmentation.augment_markers_all = recording(markerAugmentation.augment_markers_all)
    kinematics.kinematics_all = recording(kinematics.kinematics_all)


def patch_depth(argv):
    """Remplace la profondeur estimée des bras par celle du .bag, avant l'augmentation des marqueurs."""
    from app.core import config

    path = Path(argv[argv.index("--config") + 1])
    if config.DEPTH_MARK not in path.read_text(encoding="utf-8"):
        return
    try:
        import rtoml
        from Pose2Sim import markerAugmentation
    except ImportError as error:
        print(f"Profondeur non utilisée : {error}")
        return
    video = rtoml.load(path)["base"]["video_input"]
    video = video[0] if isinstance(video, list) else video
    augment = markerAugmentation.augment_markers_all

    def wrapped(config_dict):
        from app.core import depth_step

        try:
            depth_step.run(video, config_dict["project"]["project_dir"])
        except (OSError, ValueError, KeyError, IndexError) as error:  # ne doit pas interrompre l'analyse
            print(f"Profondeur non utilisée : {error}")
        return augment(config_dict)

    markerAugmentation.augment_markers_all = wrapped


def patch_rotations(argv):
    """Estime la profondeur des personnes qui tournent, juste avant l'augmentation des marqueurs."""
    from app.core import config

    if config.TURNING_MARK not in Path(argv[argv.index("--config") + 1]).read_text(encoding="utf-8"):
        return
    try:
        from Pose2Sim import markerAugmentation
    except ImportError:
        print("Rotations non corrigées : Pose2Sim est introuvable")
        return
    augment = markerAugmentation.augment_markers_all

    def wrapped(config_dict):
        from app.core import recompute

        try:  # à cet instant, Sports2D a rangé les .trc en mètres dans pose-3d
            recompute.orient(Path(config_dict["project"]["project_dir"]) / "pose-3d")
            print("Rotations corrigées (profondeur estimée)")
        except (OSError, ValueError, KeyError) as error:  # ne doit pas interrompre l'analyse
            print(f"Rotations non corrigées : {error}")
        return augment(config_dict)

    markerAugmentation.augment_markers_all = wrapped


if __name__ == "__main__":
    # Remplace app/core par la racine du projet dans les chemins d'import
    sys.path[0] = str(Path(__file__).resolve().parents[2])
    if "--config" in sys.argv:
        patch_selection(sys.argv)
        patch_filter(sys.argv)
        record_kinematics()
        patch_depth(sys.argv)  # avant les rotations : elle s'exécute après elles
        patch_rotations(sys.argv)
    Button.__init__ = _styled
    runpy.run_module("Sports2D.Sports2D", run_name="__main__")
