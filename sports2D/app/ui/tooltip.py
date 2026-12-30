"""Bulles d'aide au survol. Tous les textes sont regroupés ici."""
import tkinter as tk

from app.ui import theme as th

DELAY = 500  # ms
WIDTH = 280  # largeur maximale du texte, en pixels

TEXTS = {
    # En-tête et onglet Vidéos
    "check": "Teste que les bibliothèques sont bien installées.",
    "bag": "Tire la vidéo et la profondeur d’une capture de caméra 3D.",
    "couper": "Crée un extrait, l’original est gardé. Un extrait perd la profondeur du .bag.",
    # Onglet Analyse
    "preset": "Réglages prêts à l’emploi. « Danse » : plus précis pour les croisements, mais plus lent. "
              "« Essai rapide » : moins précis.",
    "persons": "Personnes à suivre. Vide ou « all » : toutes.",
    "smoothing": "Réduit les tremblements. Adaptatif (conseillé) : fort à l’arrêt, léger dans les gestes.",
    "turning": "À cocher si elle se montre de profil ou de dos. Active le squelette 3D et l’augmentation.",
    "depth": "Mesure la profondeur des bras. Vidéo issue d’un .bag, non découpée. "
             "Active le squelette 3D et l’augmentation.",
    "expert": "À ne modifier que si le résultat ne convient pas.",
    "height": "Taille réelle de la personne au plus petit numéro à l’écran. Sert d’échelle.",
    "side": "Côté le plus souvent vu par la caméra. S’applique à tout le monde.",
    "device": "auto : choix automatique. cuda : carte NVIDIA. cpu : partout, plus lent.",
    "range": "Analyse une partie de la vidéo. Remplir les deux, ou aucun.",
    "ik": "Calcule les articulations. Indispensable pour exporter.",
    "augment": "Ajoute des points estimés autour du corps, pour un squelette plus stable.",
    "level": "À cocher si la caméra est bien horizontale. Sinon, la pente du sol est estimée.",
    # Onglet Résultats
    "video": "Vidéo avec le squelette dessiné. Elle n’est pas refaite après une correction.",
    "compare": "Compare avec les analyses précédentes de cette vidéo.",
    "correct": "Quand deux personnes sont confondues ou qu’une personne change de numéro.",
    "purge": "Supprime définitivement les anciennes analyses de toutes les vidéos.",
    "verdict": "Avis indicatif, à confirmer en regardant la vidéo.",
    "tracked": "Part du temps où la personne est détectée.",
    "median": "Écart habituel entre points détectés et squelette. Plus bas = mieux.",
    "p95": "Écart non dépassé 95 % du temps.",
    "max": "Pire écart relevé.",
    "bad": "Part des images où l’écart est trop grand.",
    "shake_mm": "Tremblement des points aux moments calmes. Plus bas = mieux.",
    "shake_deg": "Tremblement des angles aux moments calmes. Plus bas = mieux.",
    # Onglet Export
    "blend": "Scène prête à ouvrir dans Blender.",
    "fbx_unity": "Un fichier par personne, avec T-pose, pour le rig Humanoid.",
    "fbx_unreal": "À retargeter dans Unreal (IK Retargeter).",
    "glb": "Page 3D à ouvrir dans un navigateur. Internet nécessaire.",
    "data": "Coordonnées et angles, pour Python, JS ou TouchDesigner.",
    "separate": "Sépare les personnes. Unity et CSV le font toujours.",
    "mannequin": "Volume simple autour du squelette.",
    "arms": "Pousse devant le torse les bras qui le traversent. Sans effet sur CSV / JSON.",
    "placement": "Réelle : comme filmé. Départ en 0,0 : groupe recentré. Sur place : sans déplacement.",
    "ground": "Garde les pieds au sol. Les sauts courts sont conservés.",
    "tpose": "Ajoute la pose bras écartés en image 0, utile pour le retargeting.",
    "character": "Remplace le mannequin dans Blender, Unreal et Web. Pas dans Unity ni CSV / JSON.",
    "blender": "Emplacement du programme Blender, pour les formats 3D.",
    # Fenêtres secondaires
    "mark": "Marque la plage à l’image affichée. Touches I et O.",
    "swap": "Échange les deux personnes sur la plage choisie.",
    "merge": "Même personne sous deux numéros : réunit tout le clip.",
    "cut_person": "Efface le suivi de A sur la plage (la vidéo reste intacte).",
    "rotate": "Estime la profondeur quand une personne se tourne. Expérimental.",
    "apply": "Recalcule sans refaire la détection. L’ancienne version est archivée.",
}


class Tooltip:
    """Une bulle par widget ; `find(event)` retourne la clé sous le pointeur, ou None."""

    def __init__(self, widget, find):
        self.widget, self.find = widget, find
        self.key, self.job, self.window = None, None, None
        for event in ("<Enter>", "<Motion>"):
            widget.bind(event, self.move, add="+")
        for event in ("<Leave>", "<ButtonPress>", "<Destroy>"):
            widget.bind(event, self.hide, add="+")  # add : garde le survol des boutons

    def move(self, event):
        key = self.find(event)
        if key != self.key:
            self.hide()
            self.key = key
            if key:
                self.job = self.widget.after(DELAY, self.show)

    def show(self):
        self.job = None
        self.window = window = tk.Toplevel(self.widget)
        window.withdraw()  # évite un clignotement avant le positionnement
        window.overrideredirect(True)
        if window.tk.call("tk", "windowingsystem") == "aqua":  # Mac : sans prendre le focus
            window.tk.call("::tk::unsupported::MacWindowStyle", "style", window._w, "help", "noActivates")
        tk.Label(window, text=TEXTS[self.key], font=th.SMALL, bg=th.TEXT, fg="#e8eaed",
                 justify="left", wraplength=WIDTH, padx=10, pady=6).pack()
        window.update_idletasks()
        # Reste dans la fenêtre de l'outil (fonctionne aussi sur un second écran)
        top = self.widget.winfo_toplevel()
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        x = max(top.winfo_rootx(), min(self.widget.winfo_pointerx() + 12,
                                       top.winfo_rootx() + top.winfo_width() - width))
        y = self.widget.winfo_pointery() + 18
        if y + height > top.winfo_rooty() + top.winfo_height():
            y = self.widget.winfo_pointery() - height - 12
        window.geometry(f"+{x}+{y}")
        window.deiconify()
        window.lift()

    def hide(self, _event=None):
        if self.job:
            self.widget.after_cancel(self.job)
        if self.window and self.window.winfo_exists():
            self.window.destroy()
        self.key, self.job, self.window = None, None, None


def add(key, *widgets):
    """Attache la bulle `key` à un ou plusieurs widgets."""
    TEXTS[key]  # une clé mal écrite échoue dès l'ouverture, pas au survol
    for widget in widgets:
        Tooltip(widget, lambda _event: key)


def add_headings(tree, keys):
    """Bulles sur les en-têtes d'un Treeview : {nom de colonne: clé}."""
    columns = tree["columns"]

    def find(event):
        if tree.identify_region(event.x, event.y) != "heading":
            return None
        index = int(tree.identify_column(event.x)[1:]) - 1
        return keys.get(columns[index]) if 0 <= index < len(columns) else None

    Tooltip(tree, find)
