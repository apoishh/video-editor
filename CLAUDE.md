# Montage Editor — agent instructions

This repo turns a folder of travel, hiking or random footage into a short cinematic **16:9** montage or vlog cut to music. Python + ffmpeg analyze the footage and music. **FilmCraft (ArtCraft) over MCP** holds the editable timeline. The user fine-tunes and exports in FilmCraft.

There are two kinds of session:
- **Toolkit session:** builds the tools. Follow `tasks/plan.md` and `tasks/todo.md`.
- **Edit session:** makes one video. The user starts it with a prompt from `docs/session-prompts.md`. Follow the workflow below.

## Hard rules
- **Never commit or push media**, `projects/`, `.fcproj` or downloaded songs/references. Run `git status` before every push and check that nothing personal is staged. The repo is **public**.
- **Leave the user's footage folder as it is:** no moving, renaming or deleting. Read it only. Write working files to `projects/<name>/` only.
- FilmCraft's MCP has no folder lock. Point it only at the footage folder and `projects/<name>/`.
- Downloaded songs and references are for the user's private edits. Remind the user once about music rights before they post.
- Use `.venv\Scripts\python.exe` for every tool in `tools/`.

## Edit session workflow
1. **Set up:** create `projects/<name>/`. Save the user's brief (footage path, song, length, vibe, must-include, avoid, reference) as `brief.md`.
2. **Analyze the footage:** `.venv\Scripts\python.exe tools\analyze_footage.py <folder> <name>` writes `analysis.json` (per clip: duration, fps, size, `hdr`, `vfr`, `has_audio`; per shot: in/out, brightness, sharpness, motion) and `sheets/<clip>.jpg`, with a time label on every tile. **Read the contact sheets yourself.** Note the hero shots, the junk (shaky, blurry, lens cap) and the story beats. Sharpness and motion are only hints; your eyes decide.
3. **Analyze the music:** `tools\analyze_music.py <audio> <name>` writes `beats.json`: tempo, `beats`, `downbeats` (assumes 4/4), `energy_per_second`, and `sections` with energy. Find the build and the drop from the section energy.
4. **Reference, if given:** `tools/analyze_reference.py` *(Task 8: not built yet)*. Write `style.md` and show the user the style notes before cutting.
5. **Write `projects/<name>/edit.json`:** the format is in the docstring at the top of `tools/preview.py`. Pick the shots and order them as a story (establish → journey → peak → resolve). Use `"beats": n` lengths; set `music.start` to a downbeat so cuts sit on the bar. On high energy, cut every 1–2 beats. Open with the strongest hook in the first 2 s, and land the peak shot on the drop. Take each `in` from inside a shot's in/out so the clip doesn't cross a scene cut.
6. **Preview:** `tools\preview.py <name>` writes `timeline.json` (frame-exact cuts, also used for FilmCraft) and `preview.mp4`. Use `--plan-only` to check the timing without rendering. Tell the user the path and ask for notes. Vertical clips get center-cropped to fill 16:9, so avoid them unless the subject is centered.
7. **FilmCraft:** `tools\to_filmcraft.py <name> [--frames 3,10]` builds `projects/<name>/<name>.fcproj` from `timeline.json`. Layout: V1 is the footage (camera audio off, fill-frame), V2 is one adjustment layer with a Lumetri preset (`golden` → "Golden Dusk" + vignette), A1 is the music with a fade-out, plus dips to black at the start and end. `--frames` saves FilmCraft's own render at those times to compare with the preview. Tell the user to open the `.fcproj` in FilmCraft to tweak and export. Re-running it overwrites the `.fcproj`, so ask first if the user may have edited it.

Self-check after changing any tool: `.venv\Scripts\python.exe tools\test_tools.py` must print `SELFTEST OK`.
7. **FilmCraft:** build the timeline from `edit.json` over MCP *(Task 6)*, save it to `projects/<name>/<name>.fcproj` and tell the user it's ready to tweak.

Until a tool exists, do that step by hand with ffmpeg/ffprobe and say so.

## Cinematic defaults (override with the brief or style.md)
- **The user's taste:** scenery over people/selfies, and steady shots. Check candidates with `analyze_footage.steadiest(path, seconds)` → (best start, jitter). Below ~0.3 is tripod-steady; above ~1 reads as shaky.
- **Label workflow in FilmCraft:** Rose = must replace, Yellow = put an alternative on V3 (`"alt"` in edit.json), Green = my new picks. Read the labels from the saved `.fcproj` (`sequence_inspect`, each item's `label`). Back up the file, and check there are no timing or grade edits before rebuilding. Close FilmCraft with a normal window close before rebuilding (if it doesn't exit, it has unsaved changes: ask the user), then reopen it with the project.
- 1920×1080 at the **source frame rate** (the user's A6700 shoots 25 fps; converting 25 → 24 judders). Rec.709.
- Only use `speed` < 1 on high-frame-rate clips (50/100 fps). On 25 fps footage it stutters.
- Grade: `"look": "golden"` (see `LOOKS` in `tools/preview.py`). It's tuned so overcast skies don't go olive-green.
- On big folders, analysis runs at about 1 min per 1 min of 4K footage. Run it in the background.
- Shot length: 1–2 beats on high energy, 2–4 beats on calm parts. Never use a shot's shaky start or end.
- Transitions are mostly hard cuts; use a dip or crossfade only at section changes.
- Light grade: a gentle S-curve, a slight warm or teal-orange tone, no crushed blacks.
- Music fades out over the final 1–2 s, or ends on the song's own ending.

## FilmCraft MCP (verified with v0.21.1)
- Registered in `.mcp.json` as `filmcraft`, running `filmcraft-cli.exe mcp` in **headless** mode. There is no window: the project lives inside the MCP process until you save it. Always finish with `file.saveAs {path: projects/<name>/<name>.fcproj}`, and the user then opens that file in FilmCraft.
- Main tools: `media_import {paths:[abs]}` → item ids; `command_run {id, params}`; `command_batch {steps}`; `sequence_inspect`; `render_preview {seconds}` (a PNG, to check a frame); `command_list` (748 commands — search it, don't dump it).
- Recipe: `file.newSequence {name, width:1920, height:1080, fps:24}` → `timeline.place {item, track:"V1", seconds, sourceIn:{seconds}, duration:{seconds}}` for each cut → music `timeline.place {item, track:"A1", seconds:0}` → `file.saveAs`.
- Time unit: 254016000000 ticks = 1 s. Prefer `{seconds}` objects over raw ticks.
- `ui_*` tools only work against the live app, which isn't set up. Ignore them.

## Environment
- ffmpeg/ffprobe on PATH (winget `Gyan.FFmpeg`). Python 3.10 venv in `.venv` (see `requirements.txt`).
- FilmCraft is installed through the ArtCraft Launcher. Its MCP is enabled by the user in Launcher › Settings › AI agents. See `docs/setup.md`.
