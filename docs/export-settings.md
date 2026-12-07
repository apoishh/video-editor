# Export settings per platform

Claude reports your footage specs after analysis and confirms the edit settings with you before cutting. Use this page when you export from FilmCraft. The names in **bold** are FilmCraft's built-in export presets.

Platforms change their limits often, so if an upload looks wrong, check the platform's current help page.

## 1. Edit (sequence) settings: match your footage

| Your footage | Sequence | Why |
|---|---|---|
| 4K (3840×2160) | **3840×2160** if YouTube is a target, else 1920×1080 | YouTube gives 4K uploads a better codec, which looks sharper even for 1080p viewers |
| 1080p | 1920×1080 | Don't upscale for social apps |
| 25 fps (Sony/PAL, e.g. the A6700 here) | **25 fps** | Converting 25 → 24 or 30 judders |
| 24 / 30 / 60 fps | the same as the footage | 50/60 fps footage can also give smooth 2× slow motion in a 25/30 fps edit |
| Mixed frame rates | the most common one | The rest gets converted |
| HDR (HLG / PQ, phones) | SDR Rec.709 | The preview tone-maps; social apps handle SDR most reliably |

## 2. Export presets (16:9 edits)

| Where | FilmCraft preset | Notes |
|---|---|---|
| **YouTube** (normal video) | **YouTube 2160p 4K Ultra HD** (45 Mbps), or **YouTube 1080p Full HD** (16 Mbps) for a 1080p sequence | Keep 25 fps. The best-quality option for 16:9. |
| **Instagram** (feed / Reels) | **High Quality 1080p HD** (20 Mbps) | Instagram re-compresses everything, so 4K brings no benefit. 16:9 shows with black bars in Reels. |
| **TikTok** | **High Quality 1080p HD** | Shows letterboxed (black bars above and below) in the vertical feed |
| **YouTube Shorts** | **High Quality 1080p HD** | A 16:9 upload under ~3 min may still be treated as a Short, with bars |
| **Vimeo** | **Vimeo 2160p 4K Ultra HD** / **Vimeo 1080p Full HD** | |
| **Master copy** for your archive | **H.264 High 10 Master**, or **Apple ProRes 422 HQ** (big files) | Re-export to any platform later without double compression |

## 3. Vertical (9:16) presets: only for a vertical version

**TikTok 1080×1920**, **Instagram Reels 1080×1920** and **YouTube Shorts 1080×1920** *scale to fill*: they **crop the center out of a 16:9 edit**, so only about a third of the width survives. Use them only for an edit reframed for vertical, never on the 16:9 cut as it is. These presets also normalize loudness to −14 LUFS; the 16:9 presets don't, which is fine for music edits.

## Quick picks for this project's style (16:9 cinematic montage)

- Footage from the A6700 (4K 25 fps): edit **3840×2160 @ 25 fps** → export **YouTube 2160p 4K Ultra HD** for YouTube and **High Quality 1080p HD** for Instagram/TikTok.
- Phone footage (often 4K 30/60 fps HDR): edit **1920×1080 @ 30 fps SDR** unless YouTube 4K matters.
