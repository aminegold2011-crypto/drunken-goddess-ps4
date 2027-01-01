import json
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(r"C:\dgps4-a53")
REPO = ROOT / "work" / "wt_a53_final"
HELP = ROOT / "work" / "wt_a53_help"
BUILD = ROOT / "work" / "build_a53_final"
OUT = ROOT / "work" / "a53_r3" / "owner_final_evidence"
OUT.mkdir(parents=True, exist_ok=True)
EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
PY = sys.executable

results = []


def run(name, args, cwd=REPO, timeout=1200, env=None, append=False):
    t0 = time.time()
    e = os.environ.copy()
    if env:
        e.update(env)
    try:
        p = subprocess.run([str(a) for a in args], cwd=str(cwd), capture_output=True,
                           text=True, timeout=timeout, env=e, errors="replace")
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as exc:
        rc, out, err = -9, (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or ""), "TIMEOUT"
    txt = (f"cmd: {' '.join(str(a) for a in args)}\ncwd: {cwd}\nrc: {rc}\n"
           f"elapsed: {time.time()-t0:.1f}s\n--- stdout ---\n{out}\n--- stderr ---\n{err}\n")
    mode = "a" if append else "w"
    (OUT / f"{name}.txt").write_text(txt, encoding="utf-8") if not append else \
        (OUT / f"{name}.txt").open("a", encoding="utf-8").write(txt)
    results.append((name, rc, round(time.time() - t0, 1)))
    print(f"[{name}] rc={rc} ({time.time()-t0:.1f}s)", flush=True)
    return rc, out, err


def binp(name):
    return BUILD / "bin" / name


# 0. direct fresh traces
trace_exe = binp("dg_gameplay_session_trace.exe")
play_exe = binp("dg_playthrough.exe")
for d in ("p20_run1_out", "p20_run2_out"):
    (OUT / d).mkdir(parents=True, exist_ok=True)

rc, out, err = run("r15_fresh_run", [trace_exe, "full_round"], cwd=BUILD)
(OUT / "r15_fresh.txt").write_text(out, encoding="utf-8")

run("r15_seed12345_run", [trace_exe, "full_round", "--seed", "12345"], cwd=BUILD)

run("p20_run1", [play_exe, "--repo-root", REPO, "--out", OUT / "p20_run1_out",
                 "--trace", OUT / "p20_run1_trace.jsonl", "--summary", OUT / "p20_run1_summary.json"])
run("p20_run2", [play_exe, "--repo-root", REPO, "--out", OUT / "p20_run2_out",
                 "--trace", OUT / "p20_run2_trace.jsonl", "--summary", OUT / "p20_run2_summary.json"])

# 1. freshness audit (my tool on help tree, root=final tree)
run("freshness_audit", [PY, HELP / "tools/parity/fix12_agent53_freshness_audit.py",
                        "--root", REPO, "--build-dir", BUILD, "--out", OUT / "freshness_audit.json",
                        "--work", ROOT / "work/a53_r3/freshness_work"])

# 2. ctest + session tests
run("ctest", ["ctest", "--test-dir", BUILD, "-j", "4", "--output-on-failure"], cwd=ROOT, timeout=900)
run("session_tests", [binp("dg_gameplay_session_tests.exe")])
run("scoring_tests", [binp("dg_scoring_tests.exe")])
run("overkill_bridge_tests", [binp("dg_fix12_agent51_overkill_bridge_tests.exe")])
run("saved_bridge_tests", [binp("dg_fix12_agent9_saved_progress_bridge_tests.exe")])
run("p16_agent47_scoring_facade_tests", [binp("dg_p16_agent47_scoring_facade_tests.exe")])

# 3. pin audit
run("pin_audit", [PY, "tools/parity/fix12_pin_consistency_audit.py", "--repo-root", ".",
                  "--build-dir", BUILD, "--json-out", OUT / "pin_audit.json"])

# 4. p20 tools on committed trace + fresh traces
committed = "analysis/parity/p20_full_playthrough.trace.jsonl"
golden = "analysis/parity/p20_trace_golden.json"
run("p20_trace_validate", [PY, "tools/parity/p20_trace_tool.py", "validate", "--trace", committed])
run("p20_check_golden", [PY, "tools/parity/p20_trace_tool.py", "check-golden", "--trace", committed, "--golden", golden])
run("p20_determinism", [PY, "tools/parity/p20_trace_tool.py", "determinism",
                        "--trace", OUT / "p20_run1_trace.jsonl", "--trace", OUT / "p20_run2_trace.jsonl",
                        "--trace", committed])
run("p20_run_parity_validate", [PY, "tools/parity/run_parity.py", "validate", "--trace", committed])
run("p20_agent31_check", [PY, "tools/parity/p20_agent31_acceptance.py", "check", "--trace", committed])
run("p20_agent31_check_golden", [PY, "tools/parity/p20_agent31_acceptance.py", "check-golden",
                                 "--trace", committed, "--golden", golden])
run("p20_agent47_scoring", [PY, "tools/parity/p20_agent47_scoring_flow_audit.py", "--trace", committed])
run("p20_agent9_host", [PY, "tools/parity/p20_agent9_host_integration_check.py", "--repo", ".", "--playthrough-exe", play_exe,
                        "--boot-harness-exe", binp("dg_boot_harness_cli.exe"), "--work-dir", ROOT / "work/a53_r3/a9_host_work",
                        "--out", OUT / "p20_agent9_host_integration.json", "--build-dir", BUILD])
run("p20_reference_flow", [PY, "tools/parity/p20_agent21_reference_flow/run_reference_flow.py", "--repo-root", ".",
                           "--build-dir", BUILD, "--work-dir", ROOT / "work/a53_r3/ref_flow_work",
                           "--output", OUT / "reference_flow_trace.jsonl",
                           "--evidence", OUT / "reference_flow_evidence.json"])
run("p20_av_cue_check", [PY, "tools/parity/p20_build_av_cue_table.py", "--check"])

# 5. gameplay/parity audits
run("p07_validate_exe", [PY, "tools/gameplay/p07_validate.py", "--exe", EXE])
run("par03_boundary", [PY, "tools/parity/par03_boundary_audit.py", "--vectors", "analysis/parity/par03_boundary_vectors.json",
                       "--harness", binp("dg_p16_agent5_scoring_conformance.exe"), "--out", OUT / "par03_boundary.json"])
run("par03_independent_exe", [PY, "tools/parity/par03_independent_exe_audit.py", "--exe", EXE, "--candidate-root", ".",
                              "--data-dir", "analysis/gameplay/extracted/data", "--out", OUT / "par03_independent_exe.json"])
run("a43_conformance", [PY, "tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py",
                        "--probe-results", "reports/evidence/fix12/agent43/cpp_probe43_results.json",
                        "--harness", binp("dg_p16_agent5_scoring_conformance.exe"),
                        "--exe", EXE, "--out", OUT / "a43_conformance.json"])
run("a53_polarity", [PY, "tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py", "--repo", ".",
                     "--exe", EXE, "--json-out", OUT / "a53_polarity.json"])
run("a52_bridge", [PY, "tools/parity/fix12a_agent52_polarity_bridge_audit.py", "--repo-root", ".",
                   "--out", OUT / "a52_bridge.json"])
run("a6_order", [PY, "tools/parity/fix12_agent6_coin_flow_order_audit.py", "--repo", ".",
                 "--json", OUT / "a6_order.json"])
run("a19_order", [PY, "tools/parity/fix12a_agent19_result_command_audit.py", "--repo", ".",
                  "--scripts-json", "analysis/gameplay/event_scripts_decoded.json",
                  "--trace", OUT / "r15_fresh.txt", "--json-out", OUT / "a19_order.json"])
run("a56_restart", [PY, "tools/gameplay/fix12a_agent56_restart_audit.py", "--exe", EXE, "--repo", ".",
                    "--json"])
run("a57_overkill_exe", [PY, "tools/parity/fix12_agent57_overkill_exe_audit.py", "--exe", EXE,
                         "--json-out", OUT / "a57_overkill_exe.json"])
run("a57_overkill_branch", [PY, "tools/parity/fix12_agent57_overkill_branch_audit.py",
                            "--scripts-json", "analysis/gameplay/event_scripts_decoded.json",
                            "--json-out", OUT / "a57_overkill_branch.json"])
run("a9_saved_progress", [PY, "tools/parity/fix12_agent9_save_load_f2_f7_audit.py", "--repo-root", ".",
                          "--build-dir", BUILD, "--work-dir", ROOT / "work/a53_r3/a9_work",
                          "--out", OUT / "a9_saved_progress.json"])

# fixed a28 audit runs from help worktree (identical source + patched tool)
run("a28_abort_fixed", [PY, "tools/gameplay/fix12a_agent28_abort_callback_audit.py",
                        "--json", OUT / "a28_abort_audit_fixed.json"], cwd=HELP)

# 6. lifecycle probe
run("lifecycle_probe_run", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            REPO / "tools/gameplay/fix12_lifecycle_probe/run_probe.ps1",
                            "-BuildDir", BUILD, "-CandidateRoot", REPO,
                            "-OutJson", OUT / "lifecycle_probe_a23.json",
                            "-WorkDir", ROOT / "work/a53_r3/lifecycle_work"], cwd=REPO, timeout=600)

# 7. parity python unittest (with build dir env for non-skipped checks)
run("parity_unittest", [PY, "-m", "unittest", "discover", "-s", "tests/parity", "-p", "test_*.py"],
    cwd=REPO, timeout=1200, env={"DG_P20_21_BUILD_DIR": str(BUILD), "DG_BUILD_DIR": str(BUILD)})

(OUT / "run_summary.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
print("DONE")
for n, rc, el in results:
    print(f"{n:28s} rc={rc} {el}s")
