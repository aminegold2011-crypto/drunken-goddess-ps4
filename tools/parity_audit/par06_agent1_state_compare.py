#!/usr/bin/env python3
"""par06 P06-B helper (agent-1): compare p20 host playthrough state sequence
against committed original reference traces/goldens and the p89 fresh original
capture evidence. Emits a deterministic JSON evidence record."""
import argparse
import hashlib
import json
import pathlib


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_trace(path):
    header = None
    summary = None
    records = []
    raw_lines = 0
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw_lines += 1
            r = json.loads(line)
            records.append(r)
            if r.get("type") == "header":
                header = r
            if r.get("type") == "summary":
                summary = r
    return header, records, summary, raw_lines


def trace_summary(path):
    header, records, summary, raw_lines = load_trace(path)
    counts = {}
    for r in records:
        t = r.get("type", "?")
        counts[t] = counts.get(t, 0) + 1
    states = [r for r in records if r.get("type") == "state"]
    runs = []
    for s in states:
        scr = s.get("screen")
        if runs and runs[-1]["screen"] == scr:
            runs[-1]["end_tick"] = s.get("tick")
            runs[-1]["state_count"] += 1
            runs[-1]["raw"].append(s.get("raw"))
        else:
            runs.append({
                "screen": scr,
                "start_tick": s.get("tick"),
                "end_tick": s.get("tick"),
                "state_count": 1,
                "raw": [s.get("raw")],
            })
    inputs = [r for r in records if r.get("type") == "input"]
    input_keys = [r.get("key") for r in inputs]
    screenshots = [r for r in records if r.get("type") == "screenshot"]
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "bytes": pathlib.Path(path).stat().st_size,
        "lines": raw_lines,
        "header": {
            "schema": header.get("schema"),
            "source": header.get("source"),
            "scenario": header.get("scenario"),
            "tick_rate": header.get("tick_rate"),
            "screens": header.get("screens"),
            "capture_tool": header.get("capture_tool"),
            "original_exe_sha256": header.get("original_exe_sha256"),
        },
        "record_counts": dict(sorted(counts.items())),
        "state_count": len(states),
        "state_screens": [s.get("screen") for s in states],
        "state_raws": [s.get("raw") for s in states],
        "screen_runs": runs,
        "run_screens": [r["screen"] for r in runs],
        "transitions": [[runs[i]["screen"], runs[i + 1]["screen"]] for i in range(len(runs) - 1)],
        "input_count": len(inputs),
        "input_keys": input_keys,
        "screenshot_count": len(screenshots),
        "summary_sha256": summary.get("sha256") if summary else None,
        "summary_records": summary.get("records") if summary else None,
    }


def lcs_len(a, b):
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b, 1):
            cur.append(prev[j - 1] + 1 if x == y else max(prev[j], cur[-1]))
        prev = cur
    return prev[-1]


def lcs_seq(a, b):
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            if a[i] == b[j]:
                dp[i][j] = 1 + dp[i + 1][j + 1]
            else:
                dp[i][j] = max(dp[i + 1][j], dp[i][j + 1])
    out = []
    i = j = 0
    while i < n and j < m:
        if a[i] == b[j]:
            out.append(a[i]); i += 1; j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True)
    ap.add_argument("--goldens-dir", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--live-original", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    port = trace_summary(pathlib.Path(args.port))
    gdir = pathlib.Path(args.goldens_dir)
    manifest = json.load(open(args.manifest, "r", encoding="utf-8-sig"))
    manifest_entries = {}
    for e in manifest.get("entries", []):
        manifest_entries[e.get("id")] = e

    golden_files = {
        "p02.full_flow": gdir / "p02" / "p02.full_flow.jsonl",
        "p49.boot_title": gdir / "p49" / "p49.boot_title.jsonl",
        "p49.late_flow": gdir / "p49" / "p49.late_flow.jsonl",
    }
    originals = {}
    comparisons = {}
    for gid, gpath in golden_files.items():
        if not gpath.exists():
            continue
        g = trace_summary(gpath)
        me = manifest_entries.get(gid, {})
        g["manifest_gate"] = me.get("gate")
        g["manifest_status"] = me.get("status")
        g["manifest_source"] = me.get("source")
        g["manifest_gate_reason"] = me.get("gate_reason")
        originals[gid] = g

        port_runs = port["run_screens"]
        orig_runs = g["run_screens"]
        port_set, orig_set = set(port_runs), set(orig_runs)
        port_trans = [tuple(t) for t in port["transitions"]]
        orig_trans = [tuple(t) for t in g["transitions"]]
        comparisons[gid] = {
            "original_gate": me.get("gate"),
            "original_status": me.get("status"),
            "original_source": g["header"]["source"],
            "original_tick_rate": g["header"]["tick_rate"],
            "port_tick_rate": port["header"]["tick_rate"],
            "state_screen_sequence_equal": port["state_screens"] == g["state_screens"],
            "screen_run_sequence_equal": port_runs == orig_runs,
            "lcs_state_screens": lcs_len(port["state_screens"], g["state_screens"]),
            "lcs_screen_runs": lcs_len(port_runs, orig_runs),
            "lcs_screen_runs_seq": lcs_seq(port_runs, orig_runs),
            "original_run_screens": orig_runs,
            "port_run_screens": port_runs,
            "missing_original_screens_not_entered_by_port": sorted(orig_set - port_set),
            "extra_port_screens_not_in_original": sorted(port_set - orig_set),
            "common_screens": sorted(orig_set & port_set),
            "original_transitions_missing_from_port": [list(t) for t in orig_trans if t not in port_trans],
            "extra_port_transitions": [list(t) for t in port_trans if t not in orig_trans],
            "common_transitions": [list(t) for t in sorted(set(orig_trans) & set(port_trans))],
            "raw_state_names_common": sorted(set(port["state_raws"]) & set(g["state_raws"])),
            "input_keys_equal": port["input_keys"] == g["input_keys"],
            "port_input_keys": port["input_keys"],
            "original_input_keys": g["input_keys"],
            "port_input_count": port["input_count"],
            "original_input_count": g["input_count"],
            "port_screenshot_records": port["screenshot_count"],
            "original_screenshot_records": g["screenshot_count"],
            "record_counts_equal": port["record_counts"] == g["record_counts"],
        }

    live = json.load(open(args.live_original, "r", encoding="utf-8-sig"))
    sem = live.get("semantic_vs_committed_p49_boot_title", {})
    live_info = {
        "schema": live.get("schema"),
        "ok": live.get("ok"),
        "checks_passed": live.get("checks_passed"),
        "checks_total": live.get("checks_total"),
        "summary": live.get("summary"),
        "exe_sha256": live.get("exe", {}).get("sha256_verified_on_disk"),
        "exe_bytes": live.get("exe", {}).get("bytes"),
        "screenshot_count": len(live.get("screenshots", [])),
        "screenshot_states": [s.get("state") for s in live.get("screenshots", [])],
        "semantic_vs_committed_p49_boot_title": {
            "input_count": sem.get("input_count"),
            "input_sequence_equal": sem.get("input_sequence_equal"),
            "screenshot_count": sem.get("screenshot_count"),
            "screenshot_state_sequence_equal": sem.get("screenshot_state_sequence_equal"),
            "screenshot_tag_sequence_equal": sem.get("screenshot_tag_sequence_equal"),
            "step_op_count": sem.get("step_op_count"),
            "step_op_sequence_equal": sem.get("step_op_sequence_equal"),
            "all_png_sha256_differ": sem.get("all_png_sha256_differ"),
            "committed_trace_sha256": sem.get("committed_trace_sha256"),
        },
        "limitations": live.get("limitations"),
    }

    # Input key comparison summary
    orig_key_multiset = {}
    for g in originals.values():
        for k in g["input_keys"]:
            orig_key_multiset[k] = orig_key_multiset.get(k, 0) + 1
    port_key_multiset = {}
    for k in port["input_keys"]:
        port_key_multiset[k] = port_key_multiset.get(k, 0) + 1

    out = {
        "schema": "par06-p06b-state-sequence-compare/1",
        "tool": "par06 P06-B helper agent-1 state_seq_compare.py",
        "port_p20": port,
        "originals": originals,
        "comparisons": comparisons,
        "live_original_capture": live_info,
        "input_key_multiset": {
            "port": port_key_multiset,
            "originals_combined": orig_key_multiset,
            "overlap_keys": sorted(set(port_key_multiset) & set(orig_key_multiset)),
        },
        "summary": {
            "port_state_records": port["state_count"],
            "port_screen_runs": len(port["run_screens"]),
            "original_goldens_compared": sorted(originals.keys()),
            "original_gate_flags": {k: v["manifest_gate"] for k, v in originals.items()},
            "any_original_trace_has_summary": any(o["summary_sha256"] for o in originals.values()),
            "any_original_trace_has_screenshot_digest_records": {
                k: o["screenshot_count"] for k, o in originals.items()
            },
            "verdict": "BLOCKED_ORIGINAL_PARITY_GAP",
            "rationale": (
                "Committed p02/p49 originals are reference-only (gate=false): curated WARP "
                "capture transcriptions at tick_rate 1000 with screenshot records, no audio/"
                "save records and no per-tick EventScript trace. The p20 host trace "
                "(tick_rate 60, 733 records) is a port composition using fixed stage tick "
                "bases, not one continuous state machine. State screen sequences differ: "
                "original has cutscene states absent from the port; port has gameplay/video/"
                "save stages and bar_round per-event states absent from the curated originals. "
                "Exact/state-sequence parity vs original runtime remains unproven (no live "
                "per-tick original capture exists in the corpus)."
            ),
        },
    }
    outpath = pathlib.Path(args.out)
    outpath.parent.mkdir(parents=True, exist_ok=True)
    outpath.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    print("PORT states=%d runs=%d screens=%s" % (port["state_count"], len(port["run_screens"]), ",".join(port["run_screens"])))
    for gid, c in comparisons.items():
        print("VS %-15s runs_equal=%s lcs_runs=%d missing_orig_screens=%s extra_port_screens=%s input_keys_equal=%s shots=%d/%d" % (
            gid, c["screen_run_sequence_equal"], c["lcs_screen_runs"],
            c["missing_original_screens_not_entered_by_port"], c["extra_port_screens_not_in_original"],
            c["input_keys_equal"], c["port_screenshot_records"], c["original_screenshot_records"]))
    print("OUT", outpath)


if __name__ == "__main__":
    main()
