import json
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app.core import config, export, names, placement
from app.ui import theme as th
from app.ui.results_tab import open_path, result_folders

FORMATS = {"blend": "Blender (.blend)", "fbx_unity": "Unity (.fbx)",
           "fbx_unreal": "Unreal (.fbx)", "glb": "Web, A-Frame (.glb)"}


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
                tk.Checkbutton(card, text=text, variable=var, bg=th.CARD, font=th.FONT,
                               activebackground=th.CARD).pack(anchor="w")
        self.placement, self.tpose = tk.StringVar(value="reelle"), tk.BooleanVar(value=False)
        card = th.card(body, side="left", fill="y", padx=(0, 12))
        th.label(card, "Placement").pack(anchor="w")
        for key, text in placement.MODES.items():
            tk.Radiobutton(card, text=text, value=key, variable=self.placement, bg=th.CARD,
                           font=th.FONT, activebackground=th.CARD).pack(anchor="w")
        self.ground = tk.BooleanVar(value=True)
        tk.Checkbutton(card, text="Poser au sol", variable=self.ground, bg=th.CARD,
                       font=th.FONT, activebackground=th.CARD).pack(anchor="w", pady=(6, 0))
        tk.Checkbutton(card, text="Garder la T-pose (image 0)", variable=self.tpose, bg=th.CARD,
                       font=th.FONT, activebackground=th.CARD).pack(anchor="w", pady=(6, 0))
        self.memory = config.DATA / "blender.txt"
        saved = self.memory.read_text(encoding="utf-8") if self.memory.is_file() else export.find_blender()
        self.blender = tk.StringVar(value=saved)
        row = tk.Frame(self, bg=th.BG)
        row.pack(fill="x")
        th.label(row, "Blender 4.5").pack(side="left")
        ttk.Entry(row, textvariable=self.blender, width=60).pack(side="left", padx=8)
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

    def run(self):
        formats = [k for k, v in self.formats.items() if v.get()]
        if not formats or not self.blender.get():
            messagebox.showinfo("Export", "Choisissez un format et blender.exe.")
            return
        folder = config.RESULTS / self.app.folder.get()
        try:
            mode = self.placement.get()
            job = export.build_job(folder, names.read(folder), formats, self.separate.get(), self.mannequin.get(),
                                   mode if mode in placement.MODES else "reelle", self.tpose.get(), self.ground.get())
            path = export.EXPORTS / "job.json"
            path.write_text(json.dumps(job), encoding="utf-8")
            self.memory.write_text(self.blender.get(), encoding="utf-8")
        except (OSError, ValueError) as error:
            messagebox.showerror("Export impossible", str(error))
            return
        self.app.launch(["--background", "--factory-startup", "--python-exit-code", "1",
                         "--python", str(export.SCRIPT), "--", str(path)], program=self.blender.get())

    def update_state(self, busy):
        self.combo.config(values=result_folders())
        name = self.app.folder.get()
        ready = bool(name) and bool(export.find_bvh(config.RESULTS / name))
        th.enable(self.go, ready and not busy)
        th.enable(self.open, bool(name) and (export.EXPORTS / name).is_dir())
        self.hint.config(text="" if ready else "Lancez d’abord une analyse avec « Squelette 3D ».")
