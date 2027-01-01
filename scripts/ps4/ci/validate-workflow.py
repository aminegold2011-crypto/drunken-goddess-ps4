#!/usr/bin/env python3
"""Structural validation for .github/workflows/build-ps4.yml and its CI scripts.

This complements ``actionlint`` (which validates GitHub Actions expressions and
shell snippets) with repository-specific invariants:

* only ``ubuntu-latest`` and a bounded timeout;
* ``permissions`` limited to ``contents: read`` and no secret references;
* every ``uses:`` action pinned to a full 40-character commit SHA from the
  reviewed allow-list (no floating tags such as ``@v4``);
* toolchain version/SHA-256 constants in the workflow, the installer script and
  the cache key agree;
* referenced local scripts exist.

Requires PyYAML (``python -m pip install pyyaml``).
Usage: python scripts/ps4/ci/validate-workflow.py [--root REPO_ROOT]
Exit code 0 on success, 1 with a list of errors otherwise.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

# Reviewed action pins. Update together with the workflow and actionlint run.
PINNED_ACTIONS = {
    "actions/checkout": "11d5960a326750d5838078e36cf38b85af677262",  # v4.4.0
    "actions/cache/restore": "0057852bfaa89a56745cba8c7296529d2fc39830",  # v4.3.0
    "actions/cache/save": "0057852bfaa89a56745cba8c7296529d2fc39830",  # v4.3.0
    "actions/upload-artifact": "ea165f8d65b6e75b540449e92b4886f43607fa02",  # v4.6.2
}

WORKFLOW_REL = Path(".github/workflows/build-ps4.yml")
INSTALLER_REL = Path("scripts/ps4/ci/install-openorbis-ci.sh")
BUILDER_REL = Path("scripts/ps4/ci/build-ps4-samples.sh")
RUNTIME_BUILDER_REL = Path("scripts/ps4/ci/build-ps4-runtime.sh")
CROSS_BUILDER_REL = Path("scripts/ps4/ci/build-ps4-cross-compile.sh")
CROSS_AUDIT_REL = Path("scripts/ps4/ci/ps4_cross_compile_audit.py")
GNM_BUILDER_REL = Path("scripts/ps4/ci/build-ps4-gnm.sh")
OPENH264_FETCH_REL = Path("scripts/ps4/ci/fetch-openh264-ci.sh")
AAC_FETCH_REL = Path("scripts/ps4/ci/fetch-aac-ci.sh")
AAC_BUILDER_REL = Path("scripts/ps4/ci/build_aac.py")
AAC_WRAPPER_BUILDER_REL = Path("scripts/ps4/ci/build-aac.sh")
REPRODUCE_WRITER_REL = Path("scripts/ps4/ci/write_reproduce.py")
GLSLANG_INSTALLER_REL = Path("scripts/ps4/ci/install-glslang-ci.sh")
PKGTOOL_COMPAT_REL = Path("scripts/ps4/ci/install-pkgtool-compat-ci.sh")
ICON_SCRIPT_REL = Path("scripts/ps4/ci/make_ps4_icon.py")
FULL_PACKAGE_BUILDER_REL = Path("scripts/ps4/ci/build-ps4-full-package.sh")
GNM_PREPARE_REL = Path("scripts/ps4/ci/gnm_prepare.sh")
PACKAGE_FULL_SCRIPT_REL = Path("scripts/ps4/package_full.py")
FIXTURE_BUNDLE_SCRIPT_REL = Path("scripts/ps4/ci/make_fixture_bundle.py")
EXPECTED_JOBS = ("ps4-samples", "ps4-runtime", "ps4-cross-compile", "ps4-gnm", "ps4-full-package")
EXPECTED_EXECUTED_SCRIPTS = (
    "scripts/ps4/ci/install-openorbis-ci.sh",
    "scripts/ps4/ci/build-ps4-samples.sh",
    "scripts/ps4/ci/build-ps4-runtime.sh",
    "scripts/ps4/ci/build-ps4-cross-compile.sh",
    "scripts/ps4/ci/install-glslang-ci.sh",
    "scripts/ps4/ci/build-ps4-gnm.sh",
    "scripts/ps4/ci/fetch-openh264-ci.sh",
    "scripts/ps4/ci/fetch-aac-ci.sh",
    "scripts/ps4/ci/install-pkgtool-compat-ci.sh",
    "scripts/ps4/ci/build-ps4-full-package.sh",
)
EXPECTED_ARTIFACT_PREFIXES = (
    "ps4-samples-", "ps4-runtime-", "ps4-cross-", "ps4-gnm-", "ps4-full-package-",
)
GLSLANG_VERSION = "16.7.0"
GLSLANG_SHA256 = "d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c"
GLSLANG_URL = (
    "https://github.com/KhronosGroup/glslang/releases/download/"
    "16.7.0/glslang-16.7.0-linux-x86_64-release.tar.gz"
)
GLSLANG_ROOT = "/opt/pacbrew/ps4/glslang-16.7.0"
OPENH264_VERSION = "v2.6.0"
OPENH264_COMMIT = "652bdb7719f30b52b08e506645a7322ff1b2cc6f"
OPENH264_SHA256 = "7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85"
OPENH264_URL = (
    "https://github.com/cisco/openh264/archive/"
    "652bdb7719f30b52b08e506645a7322ff1b2cc6f.tar.gz"
)
OPENH264_SRC = "/opt/pacbrew/ps4/openh264-2.6.0"
AAC_VERSION = "v2.0.3"
AAC_SHA256 = "e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78"
AAC_URL = "https://github.com/mstorsjo/fdk-aac/archive/refs/tags/v2.0.3.tar.gz"
AAC_SRC = "/opt/pacbrew/ps4/fdk-aac-2.0.3"
LIBSSL11_URL = (
    "https://archive.ubuntu.com/ubuntu/pool/main/o/openssl/"
    "libssl1.1_1.1.0g-2ubuntu4_amd64.deb"
)
LIBSSL11_SHA256 = "82e424d50e144320319414a1964d3a980abde4bc39fc7d8c2885819328cb5cb4"
LIBSSL11_ROOT = "/opt/pacbrew/ps4/libssl1.1"
SHA40_RE = re.compile(r"^[a-f0-9]{40}$")


def load_workflow(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("workflow root is not a mapping")
    # PyYAML resolves unquoted YAML 1.1 `on:` to boolean True.
    if True in data and "on" not in data:
        data["on"] = data.pop(True)
    return data


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    workflow_path = root / WORKFLOW_REL
    if not workflow_path.is_file():
        return [f"missing workflow file: {WORKFLOW_REL}"]
    raw = workflow_path.read_text(encoding="utf-8")
    try:
        wf = load_workflow(workflow_path)
    except (yaml.YAMLError, ValueError) as exc:
        return [f"workflow YAML parse error: {exc}"]

    # Triggers and permissions.
    triggers = wf.get("on")
    if not isinstance(triggers, dict):
        errors.append("workflow `on` must be a mapping")
        triggers = {}
    for expected in ("workflow_dispatch", "pull_request", "push"):
        if expected not in triggers:
            errors.append(f"workflow `on` is missing trigger: {expected}")
    dispatch = triggers.get("workflow_dispatch") or {}
    inputs = dispatch.get("inputs", {}) if isinstance(dispatch, dict) else {}
    if "upload_artifacts" not in inputs:
        errors.append("workflow_dispatch must expose the upload_artifacts input")
    elif inputs["upload_artifacts"].get("type") != "boolean":
        errors.append("upload_artifacts input must be type: boolean")

    if wf.get("permissions") != {"contents": "read"}:
        errors.append("workflow permissions must be exactly {'contents': 'read'}")
    if re.search(r"secrets\.", raw):
        errors.append("workflow must not reference `secrets.`")
    for forbidden in ("PROJECT_TOKEN", "TAILSCALE_", "FLEET_SSH", "GITHUB_TOKEN"):
        if forbidden in raw:
            errors.append(f"workflow must not reference credential symbol: {forbidden}")
    if re.search(r"pull_request_target", raw):
        errors.append("workflow must not use pull_request_target")

    # Environment constants and cross-file consistency.
    env = wf.get("env") or {}
    version = str(env.get("OPENORBIS_VERSION", ""))
    sha = str(env.get("OPENORBIS_SHA256", ""))
    url = str(env.get("OPENORBIS_URL", ""))
    cache_key = str(env.get("OPENORBIS_CACHE_KEY", ""))
    root_dir = str(env.get("OPENORBIS_ROOT", ""))
    if not re.fullmatch(r"v\d+\.\d+\.\d+", version):
        errors.append(f"OPENORBIS_VERSION must be a pinned semver tag, got {version!r}")
    if not SHA40_RE.match(sha) and not re.fullmatch(r"[a-f0-9]{64}", sha):
        errors.append(f"OPENORBIS_SHA256 must be 64 lowercase hex chars, got {sha!r}")
    expected_url_tail = (
        f"https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/releases/download/{version}/"
    )
    if not url.startswith(expected_url_tail) or not url.endswith(".tar.gz"):
        errors.append(f"OPENORBIS_URL must be the pinned OpenOrbis release asset: {url!r}")
    if root_dir != "/opt/pacbrew/ps4/openorbis":
        errors.append("OPENORBIS_ROOT must stay /opt/pacbrew/ps4/openorbis (ps4-kit default)")
    if version not in cache_key or sha[:16] not in cache_key:
        errors.append("OPENORBIS_CACHE_KEY must embed the toolchain version and SHA-256 prefix")

    installer = root / INSTALLER_REL
    if not installer.is_file():
        errors.append(f"missing installer script: {INSTALLER_REL}")
    else:
        inst = installer.read_text(encoding="utf-8")
        for var, val in (
            ("OPENORBIS_VERSION", version),
            ("OPENORBIS_SHA256", sha),
        ):
            if f'${{{var}:-{val}}}' not in inst:
                errors.append(f"{INSTALLER_REL} default {var} does not match workflow ({val})")
        if root_dir not in inst:
            errors.append(f"{INSTALLER_REL} default OPENORBIS_ROOT does not match workflow")
    for script_rel in (
        BUILDER_REL,
        RUNTIME_BUILDER_REL,
        CROSS_BUILDER_REL,
        CROSS_AUDIT_REL,
        GNM_BUILDER_REL,
        ICON_SCRIPT_REL,
        FULL_PACKAGE_BUILDER_REL,
        GNM_PREPARE_REL,
        PACKAGE_FULL_SCRIPT_REL,
        FIXTURE_BUNDLE_SCRIPT_REL,
        AAC_FETCH_REL,
        AAC_BUILDER_REL,
        AAC_WRAPPER_BUILDER_REL,
        REPRODUCE_WRITER_REL,
    ):
        if not (root / script_rel).is_file():
            errors.append(f"missing builder script: {script_rel}")

    # PkgTool.Core on Ubuntu 22.04+/libssl3 needs a private libssl1.1. The
    # workflow env and install script defaults must stay pinned together.
    libssl_url = str(env.get("LIBSSL11_DEB_URL", ""))
    libssl_sha = str(env.get("LIBSSL11_DEB_SHA256", ""))
    libssl_root = str(env.get("LIBSSL11_ROOT", ""))
    if libssl_url != LIBSSL11_URL:
        errors.append(f"LIBSSL11_DEB_URL must stay pinned to {LIBSSL11_URL}, got {libssl_url!r}")
    if libssl_sha != LIBSSL11_SHA256:
        errors.append(f"LIBSSL11_DEB_SHA256 must stay pinned to {LIBSSL11_SHA256}, got {libssl_sha!r}")
    if libssl_root != LIBSSL11_ROOT:
        errors.append(f"LIBSSL11_ROOT must stay {LIBSSL11_ROOT}, got {libssl_root!r}")
    compat = root / PKGTOOL_COMPAT_REL
    if not compat.is_file():
        errors.append(f"missing PkgTool.Core compat installer: {PKGTOOL_COMPAT_REL}")
    else:
        compat_text = compat.read_text(encoding="utf-8")
        for var, val in (
            ("LIBSSL11_DEB_URL", libssl_url),
            ("LIBSSL11_DEB_SHA256", libssl_sha),
            ("LIBSSL11_ROOT", libssl_root),
        ):
            if f'${{{var}:-{val}}}' not in compat_text:
                errors.append(f"{PKGTOOL_COMPAT_REL} default {var} does not match workflow ({val})")

    # Pinned Khronos glslang release used by the PS4 GNM job.
    glslang_version = str(env.get("GLSLANG_VERSION", ""))
    glslang_sha = str(env.get("GLSLANG_SHA256", ""))
    glslang_url = str(env.get("GLSLANG_URL", ""))
    glslang_root = str(env.get("GLSLANG_ROOT", ""))
    if glslang_version != GLSLANG_VERSION:
        errors.append(f"GLSLANG_VERSION must be {GLSLANG_VERSION}, got {glslang_version!r}")
    if glslang_sha != GLSLANG_SHA256:
        errors.append(f"GLSLANG_SHA256 must be {GLSLANG_SHA256}, got {glslang_sha!r}")
    if glslang_url != GLSLANG_URL:
        errors.append(f"GLSLANG_URL must be {GLSLANG_URL}, got {glslang_url!r}")
    if glslang_root != GLSLANG_ROOT:
        errors.append(f"GLSLANG_ROOT must be {GLSLANG_ROOT}, got {glslang_root!r}")
    glslang_installer = root / GLSLANG_INSTALLER_REL
    if not glslang_installer.is_file():
        errors.append(f"missing glslang installer script: {GLSLANG_INSTALLER_REL}")
    else:
        glslang_text = glslang_installer.read_text(encoding="utf-8")
        for var, val in (
            ("GLSLANG_VERSION", glslang_version),
            ("GLSLANG_SHA256", glslang_sha),
        ):
            if f'${{{var}:-{val}}}' not in glslang_text:
                errors.append(
                    f"{GLSLANG_INSTALLER_REL} default {var} does not match workflow ({val})"
                )
        if "glslang-${GLSLANG_VERSION}-linux-x86_64-release.tar.gz" not in glslang_text:
            errors.append(
                f"{GLSLANG_INSTALLER_REL} does not build the pinned Linux release asset URL"
            )
        if "GLSLANG_ROOT:-/opt/pacbrew/ps4/glslang-${GLSLANG_VERSION}" not in glslang_text:
            errors.append(
                f"{GLSLANG_INSTALLER_REL} default GLSLANG_ROOT does not match workflow"
            )

    # Pinned Cisco OpenH264 v2.6.0 used by the PS4 Orbis software decoder
    # (video smoke + fix05 production runtime/full-package ELFs).
    oh264_version = str(env.get("OPENH264_VERSION", ""))
    oh264_commit = str(env.get("OPENH264_COMMIT", ""))
    oh264_sha = str(env.get("OPENH264_SHA256", ""))
    oh264_url = str(env.get("OPENH264_URL", ""))
    oh264_src = str(env.get("OPENH264_SRC", ""))
    if oh264_version != OPENH264_VERSION:
        errors.append(f"OPENH264_VERSION must be {OPENH264_VERSION}, got {oh264_version!r}")
    if oh264_commit != OPENH264_COMMIT:
        errors.append(f"OPENH264_COMMIT must be {OPENH264_COMMIT}, got {oh264_commit!r}")
    if oh264_sha != OPENH264_SHA256:
        errors.append(f"OPENH264_SHA256 must be {OPENH264_SHA256}, got {oh264_sha!r}")
    if oh264_url != OPENH264_URL:
        errors.append(f"OPENH264_URL must be {OPENH264_URL}, got {oh264_url!r}")
    if oh264_url != f"https://github.com/cisco/openh264/archive/{oh264_commit}.tar.gz":
        errors.append("OPENH264_URL must match the pinned OPENH264_COMMIT")
    if oh264_src != OPENH264_SRC:
        errors.append(f"OPENH264_SRC must be {OPENH264_SRC}, got {oh264_src!r}")
    oh264_fetcher = root / OPENH264_FETCH_REL
    if not oh264_fetcher.is_file():
        errors.append(f"missing OpenH264 fetcher script: {OPENH264_FETCH_REL}")
    else:
        oh264_text = oh264_fetcher.read_text(encoding="utf-8")
        for var, val in (
            ("OPENH264_VERSION", oh264_version),
            ("OPENH264_COMMIT", oh264_commit),
            ("OPENH264_SHA256", oh264_sha),
            ("OPENH264_SRC", oh264_src),
        ):
            if f'${{{var}:-{val}}}' not in oh264_text:
                errors.append(
                    f"{OPENH264_FETCH_REL} default {var} does not match workflow ({val})"
                )
        if "https://github.com/cisco/openh264/archive/${OPENH264_COMMIT}.tar.gz" not in oh264_text:
            errors.append(
                f"{OPENH264_FETCH_REL} does not build the pinned OpenH264 archive URL"
            )

    # Pinned FDK-AAC v2.0.3 used by the PS4 Orbis AAC-LC movie audio decoder
    # (fix05 production runtime/full-package ELFs).
    aac_version = str(env.get("AAC_VERSION", ""))
    aac_sha = str(env.get("AAC_SHA256", ""))
    aac_url = str(env.get("AAC_URL", ""))
    aac_src = str(env.get("AAC_SRC", ""))
    if aac_version != AAC_VERSION:
        errors.append(f"AAC_VERSION must be {AAC_VERSION}, got {aac_version!r}")
    if aac_sha != AAC_SHA256:
        errors.append(f"AAC_SHA256 must be {AAC_SHA256}, got {aac_sha!r}")
    if aac_url != AAC_URL:
        errors.append(f"AAC_URL must be {AAC_URL}, got {aac_url!r}")
    if aac_version not in aac_url:
        errors.append("AAC_URL must embed the pinned AAC_VERSION")
    if aac_src != AAC_SRC:
        errors.append(f"AAC_SRC must be {AAC_SRC}, got {aac_src!r}")
    aac_fetcher = root / AAC_FETCH_REL
    if aac_fetcher.is_file():
        aac_text = aac_fetcher.read_text(encoding="utf-8")
        for var, val in (
            ("AAC_VERSION", aac_version),
            ("AAC_SHA256", aac_sha),
            ("AAC_SRC", aac_src),
        ):
            if f'${{{var}:-{val}}}' not in aac_text:
                errors.append(
                    f"{AAC_FETCH_REL} default {var} does not match workflow ({val})"
                )
        if "https://github.com/mstorsjo/fdk-aac/archive/refs/tags/${AAC_VERSION}.tar.gz" not in aac_text:
            errors.append(
                f"{AAC_FETCH_REL} does not build the pinned FDK-AAC archive URL"
            )
    if AAC_BUILDER_REL.is_file():
        aac_builder_text = (root / AAC_BUILDER_REL).read_text(encoding="utf-8")
        for needle in ("--variant", "aacDecoder_Open", "libdg_aac.a"):
            if needle not in aac_builder_text:
                errors.append(f"{AAC_BUILDER_REL} does not reference {needle}")

    gnm_builder = root / GNM_BUILDER_REL
    if gnm_builder.is_file():
        gnm_text = gnm_builder.read_text(encoding="utf-8")
        for needle in (
            "scripts/ps4/opengnm/build_psbc.py",
            "src/render/ps4/scripts/compile_shaders.py",
            "scripts/ps4/opengnm/validate_sb.py",
            "scripts/ps4/opengnm/build_opengnm_ps4.py",
            "scripts/ps4/build_pkg.py",
            "make_ps4_icon.py",
            "cmake/toolchains/ps4.cmake",
            "--require-psbc",
            "/app0/assets/shaders",
            "dg_ps4_video_smoke",
            "video: RESULT PASS",
            "DGOD00004",
        ):
            if needle not in gnm_text:
                errors.append(f"{GNM_BUILDER_REL} does not reference {needle}")

    # Jobs and steps.
    jobs = wf.get("jobs") or {}
    if not isinstance(jobs, dict) or not jobs:
        errors.append("workflow has no jobs")
        jobs = {}
    for expected_job in EXPECTED_JOBS:
        if expected_job not in jobs:
            errors.append(f"workflow is missing expected job: {expected_job}")
    step_count = 0
    uses_seen: dict[str, int] = {}
    referenced_scripts: set[str] = set()
    artifact_names: list[str] = []
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            errors.append(f"job {job_id} is not a mapping")
            continue
        if job.get("runs-on") != "ubuntu-latest":
            errors.append(f"job {job_id} must run on ubuntu-latest")
        timeout = job.get("timeout-minutes")
        if not isinstance(timeout, int) or not (1 <= timeout <= 60):
            errors.append(f"job {job_id} needs timeout-minutes within 1..60, got {timeout!r}")
        steps = job.get("steps")
        if not isinstance(steps, list) or not steps:
            errors.append(f"job {job_id} has no steps")
            continue
        for idx, step in enumerate(steps):
            step_count += 1
            if not isinstance(step, dict):
                errors.append(f"job {job_id} step {idx} is not a mapping")
                continue
            uses = step.get("uses")
            if uses is not None:
                m = re.fullmatch(r"([^@]+)@([a-f0-9]{40})", str(uses))
                if not m:
                    errors.append(f"step {step.get('name', idx)} uses unpinned action: {uses}")
                else:
                    action, sha_ref = m.groups()
                    uses_seen[action] = uses_seen.get(action, 0) + 1
                    expected_sha = PINNED_ACTIONS.get(action)
                    if expected_sha is None:
                        errors.append(f"unreviewed action in workflow: {action}")
                    elif sha_ref != expected_sha:
                        errors.append(
                            f"action {action} pinned to {sha_ref}, expected {expected_sha}"
                        )
            run = step.get("run")
            if isinstance(run, str):
                if "${{" in run:
                    errors.append(
                        f"step {step.get('name', idx)} interpolates ${{{{ }}}} inside run:; use env"
                    )
                for match in re.findall(r"scripts/ps4/[A-Za-z0-9_./-]*\.(?:sh|py)", run):
                    referenced_scripts.add(match)
                    if not (root / match).is_file():
                        errors.append(f"step references missing script: {match}")
                if "\t" in run:
                    errors.append(f"step {step.get('name', idx)} run block contains a tab")
            if action_is_upload(step):
                upload_with = step.get("with", {})
                if upload_with.get("if-no-files-found") != "error":
                    errors.append("upload-artifact step must set if-no-files-found: error")
                retention = upload_with.get("retention-days")
                if not isinstance(retention, int) or not (1 <= retention <= 90):
                    errors.append("upload-artifact retention-days must be within 1..90")
                artifact_name = str(upload_with.get("name", ""))
                artifact_names.append(artifact_name)
                if "${{ env.PS4_OUT_DIR }}" not in str(upload_with.get("path", "")):
                    errors.append(
                        f"upload-artifact {artifact_name!r} must upload env.PS4_OUT_DIR"
                    )

    for action in PINNED_ACTIONS:
        if action not in uses_seen:
            errors.append(f"workflow does not use expected pinned action: {action}")
    for expected_script in EXPECTED_EXECUTED_SCRIPTS:
        if expected_script not in referenced_scripts:
            errors.append(f"workflow does not invoke expected script: {expected_script}")
    for prefix in EXPECTED_ARTIFACT_PREFIXES:
        if not any(name.startswith(prefix) for name in artifact_names):
            errors.append(f"workflow does not upload expected artifact prefix: {prefix}")

    runtime_script = root / RUNTIME_BUILDER_REL
    if runtime_script.is_file():
        runtime_text = runtime_script.read_text(encoding="utf-8")
        for needle in ("scripts/ps4/build_pkg.py", "make_ps4_icon.py"):
            if needle not in runtime_text:
                errors.append(f"{RUNTIME_BUILDER_REL} does not reference {needle}")

    # Task s09: the cross-compile job must drive the matrix script through the
    # PS4 toolchain file and audit every target's symbols/imports.
    cross_script = root / CROSS_BUILDER_REL
    if cross_script.is_file():
        cross_text = cross_script.read_text(encoding="utf-8")
        for needle in (
            "cmake/toolchains/ps4.cmake",
            "ps4_cross_compile_audit.py",
            "DG_RENDER_PS4_GNM=OFF",
            "DG_VIDEO_PS4_ORBIS=ON",
            "summary.md",
            "SHA256SUMS.txt",
        ):
            if needle not in cross_text:
                errors.append(f"{CROSS_BUILDER_REL} does not reference {needle}")
        for target in (
            "dg_platform",
            "dgpack",
            "dg_text",
            "dg_audio",
            "dg_input",
            "dg_save",
            "dg_video",
            "dg_core",
            "dg_core_state",
            "dg_boot_sequence",
            "dg_story",
            "dg_render",
            "dg_avsync",
            "dg_replay",
            "dg_ui",
            "dg_slice",
            "dg_gameplay_data",
            "dg_gameplay_rules",
            "dg_bar_rules",
            "drunken_goddess",
            "dg_headless_loop",
            "dg_replay_cli",
            "dg_telemetry_demo",
            "dg_vertical_slice",
            "dg_ps4_probe",
        ):
            if f"\n{target}|" not in cross_text:
                errors.append(f"{CROSS_BUILDER_REL} target matrix is missing {target}")
    cross_job = jobs.get("ps4-cross-compile")
    if isinstance(cross_job, dict):
        cross_runs = [
            str(step.get("run", ""))
            for step in (cross_job.get("steps") or [])
            if isinstance(step, dict)
        ]
        if not any("build-ps4-cross-compile.sh" in run for run in cross_runs):
            errors.append("ps4-cross-compile job does not run build-ps4-cross-compile.sh")

    # fix05: every PS4 job that links a video-decoding ELF must fetch the
    # pinned OpenH264 source; the production runtime/full-package builders must
    # configure DG_VIDEO_ENABLE_OPENH264=ON and enforce the ELF closure.
    for job_id in ("ps4-runtime", "ps4-gnm", "ps4-full-package"):
        job = jobs.get(job_id)
        if isinstance(job, dict):
            runs = [
                str(step.get("run", ""))
                for step in (job.get("steps") or [])
                if isinstance(step, dict)
            ]
            if not any("scripts/ps4/ci/fetch-openh264-ci.sh" in run for run in runs):
                errors.append(
                    f"{job_id} job does not fetch the pinned OpenH264 source "
                    "(scripts/ps4/ci/fetch-openh264-ci.sh)"
                )
    # fix05: the production runtime/full-package builders also build the
    # pinned FDK-AAC v2.0.3 Orbis library, configure DG_VIDEO_ENABLE_AAC=ON
    # and fail closed unless the linked ELF defines the real FDK decoder.
    for job_id in ("ps4-runtime", "ps4-full-package"):
        job = jobs.get(job_id)
        if isinstance(job, dict):
            runs = [
                str(step.get("run", ""))
                for step in (job.get("steps") or [])
                if isinstance(step, dict)
            ]
            if not any("scripts/ps4/ci/fetch-aac-ci.sh" in run for run in runs):
                errors.append(
                    f"{job_id} job does not fetch the pinned FDK-AAC source "
                    "(scripts/ps4/ci/fetch-aac-ci.sh)"
                )
    for rel in (RUNTIME_BUILDER_REL, FULL_PACKAGE_BUILDER_REL):
        builder = root / rel
        if builder.is_file():
            builder_text = builder.read_text(encoding="utf-8")
            for needle in (
                "OPENH264_SRC",
                "build_openh264.py",
                "-DDG_VIDEO_ENABLE_OPENH264=ON",
                "ps4-openh264-software-decode",
                "createPs4OpenH264DecodeHook",
                "WelsCreateDecoder",
                "video-closure.txt",
                "AAC_SRC",
                "build_aac.py",
                "-DDG_VIDEO_ENABLE_AAC=ON",
                "--undefined=aacDecoder_Open",
                "--undefined=_ZN2dg5video10AacDecoderC1Ev",
                "aacDecoder_DecodeFrame",
                "AAC: decoder is not compiled in this build",
                "aac-closure.txt",
            ):
                if needle not in builder_text:
                    errors.append(
                        f"{rel} does not enforce the OpenH264/AAC decode closure: "
                        f"missing {needle}"
                    )

    # fix05: a replayed reproduce.sh must still point at the pinned OpenH264
    # and FDK-AAC source trees, otherwise the wrapper fails the decode closure.
    full_builder = root / FULL_PACKAGE_BUILDER_REL
    if full_builder.is_file():
        full_builder_text = full_builder.read_text(encoding="utf-8")
        for needle in ("--openh264-src", "--aac-src"):
            if needle not in full_builder_text:
                errors.append(
                    f"{FULL_PACKAGE_BUILDER_REL} does not propagate decode closure "
                    f"input to write_reproduce.py: missing {needle}"
                )
    repro_writer = root / REPRODUCE_WRITER_REL
    if repro_writer.is_file():
        repro_text = repro_writer.read_text(encoding="utf-8")
        for needle in (
            "--openh264-src",
            "--aac-src",
            "OPENH264_SRC",
            "AAC_SRC",
            "--render-ps4-gnm",
            "PS4_RENDER_PS4_GNM",
            "PS4_ALLOW_GNM_OFF",
            "GLSLANG_ROOT",
            "PS4_PSBC_WORK",
        ):
            if needle not in repro_text:
                errors.append(
                    f"{REPRODUCE_WRITER_REL} does not propagate decode/GNM closure "
                    f"input into reproduce.sh: missing {needle}"
                )

    # fix05: the full-package build must enable the real GNM renderer by
    # default (DG_RENDER_PS4_GNM=ON), run the shared gnm_prepare.sh toolchain
    # step and fail closed on the GNM/runtime ELF closure; the workflow's
    # ps4-full-package job must install pinned glslang + PyYAML/Mako (needed
    # by opengnm-psbc codegen) and pin PS4_RENDER_PS4_GNM=ON.
    for job_id in ("ps4-runtime", "ps4-full-package"):
        job = jobs.get(job_id)
        if isinstance(job, dict):
            runs = [
                str(step.get("run", ""))
                for step in (job.get("steps") or [])
                if isinstance(step, dict)
            ]
            if not any("python3-yaml" in run and "python3-mako" in run for run in runs):
                errors.append(
                    f"{job_id} job does not install python3-yaml/python3-mako "
                    "(required by scripts/ps4/opengnm/build_psbc.py)"
                )
    full_job = jobs.get("ps4-full-package")
    if isinstance(full_job, dict):
        full_steps = [step for step in (full_job.get("steps") or []) if isinstance(step, dict)]
        full_runs = [str(step.get("run", "")) for step in full_steps]
        if not any("scripts/ps4/ci/install-glslang-ci.sh" in run for run in full_runs):
            errors.append(
                "ps4-full-package job does not install pinned glslang "
                "(scripts/ps4/ci/install-glslang-ci.sh)"
            )
        full_build_steps = [
            step for step in full_steps if "build-ps4-full-package.sh" in str(step.get("run", ""))
        ]
        if not full_build_steps:
            errors.append("ps4-full-package job does not run build-ps4-full-package.sh")
        else:
            gnm_env = (full_build_steps[0].get("env") or {}).get("PS4_RENDER_PS4_GNM")
            if str(gnm_env) != "ON":
                errors.append(
                    "ps4-full-package build step must set PS4_RENDER_PS4_GNM: \"ON\" "
                    f"(got {gnm_env!r})"
                )
    gnm_prepare = root / GNM_PREPARE_REL
    if gnm_prepare.is_file():
        gnm_prepare_text = gnm_prepare.read_text(encoding="utf-8")
        for needle in (
            "prepare_gnm_toolchain",
            "GNM_SHADER_SET",
            "GNM_CMAKE_ARGS",
            "build_psbc.py",
            "compile_shaders.py",
            "validate_sb.py",
            "build_opengnm_ps4.py",
            "libopengnm.a",
        ):
            if needle not in gnm_prepare_text:
                errors.append(f"{GNM_PREPARE_REL} is missing expected GNM setup step: {needle}")
    full_builder = root / FULL_PACKAGE_BUILDER_REL
    if full_builder.is_file():
        full_builder_text = full_builder.read_text(encoding="utf-8")
        for needle in (
            "PS4_RENDER_PS4_GNM:-ON",
            "PS4_ALLOW_GNM_OFF",
            "source \"$SCRIPT_DIR/gnm_prepare.sh\"",
            "prepare_gnm_toolchain",
            "GNM_SHADER_SET[@]",
            "GNM_CMAKE_ARGS",
            "-DDG_RENDER_PS4_GNM=$RENDER_GNM",
            "clear.frag.sb",
            "dg_2d.vert.sb",
            "dg_2d.frag.sb",
            "libSceGnmDriver.so",
            "sceGnmSubmitAndFlipCommandBuffers",
            "PS4 GNM renderer required but this build was configured with",
            "unified PS4 presenter active (single VideoOut owner = GNM device)",
            "movie audio path enabled: Mp4Demuxer + AAC-LC -> MovieAudioGrainFeeder -> Ps4AudioOutClock",
            "openWithCallback",
            "mixMovieAudio",
            "gnm-closure.txt",
            "gnm_backend=opengnm",
            "libopengnm",
            "psbc_bytes",
            "shader_manifest_sha256",
            "shader_sb_count",
            "/app0/assets/shaders",
            "--render-ps4-gnm",
            "--glslang-root",
            "--glslang-validator",
            "--psbc-work",
            "--psbc-dist",
        ):
            if needle not in full_builder_text:
                errors.append(
                    f"{FULL_PACKAGE_BUILDER_REL} does not enforce the GNM/runtime "
                    f"closure: missing {needle}"
                )

    # Task s14: full app + asset bundle fake PKG pipeline (fixture default).
    full_job = jobs.get("ps4-full-package")
    if isinstance(full_job, dict):
        full_steps = [step for step in (full_job.get("steps") or []) if isinstance(step, dict)]
        full_runs = [str(step.get("run", "")) for step in full_steps]
        if not any("build-ps4-full-package.sh" in run for run in full_runs):
            errors.append("ps4-full-package job does not run build-ps4-full-package.sh")
        if not any("PS4_PACKAGE_MODE" in (step.get("env") or {}) for step in full_steps):
            errors.append("ps4-full-package job does not expose PS4_PACKAGE_MODE (fixture default)")
    full_builder = root / FULL_PACKAGE_BUILDER_REL
    if full_builder.is_file():
        full_text = full_builder.read_text(encoding="utf-8")
        for needle in (
            "scripts/ps4/package_full.py",
            "make_fixture_bundle.py",
            "build-info.txt",
            "SHA256SUMS.txt",
            "create-fself",
        ):
            if needle not in full_text:
                errors.append(f"{FULL_PACKAGE_BUILDER_REL} does not reference {needle}")
    package_full = root / PACKAGE_FULL_SCRIPT_REL
    if package_full.is_file():
        package_text = package_full.read_text(encoding="utf-8")
        for needle in (
            "pkg_validate",
            "pkg_extract",
            "pkg_listentries",
            "validate_asset_manifest.py",
            "package-report.json",
            "pkg.gp4",
        ):
            if needle not in package_text:
                errors.append(f"{PACKAGE_FULL_SCRIPT_REL} does not reference {needle}")

    print(
        f"validate-workflow: checked {WORKFLOW_REL} "
        f"({step_count} steps, {len(uses_seen)} pinned actions, "
        f"toolchain {version}, {len(errors)} error(s))"
    )
    return errors


def action_is_upload(step: dict) -> bool:
    return str(step.get("uses", "")).startswith("actions/upload-artifact@")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    errors = validate(args.root.resolve())
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("validate-workflow: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
