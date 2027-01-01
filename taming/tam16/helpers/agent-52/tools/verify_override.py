#!/usr/bin/env python3
r"""Independent tam16 override verification against the wave-3 Taming baseline.

Rebuilds the 388-source baseline tree deterministically from raw388 + 4 parse
fixtures + tam02/tam09/tam10/tam11/tam12 candidate (+ tam13 26 overrides unless
--before-exclude-tam13), applies one or more override roots on top to form the
"after" tree, compiles BOTH trees with the canonical compile_real.py Roslyn
harness (Unity 6000.0.85f1 refs2 + real Unsafe.dll), and proves:

  * fresh per-file before/after Roslyn errors, active markers and hard markers;
  * every applied/expected target compiles with 0 errors, 0 markers, 0 hard;
  * per-file conservation and 0 error/marker/hard regressions in all non-targets;
  * basic anti-fake-pass structural checks (Roslyn syntax inventory via csaudit:
    no deleted non-generated types/members, no hollowed-out or ILSpy-error method
    left empty, no ILSpy-error/placeholder/TODO tokens, no #if/#define hiding,
    HYPOTHESIS labels recorded).

Usage:
  verify_override.py --label <name> --override-root <dir> [--override-root ...]
      [--expect <rel> ...] [--out-dir <dir>] [--work <dir>]
      [--before-exclude-tam13] [--compile-script ...] [--refs ...]
      [--real-unsafe ...]
"""
import argparse
import collections
import datetime
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

W_DEFAULT = Path(r"C:\dgps4-a52\work\tam16")
RAW388_DEFAULT = Path(r"C:\taming\raw388")
FIXTURES_DEFAULT = Path(r"C:\taming\parse_fixtures")
LAYERS = [
    ("tam02", r"C:\taming\inputs\tam02\taming\overrides"),
    ("tam09", r"C:\taming\inputs\tam09\taming\overrides"),
    ("tam10", r"C:\taming\inputs\tam10\taming\overrides"),
    ("tam11", r"C:\taming\inputs\tam11\taming\overrides"),
    ("tam12_cand", r"C:\taming\inputs\tam12\taming\tam12\candidate\taming-overrides"),
    ("tam13", r"C:\taming\inputs\tam13\taming\overrides"),
]
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
SUSPICIOUS = ("ILSpy could not decompile", "Error decompiling", "NotImplementedException",
              "TODO", "FIXME", "placeholder", "stub")
COMPILE_DEFAULT = r"C:\taming\tools\compile_real.py"
REFS_DEFAULT = r"C:\taming\unityrefs\refs2"
UNSAFE_DEFAULT = r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_json(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, indent=1), encoding="utf-8")


def resolve_cs_root(root_s):
    root = Path(root_s).resolve()
    cand = root / "Assets" / "Scripts" / "Assembly-CSharp"
    if cand.is_dir():
        return cand
    for sub in sorted(root.rglob("Assembly-CSharp")):
        if sub.is_dir() and sub.parent.name == "Scripts" and sub.parent.parent.name == "Assets":
            return sub
    return root


def apply_cs_tree(src_root, dst_root, layer_name):
    """Copy every .cs under src_root into dst_root. Returns (applied[(rel,sha)], extras)."""
    src_root = Path(src_root)
    dst_root = Path(dst_root)
    applied, extras = [], []
    if not src_root.is_dir():
        return applied, extras
    for p in sorted(src_root.rglob("*.cs")):
        rel = p.relative_to(src_root).as_posix()
        dst = dst_root / rel
        if not dst.exists():
            extras.append({"rel": rel, "layer": layer_name, "source": str(p)})
            continue
        shutil.copyfile(p, dst)
        applied.append({"rel": rel, "layer": layer_name,
                        "sha256": sha256_file(p), "bytes": p.stat().st_size})
    return applied, extras


def tree_digest(src):
    """Deterministic sha256 over sorted (relpath, file bytes sha) of a .cs tree."""
    src = Path(src)
    h = hashlib.sha256()
    for p in sorted(src.rglob("*.cs")):
        rel = p.relative_to(src).as_posix()
        h.update(rel.encode("utf-8") + b"\0")
        h.update(hashlib.sha256(p.read_bytes()).hexdigest().encode() + b"\n")
    return h.hexdigest()


def add_hard_markers(js, src):
    per_file = {}
    total = 0
    for p in sorted(Path(src).rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in HARD_MARKERS)
        if c:
            per_file[p.relative_to(src).as_posix()] = c
            total += c
    js["per_file_hard_markers"] = per_file
    js["hard_markers_total"] = total
    js["hard_marker_files"] = sorted(per_file)
    return js


def normalize_error_keys(js, src):
    name = Path(src).name
    fixed = {}
    for k, v in js.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        if kk.startswith(name + "/"):
            kk = kk[len(name) + 1:]
        elif "/" + name + "/" in kk:
            kk = kk.split("/" + name + "/", 1)[1]
        fixed[kk] = v
    js["per_file_errors"] = fixed
    return js


def compile_tree(compile_script, src, log_path, json_path, refs, real_unsafe):
    cmd = [sys.executable, str(compile_script), "--src", str(src),
           "--log", str(log_path), "--json", str(json_path),
           "--refs", str(refs), "--real-unsafe", str(real_unsafe)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode not in (0, 1) or not Path(json_path).exists():
        raise SystemExit("compile harness failed rc=%s\nSTDOUT:\n%s\nSTDERR:\n%s" % (
            r.returncode, r.stdout[-2000:], r.stderr[-2000:]))
    js = read_json(json_path)
    js = normalize_error_keys(js, src)
    js = add_hard_markers(js, src)
    return js, r.stdout.strip()


def build_before(work, raw388, fixtures, include_tam13):
    work = Path(work)
    before = work / "before_src"
    if before.exists():
        shutil.rmtree(before)
    shutil.copytree(raw388, before)
    # copytree copies .meta files too; harmless (compile_real globs *.cs)
    fix_applied, fix_extras = apply_cs_tree(resolve_cs_root(fixtures), before, "parse_fixtures")
    layer_counts = {}
    extras = list(fix_extras)
    for name, root_s in LAYERS:
        if name == "tam13" and not include_tam13:
            continue
        ap, ex = apply_cs_tree(resolve_cs_root(root_s), before, name)
        layer_counts[name] = len(ap)
        extras.extend(ex)
    return before, {"fixtures_applied": len(fix_applied), "layer_counts": layer_counts,
                    "extras": extras}


def copy_tree(src, dst):
    dst = Path(dst)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def is_generated(key):
    if "::" in key:
        owner, member = key.split("::", 1)
    else:
        owner, member = key, ""
    name = member.split("(", 1)[0]
    for part in (owner, name):
        if any(tok in part for tok in ("_003C", "_003E", "<>", "d__", "DisplayClass", "$")):
            return True
        if "<" in part or ">" in part:
            return True
    return False


def run_csaudit(csaudit, base_file, cand_file):
    r = subprocess.run([str(csaudit), "--compare", str(base_file), str(cand_file)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("csaudit failed rc=%s: %s" % (r.returncode, r.stderr[-1000:]))
    return json.loads(r.stdout)


def structural_checks(rel, cmp, before_sha, after_sha, before_bytes, after_bytes):
    """Apply anti-fake-pass structural criteria. Returns (fail_reasons, review_items, summary)."""
    fails, reviews = [], []
    cand = cmp["candidate_summary"]
    cand_text_tokens = {}
    hard_tokens = {"ILSpy could not decompile", "Error decompiling", "NotImplementedException"}
    for tok, info in cmp["candidate_suspicious_tokens"].items():
        cand_text_tokens[tok] = info["count"]
        if info["count"] > 0:
            if tok in hard_tokens:
                fails.append("suspicious token %r x%d (lines %s)" % (
                    tok, info["count"], info["lines"][:5]))
            else:
                reviews.append("token %r x%d (lines %s) - review manually" % (
                    tok, info["count"], info["lines"][:5]))
    if cmp["candidate_parse_error_count"] > 0:
        fails.append("candidate Roslyn parse errors: %d (first: %s)" % (
            cmp["candidate_parse_error_count"], cmp["candidate_parse_errors"][:2]))

    non_gen = {
        "types_missing": [x for x in cmp["types_missing_in_candidate"] if not is_generated(x)],
        "methods_missing": [x for x in cmp["methods_missing_in_candidate"] if not is_generated(x)],
        "constructors_missing": [x for x in cmp["constructors_missing_in_candidate"] if not is_generated(x)],
        "properties_missing": [x for x in cmp["properties_missing_in_candidate"] if not is_generated(x)],
        "fields_missing": [x for x in cmp["fields_missing_in_candidate"] if not is_generated(x)],
    }
    for k, v in non_gen.items():
        if v:
            fails.append("non-generated %s: %s" % (k, v[:5]))
    gen_missing = {
        "types_missing_generated": len(cmp["types_missing_in_candidate"]) - len(non_gen["types_missing"]),
        "methods_missing_generated": len(cmp["methods_missing_in_candidate"]) - len(non_gen["methods_missing"]),
        "fields_missing_generated": len(cmp["fields_missing_in_candidate"]) - len(non_gen["fields_missing"]),
    }
    if any(gen_missing.values()):
        reviews.append("compiler-generated member keys differ (renamed nested types etc.): %s" % gen_missing)

    suspicious_empties = []
    allowed_empties = []
    review_empties = []
    for e in cmp["candidate_empty_like_methods"]:
        key, typ = e["key"], e.get("type", "")
        gen = is_generated(key) or is_generated(typ)
        if gen:
            review_empties.append({"key": key, "kind": e["kind"], "reason": "generated"})
            continue
        if not e["base_present"]:
            suspicious_empties.append(dict(e, reason="new non-generated empty-like method"))
        elif not e["base_empty"]:
            suspicious_empties.append(dict(e, reason="baseline method became empty-like"))
        elif e["base_ilspy_error"] or e["base_has_markers"] or e["base_has_comments"]:
            suspicious_empties.append(dict(e, reason="baseline ILSpy-error/marker/comment-only method left empty-like"))
        else:
            allowed_empties.append({"key": key, "kind": e["kind"]})
    if suspicious_empties:
        fails.append("suspicious empty-like methods: %s" % [
            (e["key"], e["reason"]) for e in suspicious_empties[:8]])

    pp = cmp.get("candidate_preprocessor", {}) or {}
    for k in ("if", "elif", "define", "error"):
        if pp.get(k):
            fails.append("preprocessor #%s x%d in candidate (hides/removes code)" % (k, pp[k]))
    if pp.get("pragma_warning"):
        reviews.append("preprocessor #pragma warning x%d" % pp["pragma_warning"])

    if after_bytes < 0.2 * max(before_bytes, 1):
        fails.append("candidate file suspiciously small (%d B vs baseline %d B)" % (
            after_bytes, before_bytes))
    if after_sha == before_sha:
        reviews.append("candidate is byte-identical to baseline")

    hyp = cmp["candidate_hypothesis_count"]
    if hyp > 0:
        reviews.append("HYPOTHESIS labels: %d (lines %s)" % (
            hyp, cmp["candidate_hypothesis_lines"][:10]))

    extra_methods_added = [x for x in cmp["methods_added_in_candidate"] if not is_generated(x)]
    if extra_methods_added:
        reviews.append("non-generated methods added: %s" % extra_methods_added[:10])
    extra_fields_added = [x for x in cmp["fields_added_in_candidate"] if not is_generated(x)]
    if extra_fields_added:
        reviews.append("non-generated fields added: %s" % extra_fields_added[:10])

    summary = {
        "base_summary": cmp["base_summary"],
        "candidate_summary": cand,
        "base_lines": cmp["base_lines"],
        "candidate_lines": cmp["candidate_lines"],
        "bytes_before": before_bytes,
        "bytes_after": after_bytes,
        "non_generated_missing": non_gen,
        "generated_missing_counts": gen_missing,
        "suspicious_tokens": cand_text_tokens,
        "suspicious_empties": suspicious_empties,
        "allowed_empties": allowed_empties,
        "generated_empty_like_count": len(review_empties),
        "preprocessor": pp,
        "hypothesis_count": hyp,
        "hypothesis_lines_first20": cmp["candidate_hypothesis_lines"][:20],
        "types_added": cmp["types_added_in_candidate"],
        "methods_added": [x for x in cmp["methods_added_in_candidate"] if not is_generated(x)],
        "fields_added": [x for x in cmp["fields_added_in_candidate"] if not is_generated(x)],
        "methods_missing_raw_count": len(cmp["methods_missing_in_candidate"]),
        "fields_missing_raw_count": len(cmp["fields_missing_in_candidate"]),
        "types_missing_raw_count": len(cmp["types_missing_in_candidate"]),
        "throw_statements": cmp.get("candidate_throw_statements"),
        "return_statements": cmp.get("candidate_return_statements"),
        "return_null_or_default": cmp.get("candidate_return_null_or_default"),
    }
    return fails, reviews, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--override-root", action="append", default=[])
    ap.add_argument("--expect", action="append", default=[])
    ap.add_argument("--work", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--raw388", default=str(RAW388_DEFAULT))
    ap.add_argument("--fixtures", default=str(FIXTURES_DEFAULT))
    ap.add_argument("--before-exclude-tam13", action="store_true")
    ap.add_argument("--compile-script", default=COMPILE_DEFAULT)
    ap.add_argument("--refs", default=REFS_DEFAULT)
    ap.add_argument("--real-unsafe", default=UNSAFE_DEFAULT)
    ap.add_argument("--csaudit", default=None)
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    W = W_DEFAULT
    work = Path(args.work) if args.work else W / "verify_work" / args.label
    out_dir = Path(args.out_dir) if args.out_dir else W / "out" / ("verify_" + args.label)
    out_dir.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    csaudit = Path(args.csaudit) if args.csaudit else here / "csaudit" / "bin" / "Release" / "net10.0" / "csaudit.exe"
    if not csaudit.exists():
        raise SystemExit("csaudit.exe not built: %s" % csaudit)
    if not args.override_root:
        raise SystemExit("--override-root is required")

    include_tam13 = not args.before_exclude_tam13
    before_src = work / "before_src"
    before_src, build_info = build_before(work, Path(args.raw388), Path(args.fixtures), include_tam13)
    if build_info["extras"]:
        raise SystemExit("unexpected extras in baseline build: %s" % build_info["extras"][:5])

    after_src = work / "after_src"
    copy_tree(before_src, after_src)

    applied = {}  # rel -> record (later roots win)
    applied_order = []
    extras = []
    empty_roots = []
    for r in args.override_root:
        root = Path(r).resolve()
        if not root.exists():
            raise SystemExit("override root missing: %s" % root)
        cs_root = resolve_cs_root(root)
        ap_items, ex = apply_cs_tree(cs_root, after_src, root.name)
        if not ap_items and not ex:
            empty_roots.append(str(root))
        for it in ap_items:
            if it["rel"] not in applied:
                applied_order.append(it["rel"])
            applied[it["rel"]] = it
        extras.extend(ex)
    if empty_roots:
        raise SystemExit("no .cs files found in override root(s): %s" % empty_roots)

    before_digest = tree_digest(before_src)
    after_digest = tree_digest(after_src)

    # ---- compile before (cached per tree digest) and after (always fresh) ----
    cache_dir = W / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    flavor = "wave3" if include_tam13 else "wave2_no_tam13"
    cache_json = cache_dir / ("%s_%s_compile.json" % (flavor, before_digest[:16]))
    cache_log = cache_dir / ("%s_%s.log" % (flavor, before_digest[:16]))
    before_json_target = out_dir / "compile_before.json"
    before_log_target = out_dir / "compile_before.log.gz"
    if cache_json.exists():
        before_js = read_json(cache_json)
        before_compile_source = "cache:%s" % cache_json.name
        if cache_log.exists():
            with open(cache_log, "rb") as fi, open(before_log_target, "wb") as raw_fo, gzip.GzipFile(filename="", mode="wb", fileobj=raw_fo, compresslevel=9, mtime=0) as fo:
                shutil.copyfileobj(fi, fo)
    else:
        before_js, before_stdout = compile_tree(
            args.compile_script, before_src, work / "before.log",
            work / "before.json", args.refs, args.real_unsafe)
        before_compile_source = "fresh"
        write_json(cache_json, before_js)
        shutil.copyfile(work / "before.log", cache_log)
        with open(work / "before.log", "rb") as fi, open(before_log_target, "wb") as raw_fo, gzip.GzipFile(filename="", mode="wb", fileobj=raw_fo, compresslevel=9, mtime=0) as fo:
            shutil.copyfileobj(fi, fo)
    write_json(before_json_target, before_js)

    after_js, after_stdout = compile_tree(
        args.compile_script, after_src, work / "after.log",
        work / "after.json", args.refs, args.real_unsafe)
    with open(work / "after.log", "rb") as fi, open(out_dir / "compile_after.log.gz", "wb") as raw_fo, gzip.GzipFile(filename="", mode="wb", fileobj=raw_fo, compresslevel=9, mtime=0) as fo:
        shutil.copyfileobj(fi, fo)
    write_json(out_dir / "compile_after.json", after_js)

    # ---- per-file deltas ----
    all_files = sorted(set(before_js["per_file_markers"]) | set(after_js["per_file_markers"]))
    b_err, a_err = before_js["per_file_errors"], after_js["per_file_errors"]
    b_mk, a_mk = before_js["per_file_markers"], after_js["per_file_markers"]
    b_hm, a_hm = before_js.get("per_file_hard_markers", {}), after_js.get("per_file_hard_markers", {})
    targets = {}
    fail_reasons, review_items = [], []
    if extras:
        fail_reasons.append("override root has .cs files not present in baseline tree: %s" % [
            (e["rel"], e["layer"]) for e in extras[:10]])
    missing_expected = [e for e in args.expect if e not in applied]
    if missing_expected:
        fail_reasons.append("expected target(s) not applied by override roots: %s" % missing_expected)
    if not applied:
        fail_reasons.append("no override files applied")

    target_deltas = collections.Counter()
    non_target_changes = {}
    regressions = {"errors": [], "markers": [], "hard_markers": []}
    for rel in all_files:
        de = a_err.get(rel, 0) - b_err.get(rel, 0)
        dm = a_mk.get(rel, 0) - b_mk.get(rel, 0)
        dh = a_hm.get(rel, 0) - b_hm.get(rel, 0)
        if rel in applied:
            target_deltas["errors"] += de
            target_deltas["markers"] += dm
            target_deltas["hard_markers"] += dh
            t_fails, t_reviews, struct_summary = [], [], None
            if a_err.get(rel, 0) > 0 or a_mk.get(rel, 0) > 0 or a_hm.get(rel, 0) > 0:
                t_fails.append("target not clean after: errors=%d markers=%d hard=%d" % (
                    a_err.get(rel, 0), a_mk.get(rel, 0), a_hm.get(rel, 0)))
            base_file = before_src / rel
            cand_file = after_src / rel
            cmp = run_csaudit(csaudit, base_file, cand_file)
            s_fails, s_reviews, struct_summary = structural_checks(
                rel, cmp, sha256_file(base_file), sha256_file(cand_file),
                base_file.stat().st_size, cand_file.stat().st_size)
            t_fails += s_fails
            t_reviews += s_reviews
            targets[rel] = {
                "applied": True,
                "sha256": applied[rel]["sha256"],
                "layer": applied[rel]["layer"],
                "bytes": applied[rel]["bytes"],
                "before": {"errors": b_err.get(rel, 0), "markers": b_mk.get(rel, 0),
                           "hard_markers": b_hm.get(rel, 0)},
                "after": {"errors": a_err.get(rel, 0), "markers": a_mk.get(rel, 0),
                          "hard_markers": a_hm.get(rel, 0)},
                "delta": {"errors": de, "markers": dm, "hard_markers": dh},
                "clean_after": bool(a_err.get(rel, 0) == 0 and a_mk.get(rel, 0) == 0 and a_hm.get(rel, 0) == 0),
                "baseline_sha256": sha256_file(base_file),
                "structural": struct_summary,
                "structural_full_fails": s_fails,
                "fail_reasons": t_fails,
                "review_items": t_reviews,
            }
            fail_reasons.extend(["%s: %s" % (rel, f) for f in t_fails])
            review_items.extend(["%s: %s" % (rel, r) for r in t_reviews])
        else:
            if de or dm or dh:
                non_target_changes[rel] = {"errors": de, "markers": dm, "hard_markers": dh}
            if de > 0:
                regressions["errors"].append({"rel": rel, "delta": de})
            if dm > 0:
                regressions["markers"].append({"rel": rel, "delta": dm})
            if dh > 0:
                regressions["hard_markers"].append({"rel": rel, "delta": dh})

    for k in ("errors", "markers", "hard_markers"):
        if regressions[k]:
            fail_reasons.append("regression in non-target %s: %s" % (k, regressions[k][:10]))

    total_de = after_js["errors"] - before_js["errors"]
    total_dm = sum(after_js["per_file_markers"].values()) - sum(before_js["per_file_markers"].values())
    total_dh = after_js.get("hard_markers_total", 0) - before_js.get("hard_markers_total", 0)
    non_target_de = sum(v["errors"] for v in non_target_changes.values())
    non_target_dm = sum(v["markers"] for v in non_target_changes.values())
    non_target_dh = sum(v["hard_markers"] for v in non_target_changes.values())

    conservation = {
        "total_error_delta": total_de,
        "sum_target_error_delta": target_deltas["errors"],
        "sum_non_target_error_delta": non_target_de,
        "error_delta_conserved": total_de == target_deltas["errors"] + non_target_de,
        "total_marker_delta": total_dm,
        "sum_target_marker_delta": target_deltas["markers"],
        "sum_non_target_marker_delta": non_target_dm,
        "marker_delta_conserved": total_dm == target_deltas["markers"] + non_target_dm,
        "total_hard_marker_delta": total_dh,
        "sum_target_hard_marker_delta": target_deltas["hard_markers"],
        "sum_non_target_hard_marker_delta": non_target_dh,
        "hard_marker_delta_conserved": total_dh == target_deltas["hard_markers"] + non_target_dh,
        "zero_regressions": not regressions["errors"],
        "zero_marker_regressions": not regressions["markers"],
        "zero_hard_marker_regressions": not regressions["hard_markers"],
        "all_deltas_conserved_with_0_regressions": (
            total_de == target_deltas["errors"] + non_target_de
            and total_dm == target_deltas["markers"] + non_target_dm
            and total_dh == target_deltas["hard_markers"] + non_target_dh
            and not regressions["errors"]
            and not regressions["markers"]
            and not regressions["hard_markers"]),
    }
    if not conservation["all_deltas_conserved_with_0_regressions"]:
        fail_reasons.append("conservation/regression check failed: %s" % conservation)

    def metrics(j):
        return {
            "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
            "errors": j["errors"], "files_with_errors": j["files_with_errors"],
            "files_zero_error": j["files_zero_error"],
            "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
            "markers_total": sum(j["per_file_markers"].values()),
            "hard_markers_total": j.get("hard_markers_total", 0),
            "hard_marker_files": j.get("hard_marker_files", []),
        }

    refs_dir = Path(args.refs)
    result = {
        "schema": "tam16-override-verification/1",
        "label": args.label,
        "generated_at_utc": utcnow(),
        "generated_by": "agent-52 (tam16 helper) independent verifier",
        "pass": len(fail_reasons) == 0,
        "fail_reasons": fail_reasons,
        "review_items": review_items,
        "tools": {
            "verify_override_py_sha256": sha256_file(Path(__file__)),
            "compile_real_py": str(args.compile_script),
            "compile_real_py_sha256": sha256_file(args.compile_script),
            "csaudit_exe_sha256": sha256_file(csaudit),
            "python": sys.version.split()[0],
            "csc": r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll",
        },
        "inputs": {
            "raw388_root": str(args.raw388),
            "fixtures_root": str(args.fixtures),
            "fixture_cs_count": build_info["fixtures_applied"],
            "layer_order": [n for n, _ in LAYERS if include_tam13 or n != "tam13"],
            "layer_applied_at_before_build": build_info["layer_counts"],
            "refs_dir": str(refs_dir),
            "refs_dll_count": len(list(refs_dir.glob("*.dll"))),
            "real_unsafe_sha256": sha256_file(args.real_unsafe),
            "before_tree_sha256": before_digest,
            "after_tree_sha256": after_digest,
            "before_compile_source": before_compile_source,
        },
        "override_roots": [str(Path(r).resolve()) for r in args.override_root],
        "applied_files": applied_order and [applied[r] for r in applied_order] or [],
        "applied_count": len(applied),
        "extra_cs_not_in_baseline": extras,
        "expected": args.expect,
        "missing_expected": missing_expected,
        "before_summary": metrics(before_js),
        "after_summary": metrics(after_js),
        "targets": targets,
        "non_target_changes": non_target_changes,
        "non_target_improvements": {k: v for k, v in non_target_changes.items()
                                    if v["errors"] < 0 or v["markers"] < 0 or v["hard_markers"] < 0},
        "regressions": regressions,
        "conservation": conservation,
        "compile_before_stdout_tail": None,
        "compile_after_stdout_tail": after_stdout[-500:],
    }
    out_json = out_dir / "verification.json"
    write_json(out_json, result)
    print("=== verify_override label=%s pass=%s" % (args.label, result["pass"]))
    print("before:", result["before_summary"])
    print("after: ", result["after_summary"])
    print("applied=%d targets=%s" % (len(applied), {k: (v["before"], v["after"]) for k, v in targets.items()}))
    print("conservation:", conservation)
    if fail_reasons:
        print("FAIL_REASONS:")
        for f in fail_reasons:
            print("  -", f)
    if review_items:
        print("REVIEW_ITEMS:")
        for r in review_items[:20]:
            print("  -", r)
    print("wrote", out_json)
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
