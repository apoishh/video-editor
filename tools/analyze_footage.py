"""Analyze a footage folder: clip metadata, shots, per-shot scores, contact sheets.

usage: analyze_footage.py <footage_folder> <project_name>
       analyze_footage.py --speech <project_name>   (add speech detection to an existing analysis.json)
writes projects/<name>/analysis.json and projects/<name>/sheets/<clip>.jpg
Per clip "speech": [[start, end], ...] seconds where someone talks, "speech_ratio": share of the clip.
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
        "codec": v["codec_name"], "pix_fmt": v.get("pix_fmt"),
        "bit_depth": 10 if "10" in (v.get("pix_fmt") or "") else 8,
        "bitrate_mbps": round(int(info["format"].get("bit_rate", 0)) / 1e6, 1),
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


SHAKE_FPS = 12.5


def shake_profile(path, width=256):
    """Per-step camera jitter (px at `width`): change in global frame shift between consecutive samples.
    A smooth pan or tripod shot stays near 0; handheld wobble spikes. Returns (times, jitter)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"fps={SHAKE_FPS},scale={width}:-2,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    probe_h = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={width}:-2", "-frames:v", "1",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    h = len(probe_h) // width
    frames = np.frombuffer(raw, np.uint8)[: len(raw) // (width * h) * width * h].reshape(-1, h, width).astype(np.float32)
    win = cv2.createHanningWindow((width, h), cv2.CV_32F)
    shifts = np.array([cv2.phaseCorrelate(a, b, win)[0] for a, b in zip(frames, frames[1:])])
    jitter = np.linalg.norm(np.diff(shifts, axis=0), axis=1) if len(shifts) > 1 else np.zeros(0)
    return np.arange(len(jitter)) / SHAKE_FPS, jitter


def steadiest(path, length, profile=None):
    """Start time of the steadiest `length`-second window, and its mean jitter (lower = steadier)."""
    t, j = profile or shake_profile(path)
    n = max(1, int(length * SHAKE_FPS))
    if len(j) <= n:
        return 0.0, float(j.mean()) if len(j) else 0.0
    means = np.convolve(j, np.ones(n) / n, mode="valid")
    i = int(np.argmin(means))
    return round(float(t[i]), 2), round(float(means[i]), 3)


def speech_segments(path):
    """Where people talk in a clip's audio: [[start, end], ...] in seconds.
    Silero neural VAD (bundled with faster-whisper): wind and surf don't trigger it the way simple VADs do.
    Still a hint: shouting kids or a busker count as speech too."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    ts = get_speech_timestamps(x, VadOptions(min_speech_duration_ms=400, min_silence_duration_ms=500))
    return [[round(t["start"] / 16000, 2), round(t["end"] / 16000, 2)] for t in ts]


def add_speech(c):
    segs = speech_segments(c["path"]) if c.get("has_audio") else []
    c["speech"] = segs
    c["speech_ratio"] = round(sum(e - s for s, e in segs) / c["duration"], 3) if c["duration"] else 0.0
    return c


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
    return add_speech({"path": str(path), "name": path.name, **meta, "sheet": str(sheet), "shots": shots})


def speech_only(name):
    """Add speech/speech_ratio to an existing analysis.json without redoing the slow video analysis."""
    p = ROOT / "projects" / name / "analysis.json"
    a = json.loads(p.read_text())
    for c in a["clips"]:
        add_speech(c)
    p.write_text(json.dumps(a, indent=1))
    talk = sorted((c for c in a["clips"] if c["speech_ratio"] > 0.1), key=lambda c: -c["speech_ratio"])
    print(f"{len(talk)} clips with talking (>10% speech):")
    for c in talk:
        print(f"  {c['name']}: {c['speech_ratio']:.0%}  {c['speech'][:4]}")
    return a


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
    result = {"folder": str(folder.resolve()), "summary": summarize(clips), "clips": clips, "skipped": skipped}
    (out_dir / "analysis.json").write_text(json.dumps(result, indent=1))
    print(f"{len(clips)} clips -> {out_dir / 'analysis.json'}")
    print("FOOTAGE SPECS (confirm output settings with the user):")
    for g in result["summary"]["groups"]:
        print(f"  {g['clips']:>3} clips  {g['format']}  ({g['minutes']} min)")
    print(f"  total {result['summary']['total_minutes']} min" + "".join(f"\n  note: {n}" for n in result["summary"]["notes"]))
    return result


def summarize(clips):
    """Group clips by resolution/fps/codec/bit depth/HDR so the user can confirm the output settings."""
    groups = {}
    for c in clips:
        short = min(c["width"], c["height"])
        name = next(n for px, n in ((2160, "4K"), (1440, "1440p"), (1080, "1080p"), (720, "720p"), (0, "SD")) if short >= px)
        label = (f"{c['width']}x{c['height']} {name}"
                 f" @ {c['fps']} fps, {c['codec']} {c['bit_depth']}-bit, {'HDR' if c['hdr'] else 'SDR Rec.709'}"
                 f"{', vertical' if c['height'] > c['width'] else ''}")
        g = groups.setdefault(label, {"format": label, "clips": 0, "minutes": 0.0})
        g["clips"] += 1
        g["minutes"] = round(g["minutes"] + c["duration"] / 60, 1)
    notes = []
    if len({c["fps"] for c in clips}) > 1:
        notes.append("mixed frame rates: pick one sequence fps (usually the most common); others get converted")
    if any(c["hdr"] for c in clips):
        notes.append("HDR clips present: preview tone-maps them to SDR Rec.709")
    if any(c["vfr"] for c in clips):
        notes.append("variable frame rate clips (phone footage): converted to constant fps on render")
    if any(c["fps"] and c["fps"] >= 50 for c in clips):
        notes.append("50/60+ fps clips: usable for smooth slow motion")
    return {"groups": sorted(groups.values(), key=lambda g: -g["clips"]),
            "total_minutes": round(sum(c["duration"] for c in clips) / 60, 1), "notes": notes}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--speech":
        speech_only(sys.argv[2])
    elif len(sys.argv) == 3:
        main(sys.argv[1], sys.argv[2])
    else:
        sys.exit(__doc__)
