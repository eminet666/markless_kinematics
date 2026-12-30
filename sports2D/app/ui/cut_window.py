import threading
import time
import tkinter as tk
from tkinter import messagebox

import cv2

from app.core import config, cut
from app.ui import theme as th
from app.ui import tooltip

PAD = 12


class CutWindow(tk.Toplevel):
    def __init__(self, parent, source, on_done):
        super().__init__(parent)
        self.title(f"Couper : {source.name}")
        self.geometry("900x620")
        self.minsize(700, 480)
        self.configure(bg=th.BG, padx=16, pady=16)
        self.source, self.on_done = source, on_done
        self.cap = cv2.VideoCapture(str(source))
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.count = max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        self.first, self.last, self.pos = 0, self.count - 1, 0
        self.playing, self.photo = False, None

        bottom = tk.Frame(self, bg=th.BG)
        bottom.pack(side="bottom", fill="x")
        self.timeline = tk.Canvas(self, height=36, bg=th.CARD, highlightthickness=1,
                                  highlightbackground=th.BORDER, cursor="hand2")
        self.timeline.pack(side="bottom", fill="x", pady=8)
        self.screen = tk.Label(self, bg=th.TEXT)
        self.screen.pack(fill="both", expand=True)

        self.info = th.label(bottom, "")
        self.info.pack(anchor="w", pady=(0, 6))
        for text, command in [("Lecture / pause", self.toggle), ("◀ image", lambda: self.show(self.pos - 1)),
                              ("image ▶", lambda: self.show(self.pos + 1)),
                              ("Début ici (I)", self.mark_in), ("Fin ici (O)", self.mark_out)]:
            b = th.button(bottom, text, command)
            b.pack(side="left", padx=(0, 6))
            if command in (self.mark_in, self.mark_out):
                tooltip.add("mark", b)
        self.ok = th.button(bottom, "Créer l’extrait", self.export, primary=True)
        self.ok.pack(side="right")

        self.timeline.bind("<Button-1>", self.seek)
        self.timeline.bind("<B1-Motion>", self.seek)
        self.timeline.bind("<Configure>", lambda e: self.draw())
        for key, command in [("<space>", self.toggle), ("i", self.mark_in), ("o", self.mark_out),
                             ("<Left>", lambda: self.show(self.pos - 1)),
                             ("<Right>", lambda: self.show(self.pos + 1))]:
            self.bind(key, lambda e, c=command: c())
        self.focus_set()
        self.after(100, lambda: self.show(0))

    def show(self, index, sequential=False):
        self.pos = min(max(index, 0), self.count - 1)
        if not sequential:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.pos)
        ok, frame = self.cap.read()
        if not ok:
            self.playing = False
            return
        h, w = frame.shape[:2]
        scale = min(max(self.screen.winfo_width(), 100) / w, max(self.screen.winfo_height(), 100) / h)
        small = cv2.resize(frame, (max(1, int(w * scale) - 4), max(1, int(h * scale) - 4)))
        self.photo = tk.PhotoImage(data=cv2.imencode(".ppm", small)[1].tobytes(), format="PPM")
        self.screen.config(image=self.photo)
        self.draw()

    def draw(self):
        width = self.timeline.winfo_width() - 2 * PAD
        x = lambda i: PAD + width * i / max(1, self.count - 1)
        self.timeline.delete("all")
        self.timeline.create_rectangle(PAD, 15, PAD + width, 23, fill=th.FIELD, outline="")
        self.timeline.create_rectangle(x(self.first), 15, x(self.last), 23, fill=th.ACCENT, outline="")
        self.timeline.create_line(x(self.pos), 4, x(self.pos), 34, fill=th.TEXT, width=2)
        self.info.config(text=f"Position {self.pos / self.fps:.2f} s. Extrait de {self.first / self.fps:.2f} "
                              f"à {(self.last + 1) / self.fps:.2f} s ({(self.last - self.first + 1) / self.fps:.2f} s)")

    def seek(self, event):
        self.playing = False
        ratio = (event.x - PAD) / max(1, self.timeline.winfo_width() - 2 * PAD)
        self.show(round(ratio * (self.count - 1)))

    def toggle(self):
        self.playing = not self.playing
        if self.playing:
            self.play()

    def play(self):
        if not self.playing or self.pos >= self.count - 1:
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

    def export(self):
        self.playing = False
        config.DATA.mkdir(exist_ok=True)
        target = cut.free_name(self.source, config.DATA)
        start, end = self.first / self.fps, (self.last + 1) / self.fps
        self.ok.config(state="disabled", text="Découpe en cours…")
        errors = []

        def work():
            try:
                cut.cut_video(self.source, target, start, end)
            except (OSError, ValueError, RuntimeError) as error:
                errors.append(str(error))

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        self.wait(thread, errors, target)

    def wait(self, thread, errors, target):
        if thread.is_alive():
            self.after(200, self.wait, thread, errors, target)
        elif errors:
            self.ok.config(state="normal", text="Créer l’extrait")
            messagebox.showerror("Découpe impossible", errors[0], parent=self)
        else:
            self.on_done(target.name)
            self.destroy()

    def destroy(self):
        self.playing = False
        self.cap.release()
        super().destroy()
