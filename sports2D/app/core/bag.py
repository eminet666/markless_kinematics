"""Extrait d'un .bag (ROS1) : RVB en .mp4, profondeur en .mp4 (fausses couleurs) et .npz (mm)."""
import shutil
import struct
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np
from rosbags.rosbag1 import Reader

DEPTH = ("16uc1", "mono16", "z16")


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
            # Couleur : ignore les flux à un canal (infrarouge)
            if kind == "rgb" and parse_image(raw)[2].startswith(("mono", "8uc1", "y8")):
                continue
            found.setdefault(kind, conn)
    return found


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
