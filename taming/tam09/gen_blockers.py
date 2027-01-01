#!/usr/bin/env python3
"""Generate evidence-backed blocker records for tam09 target files that could not
be delivered as 0-error/0-marker overrides.

For each unresolved target it records:
  * raw388 file sha256 / line count / errors / marker counts (from compile_before.json)
  * NoteDecompilerIssue categories and per-method counts parsed from the actual
    recovered-DLL IL dump (`ilspycmd -il -t <Type>`)
  * normalized ILSpy candidate (wip_partial/norm) compile errors/markers measured
    on the same full 388-source Roslyn harness (compile_real.py)
  * a list of concrete IL-loss points (methods + instructions) that block a
    faithful reconstruction.

Usage:
  python taming/tam09/gen_blockers.py --raw C:/taming/harness/combined \
      --il-dir C:/taming/tam09/il --norm-dir C:/taming/tam09/norm \
      --before taming/tam09/evidence/compile_before.json \
      --out taming/tam09/evidence/blockers --work C:/taming/tam09/blocker_work
"""
import argparse, hashlib, json, re, shutil, subprocess, sys
from collections import Counter
from pathlib import Path

UNRESOLVED = [
    ("ArinRequest", "ArinRequest.cs", "ArinRequest"),
    ("ActionListPanel", "ActionListPanel.cs", "ActionListPanel"),
    ("MassageTutorial", "MassageTutorial.cs", "MassageTutorial"),
    ("ExpressionResolver", "Reception/Controllers/ExpressionResolver.cs", "ExpressionResolver"),
]

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def classify_note(msg: str) -> str:
    if msg.startswith("Method not found @"):
        return "Method not found @address"
    if msg.startswith("Unmanaged memory load"):
        return "Unmanaged memory load (IL-lost load)"
    if msg.startswith("Not implemented instruction"):
        return "Not implemented instruction"
    if msg.startswith("Indirect jump"):
        return "Indirect jump (unresolved switch/target)"
    if msg.startswith("Indirect call"):
        return "Indirect call (unresolved target)"
    if msg.startswith("Unknown call target"):
        return "Unknown call target"
    if msg.startswith("Invalid instruction"):
        return "Invalid instruction"
    return msg[:80]


def raw_stats(path: Path, rel: str, before: dict):
    t = path.read_text(encoding="utf-8", errors="replace")
    notes = re.findall(r'NoteDecompilerIssue\("([^"]*)"', t)
    cats = Counter(classify_note(m) for m in notes)
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
        "lines": t.count("\n") + 1,
        "errors": before["per_file_errors"].get(rel, before["per_file_errors"].get(rel.replace("/", "\\"), 0)),
        "markers_compile": before["per_file_markers"].get(rel, before["per_file_markers"].get(rel.replace("/", "\\"), 0)),
        "marker_text_counts": {
            "//IL_": t.count("//IL_"),
            "NoteDecompilerIssue": t.count("NoteDecompilerIssue"),
            "Method not found @": t.count("Method not found @"),
        },
        "note_categories": dict(cats.most_common()),
        "note_total": len(notes),
    }


def il_stats(il_path: Path):
    txt = il_path.read_text(encoding="utf-8", errors="replace")
    methods = []
    cur = None
    cur_lines = []
    for line in txt.splitlines():
        m = re.search(r"\.method\s+.*?(\b[A-Za-z0-9_.<>]+)\s*\(", line)
        if line.lstrip().startswith(".method") and cur is None:
            cur = {"signature": line.strip(), "lines": []}
        if cur is not None:
            cur["lines"].append(line)
            if "} // end of method" in line:
                nm = line.split("end of method", 1)[1].strip()
                cur["name"] = nm
                methods.append(cur)
                cur = None
    out_methods = []
    totals = Counter()
    for m in methods:
        body = "\n".join(m["lines"])
        notes = re.findall(r'ldstr "([^"]*)"\s*\n\s*IL_[0-9a-fA-F]+: call void Cpp2ILInjected\.Cpp2ILHelpers::NoteDecompilerIssue', body)
        # any NoteDecompilerIssue call in the method body
        calls = body.count("Cpp2ILHelpers::NoteDecompilerIssue")
        cats = Counter(classify_note(n) for n in notes)
        # IL-lost / invalid opcodes visible as ldstr notes
        if calls:
            totals["methods_with_note"] += 1
            totals["note_calls"] += calls
        totals["methods_total"] += 1
        out_methods.append({
            "name": m.get("name", "?"),
            "note_calls": calls,
            "note_categories": dict(cats.most_common()),
            "lost_messages": sorted(set(notes))[:6],
        })
    # top-level operand/result-type anomalies from IL dump comments or ldstr notes
    anomaly = Counter()
    for pat, label in [
        (r"Not implemented instruction", "Not implemented instruction"),
        (r"Indirect jump", "Indirect jump"),
        (r"Indirect call", "Indirect call"),
        (r"Unknown call target", "Unknown call target"),
        (r"Invalid instruction", "Invalid instruction"),
        (r"Unmanaged memory load", "Unmanaged memory load"),
        (r"Method not found @", "Method not found @"),
    ]:
        anomaly[label] = len(re.findall(pat, txt))
    worst = sorted([m for m in out_methods if m["note_calls"]], key=lambda x: -x["note_calls"])
    return {
        "path": str(il_path),
        "sha256": sha256_file(il_path),
        "bytes": il_path.stat().st_size,
        "methods_total": totals["methods_total"],
        "methods_with_note": totals["methods_with_note"],
        "methods_without_note": totals["methods_total"] - totals["methods_with_note"],
        "note_calls": totals["note_calls"],
        "il_loss_occurrences": dict(anomaly),
        "worst_methods": worst[:12],
        "methods": out_methods,
    }


def compile_norm(norm_file: Path, rel: str, raw: Path, work: Path, compile_script: Path,
                 refs: str, real_unsafe: str):
    tree = work / "tree"
    if not tree.exists():
        shutil.copytree(raw, tree)
    dst = tree / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(norm_file, dst)
    log = work / "compile.log"
    js = work / "compile.json"
    subprocess.run([sys.executable, str(compile_script), "--src", str(tree), "--log", str(log),
                    "--json", str(js), "--refs", refs, "--real-unsafe", real_unsafe],
                   capture_output=True, text=True, check=False)
    j = json.loads(js.read_text(encoding="utf-8"))
    e = j["per_file_errors"].get(rel, j["per_file_errors"].get(rel.replace("/", "\\"), 0))
    mk = j["per_file_markers"].get(rel, j["per_file_markers"].get(rel.replace("/", "\\"), 0))
    codes = Counter()
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if ": error " in line and (rel in line.replace("\\", "/") or rel.split("/")[-1] in line):
            m = re.search(r"error (CS\d+)", line)
            if m:
                codes[m.group(1)] += 1
    t = norm_file.read_text(encoding="utf-8", errors="replace")
    try:
        shown = norm_file.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        shown = str(norm_file)
    return {
        "path": shown,
        "sha256": sha256_file(norm_file),
        "bytes": norm_file.stat().st_size,
        "lines": t.count("\n") + 1,
        "errors": e,
        "markers_compile": mk,
        "error_codes": dict(codes.most_common()),
        "note_categories": dict(Counter(classify_note(x) for x in re.findall(r'NoteDecompilerIssue\("([^"]*)"', t)).most_common()),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=r"C:\taming\harness\combined")
    ap.add_argument("--il-dir", default=r"C:\taming\tam09\il")
    ap.add_argument("--norm-dir", default=r"taming/tam09/wip_partial/norm")
    ap.add_argument("--before", default=r"taming/tam09/evidence/compile_before.json")
    ap.add_argument("--out", default=r"taming/tam09/evidence/blockers")
    ap.add_argument("--work", default=r"C:\taming\tam09\blocker_work")
    ap.add_argument("--refs", default=r"C:\taming\harness\unityrefs\refs2")
    ap.add_argument("--real-unsafe", default=r"C:\taming\harness\System.Runtime.CompilerServices.Unsafe.dll")
    args = ap.parse_args()
    raw = Path(args.raw).resolve()
    il_dir = Path(args.il_dir).resolve()
    norm_dir = Path(args.norm_dir).resolve()
    before = json.loads(Path(args.before).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(args.work).resolve()
    compile_script = Path(__file__).resolve().parent / "tools" / "compile_real.py"

    summary = {}
    for name, rel, typename in UNRESOLVED:
        rawp = raw / rel
        ilp = il_dir / f"{typename}.il.txt"
        # include the two IL dumps produced earlier in the alp/er folders via copy
        if not ilp.exists():
            for alt in (Path(r"C:\taming\tam09\alp\ActionListPanel.il.txt"),
                        Path(r"C:\taming\tam09\er\ExpressionResolver.il.txt")):
                if alt.exists() and alt.name.startswith(typename):
                    ilp = alt
                    break
        normp = norm_dir / f"{typename}.norm.cs"
        rec = {
            "file": rel,
            "type": typename,
            "status": "blocked_il_loss",
            "raw": raw_stats(rawp, rel, before),
        }
        if ilp.exists():
            rec["il_dump"] = il_stats(ilp)
        if normp.exists():
            rec["ilspy_normalized_candidate"] = compile_norm(
                normp, rel, raw, work, compile_script, args.refs, args.real_unsafe)
        (out / f"{name}.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
        summary[name] = {
            "raw_errors": rec["raw"]["errors"],
            "raw_markers": rec["raw"]["markers_compile"],
            "note_total": rec["raw"]["note_total"],
            "note_categories": rec["raw"]["note_categories"],
            "norm_errors": rec.get("ilspy_normalized_candidate", {}).get("errors"),
            "norm_markers": rec.get("ilspy_normalized_candidate", {}).get("markers_compile"),
            "il_methods_total": rec.get("il_dump", {}).get("methods_total"),
            "il_methods_with_note": rec.get("il_dump", {}).get("methods_with_note"),
            "il_note_calls": rec.get("il_dump", {}).get("note_calls"),
        }
    (out / "SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
