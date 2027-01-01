#!/usr/bin/env python3
"""p15 helper (agent-2): reproducible LIVE verification of recovered p04/p05 logic.

Unlike the static validators (which check committed derived evidence against
itself), this tool re-derives the evidence from the **original** UE 5.8 shipping
executable and cooked IoStore containers in the local cache:

  1. p04 bar/drink/skill rules:
       verify_bar_rules_recovered.py --check --exe <shipping exe>
     re-checks the exe sha256/size and all 66 raw exe signatures via PE section
     mapping and byte-compares the generated evidence outputs.
  2. p05 bar state machine:
     builds the 27-asset list cited by every transition kismet citation (mapped
     through the committed iostore package inventory), runs the existing C#
     StateProbe against the real pak/ucas/utoc containers using a .usmap freshly
     generated from the shipping exe, then runs
       validate_bar_state_machine.py --repo . --probe <probe> --exe <exe>
     to re-derive all 153 Kismet citations and 30 native prefix32 anchors.
  3. Generated-data drift gate:
       gen_bar_rules_data.py --check
     (byte drift only; typed rank-map semantics are audited separately).
  4. Python unit/parity checks (p05 state-machine tests, p14 parity unit tests,
     seed parity gate -- synthetic only, no original captures).
  5. Independent C++ build + run of the dg_bar_rules_tests,
     dg_bar_runtime_tests and dg_gameplay_session_tests executables.

The resulting evidence JSON is deterministic (no timestamps, temp paths or
machine-specific tool versions) and can be drift-checked with `--check`.

Prerequisites:
  * Original cache populated: `python bin/ps4-fetch.py ensure`
    (default C:\\dgps4-cache\\original on Windows; override with --cache).
  * Python `pefile` (used by the state-machine anchor verifier).
  * .NET SDK (StateProbe; auto-built if the Release DLL is missing).
  * CMake + Ninja + a C++17 compiler for the C++ test targets
    (use --skip-cpp to skip on hosts without a toolchain).

Usage:
  python tools/gameplay/p15_agent2_live_verify.py
  python tools/gameplay/p15_agent2_live_verify.py --check
  python tools/gameplay/p15_agent2_live_verify.py --cxx g++ --skip-cpp

Exit codes: 0 PASS (or --check identical), 1 verification failure / evidence
drift, 2 missing prerequisites/cache.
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
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "dgps4.p15_agent2_live_verify/1"
DEFAULT_EVIDENCE = Path("analysis/gameplay/p15_agent2_live_verify_evidence.json")

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]

RECOVERED_RULES = ROOT / "analysis" / "gameplay" / "bar_rules_recovered.json"
RECOVERED_STATE = ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
PACKAGE_INVENTORY = ROOT / "analysis" / "iostore" / "packages.jsonl"
STATE_PROBE_PROJECT = ROOT / "tools" / "gameplay" / "state_probe" / "StateProbe.csproj"
STATE_PROBE_DLL = (
    ROOT / "tools" / "gameplay" / "state_probe" / "bin" / "Release" / "net10.0" / "StateProbe.dll"
)

INPUT_HASH_FILES = (
    "analysis/gameplay/bar_rules_recovered.json",
    "analysis/gameplay/bar_rule_vectors.json",
    "analysis/gameplay/bar_rules_blueprints.json",
    "analysis/gameplay/bar_state_machine_recovered.json",
    "tools/gameplay/bar_rules_signatures.py",
    "tools/gameplay/bar_rules_units.json",
    "tools/gameplay/bar_rule_vectors_base.json",
    "tools/gameplay/bar_rule_vectors_extra.json",
    "tools/gameplay/bar_state_machine/validate_bar_state_machine.py",
    "tools/gameplay/state_probe/Program.cs",
    "tools/gameplay/state_probe/StateProbe.csproj",
)


class StepFailure(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(4 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def run(cmd: List[str], cwd: Path, timeout: int = 900,
        env: Optional[Dict[str, str]] = None) -> subprocess.CompletedProcess:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=merged,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def default_cache() -> Path:
    if os.name == "nt":
        return Path(r"C:\dgps4-cache\original")
    env = os.environ.get("DG_CACHE_DIR")
    base = Path(env) if env else Path.home() / ".cache" / "dgps4"
    return base / "original"


def resolve_cache(args) -> tuple[Path, Path, Path]:
    cache = Path(args.cache).resolve() if args.cache else default_cache()
    if args.exe:
        exe = Path(args.exe).resolve()
    else:
        exe = cache / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / \
            "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    paks = cache / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks"
    return exe, paks, cache


def rel_label(path: Path, cache: Path) -> str:
    try:
        return path.resolve().relative_to(cache).as_posix()
    except ValueError:
        return path.name


def step_original_cache(exe: Path, paks: Path, cache: Path, expected: Dict[str, Any]) -> Dict[str, Any]:
    info: Dict[str, Any] = {"present": exe.is_file() and paks.is_dir()}
    if not exe.is_file():
        raise StepFailure(f"shipping exe not found: {exe} (run `python bin/ps4-fetch.py ensure`)")
    if not paks.is_dir():
        raise StepFailure(f"Paks directory not found: {paks} (run `python bin/ps4-fetch.py ensure`)")
    size = exe.stat().st_size
    digest = sha256_file(exe)
    info["exe"] = {
        "relative_path": rel_label(exe, cache.parent),
        "size": size,
        "sha256": digest,
        "matches_recovered_provenance": bool(
            size == expected.get("size") and digest == expected.get("sha256")
        ),
    }
    pak_files = []
    utoc_sha = None
    for p in sorted(paks.iterdir(), key=lambda x: x.name):
        if not p.is_file():
            continue
        entry = {"relative_path": rel_label(p, cache.parent), "size": p.stat().st_size}
        if p.suffix.lower() == ".utoc":
            utoc_sha = sha256_file(p)
        pak_files.append(entry)
    info["paks"] = {
        "files": pak_files,
        "utoc_sha256": utoc_sha,
    }
    required = [
        "PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
        "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
        "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
    ]
    info["paks"]["required_present"] = all((paks / n).is_file() for n in required)
    if not info["exe"]["matches_recovered_provenance"]:
        raise StepFailure(
            "shipping exe does not match recovered provenance: "
            f"size={size} sha256={digest}"
        )
    if not info["paks"]["required_present"]:
        raise StepFailure("required UE IoStore pak/ucas/utoc files are missing")
    return info


def step_input_hashes() -> Dict[str, str]:
    out: Dict[str, str] = {}
    for rel in INPUT_HASH_FILES:
        p = ROOT / rel
        if not p.is_file():
            raise StepFailure(f"required committed evidence input missing: {rel}")
        out[rel] = sha256_file(p)
    return out


def step_p04(exe: Path) -> Dict[str, Any]:
    cmd = [sys.executable, "tools/gameplay/verify_bar_rules_recovered.py", "--check", "--exe", str(exe)]
    proc = run(cmd, ROOT)
    text = proc.stdout
    section: Dict[str, Any] = {
        "command": "python tools/gameplay/verify_bar_rules_recovered.py --check --exe <original-exe>",
        "exit_code": proc.returncode,
    }
    exe_m = re.search(
        r"exe check PASS: sha256=([0-9a-f]{64}) signatures=(\d+)/(\d+)", text)
    if exe_m:
        section["exe_check"] = {
            "pass": True,
            "sha256": exe_m.group(1),
            "signatures_ok": int(exe_m.group(2)),
            "signatures_total": int(exe_m.group(3)),
        }
    else:
        section["exe_check"] = {"pass": False, "raw": text.strip().splitlines()[:4]}
    outputs = []
    for m in re.finditer(
            r"up to date: (\S+) \((\d+) bytes, sha256 ([0-9a-f]{64})\)", text):
        outputs.append({
            "path": m.group(1),
            "bytes": int(m.group(2)),
            "sha256": m.group(3),
        })
    section["outputs_up_to_date"] = outputs
    summary_m = re.search(r"^PASS: (.+)$", text, re.MULTILINE)
    summary: Dict[str, Any] = {}
    if summary_m:
        for k, v in re.findall(r"(\w+)=([^\s]+)", summary_m.group(1)):
            summary[k] = int(v) if v.isdigit() else v
    section["summary"] = summary
    counts_m = re.search(r"^unit vector counts: (.+)$", text, re.MULTILINE)
    counts: Dict[str, int] = {}
    if counts_m:
        counts = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", counts_m.group(1))}
    section["unit_vector_counts"] = counts
    section["stdout_summary"] = text.strip().splitlines()[-3:] if text.strip() else []
    section["pass"] = bool(
        proc.returncode == 0
        and section["exe_check"].get("pass")
        and section["exe_check"].get("signatures_ok") == section["exe_check"].get("signatures_total")
        and len(outputs) == 2
        and summary.get("units") == 24
        and summary.get("signatures") == 66
        and summary.get("vectors") == 442
    )
    if not section["pass"]:
        section["error"] = text.strip()[-2000:]
    return section


def derive_cited_assets() -> List[str]:
    recovered = load_json(RECOVERED_STATE)
    names = {
        c.split("|", 1)[0].strip()
        for t in recovered["transitions"]
        for c in t["evidence"].get("kismet_cites", [])
    }
    if not names:
        raise StepFailure("no kismet_cites found in bar_state_machine_recovered.json")
    pak_paths: Dict[str, str] = {}
    for line in PACKAGE_INVENTORY.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        pak = (obj.get("pak_path") or "").replace("\\", "/")
        base = pak.split("/")[-1]
        if base not in names:
            continue
        if "/Content/" in pak:
            rel = pak.split("/Content/", 1)[1]
        else:
            rel = pak
        if base in pak_paths and pak_paths[base] != rel:
            raise StepFailure(f"ambiguous package inventory entry for {base}: {pak_paths[base]} vs {rel}")
        pak_paths[base] = rel
    missing = sorted(n for n in names if n not in pak_paths)
    if missing:
        raise StepFailure(f"cited assets missing from package inventory: {missing}")
    return [pak_paths[n] for n in sorted(names)]


def ensure_state_probe(rebuild: bool, timeout: int) -> None:
    dotnet = shutil.which("dotnet")
    if not dotnet:
        raise StepFailure("dotnet SDK not found in PATH; required to run StateProbe")
    if rebuild or not STATE_PROBE_DLL.is_file():
        proc = run([dotnet, "build", str(STATE_PROBE_PROJECT.relative_to(ROOT)), "-c", "Release"],
                   ROOT, timeout=timeout)
        if proc.returncode != 0:
            raise StepFailure("StateProbe build failed:\n" + proc.stdout[-2000:])
    if not STATE_PROBE_DLL.is_file():
        raise StepFailure(f"StateProbe DLL missing after build: {STATE_PROBE_DLL}")


def step_p05(exe: Path, work: Path, timeout: int) -> Dict[str, Any]:
    recovered = load_json(RECOVERED_STATE)
    prov = recovered["provenance"]
    expected_usmap = prov["fresh_state_probe"]["mappings"]
    assets = derive_cited_assets()

    probe_dir = work / "state_probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = probe_dir / "tmp"
    tmp_dir.mkdir(exist_ok=True)
    assets_list = probe_dir / "assets.txt"
    assets_list.write_text("\n".join(assets) + "\n", encoding="utf-8")
    probe_out = probe_dir / "p05_state_probe.json"

    # Isolate TMP/TEMP so StateProbe generates a fresh .usmap from this exe
    # (it stores the mapping under Path.GetTempPath()).
    env = {"TMP": str(tmp_dir), "TEMP": str(tmp_dir)}
    cmd = [
        "dotnet", "tools/gameplay/state_probe/bin/Release/net10.0/StateProbe.dll",
        "--out", str(probe_out),
        "--exe", str(exe),
        "--assets", f"@{assets_list}",
    ]
    proc = run(cmd, ROOT, timeout=timeout, env=env)
    section: Dict[str, Any] = {
        "command": "dotnet tools/gameplay/state_probe --out <tmp>/p05_state_probe.json "
                   "--exe <original-exe> --assets @<derived-27-asset-list>",
        "probe_exit_code": proc.returncode,
        "assets_requested": len(assets),
        "assets_list": assets,
    }
    if proc.returncode != 0 or not probe_out.is_file():
        section["pass"] = False
        section["error"] = proc.stdout[-2000:]
        return section

    probe = load_json(probe_out)
    mappings = probe.get("mappings", {})
    section["probe"] = {
        "requested_count": probe.get("requested_count"),
        "loaded_count": probe.get("loaded_count"),
        "failed_count": probe.get("failed_count"),
        "probe_bytes": probe_out.stat().st_size,
        "probe_sha256": sha256_file(probe_out),
    }
    section["mappings"] = {
        "source": mappings.get("source"),
        "usmap_bytes": mappings.get("usmap_bytes"),
        "usmap_sha256": mappings.get("usmap_sha256"),
        "matches_recovered_provenance": bool(
            mappings.get("usmap_bytes") == expected_usmap.get("usmap_bytes")
            and mappings.get("usmap_sha256") == expected_usmap.get("usmap_sha256")
        ),
    }

    vcmd = [
        sys.executable, "tools/gameplay/bar_state_machine/validate_bar_state_machine.py",
        "--repo", ".", "--probe", str(probe_out), "--exe", str(exe),
    ]
    vproc = run(vcmd, ROOT, timeout=timeout)
    vtext = vproc.stdout
    section["validator"] = {
        "command": "python tools/gameplay/bar_state_machine/validate_bar_state_machine.py "
                   "--repo . --probe <tmp>/p05_state_probe.json --exe <original-exe>",
        "exit_code": vproc.returncode,
    }
    main_m = re.search(r"^bar-state-machine validate: (.+)$", vtext, re.MULTILINE)
    checks: Dict[str, Any] = {}
    if main_m:
        for k, v in re.findall(r"(\w+)=([^\s]+)", main_m.group(1)):
            checks[k] = int(v) if v.isdigit() else v
    section["validator"]["summary"] = checks
    for tag, key in (("probe", "external_probe"), ("exe", "external_exe")):
        m = re.search(rf"^external\[{tag}\]: checked=(\d+) ok=(\d+) failures=(\d+)$", vtext, re.MULTILINE)
        section[key] = {
            "checked": int(m.group(1)) if m else None,
            "ok": int(m.group(2)) if m else None,
            "failures": int(m.group(3)) if m else None,
        }
    section["validator"]["pass_marker"] = bool(re.search(r"^PASS$", vtext, re.MULTILINE))
    section["pass"] = bool(
        proc.returncode == 0
        and vproc.returncode == 0
        and section["probe"]["requested_count"] == len(assets)
        and section["probe"]["loaded_count"] == len(assets)
        and section["probe"]["failed_count"] == 0
        and section["mappings"]["source"] == "generated_from_shipping_executable"
        and section["mappings"]["matches_recovered_provenance"]
        and section["validator"]["pass_marker"]
        and checks.get("failures") == 0
        and section["external_probe"]["checked"] == 153
        and section["external_probe"]["ok"] == 153
        and section["external_exe"]["checked"] == 30
        and section["external_exe"]["ok"] == 30
    )
    if not section["pass"]:
        section["error"] = vtext.strip()[-2000:]
    return section


def step_generator_drift() -> Dict[str, Any]:
    proc = run([sys.executable, "tools/gameplay/gen_bar_rules_data.py", "--check"], ROOT)
    text = proc.stdout
    m = re.search(r"up to date: (\S+) \((\d+) bytes, sha256 ([0-9a-f]{64})\)", text)
    section: Dict[str, Any] = {
        "command": "python tools/gameplay/gen_bar_rules_data.py --check",
        "exit_code": proc.returncode,
        "up_to_date": bool(m),
        "scope_note": "Byte drift of src/gameplay/bar_rules_data.inc only; typed "
                      "DA_SkillItemV2 rank-map semantic drift is tracked separately "
                      "(agent-5/agent-21 audits).",
    }
    if m:
        section["output"] = {
            "path": m.group(1),
            "bytes": int(m.group(2)),
            "sha256": m.group(3),
        }
    else:
        section["raw"] = text.strip()[-1000:]
    section["pass"] = bool(proc.returncode == 0 and m)
    return section


def parse_unittest(text: str) -> Dict[str, Any]:
    ran = re.search(r"Ran (\d+) tests? in [\d.]+s", text)
    ok = bool(re.search(r"^OK(?: \(skipped=(\d+)\))?$", text, re.MULTILINE))
    skipped_m = re.search(r"^OK \(skipped=(\d+)\)$", text, re.MULTILINE)
    return {
        "tests_run": int(ran.group(1)) if ran else None,
        "ok": ok,
        "skipped": int(skipped_m.group(1)) if skipped_m else 0,
    }


def step_python_checks() -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    proc = run([sys.executable, "-m", "unittest", "tests.gameplay.test_bar_state_machine"], ROOT)
    parsed = parse_unittest(proc.stdout)
    out["state_machine_unit_tests"] = {
        "command": "python -m unittest tests.gameplay.test_bar_state_machine",
        "exit_code": proc.returncode,
        **parsed,
    }
    out["state_machine_unit_tests"]["pass"] = bool(proc.returncode == 0 and parsed["ok"])

    proc = run([sys.executable, "-m", "unittest", "discover", "-s", "tests/parity", "-p", "test_*.py"], ROOT)
    parsed = parse_unittest(proc.stdout)
    out["parity_unit_tests"] = {
        "command": "python -m unittest discover -s tests/parity -p test_*.py",
        "exit_code": proc.returncode,
        **parsed,
    }
    out["parity_unit_tests"]["pass"] = bool(proc.returncode == 0 and parsed["ok"])

    gate: Dict[str, Any] = {
        "command": "python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json",
    }
    proc = run([sys.executable, "tools/parity/run_parity.py", "gate",
                "--manifest", "tools/parity/goldens/manifest.json"], ROOT)
    text = proc.stdout
    gate["exit_code"] = proc.returncode
    gate["pass_marker"] = bool(re.search(r"^PARITY GATE PASS$", text, re.MULTILINE))
    m = re.search(r"manifest: \S+ sha256=([0-9a-f]{64})", text)
    gate["manifest_sha256"] = m.group(1) if m else None
    m = re.search(
        r"entries: total=(\d+) gate_passed=(\d+) gate_failed=(\d+) loaded_only=(\d+) "
        r"sources=\{'original': (\d+), 'synthetic': (\d+)\}", text)
    if m:
        gate["entries_total"] = int(m.group(1))
        gate["gate_passed"] = int(m.group(2))
        gate["gate_failed"] = int(m.group(3))
        gate["loaded_only"] = int(m.group(4))
        gate["sources"] = {"original": int(m.group(5)), "synthetic": int(m.group(6))}
    m = re.search(r"coverage_ok=(\w+) coverage_gaps=(\[[^\]]*\])", text)
    if m:
        gate["coverage_ok"] = m.group(1) == "True"
        gate["coverage_gaps"] = json.loads(m.group(2).replace("'", '"'))
    entries = []
    for em in re.finditer(
            r"^\s+\[(PASS|FAIL)\] (\S+) source=(\S+) status=(\S+) records=(\d+) "
            r"compared=(\d+) mismatches=(\d+)$", text, re.MULTILINE):
        entries.append({
            "name": em.group(2),
            "result": em.group(1),
            "source": em.group(3),
            "status": em.group(4),
            "records": int(em.group(5)),
            "compared": int(em.group(6)),
            "mismatches": int(em.group(7)),
        })
    gate["entries"] = entries
    gate["pass"] = bool(
        proc.returncode == 0 and gate["pass_marker"] and gate.get("gate_failed") == 0
        and gate.get("coverage_ok") is True and len(entries) == gate.get("entries_total")
        and all(e["result"] == "PASS" and e["mismatches"] == 0 for e in entries)
    )
    out["parity_gate"] = gate
    out["pass"] = all(v.get("pass") for v in out.values())
    return out


def pick_cxx(explicit: Optional[str]) -> Optional[str]:
    if explicit:
        return explicit
    for cand in ("g++", "clang++", "c++"):
        p = shutil.which(cand)
        if p:
            return p
    return None


def step_cpp(work: Path, cxx: Optional[str], jobs: int, timeout: int) -> Dict[str, Any]:
    cmake = shutil.which("cmake")
    if not cmake:
        raise StepFailure("cmake not found in PATH (use --skip-cpp to skip C++ checks)")
    comp = pick_cxx(cxx)
    if not comp:
        raise StepFailure("no C++ compiler found (pass --cxx or use --skip-cpp)")
    build = work / "cpp_build"
    targets = ["dg_bar_rules_tests", "dg_bar_runtime_tests", "dg_gameplay_session_tests"]
    gen_args: List[str] = []
    if shutil.which("ninja"):
        gen_args = ["-G", "Ninja"]
    cfg_cmd = [
        cmake, "-S", str(ROOT), "-B", str(build), *gen_args,
        "-DCMAKE_BUILD_TYPE=Release",
        f"-DCMAKE_CXX_COMPILER={comp}",
        "-DDG_BUILD_TESTS=ON",
        "-DDG_CXX_STANDARD=17",
    ]
    cfg = run(cfg_cmd, ROOT, timeout=timeout)
    if cfg.returncode != 0:
        raise StepFailure("CMake configure failed:\n" + cfg.stdout[-2000:])
    bld = run([cmake, "--build", str(build), "--target", *targets, "--parallel", str(jobs)],
              ROOT, timeout=timeout)
    section: Dict[str, Any] = {
        "configure_exit_code": cfg.returncode,
        "build_exit_code": bld.returncode,
        "targets": targets,
        "tests": {},
    }
    if bld.returncode != 0:
        section["pass"] = False
        section["error"] = bld.stdout[-2000:]
        return section
    exe_dir = build / "bin"
    all_pass = True
    for t in targets:
        exe = exe_dir / (t + (".exe" if os.name == "nt" else ""))
        if not exe.is_file():
            # Some generators place binaries directly in build/.
            alt = build / (t + (".exe" if os.name == "nt" else ""))
            if alt.is_file():
                exe = alt
        if not exe.is_file():
            section["tests"][t] = {"exit_code": None, "pass": False, "error": "executable not found"}
            all_pass = False
            continue
        proc = run([str(exe)], ROOT, timeout=timeout)
        m = re.search(r"Summary: (\d+)/(\d+) tests passed, (\d+) failed checks", proc.stdout)
        entry: Dict[str, Any] = {
            "exit_code": proc.returncode,
            "tests_passed": int(m.group(1)) if m else None,
            "tests_total": int(m.group(2)) if m else None,
            "failed_checks": int(m.group(3)) if m else None,
        }
        entry["pass"] = bool(
            proc.returncode == 0 and m and entry["tests_passed"] == entry["tests_total"]
            and entry["failed_checks"] == 0 and entry["tests_total"] > 0
        )
        if not entry["pass"]:
            entry["error"] = proc.stdout[-1500:]
            all_pass = False
        section["tests"][t] = entry
    section["pass"] = all_pass
    return section


def build_evidence(args, work: Path) -> Dict[str, Any]:
    exe, paks, cache = resolve_cache(args)
    recovered_state = load_json(RECOVERED_STATE)
    expected_exe = recovered_state["provenance"]["shipping_exe"]

    evidence: Dict[str, Any] = {
        "schema": SCHEMA,
        "helper": "agent-2",
        "task": "p15",
        "scope": "Independent live-source verification of recovered p04 bar rules and "
                 "p05 bar state machine against the original UE5.8 shipping exe and "
                 "cooked IoStore containers, plus generator drift and independent "
                 "Python/C++ test runs.",
        "original_cache": step_original_cache(exe, paks, cache, expected_exe),
        "evidence_inputs_sha256": step_input_hashes(),
    }

    evidence["p04_bar_rules"] = step_p04(exe)

    if args.skip_probe:
        evidence["p05_state_machine"] = {"skipped": True}
    else:
        try:
            ensure_state_probe(args.rebuild_probe, args.timeout)
        except StepFailure as e:
            evidence["p05_state_machine"] = {"skipped": False, "pass": False, "error": str(e)}
        else:
            evidence["p05_state_machine"] = step_p05(exe, work, args.timeout)

    evidence["generator_drift"] = step_generator_drift()

    if args.skip_python:
        evidence["python_checks"] = {"skipped": True}
    else:
        evidence["python_checks"] = step_python_checks()

    if args.skip_cpp:
        evidence["cpp_checks"] = {"skipped": True}
    else:
        try:
            evidence["cpp_checks"] = step_cpp(work, args.cxx, args.jobs, args.timeout)
        except StepFailure as e:
            evidence["cpp_checks"] = {"skipped": False, "pass": False, "error": str(e)}

    parts = [evidence["p04_bar_rules"], evidence.get("p05_state_machine"),
             evidence["generator_drift"], evidence.get("python_checks"),
             evidence.get("cpp_checks")]
    partial = any(isinstance(p, dict) and p.get("skipped") for p in parts)
    failed = []
    for name in ("p04_bar_rules", "p05_state_machine", "generator_drift",
                 "python_checks", "cpp_checks"):
        sec = evidence.get(name)
        if isinstance(sec, dict) and not sec.get("skipped") and not sec.get("pass"):
            failed.append(name)
    if failed:
        evidence["verdict"] = "FAIL"
        evidence["failed_sections"] = failed
    elif partial:
        evidence["verdict"] = "PARTIAL"
    else:
        evidence["verdict"] = "PASS"
    return evidence


def main(argv=None) -> int:
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(ROOT), help="repository root (default: auto)")
    ap.add_argument("--cache", default="", help="original cache dir (default C:\\dgps4-cache\\original)")
    ap.add_argument("--exe", default="", help="shipping exe override")
    ap.add_argument("--out", default="", help="evidence JSON path (default analysis/gameplay/p15_agent2_live_verify_evidence.json)")
    ap.add_argument("--check", action="store_true",
                    help="compare freshly computed evidence with committed evidence (no write)")
    ap.add_argument("--work-dir", default="", help="work dir (default temp)")
    ap.add_argument("--keep-work", action="store_true", help="keep temp work dir")
    ap.add_argument("--cxx", default="", help="C++ compiler for CMake (default auto: g++/clang++/c++)")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2)))
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--rebuild-probe", action="store_true", help="force dotnet build of StateProbe")
    ap.add_argument("--skip-cpp", action="store_true")
    ap.add_argument("--skip-python", action="store_true")
    ap.add_argument("--skip-probe", action="store_true")
    args = ap.parse_args(argv)

    ROOT = Path(args.repo).resolve()
    if not (ROOT / "tools" / "gameplay").is_dir():
        print(f"ERROR: not a repository root: {ROOT}", file=sys.stderr)
        return 2

    out_path = Path(args.out) if args.out else ROOT / DEFAULT_EVIDENCE
    if not out_path.is_absolute():
        out_path = ROOT / out_path

    work_arg = args.work_dir
    if work_arg:
        work = Path(work_arg).resolve()
        work.mkdir(parents=True, exist_ok=True)
        cleanup = False
    else:
        work = Path(tempfile.mkdtemp(prefix="p15_a2_live_"))
        cleanup = not args.keep_work

    exe, paks, _cache_dir = resolve_cache(args)
    if not exe.is_file() or not paks.is_dir():
        print("ERROR: original UE5 cache missing. Run `python bin/ps4-fetch.py ensure` first.",
              file=sys.stderr)
        print(f"  expected exe: {exe}", file=sys.stderr)
        print(f"  expected paks: {paks}", file=sys.stderr)
        return 2

    # pefile is required by the p05 anchor verifier.
    if not args.skip_probe:
        chk = run([sys.executable, "-c", "import pefile"], ROOT, timeout=60)
        if chk.returncode != 0:
            print("ERROR: Python package `pefile` is required (pip install pefile).", file=sys.stderr)
            return 2

    try:
        evidence = build_evidence(args, work)
    finally:
        if cleanup:
            shutil.rmtree(work, ignore_errors=True)

    rendered = json.dumps(evidence, indent=1, ensure_ascii=False) + "\n"

    if args.check:
        if not out_path.is_file():
            print(f"EVIDENCE DRIFT: missing {out_path}", file=sys.stderr)
            return 1
        current = out_path.read_text(encoding="utf-8")
        if current != rendered:
            print(f"EVIDENCE DRIFT: {out_path} differs from fresh live verification output",
                  file=sys.stderr)
            # show first differing line for debugging
            a = current.splitlines()
            b = rendered.splitlines()
            for i, (x, y) in enumerate(zip(a, b), 1):
                if x != y:
                    print(f"  first diff line {i}:\n    committed: {x}\n    fresh:     {y}",
                          file=sys.stderr)
                    break
            else:
                print(f"  length differs: committed={len(a)} fresh={len(b)}", file=sys.stderr)
            return 1
        if evidence["verdict"] != "PASS":
            print(f"LIVE VERIFY FAIL: verdict={evidence['verdict']}", file=sys.stderr)
            return 1
        print(f"LIVE VERIFY CHECK PASS: {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path} "
              f"matches fresh run (verdict=PASS)")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")

    ev = evidence
    print(f"verdict={ev['verdict']}")
    print(f"  original exe: size={ev['original_cache']['exe']['size']} "
          f"sha256={ev['original_cache']['exe']['sha256']}")
    p04 = ev["p04_bar_rules"]
    print(f"  p04: pass={p04['pass']} exe_sig={p04['exe_check'].get('signatures_ok')}/"
          f"{p04['exe_check'].get('signatures_total')} "
          f"units={p04['summary'].get('units')} vectors={p04['summary'].get('vectors')}")
    p05 = ev.get("p05_state_machine", {})
    if p05.get("skipped"):
        print("  p05: SKIPPED")
    elif p05.get("pass"):
        print(f"  p05: pass=True probe_loaded={p05['probe']['loaded_count']}/{p05['assets_requested']} "
              f"probe_sha256={p05['probe']['probe_sha256']} usmap_sha256={p05['mappings']['usmap_sha256']} "
              f"cites={p05['external_probe']['ok']}/{p05['external_probe']['checked']} "
              f"anchors={p05['external_exe']['ok']}/{p05['external_exe']['checked']}")
    else:
        print(f"  p05: pass=False error={p05.get('error', '')[:200]}")
    gd = ev["generator_drift"]
    print(f"  generator drift: pass={gd['pass']} sha256={gd.get('output', {}).get('sha256')}")
    py = ev.get("python_checks", {})
    if py.get("skipped"):
        print("  python checks: SKIPPED")
    else:
        print(f"  python: state_machine={py['state_machine_unit_tests'].get('tests_run')} "
              f"parity_tests={py['parity_unit_tests'].get('tests_run')} "
              f"parity_gate_entries={py['parity_gate'].get('entries_total')} "
              f"pass={py['pass']}")
    cpp = ev.get("cpp_checks", {})
    if cpp.get("skipped"):
        print("  cpp checks: SKIPPED")
    elif cpp.get("pass"):
        parts = [f"{k}={v.get('tests_passed')}/{v.get('tests_total')}" for k, v in cpp["tests"].items()]
        print("  cpp: " + " ".join(parts) + " pass=True")
    else:
        print(f"  cpp: pass=False error={cpp.get('error', '')[:200]}")
    print(f"wrote {out_path}")
    return 0 if ev["verdict"] in ("PASS", "PARTIAL") else 1


if __name__ == "__main__":
    sys.exit(main())
