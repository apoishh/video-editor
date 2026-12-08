# Session prompts — how to start an edit session

Open a **new Claude Code session in this repo folder**, so it loads `CLAUDE.md` with the workflow. Copy one of the templates below and fill in the `< >` parts. Delete any line you don't need.

> Keep your footage where it is; just give its path. Claude writes only working files to `projects/<name>/`, which is never pushed to GitHub.

---

## 1. Basic montage (folder + song)

```
New edit: <project-name, e.g. iceland-hike-2026>
Footage: <C:\path\to\folder>
Song: <C:\path\to\song.mp3  OR  https://link-to-song>
Length: <30s | 45s | 60s | match song section "chorus">
Vibe: <e.g. epic & slow, upbeat & punchy, calm golden-hour>
Must include: <clips/moments you want, e.g. "summit shot GX010234", "the waterfall">
Avoid: <e.g. shaky clips, clips with people's faces, anything from day 2>
Title: <optional big title card, e.g. "ICELAND" on the opener, "DAY 3" on the drop>
Build it in FilmCraft, show me a preview MP4 first.
```

## 2. Recreate a reference style

```
New edit: <project-name>
Footage: <C:\path\to\folder>
Style reference: <https://youtube.com/... or tiktok link or local file>
Copy from the reference: <pacing | transitions | color look | text style | all>
Song: <use the reference's song | my file C:\...\song.mp3 | link>
Length: <match reference | 30s | 60s>
Analyze the reference first and tell me the style notes before you cut.
```

## 3. Vlog cut (keeps people talking)

```
New edit: <project-name>
Mode: vlog
Footage: <C:\path\to\folder>
Keep talking clips: <yes, all | only these: ...>
Music: <file/link>, ducked under voices
Length: <2-4 min>
Story order: <chronological | best moments first | my order: ...>
Text: <location titles / day counters / none>
```

Claude lists the clips where someone talks (found automatically) and keeps their sound. The music drops by about 12 dB while people talk and comes back between sentences, in the preview and in FilmCraft (voices on A2). To change how much the music drops, select the music clip in FilmCraft → Essential Sound → Ducking, or tell Claude "duck the music less".

## 4. Review round with labels in FilmCraft (easiest)

In FilmCraft, right-click a clip → **Label**:
- **Rose** = must change
- **Yellow** = maybe. Claude puts an alternative on V3 above it, and you delete the V3 clip to keep the original.
- **Green** on a V3 alternative = take it. **Rose** on a V3 alternative = keep the original.

Save (Ctrl+S), then:

```
Project: <project-name>
Labels done and saved. <optional hints: "more beach", "end on a sunset", "keep trip order">
```

Claude backs up your project, reads the labels, picks steady scenic replacements, rebuilds, and reopens FilmCraft for you.
If you also trimmed or re-graded things yourself, Claude will tell you what a rebuild would undo before doing it.

## 5. Follow-up tweaks in words (same session or a new one)

```
Project: <project-name>
Changes:
- <cut 3 is too long, trim to 1 beat>
- <swap the opening shot for the sunrise clip>
- <warmer color, less contrast>
- <end on the drop at 0:42, not a fade>
Update FilmCraft and re-render the preview.
```

---

## What Claude confirms with you first

After scanning your footage, Claude shows its specs (e.g. "108 clips, 3840×2160 4K @ 25 fps, H.264 8-bit, SDR") and proposes the edit settings (size, fps, platform). It also tells you whether the song is copyrighted and what that means for posting on each platform. Nothing gets cut until you say yes. At the end you get the export preset to use per platform: see [export-settings.md](export-settings.md).

## Tips for better results
- **Name standout clips** or put them in a `favorites` subfolder. Claude will prioritize them.
- **Give one reference at a time.** Mixing two styles averages them into nothing.
- **Say the platform** (YouTube, IG feed, TikTok) even though the output is 16:9. It changes pacing and the hook in the first 2 seconds.
- **Songs from links** are for your own edits. Check the music rights before you post (YouTube Audio Library, Epidemic, Artlist are safe sources).
- Before any GitHub push, Claude runs `git status` — media and `projects/` are gitignored, but glance at it anyway.

## Main (toolkit) session prompt

Use this to keep building the toolkit itself:

```
Continue the toolkit: read tasks/plan.md and tasks/todo.md, do the next unchecked task,
verify it, check it off, and stop at the next checkpoint for my review.
```
