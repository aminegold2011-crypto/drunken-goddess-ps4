#!/usr/bin/env python3
"""Independent helper audit for p31's blocked PS4 hardware-validation attempt.

This tool does NOT produce or upgrade any hardware gate. It audits a p31
blocked-attempt evidence tree (copied from the owner's run dir outside git)
plus the agent-12 reachability scan and gate-status record, verifying:

  * the agent-12 reachability scan found no console endpoint (connect-only);
  * all 12 release gates are recorded PENDING (0 PASS / 12 PENDING / 0 FAIL);
  * the run-dir evidence manifest verifies byte-for-byte and has no extra files;
  * logs/ and captures/ are empty (no fabricated on-console evidence);
  * run_record.json is overall=pending with 10/10 subsystems pending;
  * signoff.md is PENDING and references the same manifest hash;
  * host_attempts_summary.json marks emulator attempts host-only/non-evidence.

Exit codes: 0 all audit checks passed; 1 an audit check failed; 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

DEFAULT_REACHABILITY = "analysis/ps4/p31/console_reachability_agent12.json"
CONTROL_FILES = {"evidence_manifest.json", "run_record.json", "checklist.md", "signoff.md"}
EXPECTED_SUBSYSTEMS = {
    "boot", "gnm_firstlight", "ui_2d", "audio", "video", "pad", "saves",
    "telemetry_fatal", "console_commands", "cleanup",
}
EXPECTED_EMPTY_DIRS = ("logs", "captures")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def add_check(checks: list[dict], cid: str, ok: bool, detail: str) -> None:
    checks.append({"id": cid, "ok": bool(ok), "detail": detail})


def safe_relpath(value: str) -> bool:
    p = Path(value)
    return bool(value) and not p.is_absolute() and ".." not in p.parts and ":" not in value


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="p31 agent-12 blocked-attempt audit")
    ap.add_argument("--run-dir", required=True, help="copy of owner's run-p31-20261230 directory")
    ap.add_argument("--gate-status", required=True, help="owner's analysis/ps4/p31/gate_status.json")
    ap.add_argument("--reachability", default=DEFAULT_REACHABILITY,
                    help="agent-12 reachability scan JSON")
    ap.add_argument("--out", help="write deterministic JSON report here")
    ap.add_argument("--json", action="store_true", help="print JSON report to stdout")
    args = ap.parse_args(argv)

    run_dir = Path(args.run_dir)
    gate_status_path = Path(args.gate_status)
    reach_path = Path(args.reachability)
    try:
        reach = load_json(reach_path)
        gate_status = load_json(gate_status_path)
    except Exception as exc:
        print(f"ERROR: cannot read input JSON: {exc}", file=sys.stderr)
        return 2
    if not run_dir.is_dir():
        print(f"ERROR: run dir not found: {run_dir}", file=sys.stderr)
        return 2

    checks: list[dict] = []

    # 1. Agent-12 reachability scan (host-only; never hardware evidence).
    reach_ok = (
        reach.get("schema") == "dgps4.p31_console_reachability.v1"
        and reach.get("console_reachable") is False
        and reach.get("open_endpoints") == []
        and reach.get("hosts_scanned") == 8186
        and reach.get("connect_attempts") == 32744
        and reach.get("ports") == [2121, 9090, 3232, 744]
        and "connect-only" in str(reach.get("method", "")).lower()
        and set(reach.get("cidrs", [])) == {"10.1.0.0/20", "172.30.224.0/20"}
        and set(reach.get("local_ips", [])) >= {"10.1.0.5", "172.30.224.1"}
    )
    add_check(checks, "reachability.no_console_found", reach_ok,
              f"hosts={reach.get('hosts_scanned')} attempts={reach.get('connect_attempts')} "
              f"open={len(reach.get('open_endpoints', []))} cidrs={reach.get('cidrs')} "
              f"console_reachable={reach.get('console_reachable')}")

    # 2. 12-gate status record must be all PENDING and no PASS/FAIL claimed.
    gates = gate_status.get("gates", [])
    gate_numbers = [g.get("gate") for g in gates]
    gate_statuses = [g.get("status") for g in gates]
    gate_totals = gate_status.get("gate_totals", {})
    gate_ok = (
        gate_status.get("schema") == "dgps4.p31_gate_status.v1"
        and gate_status.get("release_ready") is False
        and gate_status.get("signed_off") is False
        and len(gates) == 12
        and gate_numbers == list(range(1, 13))
        and gate_statuses == ["PENDING"] * 12
        and gate_totals == {"PASS": 0, "PENDING": 12, "FAIL": 0}
    )
    add_check(checks, "gates.all_12_pending", gate_ok,
              f"count={len(gates)} statuses={sorted(set(gate_statuses))} totals={gate_totals}")

    # 3. Evidence manifest + run-dir files.
    manifest_path = run_dir / "evidence_manifest.json"
    manifest = None
    manifest_sha = ""
    if manifest_path.is_file():
        try:
            manifest = load_json(manifest_path)
            manifest_sha = sha256_file(manifest_path)
        except Exception as exc:
            add_check(checks, "manifest.parse", False, f"cannot parse manifest: {exc}")
    else:
        add_check(checks, "manifest.exists", False, "evidence_manifest.json missing")

    file_hashes: dict[str, dict] = {}
    manifest_entries_ok = False
    if manifest is not None:
        entries = manifest.get("files", [])
        entry_paths = [e.get("path") for e in entries]
        total_bytes = 0
        entries_ok = (
            manifest.get("schema") == "dgps4.evidence.v1"
            and manifest.get("run_id") == "p31-20261230"
            and manifest.get("file_count") == 3
            and len(entries) == 3
            and all(isinstance(p, str) and safe_relpath(p) for p in entry_paths)
        )
        for entry in entries:
            rel = entry.get("path", "")
            target = run_dir / rel
            if not safe_relpath(rel) or not target.is_file():
                entries_ok = False
                continue
            data = target.read_bytes()
            digest = sha256_bytes(data)
            total_bytes += len(data)
            file_hashes[rel] = {"bytes": len(data), "sha256": digest}
            if len(data) != entry.get("bytes") or digest != entry.get("sha256"):
                entries_ok = False
        if total_bytes != manifest.get("total_bytes"):
            entries_ok = False
        # No extra files besides manifest-listed files + root control files.
        all_files = sorted(p.relative_to(run_dir).as_posix()
                           for p in run_dir.rglob("*") if p.is_file())
        extras = sorted(set(all_files) - set(entry_paths) - CONTROL_FILES)
        if extras:
            entries_ok = False
        manifest_entries_ok = entries_ok
        add_check(checks, "manifest.entries_verified", manifest_entries_ok,
                  f"checked={len(entries)} total_bytes={total_bytes} extras={extras} "
                  f"manifest_sha256={manifest_sha}")
        add_check(checks, "manifest.sha256_matches_run_record",
                  manifest_sha == load_json(run_dir / "run_record.json").get("manifest", {}).get("sha256"),
                  f"manifest={manifest_sha}")

    # 4. logs/ and captures/ must be empty (no fabricated hardware evidence).
    empty_dirs = {}
    for dirname in EXPECTED_EMPTY_DIRS:
        d = run_dir / dirname
        files = sorted(p.relative_to(run_dir).as_posix()
                       for p in d.rglob("*") if p.is_file()) if d.is_dir() else None
        empty_dirs[dirname] = files
    empty_ok = all(v == [] for v in empty_dirs.values())
    add_check(checks, "evidence.logs_and_captures_empty", empty_ok,
              f"logs={empty_dirs.get('logs')} captures={empty_dirs.get('captures')}")

    # 5. run_record.json must be overall pending, 10/10 pending, manifest ok.
    rr_path = run_dir / "run_record.json"
    rr = load_json(rr_path) if rr_path.is_file() else {}
    subs = rr.get("subsystems", {})
    rr_ok = (
        rr.get("schema") == "dgps4.device_run.v1"
        and rr.get("run_id") == "p31-20261230"
        and rr.get("full_startup") is True
        and rr.get("overall") == "pending"
        and rr.get("summary") == {"pass": 0, "fail": 0, "pending": 10, "total": 10}
        and rr.get("manifest", {}).get("status") == "ok"
        and rr.get("manifest", {}).get("checked") == 3
        and set(subs) == EXPECTED_SUBSYSTEMS
        and all(v.get("status") == "pending" for v in subs.values())
    )
    add_check(checks, "run_record.pending_10_of_10", rr_ok,
              f"overall={rr.get('overall')} summary={rr.get('summary')} "
              f"subsystems_pending={sum(1 for v in subs.values() if v.get('status') == 'pending')}")

    # 6. signoff.md must state PENDING and reference the manifest hash.
    so_path = run_dir / "signoff.md"
    so_text = so_path.read_text(encoding="utf-8") if so_path.is_file() else ""
    so_ok = (
        "Overall: **PENDING**" in so_text
        and f"sha256={manifest_sha}" in so_text
        and "pass=0 fail=0 pending=10 total=10" in so_text
    )
    add_check(checks, "signoff.pending_matches_manifest", so_ok,
              f"signoff_sha256={sha256_file(so_path) if so_path.is_file() else ''}")

    # 7. Host-only emulator summary must disclaim hardware evidence.
    ha_path = run_dir / "host_attempts_summary.json"
    ha = load_json(ha_path) if ha_path.is_file() else {}
    ha_ok = (
        ha.get("schema") == "dgps4.p31_host_attempts.v1"
        and ha.get("host_only") is True
        and ha.get("hardware_evidence") is False
        and len(ha.get("emulator", {}).get("attempts", [])) == 8
        and ha.get("emulator", {}).get("attempts", [{}])[0].get("id") == "runtime_v001"
    )
    add_check(checks, "host_attempts.non_evidence_disclaimer", ha_ok,
              f"host_only={ha.get('host_only')} hardware_evidence={ha.get('hardware_evidence')} "
              f"attempts={len(ha.get('emulator', {}).get('attempts', []))}")

    # 8. Gate-status key hashes must agree with the run-dir hashes.
    key_hashes = gate_status.get("key_hashes", {})
    hash_mismatches = []
    for name in ("run_record.json", "signoff.md", "checklist.md", "console_plan.json",
                 "console_reachability.json", "host_attempts_summary.json", "evidence_manifest.json"):
        target = run_dir / name
        actual = sha256_file(target) if target.is_file() else None
        expected = key_hashes.get(name)
        if actual is None or expected != actual:
            hash_mismatches.append({"file": name, "expected": expected, "actual": actual})
    add_check(checks, "gate_status.key_hashes_match_run_dir", not hash_mismatches,
              f"mismatches={hash_mismatches}")

    # Record all run-dir file hashes (including control files) for the report.
    for p in sorted(run_dir.rglob("*")):
        if p.is_file():
            rel = p.relative_to(run_dir).as_posix()
            if rel not in file_hashes:
                data = p.read_bytes()
                file_hashes[rel] = {"bytes": len(data), "sha256": sha256_bytes(data)}

    audit_ok = all(c["ok"] for c in checks)
    report = {
        "schema": "dgps4.p31_agent12_audit.v1",
        "task": "p31",
        "agent": 12,
        "role": "helper",
        "audit_ok": audit_ok,
        "hardware_evidence": False,
        "hardware_gates_summary": {"PASS": 0, "PENDING": 12, "FAIL": 0},
        "hardware_gates_note": "No PS4 console was reachable from agent-12 (or owner); all 12 release gates remain PENDING. This audit only verifies the blocked-attempt record is truthful and internally consistent.",
        "reachability": {
            "schema": reach.get("schema"),
            "hosts_scanned": reach.get("hosts_scanned"),
            "connect_attempts": reach.get("connect_attempts"),
            "open_endpoints": reach.get("open_endpoints"),
            "console_reachable": reach.get("console_reachable"),
            "cidrs": reach.get("cidrs"),
            "ports": reach.get("ports"),
            "local_ips": reach.get("local_ips"),
            "duration_s": reach.get("duration_s"),
            "file_sha256": sha256_file(reach_path),
        },
        "gate_status": {
            "statuses": gate_statuses,
            "gate_totals": gate_totals,
            "release_ready": gate_status.get("release_ready"),
            "signed_off": gate_status.get("signed_off"),
            "file_sha256": sha256_file(gate_status_path),
        },
        "run_dir_files": dict(sorted(file_hashes.items())),
        "checks": checks,
        "check_count": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
    }
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    if args.json:
        sys.stdout.write(text)
    else:
        print(f"AUDIT {'OK' if audit_ok else 'FAIL'} checks={report['checks_passed']}/{report['check_count']} "
              f"gates=PENDING(12) console_reachable={reach.get('console_reachable')} "
              f"run_files={len(file_hashes)} manifest_sha256={manifest_sha}")
        for c in checks:
            print(f"{'PASS' if c['ok'] else 'FAIL'} {c['id']}: {c['detail']}")
    return 0 if audit_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
