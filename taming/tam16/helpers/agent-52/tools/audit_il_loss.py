#!/usr/bin/env python3
r"""Independent tam16 IL-loss blocker audit for the 3 cluster-B wave-3 targets.

For CommandExecutor.cs, MassageTutorial.cs, WRMY/Lobby/MeasureDetailPage.cs:
  * layer attribution (raw388 / fixtures / tam02,tam09,tam10,tam11,tam12,tam13)
    and SHA-256 of raw388 vs wave-3 baseline source;
  * marker composition of raw388 / baseline / fresh ILSpy-11 decompile (ilspy_all):
    counts of `//IL_`, `NoteDecompilerIssue`, `Method not found @`;
  * recovered Assembly-CSharp.dll IL dump (ilspycmd 11.3.0.10298 -il -t <type>):
    per-method inventory, NoteDecompilerIssue call counts/categories, native
    addresses, worst methods, and multiset diff of note messages vs raw388 C#;
  * cross-file union of unresolved native addresses.

Inputs are local (never committed): C:\taming\raw388, C:\taming\ilspy_all,
C:\taming\inputs, work\tam16\il, work\tam16\baseline_work\after_src and
work\tam16\out\baseline_repro\compile_after.json.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import parse_il  # noqa: E402

TARGETS = [
    # rel path (posix), short name, ILSpy type name, ilspy_all file, IL dump file
    ("Reception/Controllers/CommandExecutor.cs", "CommandExecutor",
     "Reception.Controllers.CommandExecutor", "Reception.Controllers/CommandExecutor.cs",
     "CommandExecutor.il.txt"),
    ("MassageTutorial.cs", "MassageTutorial",
     "MassageTutorial", "MassageTutorial.cs", "MassageTutorial.il.txt"),
    ("WRMY/Lobby/MeasureDetailPage.cs", "MeasureDetailPage",
     "WRMY.Lobby.MeasureDetailPage", "WRMY.Lobby/MeasureDetailPage.cs",
     "MeasureDetailPage.il.txt"),
]
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
CS_NOTE_RE = re.compile(r'NoteDecompilerIssue\("((?:[^"\\]|\\.)*)"\)')
# wave-3 overlay applications in canonical order (tam13 verify_compile.py)
LAYERS = [
    ("tam02", r"C:\taming\inputs\tam02\taming\overrides"),
    ("tam09", r"C:\taming\inputs\tam09\taming\overrides"),
    ("tam10", r"C:\taming\inputs\tam10\taming\overrides"),
    ("tam11", r"C:\taming\inputs\tam11\taming\overrides"),
    ("tam12_cand", r"C:\taming\inputs\tam12\taming\tam12\candidate\taming-overrides"),
    ("tam13", r"C:\taming\inputs\tam13\taming\overrides"),
]


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def read_text(p):
    return Path(p).read_text(encoding="utf-8", errors="replace")


def marker_counts(txt):
    d = {m: txt.count(m) for m in MARKERS}
    d["total"] = sum(d[m] for m in MARKERS)
    d["hard"] = sum(txt.count(m) for m in HARD_MARKERS)
    return d


def layer_tree_root(layer_dir):
    """Resolve the Assets/Scripts/Assembly-CSharp root of an override layer."""
    root = Path(layer_dir)
    cand = root / "Assets" / "Scripts" / "Assembly-CSharp"
    if cand.is_dir():
        return cand
    for sub in sorted(root.rglob("Assembly-CSharp")):
        if sub.is_dir() and sub.parent.name == "Scripts" and sub.parent.parent.name == "Assets":
            return sub
    return None


def unescape_cs(s):
    # C# string literal escapes used by NoteDecompilerIssue messages
    return parse_il.unescape_il_string(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=r"C:\dgps4-a52\work\tam16")
    ap.add_argument("--raw388", default=r"C:\taming\raw388")
    ap.add_argument("--ilspy-all", default=r"C:\taming\ilspy_all")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    W = Path(args.work)
    out_path = Path(args.out) if args.out else W / "out" / "il_loss_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_src = W / "baseline_work" / "after_src"
    compile_after = json.loads(read_text(W / "out" / "baseline_repro" / "compile_after.json"))
    if not baseline_src.is_dir():
        raise SystemExit("missing baseline tree %s" % baseline_src)

    layer_maps = {}
    for name, root in LAYERS:
        r = layer_tree_root(root)
        layer_maps[name] = {}
        if r:
            for p in r.rglob("*.cs"):
                layer_maps[name][p.relative_to(r).as_posix()] = p

    files_out = {}
    union_addrs = collections.defaultdict(lambda: {"files": [], "uses": 0, "categories": {}, "methods": {}})
    for rel, short, typename, ilspy_rel, dump_name in TARGETS:
        raw_p = Path(args.raw388) / rel
        base_p = baseline_src / rel
        raw_text = read_text(raw_p)
        base_text = read_text(base_p)
        raw_sha = sha256_bytes(raw_p.read_bytes())
        base_sha = sha256_bytes(base_p.read_bytes())
        # layer attribution: every layer that contains this rel, and the last one
        hits = []
        supplier = "raw388"
        for name, _ in LAYERS:
            p = layer_maps[name].get(rel)
            if p is not None:
                same = sha256_file(p) == raw_sha
                hits.append([name, same])
                supplier = name
        if supplier == "raw388" and base_sha != raw_sha:
            supplier = "UNKNOWN(baseline!=raw388 and no layer)"

        # raw C# note message multiset
        raw_msgs = collections.Counter(unescape_cs(m) for m in CS_NOTE_RE.findall(raw_text))
        base_msgs = collections.Counter(unescape_cs(m) for m in CS_NOTE_RE.findall(base_text))

        # IL dump
        dump_path = W / "il" / dump_name
        methods = parse_il.parse_il(dump_path)
        il_sum = parse_il.summarize(methods)
        il_msgs = collections.Counter(n["msg"] for m in methods for n in m["notes"] if n["msg"])
        missing_from_raw = il_msgs - raw_msgs
        extra_in_raw = raw_msgs - il_msgs

        # ilspy_all fresh decompile
        ia_p = Path(args.ilspy_all) / ilspy_rel
        ia_text = read_text(ia_p)
        ia_bytes = ia_p.read_bytes()

        def il_key_is_generated(key):
            owner, name = key.split("::", 1)
            return ("<" in owner or "d__" in owner or "<" in name or ">" in name)

        def il_subset(ms):
            cats = collections.Counter()
            addrs = set()
            calls = 0
            for m in ms:
                calls += m["note_count"]
                cats.update(n["cat"] for n in m["notes"])
                addrs.update(n["addr"] for n in m["notes"] if n["addr"])
            return {"methods": len(ms), "note_calls": calls,
                    "categories": dict(cats.most_common()),
                    "addresses": sorted(addrs)}

        with_notes = [m for m in methods if m["note_count"]]
        gen_ms = [m for m in with_notes if il_key_is_generated(m["key"])]
        game_ms = [m for m in with_notes if not il_key_is_generated(m["key"])]
        reset_ms = [m for m in with_notes if m["key"].endswith("System.Collections.IEnumerator.Reset")]
        reset_addr_uses = collections.Counter(
            n["addr"] for m in reset_ms for n in m["notes"] if n["addr"])
        all_addr_uses = collections.Counter(
            n["addr"] for m in methods for n in m["notes"] if n["addr"])
        reset_only_addrs = sorted(
            a for a, c in reset_addr_uses.items() if c == all_addr_uses.get(a, 0))

        entry = {
            "rel": rel,
            "short": short,
            "type": typename,
            "raw388": {
                "sha256": raw_sha, "bytes": raw_p.stat().st_size,
                "lines": raw_text.count("\n") + 1,
                "markers": marker_counts(raw_text),
                "note_calls_in_cs": sum(raw_msgs.values()),
                "distinct_note_messages": len(raw_msgs),
            },
            "baseline": {
                "supplier": supplier,
                "sha256": base_sha, "bytes": base_p.stat().st_size,
                "lines": base_text.count("\n") + 1,
                "same_as_raw388": base_sha == raw_sha,
                "markers": marker_counts(base_text),
                "note_calls_in_cs": sum(base_msgs.values()),
                "compile_errors": compile_after["per_file_errors"].get(rel, 0),
                "compile_markers": compile_after["per_file_markers"].get(rel, 0),
                "compile_hard_markers": compile_after.get("per_file_hard_markers", {}).get(rel, 0),
            },
            "layer_hits": [{"layer": n, "equals_raw388": s} for n, s in hits],
            "generated_vs_game_code": {
                "compiler_generated_methods_with_notes": il_subset(gen_ms),
                "game_code_methods_with_notes": il_subset(game_ms),
                "generated_Reset_methods": {
                    "methods": len(reset_ms),
                    "note_calls": sum(m["note_count"] for m in reset_ms),
                    "addresses": dict(reset_addr_uses.most_common()),
                    "addresses_used_only_in_Reset": reset_only_addrs,
                },
                "rule": "generated if IL key owner or method name contains < or > or owner contains d__",
                "game_code_top_methods": [
                    {"key": m["key"], "notes": m["note_count"]}
                    for m in sorted(game_ms, key=lambda m: (-m["note_count"], m["key"]))[:12]
                ],
            },
            "il_dump": {
                "file": str(dump_path),
                "sha256": sha256_file(dump_path),
                "bytes": dump_path.stat().st_size,
                "summary": il_sum,
                "methods": [
                    {"key": m["key"], "notes": m["note_count"],
                     "il_instructions": m["il_instructions"],
                     "categories": dict(collections.Counter(n["cat"] for n in m["notes"]).most_common()),
                     "addresses": sorted({n["addr"] for n in m["notes"] if n["addr"]}),
                     "note_messages": dict(collections.Counter(n["msg"] for n in m["notes"]).most_common())}
                    for m in methods
                ],
            },
            "ilspy_all": {
                "file": str(ia_p),
                "sha256": sha256_bytes(ia_bytes),
                "bytes": len(ia_bytes),
                "lines": ia_text.count("\n") + 1,
                "markers": marker_counts(ia_text),
                "note_calls_in_cs": len(CS_NOTE_RE.findall(ia_text)),
            },
            "note_message_diff_il_vs_raw_cs": {
                "il_note_calls": sum(il_msgs.values()),
                "raw_cs_note_calls": sum(raw_msgs.values()),
                "missing_from_raw_cs": sum(missing_from_raw.values()),
                "missing_from_raw_cs_distinct": len(missing_from_raw),
                "missing_from_raw_cs_top": [
                    [k, v] for k, v in missing_from_raw.most_common(8)],
                "extra_in_raw_cs": sum(extra_in_raw.values()),
                "extra_in_raw_cs_top": [
                    [k, v] for k, v in extra_in_raw.most_common(8)],
            },
        }
        files_out[short] = entry
        for addr, info in il_sum["unresolved_addresses"].items():
            u = union_addrs[addr]
            if short not in u["files"]:
                u["files"].append(short)
            u["uses"] += info["uses"]
            for c, n in info["categories"].items():
                u["categories"][c] = u["categories"].get(c, 0) + n
            for m in methods:
                if any(n["addr"] == addr for n in m["notes"]):
                    u["methods"].setdefault(short, []).append(m["key"])

    union_sorted = {
        a: {"uses": union_addrs[a]["uses"], "files": union_addrs[a]["files"],
            "categories": union_addrs[a]["categories"],
            "methods": union_addrs[a]["methods"]}
        for a in sorted(union_addrs)
    }
    mnf_union = {}
    unl_union = {}
    for a, v in union_sorted.items():
        cats = v["categories"]
        if "Method not found @" in cats:
            mnf_union[a] = v
        if "Unmanaged memory load" in cats:
            unl_union[a] = v
    result = {
        "schema": "tam16-il-loss-audit/1",
        "generated_by": "agent-52 (tam16 helper) independent audit",
        "tool": "work/tam16/tools/audit_il_loss.py + parse_il.py",
        "inputs": {
            "assembly_csharp_dll": {
                "path": r"C:\taming\GameAssemblies\Assembly-CSharp.dll",
                "sha256": sha256_file(r"C:\taming\GameAssemblies\Assembly-CSharp.dll"),
                "bytes": Path(r"C:\taming\GameAssemblies\Assembly-CSharp.dll").stat().st_size,
            },
            "raw388_root": args.raw388,
            "ilspy_all_root": args.ilspy_all,
            "ilspycmd_version": "11.3.0.10298",
            "layer_order": [n for n, _ in LAYERS],
            "wave3_compile_after": {
                "errors": compile_after["errors"],
                "files_with_errors": compile_after["files_with_errors"],
                "files_zero_error_zero_markers": compile_after["files_zero_error_zero_markers"],
                "markers_total": sum(compile_after["per_file_markers"].values()),
                "hard_markers_total": compile_after.get("hard_markers_total", 0),
            },
        },
        "files": files_out,
        "union_unresolved_addresses": union_sorted,
        "union_unresolved_address_count": len(union_sorted),
        "method_not_found_address_union": {
            "count": len(mnf_union), "addresses": mnf_union},
        "unmanaged_load_address_union": {
            "count": len(unl_union), "addresses": unl_union},
    }
    out_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    # concise stdout summary
    for short, e in files_out.items():
        s = e["il_dump"]["summary"]
        print("===", short, "| baseline supplier:", e["baseline"]["supplier"],
              "| raw388 sha:", e["raw388"]["sha256"][:16],
              "| baseline sha:", e["baseline"]["sha256"][:16])
        print("  baseline compile: errors=%s markers=%s hard=%s | raw markers=%s | ilspy_all markers=%s" % (
            e["baseline"]["compile_errors"], e["baseline"]["compile_markers"],
            e["baseline"]["compile_hard_markers"], e["raw388"]["markers"]["total"],
            e["ilspy_all"]["markers"]["total"]))
        print("  IL: methods=%d with_note=%d note_calls=%d cats=%s" % (
            s["methods_total"], s["methods_with_note"], s["note_calls"],
            s["note_categories"]))
        d = e["note_message_diff_il_vs_raw_cs"]
        print("  IL-vs-raw CS notes: il=%d raw=%d missing=%d distinct=%d extra=%d" % (
            d["il_note_calls"], d["raw_cs_note_calls"], d["missing_from_raw_cs"],
            d["missing_from_raw_cs_distinct"], d["extra_in_raw_cs"]))
    print("union unresolved addresses:", len(union_sorted))
    print("wrote", out_path, out_path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
