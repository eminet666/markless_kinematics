"""Écarte les bras du torse sur le squelette placé (avant mannequin, personnage et exports 3D)."""
import bpy
import numpy as np
from mathutils import Matrix

from app.core import arms


def apply(armature, frames, margin):
    """Retourne le nombre d'images corrigées."""
    scene, bones = bpy.context.scene, armature.pose.bones
    names = ["humerus_r", "ulna_r", "hand_r", "humerus_l", "ulna_l", "hand_l", "pelvis"]
    if any(n not in bones for n in names):
        return 0
    found = {"r": [], "l": []}
    for frame in frames:
        scene.frame_set(frame)
        at = {n: np.array(armature.matrix_world @ bones[n].head) for n in names}
        for s in found:
            found[s].append(arms.correction(at[f"humerus_{s}"], at[f"ulna_{s}"], at[f"hand_{s}"], at["pelvis"],
                                            at["humerus_l"], at["humerus_r"], margin))
    changed = set()
    to_armature = armature.matrix_world.to_3x3().normalized()
    for side, vectors in found.items():
        bone = bones[f"humerus_{side}"]
        for frame, vector in zip(frames, arms.smooth(vectors)):
            if np.linalg.norm(vector) < 1e-3:
                continue
            scene.frame_set(frame)
            turn = to_armature.inverted() @ Matrix(arms.matrix(vector).tolist()) @ to_armature
            matrix = (turn @ bone.matrix.to_3x3()).to_4x4()
            matrix.translation = bone.matrix.translation
            bone.matrix = matrix
            bpy.context.view_layer.update()
            if bone.rotation_mode == "QUATERNION":
                bone.keyframe_insert("rotation_quaternion", frame=frame)
            else:
                bone.keyframe_insert("rotation_euler", frame=frame)
            changed.add(frame)
    return len(changed)
