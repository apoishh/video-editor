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
2. **Analyze the footage:** `tools/analyze_footage.py` *(Task 3: not built yet)*. Look at the contact sheets yourself, and note the hero shots, the junk (shaky, blurry, lens cap) and the story beats.
3. **Analyze the music:** `tools/analyze_music.py` *(Task 4)*. Know the BPM, the downbeats and where the build and drop are.
4. **Reference, if given:** `tools/analyze_reference.py` *(Task 8)*. Write `style.md` and show the user the style notes before cutting.
5. **Write `edit.json`:** pick the shots and order them as a story (establish → journey → peak → resolve). Cut on downbeats; on high energy, cut every beat or every 2 beats. Open with the strongest hook in the first 2 s, and land the peak shot on the drop.
6. **Preview:** `tools/preview.py` *(Task 5)* renders an MP4. Tell the user its path and ask for notes.
7. **FilmCraft:** build the timeline from `edit.json` over MCP *(Task 6)*, save it to `projects/<name>/<name>.fcproj` and tell the user it's ready to tweak.

Until a tool exists, do that step by hand with ffmpeg/ffprobe and say so.

## Cinematic defaults (override with the brief or style.md)
- 1920×1080, 24 fps (30 fps when the brief asks for snappy/social), Rec.709.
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
