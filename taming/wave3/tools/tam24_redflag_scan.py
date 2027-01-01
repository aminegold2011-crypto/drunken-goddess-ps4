"""tam24 automated red-flag / fake-clean scanner over the 73 wave-3 overrides.

Compares each override with the baseline_wave3 file it replaces (raw388+wave-2 overrides):
size, method-name coverage, empty/short bodies, placeholder returns, HYPOTHESIS labels,
active markers, suspicious strings. Outputs JSON + human summary for manual review.
"""
import json, re, hashlib
from pathlib import Path

WORK = Path(r"C:\dgps4-a41\work\tam24")
BASE = Path(r"C:\taming\baseline_wave3")
items = json.loads((WORK / "verify_items.json").read_text(encoding="utf-8"))

METHOD_RX = re.compile(r"^\s*(?:\[[^\]]*\]\s*)*(?:public|private|protected|internal|static|virtual|override|sealed|abstract|async|unsafe|extern|new|\s)*[\w<>\[\],\.\?]+\s+(\w+)\s*\(([^;{}]*)\)\s*(?:\{|=>|$)", re.M)
TYPE_RX = re.compile(r"\b(?:class|struct|interface|enum)\s+(\w+)")
SUSPICIOUS = ("NotImplementedException", "NotSupportedException", "throw null", "TODO", "FIXME", "placeholder", "Placeholder", "stub", "Stub", "fake", "Fake", "dummy", "Dummy", "HACK")

def analyze(rel, text):
    lines = text.splitlines()
    methods = METHOD_RX.findall(text)
    names = [m[0] for m in methods]
    body = {
        "bytes": len(text.encode("utf-8")), "lines": len(lines),
        "types": TYPE_RX.findall(text),
        "method_count": len(names),
        "methods_sample": names[:12],
        "hypothesis_lines": sum(1 for l in lines if "HYPOTHESIS" in l),
        "active_markers": text.count("//IL_") + text.count("NoteDecompilerIssue") + text.count("Method not found @"),
        "not_impl": text.count("NotImplementedException") + text.count("NotSupportedException"),
        "empty_bodies": len(re.findall(r"\)\s*\{\s*\}", text)),
        "default_returns": len(re.findall(r"\breturn\s+(?:default|null|0|false|true|\"\")\s*;", text)),
        "suspicious": {s: text.count(s) for s in SUSPICIOUS if text.count(s)},
        "unsafe_blocks": text.count("unsafe"),
        "note_comment_count": text.count("// "),
    }
    body["method_names"] = names
    return body

out = []
for it in items:
    rel = it["rel"]
    ov = Path(it["collected"]).read_text(encoding="utf-8", errors="replace")
    raw_p = BASE / rel
    raw = raw_p.read_text(encoding="utf-8", errors="replace") if raw_p.exists() else ""
    a = analyze(rel, ov)
    r = analyze(rel, raw)
    raw_names = set(r["method_names"])
    ov_names = set(a["method_names"])
    missing = sorted(raw_names - ov_names)
    added = sorted(ov_names - raw_names)
    rec = {
        "task": it["task"], "rel": rel, "sha256": it["sha256"],
        "raw": {k: r[k] for k in ("bytes", "lines", "method_count", "hypothesis_lines", "active_markers")},
        "override": {k: a[k] for k in ("bytes", "lines", "method_count", "hypothesis_lines", "active_markers",
                                        "not_impl", "empty_bodies", "default_returns", "suspicious", "unsafe_blocks")},
        "methods_missing_vs_baseline": missing, "methods_added_vs_baseline": added,
        "size_ratio": round(a["bytes"] / r["bytes"], 2) if r["bytes"] else None,
    }
    out.append(rec)
    flags = []
    if a["active_markers"]: flags.append("ACTIVE_MARKERS=%d" % a["active_markers"])
    if a["not_impl"]: flags.append("NotImpl=%d" % a["not_impl"])
    if a["suspicious"]: flags.append("SUSP=%s" % a["suspicious"])
    if missing: flags.append("MISSING_METHODS=%d:%s" % (len(missing), ",".join(missing[:6])))
    if rec["size_ratio"] is not None and rec["size_ratio"] < 0.45: flags.append("SHRINK=%.2f" % rec["size_ratio"])
    if a["empty_bodies"] > max(2, r["empty_bodies"] + 2): flags.append("EMPTY_BODIES=%d(raw %d)" % (a["empty_bodies"], r["empty_bodies"]))
    print("%-8s %-55s raw=%db/%dm ov=%db/%dm hyp=%d  %s" % (
        it["task"], rel, r["bytes"], r["method_count"], a["bytes"], a["method_count"], a["hypothesis_lines"],
        " ".join(flags) if flags else "ok"))
(WORK / "redflag_scan.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
