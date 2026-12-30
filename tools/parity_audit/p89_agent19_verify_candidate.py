#!/usr/bin/env python3
"""Independent verifier for p89 candidate tree (agent-19 helper).

Stdlib-only, read-only checks against a candidate worktree that is expected to
contain the p14 golden parity harness (agent-44/p20 @ 486a7c4), the original
golden ingestion (agent-1/help-p20 @ b5b265c6) with the 3 add-golden commands
applied, and optionally additional owner artifacts.

It verifies, without importing tools.parity:
  * local original-cache shipping exe sha256/bytes (and pak hashes/sizes)
  * agent-19 fresh real-original capture bundle integrity (trace/env/plan/shots)
  * candidate manifest sha256/entries/counts and the 3 original golden hashes
    + headers (schema/source/original_exe_sha256/tick_rate)
  * p14 importer `check`, `validate-manifest --json`
  * unittest tests.parity.test_import_original_capture and test_parity
  * `gate --require-original --host-smoke --host-binary <dg_runtime>` when a
    build dir is given (rc/pass/entries/loaded_only/host-smoke sha)
  * optional owner-capture / parity-report artifacts present under analysis/parity

Exit code 0 only if every required check passes. Known/failing checks are
reported explicitly (never masked).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_BYTES = 151393064
EXPECTED_MANIFEST_SHA256 = "accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400"
EXPECTED_HOST_SMOKE_SHA256 = "dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d"
EXPECTED_ORIGINALS = {
    "p02.full_flow": ("703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5", 27434, 178, "originals/p02/p02.full_flow.jsonl"),
    "p49.boot_title": ("9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23", 6920, 32, "originals/p49/p49.boot_title.jsonl"),
    "p49.late_flow": ("48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745", 17896, 106, "originals/p49/p49.late_flow.jsonl"),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class Checks:
    def __init__(self):
        self.sections = []
        self.failures = []

    def section(self, name: str):
        sec = {"name": name, "checks": []}
        self.sections.append(sec)
        return sec

    def check(self, sec, label: str, ok: bool, detail=""):
        sec["checks"].append({"label": label, "ok": bool(ok), "detail": str(detail)})
        if not ok:
            self.failures.append(f"{sec['name']}:{label}: {detail}")
        return bool(ok)

    def ok(self) -> bool:
        return not self.failures


def run(cmd, cwd, timeout=300):
    p = subprocess.run([str(c) for c in cmd], cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout or "", p.stderr or ""


def parse_unittest(out: str):
    m = re.search(r"Ran (\d+) tests? in", out)
    ran = int(m.group(1)) if m else None
    ok = bool(re.search(r"^OK\b", out, re.M))
    failed = re.search(r"failures=(\d+)", out)
    errors = re.search(r"errors=(\d+)", out)
    skipped = re.search(r"skipped=(\d+)", out)
    return {
        "ran": ran, "ok": ok,
        "failures": int(failed.group(1)) if failed else 0,
        "errors": int(errors.group(1)) if errors else 0,
        "skipped": int(skipped.group(1)) if skipped else 0,
    }


def png_dims(data: bytes):
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--build-dir", default="")
    ap.add_argument("--capture-bundle", default="")
    ap.add_argument("--capture-raw-dir", default="",
                    help="optional dir holding the raw 13 PNGs (same names) to re-verify against committed hashes")
    ap.add_argument("--cache-exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--expect-manifest-sha", default=EXPECTED_MANIFEST_SHA256)
    ap.add_argument("--skip-gate", action="store_true")
    ap.add_argument("--skip-unittests", action="store_true")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    c = Checks()
    ev = {"schema": "p89-agent19-independent-verification-v1", "repo": str(repo),
          "build_dir": str(Path(args.build_dir).resolve()) if args.build_dir else None,
          "capture_bundle": str(Path(args.capture_bundle).resolve()) if args.capture_bundle else None}

    # 1. original cache
    sec = c.section("exe:shipping-cache")
    exe = Path(args.cache_exe)
    if exe.exists():
        esha = sha256_file(exe)
        ebytes = exe.stat().st_size
        c.check(sec, "exe_sha256", esha == EXPECTED_EXE_SHA256, esha)
        c.check(sec, "exe_bytes", ebytes == EXPECTED_EXE_BYTES, ebytes)
        ev["exe"] = {"path": str(exe), "sha256": esha, "bytes": ebytes}
        paks = exe.parent.parent.parent / "Content" / "Paks"
        pak_info = {}
        for name in ("PUKEY_GODDESS_SHOT_TRICK-Windows.utoc", "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas", "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"):
            p = paks / name
            if p.exists():
                d = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
                pak_info[name] = d
                c.check(sec, f"pak:{name}:bytes", d["bytes"] > 0, d["bytes"])
            else:
                c.check(sec, f"pak:{name}:exists", False, str(p))
        ev["exe"]["paks"] = pak_info
    else:
        c.check(sec, "exe_exists", False, str(exe))

    # 2. agent-19 capture bundle (optional argument)
    if args.capture_bundle:
        sec = c.section("capture:a19-fresh-original")
        b = Path(args.capture_bundle)
        sp = b / "summary.json"
        if c.check(sec, "summary_exists", sp.exists(), str(sp)):
            summary = json.loads(sp.read_text(encoding="utf-8"))
            ev["capture_summary"] = {"sha256": sha256_file(sp), "bytes": sp.stat().st_size,
                                     "shot_count": summary.get("shot_count"),
                                     "trace_sha256": summary.get("trace", {}).get("sha256"),
                                     "host": summary.get("host"), "exe_sha256": summary.get("exe_sha256"),
                                     "comparison": summary.get("comparison_vs_p49_boot_title")}
            c.check(sec, "exe_sha256_pinned", summary.get("exe_sha256") == EXPECTED_EXE_SHA256, summary.get("exe_sha256"))
            tr = b / "trace.jsonl"
            if c.check(sec, "trace_exists", tr.exists(), str(tr)):
                tb = tr.read_bytes()
                c.check(sec, "trace_no_cr", b"\r" not in tb, "CR bytes present" if b"\r" in tb else "LF-only")
                c.check(sec, "trace_sha256", sha256_bytes(tb) == summary["trace"]["sha256"], sha256_bytes(tb))
                lines = [json.loads(l) for l in tb.decode("utf-8").splitlines() if l.strip()]
                c.check(sec, "trace_lines", len(lines) == summary["trace"]["lines"], len(lines))
                shots_recs = [r for r in lines if r.get("type") == "screenshot"]
                c.check(sec, "trace_screenshots", len(shots_recs) == 13, len(shots_recs))
                sess = [r for r in lines if r.get("type") == "session_end"]
                c.check(sec, "session_end_ok", bool(sess) and sess[0].get("status") == "ok" and sess[0].get("shots") == 13,
                        sess[0] if sess else "missing")
                sess_start = [r for r in lines if r.get("type") == "session_start"]
                c.check(sec, "session_start_exe_sha", bool(sess_start) and sess_start[0].get("exe_sha256") == EXPECTED_EXE_SHA256,
                        sess_start[0].get("exe_sha256") if sess_start else "missing")
            envp = b / "env.json"
            if c.check(sec, "env_exists", envp.exists(), str(envp)):
                eb = envp.read_bytes()
                c.check(sec, "env_sha256", sha256_bytes(eb) == summary["env"]["sha256"], sha256_bytes(eb))
                env = json.loads(eb.decode("utf-8"))
                c.check(sec, "env_exe_sha256", env.get("exe_sha256") == EXPECTED_EXE_SHA256, env.get("exe_sha256"))
                c.check(sec, "env_capture_method_screen_fresh", env.get("capture_method") == "screen" and env.get("fresh_userdata") is True,
                        f"{env.get('capture_method')}/{env.get('fresh_userdata')}")
            planp = b / summary["scenario"]["file"]
            if c.check(sec, "scenario_exists", planp.exists(), str(planp)):
                pb = planp.read_bytes()
                c.check(sec, "scenario_sha256", sha256_bytes(pb) == summary["scenario"]["sha256"], sha256_bytes(pb))
            a1p = b / summary["attempt1"]["trace_file"]
            if c.check(sec, "attempt1_trace_exists", a1p.exists(), str(a1p)):
                c.check(sec, "attempt1_sha256", sha256_file(a1p) == summary["attempt1"]["sha256"], sha256_file(a1p))
            shots = summary.get("shots", [])
            c.check(sec, "shot_count_13", len(shots) == 13, len(shots))
            all_shots_ok = True
            total = 0
            raw_dir = Path(args.capture_raw_dir) if args.capture_raw_dir else None
            raw_checked = 0
            for s in shots:
                hp = b / s["sha256_file"]
                ok = hp.exists()
                if ok:
                    side = hp.read_text(encoding="utf-8").split()[0]
                    ok = (side == s["png_sha256"] and s.get("raw_png_committed") is False
                          and s.get("dims") == [960, 540]
                          and not (b / "shots" / (s["raw_name"] + ".b64")).exists())
                    total += s["png_bytes"]
                    if ok and raw_dir is not None:
                        rp = raw_dir / s["raw_name"]
                        ok = rp.exists()
                        if ok:
                            raw = rp.read_bytes()
                            ok = (sha256_bytes(raw) == s["png_sha256"]
                                  and len(raw) == s["png_bytes"] and png_dims(raw) == (960, 540))
                            raw_checked += 1
                if not ok:
                    all_shots_ok = False
                    c.check(sec, f"shot:{s['raw_name']}", False, "sidecar/sha/bytes/dims mismatch")
            c.check(sec, "all_13_shots_sidecar_sha_dims_no_raw_png_committed", all_shots_ok,
                    "13/13 verified" + (f" (+{raw_checked} raw PNGs rehashed)" if raw_dir is not None else ""))
            if raw_dir is not None:
                c.check(sec, "raw_pngs_rehashed_13", raw_checked == 13, raw_checked)
            c.check(sec, "total_png_bytes", total == summary["total_png_bytes"], total)
            comp = summary.get("comparison_vs_p49_boot_title", {})
            c.check(sec, "fresh_sig_mad_within_4.5", comp.get("max_luma_sig_mad", 999) <= 4.5,
                    comp.get("max_luma_sig_mad"))
            cfs = summary.get("committed_files_sha256", {})
            cfs_bad = []
            for rel, expected in cfs.items():
                fp = b / rel
                if not fp.exists() or sha256_file(fp) != expected:
                    cfs_bad.append(rel)
            c.check(sec, "committed_files_sha256_map", bool(cfs) and not cfs_bad,
                    f"{len(cfs)} files" if not cfs_bad else f"mismatch={cfs_bad}")
            ev["capture_checks"] = {"shots": len(shots), "total_png_bytes": total,
                                    "max_luma_sig_mad": comp.get("max_luma_sig_mad"),
                                    "raw_checked": raw_checked}

    # 3. candidate tree static (p14 + originals + manifest)
    sec = c.section("tree:p14-originals-manifest")
    manifest_path = repo / "tools" / "parity" / "goldens" / "manifest.json"
    required = [
        "tools/parity/run_parity.py", "tools/parity/schema.py", "tools/parity/goldens.py",
        "tools/parity/import_original_capture.py", "tools/parity/README.md",
        "tests/parity/test_import_original_capture.py", "tests/parity/test_parity.py",
        "tools/rev/capture/p49_capture.py", "tools/rev/capture/p49_evidence.py",
        "tools/rev/capture/scenarios/boot_title.json", "tools/rev/capture/sigs/boot_title.json",
        "analysis/rev/captures/p49/boot_title/manifest.json", "analysis/rev/captures/p49/boot_title/trace.jsonl",
        "analysis/rev/captures/golden_manifest.json", "analysis/rev/captures/trace.jsonl",
    ]
    missing = [r for r in required if not (repo / r).exists()]
    c.check(sec, "p14_plus_originals_files_present", not missing, "missing=" + ",".join(missing) if missing else f"{len(required)} present")
    if manifest_path.exists():
        msha = sha256_file(manifest_path)
        c.check(sec, "manifest_sha256", msha == args.expect_manifest_sha, msha)
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = man.get("entries", [])
        ev["manifest"] = {"sha256": msha, "bytes": manifest_path.stat().st_size, "entries": len(entries)}
        c.check(sec, "entries_total_9", len(entries) == 9, len(entries))
        by_id = {e["id"]: e for e in entries}
        synth = [e for e in entries if e.get("source") == "synthetic"]
        orig = [e for e in entries if e.get("source") == "original"]
        c.check(sec, "sources_3_original_6_synthetic", len(orig) == 3 and len(synth) == 6, f"orig={len(orig)} synth={len(synth)}")
        c.check(sec, "total_records_446", sum(e.get("records", 0) for e in entries) == 446, sum(e.get("records", 0) for e in entries))
        c.check(sec, "synthetic_all_gate_true_with_replay", all(e.get("gate") is True and e.get("replay") for e in synth),
                "ok" if all(e.get("gate") is True and e.get("replay") for e in synth) else "synthetic entry missing gate/replay")
        c.check(sec, "original_all_gate_false_with_reason", all(e.get("gate") is False and e.get("gate_reason") for e in orig),
                "ok" if all(e.get("gate") is False and e.get("gate_reason") for e in orig) else "original entry malformed")
        for oid, (osha, obytes, orecs, opath) in EXPECTED_ORIGINALS.items():
            e = by_id.get(oid)
            if not c.check(sec, f"orig:{oid}:in_manifest", bool(e), oid):
                continue
            ok = (e.get("sha256") == osha and e.get("bytes") == obytes and e.get("records") == orecs
                  and e.get("path") == opath and e.get("source") == "original" and e.get("gate") is False)
            c.check(sec, f"orig:{oid}:manifest_fields", ok, f"sha={e.get('sha256','')[:16]} bytes={e.get('bytes')} recs={e.get('records')}")
            gp = repo / "tools" / "parity" / "goldens" / opath
            if c.check(sec, f"orig:{oid}:file_exists", gp.exists(), str(gp)):
                gb = gp.read_bytes()
                c.check(sec, f"orig:{oid}:sha_bytes", sha256_bytes(gb) == osha and len(gb) == obytes, f"{len(gb)}B {sha256_bytes(gb)[:16]}")
                glines = [l for l in gb.decode("utf-8").splitlines() if l.strip()]
                c.check(sec, f"orig:{oid}:records", len(glines) == orecs, len(glines))
                c.check(sec, f"orig:{oid}:no_cr", b"\r" not in gb, "LF-only" if b"\r" not in gb else "CR present")
                hdr = json.loads(glines[0])
                hdr_ok = (hdr.get("schema") == "dg-parity-trace-v1" and hdr.get("source") == "original"
                          and hdr.get("original_exe_sha256") == EXPECTED_EXE_SHA256 and hdr.get("tick_rate") == 1000)
                c.check(sec, f"orig:{oid}:header", hdr_ok, f"schema={hdr.get('schema')} source={hdr.get('source')} tick_rate={hdr.get('tick_rate')}")

    # 4. importer check
    sec = c.section("importer:check")
    rc, out, err = run([sys.executable, "tools/parity/import_original_capture.py", "check"], repo, args.timeout)
    ok_lines = [l for l in out.splitlines() if l.startswith("OK ")]
    c.check(sec, "rc0", rc == 0, rc)
    c.check(sec, "3_ok_lines", len(ok_lines) == 3, len(ok_lines))
    c.check(sec, "result_pass", "RESULT PASS" in out, out.strip().splitlines()[-1] if out.strip() else err.strip())
    ev["importer_check"] = {"rc": rc, "lines": ok_lines, "tail": out.strip().splitlines()[-1] if out.strip() else ""}

    # 5. validate-manifest
    sec = c.section("parity:validate-manifest")
    rc, out, err = run([sys.executable, "tools/parity/run_parity.py", "validate-manifest", "--manifest", "tools/parity/goldens/manifest.json", "--json"], repo, args.timeout)
    c.check(sec, "rc0", rc == 0, rc)
    try:
        vm = json.loads(out)
    except Exception as e:  # noqa
        vm = {}
        c.check(sec, "json_parse", False, str(e))
    c.check(sec, "pass_true", vm.get("pass") is True, vm.get("pass"))
    c.check(sec, "sha256_matches", vm.get("sha256") == args.expect_manifest_sha, vm.get("sha256"))
    c.check(sec, "sources_orig3_synth6", (vm.get("sources") or {}).get("original") == 3 and (vm.get("sources") or {}).get("synthetic") == 6, vm.get("sources"))
    c.check(sec, "records_total_446", vm.get("records_total") == 446, vm.get("records_total"))
    c.check(sec, "coverage_gaps_empty", vm.get("coverage_gaps") in ([], None), vm.get("coverage_gaps"))
    ev["validate_manifest"] = {k: vm.get(k) for k in ("pass", "sha256", "records_total", "sources", "coverage_gaps", "gate_entries")}

    # 6/7. unit tests
    tests_ev = {}
    if not args.skip_unittests:
        for mod, min_tests in (("tests.parity.test_import_original_capture", 11), ("tests.parity.test_parity", 54)):
            sec = c.section(f"unittest:{mod}")
            rc, out, err = run([sys.executable, "-m", "unittest", mod], repo, args.timeout)
            parsed = parse_unittest(out + "\n" + err)
            tests_ev[mod] = {"rc": rc, **parsed, "tail": (out + "\n" + err).strip().splitlines()[-3:]}
            c.check(sec, "rc0", rc == 0, f"rc={rc} parsed={parsed}")
            c.check(sec, "ran_at_least", (parsed["ran"] or 0) >= min_tests, parsed["ran"])
            c.check(sec, "ok", parsed["ok"] and parsed["failures"] == 0 and parsed["errors"] == 0, parsed)
    ev["unittests"] = tests_ev

    # 8. gate --require-original --host-smoke
    if not args.skip_gate and args.build_dir:
        sec = c.section("parity:gate-require-original-host-smoke")
        host = Path(args.build_dir) / "bin" / "dg_runtime.exe"
        if not host.exists() and (Path(args.build_dir) / "bin" / "dg_runtime").exists():
            host = Path(args.build_dir) / "bin" / "dg_runtime"
        if c.check(sec, "host_binary_exists", host.exists(), str(host)):
            with tempfile.TemporaryDirectory() as td:
                rep = Path(td) / "gate_report.json"
                cmd = [sys.executable, "tools/parity/run_parity.py", "gate",
                       "--manifest", "tools/parity/goldens/manifest.json", "--repo-root", ".",
                       "--host-binary", str(host), "--host-smoke", "--require-original",
                       "--report", str(rep), "--json"]
                rc, out, err = run(cmd, repo, args.timeout)
                c.check(sec, "rc0", rc == 0, rc)
                try:
                    g = json.loads(out)
                except Exception as e:  # noqa
                    g = {}
                    c.check(sec, "json_parse", False, str(e))
                c.check(sec, "pass_true", g.get("pass") is True, g.get("pass"))
                c.check(sec, "entries_total_9", g.get("entries_total") == 9, g.get("entries_total"))
                c.check(sec, "gate_6_of_6", g.get("gate_entries_passed") == 6 and g.get("gate_entries_failed") == 0,
                        f"{g.get('gate_entries_passed')}/{g.get('gate_entries_failed')}")
                c.check(sec, "loaded_only_3", g.get("loaded_only") == 3, g.get("loaded_only"))
                c.check(sec, "require_original_true", g.get("require_original") is True, g.get("require_original"))
                c.check(sec, "loaded_by_source", g.get("loaded_by_source") == {"original": 3, "synthetic": 6}, g.get("loaded_by_source"))
                c.check(sec, "coverage_ok", g.get("coverage_ok") is True and g.get("coverage_gaps") in ([], None), g.get("coverage_gaps"))
                hs = g.get("host_smoke") or {}
                c.check(sec, "host_smoke_pass_deterministic_sha", hs.get("pass") is True and hs.get("deterministic") is True and hs.get("sha256") == EXPECTED_HOST_SMOKE_SHA256,
                        f"pass={hs.get('pass')} det={hs.get('deterministic')} sha={hs.get('sha256')} ticks={hs.get('ticks')} records={hs.get('records')} screens={hs.get('screens')}")
                entries = g.get("entries") or []
                orig_status = {e.get("id"): (e.get("status"), e.get("gate")) for e in entries if e.get("source") == "original"}
                c.check(sec, "original_entries_loaded_nongate", len(orig_status) == 3 and all(v == ("loaded", False) for v in orig_status.values()), orig_status)
                ev["gate"] = {k: g.get(k) for k in ("pass", "entries_total", "gate_entries_passed", "gate_entries_failed", "loaded_only",
                                                    "require_original", "loaded_by_source", "coverage_ok", "coverage_gaps")}
                ev["gate"]["host_smoke"] = {k: hs.get(k) for k in ("pass", "deterministic", "sha256", "ticks", "records", "screens", "final_screen")}
                ev["gate"]["original_entries"] = orig_status
                ev["gate"]["report_sha256"] = sha256_file(rep) if rep.exists() else None

    # 9. owner p89 artifacts present in tree
    sec = c.section("owner:artifacts")
    p89_files = sorted(str(p.relative_to(repo)).replace("\\", "/") for p in (repo / "analysis" / "parity").rglob("*p89*")) if (repo / "analysis" / "parity").exists() else []
    p89_files += sorted(str(p.relative_to(repo)).replace("\\", "/") for p in (repo / "reports" / "tasks").glob("p89*")) if (repo / "reports" / "tasks").exists() else []
    ev["owner_artifacts"] = p89_files
    report_path = repo / "reports" / "tasks" / "p89.md"
    c.check(sec, "owner_report_present", report_path.exists(), "reports/tasks/p89.md")
    if report_path.exists():
        rt = report_path.read_text(encoding="utf-8", errors="replace")
        c.check(sec, "owner_report_size_sections_final",
                len(rt.encode("utf-8")) >= 900
                and all(h in rt for h in ("## Summary", "## Changes", "## Verification", "## Handoff"))
                and "- [ ]" not in rt,
                f"{len(rt.encode('utf-8'))} bytes")
        c.check(sec, "owner_report_truthful_numbers",
                all(tok in rt for tok in ("60/60", "17:01:59", "218 trace lines", "110,529", "3.4265",
                                          "ORIGINAL_PARITY_GAP", "0/6", "391d5b3f", "87b37869")),
                "60/60, 17:01:59, 218, 110529, 3.4265, ORIGINAL_PARITY_GAP, 0/6, hashes")
    live_path = repo / "analysis" / "parity" / "p89_live_original_capture_a34.json"
    live_trace_path = repo / "analysis" / "parity" / "p89_live_capture_a34" / "trace.jsonl"
    c.check(sec, "owner_live_capture_artifact_present", live_path.exists() and live_trace_path.exists(),
            [str(live_path.name), str(live_trace_path.name)])
    if live_path.exists():
        try:
            live = json.loads(live_path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa
            live = {}
            c.check(sec, "owner_live_json_parse", False, str(e))
        c.check(sec, "owner_live_ok_checks_13shots_218lines_110529ms",
                live.get("ok") is True and live.get("checks_passed") == live.get("checks_total")
                and (live.get("checks_total") or 0) >= 23
                and len(live.get("screenshots") or []) == 13
                and (live.get("run") or {}).get("elapsed_ms") == 110529
                and (live.get("semantic_vs_committed_p49_boot_title") or {}).get("fresh_trace_lines") == 218,
                f"ok={live.get('ok')} checks={live.get('checks_passed')}/{live.get('checks_total')} shots={len(live.get('screenshots') or [])}")
        c.check(sec, "owner_live_mad_thresholds",
                (live.get("max_ref_sig_mad") or 99) <= 6 and abs((live.get("max_ref_sig_mad") or 0) - 3.4265) < 1e-9
                and abs((live.get("max_sig_wait_mad") or 0) - 3.769) < 1e-9,
                f"max_ref_sig_mad={live.get('max_ref_sig_mad')} max_sig_wait_mad={live.get('max_sig_wait_mad')}")
        sem = live.get("semantic_vs_committed_p49_boot_title") or {}
        c.check(sec, "owner_live_semantic_flags",
                sem.get("input_sequence_equal") is True and sem.get("step_op_sequence_equal") is True
                and sem.get("screenshot_tag_sequence_equal") is True and sem.get("screenshot_state_sequence_equal") is True
                and sem.get("record_type_counts_equal_excluding_poll") is True and sem.get("poll_count_delta") == 2
                and sem.get("all_png_sha256_differ") is True and sem.get("committed_trace_lines") == 216,
                {k: sem.get(k) for k in ("input_sequence_equal", "step_op_sequence_equal",
                                         "screenshot_tag_sequence_equal", "record_type_counts_equal_excluding_poll",
                                         "poll_count_delta", "all_png_sha256_differ")})
        arts = live.get("artifacts") or {}
        bad_arts = []
        for name in ("trace.jsonl", "env.json", "run_config.json", "agent_done.json", "bundle_verify.json"):
            meta = arts.get(name) or {}
            fp = repo / str(meta.get("path", ""))
            if not (meta and fp.is_file() and fp.stat().st_size == meta.get("bytes")
                    and sha256_file(fp) == meta.get("sha256")):
                bad_arts.append(name)
        c.check(sec, "owner_live_artifact_hashes_match_committed", not bad_arts,
                {k: (v.get("sha256", "")[:16], v.get("bytes")) for k, v in arts.items()} if not bad_arts else bad_arts)
        if live_trace_path.exists():
            lines = live_trace_path.read_text(encoding="utf-8").splitlines()
            types = {}
            for ln in lines:
                try:
                    t = json.loads(ln).get("type")
                except Exception:  # noqa
                    t = None
                types[t] = types.get(t, 0) + 1
            c.check(sec, "owner_live_committed_trace_218_lines_13_shots_11_inputs",
                    len(lines) == 218 and types.get("screenshot") == 13 and types.get("input") == 11
                    and types.get("step_begin") == 51 and sha256_file(live_trace_path) == "22315cab9b30e600e844917963bd0f4337da817ec3a046e6b640d46350db17b0",
                    f"lines={len(lines)} types={dict(sorted(types.items()))}")

    port_path = repo / "analysis" / "parity" / "p89_port_vs_original.json"
    c.check(sec, "owner_port_vs_original_present", port_path.exists(), "analysis/parity/p89_port_vs_original.json")
    if port_path.exists():
        try:
            pv = json.loads(port_path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa
            pv = {}
            c.check(sec, "owner_port_vs_json_parse", False, str(e))
        de = pv.get("diffs_exact") or {}
        dr = pv.get("diffs_runtime") or {}
        sc = pv.get("semantic_comparison") or {}
        cg = pv.get("coverage_gaps") or {}
        all_diff_fail = all(r.get("pass") is False for r in (de.get("results") or []) + (dr.get("results") or []))
        c.check(sec, "owner_port_vs_verdict_gap_0of6",
                pv.get("verdict") == "ORIGINAL_PARITY_GAP"
                and de.get("passed") == 0 and de.get("failed") == 6 and de.get("total") == 6
                and dr.get("passed") == 0 and dr.get("failed") == 6 and dr.get("total") == 6
                and sc.get("semantic_matches") == 0 and sc.get("total_pairs") == 6
                and sc.get("input_key_sequence_equal_pairs") == 1 and sc.get("state_screen_sequence_equal_pairs") == 0
                and len(de.get("results") or []) == 6 and len(dr.get("results") or []) == 6 and all_diff_fail,
                f"verdict={pv.get('verdict')} exact={de.get('passed')}/{de.get('total')} runtime={dr.get('passed')}/{dr.get('total')} semantic={sc.get('semantic_matches')}/{sc.get('total_pairs')}")
        c.check(sec, "owner_port_vs_coverage_gaps",
                cg.get("original_screenshot_records") == 66 and cg.get("port_screenshot_records") == 0
                and cg.get("port_screens_union") == ["boot", "gameplay", "title"]
                and cg.get("missing_port_screens") == ["bar_round", "cutscene", "load", "menu", "pause", "result", "search", "settings"],
                cg)
        expected_traces = {
            "p89.port.p49_boot_title": ("ba36a83fbfe8050ade8864b30d51ecac4d06a736e1bdd7c9d8a31752bf025e54", 60),
            "p89.port.p02_full_flow": ("98948815db35c5d7f240412667225a3fc6bdead50dcc44bd0fca288695054659", 60),
        }
        replays = pv.get("port_replays") or []
        tr_ok = len(replays) == 2
        for r in replays:
            exp = expected_traces.get(r.get("id"))
            if not exp:
                tr_ok = False
                continue
            tp = repo / "analysis" / "parity" / "p89_port_traces" / f"{r.get('id')}.jsonl"
            sp = repo / "analysis" / "parity" / "p89_port_replays" / f"{r.get('id')}.replay.json"
            if not (tp.is_file() and sha256_file(tp) == exp[0]
                    and len(tp.read_text(encoding="utf-8").splitlines()) == exp[1]
                    and sp.is_file() and sha256_file(sp) == r.get("spec_sha256")
                    and r.get("trace_sha256") == exp[0] and r.get("second_run_sha256") == exp[0]
                    and r.get("records") == exp[1]
                    and r.get("deterministic_replay") is True):
                tr_ok = False
        c.check(sec, "owner_port_traces_2x60_records_deterministic", tr_ok,
                [(r.get("id"), r.get("records"), str(r.get("trace_sha256"))[:16], r.get("deterministic_replay")) for r in replays])

    ev["sections"] = c.sections
    ev["failures"] = c.failures
    ev["verdict"] = "PASS" if c.ok() else "FAIL"
    total = sum(len(s["checks"]) for s in c.sections)
    passed = sum(1 for s in c.sections for k in s["checks"] if k["ok"])
    ev["checks_total"] = total
    ev["checks_passed"] = passed
    for s in c.sections:
        ps = sum(1 for k in s["checks"] if k["ok"])
        print(f"{'PASS' if ps == len(s['checks']) else 'FAIL'} {s['name']}: {ps}/{len(s['checks'])} checks")
        for k in s["checks"]:
            if not k["ok"]:
                print(f"  FAIL {k['label']}: {k['detail']}")
    print(f"RESULT {ev['verdict']} sections={len(c.sections)} checks={total} passed={passed} failed={total - passed}")
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(ev, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print("wrote", args.json_out)
    return 0 if ev["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
