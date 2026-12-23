"""Flat design clair (voir le guide de style du projet)."""
import tkinter as tk

BG, CARD, BORDER, FIELD = "#f8f9fa", "#ffffff", "#dadce0", "#f1f3f4"
ACCENT, HOVER, TEXT, MUTED = "#1a73e8", "#1765cc", "#202124", "#5f6368"
FONT, SMALL, H1 = ("Segoe UI", 10), ("Segoe UI", 9), ("Segoe UI", 16, "bold")
MONO = ("Consolas", 9)


def card(parent, **pack):
    frame = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1,
                     padx=16, pady=12)
    frame.pack(**pack)
    return frame


KINDS = {"action": (ACCENT, HOVER), "result": ("#1e8e3e", "#187532"),
         "danger": ("#d93025", "#b3261e"), "neutral": (FIELD, BORDER)}


def button(parent, text, command, primary=False, kind="action"):
    bg, over = KINDS[kind]
    fg = TEXT if kind == "neutral" else CARD
    b = tk.Button(parent, text=text, command=command, bg=bg, fg=fg, font=("Segoe UI", 10, "bold") if primary else FONT,
                  activebackground=over, activeforeground=fg, relief="flat", bd=0,
                  padx=14, pady=6, cursor="hand2", highlightthickness=1,
                  highlightbackground=BORDER)
    b.colors = (bg, fg, over)
    b.bind("<Enter>", lambda e: str(b["state"]) != "disabled" and b.config(bg=b.colors[2]))
    b.bind("<Leave>", lambda e: str(b["state"]) != "disabled" and b.config(bg=b.colors[0]))
    return b


def enable(b, active):
    """Un bouton inutilisable devient gris et inactif."""
    bg, fg, _ = b.colors
    b.config(state="normal" if active else "disabled", bg=bg if active else FIELD,
             fg=fg if active else "#9aa0a6", disabledforeground="#9aa0a6", cursor="hand2" if active else "arrow")


def label(parent, text, font=FONT, fg=TEXT):
    return tk.Label(parent, text=text, font=font, fg=fg, bg=parent["bg"])
