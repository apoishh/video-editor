# Implementation Plan: Montage Editor (footage → cinematic 16:9 edit)

Source spec: none — built from the brief in the first session (2026-12-08).

## Overview
A small toolkit plus agent instructions. Claude uses them to turn a folder of travel, hiking or random footage into a short cinematic montage or vlog cut to music. Output is **16:9 horizontal**. Claude analyzes the clips and the song (and an optional reference video for style). It then writes an edit decision list (`edit.json`) and builds the timeline in **FilmCraft (ArtCraft) over MCP**. You fine-tune and export in FilmCraft. An ffmpeg preview render is the fallback.

**Two kinds of sessions:**
- **Main session (this one):** builds and maintains the toolkit. Works through the tasks below.
- **Edit sessions (one per video):** use the toolkit on one footage folder, using the prompts in `docs/session-prompts.md`.

## Architecture Decisions
- **Hybrid engine.** Python + ffmpeg do the analysis: shots, motion, beats and reference pacing. FilmCraft MCP assembles the editable timeline. *Why:* FilmCraft gives you a real timeline to tweak, while Python is much better at the analysis.
- **`edit.json` is the single source of truth.** It feeds both the FilmCraft builder and the ffmpeg preview. *Why:* if the MCP path breaks, the edit still renders. FilmCraft also imports FCPXML, which is a second way in.
- **Claude makes the creative choices, not an algorithm.** The scripts only produce facts: shot list, contact sheets, beat grid and reference pacing. Claude looks at the contact sheets and writes `edit.json`. One helper snaps cuts to beats. *Why:* taste beats heuristics, and this keeps the code small.
- **Footage stays where it is.** Sessions write only small working files to `projects/<name>/`, which is gitignored. No media is ever committed.
- **Public repo.** `.gitignore` blocks `projects/`, every media extension, `.fcproj`, `.env` and venvs. A pre-push check stops any media from being pushed.
- **No extra plugins or skills.** Researched options: `ecliptic-ai/beat-sync-video-editing` (depends on the hosted "cadence" MCP), `kajisho5/ffmpeg-skill` and `mcp-video`. Not installed, because the local toolkit plus FilmCraft MCP covers the same ground. The workflow lives in the repo's `CLAUDE.md` so every session loads it automatically.

## Dependency Graph
```
Env setup (ffmpeg, Python venv, FilmCraft + MCP)
   ├── analyze_footage.py ──┐
   ├── analyze_music.py ────┼── edit.json (Claude writes) ──┬── preview.py (ffmpeg render)
   └── analyze_reference.py ┘                               └── FilmCraft build via MCP
Repo hygiene (.gitignore, CLAUDE.md, prompt guide) ── push to GitHub
```

## Task List

### Phase 1: Foundation (fail-fast on FilmCraft)
- [ ] Task 1: Environment setup and FilmCraft MCP spike
- [ ] Task 2: Repo skeleton, .gitignore and the first public push

### Checkpoint A
- [ ] FilmCraft MCP tools visible in Claude Code; one clip placed on a timeline from Claude
- [ ] Repo on GitHub with zero media files

### Phase 2: First end-to-end slice (folder + song → preview MP4)
- [ ] Task 3: Footage analysis (shots and contact sheets)
- [ ] Task 4: Music analysis (beats, downbeats and sections)
- [ ] Task 5: edit.json format, beat snapping and the ffmpeg preview render

### Checkpoint B
- [ ] Real footage folder + song → a 30–60 s beat-synced 16:9 MP4 you've watched

### Phase 3: FilmCraft timeline
- [ ] Task 6: Build the FilmCraft project from edit.json (MCP, FCPXML fallback)
- [ ] Task 7: Cinematic finishing pass (grade, speed ramps, transitions, titles)

### Checkpoint C
- [ ] Same edit opens in FilmCraft; you can tweak it and export

### Phase 4: Style from inspiration
- [ ] Task 8: Reference video analysis (download, cut pacing and style notes)
- [ ] Task 9: Song links and vlog mode (yt-dlp audio, voice-keeping clips)

### Checkpoint D (done)
- [ ] Full edit session run from `docs/session-prompts.md` with folder + song + reference link
- [ ] README up to date, pushed

## Risks and Mitigations
| Risk | Impact | Mitigation |
|------|--------|------------|
| FilmCraft is young (v0.21) and its MCP commands change | High | Spike in Task 1; `edit.json` + ffmpeg preview always works; FCPXML import is a second path in |
| FilmCraft's MCP has no folder lock (can read/write anywhere you can) | Med | Point it at `projects/` and your footage folder only; give it narrow instructions in `CLAUDE.md` |
| Personal media gets pushed to a public repo | High | Blanket `.gitignore` on media + `projects/`; pre-push check; review `git status` before every push |
| Repo lives in OneDrive → proxies and renders sync to the cloud | Med | Keep renders small or write them outside OneDrive (configurable `WORK_DIR`) |
| Copyrighted songs or reference videos from links | Med | Use them for private edits only; your responsibility when posting; downloaded files are gitignored |
| Phone footage (HEVC, VFR, HDR) breaks cuts or colors | Med | ffprobe check in analysis; preview transcodes to constant frame rate; HDR flagged for tone-mapping |

## Open Questions
- GitHub repo name: defaulting to `video-editor` under your account.
- Typical length target: assuming 30–60 s (Shorts/Reels-length, but 16:9). Will override per session.
