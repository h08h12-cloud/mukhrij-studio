"""Mukhrij Studio — FFmpeg cinematic MP4 renderer.

Combines image or AI-generated video clips into an H.264 MP4 with optional
color grading, zoompan motion, audio mixing, and custom resolution/FPS.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def render_image_scene(
    image_path: Path,
    output_path: Path,
    duration: float = 4.5,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    camera: str = "zoom_in",
    brightness: float = 1.0,
    contrast: float = 1.05,
    saturation: float = 1.08,
) -> dict[str, Any]:
    if not has_ffmpeg():
        return {"ok": False, "error": "ffmpeg غير مثبت على هذا الجهاز."}

    total_frames = max(1, int(round(duration * fps)))
    if camera == "zoom_out":
        zoom_expr = f"if(eq(on,1),1.18,max(1.0,zoom-0.18/{total_frames}))"
        x_expr, y_expr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif camera == "pan_right":
        zoom_expr = "1.14"
        x_expr = f"(iw-iw/zoom)*on/{total_frames}"
        y_expr = "ih/2-(ih/zoom/2)"
    elif camera == "pan_left":
        zoom_expr = "1.14"
        x_expr = f"(iw-iw/zoom)*(1-on/{total_frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif camera == "static":
        zoom_expr = "1.0"
        x_expr, y_expr = "0", "0"
    else:
        zoom_expr = f"min(zoom+0.18/{total_frames},1.20)"
        x_expr, y_expr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"

    eq_b = round(brightness - 1.0, 3)
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d={total_frames}:s={width}x{height}:fps={fps},"
        f"eq=brightness={eq_b}:contrast={contrast}:saturation={saturation},"
        "format=yuv420p"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-vf", vf,
        "-t", str(duration),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        return {"ok": False, "error": res.stderr[-400:]}
    return {"ok": True, "path": str(output_path)}


def concat_clips(
    clip_paths: list[Path],
    output_path: Path,
    audio_path: Path | None = None,
) -> dict[str, Any]:
    if not has_ffmpeg():
        return {"ok": False, "error": "ffmpeg غير مثبت على هذا الجهاز."}
    if not clip_paths:
        return {"ok": False, "error": "لا توجد مقاطع للدمج."}

    list_file = output_path.parent / "_concat_list.txt"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    list_file.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in clip_paths),
        encoding="utf-8",
    )

    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file)]
    if audio_path and audio_path.exists():
        cmd += ["-i", str(audio_path), "-shortest", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "copy", str(output_path)]

    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    list_file.unlink(missing_ok=True)
    if res.returncode != 0:
        return {"ok": False, "error": res.stderr[-400:]}
    return {"ok": True, "path": str(output_path)}
