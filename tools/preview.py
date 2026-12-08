"""Resolve edit.json against the beat grid and render a 16:9 preview MP4 with ffmpeg.

usage: preview.py <project_name> [--plan-only] [--no-music]
reads  projects/<name>/edit.json (+ beats.json if music is set)
writes projects/<name>/timeline.json (resolved, frame-exact cuts) and projects/<name>/preview.mp4
--no-music writes preview-nomusic.mp4 instead: same cut, only the kept camera voices (add music in the
Instagram/TikTok app from its licensed library)

edit.json:
{
  "fps": 24, "width": 1920, "height": 1080,          # optional, these are the defaults
  "music": {"path": "C:/song.mp3", "start": 12.0},   # optional; start = offset into the song
  "fade_out": 1.5,                                    # seconds of video+audio fade at the end
  "look": "golden",                                   # optional grade: a LOOKS name or a raw ffmpeg filter chain
  "clips": [
    {"src": "C:/footage/a.mp4", "in": 4.0, "beats": 2},           # length in beats (needs music)
    {"src": "C:/footage/b.mp4", "in": 0.5, "dur": 1.8, "speed": 0.5, "transition": "dip"}
  ]
}
"dur" cuts are snapped to the nearest beat unless "snap": false is set on the clip.
"speed" < 1 is slow motion; source used = timeline length * speed.
Vlog: "audio": true on a clip keeps its camera audio (optional "gain_db": 3). The music ducks by top-level
"duck_db" (default -12) wherever someone talks in those clips, with 0.8 s ramps like FilmCraft's auto-ducking.
Title cards: top-level "titles": [{"text": "KRABI", "at": 2.0, "dur": 2.5}] (optional "size": px, default 180;
"at" snaps to the nearest beat unless "snap": false). Big, white, centered, 0.4 s fades; on V4 in FilmCraft.
FilmCraft-only (ignored by the preview): "label": "green" colors the clip; "alt": {"src", "in"} puts an
alternative shot on V3 above it (same slot) so the user can delete/disable it to fall back to the original.
"""
import json, shutil, subprocess, sys, tempfile
from bisect import bisect_left
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# "look" in edit.json: a name from LOOKS, or any raw ffmpeg filter chain. Applied after scaling (cheap at 1080p).
LOOKS = {
    # warm golden-hour: warmer white balance, soft S-curve with barely lifted blacks, amber highlights,
    # a touch less green (teal shadows turned overcast skies olive), light vignette
    "golden": "colortemperature=temperature=4600:mix=0.7,"
              "curves=master='0/0.02 0.25/0.2 0.5/0.5 0.75/0.81 1/0.97',"
              "colorbalance=rh=0.04:bh=-0.05:gm=-0.015,eq=saturation=1.18,vignette=angle=PI/6",
    # bright, punchy sport/daylight: neutral white balance, S-curve that holds bright windows, more colour
    "vivid": "curves=master='0/0 0.25/0.21 0.5/0.52 0.8/0.84 1/0.96',vibrance=intensity=0.35,eq=saturation=1.12",
}
# title cards: same font in the preview (drawtext) and FilmCraft (graphics.newText)
TITLE_FONT, TITLE_STYLE, TITLE_FILE = "Segoe UI", "Black", "C:/Windows/Fonts/seguibl.ttf"
TITLE_SIZE, TITLE_FADE = 180, 0.4  # px at 1080p, seconds of fade in/out
HDR_TO_709 ="zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv"


def nearest(beats, t):
    i = bisect_left(beats, t)
    cands = [b for b in beats[max(0, i - 1):i + 1]]
    return min(cands, key=lambda b: abs(b - t)) if cands else t


def resolve(edit, beats_doc=None):
    """Turn edit clips into frame-exact timeline entries. Pure function (tested)."""
    fps = edit.get("fps", 24)
    start = edit.get("music", {}).get("start", 0.0)
    beats = [b - start for b in (beats_doc or {}).get("beats", []) if b >= start]
    beat_len = 60 / beats_doc["tempo"] if beats_doc else None
    t, frame_pos, out = 0.0, 0, []
    for c in edit["clips"]:
        if "beats" in c:
            if not beats:
                raise ValueError(f"clip {c['src']} uses 'beats' but there is no beats.json/music")
            i = beats.index(nearest(beats, t))
            j = i + c["beats"]
            end = beats[j] if j < len(beats) else t + c["beats"] * beat_len  # past the last beat: use tempo
        else:
            end = t + c["dur"]
            if beats and c.get("snap", True):
                end = nearest(beats, end)
        end_frame = round(end * fps)
        frames = end_frame - frame_pos
        if frames < 1:
            raise ValueError(f"clip {c['src']} resolves to {frames} frames; make it longer")
        speed = c.get("speed", 1.0)
        out.append({"src": c["src"], "in": c.get("in", 0.0), "out": round(c.get("in", 0.0) + frames / fps * speed, 3),
                    "start": round(frame_pos / fps, 4), "frames": frames, "speed": speed,
                    "transition": c.get("transition", "cut"),
                    **{k: c[k] for k in ("label", "alt", "audio", "gain_db") if k in c}})
        frame_pos = end_frame
        t = end_frame / fps
    titles = []
    for x in edit.get("titles", []):
        at = nearest(beats, x["at"]) if beats and x.get("snap", True) else x["at"]
        s = round(at * fps)
        n = min(round(x.get("dur", 2.5) * fps), frame_pos - s)
        if n < 1:
            raise ValueError(f"title {x['text']!r} starts at {at}s, past the end ({frame_pos / fps}s)")
        titles.append({"text": x["text"], "start": round(s / fps, 4), "start_frame": s, "frames": n,
                       "size": x.get("size", TITLE_SIZE)})
    return {"fps": fps, "total_frames": frame_pos, "total": round(frame_pos / fps, 4), "clips": out, "titles": titles}


def is_hdr(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                        "-of", "csv=p=0", src], capture_output=True, text=True)
    return r.stdout.strip() in ("smpte2084", "arib-std-b67")


def has_audio(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", src], capture_output=True, text=True)
    return bool(r.stdout.strip())


DUCK_RAMP = 0.8  # seconds, FilmCraft's ducking fade


def voice_clips(tl):
    """Timeline clips that keep their camera audio (speed 1 only; slow-mo audio is useless)."""
    out = []
    for c in tl["clips"]:
        if c.get("audio") and c["speed"] != 1:
            print(f"  note: audio dropped on slow-motion clip {Path(c['src']).name}")
        elif c.get("audio"):
            out.append(c)
    return out


def duck_regions(tl, ramp=DUCK_RAMP):
    """Timeline [start, end] where someone talks in a voice clip; gaps shorter than two ramps are bridged."""
    import analyze_footage
    segs = []
    for c in voice_clips(tl):
        dur = c["frames"] / tl["fps"]
        for s, e in analyze_footage.speech_segments(c["src"]):
            s, e = max(s, c["in"]), min(e, c["in"] + dur)
            if e > s:
                segs.append([c["start"] + s - c["in"], c["start"] + e - c["in"]])
    merged = []
    for s, e in sorted(segs):
        if merged and s - merged[-1][1] <= 2 * ramp:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [[round(s, 3), round(e, 3)] for s, e in merged]


def duck_filter(regions, duck_db=-12, ramp=DUCK_RAMP):
    """ffmpeg volume filter: duck_db inside each region, linear-in-dB ramps of `ramp` s outside its edges."""
    if not regions:
        return "anull"
    terms = [f"{duck_db}*clip(min((t-{s - ramp})/{ramp},({e + ramp}-t)/{ramp}),0,1)" for s, e in regions]
    expr = terms[0]
    for x in terms[1:]:
        expr = f"min({expr},{x})"
    return f"volume=eval=frame:volume='pow(10,({expr})/20)'"


def title_filter(titles, fps, tmp):
    """drawtext chain: big centered titles with a soft shadow, faded in and out like the FilmCraft keyframes."""
    def esc(p):  # ffmpeg filter path: forward slashes, escaped drive colon
        return Path(p).as_posix().replace(":", "\\:")
    out = []
    for i, x in enumerate(titles):
        txt = tmp / f"title{i}.txt"
        txt.write_text(x["text"], encoding="utf8")  # textfile: no quoting trouble with apostrophes or colons
        s, e = x["start_frame"] / fps, (x["start_frame"] + x["frames"]) / fps
        f = min(TITLE_FADE, (e - s) / 3)
        out.append(f"drawtext=fontfile='{esc(TITLE_FILE)}':textfile='{esc(txt)}':expansion=none:fontsize={x['size']}:fontcolor=white:"
                   f"shadowcolor=black@0.45:shadowx=4:shadowy=4:x=(w-text_w)/2:y=(h-text_h)/2:"
                   f"enable='between(t,{s},{e})':alpha='clip(min((t-{s})/{f},({e}-t)/{f}),0,1)'")
    return ",".join(out)


def render(edit, tl, dest, with_music=True):
    fps, w, h = tl["fps"], edit.get("width", 1920), edit.get("height", 1080)
    fade_out = edit.get("fade_out", 1.0)
    tmp = Path(tempfile.mkdtemp(prefix="montage-"))  # segments live outside OneDrive
    try:
        listing = []
        for i, c in enumerate(tl["clips"]):
            vf = [HDR_TO_709] if is_hdr(c["src"]) else []
            vf += [f"setpts=(PTS-STARTPTS)/{c['speed']}", f"fps={fps}",
                   f"scale={w}:{h}:force_original_aspect_ratio=increase", f"crop={w}:{h}", "setsar=1",
                   "tpad=stop_mode=clone:stop_duration=5"]  # pads if the source runs short, keeps cuts exact
            if edit.get("look"):
                vf.append(LOOKS.get(edit["look"], edit["look"]))
            if c["transition"] == "dip" or i == 0:
                vf.append(f"fade=t=in:st=0:d={min(0.3, c['frames'] / fps / 2)}")
            if i == len(tl["clips"]) - 1 and fade_out:
                d = min(fade_out, c["frames"] / fps)
                vf.append(f"fade=t=out:st={c['frames'] / fps - d}:d={d}")
            seg = tmp / f"{i:04d}.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(c["in"]), "-i", c["src"], "-vf", ",".join(vf),
                            "-frames:v", str(c["frames"]), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                            "-pix_fmt", "yuv420p", "-r", str(fps), str(seg)], check=True)
            listing.append(f"file '{seg.as_posix()}'")
            print(f"  seg {i + 1}/{len(tl['clips'])}")
        (tmp / "list.txt").write_text("\n".join(listing))
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt")]
        music = edit.get("music") if with_music else None
        voices = [c for c in voice_clips(tl) if has_audio(c["src"])]
        chains, mix = [], []
        if music:
            cmd += ["-ss", str(music.get("start", 0)), "-i", music["path"]]
            duck = duck_filter(duck_regions(tl), edit.get("duck_db", -12)) if voices else "anull"
            chains.append(f"[1:a]aresample=48000,{duck}[m]")
            mix.append("[m]")
        for c in voices:
            k, d = len(mix) + 1, c["frames"] / fps
            cmd += ["-ss", str(c["in"]), "-t", str(d), "-i", c["src"]]
            chains.append(f"[{k}:a]aresample=48000,volume={c.get('gain_db', 0)}dB,afade=t=in:d=0.03,"
                          f"afade=t=out:st={max(0, d - 0.03)}:d=0.03,adelay={round(c['start'] * 1000)}:all=1,aresample=48000:async=1:first_pts=0[v{k}]")  # async: the delay becomes real silence, not a timestamp gap
            mix.append(f"[v{k}]")
        if mix:
            fade = f"afade=t=out:st={max(0, tl['total'] - fade_out)}:d={fade_out}" if fade_out else "anull"
            # amix with a single input cuts the stream short, so only mix when there are several; apad: silence to the end, cut by -t
            mixer = f"amix=inputs={len(mix)}:normalize=0:duration=longest," if len(mix) > 1 else ""
            chains.append(f"{''.join(mix)}{mixer}{fade},apad[a]")
            cmd += ["-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
        if tl.get("titles"):
            cmd += ["-vf", title_filter(tl["titles"], tl["fps"], tmp), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p"]
        else:
            cmd += ["-c:v", "copy"]
        cmd += ["-t", str(tl["total"]), str(dest)]
        subprocess.run(cmd, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(name, plan_only=False, no_music=False):
    proj = ROOT / "projects" / name
    edit = json.loads((proj / "edit.json").read_text())
    beats_path = proj / "beats.json"
    beats_doc = json.loads(beats_path.read_text()) if edit.get("music") and beats_path.exists() else None
    tl = resolve(edit, beats_doc)
    (proj / "timeline.json").write_text(json.dumps(tl, indent=1))
    print(f"{len(tl['clips'])} clips, {tl['total']}s ({tl['total_frames']} frames) -> {proj / 'timeline.json'}")
    if not plan_only:
        dest = proj / ("preview-nomusic.mp4" if no_music else "preview.mp4")
        render(edit, tl, dest, with_music=not no_music)
        print(f"preview -> {dest}")
    return tl


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], "--plan-only" in sys.argv, "--no-music" in sys.argv)
