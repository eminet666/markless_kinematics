import re
import tkinter as tk
from tkinter import messagebox, ttk

from app.core import config, depth_step, review, session, summary
from app.core.runner import Runner
from app.ui import theme as th
from app.ui import tooltip
from app.ui.export_tab import ExportTab
from app.ui.results_tab import ResultsTab
from app.ui.video_tab import VideoTab

SIDES = {"Face": "front", "Dos": "back", "Profil gauche": "left",
         "Profil droit": "right", "Automatique": "auto"}
CHECK = ("import sys; print(sys.version)\n"
         "for m in ('Sports2D', 'opensim', 'onnxruntime', 'rosbags'):\n"
         "    try:\n        __import__(m); print('OK     ', m)\n"
         "    except Exception as e:\n        print('ERREUR ', m, e)\n")


class App:
    def __init__(self, root):
        self.root, self.runner, self.after_done = root, Runner(), None
        root.title("Capture de mouvement")
        root.geometry("1280x720")
        root.minsize(960, 700)
        root.configure(bg=th.BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        config.DATA.mkdir(exist_ok=True)

        self.video, self.folder = tk.StringVar(), tk.StringVar()
        self.preset = tk.StringVar(value=next(iter(config.PRESETS)))
        self.preset.trace_add("write", lambda *_: self.apply_preset())
        self.persons = tk.StringVar(value=str(config.PRESETS[self.preset.get()][0]))
        self.height, self.side = tk.StringVar(value="1.65"), tk.StringVar(value="Face")
        self.device, self.smoothing = tk.StringVar(value="auto"), tk.StringVar(value=list(config.SMOOTHING)[-1])  # adaptatif
        self.start, self.end = tk.StringVar(), tk.StringVar()
        self.ik, self.augment = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        self.level, self.turning = tk.BooleanVar(value=True), tk.BooleanVar(value=False)
        self.use_depth = tk.BooleanVar(value=True)
        self.build()
        self.session = config.DATA / "interface.json"
        self.memory = {"preset": self.preset, "persons": self.persons, "height": self.height,
                       "side": self.side, "device": self.device, "ik": self.ik,
                       "augment": self.augment, "level": self.level, "turning": self.turning, "use_depth": self.use_depth,
                       "smoothing": self.smoothing, "video": self.video,
                       "separate": self.export.separate, "mannequin": self.export.mannequin,
                       "placement": self.export.placement, "arms": self.export.arms,
                       "tpose": self.export.tpose, "ground": self.export.ground,
                       **self.export.formats}
        session.load(self.session, self.memory)
        if self.preset.get() not in config.PRESETS:
            self.preset.set(next(iter(config.PRESETS)))
        self.video.trace_add("write", lambda *_: self.video_changed())
        self.folder.trace_add("write", lambda *_: self.folder_changed())
        self.videos.refresh()
        self.video_changed()

    def build(self):
        header = th.card(self.root, fill="x")
        th.label(header, "Capture de mouvement", th.H1).pack(side="left")
        self.current = th.label(header, "", th.FONT, th.MUTED)
        self.current.pack(side="left", padx=20)
        self.check_btn = th.button(header, "Vérifier l’installation", self.check)
        self.check_btn.pack(side="right")
        tooltip.add("check", self.check_btn)
        nav = tk.Frame(self.root, bg=th.CARD)
        nav.pack(fill="x")
        self.progress = ttk.Progressbar(self.root, maximum=100)
        self.progress.pack(side="bottom", fill="x")
        split = tk.PanedWindow(self.root, orient="vertical", bg=th.BORDER, bd=0, sashwidth=5)
        split.pack(fill="both", expand=True)
        pages = tk.Frame(split, bg=th.BG)
        pages.rowconfigure(0, weight=1)
        pages.columnconfigure(0, weight=1)
        console = tk.Frame(split, bg=th.BG, padx=16, pady=6)
        split.add(pages, height=430, minsize=360, stretch="always")
        split.add(console, minsize=80)

        self.videos = VideoTab(pages, self)
        analyse = tk.Frame(pages, bg=th.BG, padx=16, pady=12)
        self.results = ResultsTab(pages, self)
        self.export = ExportTab(pages, self)
        self.tabs = []
        for title, page in [("1. Vidéos", self.videos), ("2. Analyse", analyse),
                            ("3. Résultats", self.results), ("4. Export", self.export)]:
            page.grid(row=0, column=0, sticky="nsew")
            cell = tk.Frame(nav, bg=th.CARD)
            cell.pack(side="left")
            b = tk.Button(cell, text=title, font=th.FONT, bg=th.CARD, activebackground=th.FIELD,
                          relief="flat", bd=0, padx=20, pady=6, cursor="hand2",
                          command=lambda p=page: self.select(p))
            b.pack()
            line = tk.Frame(cell, height=3, bg=th.CARD)
            line.pack(fill="x")
            self.tabs.append((page, b, line))
        self.build_analyse(analyse)

        tools = tk.Frame(console, bg=th.BG)
        tools.pack(fill="x", pady=(0, 4))
        th.label(tools, "Console", th.SMALL, th.MUTED).pack(side="left")
        th.button(tools, "Copier", self.copy_log, kind="neutral").pack(side="right")
        th.button(tools, "Effacer", lambda: self.log.delete("1.0", "end"), kind="neutral").pack(side="right", padx=8)
        self.log = tk.Text(console, bg=th.TEXT, fg="#e8eaed", font=th.MONO, relief="flat",
                           padx=10, pady=6, wrap="word", height=6)
        self.log.pack(fill="both", expand=True)
        self.select(self.videos)

    def build_analyse(self, page):
        card = th.card(page, side="left", fill="y", padx=(0, 12))
        fields = [("Préréglages", ttk.Combobox, self.preset, list(config.PRESETS), 34),
                  ("Nombre de personnes", ttk.Entry, self.persons, None, 8),
                  ("Lissage", ttk.Combobox, self.smoothing, list(config.SMOOTHING), 16)]
        expert_fields = [("Taille 1re personne (m)", ttk.Entry, self.height, None, 8),
                         ("Orientation principale", ttk.Combobox, self.side, list(SIDES), 16),
                         ("Calcul sur", ttk.Combobox, self.device, ["auto", "cpu", "cuda"], 8),
                         ("Début (s)", ttk.Entry, self.start, None, 8),
                         ("Fin (s)", ttk.Entry, self.end, None, 8)]
        form = tk.Frame(card, bg=th.CARD)
        form.pack(anchor="w")
        expert = tk.Frame(page, bg=th.CARD, highlightbackground=th.BORDER, highlightthickness=1,
                          padx=16, pady=12)
        keys = {form: ("preset", "persons", "smoothing"),
                expert: ("height", "side", "device", "range", "range")}
        for parent, rows in ((form, fields), (expert, expert_fields)):
            for i, (text, widget, var, values, width) in enumerate(rows):
                title = th.label(parent, text)
                title.grid(row=i, column=0, sticky="w", pady=3)
                extra = {"values": values, "state": "readonly"} if values else {}
                field = widget(parent, textvariable=var, width=width, **extra)
                field.grid(row=i, column=1, sticky="w", padx=(10, 0))
                tooltip.add(keys[parent][i], title, field)
        for j, (text, var, key) in enumerate([("Squelette 3D (requis pour Blender)", self.ik, "ik"),
                                              ("Augmentation des marqueurs", self.augment, "augment"),
                                              ("Caméra de niveau (horizon à 0°)", self.level, "level")],
                                             len(expert_fields)):
            box = tk.Checkbutton(expert, text=text, variable=var, bg=th.CARD, font=th.FONT,
                                 activebackground=th.CARD)
            box.grid(row=j, column=0, columnspan=2, sticky="w")
            tooltip.add(key, box)

        def toggle():
            shown = expert.winfo_ismapped()
            expert.pack_forget() if shown else expert.pack(side="left", fill="y")
            more.config(text="Réglages experts ▸" if shown else "Réglages experts ◂")

        turning = tk.Checkbutton(card, text="La personne tourne (profil, dos) · expérimental", variable=self.turning,
                                 bg=th.CARD, font=th.FONT, activebackground=th.CARD)
        turning.pack(anchor="w", pady=(8, 0))
        depth = tk.Checkbutton(card, text="Utiliser la profondeur du .bag (bras)", variable=self.use_depth,
                               bg=th.CARD, font=th.FONT, activebackground=th.CARD)
        depth.pack(anchor="w")
        tooltip.add("turning", turning)
        tooltip.add("depth", depth)
        more = th.button(card, "Réglages experts ▸", toggle, kind="neutral")
        more.pack(anchor="w", pady=10)
        tooltip.add("expert", more)
        actions = tk.Frame(card, bg=th.CARD)
        actions.pack(anchor="w")
        self.run_btn = th.button(actions, "Lancer l’analyse", self.run, primary=True)
        self.run_btn.pack(side="left")
        self.stop_btn = th.button(actions, "Arrêter", self.runner.stop, kind="danger")
        self.stop_btn.pack(side="left", padx=8)

    def select(self, page):
        page.tkraise()
        for other, b, line in self.tabs:
            b.config(fg=th.ACCENT if other is page else th.MUTED)
            line.config(bg=th.ACCENT if other is page else th.CARD)

    def video_changed(self):
        name = self.video.get()
        self.current.config(text=f"Vidéo : {name}" if name else "Aucune vidéo")
        self.videos.preview()
        self.folder.set(config.output_dir(name).name if name else "")

    def folder_changed(self):
        self.results.load()
        self.update_state()

    def update_state(self):
        busy = self.runner.busy
        th.enable(self.run_btn, not busy and bool(self.video.get()))
        th.enable(self.stop_btn, busy)
        th.enable(self.check_btn, not busy)
        for tab in (self.videos, self.results, self.export):
            tab.update_state(busy)

    def apply_preset(self):
        if self.preset.get() in config.PRESETS:
            self.persons.set(str(config.PRESETS[self.preset.get()][0]))

    def copy_log(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.log.get("1.0", "end-1c"))

    def write(self, text):
        self.root.after(0, self.show, text)

    def show(self, text):
        percent = re.search(r"(\d+)%\|", text)
        if percent:  # ligne de progression : alimente la barre, pas la console
            self.progress["value"] = int(percent.group(1))
            return
        self.log.insert("end", text)
        self.log.see("end")

    def launch(self, args, program=None, after=None):
        if self.runner.busy:
            return
        self.log.delete("1.0", "end")
        self.progress["value"] = 0
        self.after_done = after
        try:
            self.runner.start(args, self.write, lambda code: self.root.after(0, self.done, code), program)
        except OSError as error:
            messagebox.showerror("Lancement impossible", str(error))
        self.update_state()

    def done(self, code):
        self.progress["value"] = 100 if code == 0 else 0
        self.write(f"\nTerminé (code {code}).\n")
        after, self.after_done = self.after_done, None
        if code == 0 and after:
            after()
        self.update_state()

    def analysed(self):
        self.results.load()
        self.select(self.results)
        try:
            for p in review.analyse_folder(config.RESULTS / self.folder.get()):
                self.write(f"  {p['name']} : {summary.verdict(p).upper()}\n")
        except (OSError, ValueError, KeyError) as error:
            self.write(f"Bilan impossible : {error}\n")

    def run(self):
        if self.runner.busy or not self.video.get():
            return
        if not self.video.get().isascii():
            messagebox.showwarning("Nom de fichier", "Renommez la vidéo sans accents.")
            return
        try:
            persons = self.persons.get().strip()
            start, end = self.start.get().strip(), self.end.get().strip()
            if bool(start) != bool(end):
                raise ValueError("indiquez le début ET la fin, ou aucun des deux")
            cfg = config.build_config(
                config.DATA / self.video.get(), self.preset.get(),
                persons="all" if persons in ("", "all") else int(persons),
                height=self.height.get().replace(",", "."), side=SIDES[self.side.get()],
                ik=self.ik.get(), augmentation=self.augment.get(), smoothing=self.smoothing.get(),
                time_range=[v.replace(",", ".") for v in (start, end) if v],
                device=self.device.get(), level_camera=self.level.get(),
                turning=self.turning.get(), use_depth=self.use_depth.get())
            old = summary.archive(config.output_dir(cfg["base"]["video_input"][0]))
            path = config.write_config(cfg)
        except (ValueError, ImportError, OSError) as error:
            messagebox.showerror("Impossible de lancer", str(error))
            return
        session.save(self.session, self.memory)
        self.folder.set(path.parent.name)
        self.launch([str(config.ROOT / "app" / "core" / "launch.py"), "--config", str(path)], after=self.analysed)
        if cfg["base"]["person_ordering_method"] == "on_click":
            self.write("Dans la fenêtre de sélection, cliquez sur CHAQUE personne à analyser avant de valider.\n")
        if self.use_depth.get() and not depth_step.files(cfg["base"]["video_input"][0]):
            self.write("Profondeur non utilisée : aucun fichier de profondeur pour cette vidéo.\n")
        if old:
            self.write(f"Analyse précédente archivée : {old.name}\n")

    def check(self):
        self.launch(["-c", CHECK])

    def close(self):
        if self.runner.busy and not messagebox.askyesno("Traitement en cours", "Arrêter et quitter ?"):
            return
        self.runner.stop()
        session.save(self.session, self.memory)
        self.root.destroy()


def run():
    root = tk.Tk()
    App(root)
    root.mainloop()
