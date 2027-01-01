#!/usr/bin/env python3
"""Install or verify the tam12 MDRG candidate files in an MDRG checkout.

Usage:
  python install_candidate.py --mdrg <MDRG-checkout> [--check-only] [--json-out FILE]

The candidate payload lives next to this script under ``candidate/`` and
contains exactly the three paths to land on an MDRG candidate branch:

  .github/workflows/taming-ios.yml          (hardened taming-ios workflow, overlay_revision 3)
  scripts/taming/apply_taming_overlay.py    (deletions.json-aware applier)
  taming-overrides/**                       (wave-1+wave-2 text overlay + root docs)

``--check-only`` verifies that every candidate file is already present with the
same SHA-256 and flags extra files under ``taming-overrides/``.  Without it the
files are copied, re-hashed, and the check runs again.  No binaries, game assets
or secrets are copied: the same forbidden-extension / NUL-byte guard as the
overlay applier is applied to the candidate payload before any write.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# tools/ lives under taming/tam12/ in the DG repo; candidate/ is its sibling.
# Also accept a candidate/ placed directly next to this script (tam07 layout).
_cands = [os.path.join(HERE, "candidate"), os.path.join(os.path.dirname(HERE), "candidate")]
CANDIDATE = next((p for p in _cands if os.path.isdir(p)), _cands[1])
TARGETS = (
    ".github/workflows/taming-ios.yml",
    "scripts/taming/apply_taming_overlay.py",
)
OVERLAY_DIR = "taming-overrides"
FORBIDDEN_EXTENSIONS = {
    ".dll", ".exe", ".so", ".dylib", ".a", ".lib", ".pdb", ".zip", ".ipa",
    ".7z", ".gz", ".tar", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tga",
    ".psd", ".exr", ".mp3", ".wav", ".ogg", ".wem", ".bnk", ".mp4", ".mov",
    ".webm", ".ttf", ".otf", ".woff", ".woff2", ".fbx", ".obj", ".blend",
    ".pak", ".ucas", ".utoc", ".aseprite",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_candidate():
    if not os.path.isdir(CANDIDATE):
        raise SystemExit("candidate directory not found: " + CANDIDATE)
    records = []
    for rel in TARGETS:
        src = os.path.join(CANDIDATE, *rel.split("/"))
        if not os.path.isfile(src):
            raise SystemExit("missing candidate file: " + rel)
        records.append(rel)
    overlay = os.path.join(CANDIDATE, OVERLAY_DIR)
    if not os.path.isdir(overlay):
        raise SystemExit("missing candidate overlay: " + OVERLAY_DIR)
    for root, dirs, files in os.walk(overlay):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(root, name)
            rel = os.path.relpath(full, CANDIDATE).replace(os.sep, "/")
            records.append(rel)
    records.sort()
    manifest = []
    for rel in records:
        src = os.path.join(CANDIDATE, *rel.split("/"))
        lower = src.lower()
        if any(lower.endswith(ext) for ext in FORBIDDEN_EXTENSIONS):
            raise SystemExit("forbidden binary/asset extension in candidate: " + rel)
        with open(src, "rb") as handle:
            data = handle.read()
        if b"\x00" in data[:8192]:
            raise SystemExit("NUL bytes in candidate file: " + rel)
        manifest.append({"path": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return manifest


def check(mdrg, manifest):
    missing, mismatch, extra = [], [], []
    for rec in manifest:
        dst = os.path.join(mdrg, *rec["path"].split("/"))
        if not os.path.isfile(dst):
            missing.append(rec["path"])
            continue
        if sha256_file(dst) != rec["sha256"]:
            mismatch.append(rec["path"])
    overlay_dir = os.path.join(mdrg, OVERLAY_DIR)
    expected = {rec["path"] for rec in manifest}
    if os.path.isdir(overlay_dir):
        for root, dirs, files in os.walk(overlay_dir):
            dirs.sort()
            for name in sorted(files):
                rel = os.path.relpath(os.path.join(root, name), mdrg).replace(os.sep, "/")
                if rel not in expected:
                    extra.append(rel)
    return {"missing": missing, "mismatch": mismatch, "extra": extra}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mdrg", required=True, help="MDRG checkout directory")
    ap.add_argument("--check-only", action="store_true", help="verify without writing")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    mdrg = os.path.abspath(args.mdrg)
    if not os.path.isdir(os.path.join(mdrg, ".git")):
        raise SystemExit("not a git checkout: " + mdrg)
    manifest = collect_candidate()
    copied = 0
    if not args.check_only:
        for rec in manifest:
            src = os.path.join(CANDIDATE, *rec["path"].split("/"))
            dst = os.path.join(mdrg, *rec["path"].split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            copied += 1
    result = check(mdrg, manifest)
    ok = not (result["missing"] or result["mismatch"] or result["extra"])
    doc = {
        "schema": "tam12-install-candidate/1",
        "mdrg": mdrg,
        "check_only": bool(args.check_only),
        "copied": copied,
        "candidate_files": len(manifest),
        "candidate_bytes": sum(r["bytes"] for r in manifest),
        "ok": ok,
        "missing_count": len(result["missing"]),
        "mismatch_count": len(result["mismatch"]),
        "extra_count": len(result["extra"]),
        "missing": result["missing"][:50],
        "mismatch": result["mismatch"][:50],
        "extra": result["extra"][:50],
    }
    text = json.dumps(doc, indent=2)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text + "\n")
    print(text)
    print("install_candidate: %s files=%d bytes=%d copied=%d missing=%d mismatch=%d extra=%d" % (
        "OK" if ok else "FAILED", len(manifest), doc["candidate_bytes"], copied,
        doc["missing_count"], doc["mismatch_count"], doc["extra_count"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
