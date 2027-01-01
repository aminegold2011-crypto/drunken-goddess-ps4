#!/usr/bin/env python3
"""tam23 harness library: build baseline tree, compile, normalize, verify overrides."""
import json, os, re, shutil, subprocess, sys, hashlib, gzip
from pathlib import Path

ROOT = Path(r"C:\dgps4-a56")
WORK = ROOT / "work" / "tam23"
INPUTS = WORK / "inputs"
RAW = Path(r"C:\taming\raw388")
FIX = Path(r"C:\taming\parse_fixtures")
BASELINE_WAVE3 = Path(r"C:\taming\baseline_wave3")
COMPILE = Path(r"C:\taming\tools\compile_real.py")
REF_AFTER = WORK / "compile_after.json"
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
BASELINES = ("tam02", "tam09", "tam10", "tam11", "tam12", "tam13")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_cs_root(root: Path) -> Path:
    cand = root / "Assets" / "Scripts" / "Assembly-CSharp"
    if cand.is_dir():
        return cand
    for sub in sorted(root.rglob("Assembly-CSharp")):
        if sub.is_dir() and sub.parent.name == "Scripts" and sub.parent.parent.name == "Assets":
            return sub
    return root


def apply_tree(src_root: Path, dst_root: Path, label: str, verbose=True):
    applied = []
    skipped = []
    for p in sorted(src_root.rglob("*.cs")):
        rel = p.relative_to(src_root).as_posix()
        dst = dst_root / rel
        if not dst.exists():
            skipped.append(rel)
            continue
        shutil.copyfile(p, dst)
        applied.append(rel)
    if verbose:
        print(f"applied {label}: {len(applied)} skipped={len(skipped)}")
        for s in skipped[:10]:
            print("   SKIP", s)
    return applied, skipped


def normalize_errors(js, src_root: Path):
    src = src_root.resolve()
    name = src.name
    fixed = {}
    raw_keys = {}
    for k, v in js.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        raw_keys[kk] = v
        # strip any path prefix ending in /<name>/
        needle = "/" + name + "/"
        if needle in kk:
            kk = kk.split(needle, 1)[1]
        elif kk.startswith(name + "/"):
            kk = kk[len(name) + 1:]
        fixed[kk] = fixed.get(kk, 0) + v
    js["per_file_errors"] = fixed
    js["_raw_error_keys"] = raw_keys
    return js


def normalize_markers(js, src_root: Path):
    fixed = {}
    for k, v in js.get("per_file_markers", {}).items():
        kk = k.replace("\\", "/")
        if kk.startswith("Assets/Scripts/Assembly-CSharp/"):
            kk = kk[len("Assets/Scripts/Assembly-CSharp/"):]
        fixed[kk] = v
    js["per_file_markers"] = fixed
    return js


def hard_markers(src_root: Path):
    per = {}
    for p in sorted(src_root.rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in HARD_MARKERS)
        if c:
            per[p.relative_to(src_root).as_posix()] = c
    return per


def compile_tree(src: Path, out_dir: Path, tag: str, cwd=ROOT):
    out_dir.mkdir(parents=True, exist_ok=True)
    log = out_dir / (tag + ".log")
    js = out_dir / (tag + ".json")
    r = subprocess.run([sys.executable, str(COMPILE), "--src", str(src), "--log", str(log), "--json", str(js)],
                       capture_output=True, text=True, cwd=str(cwd))
    if not js.exists():
        raise SystemExit("compile failed: " + r.stdout + r.stderr)
    d = json.loads(js.read_text(encoding="utf-8"))
    d = normalize_errors(d, src)
    normalize_markers(d, src)
    d["per_file_hard_markers"] = hard_markers(src)
    d["hard_markers_total"] = sum(d["per_file_hard_markers"].values())
    d["markers_total"] = sum(d["per_file_markers"].values())
    js.write_text(json.dumps(d, indent=1), encoding="utf-8")
    return d


def metrics(d):
    return {
        "rc": d["rc"], "sources": d["sources"], "refs": d["refs"], "errors": d["errors"],
        "files_with_errors": d["files_with_errors"], "files_zero_error": d["files_zero_error"],
        "files_zero_error_zero_markers": d["files_zero_error_zero_markers"],
        "markers_total": d["markers_total"], "hard_markers_total": d["hard_markers_total"],
        "per_code": d["per_code"],
    }
