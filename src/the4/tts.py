"""Open-source TTS dialogue synthesis and WAV stitching (Python 3.14 safe, no pydub)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .config import (
    SeriesConfig,
    find_repo_root,
    load_cast_config,
    load_episode_script,
    load_series_config,
)


@dataclass
class LineTiming:
    line_id: str
    scene_id: str
    speaker: str
    emotion: str
    text: str
    shot_id: str
    location: str
    audio_path: Path
    start_sec: float
    end_sec: float
    duration_sec: float


@dataclass
class AudioRenderResult:
    episode_id: str
    engine_used: str
    sample_rate: int
    dialogue_wav: Path
    total_duration_sec: float
    timings: list[LineTiming]


def _write_pcm16_wav(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _read_pcm16_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        rate = wf.getframerate()
        n_channels = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0
    if n_channels > 1:
        data = data.reshape(-1, n_channels).mean(axis=1)
    return data, rate


def _resample_linear(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    if src_rate == dst_rate or len(samples) == 0:
        return samples
    new_len = max(1, int(round(len(samples) * dst_rate / src_rate)))
    x_old = np.linspace(0.0, 1.0, num=len(samples), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=new_len, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)


def _trim_silence(samples: np.ndarray, sample_rate: int, threshold: float = 0.008) -> np.ndarray:
    if len(samples) == 0:
        return samples
    active = np.where(np.abs(samples) > threshold)[0]
    if len(active) == 0:
        return samples
    pad = int(0.04 * sample_rate)
    start = max(0, int(active[0]) - pad)
    end = min(len(samples), int(active[-1]) + pad)
    return samples[start:end]


class BaseTTSEngine:
    name: str = "base"

    def synthesize(self, text: str, speaker_cfg: dict, target_rate: int, out_wav: Path) -> None:
        raise NotImplementedError


class KokoroONNXEngine(BaseTTSEngine):
    name = "kokoro"

    def __init__(self, model_path: Path, voices_path: Path) -> None:
        try:
            import espeakng_loader  # type: ignore
            from phonemizer.backend.espeak.wrapper import EspeakWrapper  # type: ignore

            EspeakWrapper.set_library(espeakng_loader.get_library_path())
        except Exception:
            pass

        from kokoro_onnx import Kokoro  # type: ignore

        self._kokoro = Kokoro(str(model_path), str(voices_path))

    def synthesize(self, text: str, speaker_cfg: dict, target_rate: int, out_wav: Path) -> None:
        samples, rate = self._kokoro.create(
            text,
            voice=speaker_cfg["kokoro_voice"],
            speed=float(speaker_cfg.get("speed", 1.0)),
            lang=speaker_cfg.get("lang", "en-us"),
        )
        arr = np.asarray(samples, dtype=np.float32)
        arr = _resample_linear(arr, int(rate), target_rate)
        arr = _trim_silence(arr, target_rate)
        _write_pcm16_wav(out_wav, arr, target_rate)


class PiperCLIEngine(BaseTTSEngine):
    name = "piper"

    def __init__(self, piper_bin: str, model_path: Path) -> None:
        self._bin = piper_bin
        self._model = model_path

    def synthesize(self, text: str, speaker_cfg: dict, target_rate: int, out_wav: Path) -> None:
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [self._bin, "--model", str(self._model), "--output_file", str(out_wav)],
            input=text.encode("utf-8"),
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        arr, rate = _read_pcm16_wav(out_wav)
        arr = _resample_linear(arr, rate, target_rate)
        _write_pcm16_wav(out_wav, arr, target_rate)


class SynthPreviewEngine(BaseTTSEngine):
    """Deterministic zero-dependency offline voice-cadence synthesizer for testing/previews."""

    name = "synth"

    def synthesize(self, text: str, speaker_cfg: dict, target_rate: int, out_wav: Path) -> None:
        words = max(2, len(text.split()))
        duration = max(0.8, words / 2.6)
        n_samples = int(duration * target_rate)
        t = np.linspace(0.0, duration, num=n_samples, endpoint=False)
        base_hz = float(speaker_cfg.get("synth_pitch_hz", 170))

        # Modulate pitch & amplitude at syllable cadence for natural timing preview
        syllable_hz = 4.2
        env = 0.5 * (1.0 - np.cos(2.0 * np.pi * syllable_hz * t))
        env = np.clip(env, 0.15, 1.0)
        fade = min(int(0.05 * target_rate), n_samples // 4)
        if fade > 0:
            env[:fade] *= np.linspace(0.0, 1.0, fade)
            env[-fade:] *= np.linspace(1.0, 0.0, fade)

        f0 = base_hz * (1.0 + 0.08 * np.sin(2.0 * np.pi * 1.4 * t))
        phase = 2.0 * np.pi * np.cumsum(f0) / target_rate
        tone = 0.55 * np.sin(phase) + 0.25 * np.sin(2.0 * phase) + 0.12 * np.sin(3.0 * phase)
        samples = (0.35 * env * tone).astype(np.float32)
        _write_pcm16_wav(out_wav, samples, target_rate)


def select_tts_engine(
    preference: str,
    series_cfg: SeriesConfig,
    repo_root: Path,
) -> BaseTTSEngine:
    """Resolve the requested TTS backend with safe automatic detection."""
    pref = (preference or os.getenv("THE4_TTS_ENGINE", "auto")).lower()
    model_path = repo_root / series_cfg.audio.kokoro_model_path
    voices_path = repo_root / series_cfg.audio.kokoro_voices_path

    if pref in ("auto", "kokoro"):
        if model_path.exists() and voices_path.exists():
            try:
                return KokoroONNXEngine(model_path, voices_path)
            except ImportError:
                if pref == "kokoro":
                    raise RuntimeError(
                        "kokoro-onnx is not installed. Run scripts/setup_kokoro.ps1 first."
                    )
        elif pref == "kokoro":
            raise FileNotFoundError(
                f"Kokoro weights missing at {model_path} / {voices_path}. "
                "Run scripts/setup_kokoro.ps1 to download them."
            )

    if pref in ("auto", "piper"):
        piper_bin = shutil.which("piper")
        piper_model = repo_root / "models" / "piper.onnx"
        if piper_bin and piper_model.exists():
            return PiperCLIEngine(piper_bin, piper_model)
        if pref == "piper":
            raise FileNotFoundError("Piper binary or models/piper.onnx not found.")

    return SynthPreviewEngine()


def render_episode_audio(
    episode_ref: str,
    tts_engine: str = "auto",
    root: Path | None = None,
) -> AudioRenderResult:
    """Synthesize every line in an episode and stitch a tight dialogue WAV."""
    repo = find_repo_root(root)
    series_cfg = load_series_config(repo)
    cast_cfg = load_cast_config(repo)
    ep_dir, script = load_episode_script(episode_ref, repo)

    engine = select_tts_engine(tts_engine, series_cfg, repo)
    sample_rate = series_cfg.audio.sample_rate
    lines_dir = ep_dir / "audio" / "lines"
    lines_dir.mkdir(parents=True, exist_ok=True)

    stitched_chunks: list[np.ndarray] = []
    timings: list[LineTiming] = []
    cursor_sec = 0.0

    for scene_idx, scene in enumerate(script.scenes):
        for line_idx, line in enumerate(scene.lines):
            char = cast_cfg.characters[line.speaker]
            line_wav = lines_dir / f"{line.id}.wav"
            engine.synthesize(
                line.text,
                speaker_cfg=char.tts.model_dump(),
                target_rate=sample_rate,
                out_wav=line_wav,
            )
            samples, rate = _read_pcm16_wav(line_wav)
            if rate != sample_rate:
                samples = _resample_linear(samples, rate, sample_rate)
                _write_pcm16_wav(line_wav, samples, sample_rate)

            dur_sec = len(samples) / float(sample_rate)
            start_sec = cursor_sec
            end_sec = start_sec + dur_sec

            stitched_chunks.append(samples)

            is_last_line_of_scene = line_idx == len(scene.lines) - 1
            is_last_scene = scene_idx == len(script.scenes) - 1
            if line.pause_after_ms is not None:
                pause_ms = line.pause_after_ms
            elif is_last_line_of_scene and not is_last_scene:
                pause_ms = series_cfg.audio.scene_transition_pause_ms
            else:
                pause_ms = series_cfg.audio.default_pause_ms

            pause_samples = int(round(sample_rate * (pause_ms / 1000.0)))
            if pause_samples > 0:
                stitched_chunks.append(np.zeros(pause_samples, dtype=np.float32))
            cursor_sec = end_sec + (pause_samples / float(sample_rate))

            timings.append(
                LineTiming(
                    line_id=line.id,
                    scene_id=scene.id,
                    speaker=line.speaker,
                    emotion=line.emotion,
                    text=line.text,
                    shot_id=line.shot_id or line.id,
                    location=scene.location,
                    audio_path=line_wav,
                    start_sec=round(start_sec, 4),
                    end_sec=round(end_sec, 4),
                    duration_sec=round(dur_sec, 4),
                )
            )

    dialogue_wav = ep_dir / "audio" / f"{script.episode_id}_dialogue.wav"
    full_audio = (
        np.concatenate(stitched_chunks) if stitched_chunks else np.zeros(1, dtype=np.float32)
    )
    _write_pcm16_wav(dialogue_wav, full_audio, sample_rate)

    result = AudioRenderResult(
        episode_id=script.episode_id,
        engine_used=engine.name,
        sample_rate=sample_rate,
        dialogue_wav=dialogue_wav,
        total_duration_sec=round(len(full_audio) / float(sample_rate), 4),
        timings=timings,
    )
    save_audio_manifest(ep_dir / "audio" / "timings.json", result)
    return result


def save_audio_manifest(path: Path, result: AudioRenderResult) -> Path:
    payload = {
        "episode_id": result.episode_id,
        "engine_used": result.engine_used,
        "sample_rate": result.sample_rate,
        "dialogue_wav": str(result.dialogue_wav),
        "total_duration_sec": result.total_duration_sec,
        "timings": [
            {**asdict(t), "audio_path": str(t.audio_path)} for t in result.timings
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_audio_manifest(episode_ref: str, root: Path | None = None) -> AudioRenderResult:
    repo = find_repo_root(root)
    ep_dir, _ = load_episode_script(episode_ref, repo)
    manifest = ep_dir / "audio" / "timings.json"
    if not manifest.exists():
        raise FileNotFoundError(f"Audio timings manifest missing: {manifest}")
    raw = json.loads(manifest.read_text(encoding="utf-8"))
    timings = [
        LineTiming(
            line_id=item["line_id"],
            scene_id=item["scene_id"],
            speaker=item["speaker"],
            emotion=item["emotion"],
            text=item["text"],
            shot_id=item["shot_id"],
            location=item["location"],
            audio_path=Path(item["audio_path"]),
            start_sec=float(item["start_sec"]),
            end_sec=float(item["end_sec"]),
            duration_sec=float(item["duration_sec"]),
        )
        for item in raw["timings"]
    ]
    return AudioRenderResult(
        episode_id=raw["episode_id"],
        engine_used=raw["engine_used"],
        sample_rate=int(raw["sample_rate"]),
        dialogue_wav=Path(raw["dialogue_wav"]),
        total_duration_sec=float(raw["total_duration_sec"]),
        timings=timings,
    )
