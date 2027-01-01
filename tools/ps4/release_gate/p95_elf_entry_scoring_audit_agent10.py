#!/usr/bin/env python3
"""P95-05 audit: final ELF / p91 entry / p86 scoring evidence vs the original.

Read-only audit with explicit positive checks and negative controls.  It does
not build, publish, or modify game artifacts; it re-verifies committed evidence
hashes, re-runs the original-exe scoring validation (when the exe is present),
runs the host runtime/scoring binaries (when a build dir is supplied), and
hashes optional observed ELF artifacts placed outside the repository.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

P86_COMMIT = "3249452b2fa56f4ab10db2e13459453a72c566f4"
P91_COMMIT = "6d4211a677f80b335d576c0be6a12a5e36df1bd3"
P93_INTEGRATION_COMMIT = "ef7b95f43dca79f0469ef2de3903aa1245cfa03c"
P93_UPSTREAM_P95 = "44401792"
P92_ELF_SHA256 = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
P92_ELF_BYTES = 7950664
P93_ELF_SHA256 = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
P93_ELF_BYTES = 8424520
CANONICAL_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANONICAL_ELF_BYTES = 8561560
CANONICAL_PKG_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANONICAL_PKG_BYTES = 2784952320
CANONICAL_SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
ORIGINAL_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

P86_SOURCE_FILES = [
    "src/gameplay/scoring.h",
    "src/gameplay/scoring.cpp",
    "src/gameplay/scoring_data.inc",
    "src/gameplay/scoring_recovered.h",
    "src/gameplay/scoring_recovered.cpp",
    "src/gameplay/scoring_recovered_data.inc",
    "src/gameplay/scoring_vector_runner.h",
    "src/gameplay/scoring_vector_runner.cpp",
    "src/scoring_ui/scoring_ui.h",
    "src/scoring_ui/scoring_ui.cpp",
    "src/scoring_ui/recovered_result_composition.h",
    "src/scoring_ui/recovered_result_composition.cpp",
]

RUNTIME_TEST_BINARIES = [
    "dg_ps4_runtime_entry_flow_tests.exe",
    "dg_ps4_runtime_real_flow_tests.exe",
    "dg_ps4_runtime_engine_tests.exe",
    "dg_scoring_tests.exe",
    "dg_scoring_recovered_tests.exe",
    "dg_scoring_ui_tests.exe",
]

BOOT_TOKENS = [
    b"blueprint_probe.json",
    b"extracted/event_scripts/title.json",
    b"video_inventory.json",
    b"prepared_movies_manifest.json",
]

ENTRY_TOKENS = [
    b"console-commands-check",
    b"simulate-fatal",
    b"RuntimeEngine",
    b"run_console_commands_check_cli",
]

SHADER_HOST_TOKENS = [
    b"C:/Program Files/Git",
    b"C:/Program Files",
    b"Program Files",
]

SHADER_CLEAN_TOKEN = b"/app0/assets/shaders"
SHADER_CLEAN_NUL_TOKEN = b"\x00/app0/assets/shaders\x00"

EVIDENCE_TOKENS = {
    "p92_elf_d6942f9a": "d6942f9ad438",
    "p91_commit_6d4211a": "6d4211a",
    "p86_commit_3249452b": "3249452b",
    "p93_elf_be81fbd2": "be81fbd26f89",
    "p93_pkg_50899a05": "50899a05d768",
    "published_v2_elf_796913c1": "796913c1cd43",
    "fixed_elf_a1b86d9f": "a1b86d9f9535",
    "canonical_pkg_c1d9a22a": "c1d9a22a29b8",
}


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd: Path, timeout: int = 300):
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        p = subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, env=env,
        )
        return {"cmd": [str(x) for x in cmd], "rc": p.returncode,
                "stdout_tail": p.stdout.splitlines()[-25:],
                "stderr_tail": p.stderr.splitlines()[-10:]}
    except Exception as exc:  # noqa: BLE001 - recorded as evidence
        return {"cmd": [str(x) for x in cmd], "rc": -1, "error": repr(exc),
                "stdout_tail": [], "stderr_tail": []}


def git(root: Path, *args: str, check: bool = False):
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=60)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.strip() or p.stdout.strip()}")
    return p


def git_commit_exists(root: Path, rev: str) -> bool:
    return git(root, "cat-file", "-e", f"{rev}^{{commit}}").returncode == 0


def git_is_ancestor(root: Path, rev: str) -> bool:
    if not git_commit_exists(root, rev):
        return False
    return git(root, "merge-base", "--is-ancestor", rev, "HEAD").returncode == 0


def git_blob_id(root: Path, spec: str):
    p = git(root, "rev-parse", spec)
    return p.stdout.strip() if p.returncode == 0 else None


def audit_p86(root: Path, exe: Path, harness: Path, extra_vectors: Path) -> dict:
    out: dict = {
        "commit": P86_COMMIT,
        "commit_exists": git_commit_exists(root, P86_COMMIT),
        "is_ancestor_of_candidate": git_is_ancestor(root, P86_COMMIT),
        "source_files": {},
    }
    same = 0
    for rel in P86_SOURCE_FILES:
        old = git_blob_id(root, f"{P86_COMMIT}:{rel}")
        new = git_blob_id(root, f"HEAD:{rel}")
        identical = bool(old and new and old == new)
        same += int(identical)
        out["source_files"][rel] = {"p86_blob": old, "head_blob": new, "identical": identical}
    out["source_files_total"] = len(P86_SOURCE_FILES)
    out["source_files_identical"] = same
    out["all_scoring_sources_identical"] = same == len(P86_SOURCE_FILES)

    if exe.is_file():
        res = run([sys.executable, "tools/gameplay/p07_validate.py", "--exe", str(exe)], root, timeout=300)
        text = "\n".join(res["stdout_tail"] + res["stderr_tail"])
        out["p07_validate_original_exe"] = {
            "executed": True,
            "exe": str(exe),
            "exe_sha256": sha256_file(exe),
            "exe_sha256_matches_expected": sha256_file(exe) == ORIGINAL_EXE_SHA256,
            "rc": res["rc"],
            "checks": {
                "data_hashes_5_5": "hashes 5/5 PASS" in text,
                "vectors_414_414": "vectors]  414/414 PASS" in text or "vectors] 414/414 PASS" in text,
                "dossier_30_30": "30/30 resolved=18 partial=12 blocked=0" in text,
                "constants_111_111": "constants] 111/111 PASS" in text,
                "exe_88_88_14_14": "88/88 + data_checks 14/14 PASS" in text,
                "overall_pass": "OVERALL PASS" in text,
            },
            "stdout_tail": res["stdout_tail"],
        }
    else:
        out["p07_validate_original_exe"] = {"executed": False, "reason": f"missing exe: {exe}"}

    if harness.is_file():
        res = run([sys.executable, "tools/gameplay/p16_agent5_scoring_conformance.py",
                   "--harness", str(harness), "--extra-vectors", str(extra_vectors)], root, timeout=300)
        text = "\n".join(res["stdout_tail"] + res["stderr_tail"])
        p07 = re.search(r"compare:p07_414\].*?total=(\d+) passed=(\d+) failed=(\d+)", text)
        extra = re.search(r"compare:extra\].*?total=(\d+) passed=(\d+) failed=(\d+)", text)
        out["conformance_harness"] = {
            "executed": True,
            "harness": str(harness),
            "rc": res["rc"],
            "p07_414": {"total": int(p07.group(1)), "passed": int(p07.group(2)), "failed": int(p07.group(3))} if p07 else None,
            "extra_72": {"total": int(extra.group(1)), "passed": int(extra.group(2)), "failed": int(extra.group(3))} if extra else None,
            "result_pass": "[result] PASS" in text,
            "stdout_tail": res["stdout_tail"],
        }
        # Negative control: tamper the first expected value in a temp copy.
        if extra_vectors.is_file():
            try:
                doc = json.loads(extra_vectors.read_text(encoding="utf-8"))
                first = doc["vectors"][0]
                orig_expected = list(first["expected"])
                first["expected"][0] = orig_expected[0] + 1
                with tempfile.TemporaryDirectory(prefix="p95_a10_neg_") as td:
                    tp = Path(td) / "tampered_extra_vectors.json"
                    tp.write_text(json.dumps(doc), encoding="utf-8")
                    neg = run([sys.executable, "tools/gameplay/p16_agent5_scoring_conformance.py",
                               "--harness", str(harness), "--extra-vectors", str(tp)], root, timeout=300)
                ntext = "\n".join(neg["stdout_tail"] + neg["stderr_tail"])
                ne = re.search(r"compare:extra\].*?total=(\d+) passed=(\d+) failed=(\d+)", ntext)
                detected = bool(neg["rc"] != 0 and ne and int(ne.group(3)) == 1)
                out["negative_control_tampered_scoring_vector"] = {
                    "mutation": f"first extra vector {first.get('id')} expected[0] {orig_expected[0]} -> {first['expected'][0]}",
                    "rc": neg["rc"],
                    "extra_result": {"total": int(ne.group(1)), "passed": int(ne.group(2)), "failed": int(ne.group(3))} if ne else None,
                    "detected": detected,
                }
            except Exception as exc:  # noqa: BLE001
                out["negative_control_tampered_scoring_vector"] = {"detected": False, "error": repr(exc)}
    else:
        out["conformance_harness"] = {"executed": False, "reason": f"missing harness: {harness}"}
    return out


def audit_p91(root: Path, build_dir: Path) -> dict:
    out: dict = {
        "commit": P91_COMMIT,
        "commit_exists": git_commit_exists(root, P91_COMMIT),
        "is_ancestor_of_candidate": git_is_ancestor(root, P91_COMMIT),
        "integration_commit": P93_INTEGRATION_COMMIT,
        "integration_commit_exists": git_commit_exists(root, P93_INTEGRATION_COMMIT),
        "integration_commit_is_ancestor_of_candidate": git_is_ancestor(root, P93_INTEGRATION_COMMIT),
    }
    for rel in ["src/ps4_app/runtime_entry_flow.cpp", "src/ps4_app/ps4_entry.cpp"]:
        hpath = root / rel
        out[rel] = {
            "present": hpath.is_file(),
            "head_sha256": sha256_file(hpath) if hpath.is_file() else None,
            "head_blob": git_blob_id(root, f"HEAD:{rel}"),
            "p91_blob": git_blob_id(root, f"{P91_COMMIT}:{rel}"),
            "p93_integration_blob": git_blob_id(root, f"{P93_INTEGRATION_COMMIT}:{rel}"),
        }
    out["runtime_entry_flow_matches_p93_integration"] = (
        out["src/ps4_app/runtime_entry_flow.cpp"]["head_blob"] is not None
        and out["src/ps4_app/runtime_entry_flow.cpp"]["head_blob"]
        == out["src/ps4_app/runtime_entry_flow.cpp"]["p93_integration_blob"])
    out["ps4_entry_matches_p93_integration"] = (
        out["src/ps4_app/ps4_entry.cpp"]["head_blob"] is not None
        and out["src/ps4_app/ps4_entry.cpp"]["head_blob"]
        == out["src/ps4_app/ps4_entry.cpp"]["p93_integration_blob"])

    src_tokens = {}
    for rel in [
        "src/ps4_app/ps4_entry.cpp",
        "src/core/cli.cpp",
        "src/ps4_app/device_markers.h",
        "src/ps4_app/device_markers.cpp",
        "src/ps4_app/runtime_entry_flow.cpp",
    ]:
        p = root / rel
        if not p.is_file():
            src_tokens[rel] = {"present": False}
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        src_tokens[rel] = {
            "present": True,
            "sha256": sha256_file(p),
            "console-commands-check": text.count("console-commands-check"),
            "simulate-fatal": text.count("simulate-fatal"),
            "console_commands_check": text.count("console_commands_check"),
            "simulate_fatal": text.count("simulate_fatal"),
            "RuntimeEngine": text.count("RuntimeEngine"),
            "run_console_commands_check_cli": text.count("run_console_commands_check_cli"),
        }
    out["entry_source_tokens"] = src_tokens
    entry_path = root / "src/ps4_app/ps4_entry.cpp"
    cli_path = root / "src/core/cli.cpp"
    if entry_path.is_file():
        entry_text = entry_path.read_text(encoding="utf-8", errors="replace")
        cli_text = cli_path.read_text(encoding="utf-8", errors="replace") if cli_path.is_file() else ""
        out["p28_console_command_support_from_source"] = {
            "ps4_entry_has_console_commands_check_option": "options.console_commands_check" in entry_text,
            "ps4_entry_has_simulate_fatal_option": "options.simulate_fatal" in entry_text,
            "ps4_entry_calls_run_console_commands_check_cli": "run_console_commands_check_cli(" in entry_text,
            "ps4_entry_literal_console-commands-check_token": "console-commands-check" in entry_text,
            "ps4_entry_literal_simulate-fatal_token": "simulate-fatal" in entry_text,
            "cli_cpp_parses_both_flags": (
                "--console-commands-check" in cli_text and "--simulate-fatal" in cli_text),
            "note": (
                "The bundle p28 source check searches ps4_entry.cpp for literal flag "
                "strings; the flags are parsed in src/core/cli.cpp and consumed via "
                "options.console_commands_check / options.simulate_fatal in ps4_entry.cpp. "
                "Observed ELF binaries also contain both literal flag strings."),
        }

    if build_dir.is_dir():
        tests = {}
        for name in RUNTIME_TEST_BINARIES:
            binary = build_dir / "bin" / name
            if not binary.is_file():
                tests[name] = {"executed": False, "reason": "binary missing"}
                continue
            res = run([str(binary)], root, timeout=180)
            tail = [l for l in res["stdout_tail"] if l.strip()]
            tests[name] = {"executed": True, "rc": res["rc"], "summary": tail[-3:] if tail else res["stderr_tail"][-3:]}
        out["host_test_binaries"] = tests
    else:
        out["host_test_binaries"] = {"executed": False, "reason": f"missing build dir: {build_dir}"}
    return out


def verify_p92_evidence(root: Path) -> dict:
    ev = root / "reports/evidence/p92"
    out: dict = {}
    bi = ev / "build-info.txt"
    if bi.is_file():
        txt = bi.read_text(encoding="utf-8", errors="replace")
        kv = {}
        for line in txt.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        out["build_info"] = {
            "sha256": sha256_file(bi),
            "elf_sha256": kv.get("elf_sha256"),
            "elf_bytes": int(kv["elf_bytes"]) if kv.get("elf_bytes", "").isdigit() else None,
            "elf_sha256_matches_pinned": kv.get("elf_sha256") == P92_ELF_SHA256,
            "elf_bytes_matches_pinned": kv.get("elf_bytes") == str(P92_ELF_BYTES),
            "oelf_sha256": kv.get("oelf_sha256"),
            "eboot_sha256": kv.get("eboot_sha256"),
            "pkg_sha256": kv.get("pkg_sha256"),
            "shader_manifest_sha256": kv.get("shader_manifest_sha256"),
        }
    audits = {}
    for name in ["audit_verify.json", "audit_source.json", "audit_state.json", "audit_elf.json", "p91_verify.json"]:
        p = ev / name
        if not p.is_file():
            audits[name] = {"present": False}
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        audits[name] = {
            "present": True, "passed": bool(d.get("passed")),
            "checks_passed": d.get("checks_passed"), "checks_total": d.get("checks_total"),
            "failed_checks": [c.get("name") for c in d.get("checks", []) if not c.get("ok")],
        }
    out["audits"] = audits
    out["all_audits_passed"] = all(
        a.get("present") and a.get("passed") and not a.get("failed_checks")
        for a in audits.values())

    sums = ev / "SHA256SUMS.txt"
    checks = {"entries": 0, "committed_ok": 0, "committed_mismatch": 0,
              "not_committed": 0, "mismatches": [], "missing": []}
    if sums.is_file():
        for line in sums.read_text(encoding="utf-8").splitlines():
            if not line.strip() or " *" not in line:
                continue
            checks["entries"] += 1
            expected, name = line.split(" *", 1)
            p = ev / name
            if not p.is_file():
                checks["not_committed"] += 1
                checks["missing"].append(name)
                continue
            actual = sha256_file(p)
            if actual == expected:
                checks["committed_ok"] += 1
            else:
                checks["committed_mismatch"] += 1
                checks["mismatches"].append({
                    "file": name, "expected": expected, "actual": actual,
                    "bytes": p.stat().st_size,
                })
    out["sha256sums_check"] = checks
    out["committed_evidence_self_consistent"] = (
        checks["committed_mismatch"] == 0 and checks["entries"] > 0)

    # Negative control: tamper the expected hash for a committed file.
    if sums.is_file() and (ev / "build-info.txt").is_file():
        tampered_ok = 0
        tampered_bad = 0
        tampered_found = False
        for line in sums.read_text(encoding="utf-8").splitlines():
            if " *build-info.txt" in line:
                h, name = line.split(" *", 1)
                h2 = ("0" if h[0] != "0" else "1") + h[1:]
                p = ev / name
                tampered_found = True
                if p.is_file() and sha256_file(p) != h2:
                    tampered_bad += 1
                continue
            if " *" in line:
                h, name = line.split(" *", 1)
                p = ev / name
                if not p.is_file():
                    continue
                if sha256_file(p) == h:
                    tampered_ok += 1
                else:
                    tampered_bad += 1
        out["negative_control_tampered_p92_sha256sums"] = {
            "mutation": "flip first hex digit of build-info.txt expected sha256",
            "tampered_line_found": tampered_found,
            "bad_after_tamper": tampered_bad,
            "bad_before_tamper": checks["committed_mismatch"],
            "detected": bool(tampered_found and tampered_bad == checks["committed_mismatch"] + 1),
        }
    return out


def classify_shader_path(data: bytes) -> dict:
    host_token_counts = {t.decode(): data.count(t) for t in SHADER_HOST_TOKENS}
    clean_count = data.count(SHADER_CLEAN_TOKEN)
    clean_nul = data.count(SHADER_CLEAN_NUL_TOKEN)
    if any(host_token_counts.values()):
        verdict = "HOST_MANGLED_SHADER_DIR_REJECT"
    elif clean_nul >= 1 and clean_count >= 1:
        verdict = "CLEAN_APP0_SHADER_DIR"
    else:
        verdict = "MISSING_OR_AMBIGUOUS_SHADER_DIR"
    return {
        "host_token_counts": host_token_counts,
        "clean_app0_token_count": clean_count,
        "clean_app0_nul_wrapped_count": clean_nul,
        "verdict": verdict,
    }


def hash_artifact(path: Path) -> dict:
    if not path.is_file():
        return {"present": False, "path": str(path)}
    data = path.read_bytes()
    return {
        "present": True,
        "path": str(path),
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "magic": data[:4].hex(),
        "boot_path_tokens": {
            t.decode(): data.count(t) for t in BOOT_TOKENS
        },
        "entry_tokens": {
            t.decode(): data.count(t) for t in ENTRY_TOKENS
        },
        "shader_path": classify_shader_path(data),
        "mtime_utc": _dt.datetime.fromtimestamp(path.stat().st_mtime, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def audit_p93(root: Path, p93_out: Path | None, p93_fixed: Path | None) -> dict:
    ev = root / "reports/evidence/p93"
    out: dict = {}
    bi_path = ev / "final_elf_build_info.json"
    bi = json.loads(bi_path.read_text(encoding="utf-8")) if bi_path.is_file() else {}
    src = bi.get("source_tree", {})
    elf = bi.get("elf", {})
    out["final_elf_build_info"] = {
        "sha256": sha256_file(bi_path) if bi_path.is_file() else None,
        "elf_sha256": elf.get("sha256"),
        "elf_bytes": elf.get("bytes"),
        "elf_matches_pinned": elf.get("sha256") == P93_ELF_SHA256 and elf.get("bytes") == P93_ELF_BYTES,
        "base_commit": src.get("base_commit"),
        "integration_commit": src.get("integration_commit"),
        "upstream_base_p95": src.get("upstream_base_p95"),
        "components": src.get("components", []),
        "notes": bi.get("notes", []),
    }
    out["base_commit_is_ancestor_of_candidate"] = git_is_ancestor(root, str(src.get("base_commit", "")))
    out["integration_commit_is_ancestor_of_candidate"] = git_is_ancestor(root, str(src.get("integration_commit", "")))
    out["integration_commit_exists"] = git_commit_exists(root, str(src.get("integration_commit", "")))
    out["canonical_source_commit_is_ancestor_of_candidate"] = git_is_ancestor(root, CANONICAL_SOURCE_COMMIT)
    build_input_diff = [
        line.strip()
        for line in git(
            root, "diff", "--name-only", CANONICAL_SOURCE_COMMIT, "HEAD", "--",
            "src", "scripts", "CMakeLists.txt", "data", "resources", "assets",
            "third_party",
        ).stdout.splitlines()
        if line.strip()
    ]
    out["canonical_fixed_build_peer_report"] = {
        "canonical_elf_sha256": CANONICAL_ELF_SHA256,
        "canonical_elf_bytes": CANONICAL_ELF_BYTES,
        "canonical_pkg_sha256": CANONICAL_PKG_SHA256,
        "canonical_pkg_bytes": CANONICAL_PKG_BYTES,
        "canonical_source_commit": CANONICAL_SOURCE_COMMIT,
        "canonical_source_commit_exists": git_commit_exists(root, CANONICAL_SOURCE_COMMIT),
        "canonical_source_commit_is_ancestor_of_candidate": out[
            "canonical_source_commit_is_ancestor_of_candidate"],
        "build_input_files_changed_since_canonical_build": build_input_diff,
        "build_inputs_equal_candidate": len(build_input_diff) == 0,
        "peer_evidence_refs_observed": [
            "origin/agent-44/help-p93",
            "origin/agent-48/help-p93",
            "origin/agent-25/help-p93",
            "origin/agent-33/help-p95",
        ],
        "committed_evidence_pins_old_elf_be81fbd2": (
            elf.get("sha256") == P93_ELF_SHA256 and elf.get("bytes") == P93_ELF_BYTES),
        "committed_evidence_updated_to_canonical": (
            elf.get("sha256") == CANONICAL_ELF_SHA256 and elf.get("bytes") == CANONICAL_ELF_BYTES),
        "note": (
            "Canonical fixed single-file PKG c1d9a22a / ELF a1b86d9f was built "
            "from candidate-lineage commit 5ad3c14a and reported/uploaded by "
            "peers after the committed p93 evidence was written; it is not yet "
            "anchored in committed evidence on this branch."),
    }
    out["built_tree_equals_candidate_ps4_entry"] = (
        git_blob_id(root, f"{src.get('integration_commit')}:src/ps4_app/ps4_entry.cpp")
        is not None
        and git_blob_id(root, f"{src.get('integration_commit')}:src/ps4_app/ps4_entry.cpp")
        == git_blob_id(root, "HEAD:src/ps4_app/ps4_entry.cpp"))
    out["built_tree_matches_candidate_head"] = False  # set below if integration == HEAD
    if src.get("integration_commit"):
        out["built_tree_matches_candidate_head"] = (
            git(root, "rev-parse", str(src["integration_commit"])).stdout.strip()
            == git(root, "rev-parse", "HEAD").stdout.strip())

    audits = {}
    for name in ["audit_source_elfsrc.json", "audit_elf.json", "p91_verify_elf.json"]:
        p = ev / name
        if not p.is_file():
            audits[name] = {"present": False}
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        audits[name] = {
            "present": True, "passed": bool(d.get("passed")),
            "checks_passed": d.get("checks_passed"), "checks_total": d.get("checks_total"),
            "failed_checks": [c.get("name") for c in d.get("checks", []) if not c.get("ok")],
        }
    out["audits"] = audits
    out["all_audits_passed"] = all(
        a.get("present") and a.get("passed") and not a.get("failed_checks")
        for a in audits.values())

    vp = ev / "verify_p30_release_v21_artifact.json"
    if vp.is_file():
        d = json.loads(vp.read_text(encoding="utf-8"))
        checks = d.get("checks", [])
        out["artifact_verification"] = {
            "present": True,
            "verdict": d.get("verdict"),
            "ok": d.get("ok"),
            "mode": d.get("mode"),
            "checks_total": len(checks),
            "checks_passed": sum(1 for c in checks if c.get("ok")),
            "checks_failed": sum(1 for c in checks if not c.get("ok")),
            "package": (d.get("summary") or {}).get("package"),
            "elf_sha256": ((d.get("summary") or {}).get("build_info") or {}).get("elf_sha256"),
            "elf_bytes": ((d.get("summary") or {}).get("build_info") or {}).get("elf_bytes"),
            "generated_utc": d.get("generated_utc"),
        }
    else:
        out["artifact_verification"] = {"present": False}

    # Negative controls for the host-mangled shader dir classifier.
    bad_probe = b"\x00C:/Program Files/Git/app0/assets/shaders\x00"
    good_probe = b"\x00/app0/assets/shaders\x00"
    out["negative_control_shader_path_classifier"] = {
        "bad_probe_verdict": classify_shader_path(bad_probe)["verdict"],
        "good_probe_verdict": classify_shader_path(good_probe)["verdict"],
        "detected": (
            classify_shader_path(bad_probe)["verdict"] == "HOST_MANGLED_SHADER_DIR_REJECT"
            and classify_shader_path(good_probe)["verdict"] == "CLEAN_APP0_SHADER_DIR"),
    }

    # Negative control: flip one check in memory and ensure audit validator rejects it.
    neg_doc = json.loads(json.dumps(audits))
    first_name = next((n for n, a in neg_doc.items() if a.get("present")), None)
    if first_name:
        neg_doc[first_name]["passed"] = False
        neg_ok = all(a.get("present") and a.get("passed") and not a.get("failed_checks") for a in neg_doc.values())
        out["negative_control_tampered_p93_audit"] = {
            "mutation": f"set {first_name} passed=False in memory",
            "detected": not neg_ok,
        }

    if p93_out is not None:
        art = hash_artifact(p93_out)
        art["matches_p93_evidence_elf"] = (
            art.get("sha256") == P93_ELF_SHA256 and art.get("bytes") == P93_ELF_BYTES)
        art["shader_path_clean"] = (
            (art.get("shader_path") or {}).get("verdict") == "CLEAN_APP0_SHADER_DIR")
        art["rejected_host_mangled_shader_dir"] = (
            (art.get("shader_path") or {}).get("verdict") == "HOST_MANGLED_SHADER_DIR_REJECT")
        out["observed_p93_candidate_elf"] = art
    if p93_fixed is not None:
        art = hash_artifact(p93_fixed)
        art["matches_canonical_fixed_elf"] = (
            art.get("sha256") == CANONICAL_ELF_SHA256
            and art.get("bytes") == CANONICAL_ELF_BYTES)
        art["shader_path_clean"] = (
            (art.get("shader_path") or {}).get("verdict") == "CLEAN_APP0_SHADER_DIR")
        art["evidence_pinned_in_candidate"] = art.get("sha256") in (
            P92_ELF_SHA256, P93_ELF_SHA256, CANONICAL_ELF_SHA256)
        art["note"] = (
            "Observed canonical fixed ELF a1b86d9f (peer-reported single-file PKG "
            "c1d9a22a built from 5ad3c14a); not yet referenced by committed "
            "evidence on this branch")
        out["observed_fixed_rebuild_elf"] = art
    return out


def scan_evidence_dir(root: Path, evidence_dir: Path) -> dict:
    out = {"evidence_dir": str(evidence_dir), "exists": evidence_dir.is_dir(),
           "files_scanned": 0, "tokens": {k: {"count_files": 0, "examples": []} for k in EVIDENCE_TOKENS}}
    if not evidence_dir.is_dir():
        return out
    tokens = {k: v.encode("ascii") for k, v in EVIDENCE_TOKENS.items()}
    for p in sorted(evidence_dir.rglob("*")):
        if not p.is_file():
            continue
        out["files_scanned"] += 1
        try:
            data = p.read_bytes()
        except OSError:
            continue
        rel = str(p.relative_to(root)).replace("\\", "/")
        for k, tok in tokens.items():
            if tok in data:
                out["tokens"][k]["count_files"] += 1
                if len(out["tokens"][k]["examples"]) < 8:
                    out["tokens"][k]["examples"].append(rel)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--harness", default="")
    ap.add_argument("--build-dir", default="")
    ap.add_argument("--extra-vectors", default="analysis/gameplay/p16_agent5_extra_vectors.json")
    ap.add_argument("--evidence-dir", default="analysis/release_gate/final")
    ap.add_argument("--p93-out-elf", default="")
    ap.add_argument("--p93-fixed-elf", default="")
    ap.add_argument("--json-out", default="analysis/release_gate/p95_agent10_elf_entry_scoring_audit.json")
    args = ap.parse_args()

    root = Path(args.repo_root).resolve()
    if not (root / ".git").exists() and not (root / "CMakeLists.txt").is_file():
        print(f"ERROR: not a repo root: {root}", file=sys.stderr)
        return 2
    exe = Path(args.exe)
    harness = Path(args.harness) if args.harness else (Path(args.build_dir) / "bin" / "dg_p16_agent5_scoring_conformance.exe" if args.build_dir else Path(""))
    build_dir = Path(args.build_dir) if args.build_dir else Path("")
    evidence_dir = Path(args.evidence_dir)
    if not evidence_dir.is_absolute():
        evidence_dir = root / evidence_dir
    extra_vectors = Path(args.extra_vectors)
    if not extra_vectors.is_absolute():
        extra_vectors = root / extra_vectors

    head = git(root, "rev-parse", "HEAD").stdout.strip()
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    porcelain = git(root, "status", "--porcelain").stdout.splitlines()
    tracked_dirty = git(root, "status", "--porcelain", "--untracked-files=no").stdout.splitlines()

    p86 = audit_p86(root, exe, harness, extra_vectors)
    p91 = audit_p91(root, build_dir)
    p92 = verify_p92_evidence(root)
    p93 = audit_p93(
        root,
        Path(args.p93_out_elf) if args.p93_out_elf else None,
        Path(args.p93_fixed_elf) if args.p93_fixed_elf else None,
    )
    evscan = scan_evidence_dir(root, evidence_dir)

    blockers = []
    if not p86.get("is_ancestor_of_candidate"):
        blockers.append("p86 commit 3249452b is not an ancestor of candidate HEAD")
    if not p86.get("all_scoring_sources_identical"):
        blockers.append("p86 scoring sources differ from 3249452b on candidate HEAD")
    p07 = p86.get("p07_validate_original_exe", {})
    if p07.get("executed") and not all(p07.get("checks", {}).values()):
        blockers.append("p07 original-exe validation did not pass all checks")
    conf = p86.get("conformance_harness", {})
    if conf.get("executed") and not (conf.get("result_pass") and conf.get("rc") == 0):
        blockers.append("scoring conformance harness did not pass")
    if not p91.get("is_ancestor_of_candidate"):
        blockers.append("p91 commit 6d4211a is not an ancestor of candidate HEAD")
    if not p92.get("all_audits_passed"):
        blockers.append("p92 audit JSON evidence does not all pass")
    if not p92.get("committed_evidence_self_consistent"):
        blockers.append("p92 committed SHA256SUMS has mismatching committed metadata files")
    if not p93.get("all_audits_passed"):
        blockers.append("p93 audit JSON evidence does not all pass")
    av = p93.get("artifact_verification", {})
    if not (av.get("ok") and av.get("checks_failed") == 0):
        blockers.append("p93 artifact verification JSON is not PASS")
    if not p93.get("integration_commit_is_ancestor_of_candidate"):
        blockers.append(
            "p93 committed-evidence ELF build commit ef7b95f4 (be81fbd2) is not an ancestor of candidate HEAD")
    if not p93.get("built_tree_matches_candidate_head"):
        blockers.append("p93 committed-evidence ELF source tree does not equal candidate HEAD")
    canon = p93.get("canonical_fixed_build_peer_report", {})
    if not canon.get("canonical_source_commit_is_ancestor_of_candidate"):
        blockers.append("canonical fixed ELF source commit 5ad3c14a is not an ancestor of candidate HEAD")
    if not canon.get("committed_evidence_updated_to_canonical"):
        blockers.append(
            "p93 committed final_elf_build_info.json pins old ELF be81fbd2; canonical fixed "
            "ELF a1b86d9f / single-file PKG c1d9a22a is not anchored in committed evidence on this branch")
    if not canon.get("build_inputs_equal_candidate"):
        blockers.append(
            "canonical fixed ELF a1b86d9f was built from 5ad3c14a, whose build inputs differ "
            "from candidate HEAD: " + ", ".join(canon["build_input_files_changed_since_canonical_build"])
            + " (final artifact must be rebuilt and re-verified from the final tree)")
    obs93 = p93.get("observed_p93_candidate_elf")
    if obs93 is not None:
        if not obs93.get("matches_p93_evidence_elf"):
            blockers.append("observed p93 ELF bytes do not match p93 evidence")
        if obs93.get("rejected_host_mangled_shader_dir"):
            blockers.append(
                "p93 committed-evidence ELF be81fbd2 is rejected: host-mangled shader dir "
                "token C:/Program Files/Git/app0/assets/shaders present and 0 clean NUL-wrapped /app0 tokens")
    obs_fixed = p93.get("observed_fixed_rebuild_elf")
    if obs_fixed is not None:
        if not obs_fixed.get("matches_canonical_fixed_elf"):
            blockers.append("observed fixed ELF bytes do not match canonical a1b86d9f")
        if not obs_fixed.get("shader_path_clean"):
            blockers.append("observed fixed ELF does not embed clean /app0/assets/shaders shader dir")
    if evscan["tokens"]["p93_elf_be81fbd2"]["count_files"] == 0:
        blockers.append("final gate evidence dir contains no reference to committed-evidence ELF be81fbd2")
    if evscan["tokens"]["fixed_elf_a1b86d9f"]["count_files"] == 0:
        blockers.append("final gate evidence dir contains no reference to canonical fixed ELF a1b86d9f")
    if evscan["tokens"]["canonical_pkg_c1d9a22a"]["count_files"] == 0:
        blockers.append("final gate evidence dir contains no reference to canonical single-file PKG c1d9a22a")
    if len(blockers) == 0:
        blockers.append(
            "final gate bundle has no verified/published v2.1 artifact and 0/12 PS4 console gates PASS; "
            "P95-05 evidence audit cannot override the release gate")

    doc = {
        "schema": "dgps4.p95.agent10-elf-entry-scoring-audit.v1",
        "task": "p95",
        "subtask": "P95-05 final ELF/entry/scoring evidence audit",
        "agent": 10,
        "generated_utc": utc_now(),
        "candidate": {
            "head": head, "branch": branch,
            "tracked_dirty_files": len(tracked_dirty),
            "untracked_entries": len([x for x in porcelain if x.startswith("??")]),
            "status_porcelain": porcelain[:20],
        },
        "tool": {"path": "tools/ps4/release_gate/p95_elf_entry_scoring_audit_agent10.py", "sha256": sha256_file(Path(__file__).resolve())},
        "p86_scoring": p86,
        "p91_entry": p91,
        "p92_elf_evidence": p92,
        "p93_final_elf_evidence": p93,
        "final_gate_evidence_scan": evscan,
        "blockers": blockers,
        "verdict": "BLOCKED" if blockers else "AUDIT_PASS",
    }
    out_path = Path(args.json_out)
    if not out_path.is_absolute():
        out_path = root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out_path}")
    print(f"candidate={head[:12]} blockers={len(blockers)} verdict={doc['verdict']}")
    for b in blockers:
        print("  BLOCKER:", b)
    print("p86:", "sources", f"{p86['source_files_identical']}/{p86['source_files_total']}",
          "p07", p86.get("p07_validate_original_exe", {}).get("rc"),
          "conformance", p86.get("conformance_harness", {}).get("result_pass"))
    print("p92: audits", p92.get("all_audits_passed"), "sums_ok", p92.get("sha256sums_check", {}).get("committed_ok"),
          "mismatch", p92.get("sha256sums_check", {}).get("committed_mismatch"),
          "missing", p92.get("sha256sums_check", {}).get("not_committed"))
    print("p93: audits", p93.get("all_audits_passed"), "artifact", p93.get("artifact_verification", {}).get("checks_passed"),
          "/", p93.get("artifact_verification", {}).get("checks_total"),
          "built_tree_eq_head", p93.get("built_tree_matches_candidate_head"))
    for label in ("observed_p93_candidate_elf", "observed_fixed_rebuild_elf"):
        art = p93.get(label)
        if art:
            print(f"  {label}: sha256={art.get('sha256')} bytes={art.get('bytes')} "
                  f"shader={art.get('shader_path', {}).get('verdict')} "
                  f"entry_tokens={art.get('entry_tokens')}")
    print("p28 console command wiring:", p91.get("p28_console_command_support_from_source"))
    print("evidence_tokens:", {k: v["count_files"] for k, v in evscan["tokens"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
