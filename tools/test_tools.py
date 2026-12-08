"""Self-check for the toolkit on generated media. usage: .venv/Scripts/python.exe tools/test_tools.py
Writes only to projects/_selftest/ (gitignored) and a temp folder.
"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
import analyze_footage, analyze_music, analyze_reference, preview, review, to_filmcraft  # noqa: E402

NAME = "_selftest"
PROJ = preview.ROOT / "projects" / NAME


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def frames_in(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                          "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return int(out.strip())


def main():
    shutil.rmtree(PROJ, ignore_errors=True)
    tmp = Path(tempfile.mkdtemp(prefix="selftest-"))
    try:
        # footage: 3 hard scene changes, plus a vertical 30fps clip, plus a junk file
        foot = tmp / "footage"; foot.mkdir()
        ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=4",
           "-f", "lavfi", "-i", "color=c=red:size=1280x720:rate=24:duration=3",
           "-f", "lavfi", "-i", "mandelbrot=size=1280x720:rate=24", "-filter_complex",
           "[2]trim=duration=3,setpts=PTS-STARTPTS[m];[0][1][m]concat=n=3:v=1", "-pix_fmt", "yuv420p", str(foot / "scenes.mp4"))
        ff("-f", "lavfi", "-i", "testsrc=size=720x1280:rate=30:duration=3", "-pix_fmt", "yuv420p", str(foot / "vertical.mov"))
        (foot / "notes.txt").write_text("not a video")
        # vlog: a talking clip, 1 s of silence then Windows text-to-speech
        wav = tmp / "speech.wav"
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
                        f"$s.SetOutputToWaveFile('{wav}'); $s.Speak('Hello everyone, welcome to the beach. "
                        "Today we are hiking up to the viewpoint.'); $s.Dispose()"], check=True)
        ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=7", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
           "-i", str(wav), "-filter_complex", "[2]adelay=1000:all=1,aresample=48000[s];[1][s]amix=inputs=2:duration=first:normalize=0[a]",
           "-map", "0:v", "-map", "[a]", "-t", "7", "-pix_fmt", "yuv420p", "-c:a", "aac", str(foot / "talk.mp4"))

        # shake: same scene, steady vs randomly jittered crop
        ff("-f", "lavfi", "-i", "mandelbrot=size=960x540:rate=25", "-t", "4", "-vf", "crop=800:450:80:45",
           "-pix_fmt", "yuv420p", str(tmp / "steady.mp4"))
        ff("-f", "lavfi", "-i", "mandelbrot=size=960x540:rate=25", "-t", "4",
           "-vf", "crop=800:450:80+40*sin(n*1.7):45+30*cos(n*2.3)", "-pix_fmt", "yuv420p", str(tmp / "shaky.mp4"))
        s_steady = analyze_footage.steadiest(tmp / "steady.mp4", 2)[1]
        s_shaky = analyze_footage.steadiest(tmp / "shaky.mp4", 2)[1]
        assert s_shaky > 3 * s_steady + 1, ("shake score", s_steady, s_shaky)

        a = analyze_footage.main(foot, NAME)
        clips = {c["name"]: c for c in a["clips"]}
        assert set(clips) == {"scenes.mp4", "vertical.mov", "talk.mp4"}, clips.keys()
        talk = clips["talk.mp4"]["speech"]
        assert talk and 0.5 <= talk[0][0] <= 1.3 and talk[-1][1] > 5, talk  # speech starts at 1.0 s
        assert clips["scenes.mp4"]["speech"] == [] and clips["talk.mp4"]["speech_ratio"] > 0.5
        assert len(clips["scenes.mp4"]["shots"]) >= 3, clips["scenes.mp4"]["shots"]
        assert clips["vertical.mov"]["height"] > clips["vertical.mov"]["width"]
        assert Path(clips["scenes.mp4"]["sheet"]).exists()
        fmts = {g["format"]: g["clips"] for g in a["summary"]["groups"]}
        assert any("1280x720" in f and "24.0 fps" in f for f in fmts) and any("vertical" in f for f in fmts), fmts
        assert any("mixed frame rates" in n for n in a["summary"]["notes"]), a["summary"]

        # music: click track at 120 BPM, accent every 4th beat (downbeat), first beat at 0.5 s
        sr, bpm, dur = 22050, 120, 20
        y = np.zeros(sr * dur, dtype=np.float32)
        truth = np.arange(0.5, dur - 0.5, 60 / bpm)
        for k, t in enumerate(truth):
            n = int(t * sr); amp = 1.0 if k % 4 == 0 else 0.4
            y[n:n + 400] += amp * np.sin(2 * np.pi * 1000 * np.arange(400) / sr) * np.exp(-np.arange(400) / 80)
        song = tmp / "click.wav"; sf.write(song, y, sr)

        src = analyze_music.source_info({"title": "Song", "description": "Provided to YouTube by Label\n\nSong · Artist\n℗ 2020 Label\nhttps://x"})
        assert src["rights_lines"] == ["Provided to YouTube by Label", "℗ 2020 Label"], src
        assert "rights_lines" not in analyze_music.source_info({"title": "Free beat", "description": "no rights info"})

        m = analyze_music.main(song, NAME)
        assert abs(m["tempo"] - bpm) < 2, m["tempo"]
        errs = [min(abs(b - t) for t in truth) for b in m["beats"]]
        assert np.median(errs) < 0.05, f"median beat error {np.median(errs):.3f}s"
        assert abs(min(abs(m["downbeats"][0] - t) for t in truth[::4])) < 0.05, ("downbeat phase", m["downbeats"][:3])

        # edit: beats-based, dur-based (snapped), slow-mo vertical clip with dip, and a source that runs short
        edit = {"fps": 24, "music": {"path": str(song), "start": 0.5}, "fade_out": 1.0, "clips": [
            {"src": str(foot / "scenes.mp4"), "in": 0.5, "beats": 2},
            {"src": str(foot / "scenes.mp4"), "in": 4.2, "dur": 0.9},
            {"src": str(foot / "vertical.mov"), "in": 0.0, "beats": 4, "speed": 0.5, "transition": "dip"},
            {"src": str(foot / "scenes.mp4"), "in": 9.5, "beats": 4},  # only 0.5 s of source left: must pad
            {"src": str(foot / "talk.mp4"), "in": 1.0, "beats": 4, "audio": True},  # vlog: keeps its voice
        ], "titles": [{"text": "TEST", "at": 1.1, "dur": 1.0}]}  # snaps to the beat at 1.0 s, over the solid red shot
        (PROJ / "edit.json").write_text(json.dumps(edit))

        # ducking envelope on a steady tone: -12 dB inside the region, untouched well outside it
        ff("-f", "lavfi", "-i", "sine=f=440:d=8", "-af", preview.duck_filter([[3, 5]], -12), str(tmp / "duck.wav"))
        y, sr = sf.read(tmp / "duck.wav")
        rms = lambda a, b: float(np.sqrt(np.mean(y[int(a * sr):int(b * sr)] ** 2)))  # noqa: E731
        assert abs(rms(3.2, 4.8) / rms(0.5, 1.5) - 10 ** (-12 / 20)) < 0.01 and abs(rms(6.5, 7.5) / rms(0.5, 1.5) - 1) < 0.01

        tl = preview.main(NAME)
        regions = preview.duck_regions(tl)  # talk clip sits at 6.0-8.0 and talks the whole time
        assert len(regions) == 1 and abs(regions[0][0] - 6.0) < 0.05 and abs(regions[0][1] - 8.0) < 0.05, regions
        starts = [c["start"] for c in tl["clips"]] + [tl["total"]]
        beat_grid = [b - 0.5 for b in m["beats"] if b >= 0.5]
        for s in starts:  # every cut lands on a beat (within one frame)
            assert min(abs(s - b) for b in beat_grid) <= 1 / 24 + 1e-6, (s, beat_grid[:12])
        assert abs(tl["total"] - 8.0) < 0.1, tl["total"]  # 2 + 2 (0.9 s snapped) + 4 + 4 + 4 beats at 0.5 s
        out = PROJ / "preview.mp4"
        assert frames_in(out) == tl["total_frames"], (frames_in(out), tl["total_frames"])
        assert [(x["start_frame"], x["frames"]) for x in tl["titles"]] == [(24, 24)], tl["titles"]

        def white(t):  # share of near-white pixels in the frame's centre (the red shot has none)
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1",
                                  "-vf", "crop=800:300", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                 capture_output=True, check=True).stdout
            return float((np.frombuffer(raw, np.uint8).reshape(-1, 3).min(axis=1) > 200).mean())
        assert white(1.5) > 0.05 and white(1.02) < white(1.5) / 2, (white(1.5), white(1.02))  # title, faded in
        mixed = tmp / "mixed.wav"
        ff("-i", str(out), "-vn", "-ac", "1", str(mixed))
        y, sr = sf.read(mixed)
        assert np.sqrt(np.mean(y[int(6.2 * sr):int(6.9 * sr)] ** 2)) > 0.01, "voice missing from the preview mix"
        # Instagram/TikTok version: same cut, voices only, silent (not missing) where the music was
        preview.main(NAME, no_music=True)
        ff("-i", str(PROJ / "preview-nomusic.mp4"), "-vn", "-ac", "1", str(mixed))
        y, sr = sf.read(mixed)
        assert abs(len(y) / sr - tl["total"]) < 0.1, len(y) / sr
        assert np.abs(y[: int(5.5 * sr)]).max() < 1e-3 and np.sqrt(np.mean(y[int(6.2 * sr):int(6.9 * sr)] ** 2)) > 0.01

        # reference analysis on our own beat-synced preview: cuts are known and all sit on beats
        st = analyze_reference.main(out, NAME)
        assert st["shots"] >= 3, st["shots"]
        assert st["music"] and st["music"]["cuts_on_beat"] >= 0.66, st["music"]
        assert abs(st["music"]["tempo"] - bpm) < 3, st["music"]["tempo"]
        assert (PROJ / "reference" / "shots.jpg").exists()

        # FilmCraft project: same cuts as the timeline (skipped if FilmCraft isn't installed)
        if Path(to_filmcraft.FILMCRAFT_CLI).exists():
            fcproj = to_filmcraft.main(NAME)
            seq = to_filmcraft.inspect_project(fcproj)
            v1, pos = seq["video"][0]["items"], 0
            assert len(v1) == len(tl["clips"]) and len(seq["audio"][0]["items"]) == 1
            for c, x in zip(tl["clips"], v1):
                assert (x["startFrame"], x["durationFrames"]) == (pos, c["frames"]), (x["startFrame"], pos, x["durationFrames"], c["frames"])
                pos += c["frames"]
            a2 = seq["audio"][1]["items"]  # the talk clip's own audio, with the music ducked under it
            assert [(x["name"], x["startFrame"]) for x in a2] == [("talk.mp4", v1[-1]["startFrame"])], a2
            level = next(e for e in seq["audio"][0]["items"][0]["effects"] if e["effect"] == "volume")["params"]["level"]
            assert level["keyframes"] >= 2, level
            v4 = seq["video"][3]["items"]  # title card above the grade
            assert [(x["name"], x["startFrame"], x["durationFrames"]) for x in v4] == [("TEST", 24, 24)], v4
            r = review.main(NAME)  # fresh build: nothing labelled, no user edits
            assert r["labels"] == [] and r["user_edits"] == [], r
            Path(r["backup"]).unlink()
            # user labels slot 2 Rose and saves -> review reports exactly that
            fc = to_filmcraft.FilmCraft("--project", str(fcproj))
            fc.run("edit.label.rose", {"clips": [seq["video"][0]["items"][2]["clip"]]})
            fc.run("file.save", {})
            fc.close()
            r = review.main(NAME)
            assert [(l["slot"], l["label"]) for l in r["labels"]] == [(2, "Rose")] and r["user_edits"] == [], r
            Path(r["backup"]).unlink()
        else:
            print("skip FilmCraft check: not installed")
        print("SELFTEST OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
