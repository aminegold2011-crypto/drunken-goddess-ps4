#!/usr/bin/env python3
"""Independent black-box adversarial audit for the p85 release gate orchestrator.

Target: ``tools/ps4/release_gate/release_gate.py`` (normally the owner copy from
``agent-2/p85``; pass ``--gate PATH`` to point at any checkout/snapshot).

This script deliberately does NOT import the orchestrator module or reuse its
selftest fixture helpers.  It writes independent synthetic fixtures (sign-off
tables, host evidence bundles, device run directories), invokes the gate
through its documented CLI, and checks exit codes plus the documented verdict
JSON.  Synthetic fixtures are machinery tests only -- they are never PS4
hardware evidence.

Two classes of checks are reported:

* ``contract``   - behavior documented in ``tools/ps4/release_gate/README.md``.
                   Any failure here is a release-gate contract defect.
* ``hardening``  - stricter fail-closed properties that a release gate should
                   hold for truthful sign-off.  An observed gap is recorded and
                   listed; use ``--strict-hardened`` to make it fail the run.

Exit codes: 0 = all contract checks pass (and, with ``--strict-hardened``, no
hardening gaps); 1 = a contract check failed, no gate script found, or strict
hardening gaps remain.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

VERDICT_SCHEMA = "dgps4.p85.release-gate-verdict.v1"
COMPONENTS_SCHEMA = "dgps4.p85.release-gate-components.v1"
EVIDENCE_MANIFEST_SCHEMA = "dgps4.p85.evidence-manifest.v1"
DEVICE_MANIFEST_SCHEMA = "dgps4.evidence.v1"
RUN_SCHEMA = "dgps4.device_run.v1"

GATE_KEYS = [
    "boot", "gnm_firstlight", "ui_2d", "audio", "video", "pad", "saves",
    "telemetry_fatal", "console_commands", "cleanup", "evidence_manifest",
    "workflow_evaluation",
]
DEVICE_SUBSYSTEMS = GATE_KEYS[:10]
REQUIRED_COMPONENTS = [
    "host_build_tests", "release_artifacts", "parity_original",
    "no_placeholder", "device_evaluator_machinery", "signoff_truth",
    "release_pipeline", "p28_runtime", "p29_device_markers", "p30_release",
    "p31_hardware_attempt", "p34_performance", "docs_claims",
]
# The 8 fields the gate treats as mandatory in the sign-off record.
RECORD_8 = [
    "Run ID", "Date (UTC)", "Console model / firmware",
    "GoldHEN build / exploit entry", "Evidence manifest SHA-256",
    "Startup profile", "Open risks / follow-ups", "Signed off by",
]
# The 12 fields present in the canonical docs/ps4/release_signoff.md table.
RECORD_12 = [
    "Run ID", "Date (UTC)", "Console model / firmware",
    "GoldHEN build / exploit entry",
    "Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256",
    "Artifact `drunken_goddess.elf` SHA-256 (if used)",
    "Evidence manifest SHA-256", "Startup profile",
    "`device_run.py evaluate` overall", "`device_run.py signoff --strict`",
    "Open risks / follow-ups", "Signed off by",
]

FIXTURE_RUN_ID = "fixture-run-41"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")


def default_record_values(manifest_sha: str) -> dict:
    return {
        "Run ID": FIXTURE_RUN_ID,
        "Date (UTC)": "2026-12-30T00:00:00Z",
        "Console model / firmware": "CUH-1215A / 9.00",
        "GoldHEN build / exploit entry": "2.4b18 / userland",
        "Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256": "1" * 64,
        "Artifact `drunken_goddess.elf` SHA-256 (if used)": "2" * 64,
        "Evidence manifest SHA-256": manifest_sha,
        "Startup profile": "full-startup",
        "`device_run.py evaluate` overall": "PASS (exit 0)",
        "`device_run.py signoff --strict`": "exit 0",
        "Open risks / follow-ups": "none",
        "Signed off by": "agent-41 independent fixture",
    }


def make_signoff(root: Path, statuses=None, *, record_values=None,
                 record_fields=None, record_omit=(), placeholder_record=False,
                 gate_keys=None, table_col5="fixture", omit_rows=(),
                 row_status_override=None) -> Path:
    """Write root/docs/ps4/release_signoff.md (independent fixture)."""
    if statuses is None:
        statuses = ["PENDING"] * 12
    keys = gate_keys or GATE_KEYS
    if not isinstance(statuses, list):
        statuses = [statuses] * 12
    rows = []
    for i, key in enumerate(keys):
        if i in omit_rows:
            continue
        st = row_status_override if row_status_override is not None else statuses[i]
        rows.append(f"| {i + 1} | Gate {i + 1} (`{key}`) | {st} | required | {table_col5} |")
    values = default_record_values("0" * 64)
    if record_values:
        values.update(record_values)
    if placeholder_record:
        record_rows = [f"| {f} | `<placeholder>` |" for f in RECORD_12]
    else:
        chosen = list(record_fields) if record_fields is not None else list(RECORD_12)
        record_rows = []
        for field in chosen:
            if field in record_omit:
                continue
            record_rows.append(f"| {field} | {values.get(field, 'fixture-value')} |")
    text = (
        "# PS4 hardware release sign-off (agent-41 synthetic fixture)\n\n"
        "Synthetic machinery fixture only; never hardware evidence.\n\n"
        "| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |\n"
        "| --- | --- | --- | --- | --- |\n"
        + "\n".join(rows) + "\n\n"
        "## Hardware release sign-off record (fill on completion)\n\n"
        "| Field | Value |\n"
        "| --- | --- |\n"
        + "\n".join(record_rows) + "\n\n"
        "## Change log\n\n"
        "| Date | Task | Change |\n"
        "| --- | --- | --- |\n"
        "| 2026-12-30 | p85 | agent-41 synthetic fixture |\n"
    )
    path = root / "docs" / "ps4" / "release_signoff.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def make_host_bundle(evidence_dir: Path, statuses=None, *, anchor="both",
                     include_component_evidence=True, files_mutator=None,
                     comp_mutator=None, manifest_mutator=None):
    """Write components.json (+ optional evidence_manifest.json) and files."""
    ev = evidence_dir
    ev.mkdir(parents=True, exist_ok=True)
    statuses = statuses or {}
    evidence_files = []
    components = []
    for cid in REQUIRED_COMPONENTS:
        rel = f"components/{cid}.json"
        st = statuses.get(cid, "PASS")
        body = {"id": cid, "status": st, "summary": "agent-41 synthetic fixture"}
        write_json(ev / rel, body)
        digest = sha256_file(ev / rel)
        size = (ev / rel).stat().st_size
        evidence_files.append({"path": rel, "bytes": size, "sha256": digest})
        comp = {"id": cid, "status": st, "summary": "agent-41 synthetic fixture",
                "blockers": []}
        if include_component_evidence:
            comp["evidence"] = [{"path": rel, "sha256": digest}]
        components.append(comp)
    if files_mutator is not None:
        evidence_files = files_mutator(evidence_files)
    if comp_mutator is not None:
        components = comp_mutator(components)
    doc = {"schema": COMPONENTS_SCHEMA,
           "generated_utc": "2026-12-30T00:00:00Z",
           "components": components}
    if anchor == "both":
        doc["evidence_files"] = evidence_files
    elif anchor == "components":
        doc["evidence_files"] = evidence_files
    elif anchor == "mapping_components":
        doc["evidence_files"] = {e["path"]: e["sha256"] for e in evidence_files}
    elif anchor == "empty_components":
        doc["evidence_files"] = []
    elif anchor in ("none", "manifest", "empty_manifest"):
        pass
    else:
        raise ValueError(f"unknown anchor mode {anchor}")
    write_json(ev / "components.json", doc)
    if anchor in ("both", "manifest"):
        manifest = {"schema": EVIDENCE_MANIFEST_SCHEMA,
                    "generated_at": "2026-12-30T00:00:00Z",
                    "file_count": len(evidence_files),
                    "files": evidence_files}
        if manifest_mutator is not None:
            manifest = manifest_mutator(manifest)
        write_json(ev / "evidence_manifest.json", manifest)
    elif anchor == "empty_manifest":
        write_json(ev / "evidence_manifest.json",
                   {"schema": EVIDENCE_MANIFEST_SCHEMA,
                    "generated_at": "2026-12-30T00:00:00Z",
                    "file_count": 0, "files": []})
    return ev


def make_run(base: Path, run_id=FIXTURE_RUN_ID, *, record_mutator=None,
             manifest_mutator=None, tamper_file=False, extra_files=None,
             control_files=False):
    """Write a synthetic passing device run dir; optionally mutate it."""
    run = base / "run"
    (run / "logs").mkdir(parents=True, exist_ok=True)
    telemetry = run / "logs" / "telemetry.log"
    telemetry.write_text(
        "2026-12-30T00:00:00Z [INFO] boot: agent-41 synthetic fixture line\n",
        encoding="utf-8", newline="\n")
    files = [{"path": "logs/telemetry.log", "bytes": telemetry.stat().st_size,
              "sha256": sha256_file(telemetry)}]
    manifest = {
        "schema": DEVICE_MANIFEST_SCHEMA,
        "generated_at": "2026-12-30T00:00:00Z",
        "run_id": run_id,
        "note": "agent-41 synthetic fixture -- NOT hardware evidence",
        "root_name": "run",
        "file_count": len(files),
        "total_bytes": sum(e["bytes"] for e in files),
        "files": files,
    }
    if manifest_mutator is not None:
        manifest = manifest_mutator(manifest)
    manifest_path = run / "evidence_manifest.json"
    write_json(manifest_path, manifest)
    manifest_sha = sha256_file(manifest_path)
    subsystems = {name: {"status": "pass"} for name in DEVICE_SUBSYSTEMS}
    record = {
        "schema": RUN_SCHEMA,
        "run_id": run_id,
        "host": "fixture",
        "created_at": "2026-12-30T00:00:00Z",
        "evaluated_at": "2026-12-30T00:00:00Z",
        "full_startup": True,
        "overall": "pass",
        "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
        "manifest": {"status": "ok", "checked": len(files), "missing": 0,
                     "mismatched": 0, "extra": 0, "sha256": manifest_sha},
        "telemetry_file": "logs/telemetry.log",
        "subsystems": subsystems,
        "notes": "agent-41 synthetic fixture -- NOT hardware evidence",
    }
    if record_mutator is not None:
        record_mutator(record, manifest_sha)
    write_json(run / "run_record.json", record)
    if tamper_file:
        with telemetry.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("tampered-after-manifest\n")
    if extra_files:
        for rel, text in extra_files.items():
            target = run / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
    if control_files:
        (run / "checklist.md").write_text("synthetic checklist\n", encoding="utf-8", newline="\n")
        (run / "signoff.md").write_text("synthetic signoff\n", encoding="utf-8", newline="\n")
    return run, manifest_sha


def invoke_gate(gate: Path, root: Path, ev: Path, out_json: Path, *,
                run_dir=None, artifact_dir=None, bundle_dir=None,
                quiet=True, extra_args=()):
    cmd = [sys.executable, str(gate), "--root", str(root),
           "--evidence-dir", str(ev), "--json-out", str(out_json)]
    if run_dir is not None:
        cmd += ["--run-dir", str(run_dir)]
    if artifact_dir is not None:
        cmd += ["--artifact-dir", str(artifact_dir)]
    if bundle_dir is not None:
        cmd += ["--bundle-dir", str(bundle_dir)]
    if quiet:
        cmd += ["--quiet"]
    cmd += list(extra_args)
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace",
                          timeout=120)
    verdict = None
    load_error = None
    if out_json.is_file():
        try:
            verdict = json.loads(out_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            load_error = str(exc)
    return {
        "exit": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "verdict": verdict,
        "load_error": load_error,
    }


class Audit:
    def __init__(self, gate: Path):
        self.gate = gate
        self.results = []

    def sanitize(self, text, base: Path) -> str:
        if not text:
            return ""
        return str(text).replace(str(base), "<fixture>")

    def add(self, cid, category, ok, expected, observed, detail=""):
        self.results.append({
            "id": cid, "category": category, "ok": bool(ok),
            "expected": expected, "observed": observed, "detail": detail,
        })

    def check(self, cid, category, base, setup, expected_exit, expected_status,
              extra=None, note=""):
        """Run one synthetic case and record pass/fail.

        setup(base) returns dict(root, ev, out, run_dir?, artifact_dir?, bundle_dir?)
        extra(res, base) returns (ok, detail) for additional assertions.
        """
        try:
            ctx = setup(base)
            res = invoke_gate(
                self.gate, ctx["root"], ctx["ev"], ctx["out"],
                run_dir=ctx.get("run_dir"), artifact_dir=ctx.get("artifact_dir"),
                bundle_dir=ctx.get("bundle_dir"))
            verdict = res["verdict"] or {}
            v = verdict.get("verdict", {}) if isinstance(verdict, dict) else {}
            status = v.get("status")
            ok = res["exit"] == expected_exit and status == expected_status
            details = []
            if res["load_error"]:
                ok = False
                details.append("json load error: " + res["load_error"])
            if extra is not None and res["verdict"] is not None:
                ex_ok, ex_detail = extra(res, base)
                if not ex_ok:
                    ok = False
                    if ex_detail:
                        details.append(ex_detail)
            observed = f"exit={res['exit']} status={status}"
            if res["exit"] != expected_exit or status != expected_status:
                blockers = v.get("blockers", []) if isinstance(v, dict) else []
                reason = blockers[0] if blockers else (
                    res["stderr"].strip().splitlines()[-1] if res["stderr"].strip() else "")
                observed += " reason=" + self.sanitize(reason, base)[:180]
            self.add(cid, category, ok,
                     f"exit={expected_exit} status={expected_status}",
                     observed, " | ".join(details) if details else note)
        except Exception as exc:  # noqa: BLE001 - audit must continue
            self.add(cid, category, False,
                     f"exit={expected_exit} status={expected_status}",
                     f"exception={type(exc).__name__}: {exc}", note)

    # --- helper context builders -------------------------------------------
    @staticmethod
    def _ctx(base, *, statuses=None, record="placeholder", record_overrides=None,
             record_fields=None, record_omit=(), anchor="both", host_statuses=None,
             include_component_evidence=True, files_mutator=None, comp_mutator=None,
             manifest_mutator=None, run="none", run_dir=None, run_kwargs=None,
             signoff_kwargs=None, table_col5=None, gate_keys=None,
             omit_rows=()):
        root = base / "root"
        manifest_sha = "0" * 64
        rd = run_dir
        if run == "pass":
            rd, manifest_sha = make_run(base, **(run_kwargs or {}))
        # Hardened gate contract: PASS rows must reference the verified run's
        # manifest SHA-256 in column 5.  Default positive fixtures supply it
        # automatically; adversarial probes can still override table_col5.
        if table_col5 is None:
            has_pass = statuses is not None and any(s == "PASS" for s in statuses)
            table_col5 = manifest_sha if (run == "pass" and has_pass) else "fixture"
        values = default_record_values(manifest_sha)
        if record_overrides:
            values.update(record_overrides)
        signoff_kwargs = dict(signoff_kwargs or {})
        if record == "placeholder":
            signoff_kwargs["placeholder_record"] = True
        make_signoff(root, statuses, record_values=values,
                     record_fields=record_fields, record_omit=record_omit,
                     gate_keys=gate_keys, omit_rows=omit_rows, table_col5=table_col5,
                     **signoff_kwargs)
        ev = make_host_bundle(
            base / "evidence", host_statuses, anchor=anchor,
            include_component_evidence=include_component_evidence,
            files_mutator=files_mutator, comp_mutator=comp_mutator,
            manifest_mutator=manifest_mutator)
        return {"root": root, "ev": ev, "out": base / "verdict.json",
                "run_dir": rd}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gate", default=None,
                        help="path to release_gate.py (default: tools/ps4/release_gate/release_gate.py)")
    parser.add_argument("--json-out", default=None,
                        help="write machine-readable audit JSON here")
    parser.add_argument("--strict-hardened", action="store_true",
                        help="fail (exit 1) if any hardening gap is observed")
    parser.add_argument("--gate-ref", default="",
                        help="free-form provenance label recorded in JSON")
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[3]
    gate = Path(args.gate) if args.gate else repo_root / "tools" / "ps4" / "release_gate" / "release_gate.py"
    if not gate.is_file():
        print(f"GATE NOT FOUND: {gate} (pass --gate PATH to the owner release_gate.py)",
              file=sys.stderr)
        return 1
    gate_sha = sha256_file(gate)
    audit = Audit(gate)

    with tempfile.TemporaryDirectory(prefix="p85_agent41_audit_") as td:
        tmp = Path(td)

        # ------------------------------------------------------------------
        # 0. Built-in selftest + CLI smoke
        # ------------------------------------------------------------------
        proc = subprocess.run([sys.executable, str(gate), "--selftest"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, encoding="utf-8", errors="replace", timeout=120)
        m = re.search(r"SELFTEST (\d+)/(\d+) checks passed", proc.stdout)
        selftest_ok = proc.returncode == 0 and bool(m) and m.group(1) == m.group(2)
        audit.add("gate_selftest", "selftest", selftest_ok,
                  "exit=0 SELFTEST n/n", f"exit={proc.returncode} {m.group(0) if m else 'no SELFTEST line'}")

        proc_help = subprocess.run([sys.executable, str(gate), "--help"],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, encoding="utf-8", errors="replace", timeout=120)
        audit.add("gate_help_cli", "selftest", proc_help.returncode == 0 and "--evidence-dir" in proc_help.stdout,
                  "exit=0 with --evidence-dir in help", f"exit={proc_help.returncode}")

        # Human-readable + --json-out CLI run (host baseline)
        b = tmp / "cli_human"
        ctx = audit._ctx(b)
        proc_cli = subprocess.run(
            [sys.executable, str(gate), "--root", str(ctx["root"]),
             "--evidence-dir", str(ctx["ev"]), "--json-out", str(ctx["out"])],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", errors="replace", timeout=120)
        has_line = "RELEASE GATE VERDICT: PENDING_CONSOLE (exit 3)" in proc_cli.stdout
        out_ok = ctx["out"].is_file()
        audit.add("cli_human_summary_and_json_out", "selftest",
                  proc_cli.returncode == 3 and has_line and out_ok,
                  "exit=3 human verdict line + json file",
                  f"exit={proc_cli.returncode} human_line={has_line} json_file={out_ok}")

        # ------------------------------------------------------------------
        # 1. Contract: evidence bundle fail-closed behavior
        # ------------------------------------------------------------------
        def c_missing_ev(base):
            root = base / "root"
            make_signoff(root, ["PENDING"] * 12, placeholder_record=True)
            return {"root": root, "ev": base / "does-not-exist", "out": base / "v.json"}
        audit.check("missing_evidence_dir", "contract", tmp / "c01", c_missing_ev, 2, "BLOCKED",
                    extra=lambda r, b: (any("evidence directory not found" in x for x in r["verdict"]["verdict"]["blockers"]),
                                        "blocker must mention missing evidence directory"))

        def c_missing_components(base):
            root = base / "root"
            make_signoff(root, ["PENDING"] * 12, placeholder_record=True)
            (base / "evidence").mkdir(parents=True)
            return {"root": root, "ev": base / "evidence", "out": base / "v.json"}
        audit.check("missing_components_json", "contract", tmp / "c02", c_missing_components, 2, "BLOCKED")

        def c_malformed_components(base):
            ctx = audit._ctx(base)
            (ctx["ev"] / "components.json").write_text("{not-json", encoding="utf-8")
            return ctx
        audit.check("malformed_components_json", "contract", tmp / "c03", c_malformed_components, 2, "BLOCKED")

        def c_wrong_schema(base):
            ctx = audit._ctx(base)
            doc = json.loads((ctx["ev"] / "components.json").read_text(encoding="utf-8"))
            doc["schema"] = "wrong.schema.v1"
            write_json(ctx["ev"] / "components.json", doc)
            return ctx
        audit.check("wrong_components_schema", "contract", tmp / "c04", c_wrong_schema, 2, "BLOCKED")

        def c_missing_component(base):
            return audit._ctx(base, comp_mutator=lambda cs: [c for c in cs if c["id"] != "docs_claims"])
        def x_missing_component(res, base):
            comps = res["verdict"].get("components", [])
            missing = [c for c in comps if c["id"] == "docs_claims" and c["status"] == "MISSING"]
            return bool(missing), "docs_claims must be reported MISSING"
        audit.check("missing_required_component", "contract", tmp / "c05", c_missing_component, 2, "BLOCKED",
                    extra=x_missing_component)

        audit.check("failing_host_component", "contract", tmp / "c06",
                    lambda b: audit._ctx(b, host_statuses={"no_placeholder": "FAIL"}), 2, "BLOCKED")
        audit.check("pending_host_component", "contract", tmp / "c07",
                    lambda b: audit._ctx(b, host_statuses={"p34_performance": "PENDING"}), 2, "BLOCKED")
        audit.check("no_hash_anchor", "contract", tmp / "c08",
                    lambda b: audit._ctx(b, anchor="none"), 2, "BLOCKED")

        def c_tampered(base):
            ctx = audit._ctx(base)
            p = ctx["ev"] / "components" / "host_build_tests.json"
            p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
            return ctx
        def x_tampered(res, base):
            text = " ".join(res["verdict"]["verdict"]["blockers"]).lower()
            return ("sha256 mismatch" in text or "mismatch" in text), "blocker must mention sha256/size mismatch"
        audit.check("tampered_evidence_file", "contract", tmp / "c09", c_tampered, 2, "BLOCKED",
                    extra=x_tampered)

        def mut_files_bad(entry):
            def f(files):
                files = list(files)
                files.append({"path": entry, "bytes": 1, "sha256": "0" * 64})
                return files
            return f
        audit.check("host_path_traversal_dotdot", "contract", tmp / "c10",
                    lambda b: audit._ctx(b, files_mutator=mut_files_bad("../outside.txt")), 2, "BLOCKED")
        audit.check("host_path_absolute_rejected", "contract", tmp / "c11",
                    lambda b: audit._ctx(b, files_mutator=mut_files_bad("/etc/passwd")), 2, "BLOCKED")
        audit.check("host_path_backslash_traversal", "contract", tmp / "c12",
                    lambda b: audit._ctx(b, files_mutator=mut_files_bad("..\\outside.txt")), 2, "BLOCKED")
        audit.check("host_path_drive_prefix", "contract", tmp / "c13",
                    lambda b: audit._ctx(b, files_mutator=mut_files_bad("C:/Windows/win.ini")), 2, "BLOCKED")

        def c_dup_entry(base):
            def f(files):
                files = list(files)
                files.append(dict(files[0]))
                return files
            return audit._ctx(base, files_mutator=f)
        audit.check("duplicate_manifest_entry", "contract", tmp / "c14", c_dup_entry, 2, "BLOCKED")

        def c_bad_comp_sha(base):
            def m(comps):
                comps = list(comps)
                comps[0] = dict(comps[0])
                comps[0]["evidence"] = [{"path": f"components/{comps[0]['id']}.json", "sha256": "0" * 64}]
                return comps
            return audit._ctx(base, comp_mutator=m)
        audit.check("component_evidence_sha_mismatch", "contract", tmp / "c15", c_bad_comp_sha, 2, "BLOCKED")

        def c_size_mismatch(base):
            def f(files):
                files = list(files)
                files[0] = dict(files[0]); files[0]["bytes"] = files[0]["bytes"] + 1
                return files
            return audit._ctx(base, files_mutator=f)
        audit.check("manifest_size_mismatch", "contract", tmp / "c16", c_size_mismatch, 2, "BLOCKED")

        # ------------------------------------------------------------------
        # 2. Contract: host baseline / console PENDING semantics
        # ------------------------------------------------------------------
        def x_pending_baseline(res, base):
            v = res["verdict"]["verdict"]
            cg = res["verdict"]["console_gates"]
            ok = (v.get("release_ready") is False and v.get("host_checks_passed") is True
                  and len(v.get("console_pending", [])) == 12
                  and cg.get("gates_pass") == 0 and cg.get("gates_pending") == 12
                  and cg.get("gates_fail") == 0 and res["verdict"].get("schema") == VERDICT_SCHEMA)
            return ok, "release_ready=false host_checks_passed=true 12 console_pending schema ok"
        audit.check("host_pass_12_pending", "contract", tmp / "c17",
                    lambda b: audit._ctx(b, anchor="both"), 3, "PENDING_CONSOLE", extra=x_pending_baseline)

        def c_extra_host_file(base):
            ctx = audit._ctx(base, anchor="components")
            (ctx["ev"] / "notes.txt").write_text("extra unlisted host note", encoding="utf-8")
            return ctx
        audit.check("extra_unlisted_host_file_allowed", "contract", tmp / "c18", c_extra_host_file, 3,
                    "PENDING_CONSOLE",
                    extra=lambda r, b: (r["verdict"]["verdict"]["host_checks_passed"] is True,
                                        "host_checks_passed must remain true"))

        audit.check("anchor_components_only", "contract", tmp / "c19",
                    lambda b: audit._ctx(b, anchor="components"), 3, "PENDING_CONSOLE")
        audit.check("anchor_manifest_only", "contract", tmp / "c20",
                    lambda b: audit._ctx(b, anchor="manifest"), 3, "PENDING_CONSOLE")
        audit.check("anchor_components_mapping", "contract", tmp / "c21",
                    lambda b: audit._ctx(b, anchor="mapping_components"), 3, "PENDING_CONSOLE")

        # ------------------------------------------------------------------
        # 3. Contract: sign-off table parsing and console truth
        # ------------------------------------------------------------------
        audit.check("console_fail_row", "contract", tmp / "c22",
                    lambda b: audit._ctx(b, statuses=["FAIL"] + ["PENDING"] * 11), 2, "BLOCKED")
        audit.check("console_invalid_status", "contract", tmp / "c23",
                    lambda b: audit._ctx(b, statuses=["DONE"] + ["PENDING"] * 11), 2, "BLOCKED")
        audit.check("console_gate_key_mismatch", "contract", tmp / "c24",
                    lambda b: audit._ctx(b, gate_keys=["wrong_key"] + GATE_KEYS[1:]), 2, "BLOCKED")
        audit.check("signoff_table_11_rows", "contract", tmp / "c25",
                    lambda b: audit._ctx(b, omit_rows=(11,)), 2, "BLOCKED")

        def c_missing_signoff(base):
            ctx = audit._ctx(base)
            (ctx["root"] / "docs" / "ps4" / "release_signoff.md").unlink()
            return ctx
        audit.check("signoff_doc_missing", "contract", tmp / "c26", c_missing_signoff, 2, "BLOCKED")

        def x_fabricated(res, base):
            text = " ".join(res["verdict"]["verdict"]["blockers"]).lower()
            return ("fabricated" in text or "unverified" in text), "blocker must call out fabricated/unverified PASS"
        audit.check("fabricated_pass_no_run_dir", "contract", tmp / "c27",
                    lambda b: audit._ctx(b, statuses=["PASS"] * 12, record="complete"),
                    2, "BLOCKED", extra=x_fabricated)
        audit.check("pass_row_missing_run_dir_path", "contract", tmp / "c28",
                    lambda b: audit._ctx(b, statuses=["PASS"] * 12, record="complete",
                                         run_dir=b / "no-such-run"), 2, "BLOCKED")

        def c_partial(base):
            st = ["PASS"] + ["PENDING"] * 11
            return audit._ctx(base, statuses=st, record="placeholder", run="pass")
        def x_partial(res, base):
            v = res["verdict"]["verdict"]
            cg = res["verdict"]["console_gates"]
            ok = (cg.get("status") == "PARTIAL" and cg.get("gates_pass") == 1
                  and cg.get("gates_pending") == 11 and cg.get("run_dir_verified") is True
                  and v.get("release_ready") is False and v.get("host_checks_passed") is True)
            return ok, "console_gates.status=PARTIAL 1 PASS / 11 PENDING verified run"
        audit.check("partial_pass_verified_run", "contract", tmp / "c29", c_partial, 3,
                    "PENDING_CONSOLE", extra=x_partial)

        # ------------------------------------------------------------------
        # 4. Contract: device run dir verification for console PASS claims
        # ------------------------------------------------------------------
        full_pass = ["PASS"] * 12
        audit.check("run_tampered_file_rejected", "contract", tmp / "c30",
                    lambda b: audit._ctx(b, statuses=full_pass, record="complete",
                                         run="pass", run_kwargs={"tamper_file": True}),
                    2, "BLOCKED")
        audit.check("run_extra_unlisted_file_rejected", "contract", tmp / "c31",
                    lambda b: audit._ctx(b, statuses=full_pass, record="complete", run="pass",
                                         run_kwargs={"extra_files": {"logs/extra.log": "extra"}}),
                    2, "BLOCKED")
        audit.check("run_manifest_traversal_rejected", "contract", tmp / "c32",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"manifest_mutator": lambda m: {
                            **m, "file_count": len(m["files"]) + 1,
                            "files": m["files"] + [{"path": "../outside.txt", "bytes": 1, "sha256": "0" * 64}]}}),
                    2, "BLOCKED")
        audit.check("run_record_overall_not_pass", "contract", tmp / "c33",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"record_mutator": lambda r, s: r.update({"overall": "pending"})}),
                    2, "BLOCKED")
        audit.check("run_record_full_startup_false", "contract", tmp / "c34",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"record_mutator": lambda r, s: r.update({"full_startup": False})}),
                    2, "BLOCKED")
        audit.check("run_record_one_subsystem_pending", "contract", tmp / "c35",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"record_mutator": lambda r, s: r["subsystems"].update({"ui_2d": {"status": "pending"}})}),
                    2, "BLOCKED")
        audit.check("run_record_summary_mismatch", "contract", tmp / "c36",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"record_mutator": lambda r, s: r["summary"].update({"pass": 9})}),
                    2, "BLOCKED")
        audit.check("run_record_manifest_bad_status", "contract", tmp / "c37",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"record_mutator": lambda r, s: r["manifest"].update({"status": "mismatch"})}),
                    2, "BLOCKED")
        audit.check("run_record_manifest_sha_mismatch", "contract", tmp / "c38",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"record_mutator": lambda r, s: r["manifest"].update({"sha256": "0" * 64})}),
                    2, "BLOCKED")
        audit.check("run_manifest_file_count_mismatch", "contract", tmp / "c39",
                    lambda b: audit._ctx(
                        b, statuses=full_pass, record="complete", run="pass",
                        run_kwargs={"manifest_mutator": lambda m: {**m, "file_count": 99}}),
                    2, "BLOCKED")

        def c_release_ready(base):
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass")
        def x_release_ready(res, base):
            verdict = res["verdict"]
            v = verdict["verdict"]
            cg = verdict["console_gates"]
            ok = (verdict.get("schema") == VERDICT_SCHEMA
                  and v.get("release_ready") is True and v.get("host_checks_passed") is True
                  and v.get("blockers") == [] and cg.get("status") == "PASS"
                  and cg.get("gates_pass") == 12 and cg.get("record_complete") is True
                  and cg.get("run_dir_verified") is True)
            return ok, "RELEASE_READY schema/keys/blockers/console PASS"
        audit.check("release_ready_fixture", "contract", tmp / "c40", c_release_ready, 0,
                    "RELEASE_READY", extra=x_release_ready)

        audit.check("release_ready_control_files_allowed", "contract", tmp / "c41",
                    lambda b: audit._ctx(b, statuses=full_pass, record="complete", run="pass",
                                         run_kwargs={"control_files": True}),
                    0, "RELEASE_READY",
                    note="DEVICE_CONTROL_FILES (checklist.md/signoff.md) are intentionally excluded from manifest hashing")

        audit.check("pass_incomplete_record_placeholder", "contract", tmp / "c42",
                    lambda b: audit._ctx(b, statuses=full_pass, record="placeholder", run="pass"),
                    2, "BLOCKED")
        audit.check("pass_record_missing_expected_field", "contract", tmp / "c43",
                    lambda b: audit._ctx(b, statuses=full_pass, record="complete", record_omit=("Signed off by",), run="pass"),
                    2, "BLOCKED")

        # optional artifact/bundle dirs
        audit.check("artifact_dir_missing_blocked", "contract", tmp / "c44",
                    lambda b: {**audit._ctx(b), "artifact_dir": b / "no-artifacts"}, 2, "BLOCKED")
        audit.check("bundle_dir_missing_blocked", "contract", tmp / "c45",
                    lambda b: {**audit._ctx(b), "bundle_dir": b / "no-bundle"}, 2, "BLOCKED")

        def c_dirs_present(base):
            ctx = audit._ctx(base)
            (base / "artifacts").mkdir(); (base / "bundle").mkdir()
            ctx["artifact_dir"] = base / "artifacts"; ctx["bundle_dir"] = base / "bundle"
            return ctx
        def x_dirs_present(res, base):
            inputs = res["verdict"].get("inputs", {})
            ok = inputs.get("artifact_dir") == str(base / "artifacts") and inputs.get("bundle_dir") == str(base / "bundle")
            return ok, "inputs record artifact_dir/bundle_dir"
        audit.check("artifact_and_bundle_dirs_recorded", "contract", tmp / "c46",
                    c_dirs_present, 3, "PENDING_CONSOLE", extra=x_dirs_present)

        audit.check("duplicate_component_id", "contract", tmp / "c47",
                    lambda b: audit._ctx(b, comp_mutator=lambda cs: cs + [dict(cs[0])]),
                    2, "BLOCKED")
        audit.check("invalid_component_status", "contract", tmp / "c48",
                    lambda b: audit._ctx(b, comp_mutator=lambda cs: [
                        ({**c, "status": "pass"} if c["id"] == "host_build_tests" else c) for c in cs]),
                    2, "BLOCKED")

        def c_missing_comp_file(base):
            ctx = audit._ctx(base)
            (ctx["ev"] / "components" / "host_build_tests.json").unlink()
            return ctx
        audit.check("host_evidence_file_missing", "contract", tmp / "c49", c_missing_comp_file, 2, "BLOCKED")

        def c_run_dir_is_file(base):
            ctx = audit._ctx(base, statuses=full_pass, record="complete")
            (base / "not-a-dir.txt").write_text("not a run directory", encoding="utf-8")
            ctx["run_dir"] = base / "not-a-dir.txt"
            return ctx
        audit.check("run_dir_not_a_directory", "contract", tmp / "c50", c_run_dir_is_file, 2, "BLOCKED")

        def c_missing_run_manifest(base):
            ctx = audit._ctx(base, statuses=full_pass, record="complete", run="pass")
            (ctx["run_dir"] / "evidence_manifest.json").unlink()
            return ctx
        audit.check("run_manifest_missing", "contract", tmp / "c51", c_missing_run_manifest, 2, "BLOCKED")

        # ------------------------------------------------------------------
        # 5. Hardening probes (stricter fail-closed truth properties)
        # ------------------------------------------------------------------
        # H1: components.json with empty evidence_files list as sole anchor.
        def h_empty_components_anchor(base):
            return audit._ctx(base, anchor="empty_components",
                              include_component_evidence=False)
        def x_h_empty_anchor(res, base):
            # Desired hardened behavior: BLOCKED (no real anchored evidence).
            status = (res["verdict"] or {}).get("verdict", {}).get("status")
            return status == "BLOCKED", f"observed {status} with empty evidence_files anchor and no evidence files"
        audit.check("h01_empty_components_evidence_files_anchor", "hardening", tmp / "h01",
                    h_empty_components_anchor, 2, "BLOCKED", extra=x_h_empty_anchor)

        # H2: evidence_manifest.json with zero files as sole anchor.
        def h_empty_manifest_anchor(base):
            return audit._ctx(base, anchor="empty_manifest",
                              include_component_evidence=False)
        def x_h_empty_manifest(res, base):
            status = (res["verdict"] or {}).get("verdict", {}).get("status")
            return status == "BLOCKED", f"observed {status} with zero-file evidence_manifest anchor"
        audit.check("h02_empty_manifest_anchor", "hardening", tmp / "h02",
                    h_empty_manifest_anchor, 2, "BLOCKED", extra=x_h_empty_manifest)

        # H3: component evidence path entries without sha256 point to missing files.
        def h_ghost_component_evidence(base):
            def m(comps):
                comps = [dict(c) for c in comps]
                comps[0]["evidence"] = ["components/ghost_missing.json"]
                return comps
            return audit._ctx(base, comp_mutator=m)
        def x_h_ghost(res, base):
            status = (res["verdict"] or {}).get("verdict", {}).get("status")
            return status == "BLOCKED", f"observed {status} with nonexistent unhashed component evidence path"
        audit.check("h03_component_evidence_path_missing_unverified", "hardening", tmp / "h03",
                    h_ghost_component_evidence, 2, "BLOCKED", extra=x_h_ghost)

        # H4: run_record.manifest.sha256 absent -> README says manifest SHA match required.
        def h_manifest_sha_absent(base):
            return audit._ctx(
                base, statuses=full_pass, record="complete", run="pass",
                run_kwargs={"record_mutator": lambda r, s: r["manifest"].pop("sha256", None)})
        def x_h_manifest_sha_absent(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} when run_record.manifest.sha256 is absent"
        audit.check("h04_run_record_manifest_sha_absent_accepted", "hardening", tmp / "h04",
                    h_manifest_sha_absent, 2, "BLOCKED", extra=x_h_manifest_sha_absent)

        # H5: sign-off record 'Evidence manifest SHA-256' not cross-checked against run manifest.
        def h_record_manifest_sha_fake(base):
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass",
                              record_overrides={"Evidence manifest SHA-256": "f" * 64})
        def x_h_record_manifest_sha_fake(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} with record manifest SHA != actual manifest SHA"
        audit.check("h05_record_manifest_sha_not_cross_checked", "hardening", tmp / "h05",
                    h_record_manifest_sha_fake, 2, "BLOCKED", extra=x_h_record_manifest_sha_fake)

        # H6: sign-off record 'Run ID' not cross-checked against run_record.run_id.
        def h_record_run_id_mismatch(base):
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass",
                              record_overrides={"Run ID": "different-run-id"})
        def x_h_record_run_id(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} with record Run ID != run_record.run_id"
        audit.check("h06_record_run_id_not_cross_checked", "hardening", tmp / "h06",
                    h_record_run_id_mismatch, 2, "BLOCKED", extra=x_h_record_run_id)

        # H7: record omits the 4 canonical non-RECORD_8 fields from docs/ps4/release_signoff.md.
        def h_record_8fields_only(base):
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass",
                              record_fields=RECORD_8)
        def x_h_record_8fields(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} when 4 canonical record fields are absent"
        audit.check("h07_record_missing_4_canonical_fields", "hardening", tmp / "h07",
                    h_record_8fields_only, 2, "BLOCKED", extra=x_h_record_8fields)

        # H8: extra non-canonical failing subsystem in run_record ignored.
        def h_extra_failing_subsystem(base):
            def mut(r, s):
                r["subsystems"]["rogue_gate"] = {"status": "fail"}
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass",
                              run_kwargs={"record_mutator": mut})
        def x_h_extra_failing(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} with extra failing subsystem in run_record"
        audit.check("h08_run_record_extra_failing_subsystem", "hardening", tmp / "h08",
                    h_extra_failing_subsystem, 2, "BLOCKED", extra=x_h_extra_failing)

        # H9: summary.total mismatch ignored.
        def h_summary_total(base):
            def mut(r, s):
                r["summary"]["total"] = 99
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass",
                              run_kwargs={"record_mutator": mut})
        def x_h_summary_total(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} with run_record.summary.total=99"
        audit.check("h09_run_record_summary_total_ignored", "hardening", tmp / "h09",
                    h_summary_total, 2, "BLOCKED", extra=x_h_summary_total)

        # H10: manifest.run_id vs run_record.run_id mismatch ignored.
        def h_run_id_mismatch(base):
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass",
                              run_kwargs={"manifest_mutator": lambda m: {**m, "run_id": "other-manifest-run"}})
        def x_h_run_id_mismatch(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} with manifest.run_id != run_record.run_id"
        audit.check("h10_manifest_record_run_id_mismatch", "hardening", tmp / "h10",
                    h_run_id_mismatch, 2, "BLOCKED", extra=x_h_run_id_mismatch)

        # H11: PASS rows with '-' in the 'Verified run / manifest SHA-256' column accepted.
        def h_pass_row_no_sha(base):
            return audit._ctx(base, statuses=full_pass, record="complete", run="pass",
                              table_col5="-")
        def x_h_pass_row_no_sha(res, base):
            v = (res["verdict"] or {}).get("verdict", {})
            return v.get("status") == "BLOCKED", f"observed {v.get('status')} when PASS rows carry '-' instead of run/manifest SHA"
        audit.check("h11_pass_rows_without_manifest_sha_column", "hardening", tmp / "h11",
                    h_pass_row_no_sha, 2, "BLOCKED", extra=x_h_pass_row_no_sha)

    contract = [r for r in audit.results if r["category"] == "contract"]
    selftest = [r for r in audit.results if r["category"] == "selftest"]
    hardening = [r for r in audit.results if r["category"] == "hardening"]
    contract_failed = [r for r in contract if not r["ok"]]
    selftest_failed = [r for r in selftest if not r["ok"]]
    gaps = [r for r in hardening if not r["ok"]]
    strict_ok = (not gaps) if args.strict_hardened else True
    all_ok = not contract_failed and not selftest_failed and strict_ok

    for r in audit.results:
        label = "PASS" if r["ok"] else ("GAP" if r["category"] == "hardening" else "FAIL")
        print(f"[{label}] {r['category']:9s} {r['id']}: expected {r['expected']}; got {r['observed']}"
              + (f" ({r['detail']})" if r["detail"] and not r["ok"] else ""))
    print(f"SUMMARY selftest={len(selftest) - len(selftest_failed)}/{len(selftest)} "
          f"contract={len(contract) - len(contract_failed)}/{len(contract)} "
          f"hardening_gaps={len(gaps)}/{len(hardening)}")

    report = {
        "schema": "dgps4.p85.release-gate-independent-audit.v1",
        "generated_utc": utc_now(),
        "agent": "agent-41",
        "task": "p85",
        "role": "helper",
        "gate": {
            "path": "tools/ps4/release_gate/release_gate.py",
            "sha256": gate_sha,
            "ref": args.gate_ref,
        },
        "summary": {
            "selftest_checks": len(selftest),
            "selftest_passed": len(selftest) - len(selftest_failed),
            "contract_checks": len(contract),
            "contract_passed": len(contract) - len(contract_failed),
            "contract_failed": len(contract_failed),
            "hardening_probes": len(hardening),
            "hardening_gaps_open": len(gaps),
            "strict_hardened": bool(args.strict_hardened),
            "result": "CONTRACT_OK" if all_ok else "CONTRACT_FAILED",
            "hardening_verdict": "HARDENED_OK" if not gaps else "HARDENING_GAPS_OPEN",
        },
        "checks": audit.results,
        "hardening_gaps": [
            {"id": r["id"], "expected": r["expected"], "observed": r["observed"], "detail": r["detail"]}
            for r in gaps
        ],
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8", newline="\n")
        print(f"WROTE {out}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
