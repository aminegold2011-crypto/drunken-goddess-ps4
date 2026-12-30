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
GLSLANG_INSTALLER_REL = Path("scripts/ps4/ci/install-glslang-ci.sh")
PKGTOOL_COMPAT_REL = Path("scripts/ps4/ci/install-pkgtool-compat-ci.sh")
ICON_SCRIPT_REL = Path("scripts/ps4/ci/make_ps4_icon.py")
FULL_PACKAGE_BUILDER_REL = Path("scripts/ps4/ci/build-ps4-full-package.sh")
PACKAGE_FULL_SCRIPT_REL = Path("scripts/ps4/package_full.py")
FIXTURE_BUNDLE_SCRIPT_REL = Path("scripts/ps4/ci/make_fixture_bundle.py")
FFMPEG_ORBIS_BUILDER_REL = Path("scripts/ps4/ci/build-ffmpeg-orbis.sh")
VIDEO_DECODE_BUILDER_REL = Path("scripts/ps4/ci/build-ps4-video-decode-smoke.sh")
VIDEO_HOST_TEST_REL = Path("scripts/ps4/ci/test-video-decode-host.sh")
EXPECTED_JOBS = (
    "ps4-samples", "ps4-runtime", "ps4-cross-compile", "ps4-gnm",
    "ps4-full-package", "ps4-video",
)
EXPECTED_EXECUTED_SCRIPTS = (
    "scripts/ps4/ci/install-openorbis-ci.sh",
    "scripts/ps4/ci/build-ps4-samples.sh",
    "scripts/ps4/ci/build-ps4-runtime.sh",
    "scripts/ps4/ci/build-ps4-cross-compile.sh",
    "scripts/ps4/ci/install-glslang-ci.sh",
    "scripts/ps4/ci/build-ps4-gnm.sh",
    "scripts/ps4/ci/install-pkgtool-compat-ci.sh",
    "scripts/ps4/ci/build-ps4-full-package.sh",
    "scripts/ps4/ci/build-ps4-video-decode-smoke.sh",
    "scripts/ps4/ci/test-video-decode-host.sh",
)
EXPECTED_ARTIFACT_PREFIXES = (
    "ps4-samples-", "ps4-runtime-", "ps4-cross-", "ps4-gnm-",
    "ps4-full-package-", "ps4-video-",
)
FFMPEG_VERSION = "6.1.6"
FFMPEG_SHA256 = "d4fcb164028dd3beee5d92c0ac72e46aac6973c75ea12dc14de07bf8f407370a"
FFMPEG_URL = "https://ffmpeg.org/releases/ffmpeg-6.1.6.tar.xz"
GLSLANG_VERSION = "16.7.0"
GLSLANG_SHA256 = "d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c"
GLSLANG_URL = (
    "https://github.com/KhronosGroup/glslang/releases/download/"
    "16.7.0/glslang-16.7.0-linux-x86_64-release.tar.gz"
)
GLSLANG_ROOT = "/opt/pacbrew/ps4/glslang-16.7.0"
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
    # Pinned FFmpeg source used by the PS4 video decode smoke job (task p63).
    ffmpeg_version = str(env.get("FFMPEG_VERSION", ""))
    ffmpeg_sha = str(env.get("FFMPEG_SHA256", ""))
    if ffmpeg_version != FFMPEG_VERSION:
        errors.append(f"FFMPEG_VERSION must be {FFMPEG_VERSION}, got {ffmpeg_version!r}")
    if ffmpeg_sha != FFMPEG_SHA256:
        errors.append(f"FFMPEG_SHA256 must be {FFMPEG_SHA256}, got {ffmpeg_sha!r}")

    for script_rel in (
        BUILDER_REL,
        RUNTIME_BUILDER_REL,
        CROSS_BUILDER_REL,
        CROSS_AUDIT_REL,
        GNM_BUILDER_REL,
        ICON_SCRIPT_REL,
        FULL_PACKAGE_BUILDER_REL,
        PACKAGE_FULL_SCRIPT_REL,
        FIXTURE_BUNDLE_SCRIPT_REL,
        FFMPEG_ORBIS_BUILDER_REL,
        VIDEO_DECODE_BUILDER_REL,
        VIDEO_HOST_TEST_REL,
    ):
        if not (root / script_rel).is_file():
            errors.append(f"missing builder script: {script_rel}")

    ffmpeg_builder = root / FFMPEG_ORBIS_BUILDER_REL
    if ffmpeg_builder.is_file():
        ffmpeg_text = ffmpeg_builder.read_text(encoding="utf-8")
        if f"FFMPEG_VERSION:-{ffmpeg_version}" not in ffmpeg_text:
            errors.append(f"{FFMPEG_ORBIS_BUILDER_REL} default FFMPEG_VERSION does not match workflow")
        if f"FFMPEG_SHA256:-{ffmpeg_sha}" not in ffmpeg_text:
            errors.append(f"{FFMPEG_ORBIS_BUILDER_REL} default FFMPEG_SHA256 does not match workflow")
        if "ffmpeg-${FFMPEG_VERSION}.tar.xz" not in ffmpeg_text:
            errors.append(f"{FFMPEG_ORBIS_BUILDER_REL} does not build the pinned FFmpeg tarball URL")
        for needle in (
            "x86_64-pc-freebsd12-elf",
            "--enable-decoder=h264,aac",
            "--enable-parser=h264,aac",
            "--enable-demuxer=mov",
            "--enable-bsf=h264_mp4toannexb",
            "ff_h264_decoder",
            "ff_mov_demuxer",
            "CONFIG_H264_DECODER 1",
        ):
            if needle not in ffmpeg_text:
                errors.append(f"{FFMPEG_ORBIS_BUILDER_REL} does not reference {needle}")

    video_builder = root / VIDEO_DECODE_BUILDER_REL
    if video_builder.is_file():
        video_text = video_builder.read_text(encoding="utf-8")
        for needle in (
            "scripts/ps4/ci/build-ffmpeg-orbis.sh",
            "cmake/toolchains/ps4.cmake",
            "dg_ps4_video_decode_smoke",
            "create-fself",
            "scripts/ps4/build_pkg.py",
            "make_ps4_icon.py",
            "DGOD00005",
            "DG_VIDEO_SMOKE_PASS",
            "hardware_run=pending",
        ):
            if needle not in video_text:
                errors.append(f"{VIDEO_DECODE_BUILDER_REL} does not reference {needle}")
        if f"FFMPEG_VERSION:-{ffmpeg_version}" not in video_text:
            errors.append(f"{VIDEO_DECODE_BUILDER_REL} default FFMPEG_VERSION does not match workflow")
        if f"FFMPEG_SHA256:-{ffmpeg_sha}" not in video_text:
            errors.append(f"{VIDEO_DECODE_BUILDER_REL} default FFMPEG_SHA256 does not match workflow")

    host_test = root / VIDEO_HOST_TEST_REL
    if host_test.is_file():
        host_text = host_test.read_text(encoding="utf-8")
        if f"FFMPEG_VERSION:-{ffmpeg_version}" not in host_text:
            errors.append(f"{VIDEO_HOST_TEST_REL} default FFMPEG_VERSION does not match workflow")
        if f"FFMPEG_SHA256:-{ffmpeg_sha}" not in host_text:
            errors.append(f"{VIDEO_HOST_TEST_REL} default FFMPEG_SHA256 does not match workflow")
        for needle in (
            "video_smoke_host_test",
            "video_smoke_decode.cpp",
            "PS4_VIDEO_SMOKE_SAMPLES_DIR",
            "DG_VIDEO_HOST_DECODE_PASS",
        ):
            if needle not in host_text:
                errors.append(f"{VIDEO_HOST_TEST_REL} does not reference {needle}")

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
            "video-smoke: RESULT PASS",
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

    # Task p63: PS4 software H.264/AAC decode + VideoOut smoke job.
    video_job = jobs.get("ps4-video")
    if isinstance(video_job, dict):
        video_steps = [step for step in (video_job.get("steps") or []) if isinstance(step, dict)]
        video_runs = [str(step.get("run", "")) for step in video_steps]
        if not any("build-ps4-video-decode-smoke.sh" in run for run in video_runs):
            errors.append("ps4-video job does not run build-ps4-video-decode-smoke.sh")
        if not any("test-video-decode-host.sh" in run for run in video_runs):
            errors.append("ps4-video job does not run test-video-decode-host.sh")
        if not any("nasm" in run and "apt-get install" in run for run in video_runs):
            errors.append("ps4-video job does not install nasm for the FFmpeg x86asm build")
        host_steps = [
            step for step in video_steps
            if "scripts/ps4/ci/test-video-decode-host.sh" in str(step.get("run", ""))
        ]
        if host_steps:
            if not any(
                str((step.get("env") or {}).get("PS4_VIDEO_SMOKE_OUT_DIR", "")).startswith(
                    "${{ env.PS4_OUT_DIR }}"
                )
                for step in host_steps
            ):
                errors.append(
                    "ps4-video host decode step must write logs under env.PS4_OUT_DIR"
                )
        build_steps = [
            step for step in video_steps
            if "scripts/ps4/ci/build-ps4-video-decode-smoke.sh" in str(step.get("run", ""))
        ]
        if build_steps:
            if not any(
                "PS4_VIDEO_SMOKE_SAMPLE" in (step.get("env") or {})
                for step in build_steps
            ):
                errors.append(
                    "ps4-video build step must stage a synthetic sample in CI "
                    "(PS4_VIDEO_SMOKE_SAMPLE; original movies are never committed)"
                )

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
