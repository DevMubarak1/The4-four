"""Download Kokoro-82M ONNX weights and voice embeddings into models/."""

from __future__ import annotations

import pathlib
import sys

import requests

MODEL_FILES = [
    (
        "kokoro-v1.0.onnx",
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
        "model-files-v1.0/kokoro-v1.0.onnx",
        300_000_000,
    ),
    (
        "voices-v1.0.bin",
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
        "model-files-v1.0/voices-v1.0.bin",
        20_000_000,
    ),
]


def main() -> None:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    models_dir = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (repo_root / "models")
    models_dir.mkdir(parents=True, exist_ok=True)

    for name, url, min_bytes in MODEL_FILES:
        dest = models_dir / name
        if dest.exists() and dest.stat().st_size >= min_bytes:
            print(f"{name} already exists ({dest.stat().st_size} bytes).")
            continue
        if dest.exists():
            print(f"Removing incomplete {name} ({dest.stat().st_size} bytes)...")
            dest.unlink()
        tmp = dest.with_suffix(dest.suffix + ".part")
        print(f"Downloading {name}...")
        with requests.get(url, stream=True, timeout=300) as resp:
            resp.raise_for_status()
            expected = int(resp.headers.get("content-length") or 0)
            with tmp.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)
        if expected and tmp.stat().st_size != expected:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(
                f"Truncated download for {name}: got {tmp.stat().st_size} of {expected} bytes."
            )
        tmp.replace(dest)
        print(f"Saved {name} ({dest.stat().st_size} bytes).")


if __name__ == "__main__":
    main()
