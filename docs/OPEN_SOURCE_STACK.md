# Open-Source Production Stack (The4(four))

This pipeline is engineered around **100% open-source tools** and calibrated to your actual hardware (**Windows + FFmpeg 9.0 + NVIDIA GTX 1650 4 GB VRAM**), with an optional cloud-GPU upgrade path when you want heavier diffusion video renders.

---

## 1. What Runs Fast & Locally Right Now (Zero Paid APIs)

| Layer | Open-Source Tool | License | Runs Locally On | Role in `The4(four)` |
| :--- | :--- | :--- | :--- | :--- |
| **Character Voices (TTS)** | **Kokoro-82M (`kokoro-onnx`)** | Apache 2.0 | CPU / ONNX Runtime | Synthesizes all 4 distinct character voices (`am_puck`, `bm_george`, `af_heart`, `am_fenrir`) faster than real-time. |
| **Auto-Captions & Timing** | **`faster-whisper` (CTranslate2)** | MIT | CPU (`int8`) / Low VRAM | Optional word-level timing refinement; paired with exact script-line timings from `tts.py` for zero-typo subtitles. |
| **Video Assembly & Clipping** | **FFmpeg 9.0 + `h264_nvenc`** | LGPL/GPL | GTX 1650 NVENC / CPU | Renders 1920x1080 master + 1080x1920 TikTok/Reels/Shorts clips, audio loudness normalization (`-14 LUFS`), and burned-in ASS captions. |
| **Visual Compositing & Thumbnails** | **Pillow + OpenCV** | HPND / Apache 2.0 | CPU | Composites character sheets + recurring backgrounds + active-speaker highlights + 1280x720 thumbnails, and generates procedural sitcom frames even before AI art is added. |

---

## 2. Generative AI Assets: Local (4 GB VRAM) vs. Cloud GPU Tier

Because a **4 GB GTX 1650** hits Out-Of-Memory (OOM) on 13B–14B full-precision video diffusion models, split generative visuals into two clean tiers:

### Tier A — Local 4 GB VRAM Friendly (ComfyUI + Quantized Models)
Run inside **[ComfyUI](https://github.com/comfyanonymous/ComfyUI)** launched with `--lowvram`:
- **Character Turnarounds & Backgrounds (Images):**
  - **SDXL + SDXL-Lightning LoRA (4–8 steps)** with Tiled VAE — fast on 4 GB VRAM.
  - **FLUX.1-schnell (GGUF `Q2_K`/`Q4_K_S`)** via `ComfyUI-GGUF` + quantized T5 text encoder offloaded to CPU RAM.
- **Short Cutaway B-Roll (Video, 480p):**
  - **Wan 2.1 (1.3B GGUF `Q4_K_M`)** via `ComfyUI-WanVideoWrapper` (`480x832`, <=81 frames). Expect a few minutes per clip on 4 GB VRAM.
- **Lightweight Lip-Sync:**
  - **MuseTalk** ([TMElyralab/MuseTalk](https://github.com/TMElyralab/MuseTalk)) or **Wav2Lip** at portrait-crop resolution for close-up dialogue anchors.

### Tier B — Free/Low-Cost Cloud GPU (Kaggle T4 16GB / Google Colab / HuggingFace / RunPod)
When batching **7 episodes of AI video & expressive acting** on Day 2 of your weekly batch:
- **Expressive Talking Characters:** **EchoMimic V2/V3** (head + upper body/hands) or **Hallo2/Hallo3** (high facial expressiveness) or **LivePortrait** (expression transfer).
- **High-Res Multi-Shot Video B-Roll:** **Wan 2.2 (14B MoE)**, **LTX-2.5** (fast multi-shot + native audio cues), or **HunyuanVideo** in ComfyUI.
- **Multilingual / Zero-Shot Voice Cloning Upgrade:** **CosyVoice 2** (Apache 2.0) or **Qwen3-TTS** (Apache 2.0). *(Avoid F5-TTS weights for monetized channels unless licensing changes, as base weights are CC BY-NC 4.0.)*

---

## 3. Drop-In Asset Upgrade Design
You never need to rewrite code when upgrading visuals:
1. Run `python -m the4 prompt-pack ep001` to export the episode's character/scene/shot prompts (`episodes/ep001/out/prompts.md`).
2. Drop rendered assets into:
   - `assets/characters/{mubz,kael,zuri,bode}.png` (master portraits)
   - `assets/backgrounds/{location}.png` (reusable sets)
   - `episodes/ep001/assets/shots/<shot_id>.png` or `<shot_id>.mp4` (per-shot B-roll or lip-synced renders)
3. Re-run `python -m the4 build ep001` — the pipeline automatically prioritizes `shot.mp4` → `shot.png` → `character + background` → procedural fallback!
