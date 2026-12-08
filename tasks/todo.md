# Todo — Montage Editor

See `tasks/plan.md` for the decisions and risks behind these tasks.

## Phase 1: Foundation

### Task 1: Environment setup and FilmCraft MCP spike
**Description:** Install ffmpeg, a Python venv (librosa, scenedetect, yt-dlp, numpy, pillow) and FilmCraft through the ArtCraft Launcher. **You** turn on Launcher › Settings › AI agents › *Let AI agents use Craft apps*. Only you can change that switch. Then confirm Claude Code can see the ArtCraft/FilmCraft MCP tools and place one clip on a timeline.
**Acceptance criteria:**
- [x] `ffmpeg -version`, `ffprobe -version` work; `.venv` has the deps from `requirements.txt`
- [x] FilmCraft MCP server answers (17 tools, v0.21.1); registered in `.mcp.json`. *Note: the Launcher's "AI agents" switch wasn't visible, so it runs headless instead*
- [x] Test clip imported, 2 cuts placed on V1, frame rendered at the correct source time, saved as `.fcproj`
**Verification:** run the commands above; FilmCraft `ui.screenshot` or a manual look
**Dependencies:** None
**Files:** `requirements.txt`, `docs/setup.md`
**Scope:** S

### Task 2: Repo skeleton, .gitignore and the first public push
**Description:** `git init`, `.gitignore` (projects/, *.mp4 *.mov *.mts *.mkv *.avi *.wav *.mp3 *.m4a *.flac *.aac *.jpg *.png *.heic *.fcproj, .venv, .env, renders/, inbox/), README, `CLAUDE.md` (the edit-session workflow), `docs/session-prompts.md`. Create the public GitHub repo `video-editor` and push.
**Acceptance criteria:**
- [x] `git ls-files` shows only code and docs; a dummy `.mp4` in the folder is ignored
- [x] Public repo exists and README explains setup + usage
**Verification:** `git ls-files`, `git check-ignore -v projects/x/a.mp4`, open the repo URL
**Dependencies:** None (parallel with Task 1)
**Files:** `.gitignore`, `README.md`, `CLAUDE.md`, `docs/session-prompts.md`
**Scope:** S

### Checkpoint A
- [x] MCP spike passed (headless mode; recipe recorded in CLAUDE.md)
- [x] Repo pushed, no media. Review with you before Phase 2.

## Phase 2: First end-to-end slice

### Task 3: Footage analysis
**Description:** `tools/analyze_footage.py <folder> <project>`: ffprobe each clip (duration, fps, resolution, rotation, HDR flag), split it into shots with PySceneDetect, score each shot (motion, brightness, sharpness), and save one contact-sheet image per clip so Claude can see the footage. Output goes to `projects/<name>/analysis.json` + `sheets/`.
**Acceptance criteria:**
- [x] Runs on a real folder of 10+ clips without errors; skips non-video files (Krabi: 108 4K clips, 23 min)
- [x] Every shot has in/out seconds and scores; every clip has a time-labelled contact sheet
**Verification:** a small assert-based self-check on a generated test clip (`ffmpeg -f lavfi testsrc`); manual look at the sheets
**Dependencies:** 1
**Files:** `tools/analyze_footage.py`, `tools/test_tools.py`
**Scope:** S

### Task 4: Music analysis
**Description:** `tools/analyze_music.py <audio> <project>`: tempo, beat times, downbeats, energy curve and rough sections (intro/build/drop), using librosa. Output goes to `beats.json`.
**Acceptance criteria:**
- [x] Beat times within ~50 ms on a click-track test file (120.19 BPM detected for 120)
- [x] Sections are listed with start and end times plus energy
**Verification:** self-check with a generated click track at a known BPM
**Dependencies:** 1
**Files:** `tools/analyze_music.py`, `tools/test_tools.py`
**Scope:** S

### Task 5: edit.json, beat snapping and the preview render
**Description:** Define `edit.json` (clips with source/in/out, speed, transition, text; music file + offset; output 1920×1080 at 24/30 fps). `tools/preview.py <project>` snaps cuts to the nearest beat, then renders with ffmpeg: constant frame rate, scaled/cropped to 16:9, crossfades, music with fade out. Document the format in `CLAUDE.md`.
**Acceptance criteria:**
- [x] A hand-written edit.json renders to a 1080p MP4 whose cuts land on beats (frame count exact)
- [x] Mixed fps/resolution/vertical source clips don't break the render (30 fps vertical + 720p + short source tested)
**Verification:** self-check: rendered duration equals the planned duration ±1 frame; you watch it
**Dependencies:** 3, 4
**Files:** `tools/preview.py`, `CLAUDE.md`, `tools/test_tools.py`
**Scope:** M

### Checkpoint B
- [x] Your real folder + song → 44.6 s beat-synced preview (Krabi 2026, DtMF chorus, golden grade). Feedback: steady scenery over selfies, trip order, scenic ending (in CLAUDE.md).

## Phase 3: FilmCraft timeline

### Task 6: Build the FilmCraft project from edit.json
**Description:** Claude-driven step (documented in CLAUDE.md, with a helper only if the command calls repeat): create a 16:9 sequence, import the media, place clips per edit.json, add music on A1 and save as `.fcproj`. Fallback: `tools/to_fcpxml.py` writes FCPXML 1.10 for FilmCraft to import.
**Acceptance criteria:**
- [x] The project reopens with all 35 cuts matching timeline.json exactly (frame, length, source in); FilmCraft frames match the preview and the raw source
- [x] You open, label and save it in FilmCraft (4 review rounds). *Export by you still untested*
**Verification:** FilmCraft screenshot plus your manual tweak test
**Dependencies:** 5, Checkpoint A
**Files:** `CLAUDE.md`, maybe `tools/to_fcpxml.py`
**Scope:** M

### Task 7: Cinematic finishing pass
**Description:** Add a look preset (Lumetri curve/LUT), speed ramps on high-motion shots, a few transitions (dip, whip, crossfade), an optional title card or letterbox, and audio fades — applied in FilmCraft and mirrored in the preview where feasible.
**Acceptance criteria:**
- [x] `look` (golden → Golden Dusk + vignette), `transition` (dip), fades, labels, V3 `alt` show up in FilmCraft
- [x] `titles`: big centered text cards with fades, drawtext in the preview, editable text on V4 in FilmCraft
- [ ] `speed` in FilmCraft (only matters for 50/100 fps footage): not built
**Verification:** before/after screenshots; you approve the look
**Dependencies:** 6
**Files:** `CLAUDE.md`, `tools/preview.py`
**Scope:** M

### Checkpoint C
- [x] Full edit in FilmCraft; review rounds work by labels (`tools/review.py`, `to_filmcraft.py --reopen`).

## Phase 4: Style from inspiration

### Task 8: Reference video analysis
**Description:** `tools/analyze_reference.py <url|file> <project>`: download with yt-dlp (gitignored), detect cuts, measure average shot length, the pacing curve and cuts on beats, and save a contact sheet. Claude writes `style.md` (pacing, shot types, transitions, color, text style) and follows it when writing edit.json.
**Acceptance criteria:**
- [x] Gives shot length stats and cuts-per-beat for a YouTube link (tested on a real link + self-check on known cuts)
- [ ] An edit made "in the style of" the reference has similar pacing (±20% average shot length) *(needs your first reference link)*
**Verification:** compare stats of the reference and the output
**Dependencies:** 5
**Files:** `tools/analyze_reference.py`, `CLAUDE.md`
**Scope:** S

### Task 9: Song links and vlog mode
**Description:** Song from a link (yt-dlp audio → `beats.json`). Vlog mode: detect clips with speech (Silero VAD from faster-whisper; webrtcvad and an energy check both mistook wind and surf for talking), keep their natural audio ducked under the music, and allow longer shots.
**Acceptance criteria:**
- [x] A link-based song works end to end (`analyze_music.py <link> <name>`)
- [x] Speech clips keep their audio, with the music ducked (preview: VAD regions, -12 dB, 0.8 s ramps; FilmCraft: A2 Dialogue + auto-ducking)
**Verification:** a test session using `docs/session-prompts.md`
**Dependencies:** 4, 5
**Files:** `tools/analyze_music.py`, `tools/analyze_footage.py`, `tools/preview.py`
**Scope:** M

### Checkpoint D
- [ ] One full edit session run purely from the prompt guide; README updated; pushed.
