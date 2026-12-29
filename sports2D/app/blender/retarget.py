"""Transfère le mouvement placé d'un squelette .bvh sur un personnage Mixamo en T-pose."""
import bpy
from mathutils import Matrix, Vector

# os Mixamo : (os du .bvh, segment (début, fin) qui donne sa direction ou None)
MAP = {"Hips": ("pelvis", None), "Head": ("head", None)}
for side, s in (("Right", "_r"), ("Left", "_l")):
    MAP.update({
        side + "UpLeg": ("femur" + s, ("femur" + s, "tibia" + s)),
        side + "Leg": ("tibia" + s, ("tibia" + s, "talus" + s)),
        side + "Foot": ("calcn" + s, None), side + "ToeBase": ("toes" + s, None),
        side + "Arm": ("humerus" + s, ("humerus" + s, "ulna" + s)),
        side + "ForeArm": ("radius" + s, ("ulna" + s, "hand" + s)),
        side + "Hand": ("hand" + s, ("ulna" + s, "hand" + s))})
SPINE = {"Spine": 1 / 3, "Spine1": 2 / 3, "Spine2": 1.0}  # part de la flexion du torse
FEET = ("RightFoot", "LeftFoot", "RightToeBase", "LeftToeBase")


def short(name):
    return name.rsplit(":", 1)[-1]  # « mixamorig:Hips » -> « Hips »


def load(path, name):
    """Importe le personnage ; retourne (armature, maillages)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, use_anim=False)
    new = [o for o in bpy.data.objects if o not in before]
    rig = next((o for o in new if o.type == "ARMATURE"), None)
    meshes = [o for o in new if o.type == "MESH"]
    if not rig or not meshes:
        raise ValueError("personnage : il faut un .fbx avec squelette et skin")
    missing = {"Hips", "Spine", "LeftArm", "RightArm", "LeftUpLeg", "RightUpLeg"} - {short(b.name) for b in rig.data.bones}
    if missing:
        raise ValueError(f"personnage : os Mixamo absents ({', '.join(sorted(missing))})")
    rig.name = f"{name}_perso"
    if rig.animation_data:
        rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    return rig, meshes


def leg(points, names):
    hip, knee, ankle = (points[n] for n in names)
    return (knee - hip).length + (ankle - knee).length


def reference(source, tpose, heading):
    """Orientations et positions du .bvh dans sa pose de référence, face à -Y (comme Mixamo)."""
    data = source.animation_data
    action, slot = data.action, getattr(data, "action_slot", None)
    data.action = None
    for bone in source.pose.bones:
        bone.matrix_basis = tpose[bone.name]
    bpy.context.view_layer.update()
    angle = heading(source)
    turn = Matrix.Rotation(-(angle or 0), 3, "Z")
    world = source.matrix_world
    rotations = {b.name: turn @ (world @ b.matrix).to_3x3().normalized() for b in source.pose.bones}
    points = {b.name: turn @ (world @ b.head) for b in source.pose.bones}
    data.action = action
    if slot:
        data.action_slot = slot
    return rotations, points


def apply(source, tpose, path, name, frames, heading, sole):
    """Retourne les objets du personnage animé comme source."""
    rig, meshes = load(path, name)
    ref, points = reference(source, tpose, heading)
    world = rig.matrix_world.copy()
    bones = list(rig.data.bones)  # parents avant enfants
    rest = {b.name: (world @ b.matrix_local).to_3x3().normalized() for b in bones}
    head = {b.name: world @ b.head_local for b in bones}
    named = {short(b.name): b.name for b in bones}
    # Le personnage prend la taille de la personne (longueur des jambes)
    scale = leg(points, ("femur_r", "tibia_r", "talus_r")) / leg(
        head, [named[n] for n in ("RightUpLeg", "RightLeg", "RightFoot")])
    rig.matrix_world = Matrix.Scale(scale, 4) @ world
    head = {k: v * scale for k, v in head.items()}

    # Redressement : amène chaque segment de référence sur la direction du personnage en T-pose
    fix = {}
    for target, (origin, segment) in MAP.items():
        if segment and target in named:
            child = {"UpLeg": "Leg", "Leg": "Foot", "Arm": "ForeArm", "ForeArm": "Hand", "Hand": "Hand"}
            side = "Left" if target.startswith("Left") else "Right"
            part = target[len(side):]
            start, end = (side + "ForeArm", side + "Hand") if part == "Hand" else (target, side + child[part])
            wanted = head[named[end]] - head[named[start]]
            found = points[segment[1]] - points[segment[0]]
            fix[origin] = found.rotation_difference(wanted).to_matrix()
    base = {n: fix.get(n, Matrix.Identity(3)) @ r for n, r in ref.items()}

    rig.animation_data_create().action = bpy.data.actions.new(rig.name)
    hips, previous, scene = named["Hips"], {}, bpy.context.scene
    for frame in frames:
        scene.frame_set(frame)
        sw = source.matrix_world
        delta = {n: (sw @ source.pose.bones[n].matrix).to_3x3().normalized() @ base[n].inverted() for n in base}
        low = min((sw @ source.pose.bones[n].head).z for n in ("calcn_r", "calcn_l", "toes_r", "toes_l"))
        pelvis = sw @ source.pose.bones["pelvis"].head
        turned, at = {}, {}
        for bone in bones:
            key, parent = short(bone.name), bone.parent.name if bone.parent else None
            follow = turned[parent] @ rest[parent].inverted() if parent else Matrix.Identity(3)
            if key in MAP and MAP[key][0] in delta:
                turned[bone.name] = delta[MAP[key][0]] @ rest[bone.name]
            elif key in SPINE:
                part = delta["pelvis"].to_quaternion().slerp(delta["torso"].to_quaternion(), SPINE[key])
                turned[bone.name] = part.to_matrix() @ rest[bone.name]
            else:
                turned[bone.name] = follow @ rest[bone.name]
            at[bone.name] = at[parent] + follow @ (head[bone.name] - head[parent]) if parent else head[bone.name]
            pose = rig.pose.bones[bone.name]
            pose.rotation_mode = "QUATERNION"
            rotation = ((follow @ rest[bone.name]).inverted() @ turned[bone.name]).to_quaternion()
            if bone.name in previous:
                rotation.make_compatible(previous[bone.name])
            pose.rotation_quaternion = previous[bone.name] = rotation
            pose.keyframe_insert("rotation_quaternion", frame=frame)
        # Bassin : même position au sol ; hauteur réglée sur le pied le plus bas
        # Chaque point du pied est comparé à sa propre hauteur debout (cheville plus haute que l'orteil)
        clearance = min(at[named[n]].z - head[named[n]].z for n in FEET if n in named)
        wanted = Vector((pelvis.x, pelvis.y, at[hips].z - clearance + low - sole))
        pose = rig.pose.bones[hips]
        to_local = (rig.matrix_world @ rig.data.bones[hips].matrix_local).to_3x3().inverted()
        pose.location = to_local @ (wanted - head[hips])
        pose.keyframe_insert("location", frame=frame)
    return [rig, *meshes]
