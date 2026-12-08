"""Read the user's review of a FilmCraft build: labels, and any edits they made themselves.

usage: review.py <project_name>
- backs up projects/<name>/<name>.fcproj to <name>.backup-<time>.fcproj
- lists every label the user set (Rose = replace, Yellow = maybe, ...): any label that differs from built_seq.json
- reports the user's own edits vs. built_seq.json (cut timing, grade, V3 alternatives removed, V4 titles)
- warns if FilmCraft holds newer unsaved changes (its recovery snapshot is newer than the saved file)
Labels I set myself (Green, the Iris default, Lavender/Caribbean on the grade layer and music) are not listed.
"""
import json, os, shutil, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from to_filmcraft import ROOT, TPS, inspect_project  # noqa: E402

MINE = {"Iris", "Green"}
RECOVERY = Path(os.environ.get("APPDATA", "")) / "FilmCraft" / "Recovery"


def lumetri(track_items):
    for x in track_items:
        for e in x["effects"]:
            if e["effect"] == "lumetri":
                return e["params"]
    return None


def main(name):
    proj = ROOT / "projects" / name
    fcproj = proj / f"{name}.fcproj"
    saved_at = fcproj.stat().st_mtime
    newer = [p for p in RECOVERY.rglob("snapshot.fcproj") if p.stat().st_mtime > saved_at + 5] if RECOVERY.exists() else []
    if newer:
        print("WARNING: FilmCraft has newer UNSAVED changes. Ask the user to save (Ctrl+S) before acting on this.")

    backup = proj / f"{name}.backup-{time.strftime('%H%M%S')}.fcproj"
    shutil.copy2(fcproj, backup)
    seq = inspect_project(fcproj)
    built = json.loads((proj / "built_seq.json").read_text()) if (proj / "built_seq.json").exists() else None

    report = {"backup": str(backup), "unsaved_changes": bool(newer), "labels": [], "user_edits": []}
    # a label counts as the user's if it differs from what we built (FilmCraft's default color varies by media type)
    built_labels = {x["clip"]: x["label"] for t in built["video"] for x in t["items"]} if built else {}
    for ti, track in enumerate(seq["video"]):
        for slot, x in enumerate(track["items"]):
            mine = built_labels.get(x["clip"]) == x["label"] if built else x["label"] in MINE
            if ti != 1 and not mine:
                report["labels"].append({"track": f"V{ti + 1}", "slot": slot, "label": x["label"], "clip": x["name"],
                                         "in": round(x["sourceIn"] / TPS, 2), "startFrame": x["startFrame"],
                                         "frames": x["durationFrames"]})
    if built:
        def cuts(s):
            return [(x["name"], x["startFrame"], x["durationFrames"], round(x["sourceIn"] / TPS, 2), x["enabled"])
                    for x in s["video"][0]["items"]]
        if cuts(seq) != cuts(built):
            report["user_edits"].append("V1 cuts changed (trims/moves/new clips): rebuilding would undo them")
        if lumetri(seq["video"][1]["items"]) != lumetri(built["video"][1]["items"]):
            report["user_edits"].append("grade (V2 Lumetri) changed: rebuilding would undo it")
        b3 = {x["name"] for x in built["video"][2]["items"]} if len(built["video"]) > 2 else set()
        s3 = {x["name"] for x in seq["video"][2]["items"]} if len(seq["video"]) > 2 else set()
        if b3 - s3:
            report["user_edits"].append(f"V3 alternatives removed by the user (keep the original): {sorted(b3 - s3)}")

        def titles(s):  # text, timing and styling of the V4 title cards
            return [(x["name"], x["startFrame"], x["durationFrames"], json.dumps(x["effects"], sort_keys=True))
                    for x in (s["video"][3]["items"] if len(s["video"]) > 3 else [])]
        if titles(seq) != titles(built):
            report["user_edits"].append("V4 titles changed (text/timing/style): rebuilding would undo them")
    else:
        report["user_edits"].append("no built_seq.json: cannot tell user edits apart; compare by eye")

    print(json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
