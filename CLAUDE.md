# Montage Editor — agent instructions

This repo turns a folder of travel, hiking or random footage into a short cinematic **16:9** montage or vlog cut to music. Python + ffmpeg analyze the footage and music. **FilmCraft (ArtCraft) over MCP** holds the editable timeline. The user fine-tunes and exports in FilmCraft.

There are two kinds of session:
- **Toolkit session:** builds the tools. Follow `tasks/plan.md` and `tasks/todo.md`.
- **Edit session:** makes one video. The user starts it with a prompt from `docs/session-prompts.md`. Follow the workflow below.

## Hard rules
- **Never commit or push media**, `projects/`, `.fcproj` or downloaded songs/references. Run `git status` before every push and check that nothing personal is staged. The repo is **public**.
- **Leave the user's footage folder as it is:** no moving, renaming or deleting. Read it only. Write working files to `projects/<name>/` only.
- FilmCraft's MCP has no folder lock. Point it only at the footage folder and `projects/<name>/`.
- Downloaded songs and references are for the user's private edits. **Always report the song's copyright status together with the settings confirmation** (step 2) and say what it means for posting.
- Use `.venv\Scripts\python.exe` for every tool in `tools/`.

## Edit session workflow
1. **Set up:** create `projects/<name>/`. Save the user's brief (footage path, song, length, vibe, must-include, avoid, reference) as `brief.md`.
2. **Analyze the footage:** `.venv\Scripts\python.exe tools\analyze_footage.py <folder> <name>` writes `analysis.json` (per clip: duration, fps, size, `hdr`, `vfr`, `has_audio`; per shot: in/out, brightness, sharpness, motion) and `sheets/<clip>.jpg`, with a time label on every tile. **Read the contact sheets yourself.** Note the hero shots, the junk (shaky, blurry, lens cap) and the story beats. Sharpness and motion are only hints; your eyes decide. Each clip also gets `speech` (where someone talks) and `speech_ratio`; on an older `analysis.json`, add them with `toolsnalyze_footage.py --speech <name>`.
   **Then always confirm specs with the user before cutting:** show the `FOOTAGE SPECS` summary the tool prints (resolution/4K vs 1080p, fps, codec, bit depth, HDR/SDR, total minutes, notes). Propose the edit settings from `docs/export-settings.md` (sequence size, fps, target platform(s)), **plus the song's copyright status** (step 3), and wait for a yes. Put the agreed `width`/`height`/`fps` in `edit.json`.
3. **Analyze the music:** `tools\analyze_music.py <audio file | song link> <name>` writes `beats.json`: tempo, `beats`, `downbeats` (assumes 4/4), `energy_per_second`, and `sections` with energy. A link is downloaded with yt-dlp (single video, never the playlist) to `projects/<name>/music/`. For a link it also stores `source` (title, uploader, license, `rights_lines` such as "Provided to YouTube by…", "(C) 2006 Universal Music", Vevo) and prints `MUSIC RIGHTS`. For a local file, ask where it came from. Report it as one of: **copyrighted label/commercial release** (a "(C)/(P)" or "Provided to YouTube by" line, Vevo, a known artist: personal use only; on Instagram/TikTok use the app's own music library instead, on YouTube expect a Content ID claim (ads money goes to the owner, or the video gets muted/blocked)); **royalty-free / Creative Commons** (say the license and any credit line needed); **unknown** (treat as copyrighted). Never call a song "safe" without a license that says so. Find the build and the drop from the section energy; when the user asks for "the chorus", it's usually the highest-energy section.
4. **Reference, if given:** `tools\analyze_reference.py <link | file> <name>` writes `reference/style.json` (shot length stats, cuts per minute, a pacing curve per 5 s, how many cuts land on the beat and beats per shot, color averages, letterbox) and `reference/shots.jpg` (one frame per shot). Look at the sheet, then write `style.md`: pacing, shot types, transitions, color, text, framing. Show the user the notes before cutting, then match the reference's beats per shot and color in `edit.json`. Only hard cuts are detected: if it looks like dissolves, say so.
5. **Write `projects/<name>/edit.json`:** the format is in the docstring at the top of `tools/preview.py`. Pick the shots and order them as a story (establish → journey → peak → resolve). Use `"beats": n` lengths; set `music.start` to a downbeat so cuts sit on the bar. On high energy, cut every 1–2 beats. Open with the strongest hook in the first 2 s, and land the peak shot on the drop. Take each `in` from inside a shot's in/out so the clip doesn't cross a scene cut.
6. **Preview:** `tools\preview.py <name>` writes `timeline.json` (frame-exact cuts, also used for FilmCraft) and `preview.mp4`. Use `--plan-only` to check the timing without rendering. Tell the user the path and ask for notes. Vertical clips get center-cropped to fill 16:9, so avoid them unless the subject is centered.
7. **FilmCraft:** `tools\to_filmcraft.py <name> --reopen [--frames 3,10]` builds `projects/<name>/<name>.fcproj` from `timeline.json` and records `built_seq.json`. Layout: V1 is the footage (camera audio off, fill-frame), V2 is one adjustment layer with a Lumetri preset (`golden` → "Golden Dusk" + vignette), V3 holds any `"alt"` alternatives (graded separately), V4 holds the `"titles"` (editable text, ungraded), A1 is the music with a fade-out, plus dips to black at the start and end. `--reopen` closes the FilmCraft window first (it refuses if there are unsaved changes: then ask the user to save) and reopens it on the new build. `--frames` saves FilmCraft's own render at those times to compare with the preview.
   With every finished build, tell the user which FilmCraft export preset to use for each platform they named (`docs/export-settings.md`).
8. **Review rounds:** the user labels clips in FilmCraft and saves. Run `tools\review.py <name>`. It backs up the project, lists the labels the user set (any that differ from `built_seq.json`), reports their own edits (cut timing, grade, removed V3 alternatives), and warns about unsaved changes. Labels: **Rose** = replace; **Yellow** = maybe, so add an `"alt"` on V3; **Green** = alternative accepted (or my new picks); **Rose on a V3 alt** = keep the original. Pick replacements with `steadiest()` plus your own eyes (scenery first), update `edit.json`, then run `preview.py` and `to_filmcraft.py --reopen`. If `review.py` reports user edits, don't rebuild over them: tell the user what would be lost and ask first.

Self-check after changing any tool: `.venv\Scripts\python.exe tools\test_tools.py` must print `SELFTEST OK`.

## Vlog mode (the brief says `Mode: vlog`)
- Talking clips (`speech_ratio` > ~0.3) keep their voice: set `"audio": true` on them in `edit.json` (optional `"gain_db"`). The music ducks under the voice by `"duck_db"` (default −12) in the preview and in FilmCraft (camera audio on A2, typed Dialogue; FilmCraft's auto-ducking keyframes the music on A1).
- Use `"dur"` with `"snap": false` on talking clips so nobody gets cut mid-sentence: start just before a `speech` segment and end just after it. B-roll between the talking clips still cuts on the beat.
- Shooting order, 2–4 min unless the brief says otherwise; shots can run longer (3–8 s of B-roll, whole sentences for talking).
- The VAD is a hint: shouting kids or a busker count as speech too. Check the sheet; ask the user if a clip's audio matters.
- `"audio"` is ignored on clips with `"speed"` other than 1.

## Cinematic defaults (override with the brief or style.md)
- **The user's taste:** scenery over people/selfies, and steady shots. Check candidates with `analyze_footage.steadiest(path, seconds)` → (best start, jitter). Below ~0.3 is tripod-steady; above ~1 reads as shaky.
- **Order:** shooting order (camera file numbers), so places and color looks stay grouped, fitted to the song's sections. A scenic shot to end on, even if it's out of order.
- 1920×1080 at the **source frame rate** (the user's A6700 shoots 25 fps; converting 25 → 24 judders). Rec.709.
- Only use `speed` < 1 on high-frame-rate clips (50/100 fps). On 25 fps footage it stutters.
- Grade: `"look": "golden"` (see `LOOKS` in `tools/preview.py`). It's tuned so overcast skies don't go olive-green. For sport, daylight or a "fun" vibe use `"vivid"` (neutral white balance, punchy contrast and colour; FilmCraft "Boost Vibrance" + contrast). In vlogs, check voice levels: add `"gain_db"` so talking sits a few dB above the music.
- On big folders, analysis runs at about 1 min per 1 min of 4K footage. Run it in the background.
- Shot length: 1–2 beats on high energy, 2–4 beats on calm parts. Never use a shot's shaky start or end.
- Transitions are mostly hard cuts; use a dip or crossfade only at section changes.
- Title cards (`"titles"` in `edit.json`) only when the brief asks for text: one or two big words (a place, a day), 2–3 s, over a calm scenic shot, often the opener or the drop. Never over faces or busy action.
- Light grade: a gentle S-curve, a slight warm or teal-orange tone, no crushed blacks.
- Music fades out over the final 1–2 s, or ends on the song's own ending.

## FilmCraft MCP (verified with v0.21.1)
- Registered in `.mcp.json` as `filmcraft`, running `filmcraft-cli.exe mcp` in **headless** mode. There is no window: the project lives inside the MCP process until you save it. Always finish with `file.saveAs {path: projects/<name>/<name>.fcproj}`, and the user then opens that file in FilmCraft.
- Main tools: `media_import {paths:[abs]}` → item ids; `command_run {id, params}`; `command_batch {steps}`; `sequence_inspect`; `render_preview {seconds}` (a PNG, to check a frame); `command_list` (748 commands — search it, don't dump it).
- `tools/to_filmcraft.py` holds the working recipe and a small MCP client (`FilmCraft`, `inspect_project`). Reuse it rather than calling MCP tools by hand.
- Lessons: 4K clips land at 100% in a 1080p sequence (a 2x zoom), so run `clip.fillFrame`. Use ticks for exact frames (254016000000 per second). The default clip label color varies by media type. `lumetri.applyPreset` names come from `lumetri.presets`.
- `ui_*` tools only work against the live app, which isn't set up. Ignore them.

## Environment
- ffmpeg/ffprobe on PATH (winget `Gyan.FFmpeg`). Python 3.10 venv in `.venv` (see `requirements.txt`).
- FilmCraft is installed through the ArtCraft Launcher at `C:\Program Files\FilmCraft\`. No Launcher setting is needed; see `docs/setup.md`.
