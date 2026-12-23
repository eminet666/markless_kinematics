"""Exécuté par Blender : importe les .bvh puis exporte. Usage : ... --python ce_fichier -- job.json"""
import json
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

FBX = dict(use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=True,
           bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, axis_forward="-Z", axis_up="Y")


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


def export(objects, base, formats):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    if "fbx_unity" in formats:
        bpy.ops.export_scene.fbx(filepath=f"{base}_unity.fbx", apply_scale_options="FBX_SCALE_ALL", **FBX)
    if "fbx_unreal" in formats:
        bpy.ops.export_scene.fbx(filepath=f"{base}_unreal.fbx", apply_scale_options="FBX_SCALE_NONE", **FBX)
    if "glb" in formats:
        bpy.ops.export_scene.gltf(filepath=f"{base}.glb", export_format="GLB", use_selection=True)


def main(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene, people, last = bpy.context.scene, [], 1
    for number, person in enumerate(job["people"]):
        bpy.ops.import_anim.bvh(filepath=person["bvh"], update_scene_fps=True, update_scene_duration=True)
        armature = bpy.context.object
        armature.name = armature.data.name = person["name"]
        last = max(last, int(armature.animation_data.action.frame_range[1]))
        objects = [armature] + ([add_mannequin(armature)] if job["mannequin"] else [])
        people.append((armature.name, objects))
        print(f"{100 * (number + 1) // (2 * len(job['people']))}%|", flush=True)
    scene.frame_start, scene.frame_end = 1, last
    base = Path(job["out"]) / job["stem"]
    groups = [(f"{base}_{name}", objs) for name, objs in people] if job["separate"] else [
        (str(base), [o for _, objs in people for o in objs])]
    for path, objects in groups:
        export(objects, path, job["formats"])
        if "blend" in job["formats"]:
            # Les autres personnes sont retirées le temps d'enregistrer ce fichier
            others = [(o, c) for o in scene.objects if o not in objects for c in o.users_collection]
            for obj, collection in others:
                collection.objects.unlink(obj)
            bpy.ops.wm.save_as_mainfile(filepath=f"{path}.blend", copy=True)
            for obj, collection in others:
                collection.objects.link(obj)
    print("100%|")
    print(f"Exports créés dans {job['out']}")


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8")))
