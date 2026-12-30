#!/usr/bin/env python3
"""p92 build/CI integration verifier (agent-59 helper, stdlib only).

Checks the final GNM-ON PS4 ELF delivery from three angles:

1. Static CI/build wiring: the p28 GNM-ON workflow/script path
   (``build-ps4-runtime.sh`` defaulting to ``PS4_RENDER_PS4_GNM=ON``,
   ``gnm_prepare.sh``, glslang + PyYAML/Mako steps, GNM marker assertions).
2. Input tree: p28 RuntimeEngine modules/tests are present and wired into
   CMake; with ``--require-p91`` the p91 entry wiring, docs and host flow test
   are checked as well.
3. Artifacts/logs/audits: ELF64 DYN x86-64 header, GNM imports and embedded
   shader/symbol markers, ``SHA256SUMS.txt`` integrity, build-info GNM flags
   and sizes, shader manifest vs staged ``.sb`` files, clean
   ``pkg_validate`` (28 OK), optional GNM/host logs, optional strict audit
   JSONs, and optional cross-build ELF hash comparison.

This is intentionally independent from ``collect_delivery.py`` (agent-54):
it focuses on CI/workflow wiring and input-tree integration checks rather
than duplicating artifact inventory formatting.  The two tools can be run
side by side; the strict agent-16 audit JSONs remain the source of truth for
the 10/10, 7/7 and 5/5 acceptance checks.

Usage:
  python tools/ps4/p92/verify_ci_integration.py \
    --repo-root . --artifacts out/ps4-gnm \
    --gnm-log out/logs/gnm-build.log --host-log out/logs/host-build.log \
    --audit-source out/logs/source_audit.json \
    --audit-elf out/logs/elf_audit.json \
    --audit-state out/logs/state_audit.json \
    --compare-out /other/agent/out \
    --require-p91 --label final \
    --out-json reports/evidence/p92-agent59/final.json \
    --out-md reports/evidence/p92-agent59/final.md

Exit codes: 0 all checks PASS/SKIP, 2 one or more checks FAIL,
1 usage/IO error.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = 1
EXPECTED_PKG_CHECKS = 28
# p28's compile_shaders.py / shader manifest and the v2.1 package layout carry
# seven GNM shaders: clear, dg_2d, tri_static and dg_scene3d vertex/fragment.
EXPECTED_GNM_SHADERS_MIN = 7
REQUIRED_SHADER_NAMES = {
    "clear.frag.sb",
    "dg_2d.vert.sb",
    "dg_2d.frag.sb",
    "tri_static.vert.sb",
    "tri_static.frag.sb",
    "dg_scene3d.vert.sb",
    "dg_scene3d.frag.sb",
}
# The shipped runtime GNM backend (createPs4GcmBackend) links the clear and
# dg_2d shader pairs; tri_static/dg_scene3d are prototype/test shaders staged in
# the manifest but not referenced by string literal in the final ELF.
EMBEDDED_RUNTIME_SHADERS = (
    "clear.frag.sb",
    "dg_2d.vert.sb",
    "dg_2d.frag.sb",
)
GNM_STATES = (
    "boot",
    "title",
    "menu",
    "bar",
    "search",
    "result",
    "pause",
    "settings",
    "save_load",
)
GNM_IMPORTS = ("libSceGnmDriver.so", "libSceVideoOut.so")
GNM_SYMBOL = "sceGnmSubmitAndFlipCommandBuffers"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"


class VerifyError(Exception):
    """Raised for unreadable inputs or invalid CLI usage."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_kv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def parse_sha256sums(path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        match = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if match:
            entries.append((match.group(1).lower(), match.group(2).strip()))
    return entries


def parse_elf_header(path: Path) -> dict[str, Any]:
    data = path.read_bytes()[:64]
    if len(data) < 64:
        raise VerifyError(f"ELF too short: {path}")
    ident = data[:16]
    if ident[:4] != b"\x7fELF":
        raise VerifyError(f"not an ELF file: {path}")
    e_type, e_machine, _e_version, e_entry = struct.unpack_from("<HHIQ", data, 16)
    return {
        "class": ident[4],
        "data": ident[5],
        "version": ident[6],
        "e_type": e_type,
        "e_machine": e_machine,
        "e_entry": e_entry,
    }


def strip_cpp_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def add_check(checks: list[dict[str, Any]], name: str, status: str, detail: str) -> None:
    checks.append({"name": name, "status": status, "detail": detail})


def _load_workflow_job_text(repo_root: Path, job_name: str) -> tuple[str, str]:
    workflow = repo_root / ".github" / "workflows" / "build-ps4.yml"
    if not workflow.is_file():
        return "", f"missing {workflow}"
    raw = workflow.read_text(encoding="utf-8", errors="replace")
    try:
        import yaml  # type: ignore
    except Exception:
        pattern = r"(?ms)^  " + re.escape(job_name) + r":\s*$.*?(?=^  [A-Za-z0-9_-]+:\s*$|\Z)"
        match = re.search(pattern, raw)
        return (
            match.group(0) if match else "",
            "yaml unavailable; used text block" if match else f"{job_name} job block not found",
        )
    data = yaml.safe_load(raw)
    jobs = data.get("jobs") if isinstance(data, dict) else None
    job = jobs.get(job_name) if isinstance(jobs, dict) else None
    if not isinstance(job, dict):
        return "", f"{job_name} job not found in YAML"
    return json.dumps(job), f"{job_name} parsed with PyYAML"


def verify_static(repo_root: Path, require_p91: bool, checks: list[dict[str, Any]]) -> None:
    workflow_path = repo_root / ".github" / "workflows" / "build-ps4.yml"
    runtime_script = repo_root / "scripts" / "ps4" / "ci" / "build-ps4-runtime.sh"
    gnm_prepare = repo_root / "scripts" / "ps4" / "ci" / "gnm_prepare.sh"
    validator = repo_root / "scripts" / "ps4" / "ci" / "validate-workflow.py"

    # --- CI workflow: GNM build jobs install glslang + PyYAML/Mako and run
    # the GNM-ON scripts (ps4-runtime, ps4-gnm, ps4-full-package).
    workflow_raw = workflow_path.read_text(encoding="utf-8", errors="replace") if workflow_path.is_file() else ""
    errs: list[str] = []
    job_notes: list[str] = []
    for job_name, script in (
        ("ps4-runtime", "build-ps4-runtime.sh"),
        ("ps4-gnm", "build-ps4-gnm.sh"),
        ("ps4-full-package", "build-ps4-full-package.sh"),
    ):
        job_text, job_note = _load_workflow_job_text(repo_root, job_name)
        job_notes.append(job_note)
        if not job_text:
            errs.append(job_note)
            continue
        for needle in (script, "install-glslang-ci.sh", "python3-yaml", "python3-mako"):
            if needle not in job_text:
                errs.append(f"{job_name} job missing {needle}")
    for needle in ("workflow_dispatch:", "pull_request:", "push:"):
        if needle not in workflow_raw:
            errs.append(f"workflow missing trigger {needle}")
    if "OPENORBIS_VERSION: \"v0.5.4\"" not in workflow_raw:
        errs.append("OPENORBIS_VERSION v0.5.4 pin missing")
    if "GLSLANG_VERSION: \"16.7.0\"" not in workflow_raw:
        errs.append("GLSLANG_VERSION 16.7.0 pin missing")
    if "d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c" not in workflow_raw:
        errs.append("GLSLANG_SHA256 pin missing")
    add_check(
        checks,
        "ci_workflow_runtime_gnm",
        "PASS" if not errs else "FAIL",
        f"{'; '.join(job_notes)}; errors={'; '.join(errs) or 'none'}",
    )

    # --- build-ps4-runtime.sh defaults to GNM ON and asserts GNM markers ---
    errs = []
    if not runtime_script.is_file():
        errs.append("missing scripts/ps4/ci/build-ps4-runtime.sh")
    else:
        text = runtime_script.read_text(encoding="utf-8", errors="replace")
        required = (
            "PS4_RENDER_PS4_GNM:-ON",
            "gnm_prepare.sh",
            "prepare_gnm_toolchain",
            "-DDG_RENDER_PS4_GNM=$RENDER_GNM",
            "sceGnmSubmitAndFlipCommandBuffers",
            "/app0/assets/shaders",
            "render_ps4_gnm=",
            "gnm_backend=",
            "shader_sb_count=",
            "pkg_validate_ok_checks=",
            "SHA256SUMS.txt",
        )
        for needle in required:
            if needle not in text:
                errs.append(f"missing {needle}")
        if "-DDG_RENDER_PS4_GNM=OFF" in text:
            errs.append("hardcoded -DDG_RENDER_PS4_GNM=OFF found")
    add_check(
        checks,
        "ci_runtime_script_gnm_on",
        "PASS" if not errs else "FAIL",
        f"errors={'; '.join(errs) or 'none'}",
    )

    # --- gnm_prepare.sh builds PSBC, .sb shaders and libopengnm.a ---
    errs = []
    if not gnm_prepare.is_file():
        errs.append("missing scripts/ps4/ci/gnm_prepare.sh")
    else:
        text = gnm_prepare.read_text(encoding="utf-8", errors="replace")
        for needle in (
            "scripts/ps4/opengnm/build_psbc.py",
            "src/render/ps4/scripts/compile_shaders.py",
            "--require-psbc",
            "scripts/ps4/opengnm/validate_sb.py",
            "--manifest",
            "scripts/ps4/opengnm/build_opengnm_ps4.py",
            "/app0/assets/shaders",
        ):
            if needle not in text:
                errs.append(f"missing {needle}")
    add_check(
        checks,
        "ci_gnm_prepare_contract",
        "PASS" if not errs else "FAIL",
        f"errors={'; '.join(errs) or 'none'}",
    )

    # --- validate-workflow.py contract + actual run when PyYAML exists ---
    errs = []
    validator_run = "skipped (PyYAML unavailable)"
    if not validator.is_file():
        errs.append("missing scripts/ps4/ci/validate-workflow.py")
    else:
        vtext = validator.read_text(encoding="utf-8", errors="replace")
        for needle in (
            "GNM_PREPARE_REL",
            "PS4_RENDER_PS4_GNM:-ON",
            "install-glslang-ci.sh",
            "python3-yaml",
            "python3-mako",
        ):
            if needle not in vtext:
                errs.append(f"validator missing {needle}")
        try:
            import yaml  # noqa: F401
        except Exception:
            validator_run = "SKIP: PyYAML unavailable"
        else:
            proc = subprocess.run(
                [sys.executable, str(validator), "--root", str(repo_root)],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            tail = " | ".join(
                line.strip() for line in (proc.stdout + proc.stderr).splitlines() if line.strip()
            )[-300:]
            if proc.returncode != 0:
                errs.append(f"validate-workflow.py rc={proc.returncode}: {tail}")
            else:
                validator_run = tail or f"rc=0"
    status = "FAIL" if errs else ("PASS" if not validator_run.startswith("SKIP") else "PASS")
    detail = f"validator={validator_run}; errors={'; '.join(errs) or 'none'}"
    if validator_run.startswith("SKIP") and not errs:
        detail = f"validator={validator_run}; static contract OK"
    add_check(checks, "ci_workflow_validator", status, detail)

    # --- syntax checks on CI scripts ---
    errs = []
    syntax_notes: list[str] = []
    py_files = sorted((repo_root / "scripts" / "ps4").rglob("*.py")) if (repo_root / "scripts" / "ps4").is_dir() else []
    for path in py_files:
        try:
            compile(path.read_text(encoding="utf-8", errors="replace"), str(path), "exec")
        except SyntaxError as exc:
            errs.append(f"{path.name}: {exc}")
    syntax_notes.append(f"py_checked={len(py_files)}")
    sh_files = sorted((repo_root / "scripts" / "ps4").rglob("*.sh")) if (repo_root / "scripts" / "ps4").is_dir() else []
    bash = shutil.which("bash")
    if bash:
        for path in sh_files:
            proc = subprocess.run(
                [bash, "-n", str(path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0:
                errs.append(f"{path.name}: bash -n rc={proc.returncode}")
        syntax_notes.append(f"sh_checked={len(sh_files)}")
    else:
        syntax_notes.append("bash unavailable; sh syntax skipped")
    add_check(
        checks,
        "ci_scripts_syntax",
        "PASS" if not errs else "FAIL",
        f"{', '.join(syntax_notes)}; errors={'; '.join(errs) or 'none'}",
    )

    # --- p28 RuntimeEngine inputs ---
    required_files = [
        "src/ps4_app/runtime_engine.h",
        "src/ps4_app/runtime_engine.cpp",
        "src/ps4_app/runtime_state_telemetry.h",
        "src/ps4_app/runtime_state_telemetry.cpp",
        "src/ps4_app/replay_runtime_input.hpp",
        "src/ps4_app/replay_runtime_input.cpp",
        "tests/ps4_app/test_runtime_engine.cpp",
        "tests/ps4_app/test_runtime_real_flow.cpp",
        # p28 GNM scene3d backend + 7-shader set (absent from p95 base 44401792).
        "src/render/ps4/gnm_scene3d.h",
        "src/render/ps4/gnm_scene3d.cpp",
        "src/render/ps4/gnm_scene3d_ps4.h",
        "src/render/ps4/gnm_scene3d_ps4.cpp",
        "src/render/ps4/shaders/dg_scene3d.vert.glsl",
        "src/render/ps4/shaders/dg_scene3d.frag.glsl",
    ]
    missing = [rel for rel in required_files if not (repo_root / rel).is_file() or (repo_root / rel).stat().st_size == 0]
    errs = [f"missing {rel}" for rel in missing]
    token_expectations = [
        ("src/ps4_app/runtime_engine.h", "RuntimeEngine"),
        ("src/ps4_app/runtime_engine.cpp", "RuntimeEngine"),
        ("src/ps4_app/runtime_state_telemetry.h", "RuntimeStateTelemetry"),
        ("src/ps4_app/replay_runtime_input.hpp", "RuntimeInput"),
        (
            "src/render/ps4/scripts/compile_shaders.py",
            "dg_scene3d.vert",
        ),
        (
            "src/render/ps4/scripts/compile_shaders.py",
            "dg_scene3d.frag",
        ),
    ]
    for rel, token in token_expectations:
        path = repo_root / rel
        if not path.is_file():
            errs.append(f"missing {rel}")
        elif token not in path.read_text(encoding="utf-8", errors="replace"):
            errs.append(f"{rel} lacks token {token}")
    for rel, tokens in (
        (
            "src/ps4_app/CMakeLists.txt",
            ("runtime_engine.cpp", "runtime_state_telemetry.cpp", "replay_runtime_input.cpp"),
        ),
        (
            "tests/ps4_app/CMakeLists.txt",
            ("test_runtime_engine.cpp", "test_runtime_real_flow.cpp"),
        ),
    ):
        path = repo_root / rel
        if not path.is_file():
            errs.append(f"missing {rel}")
        else:
            text = path.read_text(encoding="utf-8", errors="replace")
            for token in tokens:
                if token not in text:
                    errs.append(f"{rel} missing {token}")
    add_check(
        checks,
        "p28_inputs_present",
        "PASS" if not errs else "FAIL",
        f"errors={'; '.join(errs) or 'none'}",
    )

    if not require_p91:
        return

    # --- p91 entry wiring/doc/tests ---
    doc_rel = "docs/ps4/runtime_entry_v2.md"
    doc = repo_root / doc_rel
    errs = []
    if not doc.is_file():
        errs.append("missing docs/ps4/runtime_entry_v2.md")
    else:
        doc_text = doc.read_text(encoding="utf-8", errors="replace")
        if len(doc_text.encode("utf-8")) < 1500:
            errs.append(f"doc too short ({len(doc_text.encode('utf-8'))} B < 1500)")
        lower = doc_text.lower()
        state_aliases = {
            "save_load": ("save_load", "saveload", "save load", "save/load"),
        }
        missing_states = [
            state
            for state in GNM_STATES
            if not any(alias in lower for alias in state_aliases.get(state, (state,)))
        ]
        if missing_states:
            errs.append("doc missing states " + ",".join(missing_states))
        for keyword in ("ps4_entry", "gnm", "build", "test"):
            if keyword not in lower:
                errs.append(f"doc missing keyword {keyword}")
        if not any(word in lower for word in ("hardware", "console", "pending")):
            errs.append("doc missing hardware/pending status")
    add_check(
        checks,
        "p91_doc_contract",
        "PASS" if not errs else "FAIL",
        f"errors={'; '.join(errs) or 'none'}",
    )

    entry = repo_root / "src" / "ps4_app" / "ps4_entry.cpp"
    errs = []
    if not entry.is_file():
        errs.append("missing src/ps4_app/ps4_entry.cpp")
    else:
        code = strip_cpp_comments(entry.read_text(encoding="utf-8", errors="replace"))
        engine_tokens = ("RuntimeEngine", "RealFlowEngine", "ps4_real_flow.h", "runtime_engine.h")
        if not any(tok in code for tok in engine_tokens):
            errs.append("entry lacks real engine token (RuntimeEngine/RealFlowEngine)")
        for tok in ("attachTelemetry", "finishStateTelemetry", "overlay"):
            if tok not in code:
                errs.append(f"entry missing {tok}")
        if not any(tok in code for tok in (".tick(", ".advance(", ".step(", ".pump(", "runFrame")):
            errs.append("entry lacks frame advance call")
    add_check(
        checks,
        "p91_entry_wiring",
        "PASS" if not errs else "FAIL",
        f"errors={'; '.join(errs) or 'none'}",
    )

    ports = repo_root / "src" / "ps4_app" / "ps4_runtime_ports.cpp"
    errs = []
    if not ports.is_file():
        errs.append("missing src/ps4_app/ps4_runtime_ports.cpp")
    else:
        code = strip_cpp_comments(ports.read_text(encoding="utf-8", errors="replace"))
        if "beginFrame(Color::black())" in code:
            errs.append("black-frame shell beginFrame(Color::black()) still present")
        for phrase in (
            "continuing without",
            "further errors suppressed",
            "waiting for user/pad",
            "video service idle",
        ):
            if phrase in code:
                errs.append(f"fallback phrase present: {phrase}")
    add_check(
        checks,
        "p91_ports_no_shell",
        "PASS" if not errs else "FAIL",
        f"errors={'; '.join(errs) or 'none'}",
    )

    test_ok = False
    test_note = "no real-flow/entry test found"
    for rel in (
        "tests/ps4_app/test_runtime_engine.cpp",
        "tests/ps4_app/test_runtime_real_flow.cpp",
        "tests/ps4_app/test_ps4_entry_flow.cpp",
    ):
        path = repo_root / rel
        if path.is_file() and path.stat().st_size > 0:
            text = path.read_text(encoding="utf-8", errors="replace")
            if any(tok in text for tok in ("RuntimeEngine", "RealFlowEngine", "ps4_entry", "RuntimeFlowState")):
                test_ok = True
                test_note = rel
                break
    cmake = repo_root / "tests" / "ps4_app" / "CMakeLists.txt"
    registered = False
    if cmake.is_file():
        cm_text = cmake.read_text(encoding="utf-8", errors="replace")
        for name in (
            "test_runtime_engine.cpp",
            "test_runtime_real_flow.cpp",
            "test_ps4_entry_flow.cpp",
        ):
            if name in cm_text:
                registered = True
                break
    if not test_ok:
        errs = [test_note]
    elif not registered:
        errs = ["real-flow test not registered in tests/ps4_app/CMakeLists.txt"]
    else:
        errs = []
    add_check(
        checks,
        "p91_host_flow_test",
        "PASS" if not errs else "FAIL",
        f"test={test_note}; registered={registered}; errors={'; '.join(errs) or 'none'}",
    )


def _audit_summary(path: Path, expected_command: str, checks_total: int) -> tuple[bool, str]:
    if not path.is_file():
        return False, f"missing {path}"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"unreadable JSON: {exc}"
    checks = data.get("checks", [])
    failed = [str(c.get("name", "?")) for c in checks if not c.get("ok")]
    passed = data.get("checks_passed")
    total = data.get("checks_total")
    ok = (
        bool(data.get("passed"))
        and passed == total
        and total == checks_total
        and passed == checks_total
        and not failed
    )
    detail = (
        f"command={data.get('command')} passed={passed}/{total} "
        f"expected={expected_command}:{checks_total}/{checks_total} "
        + (f"failed={','.join(failed)}" if failed else "failed=none")
    )
    return ok, detail


def verify_artifacts(
    artifacts: Path,
    opts: argparse.Namespace,
    checks: list[dict[str, Any]],
    meta: dict[str, Any],
) -> None:
    if not artifacts.is_dir():
        raise VerifyError(f"artifacts directory not found: {artifacts}")

    elf = artifacts / "drunken_goddess.elf"
    oelf = artifacts / "drunken_goddess.oelf"
    eboot = artifacts / "drunken_goddess.eboot.bin"
    pkg = artifacts / PKG_NAME
    if not pkg.is_file():
        candidates = sorted(artifacts.glob("*.pkg"))
        pkg = candidates[0] if len(candidates) == 1 else pkg
    build_info_path = artifacts / "build-info.txt"
    sums_path = artifacts / "SHA256SUMS.txt"
    manifest_path = artifacts / "shader-manifest.json"
    pkg_build_path = artifacts / "drunken_goddess.pkg-build.txt"
    readelf_path = artifacts / "drunken_goddess.readelf-header.txt"
    imports_path = artifacts / "drunken_goddess.imports.txt"

    # 1. Core files present.
    required = [
        elf,
        oelf,
        eboot,
        pkg,
        build_info_path,
        sums_path,
        manifest_path,
        pkg_build_path,
        readelf_path,
        imports_path,
        artifacts / "psbc-build-info.txt",
        artifacts / "opengnm-ps4-build-info.txt",
    ]
    missing = [p.name for p in required if not p.is_file() or p.stat().st_size == 0]
    shader_dir = artifacts / "app0" / "assets" / "shaders"
    staged_sb = sorted(shader_dir.glob("*.sb")) if shader_dir.is_dir() else []
    if len(staged_sb) < EXPECTED_GNM_SHADERS_MIN:
        missing.append(f"app0/assets/shaders/*.sb<{EXPECTED_GNM_SHADERS_MIN}")
    add_check(
        checks,
        "artifact_core_files_present",
        "PASS" if not missing else "FAIL",
        f"missing={','.join(missing) or 'none'}; staged_sb={len(staged_sb)}",
    )
    if missing:
        return

    elf_bytes = elf.stat().st_size
    elf_sha = sha256_file(elf)
    meta["elf"] = {"file": str(elf), "bytes": elf_bytes, "sha256": elf_sha}
    meta["artifacts"] = {
        "drunken_goddess.oelf": {"bytes": oelf.stat().st_size, "sha256": sha256_file(oelf)},
        "drunken_goddess.eboot.bin": {"bytes": eboot.stat().st_size, "sha256": sha256_file(eboot)},
        pkg.name: {"bytes": pkg.stat().st_size, "sha256": sha256_file(pkg)},
    }

    # 2. SHA256SUMS integrity + required entries.
    entries = parse_sha256sums(sums_path)
    listed = {name.replace("\\", "/"): digest for digest, name in entries}
    sum_errors: list[str] = []
    for required_name in (
        "drunken_goddess.elf",
        "drunken_goddess.oelf",
        "drunken_goddess.eboot.bin",
        pkg.name,
        "build-info.txt",
        "shader-manifest.json",
        "drunken_goddess.pkg-build.txt",
        "drunken_goddess.readelf-header.txt",
        "drunken_goddess.imports.txt",
        "psbc-build-info.txt",
        "opengnm-ps4-build-info.txt",
    ):
        if required_name not in listed:
            sum_errors.append(f"unlisted {required_name}")
    for rel, digest in listed.items():
        target = artifacts / rel
        if not target.is_file():
            sum_errors.append(f"missing {rel}")
            continue
        actual = sha256_file(target)
        if actual != digest:
            sum_errors.append(f"mismatch {rel}")
    add_check(
        checks,
        "sha256sums_integrity",
        "PASS" if not sum_errors else "FAIL",
        f"entries={len(entries)} errors={'; '.join(sum_errors[:8]) or 'none'}"
        + (f" (+{len(sum_errors) - 8} more)" if len(sum_errors) > 8 else ""),
    )

    # 3. ELF64 DYN x86-64 header.
    elf_errors: list[str] = []
    header: dict[str, Any] = {}
    try:
        header = parse_elf_header(elf)
    except VerifyError as exc:
        elf_errors.append(str(exc))
    if header:
        if header["class"] != 2:
            elf_errors.append(f"EI_CLASS={header['class']} != 2 (ELF64)")
        if header["data"] != 1:
            elf_errors.append(f"EI_DATA={header['data']} != 1 (LSB)")
        if header["e_type"] != 3:
            elf_errors.append(f"e_type={header['e_type']} != 3 (ET_DYN)")
        if header["e_machine"] != 62:
            elf_errors.append(f"e_machine={header['e_machine']} != 62 (x86-64)")
        if elf_bytes < 1_000_000:
            elf_errors.append(f"ELF too small ({elf_bytes} B)")
    add_check(
        checks,
        "elf_header_ps4_dyn_x86_64",
        "PASS" if not elf_errors else "FAIL",
        f"bytes={elf_bytes} sha256={elf_sha} e_type={header.get('e_type')} "
        f"e_machine={header.get('e_machine')} errors={'; '.join(elf_errors) or 'none'}",
    )

    # 4. build-info GNM flags, sizes and hashes.
    info = parse_kv(build_info_path)
    meta["build_info"] = {
        key: info.get(key)
        for key in (
            "compiler",
            "linker",
            "cmake",
            "render_ps4_gnm",
            "gnm_backend",
            "psbc_bytes",
            "psbc_sha256",
            "libopengnm_bytes",
            "libopengnm_sha256",
            "shader_sb_count",
            "pkg_validate_ok_checks",
            "packaging",
        )
        if key in info
    }
    bi_errors: list[str] = []
    if info.get("render_ps4_gnm") != "ON":
        bi_errors.append(f"render_ps4_gnm={info.get('render_ps4_gnm')}")
    if info.get("gnm_backend") != "opengnm":
        bi_errors.append(f"gnm_backend={info.get('gnm_backend')}")
    if info.get("packaging") != "ok":
        bi_errors.append(f"packaging={info.get('packaging')}")
    if info.get("pkg_validate_ok_checks") != str(EXPECTED_PKG_CHECKS):
        bi_errors.append(f"pkg_validate_ok_checks={info.get('pkg_validate_ok_checks')}")
    try:
        shader_count = int(info.get("shader_sb_count", "-1"))
    except ValueError:
        shader_count = -1
    if shader_count < EXPECTED_GNM_SHADERS_MIN:
        bi_errors.append(f"shader_sb_count={info.get('shader_sb_count')}")
    for key, expected in (
        ("elf_bytes", elf_bytes),
        ("oelf_bytes", oelf.stat().st_size),
        ("eboot_bytes", eboot.stat().st_size),
        ("pkg_bytes", pkg.stat().st_size),
    ):
        if info.get(key) != str(expected):
            bi_errors.append(f"{key}={info.get(key)} expected={expected}")
    for key in ("psbc_sha256", "libopengnm_sha256"):
        if not info.get(key):
            bi_errors.append(f"{key} missing")
    add_check(
        checks,
        "build_info_gnm_on",
        "PASS" if not bi_errors else "FAIL",
        f"render={info.get('render_ps4_gnm')} backend={info.get('gnm_backend')} "
        f"shaders={info.get('shader_sb_count')} pkg_ok={info.get('pkg_validate_ok_checks')} "
        f"errors={'; '.join(bi_errors) or 'none'}",
    )

    # 5. GNM imports and embedded markers.
    imports_text = imports_path.read_text(encoding="utf-8", errors="replace")
    readelf_text = readelf_path.read_text(encoding="utf-8", errors="replace")
    elf_data = elf.read_bytes()
    marker_errors: list[str] = []
    for dep in GNM_IMPORTS:
        if dep not in imports_text:
            marker_errors.append(f"imports missing {dep}")
    if GNM_SYMBOL not in imports_text:
        marker_errors.append(f"imports missing {GNM_SYMBOL}")
    for needle in ("ELF64", "X86-64", "DYN"):
        if needle not in readelf_text:
            marker_errors.append(f"readelf header missing {needle}")
    for shader in EMBEDDED_RUNTIME_SHADERS:
        if shader.encode("ascii") not in elf_data:
            marker_errors.append(f"ELF missing {shader}")
    if GNM_SYMBOL.encode("ascii") not in elf_data:
        marker_errors.append(f"ELF missing {GNM_SYMBOL}")
    add_check(
        checks,
        "gnm_imports_and_markers",
        "PASS" if not marker_errors else "FAIL",
        f"errors={'; '.join(marker_errors) or 'none'}",
    )

    # 6. Shader manifest vs staged .sb files.
    shader_errors: list[str] = []
    entries_json: list[dict[str, Any]] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries_json = manifest.get("shaders", []) if isinstance(manifest, dict) else []
    except (OSError, json.JSONDecodeError) as exc:
        shader_errors.append(f"manifest unreadable: {exc}")
    manifest_names: list[str] = []
    for entry in entries_json:
        if not isinstance(entry, dict):
            shader_errors.append("non-object manifest entry")
            continue
        name = str(entry.get("file") or entry.get("name") or "").replace("\\", "/")
        name = Path(name).name
        if not name:
            shader_errors.append("manifest entry without file")
            continue
        manifest_names.append(name)
        target = shader_dir / name
        if not target.is_file():
            shader_errors.append(f"{name}: missing staged file")
            continue
        if "size" in entry and target.stat().st_size != entry.get("size"):
            shader_errors.append(f"{name}: size mismatch")
        if "sha256" in entry and sha256_file(target) != str(entry.get("sha256", "")).lower():
            shader_errors.append(f"{name}: sha256 mismatch")
    if len(entries_json) < EXPECTED_GNM_SHADERS_MIN:
        shader_errors.append(f"manifest count {len(entries_json)} < {EXPECTED_GNM_SHADERS_MIN}")
    missing_required = sorted(REQUIRED_SHADER_NAMES - set(manifest_names))
    if missing_required:
        shader_errors.append("missing required " + ",".join(missing_required))
    staged_names = sorted(p.name for p in staged_sb)
    if sorted(manifest_names) != staged_names:
        shader_errors.append(f"manifest={len(manifest_names)} staged={len(staged_names)}")
    if shader_count != len(entries_json):
        shader_errors.append(
            f"build-info shader_sb_count={info.get('shader_sb_count')} != manifest {len(entries_json)}"
        )
    add_check(
        checks,
        "shader_manifest_staged_match",
        "PASS" if not shader_errors else "FAIL",
        f"manifest_sb={len(entries_json)} staged_sb={len(staged_names)} "
        f"required_present={sorted(REQUIRED_SHADER_NAMES & set(manifest_names))} "
        f"errors={'; '.join(shader_errors) or 'none'}",
    )

    # 7. pkg_validate clean.
    pkg_text = pkg_build_path.read_text(encoding="utf-8", errors="replace")
    ok_lines = len(re.findall(r"(?m)^\[OK\]", pkg_text))
    fail_lines = len(re.findall(r"(?m)^\[(?:FAIL|ERROR)\]", pkg_text))
    reported = info.get("pkg_validate_ok_checks")
    pkg_errors: list[str] = []
    if ok_lines < EXPECTED_PKG_CHECKS:
        pkg_errors.append(f"OK lines {ok_lines} < {EXPECTED_PKG_CHECKS}")
    if fail_lines != 0:
        pkg_errors.append(f"FAIL/ERROR lines {fail_lines}")
    if reported != str(ok_lines):
        pkg_errors.append(f"build-info reports {reported} != {ok_lines}")
    add_check(
        checks,
        "pkg_validate_clean",
        "PASS" if not pkg_errors else "FAIL",
        f"ok_lines={ok_lines} fail_lines={fail_lines} reported={reported} "
        f"errors={'; '.join(pkg_errors) or 'none'}",
    )

    # 8. Optional GNM build log.
    if opts.gnm_log:
        gnm_path = Path(opts.gnm_log).resolve()
        if not gnm_path.is_file():
            raise VerifyError(f"GNM log not found: {gnm_path}")
        gnm_text = gnm_path.read_text(encoding="utf-8", errors="replace")
        complete = re.search(
            r"runtime ELF/OELF/eboot \+ fake PKG complete \((\d+) pkg_validate checks OK\)",
            gnm_text,
        )
        log_errors: list[str] = []
        if "GNM renderer enabled" not in gnm_text:
            log_errors.append("missing GNM renderer enabled marker")
        if "GNM prerequisites ready" not in gnm_text:
            log_errors.append("missing GNM prerequisites ready marker")
        if not complete:
            log_errors.append("missing completion line")
        elif int(complete.group(1)) != EXPECTED_PKG_CHECKS:
            log_errors.append(f"completion pkg checks={complete.group(1)}")
        if re.search(r"(?m)^\[ps4-runtime\] ERROR:", gnm_text):
            log_errors.append("ps4-runtime ERROR line present")
        meta["gnm_log"] = {
            "file": str(gnm_path),
            "bytes": gnm_path.stat().st_size,
            "sha256": sha256_file(gnm_path),
            "tail": [line[:240] for line in gnm_text.splitlines()[-3:]],
            "complete_line": complete.group(0) if complete else None,
        }
        add_check(
            checks,
            "gnm_build_log_complete",
            "PASS" if not log_errors else "FAIL",
            f"bytes={gnm_path.stat().st_size} errors={'; '.join(log_errors) or 'none'}",
        )

    # 9. Optional host ctest log.
    if opts.host_log:
        host_path = Path(opts.host_log).resolve()
        if not host_path.is_file():
            raise VerifyError(f"host log not found: {host_path}")
        host_text = host_path.read_text(encoding="utf-8", errors="replace")
        summary = re.search(
            r"100% tests passed, 0 tests failed out of (\d+)", host_text
        )
        failed_summary = re.search(r"(\d+) tests failed out of (\d+)", host_text)
        host_errors: list[str] = []
        if "100% tests passed, 0 tests failed out of" not in host_text:
            if failed_summary:
                host_errors.append(
                    f"{failed_summary.group(1)} tests failed out of {failed_summary.group(2)}"
                )
            else:
                host_errors.append("ctest 100% passed summary not found")
        total = int(summary.group(1)) if summary else None
        meta["host_log"] = {
            "file": str(host_path),
            "bytes": host_path.stat().st_size,
            "sha256": sha256_file(host_path),
            "tests_total": total,
            "summary": summary.group(0) if summary else None,
        }
        add_check(
            checks,
            "host_ctest_all_passed",
            "PASS" if not host_errors else "FAIL",
            f"ctest_total={total} errors={'; '.join(host_errors) or 'none'}",
        )

    # 10. Optional strict audit JSONs.
    audits = [
        ("audit_source", opts.audit_source, "source", 10),
        ("audit_elf", opts.audit_elf, "elf", 7),
        ("audit_state", opts.audit_state, "state", 5),
    ]
    for check_name, raw_path, expected_cmd, total_expected in audits:
        if not raw_path:
            continue
        path = Path(raw_path).resolve()
        ok, detail = _audit_summary(path, expected_cmd, total_expected)
        add_check(checks, check_name, "PASS" if ok else "FAIL", detail)
    for idx, raw_path in enumerate(opts.audit_json or []):
        path = Path(raw_path).resolve()
        if not path.is_file():
            add_check(checks, f"audit_json_{idx}", "FAIL", f"missing {path}")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            ok = bool(data.get("passed")) and data.get("checks_passed") == data.get("checks_total")
            detail = (
                f"command={data.get('command')} passed={data.get('checks_passed')}/"
                f"{data.get('checks_total')}"
            )
        except (OSError, json.JSONDecodeError) as exc:
            ok, detail = False, f"unreadable JSON: {exc}"
        add_check(checks, f"audit_json_{idx}", "PASS" if ok else "FAIL", detail)

    # 11. Optional cross-build ELF comparison.
    if opts.compare_out:
        other_dir = Path(opts.compare_out).resolve()
        other_elf = other_dir / "drunken_goddess.elf"
        if not other_elf.is_file():
            add_check(
                checks,
                "cross_build_elf_match",
                "FAIL",
                f"missing {other_elf}",
            )
        else:
            other_sha = sha256_file(other_elf)
            other_bytes = other_elf.stat().st_size
            add_check(
                checks,
                "cross_build_elf_match",
                "PASS" if other_sha == elf_sha else "FAIL",
                f"this={elf_sha} ({elf_bytes} B) other={other_sha} ({other_bytes} B)",
            )


def verify(args: argparse.Namespace) -> dict[str, Any]:
    repo_root = Path(args.repo_root).resolve()
    if not repo_root.is_dir():
        raise VerifyError(f"repo root not found: {repo_root}")
    checks: list[dict[str, Any]] = []
    meta: dict[str, Any] = {
        "label": args.label,
        "repo_root": str(repo_root),
        "artifacts": str(Path(args.artifacts).resolve()) if args.artifacts else None,
        "require_p91": bool(args.require_p91),
    }
    verify_static(repo_root, bool(args.require_p91), checks)
    if args.artifacts:
        verify_artifacts(Path(args.artifacts).resolve(), args, checks, meta)
    if not args.artifacts:
        meta["note"] = "no --artifacts supplied; static/integration checks only"
    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = sum(1 for c in checks if c["status"] == "FAIL")
    skipped = sum(1 for c in checks if c["status"] == "SKIP")
    return {
        "schema": SCHEMA,
        "tool": "tools/ps4/p92/verify_ci_integration.py",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ok": failed == 0,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "checks": checks,
        **meta,
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# p92 CI integration verification ({result['label']})")
    lines.append("")
    lines.append(f"- generated_utc: `{result['generated_utc']}`")
    lines.append(f"- tool: `{result['tool']}`")
    lines.append(f"- repo_root: `{result['repo_root']}`")
    if result.get("artifacts"):
        lines.append(f"- artifacts: `{result['artifacts']}`")
    lines.append(
        f"- **Checks: {result['passed']}/{len(result['checks'])} PASS, "
        f"{result['failed']} FAIL, {result['skipped']} SKIP**"
    )
    lines.append("")
    if result.get("elf"):
        lines.append("## ELF")
        lines.append("")
        lines.append(
            f"- `drunken_goddess.elf`: {result['elf']['bytes']} bytes, "
            f"sha256 `{result['elf']['sha256']}`"
        )
        for name, rec in result.get("artifacts", {}).items():
            lines.append(f"- `{name}`: {rec['bytes']} bytes, sha256 `{rec['sha256']}`")
        lines.append("")
    if result.get("build_info"):
        lines.append("## Build info")
        lines.append("")
        for key, value in result["build_info"].items():
            lines.append(f"- {key}: `{value}`")
        lines.append("")
    lines.append("## Checks")
    lines.append("")
    lines.append("| status | check | detail |")
    lines.append("| --- | --- | --- |")
    for check in result["checks"]:
        detail = str(check["detail"]).replace("|", "\\|")
        lines.append(f"| {check['status']} | `{check['name']}` | {detail} |")
    lines.append("")
    if result.get("gnm_log"):
        lines.append("## GNM build log")
        lines.append("")
        log = result["gnm_log"]
        lines.append(f"- file: `{log['file']}`")
        lines.append(f"- bytes: {log['bytes']}, sha256 `{log['sha256']}`")
        lines.append(f"- completion: `{log.get('complete_line')}`")
        lines.append("")
    if result.get("host_log"):
        lines.append("## Host CTest log")
        lines.append("")
        host = result["host_log"]
        lines.append(f"- file: `{host['file']}`")
        lines.append(f"- total tests: {host.get('tests_total')}")
        lines.append(f"- summary: `{host.get('summary')}`")
        lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=".", help="repository/worktree root")
    parser.add_argument("--artifacts", help="GNM-ON PS4 build artifacts directory")
    parser.add_argument("--gnm-log", help="PS4 GNM build log")
    parser.add_argument("--host-log", help="host build/ctest log")
    parser.add_argument("--audit-source", help="agent-16 strict source audit JSON")
    parser.add_argument("--audit-elf", help="agent-16 strict ELF audit JSON")
    parser.add_argument("--audit-state", help="agent-16 strict state audit JSON")
    parser.add_argument("--audit-json", action="append", default=[], help="other audit JSON")
    parser.add_argument("--compare-out", help="second artifacts dir for ELF sha256 match")
    parser.add_argument("--require-p91", action="store_true", help="also require p91 wiring/doc/tests")
    parser.add_argument("--label", default="run")
    parser.add_argument("--out-json", help="write JSON result")
    parser.add_argument("--out-md", help="write Markdown summary")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = verify(args)
    except VerifyError as exc:
        print(f"verify_ci_integration: ERROR: {exc}", file=sys.stderr)
        return 1
    for check in result["checks"]:
        print(f"[{check['status']}] {check['name']}: {check['detail']}")
    print(
        f"verify_ci_integration: {'PASS' if result['ok'] else 'FAIL'} "
        f"({result['passed']}/{len(result['checks'])} checks, "
        f"{result['failed']} failed, {result['skipped']} skipped)"
    )
    if args.out_json:
        out_json = Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.out_md:
        out_md = Path(args.out_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_markdown(result) + "\n", encoding="utf-8")
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
