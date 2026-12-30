import os
import shutil
import tkinter as tk
from tkinter import messagebox, ttk

from app.core import config, export, names, review, summary
from app.ui import theme as th
from app.ui import tooltip

COLUMNS = summary.HEADER


def open_path(path):
    if path.exists() and hasattr(os, "startfile"):
        os.startfile(path)


def result_folders():
    return sorted(p.name for p in config.RESULTS.glob("*_Sports2D") if p.is_dir())


class ResultsTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=th.BG, padx=16, pady=10)
        self.app, self.entries = app, {}
        bar = tk.Frame(self, bg=th.BG)
        bar.pack(fill="x")
        self.combo = ttk.Combobox(bar, textvariable=app.folder, state="readonly", width=40)
        self.combo.pack(side="left")
        self.actions = []
        for text, command in [("Vidéo annotée", self.open_video), ("Dossier", lambda: open_path(self.path())),
                              ("Comparer", self.compare), ("Copier le rapport", self.copy),
                              ("Corriger le suivi", self.correct)]:
            b = th.button(bar, text, command, kind="result")
            b.pack(side="left", padx=(8, 0))
            self.actions.append(b)
        for key, index in (("video", 0), ("compare", 2), ("correct", 4)):
            tooltip.add(key, self.actions[index])
        self.purge = th.button(bar, "Vider les archives", self.clear, kind="danger")
        self.purge.pack(side="right")
        tooltip.add("purge", self.purge)
        self.table = ttk.Treeview(self, columns=COLUMNS, show="headings", height=3)
        for name in COLUMNS:
            self.table.heading(name, text=name)
            self.table.column(name, width=95, anchor="center")
        self.table.pack(fill="x", pady=8)
        # Même ordre que summary.HEADER ; la colonne « Personne » n'a pas de bulle
        tooltip.add_headings(self.table, dict(zip(COLUMNS[1:], (
            "verdict", "tracked", "median", "p95", "max", "bad", "shake_mm", "shake_deg"))))
        self.names = tk.Frame(self, bg=th.BG)
        self.names.pack(fill="x")
        self.details = tk.Text(self, bg=th.CARD, fg=th.TEXT, font=("Consolas", 10), relief="flat",
                               padx=12, pady=8, height=4, wrap="word")
        self.details.pack(fill="both", expand=True, pady=(8, 0))

    def path(self):
        return config.RESULTS / self.app.folder.get()

    def show(self, text):
        self.details.delete("1.0", "end")
        self.details.insert("end", text)

    def load(self):
        self.combo.config(values=result_folders())
        self.table.delete(*self.table.get_children())
        for child in self.names.winfo_children():
            child.destroy()
        self.entries = {}
        if not self.app.folder.get() or not self.path().is_dir():
            self.show("Pas encore de résultats pour cette vidéo.")
            return
        try:
            people = review.analyse_folder(self.path())
            for p in people:
                self.table.insert("", "end", values=(
                    p["name"], summary.verdict(p), f"{p['tracked']:.0f} %", summary.cm(p["median"]),
                    summary.cm(p["p95"]), summary.cm(p["max"]), summary.percent(p["share_bad"]),
                    summary.shake(p["shake_mm"]), summary.shake(p["shake_deg"])))
            self.show(summary.write_summary(self.path(), people) if people else "Aucune personne trouvée.")
        except (OSError, ValueError, KeyError) as error:
            self.show(f"Lecture impossible : {error}")
            return
        saved = names.read(self.path())
        for number in export.find_bvh(self.path()):
            self.entries[number] = tk.StringVar(value=saved.get(number, ""))
            th.label(self.names, f"Nom {number}").pack(side="left")
            ttk.Entry(self.names, textvariable=self.entries[number], width=14).pack(side="left", padx=(4, 12))
        if self.entries:
            th.button(self.names, "Enregistrer les noms", self.save_names).pack(side="left")

    def save_names(self):
        names.write(self.path(), {k: v.get() for k, v in self.entries.items()})
        self.load()

    def open_video(self):
        open_path(self.path() / f"{self.app.folder.get()}.mp4")

    def correct(self):
        from app.ui.identity_window import IdentityWindow  # import tardif (cv2)

        try:
            IdentityWindow(self, self.path(), self.app.update_state)
        except (OSError, ValueError, KeyError, IndexError) as error:
            messagebox.showerror("Correction impossible", str(error))

    def compare(self):
        try:
            self.show(summary.compare(self.path()))
        except (OSError, ValueError, KeyError) as error:
            self.show(f"Comparaison impossible : {error}")

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(f"{self.app.folder.get()}\n{self.details.get('1.0', 'end-1c')}")

    def clear(self):
        folder = config.RESULTS / summary.ARCHIVES
        count = len(list(folder.iterdir())) if folder.is_dir() else 0
        if count and messagebox.askyesno("Suppression définitive", f"Supprimer {count} analyses archivées ?",
                                         icon="warning", default="no"):
            try:
                shutil.rmtree(folder)
            except OSError as error:
                messagebox.showerror("Suppression incomplète", str(error))
            self.app.update_state()

    def update_state(self, busy):
        ready = bool(self.app.folder.get()) and self.path().is_dir()
        for b in self.actions:
            th.enable(b, ready and not busy)
        archives = config.RESULTS / summary.ARCHIVES
        th.enable(self.purge, not busy and archives.is_dir() and any(archives.iterdir()))
