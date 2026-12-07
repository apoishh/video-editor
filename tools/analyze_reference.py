"""Measure the editing style of a reference video (a link or a local file).

usage: analyze_reference.py <url | video_file> <project_name>
writes projects/<name>/reference/style.json and reference/shots.jpg (one frame per shot, with its length)
Then Claude looks at shots.jpg, writes projects/<name>/style.md and follows it when cutting.

style.json: shot count, shot length stats (mean/median/min/max), cuts per minute, a pacing curve (mean shot length
per 5 s), how many cuts land on a beat of the reference's own music (beat-synced editing or not), beats per shot,
and per-shot color hints (brightness, contrast, saturation, warmth) plus letterbox detection.
Only hard cuts are detected; slow dissolves read as one long shot.
"""
import json, subprocess, sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scenedetect import detect, AdaptiveDetector

sys.path.insert(0, str(Path(__file__).parent))
import analyze_music  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BEAT_TOL = 0.08  # a cut within 80 ms of a beat counts as on the beat


def download_video(url, dest_dir):
    import yt_dlp
    dest_dir.mkdir(parents=True, exist_ok=True)
    opts = {"format": "bv*[height<=720]+ba/b[height<=720]/b", "merge_output_format": "mp4", "noplaylist": True,
            "quiet": True, "outtmpl": str(dest_dir / "reference.%(ext)s")}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return Path(ydl.prepare_filename(info)).with_suffix(".mp4"), info.get("title")


def frame_at(cap, t):
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = cap.read()
    return f if ok else None


def color_hints(f):
    h = f.shape[0]
    gray = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    rows = gray.mean(axis=1)
    bar = 0
    while bar < h // 4 and rows[bar] < 12 and rows[h - 1 - bar] < 12:
        bar += 1
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
    b, _, r = [float(c.mean()) for c in cv2.split(f)]
    return {"brightness": round(float(gray.mean()) / 255, 3), "contrast": round(float(gray.std()) / 255, 3),
            "saturation": round(float(hsv[..., 1].mean()) / 255, 3), "warmth": round((r - b) / 255, 3),
            "letterbox": round(bar / h, 3)}


def main(src, name):
    out = ROOT / "projects" / name / "reference"
    out.mkdir(parents=True, exist_ok=True)
    title = None
    if str(src).startswith(("http://", "https://")):
        src, title = download_video(src, out)
        print(f"downloaded -> {src}")
    src = Path(src).resolve()

    scenes = detect(str(src), AdaptiveDetector())
    cap = cv2.VideoCapture(str(src))
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 25)
    bounds = [(s.get_seconds(), e.get_seconds()) for s, e in scenes] or [(0.0, duration)]
    lengths = np.array([e - s for s, e in bounds])
    cuts = [s for s, _ in bounds[1:]]

    has_audio = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                     "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip())
    music = None
    if has_audio:
        wav = out / "audio.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "22050", str(wav)], check=True)
        m = analyze_music.analyze(wav)
        beats = np.array(m["beats"])
        on_beat = [bool(len(beats) and np.min(np.abs(beats - c)) <= BEAT_TOL) for c in cuts]
        music = {"tempo": m["tempo"], "cuts_on_beat": round(float(np.mean(on_beat)), 3) if cuts else None,
                 "beats_per_shot_median": round(float(np.median(lengths) / (60 / m["tempo"])), 2) if m["tempo"] else None,
                 "sections": m["sections"]}

    shots = []
    for i, (s, e) in enumerate(bounds):
        f = frame_at(cap, (s + e) / 2)
        shots.append({"index": i, "start": round(s, 3), "len": round(e - s, 3), **(color_hints(f) if f is not None else {})})
    pacing = [{"t": t, "mean_shot": round(float(np.mean([l for (s, _), l in zip(bounds, lengths) if t <= s < t + 5] or [0])), 2)}
              for t in range(0, int(duration) + 1, 5)]

    style = {
        "source": title or src.name, "duration": round(duration, 2), "shots": len(bounds),
        "shot_len": {"mean": round(float(lengths.mean()), 3), "median": round(float(np.median(lengths)), 3),
                     "min": round(float(lengths.min()), 3), "max": round(float(lengths.max()), 3)},
        "cuts_per_minute": round(len(cuts) / duration * 60, 1) if duration else 0,
        "music": music, "pacing_5s": pacing,
        "color_avg": {k: round(float(np.mean([s[k] for s in shots if k in s])), 3)
                      for k in ("brightness", "contrast", "saturation", "warmth", "letterbox")},
        "shot_list": shots,
    }
    (out / "style.json").write_text(json.dumps(style, indent=1))

    # contact sheet: one tile per shot (up to 48), labelled with index and length
    tiles = []
    for s in shots[:48]:
        f = frame_at(cap, s["start"] + s["len"] / 2)
        if f is not None:
            h, w = f.shape[:2]
            im = Image.fromarray(cv2.cvtColor(cv2.resize(f, (240, int(h * 240 / w))), cv2.COLOR_BGR2RGB))
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 92, 14], fill="black")
            d.text((3, 2), f"#{s['index']} {s['len']:.2f}s", fill="yellow")
            tiles.append(im)
    cap.release()
    if tiles:
        th, cols = max(t.height for t in tiles), 8
        sheet = Image.new("RGB", (cols * 240, -(-len(tiles) // cols) * th), "black")
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % cols) * 240, (i // cols) * th))
        sheet.save(out / "shots.jpg", quality=85)

    print(f"{style['shots']} shots, median {style['shot_len']['median']}s, {style['cuts_per_minute']} cuts/min"
          + (f", {music['cuts_on_beat']:.0%} of cuts on the beat at {music['tempo']} BPM" if music and music["cuts_on_beat"] is not None else "")
          + f" -> {out / 'style.json'}")
    return style


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
