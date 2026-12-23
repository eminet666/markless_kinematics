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

    # Paramètres fixes du damier A3 asymétrique (8x5 cases -> 7x4 coins internes, 50.0 mm)
    CHESSBOARD_CORNERS = "[7, 4]"
    SQUARE_SIZE_MM = "50.0"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Pose2Sim — Initialisation de Projet")
        self.root.geometry("580x815")
        self.root.resizable(False, False)
        self.root.configure(bg=self.BG_MAIN)

        # Variables d'état
        self.base_dir = tk.StringVar(value=str(Path.cwd()))
        self.project_name = tk.StringVar(value="")
        self.num_cams = tk.IntVar(value=3)
        self.pc_topology = tk.StringVar(value="multi_pc")  # "single_pc" ou "multi_pc"
        self.multi_person = tk.BooleanVar(value=True)
        self.height_mode = tk.StringVar(value="auto")
        self.custom_height = tk.StringVar(value="1.75")
        self.pose_mode = tk.StringVar(value="performance")
        self.use_dummy_calib = tk.BooleanVar(value=False)

        self._build_ui()
        self.log("Prêt. Renseignez le nom du dossier puis cliquez sur « Générer le projet ».")

    def _build_ui(self):
        # En-tête
        header = tk.Frame(self.root, bg=self.BG_MAIN)
        header.pack(fill="x", padx=32, pady=(22, 12))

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

        entry_name = tk.Entry(
            name_row,
            textvariable=self.project_name,
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg="#F9F9FB",
            relief="flat",
            highlightbackground=self.BORDER,
            highlightthickness=1,
            width=26,
        )
        entry_name.pack(side="right", ipady=5)
        entry_name.focus_set()

        self._divider(inner)

        # --- SECTION 2 : ARCHITECTURE & CAMÉRAS ---
        self._section_label(inner, "ARCHITECTURE MATÉRIELLE & CALIBRATION")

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

        topo_row = tk.Frame(inner, bg=self.BG_CARD)
        topo_row.pack(fill="x", pady=(4, 8))

        tk.Label(
            topo_row,
            text="Répartition des postes",
            font=("Segoe UI", 10),
            fg=self.TEXT_PRIMARY,
            bg=self.BG_CARD,
        ).pack(side="left")

        topo_seg = tk.Frame(topo_row, bg=self.SEGMENT_BG, padx=2, pady=2)
        topo_seg.pack(side="right")

        self.topo_buttons = {}
        for label, val in [("1 seul PC", "single_pc"), ("1 PC / caméra", "multi_pc")]:
            b = tk.Button(
                topo_seg,
                text=label,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                cursor="hand2",
                padx=10,
                command=lambda v=val: self._set_topology(v),
            )
            b.pack(side="left", padx=1)
            self.topo_buttons[val] = b
        self._refresh_topo_segments()

        calib_row = tk.Frame(inner, bg=self.BG_CARD)
        calib_row.pack(fill="x", pady=(4, 14))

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
        console_frame.pack(fill="both", expand=True, padx=32, pady=(0, 22))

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

    def _set_topology(self, val):
        self.pc_topology.set(val)
        self._refresh_topo_segments()

    def _refresh_topo_segments(self):
        current = self.pc_topology.get()
        for val, btn in self.topo_buttons.items():
            if val == current:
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
            self.log("Erreur : veuillez saisir un nom de dossier projet avant de générer.", "error")
            return

        project_dir = Path(self.base_dir.get()) / nom
        num_cams = self.num_cams.get()
        is_multi_pc = self.pc_topology.get() == "multi_pc"
        pose2sim_pkg = Path(Pose2Sim.__file__).parent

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
            mode_label = f"{num_cams} PC (1 par caméra)" if is_multi_pc else f"1 PC ({num_cams} caméras)"
            self.log(f"Initialisation du projet '{nom}' — Architecture : {mode_label}...")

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

            # 3. Mise à jour des paramètres TOML (damier A3 8x5 -> [7, 4] coins, 50.0 mm)
            contenu = config_dest.read_text(encoding="utf-8")
            max_sync_delay = "20.0" if is_multi_pc else "5.0"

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
                ("intrinsics_square_size", self.SQUARE_SIZE_MM, "calibration.calculate.intrinsics"),
                # Calibration extrinsèque (damier A3)
                ("calculate_extrinsics", "true", "calibration.calculate.extrinsics"),
                ("extrinsics_method", "'board'", "calibration.calculate.extrinsics"),
                ("show_reprojection_error", "true", "calibration.calculate.extrinsics"),
                ("extrinsics_extension", "'mp4'", "calibration.calculate.extrinsics"),
                ("extrinsics_corners_nb", self.CHESSBOARD_CORNERS, "calibration.calculate.extrinsics"),
                ("extrinsics_square_size", self.SQUARE_SIZE_MM, "calibration.calculate.extrinsics"),
                # Détection de pose
                ("pose_framework", "'rtmlib'", "pose"),
                ("pose_model", "'Body_with_feet'", "pose"),
                ("mode", f"'{self.pose_mode.get()}'", "pose"),
                # Synchronisation & Triangulation
                ("synchronization_gui", "true", "synchronization"),
                ("approx_time_max_sync", max_sync_delay, "synchronization"),
                ("reproj_error_threshold_triangulation", "15", "triangulation"),
                ("min_cameras_for_triangulation", str(min(2, num_cams)), "triangulation"),
            ]

            for cle, val, section in modifications:
                contenu = self._set_toml_key(contenu, cle, val, section=section)

            config_dest.write_text(contenu, encoding="utf-8")

            # 4. Mémo de rapatriement si mode 1 PC / caméra
            readme_multi = project_dir / "README_CAPTURE_MULTI_PC.txt"
            if is_multi_pc:
                lignes_memo = [
                    f"=== GUIDE DE RAPATRIEMENT ({num_cams} PC / {num_cams} CAMÉRAS) ===",
                    f"Projet : {nom}",
                    f"Fenêtre de synchronisation configurée : approx_time_max_sync = {max_sync_delay} s",
                    "",
                    "Sur chaque PC (OBS natif sans Source Record, 1080p, même FPS fixe) :",
                    "Copiez ensuite les fichiers sur ce PC de calcul dans :",
                ]
                for i in range(1, num_cams + 1):
                    lignes_memo.append(
                        f"- PC {i} -> calibration/intrinsics/cam{i:02d}/cam{i:02d}.mp4"
                        f" | calibration/extrinsics/cam{i:02d}/cam{i:02d}.mp4"
                        f" | videos/cam{i:02d}.mp4"
                    )
                readme_multi.write_text("\n".join(lignes_memo), encoding="utf-8")
                self.log(
                    f"Mode Multi-PC : approx_time_max_sync={max_sync_delay}s + mémo créé ({readme_multi.name}).",
                    "warning",
                )
            elif readme_multi.exists():
                readme_multi.unlink()

            # 5. Optionnel : injection d'une calibration de test pour valider le pipeline 3D sans mire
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
                f"Config.toml sauvegardé (sync_max={max_sync_delay}s, damier A3={self.CHESSBOARD_CORNERS} / "
                f"{self.SQUARE_SIZE_MM} mm, mode='{self.pose_mode.get()}').",
                "success",
            )
            self.log(f"Chemin complet : {project_dir.resolve()}", "success")

        except Exception as e:
            self.log(f"Échec de l'opération : {e}", "error")


if __name__ == "__main__":
    root = tk.Tk()
    app = AppleStyleApp(root)
    root.mainloop()