"""Corrections d'identité sur les .trc : échanger, fusionner, couper.

Une personne = {numéro d'image : [x1, y1, z1, x2, …]}, les images absentes manquent au dictionnaire.
"""
import math
from pathlib import Path

SHORT_GAP = 10  # images : en dessous, interpolation ; au-delà, pose tenue


def read(path):
    """(en-tête, cadence, images) d'un .trc."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    fps = float(lines[2].split("\t")[0])
    head, frames = [], {}
    for line in lines:
        cells = line.split("\t")
        if len(head) >= 5 and len(cells) > 2 and cells[0].strip().isdigit():
            values = [float(c) if c.strip() else math.nan for c in cells[2:]]
            if not all(map(math.isnan, values)):
                frames[round(float(cells[1]) * fps)] = values
        elif not frames:
            head.append(line)
    return head, fps, frames


def fill(frames):
    """Comble les trous entre la première et la dernière image (la cinématique les refuse)."""
    known = sorted(frames)
    found = dict(frames)
    for before, after in zip(known, known[1:]):
        gap = after - before - 1
        for k in range(1, gap + 1):
            w = k / (gap + 1) if gap <= SHORT_GAP else 0
            found[before + k] = [a + w * (b - a) for a, b in zip(frames[before], frames[after])]
    return found


def write(path, head, fps, frames):
    first, last = min(frames), max(frames)
    width = max(len(v) for v in frames.values())
    lines = list(head)
    counts = lines[2].split("\t")
    counts[2] = counts[-1] = str(last - first + 1)
    lines[2] = "\t".join(counts)
    for number, frame in enumerate(range(first, last + 1)):
        values = frames.get(frame, [math.nan] * width)
        cells = ["" if math.isnan(v) else f"{v:.8f}" for v in values]
        lines.append("\t".join([str(number), f"{frame / fps:.8f}", *cells]))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def swap(people, a, b, start, end=math.inf):
    """Échange deux personnes entre deux images (incluses)."""
    one, two = people[a], people[b]
    for frame in {f for f in (*one, *two) if start <= f <= end}:
        x, y = one.pop(frame, None), two.pop(frame, None)
        if y is not None:
            one[frame] = y
        if x is not None:
            two[frame] = x


def merge(people, keep, other):
    """Ajoute à `keep` les images où seule `other` est connue, puis supprime `other`."""
    for frame, values in people.pop(other).items():
        people[keep].setdefault(frame, values)


def cut(people, person, start, end=math.inf):
    for frame in [f for f in people[person] if start <= f <= end]:
        del people[person][frame]


def apply(people, operation):
    """operation : ("echanger", a, b, t0[, t1]), ("fusionner", a, b) ou ("couper", a, t0, t1), en images."""
    kind, *args = operation
    {"echanger": swap, "fusionner": merge, "couper": cut}[kind](people, *args)
    for person in [p for p, frames in people.items() if not frames]:
        del people[person]
