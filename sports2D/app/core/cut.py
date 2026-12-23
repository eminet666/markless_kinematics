"""Découpe précise à l'image près (réencodage FFmpeg). La source est conservée."""
import shutil
import subprocess
from pathlib import Path


def free_name(source, folder):
    """Premier nom libre : <nom>_cut.mp4, puis _cut2, _cut3…"""
    stem, n = Path(source).stem, 1
    while (path := Path(folder) / f"{stem}_cut{n if n > 1 else ''}.mp4").exists():
        n += 1
    return path


def cut_video(source, target, start, end):
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg est introuvable dans le PATH.")
    if end <= start:
        raise ValueError("La fin doit être après le début.")
    command = ["ffmpeg", "-n", "-ss", f"{start:.3f}", "-i", str(source), "-t", f"{end - start:.3f}",
               "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-crf", "16",
               "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(target)]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise RuntimeError(done.stderr[-800:])
