"""Mukhrij Studio — Local Ollama LLM Director adapter.

Turns a single Arabic or English idea into a structured JSON storyboard
(scene prompts, negative prompts, camera motion, duration, Arabic subtitles)
completely locally and free of API limits.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

SYSTEM_PROMPT = """You are a senior film director and cinematographer.
Given a video idea, return STRICT JSON ONLY (no markdown, no explanation) with this schema:
{
  "scenes": [
    {
      "title": "short Arabic scene title",
      "backdrop": "desert|cyber|nebula|forest|ocean|studio|volcano|minimal",
      "duration": 4.5,
      "camera": "zoom_in|zoom_out|ken_burns|pan_right|pan_left|tilt_up|orbit|dolly|static",
      "prompt": "detailed English cinematic video generation prompt",
      "negPrompt": "blurry, watermark, text, distorted faces, low quality",
      "subtitle": "concise engaging Arabic narration/subtitle line"
    }
  ]
}"""


def check_ollama(base_url: str = "http://127.0.0.1:11434", timeout: float = 2.0) -> bool:
    url = base_url.rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def generate_storyboard(
    idea: str,
    scene_count: int = 4,
    ollama_url: str = "http://127.0.0.1:11434",
    model: str = "llama3.1",
) -> dict[str, Any]:
    body = {
        "model": model,
        "stream": False,
        "format": "json",
        "system": SYSTEM_PROMPT,
        "prompt": f"Create a {scene_count}-scene cinematic video storyboard for this idea:\n{idea}",
    }
    url = ollama_url.rstrip("/") + "/api/generate"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            parsed = json.loads(data.get("response", "{}"))
            return {"ok": True, "scenes": parsed.get("scenes", [])}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
        return {"ok": False, "error": f"تعذر توليد السيناريو عبر Ollama ({ollama_url}): {e}"}
