# The4(four)

**Four roommates. One daily bad idea. Zero chill before midnight.**

`The4(four)` is a daily faceless AI-animated sitcom series built for **YouTube (16:9)**, **Facebook (16:9 + Reels)**, and **TikTok (9:16 clipped highlights)**, powered by an **open-source production pipeline**.

---

## Cast ("The 4")
| Character | Role | Accent Color | Open-Source Voice (`kokoro-onnx`) |
| :--- | :--- | :--- | :--- |
| **Mubz** | The Schemer | Cobalt Blue (`#2563EB`) | `am_puck` (fast, confident) |
| **Kael** | The Skeptic | Charcoal (`#475569`) | `bm_george` (dry, deadpan) |
| **Zuri** | The Fixer | Crimson (`#DC2626`) | `af_heart` (sharp, expressive) |
| **Bode** | The Wildcard | Mustard (`#D97706`) | `am_fenrir` (chaotic, upbeat) |

---

## Repository Layout
```text
The4(four)/
├── config/                  # Show specs, video/caption presets, and character voice/prompt definitions
├── docs/                    # Series Bible, Open-Source Stack guide, Daily SOP, Platform Playbook
├── templates/               # Reusable episode script template + ComfyUI 4GB-VRAM workflow templates
├── episodes/                # ep001, ep002, ep003... each with script.yaml, assets/, and out/
├── assets/                  # Master character sheets, recurring set backgrounds, and audio stings/BGM
├── models/                  # Local AI model weights (git-ignored; e.g., Kokoro-82M ONNX)
├── scripts/                 # Environment check + Kokoro model setup helpers
├── src/the4/                # Python + FFmpeg automation CLI (`the4`)
└── tests/                   # Automated script validation and end-to-end FFmpeg render smoke test
```

---

## Quickstart (Open-Source Pipeline)

1. **Create / use the local virtual environment (inherits system packages safely):**
   ```powershell
   python -m venv --system-site-packages .venv
   .\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
   ```
2. **Check your local environment** (`ffmpeg`, Python, CUDA/CPU providers):
   ```powershell
   .\.venv\Scripts\python.exe scripts/check_env.py
   ```
3. **Install open-source Kokoro-82M neural TTS + download weights (~338 MB total):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/setup_kokoro.ps1
   ```
4. **Validate starter episodes (`ep001`–`ep003`):**
   ```powershell
   .\.venv\Scripts\the4.exe validate ep001
   ```
5. **Render an episode (16:9 YouTube/FB master + 9:16 TikTok clips + thumbnail + metadata):**
   ```powershell
   .\.venv\Scripts\the4.exe produce ep001
   ```
   *(If `kokoro-onnx` weights are not downloaded yet, pass `--tts-engine synth` for instant structural/timing preview renders, or run `scripts/setup_kokoro.ps1` first for full neural character voices.)*
6. **Scaffold a brand-new daily episode:**
   ```powershell
   .\.venv\Scripts\the4.exe init-episode 4 --title "We Automated Our Rent Payment"
   ```

---

## Documentation
- [Series Bible](docs/SERIES_BIBLE.md) — Premise, character archetypes, humor rules, and episode beat sheet
- [Open-Source Stack](docs/OPEN_SOURCE_STACK.md) — Local (4 GB VRAM + CPU) vs. Cloud GPU open-source tools
- [Production SOP](docs/PRODUCTION_SOP.md) — 7-day buffer and weekly batching schedule
- [Platform Playbook](docs/PLATFORM_PLAYBOOK.md) — YouTube, Facebook, and TikTok posting & AI-disclosure checklist
- [Social Media Setup Kit](docs/SOCIAL_MEDIA_SETUP.md) — Copy-paste bio, handles, and upload specs for YouTube, Facebook & TikTok

## Regenerate Branding & Animated Intro
```powershell
.\.venv\Scripts\the4.exe build-branding
```
