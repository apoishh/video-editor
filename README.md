# video-editor

Turn travel, hiking or random footage into a short cinematic **16:9** montage or vlog cut to music. Claude Code does the work and [FilmCraft](https://github.com/storytold/filmcraft) holds the timeline.

- **Analysis** (Python + ffmpeg): shots, contact sheets, beats and sections, plus the cut pacing of a reference video.
- **Edit:** Claude writes an `edit.json` cut list synced to the beat.
- **Output:** an ffmpeg preview MP4 and a FilmCraft project (built over MCP) for you to tweak and export.

> Status: early. See [tasks/todo.md](tasks/todo.md) for what's built.

## Setup
See [docs/setup.md](docs/setup.md).

## Use
Open Claude Code in this folder and paste a prompt from [docs/session-prompts.md](docs/session-prompts.md), for example:

```
New edit: iceland-hike
Footage: D:\Footage\Iceland
Song: C:\Music\track.mp3
Length: 45s
Vibe: epic & slow
```

Working files go to `projects/<name>/`. That folder, and all media, are gitignored.
