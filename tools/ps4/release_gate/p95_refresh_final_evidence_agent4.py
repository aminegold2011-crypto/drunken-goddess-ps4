#!/usr/bin/env python3
"""p95 helper (agent-4): deterministic refresh of the final release-gate evidence bundle.

This tool re-runs the real host-side verification commands on the current
candidate tree and writes a complete, hash-anchored evidence bundle
(``components.json`` + ``evidence_manifest.json`` + fresh evidence files) that
``tools/ps4/release_gate/release_gate.py`` can evaluate.

Design rules:
  * Fail closed: a component is only PASS when the freshly executed command(s)
    backing it actually pass. No status is copied from a previous bundle and no
    PASS is claimed from a skipped command.
  * No stale reuse: the output directory is rebuilt from scratch (staged next to
    the target and swapped in only after every step has run).
  * External artifacts (published GitHub PKG/bundle re-download) and physical
    PS4 console runs cannot be re-created on this host; ``release_artifacts`` and
    ``p30_release`` stay BLOCKED unless real externally verified final-runtime
    artifact evidence exists (not fabricated here). ``parity_original`` is
    derived from the parity harness + port-vs-original comparison reports
    actually present on the candidate tree.
  * Intentional failures of diagnostic tools that encode expected pending
    hardware state (release_truth_gate exit 3, strict placeholder scan exit 1,
    first-person device evaluator negative baselines) are interpreted from
    their JSON output, not blindly mapped to exit 0.

Usage (from repo root, clean tree for the final run):
    python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py \
        --repo-root . --out-dir analysis/release_gate/final \
        --tree-label "final candidate"

Exit codes:
    0 = evidence bundle refreshed and written (component verdicts may still be
        BLOCKED/FAIL; run release_gate.py for the authoritative gate verdict)
    2 = refresh could not run / write a valid bundle (precondition, IO, or
        internal error)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

COMPONENTS_SCHEMA = "dgps4.p85.release-gate-components.v1"
MANIFEST_SCHEMA = "dgps4.p85.evidence-manifest.v1"
KNOWN_HYGIENE_FAILURES = {"repo-hygiene-tests", "repo-hygiene-audit"}
PY = sys.executable or "python"

ALL_IDS = [
    "host_build_tests",
    "release_artifacts",
    "parity_original",
    "no_placeholder",
    "device_evaluator_machinery",
    "signoff_truth",
    "release_pipeline",
    "p28_runtime",
    "p29_device_markers",
    "p30_release",
    "p31_hardware_attempt",
    "p34_performance",
    "docs_claims",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def sanitize(text: str, root: Path, extra: list[str] | None = None) -> str:
    out = text or ""
    for token in [str(root), root.as_posix()] + list(extra or []):
        if token:
            out = out.replace(token, ".")
    return out


def clip(text: str, limit: int = 400) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit] + "..."


class Runner:
    def __init__(self, root: Path, log: list[dict]):
        self.root = root
        self.log = log

    def run(self, name: str, argv: list[str], *, cwd: Path | None = None,
            timeout: int = 600, env: dict | None = None,
            sanitize_tokens: list[str] | None = None) -> dict:
        started = time.monotonic()
        rec = {
            "step": name,
            "argv": argv,
            "rc": None,
            "duration_s": None,
            "timeout_s": timeout,
            "error": None,
        }
        run_env = os.environ.copy()
        run_env.setdefault("PYTHONIOENCODING", "utf-8")
        if env:
            run_env.update(env)
        try:
            proc = subprocess.run(
                argv,
                cwd=str(cwd or self.root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=run_env,
            )
            rec["rc"] = proc.returncode
            out, err = proc.stdout or "", proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            rec["rc"] = 124
            rec["error"] = f"timeout after {timeout}s"
            out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            err = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        except Exception as exc:  # noqa: BLE001 - fail closed with evidence
            rec["rc"] = 127
            rec["error"] = f"{type(exc).__name__}: {exc}"
            out, err = "", ""
        rec["duration_s"] = round(time.monotonic() - started, 3)
        out = sanitize(out, self.root, sanitize_tokens)
        err = sanitize(err, self.root, sanitize_tokens)
        rec["stdout_tail"] = clip(out, 300)
        rec["stderr_tail"] = clip(err, 300)
        self.log.append(rec)
        return {"rc": rec["rc"], "out": out, "err": err, "combined": out + ("\n" + err if err else ""),
                "duration_s": rec["duration_s"], "error": rec["error"]}


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def parse_unittest(output: str, rc: int) -> dict:
    total = 0
    m = re.search(r"Ran (\d+) tests?", output)
    if m:
        total = int(m.group(1))
    failures = 0
    errors = 0
    m = re.search(r"failures=(\d+)", output)
    if m:
        failures = int(m.group(1))
    m = re.search(r"errors=(\d+)", output)
    if m:
        errors = int(m.group(1))
    ok = rc == 0 and bool(re.search(r"(?m)^OK(\s|$)", output))
    passed = max(total - failures - errors, 0)
    return {"ran": total, "passed": passed, "failures": failures, "errors": errors,
            "rc": rc, "ok": ok}


def parse_ctest(output: str, rc: int) -> dict:
    total = failed = 0
    m = re.search(r"(\d+)% tests passed,\s*(\d+) tests failed out of (\d+)", output)
    if m:
        failed = int(m.group(2))
        total = int(m.group(3))
    else:
        m = re.search(r"Total Tests:\s*(\d+)", output)
        if m:
            total = int(m.group(1))
    if not failed and total:
        m = re.search(r"The following tests FAILED:", output)
        if m:
            failed = len(re.findall(r"(?m)^\s*\d+\s*-\s*", output[m.end():])) or 1
    return {"total": total, "passed": max(total - failed, 0), "failed": failed, "rc": rc}


def parse_build_steps(output: str) -> int:
    matches = re.findall(r"(?m)^\[\s*\d+/(\d+)\]", output)
    return max((int(x) for x in matches), default=0)


def cmd_label(argv: list[str]) -> list[str]:
    return [Path(a).name if (i > 0 and not a.startswith("-") and ("/" in a or "\\" in a)) else a
            for i, a in enumerate(argv)]


# ---------------------------------------------------------------------------
# Evidence generators
# ---------------------------------------------------------------------------

def git_snapshot(runner: Runner, root: Path) -> dict:
    def git(*args):
        res = runner.run("git_" + "_".join(args[:2]).replace("-", ""), ["git", "-C", str(root), *args], timeout=60)
        return res["out"].strip()

    head = git("rev-parse", "HEAD")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    status = git("status", "--porcelain")
    refs: dict[str, str] = {}
    res = runner.run("git_refs", ["git", "-C", str(root), "for-each-ref",
                                  "--format=%(refname:short) %(objectname)",
                                  "refs/heads", "refs/remotes/origin"], timeout=60)
    for line in res["out"].splitlines():
        parts = line.split()
        if len(parts) == 2:
            refs[parts[0]] = parts[1]
    return {"head": head, "branch": branch, "dirty": bool(status),
            "status_porcelain": status.splitlines()[:20], "refs": dict(sorted(refs.items()))}


def python_suite(runner: Runner, root: Path, name: str, pattern: str, timeout: int = 300) -> dict:
    argv = [PY, "-m", "unittest", "discover", "-s", "tests/ps4", "-p", pattern, "-v"]
    res = runner.run(name, argv, timeout=timeout)
    parsed = parse_unittest(res["combined"], res["rc"])
    parsed["pattern"] = pattern
    parsed["duration_s"] = res["duration_s"]
    parsed["tail"] = clip(res["combined"], 1500)
    return parsed


def step_host_build(runner: Runner, root: Path, stage: Path, args, log: list) -> dict:
    build_dir = Path(args.build_dir).resolve() if args.build_dir else (root.parent / "dgps4-build-p95-refresh")
    build_dir_token = str(build_dir)
    info = {
        "schema": "dgps4.p95.host-build-ctest-refresh.v1",
        "generated_utc": utc_now(),
        "config": "Release",
        "cxx_standard": 20,
        "generator": "Ninja",
        "build_dir": "<build_dir>",
        "build": {"ran": False, "rc": None, "steps": 0},
        "ctest": {"ran": False, "rc": None, "total": 0, "passed": 0, "failed": 0},
        "python_tests": {},
        "validate_repo_quick": None,
        "notes": [],
    }
    if args.skip_host_build:
        info["notes"].append("host build/ctest skipped (--skip-host-build); host_build_tests cannot PASS")
    else:
        pwsh = shutil.which("pwsh") or shutil.which("powershell")
        if not pwsh:
            info["build"]["error"] = "pwsh/powershell not found"
            info["notes"].append("pwsh/powershell not found; host build not run")
        else:
            # Build WITH tests enabled: build_host.ps1 runs configure, build and
            # ctest; omitting -NoTests is required or no test targets exist.
            build_cmd = [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                         "scripts/build_host.ps1", "-Clean", "-Config", "Release",
                         "-CxxStandard", "20", "-Generator", "Ninja",
                         "-BuildDir", str(build_dir)]
            res = runner.run("host_build", build_cmd, timeout=args.build_timeout,
                             sanitize_tokens=[build_dir_token])
            write_text(stage / "host_build_p95.txt",
                       "$ " + " ".join(cmd_label(build_cmd)) + "\n" + res["combined"] +
                       f"\n[exit_code={res['rc']}]\n")
            combined = res["combined"]
            test_marker = "== test =="
            test_idx = combined.find(test_marker)
            completed = "host build complete" in combined
            build_ok = test_idx >= 0 or completed
            build_rc = 0 if build_ok else res["rc"]
            test_section = combined[test_idx:] if test_idx >= 0 else ""
            test_rc = res["rc"] if test_idx >= 0 and not completed else (
                0 if (test_idx >= 0 and completed) else None)
            info["build"] = {"ran": True, "rc": build_rc,
                             "steps": parse_build_steps(combined),
                             "duration_s": res["duration_s"], "error": res["error"]}
            if build_rc != 0:
                info["notes"].append(f"host build failed rc={build_rc}")
            if test_idx >= 0:
                ct = parse_ctest(test_section, test_rc if test_rc is not None else res["rc"])
                if completed:
                    ct["rc"] = 0
                write_text(stage / "host_ctest_final.txt",
                           "$ ctest --test-dir <build_dir> -C Release --output-on-failure "
                           "(executed by scripts/build_host.ps1)\n" + test_section +
                           f"\n[exit_code={ct['rc']}]\n")
                info["ctest"] = {"ran": True, "rc": ct["rc"], **{k: ct[k] for k in
                                 ("total", "passed", "failed")},
                                 "duration_s": res["duration_s"], "error": res["error"]}
            else:
                write_text(stage / "host_ctest_final.txt",
                           "ctest not reached (build failed or did not enable tests)\n"
                           f"[exit_code={res['rc']}]\n")
                info["ctest"] = {"ran": False, "rc": None, "total": 0, "passed": 0,
                                 "failed": 0, "duration_s": 0.0,
                                 "error": "tests not built/executed"}
                info["notes"].append("ctest not executed by build_host.ps1")

    # Python unit suites backing the host component / p34 / agent51 / agent56.
    suites = {
        "p34_python_tests": python_suite(runner, root, "p34_python_tests", "test_p34_*.py"),
        "agent51_live_release_tests": python_suite(
            runner, root, "agent51_live_release_tests",
            "test_live_release_verifier_agent51.py")
        if (root / "tests/ps4/test_live_release_verifier_agent51.py").is_file()
        else {"ran": 0, "ok": False, "missing": True, "rc": None,
              "tail": "test_live_release_verifier_agent51.py absent"},
        "agent56_bundle_tests": python_suite(
            runner, root, "agent56_bundle_tests",
            "test_verify_bundle_release_agent56.py")
        if (root / "tests/ps4/test_verify_bundle_release_agent56.py").is_file()
        else {"ran": 0, "ok": False, "missing": True, "rc": None,
              "tail": "test_verify_bundle_release_agent56.py absent"},
    }
    info["python_tests"] = suites

    if not args.skip_validate_repo_quick:
        vcmd = [PY, "tools/ci/validate_repo.py", "--quick", "--json-out",
                str(stage / "validate_repo_quick.json")]
        res_v = runner.run("validate_repo_quick", vcmd, timeout=args.validate_timeout)
        vdata = load_json(stage / "validate_repo_quick.json")
        if isinstance(vdata, dict):
            summary = vdata.get("summary") or {}
            failed_ids = [c.get("id") for c in (vdata.get("checks") or [])
                          if isinstance(c, dict) and c.get("status") == "FAIL"]
            info["validate_repo_quick"] = {
                "rc": res_v["rc"], "passed": summary.get("passed"),
                "failed": summary.get("failed"), "skipped": summary.get("skipped"),
                "total": summary.get("total"), "failed_ids": failed_ids,
                "duration_s": res_v["duration_s"],
            }
            # Keep report file as evidence; if the tool failed before writing JSON,
            # leave the log as evidence instead.
            if (stage / "validate_repo_quick.json").is_file():
                write_text(stage / "validate_repo_quick.txt",
                           "$ " + " ".join(cmd_label(vcmd)) + "\n" + res_v["combined"] +
                           f"\n[exit_code={res_v['rc']}]\n")
        else:
            info["validate_repo_quick"] = {"rc": res_v["rc"], "error": "no JSON report",
                                           "duration_s": res_v["duration_s"],
                                           "tail": clip(res_v["combined"], 1000)}
            write_text(stage / "validate_repo_quick.txt",
                       "$ " + " ".join(cmd_label(vcmd)) + "\n" + res_v["combined"] +
                       f"\n[exit_code={res_v['rc']}]\n")
    else:
        info["notes"].append("validate_repo.py --quick skipped (--skip-validate-repo-quick)")
    write_json(stage / "host_build_ctest.json", info)
    return info


def step_p34_compare(runner: Runner, root: Path, stage: Path) -> dict:
    out_json = stage / "p34_opt_recheck.json"
    md_tmp = stage.parent / "_p34_opt_recheck.md"
    cmd = [PY, "tools/ps4/perf/p34_compare.py", "--runs-dir", "analysis/perf/p34_runs",
           "--repo-root", ".", "--json-out", str(out_json), "--md-out", str(md_tmp), "--quiet"]
    res = runner.run("p34_compare", cmd, timeout=180)
    committed = root / "analysis/perf/p34_optimization.json"
    result = {"rc": res["rc"], "generated": out_json.is_file(),
              "committed_present": committed.is_file(), "hash_match": False,
              "generated_sha256": None, "committed_sha256": None,
              "duration_s": res["duration_s"], "tail": clip(res["combined"], 800)}
    if out_json.is_file():
        result["generated_sha256"] = sha256_file(out_json)
    if committed.is_file():
        result["committed_sha256"] = sha256_file(committed)
    result["hash_match"] = bool(result["generated_sha256"] and
                                result["generated_sha256"] == result["committed_sha256"])
    if md_tmp.exists():
        try:
            md_tmp.unlink()
        except OSError:
            pass
    write_json(stage / "p34_compare_recheck_agent4.json", result)
    return result


def step_truth_gate(runner: Runner, root: Path, stage: Path) -> dict:
    cmd = [PY, "tools/ci/release_truth_gate.py", "--root", ".", "--with-device-selftest",
           "--json", "--out", str(stage / "truth_gate.json"),
           "--md", str(stage / "truth_gate.txt"), "--quiet"]
    res = runner.run("release_truth_gate", cmd, timeout=300)
    data = load_json(stage / "truth_gate.json") or {}
    verdict = data.get("verdict") if isinstance(data.get("verdict"), dict) else {}
    summary = {
        "rc": res["rc"], "status": verdict.get("status"),
        "exit_code": verdict.get("exit_code"),
        "gates_pass": (verdict.get("doc_counts") or {}).get("pass", 0),
        "gates_pending": (verdict.get("doc_counts") or {}).get("pending", 0),
        "gates_fail": (verdict.get("doc_counts") or {}).get("fail", 0),
        "truth_errors": data.get("truth_errors") if isinstance(data.get("truth_errors"), list) else [],
        "static_marker_all_full": verdict.get("static_marker_all_full"),
        "static_marker_all_covered": verdict.get("static_marker_all_covered"),
        "static_marker_missing": verdict.get("static_marker_missing"),
        "duration_s": res["duration_s"],
    }
    if not (stage / "truth_gate.txt").is_file():
        write_text(stage / "truth_gate.txt",
                   "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
                   f"\n[exit_code={res['rc']}]\n")
    return summary


def step_agent58(runner: Runner, root: Path, stage: Path) -> dict:
    cmd = [PY, "tools/ps4/release_gate/device_signoff_agent58.py",
           "--out", str(stage / "device_evaluator_evidence_agent58.json"),
           "--truth-out", str(stage / "signoff_12gate_truth_agent58.json")]
    res = runner.run("device_signoff_agent58", cmd, timeout=300)
    write_text(stage / "device_signoff_agent58.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    ev = load_json(stage / "device_evaluator_evidence_agent58.json") or {}
    truth = load_json(stage / "signoff_12gate_truth_agent58.json") or {}
    ev_summary = ev.get("summary") if isinstance(ev.get("summary"), dict) else {}
    failed = ev_summary.get("failed_check_ids")
    if not isinstance(failed, list):
        failed = [c.get("id") for c in (ev.get("checks") or [])
                  if isinstance(c, dict) and c.get("passed") is False]
    truth_checks = truth.get("checks_summary") if isinstance(truth.get("checks_summary"), dict) else {}
    truth_verdict = truth.get("verdict") if isinstance(truth.get("verdict"), dict) else {}
    return {
        "rc": res["rc"],
        "checks_passed": ev_summary.get("checks_passed"),
        "checks_total": ev_summary.get("checks_total"),
        "failed_check_ids": failed or [],
        "truth_verdict": truth_verdict,
        "truth_checks": truth_checks,
        "duration_s": res["duration_s"],
    }


def step_no_placeholder(runner: Runner, root: Path, stage: Path) -> dict:
    jpath = stage / "wave5_no_placeholders.json"
    cmd = [PY, "tools/ci/check_wave5_no_placeholders.py", "--root", ".",
           "--strict", "--json-out", str(jpath)]
    res = runner.run("wave5_no_placeholders", cmd, timeout=300)
    write_text(stage / "wave5_no_placeholders.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    data = load_json(jpath) or {}
    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    counts = data.get("counts") if isinstance(data.get("counts"), dict) else {}
    findings = data.get("findings")
    return {
        "rc": res["rc"],
        "status": summary.get("status") or data.get("status"),
        "findings": summary.get("findings", len(findings) if isinstance(findings, list) else None),
        "blockers": summary.get("blockers", counts.get("blockers")),
        "warnings": summary.get("warnings", counts.get("warnings")),
        "rules_triggered": summary.get("rules_triggered"),
        "files_scanned": summary.get("files_scanned"),
        "strict": summary.get("strict", True),
        "duration_s": res["duration_s"],
    }


def step_p30_reference(runner: Runner, root: Path, stage: Path) -> dict:
    ref_dir = root / "analysis/bundle_v2"
    jpath = stage / "p30_reference_verify.json"
    if not ref_dir.is_dir():
        write_json(stage / "p30_reference_verify_agent4.json", {
            "schema": "dgps4.p95.p30-reference-refresh.v1", "generated_utc": utc_now(),
            "ok": False, "reason": "analysis/bundle_v2 reference directory absent"})
        return {"rc": None, "ok": False, "reason": "analysis/bundle_v2 absent", "checks": 0}
    cmd = [PY, "tools/ps4/release_gate/verify_p30_release.py",
           "--reference-dir", "analysis/bundle_v2", "--json-out", str(jpath)]
    res = runner.run("p30_reference_verify", cmd, timeout=300)
    write_text(stage / "p30_reference_verify.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    data = load_json(jpath) or {}
    checks = data.get("checks")
    if isinstance(checks, list):
        passed = sum(1 for c in checks if isinstance(c, dict) and c.get("ok", c.get("passed", True)))
        total = len(checks)
    elif isinstance((data.get("counts") or {}), dict):
        counts = data.get("counts") or {}
        passed = counts.get("passed", counts.get("ok", 0))
        total = counts.get("total", 0)
    else:
        passed = total = 0
    return {"rc": res["rc"], "ok": bool(data.get("ok")), "mode": data.get("mode"),
            "checks_passed": passed, "checks_total": total,
            "verdict": data.get("verdict"), "duration_s": res["duration_s"]}


def step_device_evaluator(runner: Runner, root: Path, stage: Path) -> dict:
    out: dict = {}
    # selftest
    cmd = [PY, "scripts/ps4/device/selftest.py"]
    res = runner.run("device_selftest", cmd, timeout=180)
    write_text(stage / "device_selftest.txt", res["combined"] + f"\n[exit_code={res['rc']}]\n")
    m = re.search(r"SELFTEST (\d+)/(\d+) checks passed", res["combined"])
    out["selftest"] = {"rc": res["rc"], "passed": int(m.group(1)) if m else 0,
                       "total": int(m.group(2)) if m else 0,
                       "duration_s": res["duration_s"]}

    # device_evaluator_gate_agent26.py
    cmd = [PY, "tools/ps4/release_gate/device_evaluator_gate_agent26.py",
           "--repo-root", ".", "--out", str(stage / "device_evaluator_gate_final.json")]
    res = runner.run("device_evaluator_gate_agent26", cmd, timeout=300)
    write_text(stage / "device_evaluator_gate_agent26.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    d26 = load_json(stage / "device_evaluator_gate_final.json") or {}
    s26 = d26.get("summary") if isinstance(d26.get("summary"), dict) else {}
    v26 = d26.get("verdict") if isinstance(d26.get("verdict"), dict) else {}
    out["agent26"] = {
        "rc": res["rc"], "checks_passed": s26.get("checks_passed"),
        "checks_total": s26.get("checks_total"),
        "failed_ids": s26.get("failed_ids") or [],
        "hardening_gaps_open": v26.get("hardening_gaps_open", []),
        "hardening_gaps_status": v26.get("hardening_gaps_status"),
        "hardware_12_gate_status": v26.get("hardware_12_gate_status"),
        "duration_s": res["duration_s"],
    }

    # agent16 negative controls
    jpath = stage / "device_evaluator_negatives_agent16.json"
    cmd = [PY, "tools/ps4/release_gate/device_evaluator_negatives_agent16.py", "--out", str(jpath)]
    res = runner.run("device_evaluator_negatives_agent16", cmd, timeout=300)
    write_text(stage / "device_evaluator_negatives_agent16.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    d16 = load_json(jpath) or {}
    out["agent16"] = {"rc": res["rc"], "ok": bool(d16.get("ok")),
                      "checks_passed": d16.get("checks_passed"),
                      "checks_total": d16.get("checks_total"),
                      "gaps_found": d16.get("gaps_found"),
                      "duration_s": res["duration_s"]}

    # release_gate.py selftest
    cmd = [PY, "tools/ps4/release_gate/release_gate.py", "--selftest"]
    res = runner.run("release_gate_selftest", cmd, timeout=180)
    write_text(stage / "release_gate_selftest.txt", res["combined"] + f"\n[exit_code={res['rc']}]\n")
    m = re.search(r"(\d+)\s*/\s*(\d+)", res["combined"])
    out["release_gate_selftest"] = {"rc": res["rc"],
                                    "passed_str": m.group(0) if m else None,
                                    "duration_s": res["duration_s"]}

    # agent41 independent suite
    cmd = [PY, "tools/ps4/release_gate/test_release_gate_independent_agent41.py",
           "--gate", "tools/ps4/release_gate/release_gate.py",
           "--json-out", str(stage / "release_gate_audit_agent41.json")]
    res = runner.run("release_gate_audit_agent41", cmd, timeout=300)
    write_text(stage / "release_gate_audit_agent41.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    a41 = load_json(stage / "release_gate_audit_agent41.json") or {}
    out["agent41"] = {"rc": res["rc"], "summary": a41.get("summary"),
                      "duration_s": res["duration_s"]}

    # agent35 adversarial verifier
    cmd = [PY, "tools/ps4/release_gate/verify_release_gate_agent35.py", "--repo", ".",
           "--json-out", str(stage / "release_gate_selftest_agent35.json"), "--quiet"]
    res = runner.run("release_gate_selftest_agent35", cmd, timeout=300)
    write_text(stage / "release_gate_selftest_agent35.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    a35 = load_json(stage / "release_gate_selftest_agent35.json") or {}
    out["agent35"] = {"rc": res["rc"], "summary": a35.get("summary"),
                      "duration_s": res["duration_s"]}
    return out


def step_p29(runner: Runner, root: Path, stage: Path) -> dict:
    jpath = stage / "p29_verify.json"
    cmd = [PY, "tools/ps4/release_gate/verify_p29.py", "--repo", ".", "--ref", "HEAD",
           "--out", str(jpath), "--json"]
    res = runner.run("verify_p29", cmd, timeout=300)
    write_text(stage / "p29_verify.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    d = load_json(jpath) or {}
    summary = d.get("summary") if isinstance(d.get("summary"), dict) else {}
    return {"rc": res["rc"], "overall": d.get("overall"), "exit_code": d.get("exit_code"),
            "summary": summary, "duration_s": res["duration_s"]}


def step_p31(runner: Runner, root: Path, stage: Path, skip_tests: bool) -> dict:
    jpath = stage / "p31_verify.json"
    cmd = [PY, "tools/ps4/release_gate/verify_p31.py", "--repo", ".", "--ref", "HEAD",
           "--skip-hardware-probe", "--out", str(jpath)]
    if skip_tests:
        cmd.append("--skip-tests")
    res = runner.run("verify_p31", cmd, timeout=600)
    write_text(stage / "p31_verify.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    d = load_json(jpath) or {}
    return {"rc": res["rc"], "verdict": d.get("verdict"),
            "errors": d.get("errors") or [], "warnings": d.get("warnings") or [],
            "hardware_status": d.get("hardware_status"),
            "gates_found_in_report": d.get("gates_found_in_report"),
            "gate_counts": d.get("gate_counts"),
            "skip_tests": skip_tests, "duration_s": res["duration_s"]}


def find_host_binary(root: Path, args) -> Path | None:
    dirs = []
    if args.build_dir:
        dirs.append(Path(args.build_dir))
    else:
        dirs.append(root.parent / "dgps4-build-p95-refresh")
    dirs.append(root / "build")
    for d in dirs:
        if not d.is_dir():
            continue
        hits = []
        for pat in ("dg_runtime*.exe", "dg_runtime"):
            hits.extend(p for p in d.rglob(pat) if p.is_file())
        if hits:
            hits.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            return hits[0]
    return None


def step_parity(runner: Runner, root: Path, stage: Path, host_binary: Path | None = None) -> dict:
    audit: dict = {
        "schema": "dgps4.p95.parity-audit-refresh.v1",
        "generated_utc": utc_now(),
        "parity_tool_present": False,
        "manifest_present": False,
        "host_binary": str(host_binary.name) if host_binary else None,
        "entries_total": 0,
        "original_entries": 0,
        "synthetic_entries": 0,
        "gate": None,
        "port_vs_original_reports": [],
        "blockers": [],
    }
    tool = root / "tools/parity/run_parity.py"
    manifest = root / "tools/parity/goldens/manifest.json"
    if tool.is_file():
        audit["parity_tool_present"] = True
    if manifest.is_file():
        audit["manifest_present"] = True
        mdata = load_json(manifest) or {}
        entries = mdata.get("entries") if isinstance(mdata, dict) else []
        if isinstance(entries, list):
            audit["entries_total"] = len(entries)
            originals = [e for e in entries if isinstance(e, dict)
                         and str(e.get("source", "")).lower() == "original"]
            audit["original_entries"] = len(originals)
            audit["synthetic_entries"] = sum(
                1 for e in entries if isinstance(e, dict)
                and str(e.get("source", "")).lower() != "original")

    if tool.is_file() and manifest.is_file():
        report = stage / "parity_gate_agent4.json"
        cmd = [PY, "tools/parity/run_parity.py", "gate", "--manifest",
               "tools/parity/goldens/manifest.json", "--host-smoke",
               "--require-original", "--report", str(report)]
        if host_binary is not None:
            cmd += ["--host-binary", str(host_binary)]
        res = runner.run("parity_gate", cmd, timeout=300)
        write_text(stage / "parity_gate_agent4.txt",
                   "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
                   f"\n[exit_code={res['rc']}]\n")
        gdata = load_json(report) or {}
        audit["gate"] = {
            "rc": res["rc"], "pass": gdata.get("pass"),
            "coverage_ok": gdata.get("coverage_ok"),
            "require_original": gdata.get("require_original"),
            "gate_entries_passed": gdata.get("gate_entries_passed"),
            "gate_entries_failed": gdata.get("gate_entries_failed"),
            "host_smoke_ok": gdata.get("host_smoke_ok"),
            "entries_total": gdata.get("entries_total"),
            "notes": gdata.get("notes"),
        }
    else:
        audit["blockers"].append(
            "parity harness or golden manifest absent on candidate tree (tools/parity)")

    # Look for independent port-vs-original comparison reports on the tree.
    parity_dir = root / "analysis/parity"
    reports = []
    if parity_dir.is_dir():
        for p in sorted(parity_dir.glob("*.json")):
            data = load_json(p)
            if not isinstance(data, dict):
                continue
            keys = set(data.keys())
            # Only accept genuine original-vs-port comparison reports (must carry
            # diff/original/port replay fields); generic screenshot/diff reports
            # (e.g. analysis/parity/sample_report.json) are not parity proof.
            if ({"diffs_exact", "diffs_runtime"} <= keys and
                    ({"originals", "port_replays", "semantic_comparison"} & keys)):
                verdict = data.get("verdict")
                summary = data.get("summary")
                if isinstance(summary, dict):
                    summary_text = json.dumps(summary, ensure_ascii=False)[:600]
                else:
                    summary_text = clip(str(summary or ""), 600)
                v_up = str(verdict or "").upper()
                ok = bool(data.get("pass") is True or
                          v_up in {"PARITY_PASS", "ORIGINAL_PARITY_OK", "PARITY_VERIFIED"})
                if "GAP" in v_up or "FAIL" in v_up or "BLOCK" in v_up:
                    ok = False
                reports.append({
                    "path": str(p.relative_to(root)).replace("\\", "/"),
                    "verdict": verdict, "summary": summary_text, "ok": ok,
                })
    audit["port_vs_original_reports"] = reports
    audit["original_parity_ok"] = any(r["ok"] for r in reports)

    if audit["original_entries"] == 0:
        audit["blockers"].append(
            "0 original golden traces on candidate tree"
            f" (manifest entries={audit['entries_total']}, originals=0)")
    gate = audit.get("gate") or {}
    if not gate:
        pass
    elif gate.get("rc") != 0 or gate.get("pass") is False:
        audit["blockers"].append(
            f"parity gate failed/not passing: rc={gate.get('rc')} pass={gate.get('pass')} "
            f"coverage_ok={gate.get('coverage_ok')} require_original={gate.get('require_original')}")
    if not reports:
        audit["blockers"].append(
            "no port-vs-original replay/screenshot comparison report on candidate tree")
    elif not audit["original_parity_ok"]:
        r0 = reports[0]
        audit["blockers"].append(
            f"original-vs-port parity not demonstrated ({r0['path']}: verdict={r0['verdict']}; "
            f"{clip(r0['summary'], 300)})")
    if audit["blockers"]:
        audit["status"] = "BLOCKED"
    elif gate.get("rc") == 0 and audit["original_entries"] > 0 and audit["original_parity_ok"]:
        audit["status"] = "PASS"
    else:
        audit["blockers"].append("parity evidence incomplete")
        audit["status"] = "BLOCKED"
    write_json(stage / "parity_audit_agent4.json", audit)
    return audit


def step_p28(runner: Runner, root: Path, stage: Path) -> dict:
    entry = root / "src/ps4_app/ps4_entry.cpp"
    entry_text = entry.read_text(encoding="utf-8", errors="replace") if entry.is_file() else ""
    checks = []

    def add(cid: str, ok: bool, detail: str):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    engine_h = root / "src/ps4_app/runtime_engine.h"
    engine_cpp = root / "src/ps4_app/runtime_engine.cpp"
    add("runtime_engine_sources", engine_h.is_file() and engine_cpp.is_file(),
        f"runtime_engine.h={engine_h.is_file()} runtime_engine.cpp={engine_cpp.is_file()}")
    add("entry_references_runtime_engine", "RuntimeEngine" in entry_text,
        "ps4_entry.cpp references RuntimeEngine" if "RuntimeEngine" in entry_text
        else "ps4_entry.cpp does not reference RuntimeEngine")
    telemetry_ok = bool(re.search(r"AppTelemetry|attachTelemetry|stateTelemetry", entry_text)) and \
        bool(re.search(r"finishStateTelemetry|stateTelemetry\(\)\.finish|\.finish\(\)", entry_text))
    add("entry_binds_state_telemetry", telemetry_ok,
        "entry binds AppTelemetry/attachTelemetry/finishStateTelemetry"
        if telemetry_ok else "entry lacks telemetry bind/finish tokens")
    t_engine = root / "tests/ps4_app/test_runtime_engine.cpp"
    t_flow = root / "tests/ps4_app/test_runtime_real_flow.cpp"
    add("host_runtime_tests", t_engine.is_file() and t_flow.is_file(),
        f"test_runtime_engine.cpp={t_engine.is_file()} test_runtime_real_flow.cpp={t_flow.is_file()}")
    doc = root / "docs/ps4/runtime_entry_v2.md"
    doc_text = doc.read_text(encoding="utf-8", errors="replace") if doc.is_file() else ""
    states = ["boot", "title", "menu", "bar", "search", "result", "pause", "settings", "saveload"]
    missing_states = [s for s in states if s not in doc_text.lower()]
    doc_ok = doc.is_file() and len(doc_text.encode("utf-8")) >= 1500 and not missing_states
    add("runtime_entry_doc", doc_ok,
        f"bytes={len(doc_text.encode('utf-8'))} missing_states={missing_states}")
    if entry.is_file():
        cmd_tokens_ok = all(tok in entry_text for tok in ("console-commands-check", "simulate-fatal"))
        add("entry_has_console_command_support", cmd_tokens_ok,
            "console-commands-check/simulate-fatal tokens present in ps4_entry.cpp"
            if cmd_tokens_ok else
            "ps4_entry.cpp missing console-commands-check/simulate-fatal tokens")

    audit_path = root / "tools/ps4/p28/agent16/entry_audit.py"
    entry_audit = None
    if audit_path.is_file():
        out_json = stage / "p28_entry_audit_agent16.json"
        res = runner.run("p28_entry_audit", [PY, str(audit_path), "source",
                                             "--repo-root", ".", "--out", str(out_json)],
                         timeout=180)
        data = load_json(out_json) or {}
        entry_audit = {
            "rc": res["rc"], "passed": data.get("passed"),
            "checks_passed": data.get("checks_passed"),
            "checks_total": data.get("checks_total"),
            "failed": [c.get("id") or c.get("name") for c in (data.get("checks") or [])
                       if isinstance(c, dict) and c.get("ok") is False],
        }
    blockers = [f"{c['id']}: {c['detail']}" for c in checks if not c["ok"]]
    advisories = []
    if "RecoveredFlowDriver" in entry_text and not re.search(
            r"readInput|InputState|replay_input|ReplayRuntimeInput|--input|controllerState|padState",
            entry_text):
        advisories.append(
            "ps4_entry.cpp drives RecoveredFlowDriver transitions automatically per "
            "frame after start; no player input read/poll token found in entry source "
            "(input-driven flow integration should be confirmed by p28/p91 owners)")
    if entry_audit is not None and not entry_audit.get("passed"):
        blockers.append(
            f"agent16 entry audit failed: {entry_audit.get('checks_passed')}/"
            f"{entry_audit.get('checks_total')} failed={entry_audit.get('failed')}")
    audit = {
        "schema": "dgps4.p95.p28-runtime-audit-refresh.v1",
        "generated_utc": utc_now(),
        "checks": checks,
        "entry_audit_agent16": entry_audit,
        "advisories": advisories,
        "blockers": blockers,
        "status": "PASS" if not blockers else "BLOCKED",
    }
    write_json(stage / "p28_runtime_audit.json", audit)
    return audit


def step_docs(runner: Runner, root: Path, stage: Path, truth_summary: dict,
              placeholder_status: str, parity_status: str) -> dict:
    # agent8 doc claim audit
    j8 = stage / "doc_audit_agent8.json"
    cmd = [PY, "tools/ps4/release_gate/doc_claim_audit_agent8.py", "--repo-root", ".",
           "--out", str(j8), "--quiet"]
    res = runner.run("doc_claim_audit_agent8", cmd, timeout=180)
    doc8_rc = res["rc"]
    write_text(stage / "doc_audit_agent8.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    d8 = load_json(j8) or {}
    s8 = d8.get("summary") if isinstance(d8.get("summary"), dict) else {}
    stale = d8.get("stale_claims")
    stale_count = len(stale) if isinstance(stale, list) else s8.get("stale_claims_total")
    stale_high = None
    if isinstance(stale, list):
        stale_high = sum(1 for x in stale if isinstance(x, dict)
                         and str(x.get("severity", "")).lower() == "high")

    # agent11 reconciliation check
    cmd = [PY, "tools/ps4/release_gate/reconcile_release_gaps_agent11.py",
           "--root", ".", "--check", "--json"]
    res = runner.run("reconcile_release_gaps_agent11", cmd, timeout=180)
    rec_rc = res["rc"]
    write_text(stage / "reconcile_release_gaps_agent11.txt",
               "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
               f"\n[exit_code={res['rc']}]\n")
    rec_json = None
    if res["out"].strip().startswith("{"):
        try:
            rec_json = json.loads(res["out"])
        except Exception:
            rec_json = None
    if rec_json is not None:
        write_json(stage / "reconcile_release_gaps_agent11.json", rec_json)

    blockers = []
    console_pass = int(truth_summary.get("gates_pass") or 0)
    console_pending = int(truth_summary.get("gates_pending") or 0)
    console_fail = int(truth_summary.get("gates_fail") or 0)
    if console_pass < 12:
        blockers.append(
            f"0/12 console gates PASS ({console_pending} PENDING, {console_fail} FAIL; "
            "no PS4 hardware evidence)" if console_pass == 0 else
            f"{console_pass}/12 console gates PASS ({console_pending} PENDING, "
            f"{console_fail} FAIL)")
    for b in (s8.get("blockers") or [])[:8]:
        blockers.append(str(b))
    if res["rc"] != 0:
        err_lines = [ln.strip() for ln in res["combined"].splitlines() if ln.strip()][:4]
        blockers.append(
            f"reconcile_release_gaps_agent11.py --check failed rc={res['rc']}: "
            + " | ".join(err_lines))
    if placeholder_status != "PASS":
        blockers.append("wave-5 no-placeholder criterion unmet (strict scan not PASS)")
    if parity_status != "PASS":
        blockers.append("original-vs-port parity criterion unmet")
    if s8.get("checks", {}).get("wave5_deliverables_merged_on_tree") is False:
        blockers.append("doc_audit_agent8: wave5_deliverables_merged_on_tree=false on candidate tree")

    component = {
        "schema": "dgps4.p95.docs-claims-audit-refresh.v1",
        "generated_utc": utc_now(),
        "tool_rc": {"doc_audit_agent8": doc8_rc,
                    "reconcile_release_gaps_agent11": rec_rc},
        "doc_audit_agent8_summary": {
            "checks": s8.get("checks"),
            "blockers": s8.get("blockers"),
            "stale_claims_count": stale_count,
            "stale_claims_high": stale_high,
            "p_task_reports_on_tree": s8.get("p_task_reports_on_tree"),
        },
        "reconcile_agent11": {
            "rc": res["rc"],
            "json_parsed": rec_json is not None,
            "summary": rec_json.get("summary") if isinstance(rec_json, dict) else None,
            "blockers": rec_json.get("blockers") if isinstance(rec_json, dict) else None,
        },
        "console_gates": {"pass": console_pass, "pending": console_pending,
                          "fail": console_fail},
        "blockers": blockers,
        "status": "PASS" if not blockers else "BLOCKED",
    }
    write_json(stage / "docs_claims_audit_agent4.json", component)
    return component


def step_release_pipeline(runner: Runner, root: Path, stage: Path,
                          p30_ref: dict) -> dict:
    tool_paths = ["scripts/ps4/package_full.py", "scripts/ps4/bundle_reference.py",
                  "scripts/ps4/release_split.py", "scripts/ps4/build_pkg.py",
                  "scripts/ps4/ci/make_fixture_bundle.py"]
    tool_hashes = {}
    for rel in tool_paths:
        p = root / rel
        if p.is_file():
            tool_hashes[rel] = sha256_file(p)
    ref_verify = {"rc": None, "ok": False, "stdout": ""}
    if (root / "analysis/bundle_v2").is_dir() and (root / "scripts/ps4/bundle_reference.py").is_file():
        cmd = [PY, "scripts/ps4/bundle_reference.py", "verify",
               "--reference-dir", "analysis/bundle_v2", "--json"]
        res = runner.run("bundle_reference_verify", cmd, timeout=120)
        write_text(stage / "bundle_reference_verify.txt",
                   "$ " + " ".join(cmd_label(cmd)) + "\n" + res["combined"] +
                   f"\n[exit_code={res['rc']}]\n")
        parsed = None
        if res["out"].strip().startswith("{"):
            try:
                parsed = json.loads(res["out"])
            except Exception:
                parsed = None
        ref_verify = {"rc": res["rc"], "ok": bool(res["rc"] == 0 and
                                                   (parsed or {}).get("ok", True)),
                      "json": parsed is not None}
    tests = {}
    for pattern, name in (("test_bundle_reference.py", "bundle_reference_tests"),
                          ("test_release_split.py", "release_split_tests")):
        if (root / "tests/ps4" / pattern).is_file():
            res = runner.run(name, [PY, "-m", "unittest", "discover", "-s", "tests/ps4",
                                    "-p", pattern, "-v"], timeout=180)
            tests[name] = parse_unittest(res["combined"], res["rc"])
            tests[name]["tail"] = clip(res["combined"], 800)
        else:
            tests[name] = {"ok": False, "missing": True}
    blockers = []
    if not all((root / rel).is_file() for rel in tool_paths[:4]):
        blockers.append("required release pipeline scripts missing from candidate tree")
    if not ref_verify["ok"]:
        blockers.append(f"bundle_reference.py verify failed rc={ref_verify['rc']}")
    for name, t in tests.items():
        if not t.get("ok"):
            blockers.append(f"{name} failed/missing rc={t.get('rc')}")
    if not p30_ref.get("ok"):
        blockers.append(f"p30 reference verify not PASS rc={p30_ref.get('rc')} "
                        f"{p30_ref.get('checks_passed')}/{p30_ref.get('checks_total')}")
    data = {
        "schema": "dgps4.p95.release-pipeline-preflight-refresh.v1",
        "generated_utc": utc_now(),
        "scope": "host-side pipeline tooling + versioned bundle-v2 reference verification; "
                 "real full-mode final-runtime repack is NOT executed by this refresh",
        "tool_sha256": tool_hashes,
        "bundle_reference_verify": ref_verify,
        "tests": tests,
        "p30_reference": p30_ref,
        "blockers": blockers,
        "status": "PASS" if not blockers else "BLOCKED",
    }
    write_json(stage / "release_pipeline_preflight_agent4.json", data)
    return data


def step_release_artifacts(runner: Runner, root: Path, stage: Path,
                           p30_ref: dict, branch_heads: dict, truth_summary: dict) -> dict:
    console_pass = int(truth_summary.get("gates_pass") or 0)
    blockers = []
    if console_pass < 12:
        blockers.append(
            f"0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)"
            if console_pass == 0 else
            f"{console_pass}/12 console hardware sign-off gates PASS "
            f"({truth_summary.get('gates_pending')} PENDING)")
    blockers.append(
        "no published v2.1 PKG/bundle with final candidate runtime was independently "
        "re-verified in this refresh (live GitHub asset re-download not performed; "
        "release_artifacts cannot PASS without verified final-runtime artifact evidence)")
    status = "BLOCKED"
    data = {
        "schema": "dgps4.p95.release-artifacts-status-refresh.v1",
        "generated_utc": utc_now(),
        "scope": "host-local p30 reference verification + branch head snapshot; "
                 "published release assets were NOT re-downloaded by this refresh",
        "tree_head": branch_heads.get("head"),
        "branch": branch_heads.get("branch"),
        "tree_dirty_at_start": branch_heads.get("dirty"),
        "p30_reference_verify": p30_ref,
        "current_tree_label": (branch_heads.get("refs") or {}).get("origin/agent-2/p95")
        if branch_heads.get("refs") else None,
        "status": status,
        "blockers": blockers,
    }
    write_json(stage / "release_artifacts_status_agent4.json", {
        "schema": data["schema"], "generated_utc": data["generated_utc"],
        "scope": data["scope"], "tree_head": data["tree_head"],
        "branch": data["branch"], "tree_dirty_at_start": data["tree_dirty_at_start"],
        "p30_reference_verify": p30_ref, "status": status, "blockers": blockers,
    })
    return data


# ---------------------------------------------------------------------------
# Component synthesis
# ---------------------------------------------------------------------------

def comp(cid: str, status: str, summary: str, blockers: list[str],
         evidence: list[str], details: dict | None = None) -> dict:
    return {
        "id": cid, "status": status, "summary": summary,
        "blockers": blockers, "evidence": evidence,
        "details": details or {},
    }


def build_components(root: Path, args, data: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    hb = data["host_build"]
    p34c = data["p34_compare"]
    truth = data["truth"]
    a58 = data["agent58"]
    ph = data["no_placeholder"]
    dev = data["device_evaluator"]
    p30 = data["p30_reference"]
    parity = data["parity"]
    p28 = data["p28"]
    p29 = data["p29"]
    p31 = data["p31"]
    docs = data["docs"]
    pipeline = data["pipeline"]
    rel_art = data["release_artifacts"]

    # --- host_build_tests
    hb_blockers = []
    hb_adv = []
    suite = hb.get("python_tests") or {}
    if args.skip_host_build:
        hb_status = "BLOCKED"
        hb_blockers.append("host build/ctest skipped in this refresh (--skip-host-build)")
    else:
        build = hb.get("build") or {}
        ct = hb.get("ctest") or {}
        if build.get("rc") != 0:
            hb_blockers.append(f"clean host Release build failed rc={build.get('rc')}")
        if ct.get("rc") != 0 or ct.get("failed"):
            hb_blockers.append(
                f"host ctest failed rc={ct.get('rc')} failed={ct.get('failed')}/{ct.get('total')}")
        if not ct.get("total"):
            hb_blockers.append("host ctest reported zero tests")
        for key in ("p34_python_tests", "agent51_live_release_tests", "agent56_bundle_tests"):
            t = suite.get(key) or {}
            if not t.get("ok"):
                hb_blockers.append(
                    f"{key} not OK rc={t.get('rc')} ran={t.get('ran')} "
                    f"failures={t.get('failures')} errors={t.get('errors')}")
        vr = hb.get("validate_repo_quick")
        if isinstance(vr, dict):
            failed_ids = vr.get("failed_ids") or []
            unexpected = [x for x in failed_ids if x not in KNOWN_HYGIENE_FAILURES]
            if unexpected:
                hb_blockers.append(f"validate_repo.py --quick unexpected failures: {unexpected}")
            elif failed_ids:
                hb_adv.append(
                    f"validate_repo.py --quick pre-existing repo-hygiene failures: {failed_ids}")
        hb_status = "PASS" if not hb_blockers else "FAIL"
    if not p34c.get("hash_match"):
        hb_blockers.append(
            f"p34_compare recheck sha256 mismatch/absent (match={p34c.get('hash_match')}, "
            f"rc={p34c.get('rc')})")
        if hb_status == "PASS":
            hb_status = "FAIL"
    ct = hb.get("ctest") or {}
    hb_summary = (
        f"Fresh host Release build (g++/Ninja/CMake): build rc={hb.get('build', {}).get('rc')} "
        f"steps={hb.get('build', {}).get('steps')}; ctest {ct.get('passed')}/{ct.get('total')} "
        f"passed failed={ct.get('failed')} rc={ct.get('rc')}; "
        f"p34 python {suite.get('p34_python_tests', {}).get('passed')}/"
        f"{suite.get('p34_python_tests', {}).get('ran')}; "
        f"agent51 live-release {suite.get('agent51_live_release_tests', {}).get('passed')}/"
        f"{suite.get('agent51_live_release_tests', {}).get('ran')}; "
        f"agent56 bundle {suite.get('agent56_bundle_tests', {}).get('passed')}/"
        f"{suite.get('agent56_bundle_tests', {}).get('ran')}; "
        f"p34_compare hash_match={p34c.get('hash_match')}."
    )
    if hb_adv:
        hb_summary += " Advisories: " + "; ".join(hb_adv)
    ev_hb = ["host_build_ctest.json"]
    if not args.skip_host_build:
        ev_hb += ["host_build_p95.txt", "host_ctest_final.txt"]
    for extra in ("validate_repo_quick.json", "validate_repo_quick.txt",
                  "p34_compare_recheck_agent4.json"):
        if (Path(args._stage) / extra).is_file():
            ev_hb.append(extra)
    out["host_build_tests"] = comp(
        "host_build_tests", hb_status, hb_summary, hb_blockers, ev_hb,
        {"ctest_passed": ct.get("passed"), "ctest_total": ct.get("total"),
         "ctest_failed": ct.get("failed"), "build_steps": hb.get("build", {}).get("steps"),
         "build_rc": hb.get("build", {}).get("rc"),
         "p34_python_tests": {k: suite.get("p34_python_tests", {}).get(k)
                              for k in ("ran", "passed", "failures", "errors", "ok")},
         "agent51_live_release_tests": {k: suite.get("agent51_live_release_tests", {}).get(k)
                                        for k in ("ran", "passed", "failures", "errors", "ok")},
         "agent56_bundle_tests": {k: suite.get("agent56_bundle_tests", {}).get(k)
                                  for k in ("ran", "passed", "failures", "errors", "ok")},
         "p34_compare": {"rc": p34c.get("rc"), "hash_match": p34c.get("hash_match"),
                         "sha256": p34c.get("generated_sha256")},
         "validate_repo_quick": hb.get("validate_repo_quick"),
         "advisories": hb_adv,
         "host_build_skipped": bool(args.skip_host_build)})

    # --- release_artifacts
    out["release_artifacts"] = comp(
        "release_artifacts", rel_art["status"],
        "Released artifacts were NOT re-downloaded/verified by this refresh; "
        f"host-local p30 reference metadata verify rc={p30.get('rc')} "
        f"ok={p30.get('ok')} {p30.get('checks_passed')}/{p30.get('checks_total')}. "
        "Published final-runtime PKG v2.1 evidence absent -> BLOCKED (fail-closed).",
        rel_art["blockers"],
        ["release_artifacts_status_agent4.json", "p30_reference_verify.json",
         "p30_reference_verify.txt", "branch_heads.json"],
        {"p30_reference": p30, "console_gates_pass": truth.get("gates_pass"),
         "console_gates_pending": truth.get("gates_pending"),
         "final_runtime_artifact_verified": False})

    # --- parity_original
    out["parity_original"] = comp(
        "parity_original", parity["status"],
        f"Parity audit on candidate tree: tool_present={parity['parity_tool_present']} "
        f"manifest_present={parity['manifest_present']} entries={parity['entries_total']} "
        f"original={parity['original_entries']} synthetic={parity['synthetic_entries']} "
        f"gate={json.dumps(parity.get('gate'), ensure_ascii=False)[:300]} "
        f"port_vs_original_reports={len(parity['port_vs_original_reports'])}.",
        parity["blockers"],
        [p for p in ("parity_audit_agent4.json", "parity_gate_agent4.json",
                     "parity_gate_agent4.txt")
         if (Path(args._stage) / p).is_file()],
        {"entries_total": parity["entries_total"],
         "original_entries": parity["original_entries"],
         "synthetic_entries": parity["synthetic_entries"],
         "gate": parity.get("gate"),
         "port_vs_original_reports": parity["port_vs_original_reports"]})

    # --- no_placeholder
    if ph.get("rc") == 0 and str(ph.get("status", "")).upper() not in ("FAIL", "BLOCKED"):
        nph_status = "PASS"
        nph_blockers = []
    elif ph.get("rc") == 1 or str(ph.get("status", "")).upper() == "FAIL":
        nph_status = "FAIL"
        nph_blockers = [
            f"{ph.get('blockers')} blocker + {ph.get('warnings')} warning wave-5 "
            f"placeholder/stub findings remain ({ph.get('findings')} total, "
            f"rules={ph.get('rules_triggered')}, files={ph.get('files_scanned')})"]
    else:
        nph_status = "BLOCKED"
        nph_blockers = [f"strict placeholder scan did not complete cleanly rc={ph.get('rc')}"]
    out["no_placeholder"] = comp(
        "no_placeholder", nph_status,
        f"tools/ci/check_wave5_no_placeholders.py --strict: rc={ph.get('rc')} "
        f"status={ph.get('status')} findings={ph.get('findings')} "
        f"blockers={ph.get('blockers')} warnings={ph.get('warnings')} "
        f"rules={ph.get('rules_triggered')} files={ph.get('files_scanned')}.",
        nph_blockers,
        ["wave5_no_placeholders.json", "wave5_no_placeholders.txt"],
        {"rc": ph.get("rc"), "status": ph.get("status"),
         "findings": ph.get("findings"), "blockers": ph.get("blockers"),
         "warnings": ph.get("warnings"), "rules_triggered": ph.get("rules_triggered")})

    # --- device_evaluator_machinery
    dev_blockers = []
    dev_adv = []
    if (dev.get("selftest") or {}).get("rc") != 0 or \
            (dev.get("selftest") or {}).get("passed") != (dev.get("selftest") or {}).get("total"):
        dev_blockers.append(
            f"device selftest failed rc={(dev.get('selftest') or {}).get('rc')} "
            f"{(dev.get('selftest') or {}).get('passed')}/{(dev.get('selftest') or {}).get('total')}")
    if not (dev.get("agent16") or {}).get("ok") or (dev.get("agent16") or {}).get("rc") != 0:
        dev_blockers.append(
            f"agent16 negative controls not ok rc={(dev.get('agent16') or {}).get('rc')} "
            f"gaps_found={(dev.get('agent16') or {}).get('gaps_found')}")
    if (dev.get("release_gate_selftest") or {}).get("rc") != 0:
        dev_blockers.append(
            f"release_gate.py --selftest failed rc={(dev.get('release_gate_selftest') or {}).get('rc')}")
    if (dev.get("agent41") or {}).get("rc") != 0:
        dev_blockers.append(
            f"agent41 independent suite failed rc={(dev.get('agent41') or {}).get('rc')}")
    if (dev.get("agent35") or {}).get("rc") != 0:
        dev_blockers.append(
            f"agent35 verifier failed rc={(dev.get('agent35') or {}).get('rc')}")
    a26 = dev.get("agent26") or {}
    open_gaps26 = a26.get("hardening_gaps_open")
    if open_gaps26:
        dev_blockers.append(f"agent26 hardening gaps open: {clip(str(open_gaps26), 300)}")
    if a26.get("rc") not in (0, 2):
        dev_blockers.append(f"agent26 evaluator gate crashed rc={a26.get('rc')}")
    if a26.get("failed_ids"):
        dev_adv.append(f"agent26 contract {a26.get('checks_passed')}/{a26.get('checks_total')} "
                       f"failed_ids={a26.get('failed_ids')}")
    if a58.get("failed_check_ids"):
        dev_adv.append(f"agent58 audit {a58.get('checks_passed')}/{a58.get('checks_total')} "
                       f"failed_ids={a58.get('failed_check_ids')}")
        non_signoff = [x for x in a58["failed_check_ids"]
                       if not str(x).startswith("signoff_")]
        if non_signoff:
            dev_blockers.append(f"agent58 non-signoff checks failed: {non_signoff}")
    dev_status = "PASS" if not dev_blockers else "FAIL"
    dev_ev = ["device_selftest.txt", "device_evaluator_gate_final.json",
              "device_evaluator_gate_agent26.txt",
              "device_evaluator_negatives_agent16.json",
              "device_evaluator_negatives_agent16.txt",
              "release_gate_selftest.txt", "release_gate_audit_agent41.json",
              "release_gate_audit_agent41.txt", "release_gate_selftest_agent35.json",
              "release_gate_selftest_agent35.txt", "device_evaluator_evidence_agent58.json",
              "signoff_12gate_truth_agent58.json", "device_signoff_agent58.txt"]
    out["device_evaluator_machinery"] = comp(
        "device_evaluator_machinery", dev_status,
        f"Device evaluator machinery refreshed: selftest "
        f"{(dev.get('selftest') or {}).get('passed')}/{(dev.get('selftest') or {}).get('total')} "
        f"rc={(dev.get('selftest') or {}).get('rc')}; agent16 negatives ok="
        f"{(dev.get('agent16') or {}).get('ok')} "
        f"{(dev.get('agent16') or {}).get('checks_passed')}/"
        f"{(dev.get('agent16') or {}).get('checks_total')} gaps_found="
        f"{(dev.get('agent16') or {}).get('gaps_found')}; release_gate selftest rc="
        f"{(dev.get('release_gate_selftest') or {}).get('rc')}; agent41 rc="
        f"{(dev.get('agent41') or {}).get('rc')} "
        f"{(dev.get('agent41') or {}).get('summary')}; agent35 rc="
        f"{(dev.get('agent35') or {}).get('rc')}; agent26 {a26.get('checks_passed')}/"
        f"{a26.get('checks_total')} rc={a26.get('rc')} hardening_gaps_open="
        f"{open_gaps26}; agent58 {a58.get('checks_passed')}/{a58.get('checks_total')} "
        f"rc={a58.get('rc')}."
        + (" Advisories: " + "; ".join(dev_adv) if dev_adv else ""),
        dev_blockers, dev_ev,
        {"selftest": f"{(dev.get('selftest') or {}).get('passed')}/"
                     f"{(dev.get('selftest') or {}).get('total')}",
         "agent26": a26, "agent16": dev.get("agent16"),
         "release_gate_selftest": dev.get("release_gate_selftest"),
         "agent41": dev.get("agent41"), "agent35": dev.get("agent35"),
         "agent58": {k: a58.get(k) for k in ("rc", "checks_passed", "checks_total",
                                              "failed_check_ids", "truth_verdict",
                                              "truth_checks")},
         "advisories": dev_adv})

    # --- signoff_truth
    truth_errors = truth.get("truth_errors") or []
    st_ok = (truth.get("rc") in (0, 3) and not truth_errors and
             truth.get("static_marker_all_full") is not False and
             truth.get("static_marker_all_covered") is not False)
    if truth.get("rc") == 2 or truth_errors:
        st_status = "FAIL"
        st_blockers = [f"release_truth_gate truth_errors={len(truth_errors)}: "
                       + "; ".join(str(x) for x in truth_errors[:4])]
    elif not st_ok:
        st_status = "BLOCKED"
        st_blockers = [f"release_truth_gate unexpected result rc={truth.get('rc')} "
                       f"status={truth.get('status')}"]
    else:
        st_status = "PASS"
        st_blockers = []
    if truth.get("gates_pass"):
        st_blockers.append(f"unexpected gates_pass={truth.get('gates_pass')} without hardware run verification")
        st_status = "BLOCKED" if st_status == "PASS" else st_status
    out["signoff_truth"] = comp(
        "signoff_truth", st_status,
        f"Fresh release_truth_gate.py --with-device-selftest: rc={truth.get('rc')} "
        f"status={truth.get('status')} exit_code={truth.get('exit_code')} "
        f"gates pass={truth.get('gates_pass')} pending={truth.get('gates_pending')} "
        f"fail={truth.get('gates_fail')} truth_errors={len(truth_errors)} "
        f"static_marker_all_full={truth.get('static_marker_all_full')} "
        f"static_marker_all_covered={truth.get('static_marker_all_covered')}. "
        f"agent58 12-gate truth audit: checks={json.dumps(a58.get('truth_checks'))} "
        f"verdict={json.dumps(a58.get('truth_verdict'), ensure_ascii=False)[:300]}.",
        st_blockers,
        ["truth_gate.json", "truth_gate.txt", "signoff_12gate_truth_agent58.json"],
        {"gates_pass": truth.get("gates_pass"), "gates_pending": truth.get("gates_pending"),
         "gates_fail": truth.get("gates_fail"), "truth_errors": len(truth_errors),
         "static_marker_all_full": truth.get("static_marker_all_full"),
         "static_marker_all_covered": truth.get("static_marker_all_covered"),
         "agent58_truth_checks": a58.get("truth_checks"),
         "agent58_truth_verdict": a58.get("truth_verdict")})

    # --- release_pipeline
    out["release_pipeline"] = comp(
        "release_pipeline", pipeline["status"],
        f"Host-side packaging pipeline preflight refreshed: files present/hashed="
        f"{len(pipeline['tool_sha256'])}; bundle_reference verify rc="
        f"{pipeline['bundle_reference_verify'].get('rc')} ok="
        f"{pipeline['bundle_reference_verify'].get('ok')}; tests="
        f"{ {k: v.get('ok') for k, v in pipeline['tests'].items()} }; p30 ref ok="
        f"{p30.get('ok')}. Real full-mode final-runtime repack not executed here "
        "(tracked under release_artifacts/p30_release).",
        pipeline["blockers"],
        ["release_pipeline_preflight_agent4.json", "bundle_reference_verify.txt"],
        {"tool_sha256": pipeline["tool_sha256"],
         "bundle_reference_verify": pipeline["bundle_reference_verify"],
         "tests": {k: {kk: vv for kk, vv in v.items() if kk != "tail"}
                   for k, v in pipeline["tests"].items()}})

    # --- p28_runtime
    out["p28_runtime"] = comp(
        "p28_runtime", p28["status"],
        f"p28 runtime source audit on candidate tree: "
        f"{sum(1 for c in p28['checks'] if c['ok'])}/{len(p28['checks'])} built-in checks ok; "
        f"agent16 entry audit={'present' if p28.get('entry_audit_agent16') else 'absent'}; "
        f"blockers={len(p28['blockers'])}."
        + (" Advisories: " + "; ".join(p28.get("advisories") or [])
           if p28.get("advisories") else ""),
        p28["blockers"],
        [p for p in ("p28_runtime_audit.json", "p28_entry_audit_agent16.json")
         if (Path(args._stage) / p).is_file()],
        {"checks": p28["checks"], "entry_audit_agent16": p28.get("entry_audit_agent16"),
         "advisories": p28.get("advisories") or []})

    # --- p29_device_markers
    p29_ok = p29.get("rc") == 0 and p29.get("exit_code") in (0, None) and \
        str(p29.get("overall", "")).upper().startswith("PASS")
    p29_blockers = []
    if not p29_ok:
        p29_blockers.append(
            f"verify_p29 not PASS: rc={p29.get('rc')} overall={p29.get('overall')} "
            f"exit_code={p29.get('exit_code')} summary={json.dumps(p29.get('summary'))}")
    out["p29_device_markers"] = comp(
        "p29_device_markers", "PASS" if p29_ok else "FAIL",
        f"Fresh verify_p29.py --ref HEAD: rc={p29.get('rc')} overall={p29.get('overall')} "
        f"exit_code={p29.get('exit_code')} summary={json.dumps(p29.get('summary'))}.",
        p29_blockers, ["p29_verify.json", "p29_verify.txt"],
        {"overall": p29.get("overall"), "exit_code": p29.get("exit_code"),
         "summary": p29.get("summary")})

    # --- p30_release
    p30_blockers = list(rel_art["blockers"])
    p30_blockers.append(
        "v2.1 repack with final candidate runtime not verified/published in this refresh "
        "(p30 release artifact gate remains BLOCKED; fail-closed)")
    out["p30_release"] = comp(
        "p30_release", "BLOCKED",
        f"Local reference verification rc={p30.get('rc')} ok={p30.get('ok')} "
        f"{p30.get('checks_passed')}/{p30.get('checks_total')}; published final-runtime "
        "artifact evidence not re-verified by this refresh -> BLOCKED.",
        p30_blockers,
        ["release_artifacts_status_agent4.json", "p30_reference_verify.json",
         "p30_reference_verify.txt", "branch_heads.json"],
        {"p30_reference": p30})

    # --- p31_hardware_attempt
    p31_ok = p31.get("rc") == 0 and p31.get("verdict") == "VERIFIED_TRUTHFUL"
    if p31_ok:
        p31_status = "PASS"
        p31_blockers = []
    elif p31.get("rc") == 2 or (p31.get("verdict") and p31.get("verdict") != "VERIFIED_TRUTHFUL"):
        p31_status = "FAIL"
        p31_blockers = [f"verify_p31 verdict={p31.get('verdict')} errors={p31.get('errors')}"]
    else:
        p31_status = "BLOCKED"
        p31_blockers = [f"verify_p31 did not complete rc={p31.get('rc')} "
                        f"error={p31.get('errors')}"]
    out["p31_hardware_attempt"] = comp(
        "p31_hardware_attempt", p31_status,
        f"Fresh verify_p31.py --ref HEAD --skip-hardware-probe"
        f"{' --skip-tests' if p31.get('skip_tests') else ''}: rc={p31.get('rc')} "
        f"verdict={p31.get('verdict')} gates_found={p31.get('gates_found_in_report')} "
        f"gate_counts={p31.get('gate_counts')} errors={len(p31.get('errors') or [])} "
        f"warnings={len(p31.get('warnings') or [])} hardware_status="
        f"{p31.get('hardware_status')}.",
        p31_blockers, ["p31_verify.json", "p31_verify.txt"],
        {"verdict": p31.get("verdict"), "errors": p31.get("errors"),
         "warnings": p31.get("warnings"), "gate_counts": p31.get("gate_counts"),
         "hardware_status": p31.get("hardware_status"),
         "skip_tests": p31.get("skip_tests")})

    # --- p34_performance
    p34_tests = suite.get("p34_python_tests") or {}
    p34_blockers = []
    if not p34c.get("hash_match"):
        p34_blockers.append(
            f"p34_compare recheck does not match committed p34_optimization.json "
            f"(rc={p34c.get('rc')}, generated={p34c.get('generated_sha256')}, "
            f"committed={p34c.get('committed_sha256')})")
    if not p34_tests.get("ok"):
        p34_blockers.append(
            f"p34 python tests not OK rc={p34_tests.get('rc')} "
            f"failures={p34_tests.get('failures')} errors={p34_tests.get('errors')}")
    p34_status = "PASS" if not p34_blockers else "FAIL"
    out["p34_performance"] = comp(
        "p34_performance", p34_status,
        f"Fresh p34_compare.py recheck rc={p34c.get('rc')} hash_match="
        f"{p34c.get('hash_match')} (generated sha256={p34c.get('generated_sha256')}, "
        f"committed sha256={p34c.get('committed_sha256')}); p34 python tests "
        f"{p34_tests.get('passed')}/{p34_tests.get('ran')} ok={p34_tests.get('ok')}. "
        "PS4 console FPS/frame/memory metrics remain hardware-PENDING.",
        p34_blockers,
        ["p34_opt_recheck.json", "p34_compare_recheck_agent4.json",
         "host_build_ctest.json"],
        {"hash_match": p34c.get("hash_match"),
         "generated_sha256": p34c.get("generated_sha256"),
         "committed_sha256": p34c.get("committed_sha256"),
         "p34_python_tests": {k: p34_tests.get(k)
                              for k in ("ran", "passed", "failures", "errors", "ok")}})

    # --- docs_claims
    out["docs_claims"] = comp(
        "docs_claims", docs["status"],
        f"Docs/claims refreshed: doc_audit_agent8 rc={docs['tool_rc']['doc_audit_agent8']} "
        f"checks={json.dumps(docs['doc_audit_agent8_summary']['checks'])}; "
        f"reconcile_release_gaps_agent11 rc={docs['reconcile_agent11']['rc']} "
        f"json_parsed={docs['reconcile_agent11']['json_parsed']}; console gates "
        f"{json.dumps(docs['console_gates'])}; blockers={len(docs['blockers'])}.",
        docs["blockers"],
        ["docs_claims_audit_agent4.json", "doc_audit_agent8.json",
         "doc_audit_agent8.txt", "reconcile_release_gaps_agent11.txt"]
        + (["reconcile_release_gaps_agent11.json"]
           if (Path(args._stage) / "reconcile_release_gaps_agent11.json").is_file() else []),
        {"console_gates": docs["console_gates"],
         "doc_audit_agent8": docs["doc_audit_agent8_summary"],
         "reconcile_agent11": docs["reconcile_agent11"]})

    for cid in ALL_IDS:
        if cid not in out:
            out[cid] = comp(cid, "MISSING", "internal error: component not synthesized",
                            [f"internal error: {cid} missing"], [])
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description="Refresh final release-gate evidence bundle from real fresh commands (p95 helper agent-4)")
    ap.add_argument("--repo-root", default=".", help="candidate repository root")
    ap.add_argument("--out-dir", default="analysis/release_gate/final",
                    help="evidence output directory (relative to repo root)")
    ap.add_argument("--tree-label", default="", help="tree label recorded in components.json")
    ap.add_argument("--build-dir", default="", help="host build directory (outside repo)")
    ap.add_argument("--skip-host-build", action="store_true",
                    help="skip clean host build + ctest (host_build_tests will be BLOCKED)")
    ap.add_argument("--skip-validate-repo-quick", action="store_true",
                    help="skip validate_repo.py --quick (slow; ~4 min)")
    ap.add_argument("--build-timeout", type=int, default=2400)
    ap.add_argument("--ctest-timeout", type=int, default=1800)
    ap.add_argument("--validate-timeout", type=int, default=1200)
    ap.add_argument("--p31-full-tests", action="store_true",
                    help="run verify_p31 with its unit tests instead of --skip-tests")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="allow refresh from a dirty tree (not valid for final evidence)")
    ap.add_argument("--run-gate", action="store_true",
                    help="after writing bundle, run release_gate.py against it")
    ap.add_argument("--verdict-out", default="",
                    help="path for release_gate verdict JSON when --run-gate is used")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    root = Path(args.repo_root).resolve()
    if not root.is_dir():
        print(f"ERROR: repo root not found: {root}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = root / out_dir
    out_dir = out_dir.resolve()
    try:
        rel_out = out_dir.relative_to(root)
    except ValueError:
        print(f"ERROR: --out-dir must be inside repo root: {out_dir}", file=sys.stderr)
        return 2
    stage = out_dir.parent / (out_dir.name + ".refresh_staging")
    args._stage = str(stage)
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True, exist_ok=True)
    log: list[dict] = []
    runner = Runner(root, log)
    generated_utc = utc_now()

    snap = git_snapshot(runner, root)
    if snap["dirty"] and not args.allow_dirty:
        print("ERROR: candidate working tree is dirty; commit/stash first or pass --allow-dirty "
              "(final evidence must come from a clean tree)", file=sys.stderr)
        for line in snap["status_porcelain"]:
            print("  " + line, file=sys.stderr)
        shutil.rmtree(stage, ignore_errors=True)
        return 2

    # 1) host build / ctest / python suites + validate_repo quick
    host_build = step_host_build(runner, root, stage, args, log)
    # 2) p34 recheck
    p34_compare = step_p34_compare(runner, root, stage)
    # 3) truth gate + agent58
    truth = step_truth_gate(runner, root, stage)
    agent58 = step_agent58(runner, root, stage)
    # 4) strict placeholder scan
    no_placeholder = step_no_placeholder(runner, root, stage)
    # 5) p30 reference metadata
    p30_ref = step_p30_reference(runner, root, stage)
    # 6) device evaluator machinery
    dev_eval = step_device_evaluator(runner, root, stage)
    # 7) p29 / p31
    p29 = step_p29(runner, root, stage)
    p31 = step_p31(runner, root, stage, skip_tests=not args.p31_full_tests)
    # 8) parity audit (pass a freshly built dg_runtime host binary when available)
    host_binary = find_host_binary(root, args)
    parity = step_parity(runner, root, stage, host_binary=host_binary)
    # 9) p28 runtime audit
    p28 = step_p28(runner, root, stage)
    # 10) docs / claims
    ph_status = ("PASS" if (no_placeholder.get("rc") == 0 and
                            str(no_placeholder.get("status", "")).upper() not in ("FAIL", "BLOCKED"))
                 else "FAIL")
    docs = step_docs(runner, root, stage, truth, ph_status, parity["status"])
    # 11) release pipeline preflight
    pipeline = step_release_pipeline(runner, root, stage, p30_ref)
    # 12) branch heads / release artifacts status
    heads = {
        "schema": "dgps4.p95.branch-heads-refresh.v1",
        "generated_utc": generated_utc,
        "head": snap["head"], "branch": snap["branch"],
        "dirty": snap["dirty"], "refs": snap["refs"],
    }
    write_json(stage / "branch_heads.json", heads)
    release_artifacts = step_release_artifacts(runner, root, stage, p30_ref, snap, truth)

    data = {
        "host_build": host_build, "p34_compare": p34_compare, "truth": truth,
        "agent58": agent58, "no_placeholder": no_placeholder,
        "p30_reference": p30_ref, "device_evaluator": dev_eval,
        "p29": p29, "p31": p31, "parity": parity, "p28": p28,
        "docs": docs, "pipeline": pipeline, "release_artifacts": release_artifacts,
    }
    comps_by_id = build_components(root, args, data)

    # Build manifest entries over every stage file except control files.
    control = {"components.json", "evidence_manifest.json"}
    files = []
    for p in sorted(stage.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(stage)).replace("\\", "/")
        if rel in control:
            continue
        files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    sha_map = {f["path"]: f["sha256"] for f in files}

    # Validate every component evidence reference and attach sha256.
    for cid in ALL_IDS:
        c = comps_by_id[cid]
        ev_entries = []
        for rel in c["evidence"]:
            if rel not in sha_map:
                c["status"] = "BLOCKED"
                c["blockers"].append(f"internal error: evidence file not generated: {rel}")
                continue
            ev_entries.append({"path": rel, "sha256": sha_map[rel]})
        c["evidence"] = ev_entries

    # Snapshot tree state after evidence generation (working tree now has changes).
    post_status = runner.run("git_status_post", ["git", "-C", str(root),
                                                  "status", "--porcelain"], timeout=60)["out"]
    refresh_log = {
        "schema": "dgps4.p95.evidence-refresh-run.v1",
        "generated_utc": generated_utc,
        "tool": "tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py",
        "tool_sha256": sha256_file(Path(__file__).resolve()),
        "tree": {"head": snap["head"], "branch": snap["branch"],
                 "dirty_at_start": snap["dirty"],
                 "tree_label": args.tree_label},
        "argv": [Path(a).name if i == 0 else a for i, a in enumerate(sys.argv)],
        "options": {"skip_host_build": args.skip_host_build,
                    "skip_validate_repo_quick": args.skip_validate_repo_quick,
                    "p31_full_tests": args.p31_full_tests},
        "steps": log,
        "component_status": {cid: comps_by_id[cid]["status"] for cid in ALL_IDS},
        "output_dir": str(rel_out).replace("\\", "/"),
        "post_run_git_status_porcelain_count": len([x for x in post_status.splitlines() if x.strip()]),
    }
    write_json(stage / "refresh_run_agent4.json", refresh_log)

    # Rebuild manifest now that refresh_run_agent4.json exists.
    files = []
    for p in sorted(stage.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(stage)).replace("\\", "/")
        if rel in control:
            continue
        files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})

    components_doc = {
        "schema": COMPONENTS_SCHEMA,
        "generated_utc": generated_utc,
        "tree_label": args.tree_label or f"p95 agent-4 refreshed evidence ({snap['head'][:8]})",
        "candidate_tree": {"head": snap["head"], "branch": snap["branch"]},
        "components": [comps_by_id[cid] for cid in ALL_IDS],
        "evidence_files": files,
    }
    manifest_doc = {
        "schema": MANIFEST_SCHEMA,
        "generated_at": generated_utc,
        "file_count": len(files),
        "files": files,
    }
    write_json(stage / "components.json", components_doc)
    write_json(stage / "evidence_manifest.json", manifest_doc)

    # Swap staging -> out_dir.
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    stage.rename(out_dir)

    print(f"REFRESHED {out_dir}")
    print(f"  tree head={snap['head']} branch={snap['branch']} dirty_at_start={snap['dirty']}")
    for cid in ALL_IDS:
        c = comps_by_id[cid]
        print(f"  {cid:30s} {c['status']:8s} evidence={len(c['evidence'])} blockers={len(c['blockers'])}")
    print(f"  evidence files={len(files)} components.json + evidence_manifest.json written")

    rc = 0
    if args.run_gate:
        verdict_out = Path(args.verdict_out) if args.verdict_out else (root.parent / "p95_refresh_verdict.json")
        if not verdict_out.is_absolute():
            verdict_out = root / verdict_out
        cmd = [PY, "tools/ps4/release_gate/release_gate.py", "--root", ".",
               "--evidence-dir", str(rel_out).replace("\\", "/"),
               "--json-out", str(verdict_out), "--tree-label", args.tree_label or ""]
        res = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        sys.stdout.write(res.stdout)
        sys.stderr.write(res.stderr)
        print(f"release_gate.py rc={res.returncode} verdict={verdict_out}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
