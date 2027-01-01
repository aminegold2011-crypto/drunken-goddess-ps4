#!/usr/bin/env python3
"""Apply the agent-45 tam24 wave-3 candidate addendum (overlay_revision 6) to a
wave-3 candidate tree and validate every manifest entry.

Usage:
  python apply_addendum.py --candidate <dir containing taming-overrides/>
Options:
  --check-only   validate only (do not copy)
The addendum replaces/updates exactly 4 files inside taming-overrides/:
  Assets/Scripts/Assembly-CSharp/M1Massage.cs          (ctor 0x66758 field-init fix)
  Assets/Scripts/Assembly-CSharp/OptionButtons.cs      (agent-53 helper-only override)
  Assets/Scripts/Assembly-CSharp/RageReaction.cs       (agent-42 helper-only override)
  Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs (agent-55 helper-only override)
and replaces taming-overrides/manifest.json with the rev 6 manifest.
"""
import argparse, hashlib, json, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "taming-overrides"
CHANGED = [
    "taming-overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs",
    "taming-overrides/Assets/Scripts/Assembly-CSharp/OptionButtons.cs",
    "taming-overrides/Assets/Scripts/Assembly-CSharp/RageReaction.cs",
    "taming-overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs",
    "taming-overrides/manifest.json",
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    cand = Path(a.candidate).resolve()
    if not (cand / "taming-overrides").is_dir():
        raise SystemExit("not a wave3 candidate dir (missing taming-overrides/): %s" % cand)
    if not a.check_only:
        for rel in CHANGED:
            src = HERE / rel
            dst = cand / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        print("applied %d files from addendum -> %s" % (len(CHANGED), cand))
    man = json.loads((cand / "taming-overrides/manifest.json").read_text(encoding="utf-8"))
    bad, missing = [], []
    for f in man["files"]:
        p = cand / "taming-overrides" / f["path"]
        if not p.exists():
            missing.append(f["path"]); continue
        b = p.read_bytes()
        if len(b) != f["bytes"] or sha(b) != f["sha256"]:
            bad.append({"path": f["path"], "bytes_on_disk": len(b), "bytes_manifest": f["bytes"],
                        "sha_on_disk": sha(b), "sha_manifest": f["sha256"]})
    res = {"overlay_revision": man.get("overlay_revision"), "wave3_overrides_count": man.get("wave3", {}).get("overrides_count"),
           "manifest_entries": len(man["files"]), "missing": missing, "mismatches": bad,
           "PASS": man.get("overlay_revision") == 6 and not missing and not bad}
    print(json.dumps(res, indent=1))
    return 0 if res["PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())
