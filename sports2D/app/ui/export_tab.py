import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from app.core import arms, config, data_export, export, names, placement
from app.ui import theme as th
from app.ui import tooltip
from app.ui.results_tab import open_path, result_folders

FORMATS = {"blend": "Blender (.blend)", "fbx_unity": "Unity (.fbx)",
           "fbx_unreal": "Unreal (.fbx)", "glb": "Web, A-Frame (.glb + .html)",
           "csv": "Données (.csv)", "json": "Données (.json)"}


class ExportTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=th.BG, padx=16, pady=12)
        self.app = app
        self.combo = ttk.Combobox(self, textvariable=app.folder, state="readonly", width=52)
        self.combo.pack(anchor="w")
        body = tk.Frame(self, bg=th.BG)
        body.pack(fill="x", pady=10)
        self.formats = {k: tk.BooleanVar(value=k == "blend") for k in FORMATS}
        self.separate, self.mannequin = tk.BooleanVar(value=False), tk.BooleanVar(value=True)
        for title, items in [("Formats", [(FORMATS[k], v) for k, v in self.formats.items()]),
                             ("Options", [("Un fichier par personne", self.separate),
                                          ("Ajouter un mannequin", self.mannequin)])]:
            card = th.card(body, side="left", fill="y", padx=(0, 12))
            th.label(card, title).pack(anchor="w")
            for text, var in items:
                box = tk.Checkbutton(card, text=text, variable=var, bg=th.CARD, font=th.FONT,
                                     activebackground=th.CARD)
                box.pack(anchor="w")
                key = next((k for k, v in self.formats.items() if v is var),
                           "separate" if var is self.separate else "mannequin")
                tooltip.add("data" if key in data_export.FORMATS else key, box)
        self.arms = tk.StringVar(value="Non")
        title = th.label(card, "Écarter les bras")  # dans la carte « Options »
        title.pack(anchor="w", pady=(6, 0))
        choice = ttk.Combobox(card, textvariable=self.arms, values=list(arms.LEVELS), state="readonly", width=10)
        choice.pack(anchor="w")
        tooltip.add("arms", title, choice)
        self.placement, self.tpose = tk.StringVar(value="reelle"), tk.BooleanVar(value=False)
        card = th.card(body, side="left", fill="y", padx=(0, 12))
        title = th.label(card, "Placement")
        title.pack(anchor="w")
        tooltip.add("placement", title)
        for key, text in placement.MODES.items():
            radio = tk.Radiobutton(card, text=text, value=key, variable=self.placement, bg=th.CARD,
                                   font=th.FONT, activebackground=th.CARD)
            radio.pack(anchor="w")
            tooltip.add("placement", radio)
        self.ground = tk.BooleanVar(value=True)
        for key, text, var in (("ground", "Poser au sol", self.ground),
                               ("tpose", "Garder la T-pose (image 0)", self.tpose)):
            box = tk.Checkbutton(card, text=text, variable=var, bg=th.CARD,
                                 font=th.FONT, activebackground=th.CARD)
            box.pack(anchor="w", pady=(6, 0))
            tooltip.add(key, box)
        self.character_memory = config.DATA / "personnage.txt"
        kept = self.character_memory.read_text(encoding="utf-8") if self.character_memory.is_file() else ""
        self.character = tk.StringVar(value=kept)
        line = tk.Frame(self, bg=th.BG)
        line.pack(fill="x", pady=(0, 6))
        title = th.label(line, "Personnage Mixamo (.fbx)")
        title.pack(side="left")
        field = ttk.Entry(line, textvariable=self.character, width=52)
        field.pack(side="left", padx=8)
        tooltip.add("character", title, field)
        th.button(line, "…", self.browse_character, kind="neutral").pack(side="left")
        th.button(line, "Aucun", lambda: self.character.set(""), kind="neutral").pack(side="left", padx=8)
        self.memory = config.DATA / "blender.txt"
        saved = self.memory.read_text(encoding="utf-8") if self.memory.is_file() else export.find_blender()
        self.blender = tk.StringVar(value=saved)
        row = tk.Frame(self, bg=th.BG)
        row.pack(fill="x")
        title = th.label(row, "Blender 4.5")
        title.pack(side="left")
        field = ttk.Entry(row, textvariable=self.blender, width=60)
        field.pack(side="left", padx=8)
        tooltip.add("blender", title, field)
        th.button(row, "…", self.browse, kind="neutral").pack(side="left")
        actions = tk.Frame(self, bg=th.BG)
        actions.pack(fill="x", pady=10)
        self.go = th.button(actions, "Exporter", self.run, primary=True)
        self.go.pack(side="left")
        self.open = th.button(actions, "Ouvrir les exports",
                              lambda: open_path(export.EXPORTS / app.folder.get()), kind="result")
        self.open.pack(side="left", padx=8)
        self.hint = th.label(actions, "", th.SMALL, th.MUTED)
        self.hint.pack(side="left")

    def browse(self):
        path = filedialog.askopenfilename(filetypes=[("blender.exe", "*.exe"), ("Tous", "*")])
        if path:
            self.blender.set(path)

    def browse_character(self):
        path = filedialog.askopenfilename(filetypes=[("Personnage FBX", "*.fbx")])
        if path:
            self.character.set(path)

    def run(self):
        formats = [k for k, v in self.formats.items() if v.get()]
        scenes = [f for f in formats if f not in data_export.FORMATS]  # formats produits par Blender
        if not formats or (scenes and not self.blender.get()):
            messagebox.showinfo("Export", "Choisissez un format (et blender.exe pour les formats 3D).")
            return
        folder = config.RESULTS / self.app.folder.get()
        try:
            mode = self.placement.get()
            job = export.build_job(folder, names.read(folder), formats, self.separate.get(), self.mannequin.get(),
                                   mode if mode in placement.MODES else "reelle", self.tpose.get(), self.ground.get())
            character = self.character.get().strip()
            if character and not Path(character).is_file():
                raise ValueError(f"personnage introuvable : {character}")
            job["character"], job["arms"] = character, self.arms.get()
            self.character_memory.write_text(character, encoding="utf-8")
            written, warnings = [], []
            if len(scenes) < len(formats):
                written, warnings = data_export.write(job, folder)
            path = export.EXPORTS / "job.json"
            path.write_text(json.dumps(job), encoding="utf-8")
            self.memory.write_text(self.blender.get(), encoding="utf-8")
        except (OSError, ValueError) as error:
            messagebox.showerror("Export impossible", str(error))
            return
        if scenes:
            self.app.launch(["--background", "--factory-startup", "--python-exit-code", "1",
                             "--python", str(export.SCRIPT), "--", str(path)], program=self.blender.get())
        else:
            self.app.log.delete("1.0", "end")
            self.app.progress["value"] = 100
        for warning in warnings:
            self.app.write(f"Attention : {warning}\n")
        if written:
            self.app.write(f"{len(written)} fichier(s) de données créés dans {job['out']}\n")
        self.app.update_state()

    def update_state(self, busy):
        self.combo.config(values=result_folders())
        name = self.app.folder.get()
        ready = bool(name) and bool(export.find_bvh(config.RESULTS / name))
        th.enable(self.go, ready and not busy)
        th.enable(self.open, bool(name) and (export.EXPORTS / name).is_dir())
        self.hint.config(text="" if ready else "Lancez d’abord une analyse avec « Squelette 3D ».")
