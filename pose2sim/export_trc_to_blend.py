import os
import subprocess
import tempfile
from pathlib import Path

# 1. Chemins à vérifier / adapter si nécessaire
BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
PROJECT_DIR = Path(r"D:\GITHUB\markless_kinematics\pose2sim\DEMO3")
TRC_PATH = PROJECT_DIR / "pose-3d" / "DEMO3_P0_1-299_filt_butterworth_LSTM.trc"
OUT_BLEND = PROJECT_DIR / "DEMO3_markers.blend"

# 2. Code exécuté à l'intérieur de Blender
blender_script = f'''
import bpy

trc_path = r"{TRC_PATH}"
out_blend = r"{OUT_BLEND}"

# Nettoyage de la scène par défaut
bpy.ops.wm.read_factory_settings(use_empty=True)

with open(trc_path, 'r', encoding='utf-8') as f:
    lines = [line.strip() for line in f if line.strip()]

meta = lines[2].split('\\t')
fps = int(round(float(meta[0])))
num_markers = int(meta[3])
units = meta[4].lower()
scale = 0.001 if units == 'mm' else 1.0

header_names = lines[3].split('\\t')
marker_names = [name for name in header_names[2:] if name != '']
while len(marker_names) < num_markers:
    marker_names.append(f"Marker_{{len(marker_names)+1}}")

scene = bpy.context.scene
scene.render.fps = fps

col = bpy.data.collections.new("TRC_Markers")
scene.collection.children.link(col)

empties = []
for name in marker_names[:num_markers]:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = 'SPHERE'
    empty.empty_display_size = 0.025
    col.objects.link(empty)
    empties.append(empty)

first_frame, last_frame = None, None
for line in lines[5:]:
    parts = line.split('\\t')
    if len(parts) < 2 + 3 * num_markers:
        continue
    frame_idx = int(parts[0])
    if first_frame is None:
        first_frame = frame_idx
    last_frame = frame_idx

    for m_idx, empty in enumerate(empties):
        base = 2 + m_idx * 3
        try:
            x = float(parts[base]) * scale
            y = float(parts[base + 1]) * scale
            z = float(parts[base + 2]) * scale
        except ValueError:
            continue
        # Conversion OpenSim (Y-up) -> Blender (Z-up)
        empty.location = (x, -z, y)
        empty.keyframe_insert(data_path="location", frame=frame_idx)

if first_frame is not None and last_frame is not None:
    scene.frame_start = first_frame
    scene.frame_end = last_frame
    scene.frame_set(first_frame)

bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print(f"OK : {{out_blend}} généré ({{len(empties)}} marqueurs, frames {{first_frame}}-{{last_frame}}, {{fps}} fps).")
'''

# 3. Exécution de Blender en mode arrière-plan depuis votre .venv311
if not Path(BLENDER_EXE).exists():
    raise FileNotFoundError(f"Blender 4.5 introuvable ici : {BLENDER_EXE}\nModifiez BLENDER_EXE dans le script.")
if not TRC_PATH.exists():
    raise FileNotFoundError(f"Fichier TRC introuvable : {TRC_PATH}")

with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as tmp:
    tmp.write(blender_script)
    tmp_script_path = tmp.name

try:
    subprocess.run(
        [BLENDER_EXE, "--background", "--python", tmp_script_path],
        check=True
    )
finally:
    os.remove(tmp_script_path)