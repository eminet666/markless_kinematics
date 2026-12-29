"""Lecture d'un .bvh : position de chaque articulation, image par image (sans Blender)."""
from pathlib import Path

import numpy as np

AXES = {"X": 0, "Y": 1, "Z": 2}


def _rotations(axis, degrees):
    """Matrices de rotation (images, 3, 3) autour d'un axe."""
    angle = np.radians(degrees)
    c, s, i = np.cos(angle), np.sin(angle), AXES[axis]
    j, k = (i + 1) % 3, (i + 2) % 3
    matrix = np.zeros((len(angle), 3, 3))
    matrix[:, i, i] = 1
    matrix[:, j, j] = matrix[:, k, k] = c
    matrix[:, k, j], matrix[:, j, k] = s, -s
    return matrix


def read(path):
    """(noms, positions (images, articulations, 3)) dans le repère du fichier (Y vers le haut)."""
    header, _, motion = Path(path).read_text(encoding="utf-8").partition("MOTION")
    joints, stack, current = [], [], None
    for words in (line.split() for line in header.splitlines()):
        if not words:
            continue
        if words[0] in ("ROOT", "JOINT", "End"):
            current = {"name": None if words[0] == "End" else words[1], "parent": stack[-1] if stack else None,
                       "offset": np.zeros(3), "channels": []}
            joints.append(current)
        elif words[0] == "{":
            stack.append(current)
        elif words[0] == "}":
            stack.pop()
        elif words[0] == "OFFSET":
            current["offset"] = np.array(words[1:4], dtype=float)
        elif words[0] == "CHANNELS":
            current["channels"] = words[2:]
    lines = [line.split() for line in motion.splitlines() if line.strip()]
    data = np.array(lines[2:], dtype=float)  # après « Frames: » et « Frame Time: »
    if data.ndim != 2 or data.shape[1] != sum(len(j["channels"]) for j in joints):
        raise ValueError(f"{Path(path).name} : .bvh illisible")
    column, names, positions = 0, [], []
    for joint in (j for j in joints if j["name"]):  # parents avant enfants
        parent = joint["parent"]
        local = np.tile(np.eye(3), (len(data), 1, 1))
        place = np.tile(joint["offset"], (len(data), 1))
        for channel in joint["channels"]:
            if channel.endswith("position"):
                place[:, AXES[channel[0]]] = data[:, column]
            else:
                local = local @ _rotations(channel[0], data[:, column])
            column += 1
        if parent:
            joint["turn"] = parent["turn"] @ local
            joint["at"] = parent["at"] + np.einsum("nij,nj->ni", parent["turn"], place)
        else:
            joint["turn"], joint["at"] = local, place
        names.append(joint["name"])
        positions.append(joint["at"])
    return names, np.stack(positions, axis=1)
