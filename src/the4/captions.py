"""ASS subtitle / karaoke caption generation with optional faster-whisper alignment."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from .config import CaptionStyle, EpisodeScript, load_cast_config
from .tts import LineTiming

logger = logging.getLogger(__name__)


@dataclass
class WordSpan:
    word: str
    start_sec: float
    end_sec: float


def _format_ass_time(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100.0)))
    hours, rem = divmod(cs_total, 360000)
    minutes, rem = divmod(rem, 6000)
    secs, cs = divmod(rem, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def _escape_ass_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def _proportional_word_spans(timing: LineTiming) -> list[WordSpan]:
    words = timing.text.split()
    if not words:
        return []
    weights = [max(2, len(w.strip(".,!?;:\"'"))) for w in words]
    total_w = float(sum(weights))
    cursor = timing.start_sec
    spans: list[WordSpan] = []
    for idx, (word, w) in enumerate(zip(words, weights)):
        frac = w / total_w
        dur = timing.duration_sec * frac
        end = timing.end_sec if idx == len(words) - 1 else cursor + dur
        spans.append(WordSpan(word=word, start_sec=cursor, end_sec=end))
        cursor = end
    return spans


def align_words_with_whisper(
    wav_path: Path,
    timings: list[LineTiming],
    model_size: str = "base.en",
) -> dict[str, list[WordSpan]] | None:
    """Optionally refine word timings via local faster-whisper (returns None if unavailable)."""
    try:
        from faster_whisper import WhisperModel  # type: ignore

        model = WhisperModel(model_size, device="cpu", compute_type="int8", local_files_only=True)
        segments, _ = model.transcribe(str(wav_path), word_timestamps=True)
        whisper_words: list[WordSpan] = []
        for seg in segments:
            for w in getattr(seg, "words", []) or []:
                whisper_words.append(
                    WordSpan(word=w.word.strip(), start_sec=float(w.start), end_sec=float(w.end))
                )
        if not whisper_words:
            return None

        by_line: dict[str, list[WordSpan]] = {}
        for timing in timings:
            matched = [
                w
                for w in whisper_words
                if w.end_sec >= timing.start_sec - 0.1 and w.start_sec <= timing.end_sec + 0.1
            ]
            # Keep exact spelled script words when counts match; otherwise use proportional timing
            script_words = timing.text.split()
            if len(matched) == len(script_words) and matched:
                by_line[timing.line_id] = [
                    WordSpan(word=sw, start_sec=mw.start_sec, end_sec=mw.end_sec)
                    for sw, mw in zip(script_words, matched)
                ]
            else:
                by_line[timing.line_id] = _proportional_word_spans(timing)
        return by_line
    except Exception as exc:
        logger.debug("Whisper local alignment skipped (%s); using exact script timings.", exc)
        return None


def _chunk_words(words: list[WordSpan], max_words_per_chunk: int) -> list[list[WordSpan]]:
    return [words[i : i + max_words_per_chunk] for i in range(0, len(words), max_words_per_chunk)]


def build_ass_subtitles(
    timings: list[LineTiming],
    out_ass: Path,
    play_res_x: int,
    play_res_y: int,
    style: CaptionStyle,
    repo_root: Path,
    vertical: bool = False,
    time_offset_sec: float = 0.0,
    max_words_per_chunk: int | None = None,
    whisper_words: dict[str, list[WordSpan]] | None = None,
) -> Path:
    """Write styled ASS subtitles with karaoke word highlighting."""
    cast = load_cast_config(repo_root)
    font_size = style.vertical_font_size if vertical else style.horizontal_font_size
    margin_v = 340 if vertical else 68
    margin_lr = 80 if vertical else 120
    chunk_limit = max_words_per_chunk or (4 if vertical else 9)

    header = "\n".join(
        [
            "[Script Info]",
            "ScriptType: v4.00+",
            f"PlayResX: {play_res_x}",
            f"PlayResY: {play_res_y}",
            "WrapStyle: 2",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
            "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
            "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Default,{style.font_name},{font_size},{style.highlight_color},"
            f"{style.primary_color},{style.outline_color},&H80000000,1,0,0,0,100,100,0,0,1,"
            f"4,2,2,{margin_lr},{margin_lr},{margin_v},1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    )

    events: list[str] = []
    for timing in timings:
        words = (
            whisper_words.get(timing.line_id)
            if whisper_words is not None
            else None
        ) or _proportional_word_spans(timing)
        if not words:
            continue

        speaker_name = (
            cast.characters[timing.speaker].display_name
            if timing.speaker in cast.characters
            else timing.speaker
        )
        chunks = _chunk_words(words, chunk_limit)
        for idx, chunk in enumerate(chunks):
            c_start = max(0.0, chunk[0].start_sec - time_offset_sec)
            c_end = max(c_start + 0.15, chunk[-1].end_sec - time_offset_sec)

            karaoke_parts: list[str] = []
            if idx == 0 and not vertical:
                karaoke_parts.append(f"{{\\c&H00E2E8F0&}}{speaker_name}: {{\\r}}")
            for w in chunk:
                cs = max(5, int(round((w.end_sec - w.start_sec) * 100.0)))
                karaoke_parts.append(f"{{\\kf{cs}}}{_escape_ass_text(w.word)}")

            line_text = " ".join(karaoke_parts)
            events.append(
                f"Dialogue: 0,{_format_ass_time(c_start)},{_format_ass_time(c_end)},"
                f"Default,{speaker_name},0,0,0,,{line_text}"
            )

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(header + "\n" + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


def filter_timings_for_clip(
    script: EpisodeScript,
    timings: list[LineTiming],
    line_ids: list[str],
) -> tuple[list[LineTiming], float, float]:
    """Return subset timings and (clip_start_sec, clip_end_sec) for a TikTok/Shorts clip."""
    wanted = set(line_ids)
    selected = [t for t in timings if t.line_id in wanted]
    if not selected:
        raise ValueError(f"No timings found for clip line_ids: {line_ids}")
    start_sec = selected[0].start_sec
    end_sec = selected[-1].end_sec
    return selected, start_sec, end_sec
