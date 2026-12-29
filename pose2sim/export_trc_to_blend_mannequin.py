import os
import subprocess
import tempfile
from pathlib import Path

# 1. Chemins
BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
PROJECT_DIR = Path(r"D:\GITHUB\markless_kinematics\pose2sim\DEMO3")
# On utilise le fichier filtré (sans les marqueurs virtuels LSTM qui polluent l'affichage)
TRC_PATH = PROJECT_DIR / "pose-3d" / "DEMO3_1-299_filt_butterworth.trc"
OUT_BLEND = PROJECT_DIR / "DEMO3_mannequin_clean.blend"

blender_script = f'''
import bpy
from mathutils import Vector

trc_path = r"{TRC_PATH}"
out_blend = r"{OUT_BLEND}"

bpy.ops.wm.read_factory_settings(use_empty=True)

with open(trc_path, 'r', encoding='utf-8') as f:
    lines = [line.rstrip('\\r\\n') for line in f if line.strip()]

meta = lines[2].split('\\t')
fps = int(round(float(meta[0])))
num_markers = int(meta[3])
units = meta[4].lower()
scale = 0.001 if units == 'mm' else 1.0

# Lecture stricte des noms de marqueurs (1 nom toutes les 3 colonnes)
raw_headers = lines[3].split('\\t')
marker_names = []
for i in range(2, len(raw_headers), 3):
    name = raw_headers[i].strip()
    if name:
        marker_names.append(name)
while len(marker_names) < num_markers:
    marker_names.append(f"Marker_{{len(marker_names)+1}}")

scene = bpy.context.scene
scene.render.fps = fps

col_joints = bpy.data.collections.new("Mannequin_Joints")
col_bones = bpy.data.collections.new("Mannequin_Segments")
scene.collection.children.link(col_joints)
scene.collection.children.link(col_bones)

def make_mat(name, color):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = 0.35
    return mat

mat_joint = make_mat("Mat_Joint", (0.12, 0.45, 0.85, 1.0))  # Bleu
mat_bone = make_mat("Mat_Segment", (0.85, 0.85, 0.85, 1.0)) # Gris clair
mat_head = make_mat("Mat_Head", (0.95, 0.55, 0.15, 1.0))    # Orange

# Liste des vraies articulations anatomiques à afficher
VISIBLE_JOINTS = {{
    "Hip", "RHip", "RKnee", "RAnkle", "RBigToe", "RSmallToe", "RHeel",
    "LHip", "LKnee", "LAnkle", "LBigToe", "LSmallToe", "LHeel",
    "Neck", "Head", "RShoulder", "RElbow", "RWrist", "LShoulder", "LElbow", "LWrist"
}}

# Création des sphères uniquement pour les vraies articulations
joints = {{}}
for name in marker_names[:num_markers]:
    if name not in VISIBLE_JOINTS:
        continue
    radius = 0.085 if name == "Head" else 0.025
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=radius, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat_head if name == "Head" else mat_joint)
    for c in obj.users_collection:
        c.objects.unlink(obj)
    col_joints.objects.link(obj)
    joints[name] = obj

# Stockage des positions par frame
frames_data = {{}}
first_frame, last_frame = None, None
for line in lines[5:]:
    parts = line.split('\\t')
    if len(parts) < 2 + 3 * num_markers:
        continue
    frame_idx = int(parts[0])
    if first_frame is None:
        first_frame = frame_idx
    last_frame = frame_idx
    frames_data[frame_idx] = {{}}

    for m_idx, name in enumerate(marker_names[:num_markers]):
        base = 2 + m_idx * 3
        try:
            x = float(parts[base]) * scale
            y = float(parts[base + 1]) * scale
            z = float(parts[base + 2]) * scale
            pos = Vector((x, -z, y))
            frames_data[frame_idx][name] = pos
            if name in joints:
                obj = joints[name]
                obj.location = pos
                obj.keyframe_insert(data_path="location", frame=frame_idx)
        except ValueError:
            continue

# Définition propre des segments du mannequin
SEGMENT_PAIRS = [
    # Tronc & Épaules
    ("Hip", "Neck", 0.042),
    ("Neck", "Head", 0.030),
    ("LShoulder", "RShoulder", 0.032),
    ("Neck", "RShoulder", 0.026),
    ("Neck", "LShoulder", 0.026),
    ("LHip", "RHip", 0.034),
    # Bras droit
    ("RShoulder", "RElbow", 0.026),
    ("RElbow", "RWrist", 0.022),
    # Bras gauche
    ("LShoulder", "LElbow", 0.026),
    ("LElbow", "LWrist", 0.022),
    # Jambe droite
    ("RHip", "RKnee", 0.040),
    ("RKnee", "RAnkle", 0.032),
    ("RAnkle", "RHeel", 0.020),
    ("RAnkle", "RBigToe", 0.020),
    ("RHeel", "RBigToe", 0.018),
    # Jambe gauche
    ("LHip", "LKnee", 0.040),
    ("LKnee", "LAnkle", 0.032),
    ("LAnkle", "LHeel", 0.020),
    ("LAnkle", "LBigToe", 0.020),
    ("LHeel", "LBigToe", 0.018),
]

def create_and_animate_segment(name_a, name_b, radius):
    if name_a not in frames_data[first_frame] or name_b not in frames_data[first_frame]:
        return False

    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=radius, depth=1.0, location=(0, 0, 0))
    cyl = bpy.context.active_object
    cyl.name = f"Seg_{{name_a}}_{{name_b}}"
    cyl.rotation_mode = 'QUATERNION'
    cyl.data.materials.append(mat_bone)

    for c in cyl.users_collection:
        c.objects.unlink(cyl)
    col_bones.objects.link(cyl)

    z_axis = Vector((0.0, 0.0, 1.0))
    for frame_idx, fdict in frames_data.items():
        if name_a not in fdict or name_b not in fdict:
            continue
        p_a = fdict[name_a]
        p_b = fdict[name_b]
        diff = p_b - p_a
        length = diff.length
        if length < 1e-4:
            continue

        cyl.location = (p_a + p_b) * 0.5
        cyl.rotation_quaternion = z_axis.rotation_difference(diff.normalized())
        cyl.scale = (1.0, 1.0, length)

        cyl.keyframe_insert(data_path="location", frame=frame_idx)
        cyl.keyframe_insert(data_path="rotation_quaternion", frame=frame_idx)
        cyl.keyframe_insert(data_path="scale", frame=frame_idx)
    return True

created = sum(1 for a, b, r in SEGMENT_PAIRS if create_and_animate_segment(a, b, r))

if first_frame is not None and last_frame is not None:
    scene.frame_start = first_frame
    scene.frame_end = last_frame
    scene.frame_set(first_frame)

bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print(f"OK : {{out_blend}} généré ({{len(joints)}} articulations, {{created}} segments, frames {{first_frame}}-{{last_frame}}).")
'''

if not Path(BLENDER_EXE).exists():
    raise FileNotFoundError(f"Blender 4.5 introuvable : {BLENDER_EXE}")
if not TRC_PATH.exists():
    raise FileNotFoundError(f"Fichier TRC introuvable : {TRC_PATH}")

with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as tmp:
    tmp.write(blender_script)
    tmp_script_path = tmp.name

try:
    subprocess.run([BLENDER_EXE, "--background", "--python", tmp_script_path], check=True)
finally:
    os.remove(tmp_script_path)