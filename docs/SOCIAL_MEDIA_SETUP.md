# Social Media Setup Kit — YouTube, Facebook & TikTok

Use these exact copy-paste values and ready-to-upload branding files in `assets/branding/`.

---

## 1. Branding Files (Upload These)
| Asset | File Path | Specs | Where to Upload |
| :--- | :--- | :--- | :--- |
| **Series Profile Picture** | `assets/branding/logo_profile_1080x1080.png` | `1080x1080` PNG (circle-safe) | YouTube Picture, Facebook Page Profile, TikTok Avatar |
| **YouTube Banner** | `assets/branding/banner_youtube_2560x1440.png` | `2560x1440` PNG (`1546x423` safe center) | YouTube Studio -> Customization -> Profile -> Banner |
| **Facebook Cover Photo** | `assets/branding/banner_facebook_1640x624.png` | `1640x624` PNG (2x `820x312` ratio) | Facebook Page -> Cover Photo |
| **Animated Intro Video** | `assets/branding/intro_16x9.mp4` / `intro_9x16.mp4` | `3.5s` neon logo sting + audio | Automatically stitched into episodes by `the4 build` |

---

## 2. Facebook Page Setup (Matches Your "Create a Page" Screen)
- **Page name:** `The4(four)` *(If Facebook flags parentheses, use `The4 Four`)*
- **Categories:** `Digital creator`, `Reel creator`, `Video creator` *(add up to 3)*
- **Bio (short intro):**
  ```text
  Four roommates. One daily bad idea. New AI-animated comedy episodes every single day!
  ```
- **Page Username / Handle (in Page Settings after creation):** `@The4FourShow` *(fallback: `@The4FourHQ`)*
- **Action Button:** `Watch video` -> Link to your YouTube channel or Playlist once live.
- **Cover Photo:** Upload `assets/branding/banner_facebook_1640x624.png`.
- **Profile Picture:** Upload `assets/branding/logo_profile_1080x1080.png`.

---

## 3. YouTube Channel Setup (Matches Your "How you'll appear" Screen)
- **Picture:** Upload `assets/branding/logo_profile_1080x1080.png`
- **Name:** `The4(four)`
- **Handle:** `@The4Four` *(if taken: `@The4FourShow` or `@The4FourSeries`)*
- **YouTube Studio -> Customization (after channel creation):**
  - **Banner image:** Upload `assets/branding/banner_youtube_2560x1440.png`
  - **Video watermark:** Upload `assets/branding/logo_profile_1080x1080.png` (Display time: *Entire video*)
  - **Description:**
    ```text
    Welcome to The4(four) — Midnight HQ's daily AI-animated sitcom!

    Meet The 4:
    • Mubz — The Schemer (always has a "million-dollar" plan)
    • Kael — The Skeptic (does the math, gets dragged in anyway)
    • Zuri — The Fixer (roasts everyone, cleans up the mess)
    • Bode — The Wildcard (takes instructions way too literally)

    New episode every single day!
    Follow us on TikTok & Facebook (@The4FourShow) for bonus clips and daily chaos.

    Disclosure: Episodes are produced using generative AI visuals, open-source AI voices, and custom editing.
    ```
  - **Default Upload Settings:**
    - Category: `Entertainment` (or `Comedy`)
    - Playlist: `The4(four) — Season 1 (Daily Episodes)`
    - Altered Content: Toggle **Yes** when uploading synthetic media/voices.

---

## 4. TikTok Account Setup
- **Name:** `The4(four)`
- **Username:** `@the4four` *(if taken: `@the4fourshow` or `@the4fourhq`)*
- **Profile Photo:** Upload `assets/branding/logo_profile_1080x1080.png`
- **Bio (80 chars max):**
  ```text
  4 roommates. 1 daily bad idea.
  New eps daily on YouTube & FB!
  ```
- **Daily Routine:** Post `epXXX_clip_01_9x16.mp4`, `clip_02`, `clip_03` spaced 4–6 hours apart and toggle **"AI-generated"** on upload.
