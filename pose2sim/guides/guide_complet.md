# Guide complet Pose2Sim : De l'installation au calcul cinématique 3D

Ce guide couvre la mise en place complète du pipeline **Webcams (.mp4)** $\rightarrow$ **Pose2Sim** $\rightarrow$ **Squelette 3D (.trc, .osim, .mot)** sous **Windows 11** avec **VSCode**, **Python 3.11** et un environnement virtuel standard (`venv`, sans Conda ni uv), jusqu'à la génération du squelette biomécanique animé avec **OpenSim 4.6**.

## 1. Principe du pipeline Pose2Sim

Pose2Sim transforme des flux vidéo 2D enregistrés sans câble de synchronisation matérielle en données cinématiques 3D biomécaniques prêtes pour **Blender 4.5+** ou **Unity**. Le traitement s'articule autour de 6 étapes séquentielles :

1. **Calibration (`Pose2Sim.calibration`)** : Calcul des paramètres intrinsèques (focale, centre optique, distorsion de lentille) et extrinsèques (position et orientation 3D de chaque caméra dans l'espace) à partir d'un damier.
2. **Détection de pose 2D (`Pose2Sim.poseEstimation`)** : Extraction des coordonnées 2D $(x, y)$ des articulations sur chaque vidéo grâce à **RTMPose (`rtmlib`)**.
3. **Synchronisation logicielle (`Pose2Sim.synchronization`)** : Alignement temporel des vidéos sans synchronisation matérielle en corrélant le pic de vitesse verticale d'une articulation lors d'un mouvement brusque (ex. un saut vertical au début de la prise).
4. **Association & Triangulation (`Pose2Sim.personAssociation` & `triangulation`)** : Identification des mêmes individus d'une caméra à l'autre, croisement géométrique des rayons 2D pour obtenir les coordonnées 3D $(X, Y, Z)$ réelles en mètres, filtrage et export au format **`.trc`**.
5. **Augmentation & Mise à l'échelle (`Pose2Sim.markerAugmentation` + OpenSim)** : Ajout de marqueurs anatomiques virtuels par réseau de neurones et adaptation d'un modèle squelettique générique aux proportions du sujet $\rightarrow$ export **`.osim`**.
6. **Cinématique inverse (`Pose2Sim.kinematics`)** : Calcul des angles articulaires du modèle `.osim` pour suivre les trajectoires `.trc` $\rightarrow$ export **`.mot`**.

## 2. Dimensionnement matériel & Architecture

### Faut-il un seul PC ou plusieurs PC ?

* **1 seul PC (recommandé)** : Permet de centraliser les fichiers et de déclencher l'enregistrement simultanément. *Point de vigilance :* la bande passante USB. Branchez les webcams sur des **contrôleurs USB physiquement distincts** (ports arrière de la carte mère, façade, USB-C ou carte PCIe dédiée) pour éviter la saturation du bus et la perte d'images (*dropped frames*).
* **Plusieurs PC** : Tout à fait fonctionnel. Les enregistrements n'ont pas besoin de démarrer à la milliseconde près tant qu'ils se chevauchent et contiennent le mouvement de synchronisation.

### Les webcams doivent-elles être identiques ?

* **Non.** Chaque caméra est calibrée individuellement. Vous pouvez combiner des modèles différents, à condition d'imposer le **même framerate fixe** sur toutes (ex. `30 FPS` ou `60 FPS` constants) et une résolution homogène (`1080p` recommandé).

### Combien de caméras utiliser (3, 4, 5 ou plus) ?

* **2 caméras (Minimum technique)** : Limité aux mouvements de face. Toute rotation ou croisement de bras provoque des auto-occlusions et des sauts de triangulation.
* **3 caméras (Bon point de départ)** : Couvre un arc de $180^\circ$ à $240^\circ$. Suffisant pour des actions ciblées, mais sensible aux masquages lors des demi-tours.
* **4 à 6 caméras (Zone optimale — « Sweet Spot »)** :
  * **Suppression des occlusions** : En entourant la scène à $360^\circ$, au moins 2 à 3 caméras conservent une vue dégagée sur chaque articulation à tout instant.
  * **Stabilité mathématique** : La triangulation moyenne l'ensemble des rayons visibles, ce qui lisse naturellement le bruit de détection 2D sur les extrémités (mains et pieds).
* **8 caméras et plus** : Le gain de précision devient marginal (quelques millimètres) face à la complexité matérielle (bande passante USB, encodage simultané et temps de calcul).

## 3. Étape A : Installation propre dans VSCode (Windows 11 / Python 3.11)

> **Pourquoi Python 3.11 et Windows 11 standard ?**
> * **Python 3.11 (`cp311-win_amd64`)** : L'équipe OpenSim publie directement des paquets précompilés pour Python 3.11 sur PyPI, permettant d'installer OpenSim 4.6 en une seule commande `pip` sans Conda ni installateur externe.
> * **Windows 10/11 standard (non édition « N »)** : Les paquets OpenCV (`cv2`) pour Windows nécessitent la DLL système `mfplat.dll` (*Media Foundation*), absente sur les éditions Windows « N ».
> * **Chemins sans accents** : Installez Python et vos projets dans des dossiers sans caractères accentués (ex. `D:\GITHUB\markless_kinematics\pose2sim_new`).

Ouvrez votre dossier de travail dans VSCode (`D:\GITHUB\markless_kinematics\pose2sim_new`) puis lancez un terminal PowerShell (`Ctrl + ù`).

### 1. Création et activation de l'environnement virtuel Python 3.11

```powershell
# Vérifier que Python 3.11 est disponible via le lanceur Windows
py -3.11 --version

# Créer et activer l'environnement virtuel .venv311
py -3.11 -m venv .venv311
.\.venv311\Scripts\Activate.ps1
```

### 2. Installation de `pip`, Pose2Sim, OpenCV 4.10 et OpenSim 4.6

```powershell
# 1. Mettre à jour pip
python -m pip install --upgrade pip

# 2. Installer Pose2Sim, OpenSim 4.6 et OpenCV (version stable 4.10.0.84)
python -m pip install pose2sim opensim opencv-python==4.10.0.84 opencv-contrib-python==4.10.0.84

# 3. Accélération GPU (Recommandé si carte NVIDIA)
python -m pip install onnxruntime-gpu
```

**Vérification complète :**

```powershell
python -c "import cv2, opensim, Pose2Sim; print('CV2:', cv2.__version__, '| OpenSim:', opensim.GetVersion())"
```

La console doit afficher `CV2: 4.10.0 | OpenSim: 4.6-...` sans aucune erreur de chargement de DLL.

## 4. Étape B : Arborescence projet et fichier `Config.toml`

Pose2Sim exige une structure de dossiers stricte pour associer chaque vidéo à sa calibration intrinsèque et extrinsèque. Chaque essai (ex. `DEMO`) doit contenir son propre fichier `Config.toml` à sa racine :

```text
pose2sim_new/
├── .venv311/
├── creer_damier.py
├── pose2sim_studio.py
├── run_pipeline.py
└── DEMO/
    ├── Config.toml                  # Paramètres globaux du pipeline (calibration_type = 'calculate')
    ├── calibration/
    │   ├── intrinsics/
    │   │   ├── cam01/               # Vidéo/images du damier filmé devant la caméra 1
    │   │   ├── cam02/               # Vidéo/images du damier filmé devant la caméra 2
    │   │   └── cam03/               # Vidéo/images du damier filmé devant la caméra 3
    │   └── extrinsics/
    │       ├── cam01/               # Vidéo simultanée du damier au sol (caméra 1)
    │       ├── cam02/               # Vidéo simultanée du damier au sol (caméra 2)
    │       └── cam03/               # Vidéo simultanée du damier au sol (caméra 3)
    └── videos/                      # Vidéos de capture de mouvement (cam01.mp4, cam02.mp4...)
```

### Comprendre `participant_height` en mode multi-personnes

* **Mode 1 personne (`multi_person = false`)** : Renseignez la taille exacte du sujet en mètres (ex. `1.75`) pour mettre le squelette `.osim` à l'échelle.
* **Mode plusieurs personnes (`multi_person = true`)** : Vous pouvez soit fournir une liste de tailles (`[1.75, 1.62]`), soit définir `participant_height = 'auto'` afin que Pose2Sim estime automatiquement la stature de chaque sujet détecté à partir de ses marqueurs 3D triangulés. *(Note : la triangulation 3D brute `.trc` reste toujours calibrée dans les vraies dimensions métriques du damier).*

### Script d'initialisation avec interface graphique (`pose2sim_studio.py`)

Enregistrez ce script dans votre dossier de travail et lancez `python pose2sim_studio.py`. Il génère automatiquement l'arborescence complète (`intrinsics/camXX`, `extrinsics/camXX`, `videos`) et préconfigure `Config.toml` en mode `calibration_type = 'calculate'` pour le **damier A3 asymétrique (`[7, 4]` coins internes, `50.0` mm)**, tout en offrant une option d'injection de calibration synthétique (`Calib_test.toml`) pour valider le pipeline 3D avant le tournage de la mire :

```python
import datetime
import re
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
import Pose2Sim


class AppleStyleApp:
    # Palette inspirée de macOS (Human Interface Guidelines - Light Mode)
    BG_MAIN = "#F5F5F7"
    BG_CARD = "#FFFFFF"
    BORDER = "#E5E5EA"
    TEXT_PRIMARY = "#1D1D1F"
    TEXT_SECONDARY = "#86868B"
    ACCENT = "#0071E3"
    ACCENT_HOVER = "#0077ED"
    SEGMENT_BG = "#E5E5EA"
    SUCCESS = "#28CD41"
    CONSOLE_BG = "#1D1D1F"
    CONSOLE_FG = "#F5F5F7"

    # Paramètres par défaut du damier A3 asymétrique (8x5 cases -> 7x4 coins internes, 50.0 mm)
    CHESSBOARD_CORNERS = "[7, 4]"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Pose2Sim — Initialisation de Projet")
        self.root.geometry("560x810")
        self.root.resizable(False, False)
        self.root.configure(bg=self.BG_MAIN)

        # Variables d'état
        self.base_dir = tk.StringVar(value=str(Path.cwd()))
        self.project_name = tk.StringVar(value="Capture_Studio")
        self.num_cams = tk.IntVar(value=3)
        self.square_size_mm = tk.StringVar(value="50.0")
        self.multi_person = tk.BooleanVar(value=True)
        self.height_mode = tk.StringVar(value="auto")
        self.custom_height = tk.StringVar(value="1.75")
        self.pose_mode = tk.StringVar(value="performance")
        self.use_dummy_calib = tk.BooleanVar(value=False)

        self._build_ui()
        self.log("Prêt. Damier A3 configuré ([7, 4] coins internes, 50.0 mm).")

    def _build_ui(self):
        # En-tête
        header = tk.Frame(self.root, bg=self.BG_MAIN)
        header.pack(fill="x", padx=32, pady=(24, 14))

        tk.Label(
            header,
            text="Nouveau Projet Pose2Sim",
            font=("Segoe UI", 20, "bold"),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_MAIN,
        ).pack(anchor="w")

        tk.Label(
            header,
            text="Configurez l'arborescence et le fichier Config.toml en un clic.",
            font=("Segoe UI", 10),
            fg=self.TEXT_SECONDARY,
            bg=self.BG_MAIN,
        ).pack(anchor="w", pady=(2, 0))

        # Carte principale
        card = tk.Frame(
            self.root,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )
        card.pack(fill="x", padx=32, pady=(0, 14))

        inner = tk.Frame(card, bg=self.BG_CARD)
        inner.pack(fill="both", expand=True, padx=24, pady=18)

        # --- SECTION 1 : EMPLACEMENT & NOM ---
        self._section_label(inner, "EMPLACEMENT ET NOM")

        loc_row = tk.Frame(inner, bg=self.BG_CARD)
        loc_row.pack(fill="x", pady=(6, 10))

        tk.Entry(
            loc_row,
            textvariable=self.base_dir,
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg="#F9F9FB",
            relief="flat",
            highlightbackground=self.BORDER,
            highlightthickness=1,
        ).pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

        tk.Button(
            loc_row,
            text="Parcourir…",
            font=("Segoe UI", 9, "bold"),
            fg=self.TEXT_PRIMARY,
            bg="#F2F2F7",
            activebackground="#E5E5EA",
            relief="flat",
            cursor="hand2",
            command=self._choose_folder,
            padx=12,
            pady=5,
        ).pack(side="right")

        name_row = tk.Frame(inner, bg=self.BG_CARD)
        name_row.pack(fill="x", pady=(0, 14))

        tk.Label(
            name_row,
            text="Nom du dossier",
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
        ).pack(side="left")

        tk.Entry(
            name_row,
            textvariable=self.project_name,
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg="#F9F9FB",
            relief="flat",
            highlightbackground=self.BORDER,
            highlightthickness=1,
            width=26,
        ).pack(side="right", ipady=5)

        self._divider(inner)

        # --- SECTION 2 : CAMÉRAS & CALIBRATION DAMIER A3 ---
        self._section_label(inner, "CONFIGURATION MATÉRIELLE & DAMIER A3 ([7, 4])")

        cam_row = tk.Frame(inner, bg=self.BG_CARD)
        cam_row.pack(fill="x", pady=(8, 8))

        tk.Label(
            cam_row,
            text="Nombre de webcams",
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
        ).pack(side="left")

        seg_frame = tk.Frame(cam_row, bg=self.SEGMENT_BG, padx=2, pady=2)
        seg_frame.pack(side="right")

        self.cam_buttons = {}
        for n in range(2, 7):
            btn = tk.Button(
                seg_frame,
                text=str(n),
                font=("Segoe UI", 9, "bold"),
                width=3,
                relief="flat",
                cursor="hand2",
                command=lambda val=n: self._set_cams(val),
            )
            btn.pack(side="left", padx=1)
            self.cam_buttons[n] = btn
        self._refresh_cam_segments()

        square_row = tk.Frame(inner, bg=self.BG_CARD)
        square_row.pack(fill="x", pady=(4, 8))

        tk.Label(
            square_row,
            text="Taille case damier A3 (mm)",
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
        ).pack(side="left")

        tk.Entry(
            square_row,
            textvariable=self.square_size_mm,
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg="#F9F9FB",
            width=8,
            justify="center",
            relief="flat",
            highlightbackground=self.BORDER,
            highlightthickness=1,
        ).pack(side="right", ipady=4)

        calib_row = tk.Frame(inner, bg=self.BG_CARD)
        calib_row.pack(fill="x", pady=(2, 14))

        tk.Checkbutton(
            calib_row,
            text="Injecter une calibration de test (permet la 3D sans vidéos de mire)",
            variable=self.use_dummy_calib,
            font=("Segoe UI", 9),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
            activebackground=self.BG_CARD,
            cursor="hand2",
        ).pack(anchor="w")

        self._divider(inner)

        # --- SECTION 3 : SUJETS & CAPTURE ---
        self._section_label(inner, "SUJETS ET DÉTECTION (RTMPOSE)")

        multi_row = tk.Frame(inner, bg=self.BG_CARD)
        multi_row.pack(fill="x", pady=(8, 8))

        tk.Label(
            multi_row,
            text="Suivi multi-personnes",
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
        ).pack(side="left")

        self.btn_toggle_multi = tk.Button(
            multi_row,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            width=10,
            command=self._toggle_multi,
        )
        self.btn_toggle_multi.pack(side="right")
        self._refresh_multi_button()

        height_row = tk.Frame(inner, bg=self.BG_CARD)
        height_row.pack(fill="x", pady=(4, 8))

        tk.Label(
            height_row,
            text="Taille sujet (m)",
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
        ).pack(side="left")

        right_h = tk.Frame(height_row, bg=self.BG_CARD)
        right_h.pack(side="right")

        self.height_entry = tk.Entry(
            right_h,
            textvariable=self.custom_height,
            font=("Segoe UI", 10),
            width=7,
            justify="center",
            relief="flat",
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )
        self.height_entry.pack(side="right", ipady=4, padx=(6, 0))

        self.btn_height_mode = tk.Button(
            right_h,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            width=10,
            command=self._toggle_height_mode,
        )
        self.btn_height_mode.pack(side="right")
        self._refresh_height_ui()

        mode_row = tk.Frame(inner, bg=self.BG_CARD)
        mode_row.pack(fill="x", pady=(4, 2))

        tk.Label(
            mode_row,
            text="Précision RTMPose",
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
        ).pack(side="left")

        mode_seg = tk.Frame(mode_row, bg=self.SEGMENT_BG, padx=2, pady=2)
        mode_seg.pack(side="right")

        self.mode_buttons = {}
        for label, val in [("Rapide", "lightweight"), ("Équilibré", "balanced"), ("Précis", "performance")]:
            b = tk.Button(
                mode_seg,
                text=label,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                cursor="hand2",
                padx=8,
                command=lambda v=val: self._set_pose_mode(v),
            )
            b.pack(side="left", padx=1)
            self.mode_buttons[val] = b
        self._refresh_mode_segments()

        # --- BARRE D'ACTION ---
        action_bar = tk.Frame(self.root, bg=self.BG_MAIN)
        action_bar.pack(fill="x", padx=32, pady=(0, 12))

        tk.Button(
            action_bar,
            text="Effacer la console",
            font=("Segoe UI", 9),
            fg=self.TEXT_SECONDARY,
            bg=self.BG_MAIN,
            activebackground=self.BG_MAIN,
            relief="flat",
            cursor="hand2",
            command=self._clear_console,
        ).pack(side="left")

        tk.Button(
            action_bar,
            text="Générer le projet",
            font=("Segoe UI", 10, "bold"),
            fg="#FFFFFF",
            bg=self.ACCENT,
            activebackground=self.ACCENT_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=7,
            command=self._generate_project,
        ).pack(side="right")

        # --- CONSOLE INTÉGRÉE ---
        console_frame = tk.Frame(
            self.root,
            bg=self.CONSOLE_BG,
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )
        console_frame.pack(fill="both", expand=True, padx=32, pady=(0, 24))

        self.console = tk.Text(
            console_frame,
            font=("Consolas", 9),
            bg=self.CONSOLE_BG,
            fg=self.CONSOLE_FG,
            relief="flat",
            wrap="word",
            padx=12,
            pady=10,
            state="disabled",
        )
        self.console.pack(side="left", fill="both", expand=True)

        # Tags de coloration des logs
        self.console.tag_configure("info", foreground="#F5F5F7")
        self.console.tag_configure("success", foreground="#30D158")
        self.console.tag_configure("warning", foreground="#FF9F0A")
        self.console.tag_configure("error", foreground="#FF453A")
        self.console.tag_configure("muted", foreground="#8E8E93")

    # --- Helpers Console & UI ---
    def log(self, message: str, level: str = "info"):
        horodatage = datetime.datetime.now().strftime("%H:%M:%S")
        self.console.configure(state="normal")
        self.console.insert("end", f"[{horodatage}] ", "muted")
        self.console.insert("end", f"{message}\n", level)
        self.console.see("end")
        self.console.configure(state="disabled")

    def _clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    def _section_label(self, parent, text):
        tk.Label(
            parent,
            text=text,
            font=("Segoe UI", 8, "bold"),
            fg=self.TEXT_SECONDARY,
            bg=self.BG_CARD,
        ).pack(anchor="w")

    def _divider(self, parent):
        tk.Frame(parent, bg=self.BORDER, height=1).pack(fill="x", pady=(0, 12))

    def _choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.base_dir.get())
        if folder:
            self.base_dir.set(folder)
            self.log(f"Répertoire sélectionné : {folder}")

    def _set_cams(self, val):
        self.num_cams.set(val)
        self._refresh_cam_segments()

    def _refresh_cam_segments(self):
        current = self.num_cams.get()
        for n, btn in self.cam_buttons.items():
            if n == current:
                btn.configure(bg=self.BG_CARD, fg=self.TEXT_PRIMARY)
            else:
                btn.configure(bg=self.SEGMENT_BG, fg=self.TEXT_SECONDARY)

    def _toggle_multi(self):
        self.multi_person.set(not self.multi_person.get())
        if self.multi_person.get():
            self.height_mode.set("auto")
        self._refresh_multi_button()
        self._refresh_height_ui()

    def _refresh_multi_button(self):
        if self.multi_person.get():
            self.btn_toggle_multi.configure(text="Activé", bg=self.SUCCESS, fg="#FFFFFF")
        else:
            self.btn_toggle_multi.configure(text="1 personne", bg="#E5E5EA", fg=self.TEXT_PRIMARY)

    def _toggle_height_mode(self):
        self.height_mode.set("custom" if self.height_mode.get() == "auto" else "auto")
        self._refresh_height_ui()

    def _refresh_height_ui(self):
        if self.height_mode.get() == "auto":
            self.btn_height_mode.configure(text="Auto", bg=self.ACCENT, fg="#FFFFFF")
            self.height_entry.configure(state="disabled", bg="#F2F2F7")
        else:
            self.btn_height_mode.configure(text="Manuelle", bg="#E5E5EA", fg=self.TEXT_PRIMARY)
            self.height_entry.configure(state="normal", bg="#FFFFFF")

    def _set_pose_mode(self, val):
        self.pose_mode.set(val)
        self._refresh_mode_segments()

    def _refresh_mode_segments(self):
        current = self.pose_mode.get()
        for val, btn in self.mode_buttons.items():
            if val == current:
                btn.configure(bg=self.BG_CARD, fg=self.TEXT_PRIMARY)
            else:
                btn.configure(bg=self.SEGMENT_BG, fg=self.TEXT_SECONDARY)

    # --- Helper remplacement ciblé TOML ---
    def _set_toml_key(self, content: str, key: str, value: str, section: str = None) -> str:
        """Remplace la valeur d'une clé TOML, optionnellement restreinte à une section [section]."""
        lines = content.splitlines(keepends=True)
        in_target_section = section is None
        pattern = re.compile(rf"^(\s*{re.escape(key)}\s*=\s*)([^#\r\n]+)(.*)$")

        for idx, line in enumerate(lines):
            stripped = line.strip()
            if section is not None and stripped.startswith("[") and stripped.endswith("]"):
                in_target_section = (stripped == f"[{section}]")
            if in_target_section:
                match = pattern.match(line)
                if match:
                    prefix, _, comment = match.groups()
                    newline = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
                    lines[idx] = f"{prefix}{value} {comment.rstrip()}{newline}"
                    break
        return "".join(lines)

    # --- Logique de création / mise à jour ---
    def _generate_project(self):
        nom = self.project_name.get().strip()
        if not nom:
            self.log("Erreur : veuillez saisir un nom de dossier projet.", "error")
            return

        project_dir = Path(self.base_dir.get()) / nom
        num_cams = self.num_cams.get()
        pose2sim_pkg = Path(Pose2Sim.__file__).parent

        try:
            sq_size = float(self.square_size_mm.get().replace(",", "."))
            if sq_size <= 0:
                raise ValueError
            sq_size_str = f"{sq_size:.1f}"
        except ValueError:
            self.log("Erreur : la taille de case du damier doit être un nombre positif en mm (ex: 50.0).", "error")
            return

        if self.height_mode.get() == "auto":
            height_val = "'auto'"
        else:
            try:
                h = float(self.custom_height.get().replace(",", "."))
                height_val = str(h)
            except ValueError:
                self.log("Erreur : la taille doit être un nombre en mètres (ex: 1.75).", "error")
                return

        try:
            self.log(f"Initialisation du projet '{nom}' ({num_cams} caméras)...")

            # 1. Création de l'arborescence complète (intrinsics/camXX et extrinsics/camXX)
            dossiers = [project_dir / "videos"]
            for i in range(1, num_cams + 1):
                dossiers.append(project_dir / "calibration" / "intrinsics" / f"cam{i:02d}")
                dossiers.append(project_dir / "calibration" / "extrinsics" / f"cam{i:02d}")

            for d in dossiers:
                d.mkdir(parents=True, exist_ok=True)
            self.log(f"Arborescence créée : intrinsics/cam01..cam{num_cams:02d}, extrinsics/cam01..cam{num_cams:02d} et videos.")

            # 2. Copie du Config.toml de référence
            config_dest = project_dir / "Config.toml"
            demo_dir = pose2sim_pkg / "Demo_SinglePerson"
            if not config_dest.exists():
                demo_config = demo_dir / "Config.toml"
                if not demo_config.exists():
                    raise FileNotFoundError("Modèle Config.toml introuvable dans le paquet Pose2Sim.")
                shutil.copy(demo_config, config_dest)
                self.log("Fichier Config.toml créé à partir du modèle Pose2Sim.")
            else:
                self.log("Fichier Config.toml existant détecté : mise à jour des paramètres.")

            # 3. Mise à jour des paramètres TOML (compatibles damier A3 8x5 -> [7, 4] coins, 50.0 mm)
            contenu = config_dest.read_text(encoding="utf-8")

            modifications = [
                # Projet
                ("multi_person", "true" if self.multi_person.get() else "false", "project"),
                ("participant_height", height_val, "project"),
                ("participant_mass", "70.0", "project"),
                # Calibration générale
                ("calibration_type", "'calculate'", "calibration"),
                # Calibration intrinsèque (damier A3)
                ("show_detection_intrinsics", "true", "calibration.calculate.intrinsics"),
                ("intrinsics_extension", "'mp4'", "calibration.calculate.intrinsics"),
                ("intrinsics_corners_nb", self.CHESSBOARD_CORNERS, "calibration.calculate.intrinsics"),
                ("intrinsics_square_size", sq_size_str, "calibration.calculate.intrinsics"),
                # Calibration extrinsèque (damier A3)
                ("calculate_extrinsics", "true", "calibration.calculate.extrinsics"),
                ("extrinsics_method", "'board'", "calibration.calculate.extrinsics"),
                ("show_reprojection_error", "true", "calibration.calculate.extrinsics"),
                ("extrinsics_extension", "'mp4'", "calibration.calculate.extrinsics"),
                ("extrinsics_corners_nb", self.CHESSBOARD_CORNERS, "calibration.calculate.extrinsics"),
                ("extrinsics_square_size", sq_size_str, "calibration.calculate.extrinsics"),
                # Détection de pose
                ("pose_framework", "'rtmlib'", "pose"),
                ("pose_model", "'Body_with_feet'", "pose"),
                ("mode", f"'{self.pose_mode.get()}'", "pose"),
                # Synchronisation & Triangulation
                ("synchronization_gui", "true", "synchronization"),
                ("approx_time_max_sync", "5.0", "synchronization"),
                ("reproj_error_threshold_triangulation", "15", "triangulation"),
                ("min_cameras_for_triangulation", str(min(2, num_cams)), "triangulation"),
            ]

            for cle, val, section in modifications:
                contenu = self._set_toml_key(contenu, cle, val, section=section)

            config_dest.write_text(contenu, encoding="utf-8")

            # 4. Optionnel : injection d'une calibration de test pour valider le pipeline 3D sans mire
            if self.use_dummy_calib.get():
                demo_calib_files = list((demo_dir / "calibration").rglob("*.toml"))
                if demo_calib_files:
                    dest_calib = project_dir / "calibration" / demo_calib_files[0].name
                    shutil.copy(demo_calib_files[0], dest_calib)
                    self.log(f"Calibration de démonstration copiée ({dest_calib.name}).", "success")
                else:
                    dest_calib = project_dir / "calibration" / "Calib_test.toml"
                    calib_blocks = []
                    for i in range(1, num_cams + 1):
                        tx = (i - 1) * 1.5
                        calib_blocks.append(
                            f"[cam_{i:02d}]\n"
                            f'name = "cam{i:02d}"\n'
                            f"size = [1920.0, 1080.0]\n"
                            f"matrix = [[1000.0, 0.0, 960.0], [0.0, 1000.0, 540.0], [0.0, 0.0, 1.0]]\n"
                            f"distortions = [0.0, 0.0, 0.0, 0.0]\n"
                            f"rotation = [0.0, 0.0, 0.0]\n"
                            f"translation = [{tx}, 0.0, 3.0]\n"
                            f"fisheye = false\n"
                        )
                    calib_blocks.append("[metadata]\nadjusted = false\nerror = 0.0\n")
                    dest_calib.write_text("\n".join(calib_blocks), encoding="utf-8")
                    self.log(
                        f"Aucun .toml dans Pose2Sim : calibration synthétique générée ({dest_calib.name}).",
                        "warning",
                    )

            self.log(
                f"Config.toml sauvegardé (damier A3={self.CHESSBOARD_CORNERS}, case={sq_size_str} mm, "
                f"multi_person={self.multi_person.get()}, mode='{self.pose_mode.get()}').",
                "success",
            )
            self.log(f"Chemin complet : {project_dir.resolve()}", "success")

        except Exception as e:
            self.log(f"Échec de l'opération : {e}", "error")


if __name__ == "__main__":
    root = tk.Tk()
    app = AppleStyleApp(root)
    root.mainloop()
```

## 5. Étape C : Consignes de tournage, Calibration & Outils de capture

### 1. Génération du damier asymétrique format A3 (marges 1 cm, échelle 1:1)

Un damier asymétrique possède un côté pair et un côté impair (**8×5 cases**, soit **7×4 coins internes**) afin d'éviter toute ambiguïté d'orientation ($180^\circ$) lors du calcul du repère 3D. Sur une feuille **A3 paysage (`420 × 297 mm`)** avec **10 mm (1 cm) de marge** sur les quatre côtés, chaque case mesure exactement **`50.0 mm`**, offrant une excellente visibilité même à 3 ou 4 mètres des caméras.

Exécutez ce script (`python creer_damier.py`) pour générer le fichier PDF A3 centré :

```python
import matplotlib.pyplot as plt
import numpy as np

# Configuration du damier asymétrique (8x5 cases -> 7x4 coins internes)
CASES_X = 8
CASES_Y = 5

# Dimensions de la page A3 paysage et marges (en mm)
PAGE_LARGEUR_MM = 420.0
PAGE_HAUTEUR_MM = 297.0
MARGE_MM = 10.0  # 1 cm (haut, bas, gauche, droite)

# Calcul automatique de la taille maximale d'une case respectant les marges
zone_utile_x = PAGE_LARGEUR_MM - 2 * MARGE_MM
zone_utile_y = PAGE_HAUTEUR_MM - 2 * MARGE_MM
TAILLE_CASE_MM = min(zone_utile_x / CASES_X, zone_utile_y / CASES_Y)  # 50.0 mm pour 8x5 sur A3

# Dimensions réelles du damier
damier_largeur_mm = CASES_X * TAILLE_CASE_MM
damier_hauteur_mm = CASES_Y * TAILLE_CASE_MM

# Création de la grille binaire
damier = np.indices((CASES_Y, CASES_X)).sum(axis=0) % 2

# Création de la figure aux dimensions exactes du format A3 (en pouces)
fig = plt.figure(figsize=(PAGE_LARGEUR_MM / 25.4, PAGE_HAUTEUR_MM / 25.4), dpi=300)

# Positionnement centré sur la page A3 (en proportions normalisées [0..1])
left = ((PAGE_LARGEUR_MM - damier_largeur_mm) / 2.0) / PAGE_LARGEUR_MM
bottom = ((PAGE_HAUTEUR_MM - damier_hauteur_mm) / 2.0) / PAGE_HAUTEUR_MM
width = damier_largeur_mm / PAGE_LARGEUR_MM
height = damier_hauteur_mm / PAGE_HAUTEUR_MM

ax = fig.add_axes([left, bottom, width, height])
ax.imshow(damier, cmap="gray", interpolation="nearest")
ax.axis("off")

nom_fichier = f"damier_A3_asymetrique_{CASES_X-1}x{CASES_Y-1}_{TAILLE_CASE_MM:.1f}mm.pdf"
fig.savefig(nom_fichier, format="pdf")

print(f"PDF A3 généré : {nom_fichier}")
print(f"Dimensions damier : {damier_largeur_mm:.1f} x {damier_hauteur_mm:.1f} mm")
print(
    f"Marges réelles : gauche/droite = {(PAGE_LARGEUR_MM - damier_largeur_mm)/2:.1f} mm | "
    f"haut/bas = {(PAGE_HAUTEUR_MM - damier_hauteur_mm)/2:.1f} mm"
)
print(
    f"Rappel Config.toml -> intrinsics_corners_nb = [{CASES_X-1}, {CASES_Y-1}] | "
    f"intrinsics_square_size = {TAILLE_CASE_MM:.1f}"
)
```

**Règles d'impression et montage :**

* Imprimez sur papier **A3 Paysage** à **100 % (« Taille réelle »)** sans mise à l'échelle automatique (décochez *« Ajuster à la zone d'impression »*).
* Mesurez une case au réglet : reportez la dimension exacte (ex. `50.0` mm) dans `pose2sim_studio.py` ou directement dans `Config.toml` (`intrinsics_square_size` et `extrinsics_square_size`).
* Collez la feuille sur un support **parfaitement plan et rigide** (planche de bois, carton plume épais ou plexiglas).

### 2. Placement et hauteur des caméras

* **Configuration idéale (1,80 m à 2,30 m)** : Placez les caméras légèrement au-dessus de la tête des sujets, inclinées vers le bas ($15^\circ$ à $25^\circ$) vers le centre de la zone. Cela limite fortement les masquages entre personnes et les auto-occlusions des bras.
* **Configuration à hauteur basse (0,80 m à 1,20 m)** : Tout à fait exploitable en intérieur sous plafond bas ou sur trépieds standards, avec deux précautions :
  1. **Recul suffisant** : Éloignez les caméras d'au moins `3,0 m` à `3,5 m` du centre pour ne pas couper la tête ni les mains lorsque le sujet lève les bras.
  2. **Répartition angulaire ouverte** : Disposez les caméras tout autour de la zone ($360^\circ$) pour éviter qu'un sujet ne masque complètement un autre sujet placé derrière lui.
* **Compromis recommandé** : Si vous avez 4 ou 5 caméras, placez-en 2 en hauteur (étagère, meuble ou perche à \~1,80 m – 2,00 m) et les autres à 1,00 m – 1,20 m pour bénéficier à la fois d'une vue dégagée sur le haut du corps et d'une lecture précise des appuis au sol.

### 3. Protocole de prise de vue (Calibration & Capture)

1. **Verrouillage optique et colorimétrique (dans OBS Studio $\rightarrow$ Propriétés de la webcam $\rightarrow$ Configurer la vidéo)** :
   * **Onglet `Contrôle de la caméra`** : Décochez **Automatique** sur **Exposition** et fixez une valeur manuelle (ex. `-6`) pour garantir un framerate stable sans flou de mouvement. Vérifiez que **Concentration** (*Focus*) est également verrouillé ou à focale fixe (grisé sur les webcams sans moteur d'autofocus).
   * **Onglet `Amp proc vidéo`** : Décochez **Automatique** sur **Balance des blancs** (ex. `4600` K), conservez les réglages neutres (`Luminosité = 0`, `Contraste = 0`, `Netteté = 3`, `Gamma = 125`) et réglez la **Fréquence du courant (anti scintillement)** sur **`50 Hz`** (réseau électrique européen) pour éviter les bandes noires sous éclairage artificiel.
   * *Note :* Windows réinitialise souvent ces paramètres au redémarrage du PC ; vérifiez-les rapidement avant chaque session.
2. **Calibration intrinsèque (1 vidéo par caméra)** : Filmez le damier en mouvement devant chaque caméra séparément pendant 15–20 secondes en couvrant tout le champ de vision (centre, bords, inclinaisons variées et distances proches/éloignées). Placez chaque fichier dans `calibration/intrinsics/camXX/`.
3. **Calibration extrinsèque (les** $N$ **caméras simultanément)** : Posez le damier à plat au sol (ou sur un support fixe) au centre de l'espace, visible simultanément par toutes les caméras. Filmez 3 secondes. **Ne déplacez plus aucune caméra après cette étape.** Placez chaque vidéo dans son sous-dossier respectif `calibration/extrinsics/camXX/` (ex. `calibration/extrinsics/cam01/cam01.mp4`).
4. **Capture du mouvement et synchronisation** : Démarrez l'enregistrement sur toutes les caméras. Demandez aux acteurs d'effectuer un **saut vertical franc** (ou un mouvement rapide de bras de haut en bas) dès le début de la prise pour créer un pic de vitesse net, puis réalisez la scène. Placez les vidéos finales dans `videos/` (`cam01.mp4`, `cam02.mp4`, etc.).

### 4. Outils gratuits pour l'enregistrement multi-caméras (PC & Mac)

#### Méthode A : OBS Studio + Plugin « Source Record » (Recommandée — Windows & macOS)

Permet d'enregistrer chaque webcam dans un fichier `.mp4` séparé sans créer la vidéo mosaïque globale d'OBS :

1. Téléchargez [obsproject.com/fr/download](https://obsproject.com/fr/download) et installez **OBS Studio**.
2. Ajoutez le plugin gratuit **Source Record** (par Exeldro, dépôt officiel : [github.com/exeldro/obs-source-record](https://github.com/exeldro/obs-source-record)). Sur la page de téléchargement [obsproject.com/forum/resources/source-record.1285/download](https://obsproject.com/forum/resources/source-record.1285/download), choisissez l'installateur, décompressez et installez-le. Démarrez OBS Studio et vérifiez dans **Outils > Gestionnaire de plugins** que `Source Record` est bien présent.
3. Ajoutez chaque webcam dans **Sources** (`Périphérique de capture vidéo`), fixez la résolution (`1920x1080`) et le framerate (`30 FPS`), puis appliquez le verrouillage matériel via **Configurer la vidéo** (voir section 5.3.1 ci-dessus : `Exposition = -6`, `Balance des blancs` manuelle, `50 Hz`).
4. Sur chaque source caméra (`cam1`, `cam2`, `cam3`...), faites **Clic droit** $\rightarrow$ **Filtres** $\rightarrow$ **`+`** $\rightarrow$ **Source Record** :
   * **Record Mode** : `Always` *(indispensable pour déclencher via raccourci sans enregistrer la mosaïque principale)*
   * **Path** : Dossier cible (`videos/` ou `calibration/extrinsics/camXX/`)
   * **Filename Formatting** : `cam01` *(doit être unique sur chaque source : `cam02`, `cam03`, etc.)*
   * **Format** : `mp4`
   * **Custom Output (FFmpeg)** : Laissez **décoché**
   * **Video Encoder** : `Hardware (NVENC, H.264)` (avec pré-réglage `P1` ou `P3` et `Passe unique` pour éviter de saturer le GPU sur 3+ flux simultanés) ou `Apple VT H264` sur Mac.
   * *Vérifiez que l'icône en forme d'œil à gauche du filtre est allumée et que chaque source caméra est visible dans la scène.*
5. **Configurer les raccourcis clavier pour éviter d'enregistrer la mosaïque** :
   * Ouvrez **Fichier > Paramètres > Raccourcis clavier** dans OBS.
   * Pour chaque source caméra (`cam1`, `cam2`, `cam3`...), assignez une même touche de démarrage (ex. `F9`) sur **`Source Record Enable *`** et une touche d'arrêt (ex. `F10`) sur **`Source Record Disable *`**.
   * *Note :* OBS affiche un triangle d'avertissement jaune indiquant que la même touche est partagée entre plusieurs sources — c'est normal et souhaité pour synchroniser le déclenchement.
   * Cliquez sur **Appliquer** puis **OK**. Depuis la fenêtre principale d'OBS, appuyez sur `F9` pour lancer simultanément les enregistrements séparés, puis `F10` pour les arrêter.

#### Méthode B : Instances multiples d'OBS (Sans plugin — Windows & macOS)

Ouvrez manuellement 3 instances d'OBS Studio ou lancez dans le terminal autant de fenêtres OBS indépendantes que de caméras via le terminal (ici 3) :

* **Windows (PowerShell)** :

  ```powershell
  1..3 | ForEach-Object { Start-Process "C:\Program Files\obs-studio\bin\64bit\obs64.exe" -WorkingDirectory "C:\Program Files\obs-studio\bin\64bit" -ArgumentList "--multi" }
  ```

* **macOS (Terminal)** :

  ```bash
  for i in {1..3}; do open -n -a OBS --args --multi; done
  ```

#### Méthode C : FFmpeg en ligne de commande (Léger, sans interface — Windows & macOS)

Idéal pour économiser les ressources GPU lors de l'enregistrement de 4 à 6 flux simultanés :

1. **Lister les webcams disponibles** :
   * Windows : `ffmpeg -hide_banner -list_devices true -f dshow -i dummy 2>&1 | Select-String -Pattern "\(video\)" -Context 0,1 | Where-Object { $_.Context.PostContext -match "device_pnp" } | ForEach-Object { [PSCustomObject]@{ Camera = ($_.Line -replace '^.*"([^"]+)".*$', '$1'); ID = ($_.Context.PostContext[0] -replace '^.*"([^"]+)"', '$1') } } | Format-Table -AutoSize -Wrap`
   * macOS : `ffmpeg -f avfoundation -list_devices true -i ""`
   * Ou utiliser le script python `list_webcams.py` :

   ```python
   import re
   import subprocess
   
   cmd = ["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"]
   res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
   
   lignes = res.stderr.splitlines()
   cameras = []
   
   for i, ligne in enumerate(lignes):
       if "(video)" in ligne and i + 1 < len(lignes):
           alt_ligne = lignes[i + 1]
           # Ne conserve que les périphériques matériels USB (exclut Meta Quest / logiciels virtuels)
           if "@device_pnp_" in alt_ligne:
               nom = re.search(r'"([^"]+)"', ligne).group(1)
               alt_id = re.search(r'"([^"]+)"', alt_ligne).group(1)
               cameras.append((nom, alt_id))
   
   print(f"\n{len(cameras)} webcam(s) physique(s) détectée(s) :\n")
   for idx, (nom, alt_id) in enumerate(cameras, start=1):
       print(f"cam{idx:02d} : {nom}")
       print(f"   ID : {alt_id}\n")
   ```

2. **Lancer l'enregistrement simultané sous Windows (PowerShell)** :

   ```powershell
   Start-Process ffmpeg -ArgumentList '-f dshow -video_size 1920x1080 -framerate 30 -i video="Nom Webcam 1" -c:v libx264 -preset ultrafast -crf 20 cam01.mp4'
   Start-Process ffmpeg -ArgumentList '-f dshow -video_size 1920x1080 -framerate 30 -i video="Nom Webcam 2" -c:v libx264 -preset ultrafast -crf 20 cam02.mp4'
   Start-Process ffmpeg -ArgumentList '-f dshow -video_size 1920x1080 -framerate 30 -i video="Nom Webcam 3" -c:v libx264 -preset ultrafast -crf 20 cam03.mp4'
   ```

## 6. Étape D : Intégration d'OpenSim 4.6 sans Conda

**OpenSim** est le moteur de simulation biomécanique utilisé par Pose2Sim à la fin du pipeline pour :

1. **Mettre à l'échelle (Scaling)** un squelette humain anatomique générique aux proportions de chaque acteur (export **`.osim`**).
2. **Calculer la cinématique inverse (Inverse Kinematics)** : déduire les angles articulaires réalistes (flexion, rotation, abduction) respectant les contraintes mécaniques des os et articulations à partir des marqueurs 3D (export **`.mot`**).

*(Note : Si vous n'avez besoin que du nuage de points 3D `.trc` brut, cette étape est facultative).*

### Installation directe via `pip` (Python 3.11)

Grâce à **Python 3.11**, OpenSim 4.6 s'installe directement dans votre environnement virtuel `.venv311` sans avoir besoin de Conda ni de télécharger l'installateur complet sur SimTK :

```powershell
# 1. Activer l'environnement virtuel Python 3.11
.\.venv311\Scripts\Activate.ps1

# 2. Installer OpenSim 4.6 via PyPI
python -m pip install opensim
```

**Vérification complète :**

```powershell
python -c "import cv2, opensim, Pose2Sim; print('CV2:', cv2.__version__, '| OpenSim:', opensim.GetVersion())"
```

La console doit afficher `CV2: 4.10.0 | OpenSim: 4.6-...` sans erreur `DLL load failed`.

*(Optionnel : Si vous souhaitez ouvrir manuellement vos squelettes `.osim` et animations `.mot` dans l'interface graphique autonome d'OpenSim, vous pouvez télécharger gratuitement l'installateur `OpenSim-4.6-win64.exe` après création d'un compte sur [simtk.org/frs/?group_id=91](https://simtk.org/frs/?group_id=91)).*

## 7. Étape E : Exécution complète du pipeline Pose2Sim

Une fois vos vidéos placées dans `calibration/intrinsics/camXX/`, `calibration/extrinsics/camXX/` et `videos/`, créez le script **`run_pipeline.py`** dans le dossier racine `pose2sim_new/` (au-dessus de votre dossier d'essai `DEMO/`).

### Script d'exécution complet (`run_pipeline.py`)

> **Important :**
> * Pose2Sim recherche `Config.toml` dans le répertoire courant (`os.getcwd()`). Ne mettez pas de `os.chdir()` pointant vers le dossier parent des scripts : placez-vous dans le dossier d'essai (`cd .\DEMO`) avant de lancer `python ..\run_pipeline.py`.
> * **Test sans vidéos de mire :** Si vous avez coché l'option *« Injecter une calibration de test »* dans `pose2sim_studio.py`, le fichier `calibration/Calib_test.toml` est déjà présent. Commentez alors temporairement la ligne `# Pose2Sim.calibration()` ci-dessous pour exécuter directement les étapes 2 à 6.

```python
import os
from Pose2Sim import Pose2Sim

# 1. Vérifier que le terminal est bien placé dans le dossier contenant Config.toml (ex. DEMO/)
print(f"Démarrage du pipeline Pose2Sim dans : {os.getcwd()}\n")
if not os.path.isfile("Config.toml"):
    raise FileNotFoundError(
        f"Config.toml introuvable dans {os.getcwd()}. "
        "Placez-vous dans le dossier du projet (ex: cd .\\DEMO) avant de lancer le script."
    )

# 2. Calibration intrinsèque et extrinsèque des caméras
# Génère calibration/Calib_board.toml (vérifiez que l'erreur de reprojection est < 1-2 px)
# (À commenter si vous utilisez la calibration synthétique Calib_test.toml)
print("--- [1/6] Calibration des caméras ---")
Pose2Sim.calibration()

# 3. Détection de pose 2D sur toutes les vidéos (via RTMPose / rtmlib)
# Génère le dossier pose/ contenant les fichiers JSON de points clés 2D
print("\n--- [2/6] Estimation de pose 2D (RTMPose) ---")
Pose2Sim.poseEstimation()

# 4. Synchronisation temporelle logicielle des caméras
# Détecte le pic de vitesse verticale (ex. saut) et aligne les flux vidéo
print("\n--- [3/6] Synchronisation des caméras ---")
Pose2Sim.synchronization()

# 5. Association des personnes (si multi_person = true) et Triangulation 3D
# Génère le dossier pose-3d/ contenant les trajectoires 3D métriques au format .trc
print("\n--- [4/6] Association multi-caméras & Triangulation 3D (.trc) ---")
Pose2Sim.personAssociation()
Pose2Sim.triangulation()

# 6. Augmentation des marqueurs anatomiques (réseau de neurones LSTM)
# Ajoute 43 marqueurs anatomiques virtuels pour stabiliser le squelette OpenSim
print("\n--- [5/6] Augmentation des marqueurs anatomiques ---")
Pose2Sim.markerAugmentation()

# 7. Mise à l'échelle du squelette (.osim) et Cinématique inverse (.mot) via OpenSim 4.6
print("\n--- [6/6] Mise à l'échelle et Cinématique inverse (OpenSim) ---")
Pose2Sim.kinematics()

print("\nPipeline terminé avec succès ! Fichiers .trc, .osim et .mot générés dans le dossier projet.")
```

### Lancement et contrôle qualité des résultats

Exécutez le script depuis le dossier de votre essai (`DEMO/`) dans le terminal VSCode :

```powershell
cd D:\GITHUB\markless_kinematics\pose2sim_new\DEMO
python ..\run_pipeline.py
```

**Points de contrôle à chaque étape :**

* **Calibration (`Calib_*.toml`)** : L'erreur moyenne de reprojection affichée dans la console doit idéalement être **inférieure à `1.5 pixels`**. Si elle dépasse `3 pixels`, refilmez le damier en couvrant mieux les bords de l'image.
* **Synchronisation** : Si `synchronization_gui = true` dans `Config.toml`, une fenêtre graphique s'ouvre pour vous permettre de valider ou d'ajuster visuellement le décalage d'images (*frame offset*) entre vos caméras.
* **Résultats finaux (`kinematics/`)** : Vous obtenez le modèle squelettique **`*.osim`** et son animation **`*.mot`** (vérifiez que l'erreur RMS des marqueurs reste **< 2–3 cm**), directement visualisables dans l'interface graphique d'**OpenSim 4.6** (`File > Open Model` puis `File > Load Motion`) ou importables dans **Blender** via l'add-on *Pose2Sim Blender*.