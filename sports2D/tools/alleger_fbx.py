"""Allège un personnage .fbx (textures et, au choix, maillage). L'original n'est pas modifié.

    python tools/alleger_fbx.py modele.fbx [--texture 1024] [--qualite 85] [--maillage 0.5]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from array import array
from pathlib import Path


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--texture", type=int, default=1024, help="côté maximal des textures en pixels")
    parser.add_argument("--qualite", type=int, default=85, help="qualité JPEG")
    parser.add_argument("--maillage", type=float, default=1.0, help="part des triangles conservée (0.1 à 1)")
    parser.add_argument("--blender", help="chemin de blender.exe")
    return parser.parse_args(argv)


def reduce(args):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(args.source.resolve()))
    scene = bpy.context.scene
    scene.render.image_settings.quality = args.qualite
    with tempfile.TemporaryDirectory() as tmp:
        for number, image in enumerate(i for i in bpy.data.images if i.size[0]):
            width, height = image.size
            ratio = min(1.0, args.texture / max(width, height))
            # JPEG pour les couleurs opaques ; PNG si transparence ou données (normales, rugosité…)
            opaque = image.channels != 4
            if not opaque:
                pixels = array("f", [0.0]) * len(image.pixels)
                image.pixels.foreach_get(pixels)
                opaque = min(pixels[3::4]) > 0.999
            jpeg = opaque and image.colorspace_settings.name == "sRGB"
            image.scale(max(1, round(width * ratio)), max(1, round(height * ratio)))
            path = Path(tmp) / f"texture_{number}.{'jpg' if jpeg else 'png'}"
            image.file_format = "JPEG" if jpeg else "PNG"
            image.filepath_raw = str(path)
            image.save()
            while image.packed_file:
                image.unpack(method="REMOVE")
            image.filepath = str(path)
            image.reload()
            print(f"texture {width}x{height} -> {image.size[0]}x{image.size[1]} ({path.suffix[1:]})")
        meshes = [o for o in scene.objects if o.type == "MESH"]
        if args.maillage < 1:
            for mesh in meshes:
                if mesh.data.shape_keys:  # la réduction détruirait les expressions
                    print(f"{mesh.name} : maillage conservé (clés de forme)")
                    continue
                modifier = mesh.modifiers.new("Allege", "DECIMATE")
                modifier.ratio = max(0.1, args.maillage)
                bpy.context.view_layer.objects.active = mesh
                bpy.ops.object.modifier_move_to_index(modifier=modifier.name, index=0)
                bpy.ops.object.modifier_apply(modifier=modifier.name)
        print(f"sommets : {sum(len(m.data.vertices) for m in meshes)}")
        target = args.source.with_name(f"{args.source.stem}_leger.fbx")
        bpy.ops.export_scene.fbx(filepath=str(target.resolve()), object_types={"ARMATURE", "MESH"},
                                 path_mode="COPY", embed_textures=True, add_leaf_bones=False,
                                 bake_anim=False, apply_scale_options="FBX_SCALE_ALL")
    print(f"{args.source.stat().st_size / 1e6:.1f} Mo -> {target.stat().st_size / 1e6:.1f} Mo : {target}")


def main():
    try:
        import bpy  # noqa: F401  (présent seulement dans Blender)
    except ImportError:
        args = arguments(sys.argv[1:])
        default = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation/Blender 4.5/blender.exe"
        blender = args.blender or str(default)
        if not args.source.is_file() or not Path(blender).is_file():
            sys.exit(f"Introuvable : {args.source if not args.source.is_file() else blender}")
        sys.exit(subprocess.run([blender, "--background", "--factory-startup", "--python-exit-code", "1",
                                 "--python", __file__, "--", *sys.argv[1:]]).returncode)
    reduce(arguments(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]))


if __name__ == "__main__":
    main()
