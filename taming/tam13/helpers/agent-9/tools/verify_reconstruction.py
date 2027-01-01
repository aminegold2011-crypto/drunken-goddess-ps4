#!/usr/bin/env python3
"""Verify the FacePartTransitions.cs tam13 override against before/after full-tree
Roslyn JSON results and marker scans. Usage:
  python verify_reconstruction.py --before-json merged.json --after-json merged_after.json \
      --before-log merged.log --after-log merged_after.log --raw raw_FacePartTransitions.cs \
      --override FacePartTransitions.cs --out-dir evidence
"""
import argparse, hashlib, json, os, re, sys

TARGET = "FacePartTransitions.cs"
MARKERS = ["//IL_", "NoteDecompilerIssue", "Method not found @"]
METHOD_HDR = re.compile(r"^\t(?:public|private|protected|internal)\s+.*?\b(\w+)\s*\(")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def scan_markers(text):
    per = {m: text.count(m) for m in MARKERS}
    per["total"] = sum(per.values())
    return per


def norm_errors(d):
    out = {}
    for k, v in d["per_file_errors"].items():
        k = k.replace("/", "\\")
        if k.startswith("merged\\"):
            k = k[len("merged\\"):]
        out[k] = v
    return out


def method_map(text):
    lines = text.splitlines()
    starts = []
    for i, l in enumerate(lines):
        if METHOD_HDR.match(l) and "=>" not in l:
            starts.append(i)
    # determine end by next method start at same indent or last line
    res = []
    for idx, s in enumerate(starts):
        e = starts[idx + 1] if idx + 1 < len(starts) else len(lines)
        # trim backward to closing brace of method
        chunk = "\n".join(lines[s:e])
        m = METHOD_HDR.match(lines[s])
        name = m.group(1) if m else "?"
        res.append({
            "name": name, "start_line": s + 1, "end_line": e,
            "markers": scan_markers(chunk),
            "lines": e - s,
        })
    return res


def log_error_stats(log_path, src_prefix):
    """Extract error lines belonging to the target file from a Roslyn log."""
    if not log_path or not os.path.exists(log_path):
        return None
    codes = {}
    samples = []
    rx = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
    with open(log_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = rx.match(line.strip())
            if not m:
                continue
            path = m.group(1).replace("/", "\\")
            if path.endswith("\\" + TARGET) or path.endswith("/" + TARGET) or path == TARGET:
                code = m.group(4)
                codes[code] = codes.get(code, 0) + 1
                if len(samples) < 15:
                    samples.append(line.strip())
    return {"error_lines": sum(codes.values()), "per_code": codes, "samples": samples}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-json", required=True)
    ap.add_argument("--after-json", required=True)
    ap.add_argument("--before-log", default="")
    ap.add_argument("--after-log", default="")
    ap.add_argument("--raw", required=True)
    ap.add_argument("--override", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    b = json.load(open(args.before_json, encoding="utf-8"))
    a = json.load(open(args.after_json, encoding="utf-8"))
    raw_b = open(args.raw, "rb").read()
    new_b = open(args.override, "rb").read()
    raw_t = raw_b.decode("utf-8", errors="replace")
    new_t = new_b.decode("utf-8", errors="replace")

    be, ae = norm_errors(b), norm_errors(a)
    bm, am = b["per_file_markers"], a["per_file_markers"]
    all_files = sorted(set(be) | set(ae) | set(bm) | set(am))
    regressions = []
    improvements = []
    for f in all_files:
        eb, ea = be.get(f, 0), ae.get(f, 0)
        mb, ma = bm.get(f, 0), am.get(f, 0)
        if ea > eb or ma > mb or (f in bm and f not in am) or (f in be and f not in ae and ea != 0):
            regressions.append({"file": f, "errors_before": eb, "errors_after": ea,
                                "markers_before": mb, "markers_after": ma})
        if ea < eb or ma < mb:
            improvements.append({"file": f, "errors_before": eb, "errors_after": ea,
                                 "markers_before": mb, "markers_after": ma})

    target_before = {
        "errors": be.get(TARGET, 0), "markers": bm.get(TARGET, 0),
        "log_stats": log_error_stats(args.before_log, args.before_json),
    }
    target_after = {
        "errors": ae.get(TARGET, 0), "markers": am.get(TARGET, 0),
        "markers_in_file": scan_markers(new_t),
        "log_stats": log_error_stats(args.after_log, args.after_json),
    }
    # string literals non-marker check
    strs = lambda t: set(re.findall(r'"((?:[^"\\]|\\.)*)"', t))
    raw_strs, new_strs = strs(raw_t), strs(new_t)
    raw_only = sorted(s for s in raw_strs - new_strs if not any(m in s for m in
        ["Unmanaged memory load", "Method not found @", "Not implemented instruction", "Expected "]))
    new_only = sorted(new_strs - raw_strs)

    rm, nm = method_map(raw_t), method_map(new_t)
    raw_marker_total = scan_markers(raw_t)["total"]

    result = {
        "target": TARGET,
        "raw": {
            "bytes": len(raw_b), "lines": len(raw_t.splitlines()),
            "sha256": sha256_bytes(raw_b),
            "markers": scan_markers(raw_t),
        },
        "override": {
            "bytes": len(new_b), "lines": len(new_t.splitlines()),
            "sha256": sha256_bytes(new_b),
            "markers": scan_markers(new_t),
        },
        "target_compile": {"before": target_before, "after": target_after},
        "full_tree": {
            "before": {
                "errors": b["errors"], "files_with_errors": b["files_with_errors"],
                "files_zero_error": b["files_zero_error"],
                "files_zero_error_zero_markers": b["files_zero_error_zero_markers"],
                "markers": sum(bm.values()), "sources": b.get("sources"), "refs": b.get("refs"),
            },
            "after": {
                "errors": a["errors"], "files_with_errors": a["files_with_errors"],
                "files_zero_error": a["files_zero_error"],
                "files_zero_error_zero_markers": a["files_zero_error_zero_markers"],
                "markers": sum(am.values()), "sources": a.get("sources"), "refs": a.get("refs"),
            },
            "delta_errors": a["errors"] - b["errors"],
            "delta_markers": sum(am.values()) - sum(bm.values()),
            "regressions": regressions,
            "improvements": improvements,
            "conservation_errors": (b["errors"] - a["errors"]) == target_before["errors"],
            "conservation_markers": (sum(bm.values()) - sum(am.values())) == bm.get(TARGET, 0),
        },
        "string_literals": {
            "raw_nonmarker_count": len(raw_strs),
            "raw_only_nonmarker": raw_only,
            "new_only": new_only,
        },
        "methods": {
            "raw_count": len(rm),
            "override_count": len(nm),
            "raw_methods": rm,
            "override_methods": nm,
        },
        "raw_marker_total": raw_marker_total,
    }
    os.makedirs(args.out_dir, exist_ok=True)
    out_path = os.path.join(args.out_dir, "verify.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps({
        "target_before": {"errors": target_before["errors"], "markers": target_before["markers"]},
        "target_after": {"errors": target_after["errors"], "markers": target_after["markers_in_file"]},
        "full_before": result["full_tree"]["before"],
        "full_after": result["full_tree"]["after"],
        "regressions": len(regressions),
        "conservation": [result["full_tree"]["conservation_errors"], result["full_tree"]["conservation_markers"]],
        "out": out_path,
    }, indent=2))
    # exit non-zero if acceptance not met
    ok = (target_after["errors"] == 0 and target_after["markers"] == 0 and not regressions
          and result["full_tree"]["conservation_errors"] and result["full_tree"]["conservation_markers"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
