"""Correction du suivi : échanger, fusionner, couper, rotations, puis un seul recalcul."""
import copy
import queue
import time
import tkinter as tk
import tomllib
from tkinter import messagebox, ttk

import cv2

from app.core import config, identity, names, recompute
from app.core.runner import Runner
from app.ui import theme as th
from app.ui import tooltip

PAD = 12
COLORS = [(232, 115, 26), (48, 49, 217), (62, 142, 30), (0, 171, 249), (173, 68, 142)]  # BGR
BONES = [("Head", "Neck"), ("Neck", "Hip"), ("Neck", "RShoulder"), ("RShoulder", "RElbow"),
         ("RElbow", "RWrist"), ("Neck", "LShoulder"), ("LShoulder", "LElbow"), ("LElbow", "LWrist"),
         ("Hip", "RHip"), ("RHip", "RKnee"), ("RKnee", "RAnkle"), ("RAnkle", "RBigToe"),
         ("Hip", "LHip"), ("LHip", "LKnee"), ("LKnee", "LAnkle"), ("LAnkle", "LBigToe")]


class IdentityWindow(tk.Toplevel):
    def __init__(self, parent, folder, on_done):
        # Lecture avant d'ouvrir la fenêtre : une erreur ne laisse pas de fenêtre vide
        original, files = recompute.load(folder)
        settings = tomllib.loads((folder / "reglages.toml").read_text(encoding="utf-8"))
        source = settings["base"]["video_input"][0]
        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            raise ValueError(f"vidéo source introuvable : {source}")
        if not (folder / recompute.SETTINGS).is_file():
            raise ValueError("Relancez d'abord l'analyse de cette vidéo (réglages de cinématique absents).")
        oriented = recompute.is_oriented(folder)

        super().__init__(parent)
        self.title(f"Corriger le suivi : {folder.name}")
        self.geometry("980x700")
        self.minsize(820, 560)
        self.configure(bg=th.BG, padx=16, pady=16)
        self.folder, self.on_done, self.cap, self.original = folder, on_done, cap, original
        _, head, self.fps = next(iter(files.values()))
        self.points = [n for n in head[3].split("\t")[2:] if n]
        self.labels = names.read(folder)
        frames = [k for person in original.values() for k in person]
        self.start, self.end = min(frames), max(frames)
        self.first, self.last, self.pos = self.start, self.end, self.start
        self.operations, self.people = [], copy.deepcopy(original)
        self.playing, self.photo, self.runner, self.lines = False, None, Runner(), queue.Queue()

        bottom = th.card(self, side="bottom", fill="x")
        self.timeline = tk.Canvas(self, height=36, bg=th.CARD, highlightthickness=1,
                                  highlightbackground=th.BORDER, cursor="hand2")
        self.timeline.pack(side="bottom", fill="x", pady=8)
        self.screen = tk.Label(self, bg=th.TEXT)
        self.screen.pack(fill="both", expand=True)

        play = tk.Frame(bottom, bg=th.CARD)
        play.pack(fill="x")
        for text, command in [("Lecture / pause", self.toggle), ("◀ image", lambda: self.show(self.pos - 1)),
                              ("image ▶", lambda: self.show(self.pos + 1)),
                              ("Début ici (I)", self.mark_in), ("Fin ici (O)", self.mark_out)]:
            b = th.button(play, text, command, kind="neutral")
            b.pack(side="left", padx=(0, 6))
            if command in (self.mark_in, self.mark_out):
                tooltip.add("mark", b)
        self.info = th.label(play, "")
        self.info.pack(side="right")

        edit = tk.Frame(bottom, bg=th.CARD)
        edit.pack(fill="x", pady=8)
        self.a, self.b = tk.StringVar(), tk.StringVar()
        self.boxes = []
        for text, variable in (("Personne A", self.a), ("Personne B", self.b)):
            th.label(edit, text).pack(side="left")
            box = ttk.Combobox(edit, textvariable=variable, state="readonly", width=6)
            box.pack(side="left", padx=(4, 12))
            self.boxes.append(box)
        self.buttons = [th.button(edit, text, command) for text, command in [
            ("Échanger A et B", self.swap), ("Fusionner B dans A", self.merge), ("Couper A", self.cut),
            ("Annuler la dernière", self.undo)]]
        for b in self.buttons:
            b.pack(side="left", padx=(0, 6))
        for key, b in zip(("swap", "merge", "cut_person"), self.buttons):
            tooltip.add(key, b)

        final = tk.Frame(bottom, bg=th.CARD)
        final.pack(fill="x")
        self.rotate = tk.BooleanVar(value=False)
        rotate = tk.Checkbutton(final, text="Corriger les rotations (expérimental)" if not oriented else
                                "Rotations déjà corrigées", variable=self.rotate, bg=th.CARD, font=th.FONT,
                                activebackground=th.CARD, state="disabled" if oriented else "normal",
                                command=self.refresh)
        rotate.pack(side="left")
        tooltip.add("rotate", rotate)
        self.apply = th.button(final, "Appliquer et recalculer", self.run, primary=True, kind="result")
        self.apply.pack(side="right")
        tooltip.add("apply", self.apply)
        self.status = th.label(bottom, "", fg=th.MUTED)
        self.status.pack(anchor="w", pady=(6, 0))

        self.timeline.bind("<Button-1>", self.seek)
        self.timeline.bind("<B1-Motion>", self.seek)
        self.timeline.bind("<Configure>", lambda e: self.draw())
        for key, command in [("<space>", self.toggle), ("i", self.mark_in), ("o", self.mark_out),
                             ("<Left>", lambda: self.show(self.pos - 1)),
                             ("<Right>", lambda: self.show(self.pos + 1))]:
            self.bind(key, lambda e, c=command: c())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grab_set()
        self.focus_set()
        self.refresh()
        self.after(100, lambda: self.show(self.start))

    def name(self, number):
        return self.labels.get(number) or number

    def seconds(self, frame):
        return f"{frame / self.fps:.3f}"

    def show(self, index, sequential=False):
        self.pos = min(max(index, self.start), self.end)
        if not sequential:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.pos)
        ok, frame = self.cap.read()
        if not ok:
            self.playing = False
            return
        h, w = frame.shape[:2]
        scale = min(max(self.screen.winfo_width(), 100) / w, max(self.screen.winfo_height(), 100) / h)
        small = cv2.resize(frame, (max(1, int(w * scale) - 4), max(1, int(h * scale) - 4)))
        self.overlay(small, scale)
        self.photo = tk.PhotoImage(data=cv2.imencode(".ppm", small)[1].tobytes(), format="PPM")
        self.screen.config(image=self.photo)
        self.draw()

    def overlay(self, image, scale):
        for number, frames in sorted(self.people.items()):
            row = frames.get(self.pos)
            if row is None:
                continue
            color = COLORS[int(number) % len(COLORS)]
            points = {}
            for i, point in enumerate(self.points):
                x, y = row[3 * i], row[3 * i + 1]
                if x == x and y == y:  # ni l'un ni l'autre n'est NaN
                    points[point] = (int(x * scale), int(y * scale))
            for a, b in BONES:
                if a in points and b in points:
                    cv2.line(image, points[a], points[b], color, 2, cv2.LINE_AA)
            if points:
                top = min(points.values(), key=lambda p: p[1])
                # OpenCV n'affiche pas les accents : le numéro seul est dessiné
                cv2.putText(image, number, (top[0] - 12, max(24, top[1] - 12)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)

    def draw(self):
        width = self.timeline.winfo_width() - 2 * PAD
        x = lambda i: PAD + width * (i - self.start) / max(1, self.end - self.start)
        self.timeline.delete("all")
        self.timeline.create_rectangle(PAD, 15, PAD + width, 23, fill=th.FIELD, outline="")
        self.timeline.create_rectangle(x(self.first), 15, x(self.last), 23, fill=th.ACCENT, outline="")
        self.timeline.create_line(x(self.pos), 4, x(self.pos), 34, fill=th.TEXT, width=2)
        present = ", ".join(self.name(n) + f" ({n})" for n, f in sorted(self.people.items()) if self.pos in f)
        self.info.config(text=f"{self.pos / self.fps:.2f} s · plage {self.first / self.fps:.2f} à "
                              f"{self.last / self.fps:.2f} s · {present}")

    def seek(self, event):
        self.playing = False
        ratio = (event.x - PAD) / max(1, self.timeline.winfo_width() - 2 * PAD)
        self.show(self.start + round(ratio * (self.end - self.start)))

    def toggle(self):
        self.playing = not self.playing
        if self.playing:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.pos + 1)
            self.play()

    def play(self):
        if not self.playing or self.pos >= self.end:
            self.playing = False
            return
        started = time.perf_counter()
        self.show(self.pos + 1, sequential=True)
        spent = time.perf_counter() - started
        self.after(max(1, int(1000 * (1 / self.fps - spent))), self.play)

    def mark_in(self):
        self.first, self.last = self.pos, max(self.last, self.pos)
        self.draw()

    def mark_out(self):
        self.last, self.first = self.pos, min(self.first, self.pos)
        self.draw()

    def span(self):
        """Instants de la plage ; la fin est omise quand elle va jusqu'au bout."""
        return [self.seconds(self.first)] + ([] if self.last >= self.end else [self.seconds(self.last)])

    def add(self, operation):
        self.operations.append(operation)
        self.replay()

    def swap(self):
        if self.a.get() != self.b.get():
            self.add(["echanger", self.a.get(), self.b.get(), *self.span()])

    def merge(self):
        if self.a.get() != self.b.get():
            self.add(["fusionner", self.a.get(), self.b.get()])

    def cut(self):
        span = self.span()
        self.add(["couper", self.a.get(), *(span if len(span) == 2 else [*span, self.seconds(self.end)])])

    def undo(self):
        if self.operations:
            self.operations.pop()
            self.replay()

    def replay(self):
        """Aperçu : les corrections en attente sur une copie des points."""
        self.people = copy.deepcopy(self.original)
        for operation in self.operations:
            identity.apply(self.people, recompute.parse(operation, self.fps))
        self.refresh()
        self.show(self.pos)

    def refresh(self):
        numbers = sorted(self.people)
        for box in self.boxes:
            box.config(values=numbers)
        if self.a.get() not in numbers:
            self.a.set(numbers[0] if numbers else "")
        if self.b.get() not in numbers or self.b.get() == self.a.get():
            self.b.set(numbers[1] if len(numbers) > 1 else self.a.get())
        many = len(numbers) > 1
        for b, active in zip(self.buttons, (many, many, bool(numbers), bool(self.operations))):
            th.enable(b, active)
        th.enable(self.apply, bool(self.operations) or self.rotate.get())
        verbs = {"echanger": "échange", "fusionner": "fusion", "couper": "coupe"}
        done = [f"{verbs[o[0]]} {' '.join(o[1:])}" for o in self.operations]
        self.status.config(text="En attente : " + " ; ".join(done) if done else
                           "Choisissez une plage (par défaut : tout le clip), puis une action.")

    def run(self):
        self.playing = False
        args = []
        for operation in self.operations + ([["orienter"]] if self.rotate.get() else []):
            args += (["+"] if args else []) + operation
        for b in [*self.buttons, self.apply]:
            th.enable(b, False)
        self.status.config(text="Recalcul en cours (augmentation et cinématique)…")
        self.tail = []
        self.runner.start([str(config.ROOT / "app" / "core" / "recompute.py"), str(self.folder), *args],
                          self.lines.put, lambda code: self.lines.put(("fin", code)))
        self.after(200, self.poll)

    def poll(self):
        while not self.lines.empty():
            item = self.lines.get()
            if isinstance(item, tuple):
                self.finish(item[1])
                return
            self.tail = (self.tail + [item.strip()])[-12:]
        self.after(200, self.poll)

    def finish(self, code):
        if code:
            self.refresh()
            messagebox.showerror("Recalcul impossible", "\n".join(self.tail), parent=self)
            return
        messagebox.showinfo("Suivi corrigé", "La version précédente est dans les archives. "
                            "Relancez l'export.", parent=self)
        self.destroy()
        self.on_done()

    def close(self):
        if self.runner.busy:
            messagebox.showinfo("Recalcul en cours", "Attendez la fin du recalcul.", parent=self)
        else:
            self.destroy()

    def destroy(self):
        self.playing = False
        self.cap.release()
        super().destroy()
