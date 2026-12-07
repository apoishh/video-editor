"""Analyze a footage folder: clip metadata, shots, per-shot scores, contact sheets.

usage: analyze_footage.py <footage_folder> <project_name>
writes projects/<name>/analysis.json and projects/<name>/sheets/<clip>.jpg
"""
import json, subprocess, sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scenedetect import detect, AdaptiveDetector

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mts", ".m2ts", ".mkv", ".avi", ".webm"}
ROOT = Path(__file__).resolve().parent.parent
MAX_TILES = 24  # contact sheet tiles per clip
TILE_W = 320


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
                         capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if v is None:
        return None
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    rotation = 0
    for sd in v.get("side_data_list", []):
        rotation = int(sd.get("rotation", rotation))
    rotation = int(v.get("tags", {}).get("rotate", rotation))
    w, h = v["width"], v["height"]
    if abs(rotation) in (90, 270):
        w, h = h, w
    return {
        "duration": float(info["format"]["duration"]),
        "fps": round(float(num) / float(den), 3) if float(den) else None,
        "width": w, "height": h, "rotation": rotation,
        "codec": v["codec_name"],
        "hdr": v.get("color_transfer") in ("smpte2084", "arib-std-b67"),
        "vfr": v.get("avg_frame_rate") != v.get("r_frame_rate"),
        "has_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
    }


def sample_frames(path, duration):
    """Grab small grayscale+color frames at a fixed step. Returns [(t, bgr_small)]."""
    step = max(0.5, duration / 48)
    cap = cv2.VideoCapture(str(path))
    frames, t = [], 0.0
    while t < duration:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if not ok:
            break
        h, w = f.shape[:2]
        frames.append((round(t, 2), cv2.resize(f, (TILE_W, int(h * TILE_W / w)))))
        t += step
    cap.release()
    return frames


def score(samples):
    """Brightness, sharpness and motion (0..1-ish) over a shot's sampled frames."""
    if not samples:
        return {"brightness": 0, "sharpness": 0, "motion": 0}
    grays = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for _, f in samples]
    motion = [float(np.mean(cv2.absdiff(a, b))) / 255 for a, b in zip(grays, grays[1:])]
    return {
        "brightness": round(float(np.mean([g.mean() for g in grays])) / 255, 3),
        "sharpness": round(float(np.mean([cv2.Laplacian(g, cv2.CV_64F).var() for g in grays])), 1),
        "motion": round(float(np.mean(motion)) if motion else 0.0, 4),
    }


def contact_sheet(samples, dest):
    if len(samples) > MAX_TILES:
        idx = np.linspace(0, len(samples) - 1, MAX_TILES).round().astype(int)
        samples = [samples[i] for i in idx]
    th = samples[0][1].shape[0]
    cols = 6
    rows = -(-len(samples) // cols)
    sheet = Image.new("RGB", (cols * TILE_W, rows * th), "black")
    draw = ImageDraw.Draw(sheet)
    for i, (t, f) in enumerate(samples):
        x, y = (i % cols) * TILE_W, (i // cols) * th
        sheet.paste(Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)), (x, y))
        draw.rectangle([x, y, x + 62, y + 16], fill="black")
        draw.text((x + 3, y + 2), f"{t:.1f}s", fill="yellow")
    sheet.save(dest, quality=80)


def analyze_clip(path, sheets_dir):
    meta = probe(path)
    if meta is None:
        return None
    scenes = detect(str(path), AdaptiveDetector())
    bounds = [(s.get_seconds(), e.get_seconds()) for s, e in scenes] or [(0.0, meta["duration"])]
    samples = sample_frames(path, meta["duration"])
    shots = []
    for i, (s, e) in enumerate(bounds):
        inside = [x for x in samples if s <= x[0] < e]
        shots.append({"index": i, "in": round(s, 3), "out": round(e, 3), "dur": round(e - s, 3), **score(inside)})
    sheet = sheets_dir / f"{path.stem}.jpg"
    if samples:
        contact_sheet(samples, sheet)
    return {"path": str(path), "name": path.name, **meta, "sheet": str(sheet), "shots": shots}


def main(folder, name):
    folder = Path(folder)
    out_dir = ROOT / "projects" / name
    sheets = out_dir / "sheets"
    sheets.mkdir(parents=True, exist_ok=True)
    clips, skipped = [], []
    for p in sorted(folder.rglob("*")):
        if p.suffix.lower() not in VIDEO_EXTS:
            continue
        try:
            c = analyze_clip(p, sheets)
            (clips.append(c) if c else skipped.append(str(p)))
            print(f"ok   {p.name}: {len(c['shots'])} shots" if c else f"skip {p.name}: no video stream")
        except Exception as e:  # one broken file must not kill the whole folder
            skipped.append(str(p))
            print(f"FAIL {p.name}: {e}")
    result = {"folder": str(folder.resolve()), "clips": clips, "skipped": skipped}
    (out_dir / "analysis.json").write_text(json.dumps(result, indent=1))
    print(f"{len(clips)} clips -> {out_dir / 'analysis.json'}")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
