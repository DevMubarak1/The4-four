"""Verify local toolchain, open-source Python libraries, FFmpeg encoders, and Kokoro weights."""

from __future__ import annotations

import importlib
import shutil
import subprocess
from pathlib import Path

from rich.console import Console
from rich.table import Table

console = Console()


def _check_import(module_name: str) -> str:
    try:
        mod = importlib.import_module(module_name)
        return getattr(mod, "__version__", "installed")
    except Exception:
        return "missing"


def main() -> None:
    repo = Path(__file__).resolve().parent.parent
    table = Table(title="The4(four) Environment Check")
    table.add_column("Component")
    table.add_column("Status / Version")

    table.add_row("git", shutil.which("git") or "missing")
    table.add_row("ffmpeg", shutil.which("ffmpeg") or "missing")
    table.add_row("ffprobe", shutil.which("ffprobe") or "missing")
    table.add_row("piper (optional TTS)", shutil.which("piper") or "not installed")

    pkgs = (
        "numpy",
        "PIL",
        "yaml",
        "pydantic",
        "typer",
        "rich",
        "faster_whisper",
        "onnxruntime",
        "kokoro_onnx",
        "soundfile",
    )
    for pkg in pkgs:
        table.add_row(f"python:{pkg}", _check_import(pkg))

    kokoro_model = repo / "models" / "kokoro-v1.0.onnx"
    kokoro_voices = repo / "models" / "voices-v1.0.bin"
    missing_hint = "missing (run scripts/setup_kokoro.ps1)"
    table.add_row("model:kokoro-v1.0.onnx", "ready" if kokoro_model.exists() else missing_hint)
    table.add_row("model:voices-v1.0.bin", "ready" if kokoro_voices.exists() else missing_hint)

    if shutil.which("ffmpeg"):
        enc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
        ).stdout
        has_nvenc = "h264_nvenc" in enc
        has_x264 = "libx264" in enc
        table.add_row("ffmpeg encoders", f"h264_nvenc={has_nvenc}, libx264={has_x264}")

    console.print(table)


if __name__ == "__main__":
    main()
