"""Exécuté par Blender : importe les .bvh, les place et les synchronise, puis exporte. Usage : ... --python ce_fichier -- job.json"""
import json
import sys
from math import atan2, cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # racine du projet

from app.blender import retarget, spread  # noqa: E402
from app.core import aframe, arms, placement  # noqa: E402

FBX = dict(use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=True,
           bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, axis_forward="-Z", axis_up="Y")
FEET, SOLE = placement.FEET, placement.SOLE


def capsule(start, end, r0, r1, lateral, width, sides=12):
    """Volume arrondi entre deux points ; width élargit la section selon l'axe lateral."""
    axis = end - start
    length, axis = axis.length, axis.normalized()
    side = lateral - axis * lateral.dot(axis)
    side = side.normalized() if side.length > 1e-4 else axis.orthogonal().normalized()
    other = axis.cross(side)
    rings = [(-0.9 * r0, 0.4 * r0), (-0.5 * r0, 0.87 * r0), (0, r0),
             (length, r1), (length + 0.5 * r1, 0.87 * r1), (length + 0.9 * r1, 0.4 * r1)]
    angles = [2 * pi * i / sides for i in range(sides)]
    vertices = [start + axis * t + (side * cos(a) * width + other * sin(a)) * r for t, r in rings for a in angles]
    faces = [(k * sides + i, k * sides + (i + 1) % sides, (k + 1) * sides + (i + 1) % sides, (k + 1) * sides + i)
             for k in range(len(rings) - 1) for i in range(sides)]
    faces += [tuple(reversed(range(sides))), tuple(range((len(rings) - 1) * sides, len(rings) * sides))]
    return vertices, faces


def body_parts(bones):
    """(os porteur, début, fin, rayon début, rayon fin, élargissement) pour le modèle Pose2Sim."""
    at = {b.name: b.head_local.copy() for b in bones}
    up = Vector((0, 0, 1))
    size = (at["head"].z + 0.2) / 1.73  # proportionnel à la personne
    neck, chest = at["head"], at["torso"]
    parts = [("torso", chest + up * 0.06, neck - up * 0.12, 0.10, 0.12, 1.35),
             ("torso", neck - up * 0.08, neck + up * 0.02, 0.045, 0.045, 1),
             ("head", neck + up * 0.08, neck + up * 0.13, 0.095, 0.095, 0.9),
             ("pelvis", at["femur_r"] + up * 0.04, at["femur_l"] + up * 0.04, 0.095, 0.095, 1)]
    for s in ("_r", "_l"):
        hip, knee, ankle = at["femur" + s], at["tibia" + s], at["talus" + s]
        heel, toes = at["calcn" + s], at["toes" + s]
        shoulder, elbow, forearm, wrist = (at[n + s] for n in ("humerus", "ulna", "radius", "hand"))
        parts += [("femur" + s, hip, knee, 0.075, 0.05, 1), ("tibia" + s, knee, ankle, 0.05, 0.033, 1),
                  ("calcn" + s, heel + up * 0.02, toes + up * 0.02, 0.035, 0.035, 1.2),
                  ("toes" + s, toes + up * 0.02, toes + up * 0.02 + (toes - heel).normalized() * 0.05, 0.03, 0.02, 1.2),
                  ("torso", neck - up * 0.16, shoulder, 0.06, 0.055, 1),
                  ("humerus" + s, shoulder, elbow, 0.048, 0.036, 1), ("radius" + s, forearm, wrist, 0.036, 0.025, 1),
                  ("hand" + s, wrist, wrist + (wrist - forearm).normalized() * 0.13, 0.03, 0.018, 1.3)]
    return [(n, a, b, r0 * size, r1 * size, w) for n, a, b, r0, r1, w in parts]


def add_mannequin(armature):
    """Mannequin lié au squelette : visible et exportable."""
    bones = armature.data.bones
    try:
        parts = body_parts(bones)
        lateral = bones["femur_l"].head_local - bones["femur_r"].head_local
    except KeyError:  # autre modèle de squelette : un volume simple par os
        parts = [(b.name, b.head_local, b.tail_local, 0.04, 0.03, 1) for b in bones if b.length >= 0.02]
        lateral = Vector((0, 1, 0))
    vertices, faces, groups = [], [], {}
    for name, start, end, r0, r1, width in parts:
        points, polygons = capsule(start, end, r0, r1, lateral, width)
        offset = len(vertices)
        faces += [tuple(i + offset for i in f) for f in polygons]
        vertices += points
        groups.setdefault(name, []).extend(range(offset, len(vertices)))
    mesh = bpy.data.meshes.new(armature.name + "_mesh")
    mesh.from_pydata(vertices, [], faces)
    body = bpy.data.objects.new(armature.name + "_corps", mesh)
    bpy.context.collection.objects.link(body)
    for name, indices in groups.items():
        body.vertex_groups.new(name=name).add(indices, 1.0, "REPLACE")
    body.parent = armature
    body.modifiers.new("Armature", "ARMATURE").object = armature
    armature.data.display_type = "STICK"  # traits fins, pour ne pas masquer le mannequin
    return body


def root_bone(armature):
    return next(b for b in armature.data.bones if not b.parent)


def lowest_foot(armature):
    """Hauteur du pied le plus bas à l'image courante."""
    bones = [armature.pose.bones[n] for n in FEET if n in armature.pose.bones]
    points = [b.head for b in bones] or [p for b in armature.pose.bones for p in (b.head, b.tail)]
    return min((armature.matrix_world @ p).z for p in points)


def heading(armature):
    """Angle au sol de la ligne des hanches à l'image courante (None sans fémurs)."""
    bones = armature.pose.bones
    if "femur_r" not in bones or "femur_l" not in bones:
        return None
    hips = armature.matrix_world.to_3x3() @ (bones["femur_l"].head - bones["femur_r"].head)
    return atan2(hips.y, hips.x)


def turn_rest_pose(armature):
    """Oriente la T-pose (image 1) comme la première image de mouvement (image 2)."""
    scene, pose = bpy.context.scene, armature.pose.bones[root_bone(armature).name]
    scene.frame_set(2)
    target, motion = heading(armature), pose.rotation_euler.copy()
    scene.frame_set(1)
    current = heading(armature)
    if target is None or current is None or pose.rotation_mode in ("QUATERNION", "AXIS_ANGLE"):
        return
    pivot = Matrix.Translation(armature.matrix_world @ pose.head)
    turn = pivot @ Matrix.Rotation(target - current, 4, "Z") @ pivot.inverted()
    matrix = armature.matrix_world.inverted() @ turn @ armature.matrix_world @ pose.matrix
    local = pose.bone.matrix_local.inverted() @ matrix  # os racine, sans parent
    pose.rotation_euler = local.to_euler(pose.rotation_mode, motion)
    pose.keyframe_insert("rotation_euler", frame=1)


def read_tracks(armature):
    """Bassin et pied le plus bas, images de mouvement seules (l'image 1 est la T-pose)."""
    scene, name, track, feet = bpy.context.scene, root_bone(armature).name, [], []
    for frame in range(2, int(armature.animation_data.action.frame_range[1]) + 1):
        scene.frame_set(frame)
        track.append(armature.matrix_world @ armature.pose.bones[name].head)
        feet.append(lowest_foot(armature))
    return track, feet


def move_pelvis(armature, track, deltas, lifts, rest_lift):
    """Écrit les clés du bassin décalé. La T-pose suit la première position."""
    bone = root_bone(armature)
    pose = armature.pose.bones[bone.name]
    to_local = (armature.matrix_world @ bone.matrix_local).to_3x3().inverted()
    scene = bpy.context.scene
    scene.frame_set(1)
    rest = armature.matrix_world @ pose.head
    first = track[0] + Vector((*deltas[0], 0))
    moves = [Vector((first.x - rest.x, first.y - rest.y, rest_lift))]
    moves += [Vector((*d, lift)) for d, lift in zip(deltas, lifts)]
    for frame, move in enumerate(moves, start=1):
        scene.frame_set(frame)
        pose.location = pose.location + to_local @ move
        pose.keyframe_insert("location", frame=frame)


def curves(action):
    """Courbes d'animation, avec les actions à couches (4.4+) ou anciennes."""
    if getattr(action, "layers", None):
        return [c for layer in action.layers for strip in layer.strips
                for bag in strip.channelbags for c in bag.fcurves]
    return list(action.fcurves)


def retime(armature, offset, tpose, end):
    """Image 1 = début de l'analyse ; T-pose en image 0 ou supprimée."""
    for curve in curves(armature.animation_data.action):
        keys = curve.keyframe_points
        rest, first = keys[0].co.y, keys[1].co.y
        keys.remove(keys[0])
        for key in keys:
            key.co.x += offset - 1
            key.handle_left.x += offset - 1
            key.handle_right.x += offset - 1
        # Entrée tardive ou sortie anticipée : pose tenue, toutes les animations ont la même durée
        added = ([(0, rest)] if tpose else []) + ([(1, first)] if offset else [])
        if keys[-1].co.x < end:
            added.append((end, keys[-1].co.y))
        for frame, value in added:
            keys.insert(frame, value, options={"FAST"}).interpolation = "LINEAR"
        keys.sort()
        curve.update()


def place(armatures, job, end):
    tracks, feet = zip(*[read_tracks(a) for a in armatures])
    deltas, all_lifts = placement.offsets(tracks, feet, job["placement"], job["separate"],
                                          job["ground"], job["fps"])
    for armature, track, delta, lifts, person in zip(armatures, tracks, deltas, all_lifts, job["people"]):
        rest_lift = 0.0
        if job["tpose"]:
            turn_rest_pose(armature)
        if job["ground"]:
            bpy.context.scene.frame_set(1)
            rest_lift = SOLE - lowest_foot(armature)
        move_pelvis(armature, track, delta, lifts, rest_lift)
        retime(armature, person["offset"], job["tpose"], end)


def read_rotations(armature):
    """Rotations de l'image 1 (T-pose écrite par Pose2Sim), avant tout recalage."""
    bpy.context.scene.frame_set(1)
    return {b.name: b.matrix_basis.to_3x3().to_4x4() for b in armature.pose.bones}


def unity_rig(armature, tpose, frames):
    """Fait de la T-pose, tournée vers l'avant, la pose de repos. Le mouvement ne change pas.

    Unity (Humanoid) lit la pose de repos, qui a les bras le long du corps dans le .bvh.
    """
    scene, pose, root = bpy.context.scene, armature.pose.bones, root_bone(armature).name
    motion = []  # matrices des os (repère de l'armature) à chaque image
    for frame in frames:
        scene.frame_set(frame)
        motion.append({b.name: b.matrix.copy() for b in pose})
    action = armature.animation_data.action
    armature.animation_data.action = None
    for bone in pose:
        bone.matrix_basis = tpose[bone.name]
    bpy.context.view_layer.update()
    angle = heading(armature)  # 0 : hanche gauche vers +X, personnage face à -Y
    if angle is not None:
        head = pose[root].head.copy()
        matrix = Matrix.Rotation(-angle, 4, "Z") @ Matrix.Translation(-head) @ pose[root].matrix
        pose[root].matrix = Matrix.Translation((0, 0, head.z)) @ matrix
        bpy.context.view_layer.update()
    pose[root].location += pose[root].bone.matrix_local.to_3x3().inverted() @ Vector((0, 0, SOLE - lowest_foot(armature)))
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.data.actions.remove(action)
    armature.animation_data.action = bpy.data.actions.new(armature.name)
    bones, previous = armature.data.bones, {}
    for frame, matrices in zip(frames, motion):
        for bone in pose:  # parents avant enfants
            rest, parent = bones[bone.name].matrix_local, bones[bone.name].parent
            local = matrices[bone.name]
            if parent:
                rest = parent.matrix_local.inverted() @ rest
                local = matrices[parent.name].inverted() @ local
            basis = rest.inverted() @ local
            bone.rotation_mode = "QUATERNION"
            rotation = basis.to_quaternion()
            if bone.name in previous:
                rotation.make_compatible(previous[bone.name])
            bone.rotation_quaternion = previous[bone.name] = rotation
            bone.keyframe_insert("rotation_quaternion", frame=frame)
            if not parent:
                bone.location = basis.to_translation()
                bone.keyframe_insert("location", frame=frame)


def export_unity(armatures, people, rotations, base, mannequin):
    """Un .fbx par personne : Unity crée un seul avatar Humanoid par fichier."""
    scene = bpy.context.scene
    frames = range(scene.frame_start, scene.frame_end + 1)
    for armature, (name, objects), tpose in zip(armatures, people, rotations):
        for body in objects[1:]:
            bpy.data.objects.remove(body)
        unity_rig(armature, tpose, frames)
        objects = [armature] + ([add_mannequin(armature)] if mannequin else [])
        export(objects, f"{base}_{name}", ["fbx_unity"])


def export(objects, base, formats):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    if "fbx_unity" in formats:
        bpy.ops.export_scene.fbx(filepath=f"{base}_unity.fbx", apply_scale_options="FBX_SCALE_ALL", **FBX)
    if "fbx_unreal" in formats:
        bpy.ops.export_scene.fbx(filepath=f"{base}_unreal.fbx", apply_scale_options="FBX_SCALE_NONE", **FBX)
    if "glb" in formats:
        bpy.ops.export_scene.gltf(filepath=f"{base}.glb", export_format="GLB", use_selection=True,
                                  export_animation_mode="ACTIVE_ACTIONS")  # une seule animation, synchrone


def main(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene, people, last = bpy.context.scene, [], 1
    armatures, rotations = [], []
    for number, person in enumerate(job["people"]):
        bpy.ops.import_anim.bvh(filepath=person["bvh"], update_scene_fps=True, update_scene_duration=True)
        armature = bpy.context.object
        armature.name = armature.data.name = person["name"]
        frames = int(armature.animation_data.action.frame_range[1]) - 1  # sans la T-pose
        if frames < 1:
            raise ValueError(f"{person['bvh']} ne contient aucune image de mouvement")
        last = max(last, person["offset"] + frames)
        armatures.append(armature)
        rotations.append(read_rotations(armature))
        objects = [armature] + ([add_mannequin(armature)] if job["mannequin"] else [])
        people.append((armature.name, objects))
        print(f"{100 * (number + 1) // (2 * len(job['people']))}%|", flush=True)
    place(armatures, job, last)
    scene.frame_start, scene.frame_end = 0 if job["tpose"] else 1, last
    if job["fps"]:  # cadence réelle de la vidéo, 29,97 compris
        scene.render.fps = round(job["fps"])
        scene.render.fps_base = scene.render.fps / job["fps"]
    scene.frame_set(scene.frame_start)
    for warning in job["warnings"]:
        print(f"Attention : {warning}")
    base = Path(job["out"]) / job["stem"]
    margin = arms.LEVELS.get(job.get("arms", "Non"))
    if margin is not None:
        frames = range(scene.frame_start, scene.frame_end + 1)
        for armature, (name, _) in zip(armatures, people):
            print(f"{name} : bras écartés sur {spread.apply(armature, frames, margin)} image(s)")
    shown = people
    if job.get("character"):  # Unity garde le squelette : il fait lui-même le transfert
        frames = range(scene.frame_start, scene.frame_end + 1)
        shown = [(name, retarget.apply(armature, tpose, job["character"], name, frames, heading, SOLE))
                 for armature, (name, _), tpose in zip(armatures, people, rotations)]
    groups = [(f"{base}_{name}", objs) for name, objs in shown] if job["separate"] else [
        (str(base), [o for _, objs in shown for o in objs])]
    for path, objects in groups:
        export(objects, path, [f for f in job["formats"] if f != "fbx_unity"])
        if "blend" in job["formats"]:
            # Les autres personnes sont retirées le temps d'enregistrer ce fichier
            others = [(o, c) for o in scene.objects if o not in objects for c in o.users_collection]
            for obj, collection in others:
                collection.objects.unlink(obj)
            bpy.ops.wm.save_as_mainfile(filepath=f"{path}.blend", copy=True)
            for obj, collection in others:
                collection.objects.link(obj)
    if "glb" in job["formats"]:
        aframe.write(job["out"], job["stem"])
    if "fbx_unity" in job["formats"]:  # en dernier : la pose de repos est modifiée
        export_unity(armatures, people, rotations, base, job["mannequin"])
    print("100%|")
    print(f"Exports créés dans {job['out']}")


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8")))
