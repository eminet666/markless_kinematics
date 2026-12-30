import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import shutil

import cv2

from app.core import config
from app.ui import theme as th
from app.ui import tooltip
from app.ui.cut_window import CutWindow

VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv"}


class VideoTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=th.BG, padx=16, pady=12)
        self.app, self.photo = app, None
        left = th.card(self, side="left", fill="y", padx=(0, 12))
        th.label(left, "Vidéo").pack(anchor="w")
        self.combo = ttk.Combobox(left, textvariable=app.video, state="readonly", width=46)
        self.combo.pack(pady=8)
        row = tk.Frame(left, bg=th.CARD)
        row.pack(anchor="w")
        self.add = th.button(row, "Ajouter", self.add_video)
        self.bag = th.button(row, "Extraire un .bag…", self.extract_bag)
        self.cut = th.button(row, "Couper…", lambda: CutWindow(app.root, self.path(), self.refresh))
        for b in (self.add, self.bag, self.cut):
            b.pack(side="left", padx=(0, 6))
        tooltip.add("bag", self.bag)
        tooltip.add("couper", self.cut)
        self.info = th.label(left, "", th.SMALL, th.MUTED)
        self.info.pack(anchor="w", pady=8)
        self.screen = tk.Label(self, bg=th.TEXT)
        self.screen.pack(side="left", fill="both", expand=True)

    def path(self):
        return config.DATA / self.app.video.get()

    def refresh(self, select=None):
        names = sorted(p.name for p in config.DATA.iterdir() if p.suffix.lower() in VIDEO_EXT)
        self.combo.config(values=names)
        current = select or self.app.video.get()
        self.app.video.set(current if current in names else (names[0] if names else ""))

    def preview(self):
        self.screen.config(image="")
        self.info.config(text="")
        if not self.app.video.get():
            return
        cap = cv2.VideoCapture(str(self.path()))
        ok, frame = cap.read()
        fps, count = cap.get(cv2.CAP_PROP_FPS) or 30, cap.get(cv2.CAP_PROP_FRAME_COUNT)
        cap.release()
        if not ok:
            return
        h, w = frame.shape[:2]
        scale = min(640 / w, 300 / h)
        small = cv2.resize(frame, (int(w * scale), int(h * scale)))
        self.photo = tk.PhotoImage(data=cv2.imencode(".ppm", small)[1].tobytes(), format="PPM")
        self.screen.config(image=self.photo)
        self.info.config(text=f"{w} × {h}, {fps:.2f} i/s, {count / fps:.1f} s")

    def add_video(self):
        path = filedialog.askopenfilename(filetypes=[("Vidéos", "*.mp4 *.mov *.avi *.mkv")])
        if not path:
            return
        source = Path(path)
        target = config.DATA / source.name
        if not target.exists():
            shutil.copy2(source, target)
        elif not target.samefile(source):
            messagebox.showwarning("Nom déjà pris", f"data contient déjà {source.name}. Renommez la vidéo.")
            return
        self.refresh(source.name)

    def extract_bag(self):
        path = filedialog.askopenfilename(filetypes=[("Fichiers ROS", "*.bag")])
        if not path:
            return
        before = set(self.combo.cget("values"))

        def select_new():
            self.refresh()
            new = sorted(set(self.combo.cget("values")) - before)
            if new:
                self.app.video.set(new[0])

        self.app.launch([str(config.ROOT / "app" / "core" / "bag.py"), path, str(config.DATA)], after=select_new)

    def update_state(self, busy):
        th.enable(self.add, not busy)
        th.enable(self.bag, not busy)
        th.enable(self.cut, not busy and bool(self.app.video.get()))
