"""Analyze a song: tempo, beats, downbeats, energy curve, rough sections.

usage: analyze_music.py <audio_file | song_url> <project_name>
a URL is downloaded with yt-dlp to projects/<name>/music/ (gitignored; for private edits, check rights before posting)
writes projects/<name>/beats.json
"""
import json, sys
from pathlib import Path

import librosa
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SR = 22050
HOP = 128  # ~6 ms beat resolution


def download_audio(url, dest_dir):
    """Song link (YouTube etc.) -> mp3 in dest_dir via yt-dlp. Single video only, never the whole playlist."""
    import yt_dlp
    dest_dir.mkdir(parents=True, exist_ok=True)
    opts = {"format": "bestaudio/best", "noplaylist": True, "quiet": True, "outtmpl": str(dest_dir / "%(title)s.%(ext)s"),
            "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "0"}]}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return Path(ydl.prepare_filename(info)).with_suffix(".mp3"), source_info(info)


def source_info(info):
    """What the link says about who owns the song, for the copyright check shown with the settings confirmation.
    "Provided to YouTube by <label>", a (C)/(P) line or a Vevo link in the description means a label release.
    No such line proves nothing: most songs are copyrighted unless they say they are free to use."""
    desc = info.get("description") or ""
    marks = ("provided to youtube by", "licensed to youtube by", "(c)", "©", "(p)", "℗", "vevo.ly", "creative commons")
    provided = [l.strip() for l in desc.splitlines() if any(m in l.lower() for m in marks)][:4] or None
    return {k: v for k, v in {"url": info.get("webpage_url"), "title": info.get("title"), "artist": info.get("artist"),
                              "track": info.get("track"), "album": info.get("album"), "uploader": info.get("uploader"),
                              "license": info.get("license"), "rights_lines": provided,
                              "description": desc[:400]}.items() if v}


def main(audio, name):
    source = None
    if str(audio).startswith(("http://", "https://")):
        audio, source = download_audio(audio, ROOT / "projects" / name / "music")
        print(f"downloaded -> {audio}")
    result = analyze(audio)
    if source:
        result["source"] = source
        print("MUSIC RIGHTS (tell the user with the settings confirmation): "
              + json.dumps({k: v for k, v in source.items() if k != "description"}, ensure_ascii=False))
    out = ROOT / "projects" / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "beats.json").write_text(json.dumps(result, indent=1))
    print(f"{result['tempo']} BPM, {len(result['beats'])} beats, {len(result['sections'])} sections -> {out / 'beats.json'}")
    return result


def analyze(audio):
    """Beat/energy/section analysis of any audio (or video) file; returns the beats.json dict."""
    audio = Path(audio).resolve()
    y, sr = librosa.load(str(audio), sr=SR, mono=True)
    duration = len(y) / sr
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    tempo, track = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=HOP)
    # the tracker's beat period is quantized to whole frames, so beats drift over a song;
    # pull each beat onto the strongest onset within +-60 ms, then take tempo from the real spacing
    win = int(0.06 * sr / HOP)
    track = np.array([lo + int(np.argmax(onset[lo:f + win + 1])) for f in track for lo in [max(0, f - win)]], dtype=int)
    beats = librosa.frames_to_time(track, sr=sr, hop_length=HOP)
    if len(beats) > 4:
        tempo = 60 / float(np.median(np.diff(beats)))
    beat_frames = librosa.time_to_frames(beats, sr=sr)  # default hop, for the feature matrices below

    # shortcut: assumes 4/4; downbeat = the beat phase with the strongest onsets. Upgrade to madmom if 3/4 songs matter.
    strength = onset[track] if len(track) else np.array([])
    phase = int(np.argmax([strength[p::4].mean() if len(strength[p::4]) else 0 for p in range(4)])) if len(strength) else 0
    downbeats = beats[phase::4]

    # energy per second, normalized 0..1
    rms = librosa.feature.rms(y=y)[0]
    rms_t = librosa.frames_to_time(np.arange(len(rms)), sr=sr)
    secs = np.arange(int(np.ceil(duration)))
    energy = np.array([rms[(rms_t >= s) & (rms_t < s + 1)].mean() if np.any((rms_t >= s) & (rms_t < s + 1)) else 0 for s in secs])
    energy = energy / energy.max() if energy.max() > 0 else energy

    # sections: cluster beat-synced timbre+harmony features
    sections = []
    if len(beat_frames) >= 16:
        feat = np.vstack([librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13), librosa.feature.chroma_cqt(y=y, sr=sr)])
        sync = librosa.util.sync(feat, beat_frames)
        k = int(np.clip(duration // 20, 3, 8))
        bounds_b = librosa.segment.agglomerative(sync, k)
        bound_t = [0.0] + [float(beats[b]) for b in bounds_b if 0 < b < len(beats)] + [duration]
        bound_t = sorted(set(round(t, 3) for t in bound_t))
        for s, e in zip(bound_t, bound_t[1:]):
            seg = energy[int(s):max(int(s) + 1, int(e))]
            sections.append({"start": s, "end": e, "energy": round(float(seg.mean()), 3)})

    result = {
        "audio": str(audio),
        "duration": round(duration, 3),
        "tempo": round(float(np.atleast_1d(tempo)[0]), 2),
        "beats": [round(float(b), 3) for b in beats],
        "downbeats": [round(float(b), 3) for b in downbeats],
        "energy_per_second": [round(float(e), 3) for e in energy],
        "sections": sections,
    }
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
