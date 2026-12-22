"""Mukhrij Studio — Self-hosted AI Video Studio backend server.

Zero external dependencies required to start (pure Python 3.10+ stdlib).
Serves the Arabic RTL Studio UI and exposes local REST endpoints for:
  - GET  /api/health            -> FFmpeg / ComfyUI / Ollama / TTS status
  - POST /api/comfy/generate    -> Submit a scene prompt to local ComfyUI GPU
  - POST /api/ollama/storyboard -> Generate unlimited storyboards via local Ollama
  - POST /api/tts/generate      -> Generate Arabic neural voiceover via edge-tts
"""

from __future__ import annotations

import json
import mimetypes
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"
OUTPUTS_DIR = ROOT_DIR / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT_DIR))
from backends import comfyui, llm_director, renderer, tts  # noqa: E402


class StudioHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        data = self.rfile.read(length).decode("utf-8", errors="replace")
        return json.loads(data)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            self._send_json(
                {
                    "ok": True,
                    "app": "mukhrij-studio",
                    "ffmpeg": renderer.has_ffmpeg(),
                    "comfyui": comfyui.check_comfyui(),
                    "ollama": llm_director.check_ollama(),
                    "edge_tts": tts.is_edge_tts_available(),
                    "voices": tts.DEFAULT_ARABIC_VOICES,
                }
            )
            return

        # Serve static UI files safely
        rel = "index.html" if path == "/" else path.lstrip("/")
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        ctype, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            body = self._read_json()
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "Invalid JSON"}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/comfy/generate":
            result = comfyui.submit_prompt(
                comfyui_url=body.get("comfyui_url", "http://127.0.0.1:8188"),
                model=body.get("model", "wan2.2-14b"),
                prompt=body.get("prompt", ""),
                negative_prompt=body.get("negative_prompt", ""),
                seed=int(body.get("seed", 42)),
                cfg=float(body.get("cfg", 6.5)),
                steps=int(body.get("steps", 28)),
                duration=float(body.get("duration", 4.5)),
            )
            self._send_json(result, status=HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_GATEWAY)
            return

        if path == "/api/ollama/storyboard":
            result = llm_director.generate_storyboard(
                idea=body.get("idea", ""),
                scene_count=int(body.get("scene_count", 4)),
                ollama_url=body.get("ollama_url", "http://127.0.0.1:11434"),
                model=body.get("model", "llama3.1"),
            )
            self._send_json(result, status=HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_GATEWAY)
            return

        if path == "/api/tts/generate":
            out_name = f"voice_{abs(hash(body.get('text', ''))) % 10_000_000}.mp3"
            result = tts.synthesize_to_file(
                text=body.get("text", ""),
                output_path=OUTPUTS_DIR / out_name,
                voice=body.get("voice", "ar-IQ-BasselNeural"),
                rate=body.get("rate", "+0%"),
            )
            self._send_json(result, status=HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"ok": False, "error": "Unknown endpoint"}, status=HTTPStatus.NOT_FOUND)

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[mukhrij-studio] {self.address_string()} - {fmt % args}", flush=True)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 7860
    server = ThreadingHTTPServer(("127.0.0.1", port), StudioHandler)
    print(f"Mukhrij Studio running at http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Mukhrij Studio...")
        server.server_close()


if __name__ == "__main__":
    main()
