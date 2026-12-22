"""Mukhrij Studio — Free Arabic/Multilingual TTS adapter using optional edge-tts."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

DEFAULT_ARABIC_VOICES = [
    "ar-IQ-BasselNeural",
    "ar-IQ-RanaNeural",
    "ar-SA-HamedNeural",
    "ar-EG-ShakirNeural",
    "ar-EG-SalmaNeural",
]


def is_edge_tts_available() -> bool:
    return shutil.which("edge-tts") is not None


def synthesize_to_file(
    text: str,
    output_path: Path,
    voice: str = "ar-IQ-BasselNeural",
    rate: str = "+0%",
) -> dict[str, Any]:
    if not text.strip():
        return {"ok": False, "error": "النص فارغ"}
    if not is_edge_tts_available():
        return {
            "ok": False,
            "error": "edge-tts غير مثبت. نفّذ: pip install edge-tts لتفعيل التعليق الصوتي العربي المجاني.",
        }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "edge-tts",
        "--voice",
        voice,
        f"--rate={rate}",
        "--text",
        text,
        "--write-media",
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        return {"ok": False, "error": res.stderr.strip() or "فشل توليد الصوت"}
    return {"ok": True, "path": str(output_path), "voice": voice}
