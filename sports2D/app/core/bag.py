"""Extrait d'un .bag (ROS1) : RVB en .mp4, profondeur en .mp4 (fausses couleurs) et .npz (mm)."""
import json
import re
import shutil
import struct
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np
from rosbags.rosbag1 import Reader
from rosbags.typesys import Stores, get_types_from_msg, get_typestore

DEPTH = ("16uc1", "mono16", "z16")
# L'infrarouge a le même encodage que la profondeur : on le reconnaît à son nom (Orbbec : capteur 1)
INFRARED = re.compile(r"frameType_1$|infra|/ir[0-9]?(/|_|$)", re.IGNORECASE)
PROFILES = {2: "color", 3: "depth"}  # types de flux Orbbec


def parse_image(raw):
    offset = 16 + struct.unpack_from("<I", raw, 12)[0]
    height, width, length = struct.unpack_from("<III", raw, offset)
    offset += 12
    encoding = raw[offset:offset + length].decode(errors="ignore").lower()
    offset += length + 5
    size = struct.unpack_from("<I", raw, offset)[0]
    return width, height, encoding, raw[offset + 4:offset + 4 + size]


def to_bgr(width, height, encoding, data):
    buffer = np.frombuffer(data, np.uint8)
    if "jpg" in encoding or "jpeg" in encoding or len(buffer) < width * height * 2:
        return cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    image = buffer.reshape((height, width, 3))
    return cv2.cvtColor(image, cv2.COLOR_RGB2BGR) if encoding == "rgb8" else image


def find_streams(reader):
    """Repère les flux d'après leur encodage, sans dépendre des noms de topics."""
    found = {}
    for conn in reader.connections:
        if conn.msgtype.endswith("/Image") and conn.msgcount:
            _, _, raw = next(reader.messages(connections=[conn]))
            kind = "depth" if parse_image(raw)[2] in DEPTH else "rgb"
            if INFRARED.search(conn.topic):
                continue
            # Couleur : ignore les flux à un canal (infrarouge)
            if kind == "rgb" and parse_image(raw)[2].startswith(("mono", "8uc1", "y8")):
                continue
            found.setdefault(kind, conn)
    return found


def calibration(reader):
    """Calibration Orbbec (couleur, profondeur, passage de l'une à l'autre), ou None."""
    store, found = get_typestore(Stores.ROS1_NOETIC), {}
    for conn in reader.connections:
        if "streamProfile" not in conn.topic:
            continue
        if conn.msgtype not in store.fielddefs:  # type propre à Orbbec, défini dans le .bag
            store.register(get_types_from_msg(getattr(conn.msgdef, "data", conn.msgdef), conn.msgtype))
        _, _, raw = next(reader.messages(connections=[conn]))
        profile = store.deserialize_ros1(raw, conn.msgtype)
        kind = PROFILES.get(profile.streamType)
        if not kind:
            continue
        found[kind] = {"width": int(profile.width), "height": int(profile.height),
                       "intrinsic": [float(v) for v in profile.cameraIntrinsic],
                       "distortion": [float(v) for v in profile.cameraDistortion]}
        if kind == "depth":
            found["depth_to_color"] = {"rotation": [float(v) for v in profile.rotationMatrix],
                                       "translation": [float(v) for v in profile.translationMatrix]}
    return found if len(found) == 3 else None


def fps_of(reader, conn):
    stamps = [t for _, t, _ in reader.messages(connections=[conn])]
    span = (stamps[-1] - stamps[0]) / 1e9 if len(stamps) > 1 else 0
    return (len(stamps) - 1) / span if span > 0 else 30.0


def video_writer(path, fps, size):
    return cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)


def free_stem(stem, data):
    stem = stem.encode("ascii", "ignore").decode().replace(" ", "_") or "capture"
    name, n = stem, 1
    while (data / f"{name}_rgb.mp4").exists() or (data / "depth" / f"{name}_depth_mm.npz").exists():
        n += 1
        name = f"{stem}_{n}"
    return name


def extract(bag, data):
    data = Path(data)
    depth_dir = data / "depth"  # hors de la liste des vidéos
    depth_dir.mkdir(parents=True, exist_ok=True)
    name = free_stem(Path(bag).stem, data)
    with Reader(Path(bag)) as reader:
        streams = find_streams(reader)
        if not streams:
            raise ValueError("aucun flux image trouvé dans ce fichier")
        total, done = sum(c.msgcount for c in streams.values()), 0
        try:
            calib = calibration(reader) if "depth" in streams else None
        except Exception as error:  # un format inconnu ne doit pas bloquer l'extraction
            print(f"Calibration illisible : {error}")
            calib = None
        if calib:  # instants des images, pour associer couleur et profondeur
            stamps = {k: [t for _, t, _ in reader.messages(connections=[c])] for k, c in streams.items()}
            start = min(s[0] for s in stamps.values())
            calib["times_ms"] = {k: [round((t - start) / 1e6, 1) for t in s] for k, s in stamps.items()}
            path = depth_dir / f"{name}_calib.json"
            path.write_text(json.dumps(calib), encoding="utf-8")
            print(f"Créé : {path}")
        elif "depth" in streams:
            print("Pas de calibration : la profondeur ne pourra pas être alignée sur la couleur")
        for kind, conn in streams.items():
            fps, writer, archive, entry = fps_of(reader, conn), None, None, None
            temp = depth_dir / f"{name}_{kind}.part.mp4"
            print(f"{kind} : {conn.msgcount} images à {fps:.2f} i/s ({conn.topic})")
            for _, _, raw in reader.messages(connections=[conn]):
                width, height, encoding, pixels = parse_image(raw)
                if kind == "rgb":
                    image = to_bgr(width, height, encoding, pixels)
                else:
                    depth = np.frombuffer(pixels, np.uint16).reshape((height, width))
                    scaled = (np.clip(depth, 0, 4000) / 4000 * 255).astype(np.uint8)
                    image = cv2.applyColorMap(scaled, cv2.COLORMAP_TURBO)
                    if entry is None:  # écriture du .npz au fil de l'eau, sans saturer la mémoire
                        archive = zipfile.ZipFile(depth_dir / f"{name}_depth_mm.npz.part", "w", zipfile.ZIP_DEFLATED)
                        entry = archive.open("depth_mm.npy", "w", force_zip64=True)
                        np.lib.format.write_array_header_1_0(entry, {
                            "descr": "<u2", "fortran_order": False, "shape": (conn.msgcount, height, width)})
                    entry.write(depth.tobytes())
                if writer is None:
                    writer = video_writer(temp, fps, (image.shape[1], image.shape[0]))
                writer.write(image)
                done += 1
                if done % 10 == 0 or done == total:
                    print(f"{100 * done // total}%|")
            writer.release()
            if archive:
                entry.close()
                archive.close()
                (depth_dir / f"{name}_depth_mm.npz.part").rename(depth_dir / f"{name}_depth_mm.npz")
            target = (data if kind == "rgb" else depth_dir) / f"{name}_{kind}.mp4"
            shutil.move(temp, target)
            print(f"Créé : {target}")


if __name__ == "__main__":
    try:
        extract(sys.argv[1], sys.argv[2])
    except Exception as error:
        sys.exit(f"Extraction impossible : {error}")
