"""Mukhrij Studio — ComfyUI API adapter for unlimited local AI video generation.

Supports editable JSON workflow templates (Wan 2.1/2.2, LTX-Video, HunyuanVideo, CogVideoX)
running on a user's own GPU via ComfyUI (default: http://127.0.0.1:8188).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / "workflows"

MODEL_TO_TEMPLATE = {
    "wan2.2-14b": "wan2_t2v_api.json",
    "wan2.1-i2v": "wan2_t2v_api.json",
    "ltx-video": "ltx_video_api.json",
    "hunyuan-video": "wan2_t2v_api.json",
    "cogvideox": "ltx_video_api.json",
    "framepack": "wan2_t2v_api.json",
}


def check_comfyui(base_url: str = "http://127.0.0.1:8188", timeout: float = 2.0) -> bool:
    url = base_url.rstrip("/") + "/system_stats"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _replace_placeholders(obj: Any, mapping: dict[str, Any]) -> Any:
    if isinstance(obj, dict):
        return {k: _replace_placeholders(v, mapping) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_replace_placeholders(item, mapping) for item in obj]
    if isinstance(obj, str) and obj in mapping:
        return mapping[obj]
    return obj


def build_workflow(
    model: str,
    prompt: str,
    negative_prompt: str = "",
    seed: int = 42,
    cfg: float = 6.5,
    steps: int = 28,
    width: int = 832,
    height: int = 480,
    frames: int = 81,
) -> dict[str, Any]:
    template_name = MODEL_TO_TEMPLATE.get(model, "wan2_t2v_api.json")
    template_path = WORKFLOWS_DIR / template_name
    if not template_path.exists():
        raise FileNotFoundError(f"Workflow template not found: {template_path}")

    raw = json.loads(template_path.read_text(encoding="utf-8"))
    replacements = {
        "__PROMPT__": prompt,
        "__NEGATIVE_PROMPT__": negative_prompt,
        "__SEED__": int(seed),
        "__CFG__": float(cfg),
        "__STEPS__": int(steps),
        "__WIDTH__": int(width),
        "__HEIGHT__": int(height),
        "__FRAMES__": int(frames),
    }
    return _replace_placeholders(raw, replacements)


def submit_prompt(
    comfyui_url: str,
    model: str,
    prompt: str,
    negative_prompt: str = "",
    seed: int = 42,
    cfg: float = 6.5,
    steps: int = 28,
    duration: float = 4.5,
    fps: int = 16,
    width: int = 832,
    height: int = 480,
) -> dict[str, Any]:
    """Submits a workflow JSON to ComfyUI's /prompt endpoint."""
    # ComfyUI video models typically expect 4n+1 frame counts (e.g., 49, 65, 81)
    raw_frames = max(17, min(161, int(round(duration * fps))))
    frames = ((raw_frames - 1) // 4) * 4 + 1

    workflow = build_workflow(
        model=model,
        prompt=prompt,
        negative_prompt=negative_prompt,
        seed=seed,
        cfg=cfg,
        steps=steps,
        width=width,
        height=height,
        frames=frames,
    )

    payload = json.dumps({"prompt": workflow}).encode("utf-8")
    url = comfyui_url.rstrip("/") + "/prompt"
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {"ok": True, "prompt_id": data.get("prompt_id"), "frames": frames, "raw": data}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")
        return {"ok": False, "error": f"ComfyUI HTTP {e.code}: {detail[:300]}"}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return {"ok": False, "error": f"تعذر الاتصال بـ ComfyUI على {comfyui_url}: {e}"}
