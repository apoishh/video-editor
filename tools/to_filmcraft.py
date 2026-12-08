"""Build an editable FilmCraft project from timeline.json (made by preview.py) over FilmCraft's MCP server.

usage: to_filmcraft.py <project_name> [--frames t1,t2,...] [--reopen]
--reopen closes the FilmCraft window first (refuses if it has unsaved changes) and reopens it on the new build.
reads  projects/<name>/edit.json + timeline.json
writes projects/<name>/<name>.fcproj   (open it in FilmCraft to tweak and export)
       projects/<name>/fc_frame_<t>.png for each --frames time (FilmCraft's own render, to compare with the preview)

Layout: V1 = footage, V2 = one adjustment layer with the grade, V3 = "alt" alternatives, A1 = music,
A2 = camera audio of "audio": true clips (vlog), typed Dialogue; the music is auto-ducked under it.
V4 = title cards ("titles"): editable text layers with opacity fades, above the grade.
"""
import base64, json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from preview import TITLE_FADE, TITLE_FONT, TITLE_STYLE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FILMCRAFT_CLI = r"C:\Program Files\FilmCraft\filmcraft-cli.exe"
TPS = 254016000000  # FilmCraft ticks per second
# edit.json "look" -> FilmCraft Lumetri preset (+ extra Lumetri params)
LOOKS = {"golden": ("Golden Dusk", {"vignette_on": True, "vignette_amount": -1.0}),
         "vivid": ("Boost Vibrance", {"contrast": 20.0, "saturation": 112.0, "highlights": -15.0})}


class FilmCraft:
    """Minimal MCP stdio client for filmcraft-cli (one headless session)."""

    def __init__(self, *cli_args):
        self.p = subprocess.Popen([FILMCRAFT_CLI, "mcp", *cli_args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, encoding="utf8")
        self.n = 0
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "video-editor", "version": "1"}})
        self._rpc("notifications/initialized", notify=True)

    def _rpc(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
        if not notify:
            self.n += 1
            msg["id"] = self.n
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        while not notify:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("filmcraft-cli exited")
            r = json.loads(line)
            if r.get("id") == self.n:
                if "error" in r:
                    raise RuntimeError(f"{method}: {r['error']}")
                return r["result"]

    def tool(self, name, args=None):
        r = self._rpc("tools/call", {"name": name, "arguments": args or {}})
        if r.get("isError"):
            raise RuntimeError(f"{name} {json.dumps(args)[:300]}: {r['content'][0].get('text')}")
        return r["content"]

    def run(self, cmd, params=None):
        text = self.tool("command_run", {"id": cmd, "params": params or {}})[0].get("text", "")
        try:
            return json.loads(text)
        except ValueError:
            return text

    def close(self):
        self.p.stdin.close()
        self.p.wait(30)


def inspect_project(fcproj):
    """The saved project's active sequence as JSON (tracks, clips, labels, effects)."""
    fc = FilmCraft("--project", str(fcproj))
    try:
        return json.loads(fc.tool("sequence_inspect")[0]["text"])
    finally:
        fc.close()


def close_app():
    """Close the FilmCraft window like the user would. Returns False if it stays open (unsaved changes)."""
    ps = ("$p = Get-Process filmcraft -ErrorAction SilentlyContinue; if (-not $p) { 'none' } "
          "else { [void]$p.CloseMainWindow(); if ($p.WaitForExit(8000)) { 'closed' } else { 'open' } }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
    return out != "open"


def open_app(fcproj):
    subprocess.Popen([str(Path(FILMCRAFT_CLI).with_name("filmcraft.exe")), str(fcproj)])


def main(name, frame_times=()):
    proj = ROOT / "projects" / name
    edit = json.loads((proj / "edit.json").read_text())
    tl = json.loads((proj / "timeline.json").read_text())
    fps = tl["fps"]
    tpf = TPS // fps if TPS % fps == 0 else TPS / fps
    music = edit.get("music")

    fc = FilmCraft()
    try:
        srcs = list(dict.fromkeys([c["src"] for c in tl["clips"]] + [c["alt"]["src"] for c in tl["clips"] if "alt" in c]))
        paths = srcs + ([music["path"]] if music else [])
        imp = json.loads(fc.tool("media_import", {"paths": [str(Path(p)) for p in paths]})[0]["text"])
        if imp["errors"] or len(imp["items"]) != len(paths):
            raise RuntimeError(f"import failed: {imp}")
        item = dict(zip(paths, imp["items"]))

        fc.run("file.newSequence", {"name": name, "width": edit.get("width", 1920),
                                    "height": edit.get("height", 1080), "fps": fps})
        clips, alts, voices, frame = [], [], [], 0
        for c in tl["clips"]:
            if c["speed"] != 1:
                print(f"  note: speed {c['speed']} not applied in FilmCraft yet ({Path(c['src']).name})")
            voice = bool(c.get("audio")) and c["speed"] == 1  # vlog: camera audio kept on A2
            r = fc.run("timeline.place", {"item": item[c["src"]], "track": "V1", "time": int(frame * tpf),
                                          "sourceIn": int(round(c["in"] * TPS)), "duration": int(c["frames"] * tpf),
                                          "audio": voice, **({"audioTrack": "A2"} if voice else {})})
            clips.append(r["clips"][0])
            voices += r["clips"][1:]
            if c.get("label"):
                fc.run(f"edit.label.{c['label']}", {"clips": [r["clips"][0]]})
            if "alt" in c:  # alternative on V3, same slot; the user deletes/disables it to fall back
                a = fc.run("timeline.place", {"item": item[c["alt"]["src"]], "track": "V3", "time": int(frame * tpf),
                                              "sourceIn": int(round(c["alt"].get("in", 0) * TPS)),
                                              "duration": int(c["frames"] * tpf), "audio": False})
                alts.append(a["clips"][0])
                fc.run(f"edit.label.{c.get('label') or 'yellow'}", {"clips": [a["clips"][0]]})
            if c["transition"] == "dip":
                fc.run("sequence.applyVideoTransition", {"clip": r["clips"][0], "effect": "dip_to_black",
                                                         "frames": 8, "edge": "in", "align": "start"})
            frame += c["frames"]
        assert frame == tl["total_frames"], (frame, tl["total_frames"])
        fc.run("clip.fillFrame", {"clips": clips + alts})  # 4K in a 1080p sequence lands at 100% (2x zoom); match preview's cover-crop

        fade = int(edit.get("fade_out", 1.0) * fps)
        fc.run("sequence.applyVideoTransition", {"clip": clips[0], "effect": "dip_to_black", "frames": 8,
                                                 "edge": "in", "align": "start"})
        if fade:
            fc.run("sequence.applyVideoTransition", {"clip": clips[-1], "effect": "dip_to_black",
                                                     "frames": min(fade, tl["clips"][-1]["frames"]),
                                                     "edge": "out", "align": "end"})
        if music:
            r = fc.run("timeline.place", {"item": item[music["path"]], "track": "A1", "time": 0,
                                          "sourceIn": int(round(music.get("start", 0) * TPS)),
                                          "duration": int(frame * tpf), "video": False})
            if fade:
                fc.run("sequence.applyAudioTransition", {"clip": r["clips"][0], "effect": "constant_power",
                                                         "frames": fade, "edge": "out", "align": "end"})
            if voices:  # FilmCraft's auto-ducking: music volume keyframes wherever the dialogue clips talk
                fc.run("essentialSound.setType", {"clips": voices, "type": "dialogue"})
                fc.run("essentialSound.setType", {"clips": [r["clips"][0]], "type": "music"})
                fc.run("essentialSound.set", {"clips": [r["clips"][0]], "key": "ducking.reduceDb",
                                              "value": edit.get("duck_db", -12)})
                fc.run("essentialSound.generateDucking", {"clips": [r["clips"][0]]})
        for c, v in zip([c for c in tl["clips"] if c.get("audio") and c["speed"] == 1], voices):
            if c.get("gain_db"):
                fc.run("clip.audioGain", {"clips": [v], "mode": "set", "db": c["gain_db"]})

        look = edit.get("look")
        if look in LOOKS:
            preset, extra = LOOKS[look]
            adj = fc.run("file.newAdjustmentLayer", {"seconds": frame / fps})
            adj_item = adj["item"] if isinstance(adj, dict) else adj
            r = fc.run("timeline.place", {"item": adj_item, "track": "V2", "time": 0, "duration": int(frame * tpf)})
            # V3 alternatives sit above the adjustment layer, so they get their own copy of the grade
            for target in [r["clips"][0]] + alts:
                fc.run("lumetri.applyPreset", {"name": preset, "clips": [target]})
                for k, v in extra.items():
                    fc.run("effects.setParam", {"clip": target, "effect": "lumetri", "param": k, "value": v})
        elif look:
            print(f"  note: look '{look}' has no FilmCraft preset mapping; grade it in FilmCraft")

        if tl.get("titles"):  # V4, above the grade and the alternatives, so titles stay pure white
            have = len(json.loads(fc.tool("sequence_inspect")[0]["text"])["video"])
            if have < 4:
                fc.run("sequence.addTracks", {"video": 4 - have})
            for x in tl["titles"]:
                g = fc.run("graphics.newText", {"text": x["text"], "size": x["size"], "font": TITLE_FONT,
                                                "fontStyle": TITLE_STYLE, "seconds": x["frames"] / fps,
                                                "track": 3, "time": int(x["start_frame"] * tpf)})["clip"]
                fc.run("graphics.set", {"clip": g, "layer": 0, "props": {"align": "center", "fill_color": "#ffffff",
                                                                          "shadow": True}})
                for a in ("hcenter", "vcenter"):
                    fc.run("graphics.align", {"clip": g, "layers": [0], "align": a})
                s, e = x["start_frame"], x["start_frame"] + x["frames"] - 1
                f = min(round(TITLE_FADE * fps), x["frames"] // 3)
                for fr, op in ((s, 0), (s + f, 100), (e - f, 100), (e, 0)):
                    fc.run("graphics.set", {"clip": g, "layer": 0, "props": {"opacity": op},
                                            "time": int(fr * tpf), "keyframe": True})

        for t in frame_times:
            for part in fc.tool("render_preview", {"seconds": t}):
                if part["type"] == "image":
                    (proj / f"fc_frame_{t}.png").write_bytes(base64.b64decode(part["data"]))

        dest = proj / f"{name}.fcproj"
        fc.run("file.saveAs", {"path": str(dest)})
        # snapshot of what we built, so review.py can tell the user's edits apart from ours
        (proj / "built_seq.json").write_text(fc.tool("sequence_inspect")[0]["text"])
        print(f"{len(clips)} clips, {frame} frames -> {dest}")
        return dest
    finally:
        fc.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    times = []
    if "--frames" in sys.argv:
        times = [float(x) for x in sys.argv[sys.argv.index("--frames") + 1].split(",")]
    reopen = "--reopen" in sys.argv
    if reopen and not close_app():
        sys.exit("FilmCraft has unsaved changes: ask the user to save or discard them, then run again.")
    out = main(sys.argv[1], times)
    if reopen:
        open_app(out)
