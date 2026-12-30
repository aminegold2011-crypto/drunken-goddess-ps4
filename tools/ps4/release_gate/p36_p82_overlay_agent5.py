#!/usr/bin/env python3
"""p36 helper (agent-5): independent p82 + p36 cross-branch overlay check.

p82 (`agent-32/p82`) adds the wave-5 device marker contract and marker selftest
on top of main; p36 (`agent-54/p36`) hardens the capture validators in
`scripts/ps4/device/device_run.py`.  Neither branch is merged to main yet, so a
merge of both is needed before the hardware run.  This script builds throwaway
overlays in a temporary directory via `git archive` plus branch diffs (never
touches the working tree, never opens a socket, never claims hardware
evidence), runs the real device scripts against synthetic fixtures, and applies
the two companion proposal patches when requested:

  patches/p82_agent5_fixture_compat.patch   p82 valid PNG/JPEG/MP4 fixtures and
                                            STALE-15 anchor line 588 -> 962
  patches/p36_agent5_media_hardening.patch  p36 WebM/MKV Cluster bounds, MP4
                                            ftyp/mvhd, PNG filter/PLTE, JPEG
                                            entropy checks

Scenarios:
  p82_alone                 main + p82 (sanity: 118/118, validate-spec 16/16)
  p36_alone                 main + p36 (sanity: selftest 116/116, probe_run 18/18)
  p36_p82_unpatched         main + p36 + p82 as the branches stand today
                            (records the 105/118 + 14/16 merge incompatibility)
  p36_p82_with_p82_patch    main + p36 + p82 + p82 fixture/anchor patch
                            (must be fully green on p36 @ 3a01b23)
  p36_p82_with_both_patches main + p36 + p82 + both proposal patches; the p36
                            hardening patch shifts device_run.py lines by +63,
                            so STALE-15 anchor 962 moves to 1025 and must be
                            refreshed when that patch lands; this scenario
                            checks that all capture checks still pass and only
                            the stale anchor differs

Exit codes:
  0  patched overlay and both branch-alone sanity scenarios are fully green
  2  a scenario failed / patch did not apply / expected controls regressed
  1  usage or I/O error

Usage:
  python tools/ps4/release_gate/p36_p82_overlay_agent5.py \
      --out analysis/ps4/p36/agent5_p82_overlay.json
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p36.p82_overlay_agent5.v1"
VERIFIER_VERSION = "1.0"
HERE = Path(__file__).resolve().parent
REPO_DEFAULT = HERE.parents[2]
P36_PATCH = HERE / "patches" / "p36_agent5_media_hardening.patch"
P82_PATCH = HERE / "patches" / "p82_agent5_fixture_compat.patch"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def git(repo: Path, *args: str, text: bool = False) -> bytes | str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=True,
    )
    if text:
        return proc.stdout.decode("utf-8")
    return proc.stdout


def extract_ref(repo: Path, ref: str, dest: Path) -> str:
    commit = str(git(repo, "rev-parse", ref, text=True)).strip()
    blob = git(repo, "archive", commit)
    with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
        archive.extractall(dest, filter="data")
    return commit


def overlay_ref(repo: Path, base: str, ref: str, dest: Path) -> list[str]:
    raw = git(repo, "diff", "--name-status", f"{base}...{ref}", text=True)
    applied: list[str] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0]
        name = parts[1]
        target = dest / name
        if status.startswith("D"):
            if target.exists():
                target.unlink()
            applied.append(f"D:{name}")
            continue
        data = git(repo, "show", f"{ref}:{name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        applied.append(f"{status}:{name}")
    return sorted(applied)


def apply_patch(overlay: Path, patch: Path) -> dict:
    proc = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", str(patch)],
        cwd=str(overlay),
        capture_output=True,
        text=True,
    )
    return {
        "path": str(patch),
        "sha256": sha256_file(patch),
        "rc": proc.returncode,
        "stderr": proc.stderr.strip()[:500],
    }


def run_python(overlay: Path, script: str, *args: str, timeout: float = 300.0) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(overlay / "scripts" / "ps4" / "device" / script), *args],
        cwd=str(overlay),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )


def parse_selftest(proc: subprocess.CompletedProcess[str]) -> dict:
    match = re.search(r"SELFTEST (\d+)/(\d+) checks passed", proc.stdout)
    passed = int(match.group(1)) if match else -1
    total = int(match.group(2)) if match else -1
    failed = re.findall(r"^FAIL (\S+): (.*)$", proc.stdout, flags=re.MULTILINE)
    return {
        "rc": proc.returncode,
        "passed": passed,
        "total": total,
        "ok": proc.returncode == 0 and passed == total and total > 0,
        "failed_checks": [{"name": name, "detail": detail} for name, detail in failed],
        "stderr": proc.stderr.strip()[:500],
    }


def parse_probe_selftest(proc: subprocess.CompletedProcess[str]) -> dict:
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {}
    summary = payload.get("summary", {})
    return {
        "rc": proc.returncode,
        "ok": bool(
            proc.returncode == 0
            and payload.get("ok") is True
            and payload.get("network_attempted") is False
            and summary.get("failed") == 0
            and summary.get("passed") == summary.get("checks")
        ),
        "summary": summary,
        "stderr": proc.stderr.strip()[:500],
    }


def parse_marker_selftest(proc: subprocess.CompletedProcess[str]) -> dict:
    match = re.search(r"MARKER-SELFTEST (\d+)/(\d+) checks passed", proc.stdout)
    passed = int(match.group(1)) if match else -1
    total = int(match.group(2)) if match else -1
    failed_line = next((line for line in proc.stdout.splitlines() if line.startswith("FAILED: ")), "")
    failed_names = [name.strip() for name in failed_line[len("FAILED: ") :].split(",") if name.strip()]
    details = re.findall(r"^FAIL ([^:]+): (.*)$", proc.stdout, flags=re.MULTILINE)
    detail_map = {name: detail for name, detail in details}
    return {
        "rc": proc.returncode,
        "passed": passed,
        "total": total,
        "ok": proc.returncode == 0 and passed == total and total > 0,
        "failed": failed_names,
        "failed_details": [{"name": name, "detail": detail_map.get(name, "")} for name in failed_names],
        "stderr": proc.stderr.strip()[:500],
    }


def parse_validate_spec(proc: subprocess.CompletedProcess[str]) -> dict:
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {}
    checks = payload.get("checks", [])
    return {
        "rc": proc.returncode,
        "ok": bool(proc.returncode == 0 and payload.get("ok") is True),
        "passed": payload.get("passed", -1),
        "failed": payload.get("failed", -1),
        "failed_checks": [
            {"name": check.get("name", "?"), "detail": check.get("detail", "")}
            for check in checks
            if not check.get("ok")
        ],
        "stderr": proc.stderr.strip()[:500],
    }


def run_scenario(
    repo: Path,
    name: str,
    base_ref: str,
    overlay_refs: list[str],
    patches: list[Path],
    run_marker: bool = True,
    run_device: bool = True,
) -> dict:
    result: dict = {"name": name, "patch_results": [], "errors": []}
    with tempfile.TemporaryDirectory(prefix=f"dgps4-p36-p82-{name}-") as tmp_name:
        overlay = Path(tmp_name) / "tree"
        overlay.mkdir()
        try:
            result["base_commit"] = extract_ref(repo, base_ref, overlay)
            result["overlaid"] = {}
            for ref in overlay_refs:
                files = overlay_ref(repo, base_ref, ref, overlay)
                result["overlaid"][ref] = files
            for patch in patches:
                applied = apply_patch(overlay, patch)
                result["patch_results"].append(applied)
                if applied["rc"] != 0:
                    result["errors"].append(f"patch apply failed: {patch}: {applied['stderr']}")
                    return result
            if run_device:
                result["device_selftest"] = parse_selftest(run_python(overlay, "selftest.py"))
                if "device_selftest" in result and result["device_selftest"]["total"] < 0:
                    result["errors"].append("selftest.py did not print SELFTEST summary")
                result["probe_run_selftest"] = parse_probe_selftest(
                    run_python(overlay, "probe_run.py", "selftest", "--json")
                )
            if run_marker:
                result["marker_selftest"] = parse_marker_selftest(
                    run_python(overlay, "marker_selftest.py")
                )
                result["validate_spec"] = parse_validate_spec(
                    run_python(overlay, "device_markers.py", "validate-spec", "--json")
                )
        except Exception as exc:  # noqa: BLE001 - record any scenario failure
            result["errors"].append(f"{type(exc).__name__}: {exc}")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="p36 helper (agent-5) p82+p36 overlay check")
    parser.add_argument("--repo", default=str(REPO_DEFAULT))
    parser.add_argument("--main-ref", default="origin/main")
    parser.add_argument("--p36-ref", default="origin/agent-54/p36")
    parser.add_argument("--p82-ref", default="origin/agent-32/p82")
    parser.add_argument("--p36-patch", default=str(P36_PATCH))
    parser.add_argument("--p82-patch", default=str(P82_PATCH))
    parser.add_argument("--out")
    parser.add_argument("--label", default="")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    p36_patch = Path(args.p36_patch).resolve()
    p82_patch = Path(args.p82_patch).resolve()
    for path in (p36_patch, p82_patch):
        if not path.is_file():
            print(f"ERROR: patch not found: {path}", file=sys.stderr)
            return 1

    try:
        refs = {
            "main": str(git(repo, "rev-parse", args.main_ref, text=True)).strip(),
            "p36": str(git(repo, "rev-parse", args.p36_ref, text=True)).strip(),
            "p82": str(git(repo, "rev-parse", args.p82_ref, text=True)).strip(),
        }
    except subprocess.CalledProcessError as exc:
        print(f"ERROR: cannot resolve refs: {exc.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    scenarios: dict[str, dict] = {}
    print(f"p36+p82 overlay check label={args.label or '-'}")
    print(f"main={refs['main']} p36={refs['p36']} p82={refs['p82']}")
    print(f"p36_patch_sha256={sha256_file(p36_patch)}")
    print(f"p82_patch_sha256={sha256_file(p82_patch)}")

    scenarios["p82_alone"] = run_scenario(
        repo,
        "p82_alone",
        args.main_ref,
        [args.p82_ref],
        [],
        run_marker=True,
        run_device=False,
    )
    scenarios["p36_alone"] = run_scenario(
        repo,
        "p36_alone",
        args.main_ref,
        [args.p36_ref],
        [],
        run_marker=False,
        run_device=True,
    )
    scenarios["p36_p82_unpatched"] = run_scenario(
        repo,
        "p36_p82_unpatched",
        args.main_ref,
        [args.p36_ref, args.p82_ref],
        [],
        run_marker=True,
        run_device=True,
    )
    scenarios["p36_p82_with_p82_patch"] = run_scenario(
        repo,
        "p36_p82_with_p82_patch",
        args.main_ref,
        [args.p36_ref, args.p82_ref],
        [p82_patch],
        run_marker=True,
        run_device=True,
    )
    scenarios["p36_p82_with_both_patches"] = run_scenario(
        repo,
        "p36_p82_with_both_patches",
        args.main_ref,
        [args.p36_ref, args.p82_ref],
        [p36_patch, p82_patch],
        run_marker=True,
        run_device=True,
    )

    def brief(scenario: dict) -> str:
        bits = []
        if scenario.get("errors"):
            bits.append("errors=" + "; ".join(scenario["errors"]))
        if "marker_selftest" in scenario:
            ms = scenario["marker_selftest"]
            bits.append(f"marker_selftest={ms['passed']}/{ms['total']} rc={ms['rc']}")
        if "validate_spec" in scenario:
            vs = scenario["validate_spec"]
            bits.append(f"validate_spec={vs['passed']}pass/{vs['failed']}fail ok={vs['ok']}")
        if "device_selftest" in scenario:
            ds = scenario["device_selftest"]
            bits.append(f"selftest={ds['passed']}/{ds['total']} rc={ds['rc']}")
        if "probe_run_selftest" in scenario:
            pr = scenario["probe_run_selftest"]
            bits.append(f"probe_run_ok={pr['ok']}")
        return " ".join(bits)

    for key, scenario in scenarios.items():
        print(f"[{key}] {brief(scenario)}")

    def scenario_green(scenario: dict, *, need_marker: bool, need_device: bool) -> bool:
        if scenario.get("errors"):
            return False
        if need_marker:
            if not scenario.get("marker_selftest", {}).get("ok"):
                return False
            if not scenario.get("validate_spec", {}).get("ok"):
                return False
        if need_device:
            if not scenario.get("device_selftest", {}).get("ok"):
                return False
            if not scenario.get("probe_run_selftest", {}).get("ok"):
                return False
        return True

    both = scenarios["p36_p82_with_both_patches"]
    both_marker = both.get("marker_selftest", {})
    both_validate = both.get("validate_spec", {})
    both_stale_only = (
        not both.get("errors")
        and both_marker.get("failed") == ["spec.validate_live_ok", "cli.validate_spec"]
        and [c.get("name") for c in both_validate.get("failed_checks", [])]
        == ["stale.entries_anchor_in_files"]
        and both.get("device_selftest", {}).get("ok") is True
        and both.get("probe_run_selftest", {}).get("ok") is True
    )
    checks = {
        "p82_alone_green": scenario_green(scenarios["p82_alone"], need_marker=True, need_device=False),
        "p36_alone_green": scenario_green(scenarios["p36_alone"], need_marker=False, need_device=True),
        "p36_p82_with_p82_patch_green": scenario_green(
            scenarios["p36_p82_with_p82_patch"], need_marker=True, need_device=True
        ),
        "p36_p82_both_patches_only_stale_anchor": both_stale_only,
    }
    # The unpatched p36+p82 overlay is expected to stay broken until one of the
    # owners lands the fixture/anchor updates; it is recorded, not required for exit 0.
    verdict = "GREEN" if all(checks.values()) else "FAILED"
    exit_code = 0 if verdict == "GREEN" else 2
    print("checks=" + json.dumps(checks, sort_keys=True))
    print(f"VERDICT {verdict} exit={exit_code}")

    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = repo / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": SCHEMA,
            "verifier_version": VERIFIER_VERSION,
            "label": args.label,
            "generated_at": utc_now(),
            "repo": str(repo),
            "refs": refs,
            "patches": {
                "p36": {"path": str(p36_patch), "sha256": sha256_file(p36_patch)},
                "p82": {"path": str(p82_patch), "sha256": sha256_file(p82_patch)},
            },
            "checks": checks,
            "verdict": verdict,
            "exit_code": exit_code,
            "scenarios": scenarios,
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
            },
        }
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"WROTE {out_path} sha256={sha256_file(out_path)}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
