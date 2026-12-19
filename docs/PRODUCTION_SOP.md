# Daily Batching & Production SOP

Never produce today's episode on the day it goes live. Always stay **7 episodes ahead** using batching.

---

## Weekly Batching Rhythm (Target: 7 Episodes / Week)

### Day 1 — Script & Voice Batch (~2.5 Hours for 7 Episodes)
1. Scaffold the week's episodes:
   ```powershell
   python -m the4 init-episode 4 --title "..."
   ```
2. Draft or refine `episodes/epXXX/script.yaml` (aim for **850–1,300 words** = **5–8 minutes**; mark **2–3 `[CLIP]` ranges** per script).
3. Validate all 7 scripts before generating media:
   ```powershell
   python -m the4 validate ep004
   ```
4. Batch-synthesize all character dialogue WAVs via Kokoro-ONNX:
   ```powershell
   python -m the4 render-audio ep004
   ```

### Day 2 — Visual Asset Batch (~3–4 Hours for 7 Episodes)
1. Export the prompt packs for the week:
   ```powershell
   python -m the4 prompt-pack ep004
   ```
2. Reuse your **4 locked character sheets** and **4 recurring set images** in `assets/`.
3. Only generate **new B-roll cutaways & key hero reactions** (`episodes/epXXX/assets/shots/<shot_id>.png` or `.mp4`).
4. Run lip-sync (`MuseTalk` / `EchoMimic`) in batches on hero dialogue shots while leaving B-roll queues running.

### Days 3–7 — Assembly, Clipping & Scheduling (~60–90 Min/Day)
1. Build the 16:9 master + 9:16 TikTok/Reels/Shorts clips + 1280x720 thumbnail + metadata text pack:
   ```powershell
   python -m the4 build ep004
   ```
   *(Or run audio + build together with `python -m the4 produce ep004`.)*
2. Spot-check the first 15 seconds of the 16:9 master and each 9:16 clip (audio punchiness, safe-zone captions, visual hook).
3. Schedule uploads on YouTube Studio, Meta Business Suite (Facebook), and TikTok Studio.

---

## Alternative: 3-Day Rolling Mini-Batch (If Working Part-Time)
- **Batch Day A:** Script + render audio for **3 episodes**
- **Batch Day B:** Generate B-roll + lip-sync shots for **3 episodes**
- **Batch Day C:** Assemble, clip, review, and schedule **3 episodes**
