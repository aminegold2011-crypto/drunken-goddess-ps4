#!/usr/bin/env python3
"""Reproducible bootstrap for the Taming Massage Parlor Unity export (tam01).

Downloads the two public GitHub Actions artifacts (taming-unity-export and
taming-scripts from run 52746669712 of the public reference repo), verifies
their pinned SHA-256 hashes, unwraps the inner export zips, checks out the
pinned public CI scripts, applies the two-line Windows compatibility patch to
prepare_project.py, and assembles <work>/UnityProject exactly like the CI
workflow does (prepare_project.py from the public repo).

No game binaries or raw assets are stored in this repository: everything is
fetched/extracted under --work-dir (default: C:\\taming on Windows).

Examples
--------
  # full network bootstrap (needs PROJECT_TOKEN in env for GitHub artifact API)
  python taming/tam01-verify/bootstrap_a45/bootstrap.py --work-dir C:\\taming

  # offline bootstrap from already downloaded outer artifact zips
  python taming/tam01-verify/bootstrap_a45/bootstrap.py --work-dir C:\\taming \\
      --artifacts-dir C:\\taming\\downloads

  # verify an existing bootstrap without changing anything
  python taming/tam01-verify/bootstrap_a45/bootstrap.py --work-dir C:\\taming --check-only

Exit code 0 only when every pinned hash and post-condition check passes.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

SCHEMA = "taming-bootstrap-report/v1"

# ---------------------------------------------------------------------------
# Pinned public inputs (verified 2026-12-30 on agent-45 from the public repo)
# ---------------------------------------------------------------------------
CI_REPO_SLUG = "aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS"
CI_REPO_URL = "https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS.git"
CI_COMMIT = "c0f9f1e38e36bbff98a52f58dc1d636683dffc9c"
EXPORT_RUN_ID = "52746669712"
EXPORT_ARTIFACT_ID = "18239028385"
SCRIPTS_ARTIFACT_ID = "18239772951"

EXPORT_ARTIFACT_NAME = "taming-unity-export.zip"
SCRIPTS_ARTIFACT_NAME = "taming-scripts.zip"
EXPORT_ARTIFACT_BYTES = 269133563
SCRIPTS_ARTIFACT_BYTES = 1812178
EXPORT_ARTIFACT_SHA256 = "33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13"
SCRIPTS_ARTIFACT_SHA256 = "306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862"

# zips nested inside the outer artifact archives (the workflow's prepare step
# consumes artifacts/taming-unity-export/taming-unity-export.zip)
INNER_EXPORT_NAME = "taming-unity-export.zip"
INNER_SCRIPTS_NAME = "taming-scripts.zip"
INNER_EXPORT_BYTES = 266940036
INNER_SCRIPTS_BYTES = 2137841
INNER_EXPORT_SHA256 = "af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016"
INNER_SCRIPTS_SHA256 = "222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40"

# Pinned LF-normalized hashes of the public CI scripts at CI_COMMIT.
UPSTREAM_PREPARE_SHA256 = "dd3355ba9cb999dbf83bb7657db10b22bfb9b2030b6662b9c2852401cc1fe387"
UPSTREAM_IOSBUILD_SHA256 = "bdd7fc37f16650c5d4b29a6cd66017877676a3382ba64b97afe5a9a4d305bebf"
PATCHED_PREPARE_SHA256 = "5ee4fc5e8ffa9d4612363af8fef3e09ce563a2969378d3d34ddf78f1423cffea"

# Windows compatibility patch for scripts/taming/prepare_project.py:
# 1. selftest() compared os.path.relpath() (backslash-joined on Windows) with a
#    forward-slash literal -> selftest failed on Windows only.
# 2. enable_editor_for_plugins() rewrote the 24 patched .dll.meta files in text
#    mode without newline="\n" -> Windows turned every LF into CRLF, diverging
#    from the macOS/Linux CI checkout (563 -> 591 bytes per meta).
UPSTREAM_PATCHES = (
    (
        "patched.append(os.path.relpath(path, project))",
        'patched.append(os.path.relpath(path, project).replace(os.sep, "/"))',
        "selftest path separator: forward-slash relpath like CI",
    ),
    (
        'open(path, "w", encoding="utf-8").write(new_text)',
        'open(path, "w", encoding="utf-8", newline="\\n").write(new_text)',
        "preserve LF newlines when patching plugin .dll.meta files on Windows",
    ),
)

# Expected post-conditions of prepare_project.py on the pinned export.
EXPECTED_PREPARED = {
    "extracted": 7136,
    "dropped": 3,
    "plugin_metas_patched": 24,
    "scripts": 331,
    "plugin_dlls": 24,
    "scenes": 9,
    "unity_version": "6000.0.85f1",
}
EXPECTED_SCENES = (
    "Assets/Scenes/OpeningTitle.unity",
    "Assets/Scenes/StartMenu.unity",
    "Assets/Scenes/Opening.unity",
    "Assets/Scenes/Lobby.unity",
    "Assets/Scenes/MassageRoom.unity",
    "Assets/Scenes/Reception.unity",
    "Assets/Scenes/DateSkip.unity",
    "Assets/LockerMiniGame/Scenes/LockerMiniGame.unity",
    "Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity",
)
EXPECTED_DROPPED = (
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
)
# 10 .cs files have no .cs.meta in the exported project (they are generated
# by Unity on first import, so the bootstrap does not create them either).
EXPECTED_EXPORTED_MISSING_CS_META = (
    "Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs",
    "Assets/Scripts/Assembly-CSharp/ArinTolerance.cs",
    "Assets/Scripts/Assembly-CSharp/CustomerSlot.cs",
    "Assets/Scripts/Assembly-CSharp/Dialogue.cs",
    "Assets/Scripts/Assembly-CSharp/LoadingType.cs",
    "Assets/Scripts/Assembly-CSharp/LockerData.cs",
    "Assets/Scripts/Assembly-CSharp/LockerType.cs",
    "Assets/Scripts/Assembly-CSharp/MassagePartProgress.cs",
    "Assets/Scripts/Assembly-CSharp/PartNeglect.cs",
    "Assets/Scripts/Assembly-CSharp/PlayerData.cs",
)
EXPECTED_GAME_ASSEMBLY_COUNT = 72
EXPECTED_AUX_PROJECT_FILES = 7136
ASSEMBLY_CSHARP_BYTES = 4066304
ASSEMBLY_CSHARP_SHA256 = "7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf"


class BootstrapError(RuntimeError):
    """Fail-closed error; the report is still written when possible."""


# ---------------------------------------------------------------------------
# Small helpers (unit tested in test_bootstrap.py)
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_file(path: Path, expected_bytes: int | None, expected_sha256: str, label: str) -> dict:
    if not path.is_file():
        raise BootstrapError(f"{label}: missing file {path}")
    size = path.stat().st_size
    if expected_bytes is not None and size != expected_bytes:
        raise BootstrapError(f"{label}: size {size} != expected {expected_bytes} ({path})")
    digest = sha256_file(path)
    if digest != expected_sha256:
        raise BootstrapError(
            f"{label}: sha256 {digest} != expected {expected_sha256} ({path})"
        )
    return {"path": str(path), "bytes": size, "sha256": digest}


def safe_extract(zip_path: Path, dest: Path) -> int:
    """Extract a zip after rejecting absolute / parent-traversal members.

    Returns the number of extracted regular-file entries.
    """
    dest = dest.resolve()
    count = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
                raise BootstrapError(f"unsafe absolute zip member {info.filename!r} in {zip_path}")
            parts = [p for p in name.split("/") if p not in ("", ".")]
            if any(p == ".." for p in parts):
                raise BootstrapError(f"unsafe parent zip member {info.filename!r} in {zip_path}")
            target = (dest / Path(*parts)).resolve() if parts else dest
            if target != dest and dest not in target.parents:
                raise BootstrapError(f"zip member escapes destination: {info.filename!r}")
            if info.is_dir() or not parts:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
            count += 1
    return count


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follow GitHub's 302 to the signed blob URL without leaking the token."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            old_host = urllib.parse.urlsplit(req.full_url).netloc
            new_host = urllib.parse.urlsplit(newurl).netloc
            if old_host != new_host:
                try:
                    new.remove_header("Authorization")
                except Exception:
                    new.headers.pop("Authorization", None)
                new.unredirected_hdrs.pop("Authorization", None)
        return new


def download_artifact(slug: str, artifact_id: str, dest: Path, token: str, timeout: int = 300) -> None:
    """Download a GitHub Actions artifact zip using the API token, streaming."""
    url = f"https://api.github.com/repos/{slug}/actions/artifacts/{artifact_id}/zip"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "dgps4-taming-bootstrap/1",
        },
    )
    opener = urllib.request.build_opener(SafeRedirectHandler)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    try:
        with opener.open(req, timeout=timeout) as resp, open(tmp, "wb") as out:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        tmp.replace(dest)
    except urllib.error.HTTPError as exc:
        body = exc.read(400).decode("utf-8", "replace")
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise BootstrapError(f"GitHub API download failed for artifact {artifact_id}: HTTP {exc.code} {body}") from exc
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise


def normalize_lf(data: bytes) -> bytes:
    """Normalize CRLF/CR checkout artifacts to LF like a Linux/macOS CI clone."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def apply_upstream_patches(text: str) -> str:
    patched = text
    for old, new, _desc in UPSTREAM_PATCHES:
        n = patched.count(old)
        if n != 1:
            raise BootstrapError(
                f"prepare_project.py patch anchor not found exactly once (count={n}): {old!r}"
            )
        patched = patched.replace(old, new)
    return patched


def parse_prepare_output(stdout: str) -> dict:
    prepared = re.search(
        r"Prepared UnityProject: (\d+) scripts, (\d+) plugin DLLs, (\d+) scenes, Unity (\S+)", stdout
    )
    ok = re.search(
        r"prepare_project OK: extracted=(\d+) dropped=(\d+) plugin_metas_patched=(\d+) library_preserved=(\w+)",
        stdout,
    )
    out: dict = {}
    if prepared:
        out.update(
            scripts=int(prepared.group(1)),
            plugin_dlls=int(prepared.group(2)),
            scenes=int(prepared.group(3)),
            unity_version=prepared.group(4),
        )
    if ok:
        out.update(
            extracted=int(ok.group(1)),
            dropped=int(ok.group(2)),
            plugin_metas_patched=int(ok.group(3)),
            library_preserved=ok.group(4).lower() == "true",
        )
    return out


def tree_digest(root: Path, exclude_top: tuple[str, ...] = ("Library",)) -> dict:
    """Deterministic digest over content, size and posix relative path."""
    root = root.resolve()
    entries: list[tuple[str, int, str]] = []
    total_bytes = 0
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir == ".":
            dirnames[:] = [d for d in dirnames if d not in exclude_top]
        dirnames.sort()
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if p.is_symlink():
                continue
            rel = p.relative_to(root).as_posix()
            size = p.stat().st_size
            entries.append((rel, size, sha256_file(p)))
            total_bytes += size
    h = hashlib.sha256()
    for rel, size, digest in entries:
        h.update(f"{rel}\0{size}\0{digest}\n".encode("utf-8"))
    return {"files": len(entries), "bytes": total_bytes, "sha256": h.hexdigest()}


def run(cmd: list[str], cwd: Path | None = None, check: bool = True, timeout: int = 900) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if check and proc.returncode != 0:
        raise BootstrapError(
            f"command failed ({proc.returncode}): {' '.join(cmd)}\nstdout:\n{proc.stdout[-2000:]}\nstderr:\n{proc.stderr[-2000:]}"
        )
    return proc


# ---------------------------------------------------------------------------
# Bootstrap steps
# ---------------------------------------------------------------------------
def ensure_artifact(
    name: str,
    artifact_id: str,
    expected_bytes: int,
    expected_sha: str,
    raw_dir: Path,
    artifacts_dir: Path | None,
    token: str | None,
    force: bool,
    log,
) -> dict:
    target = raw_dir / name
    if (
        not force
        and target.is_file()
        and target.stat().st_size == expected_bytes
        and sha256_file(target) == expected_sha
    ):
        log(f"[artifact] {name}: reusing verified {target}")
        return {"path": str(target), "bytes": expected_bytes, "sha256": expected_sha, "source": "cache"}

    if artifacts_dir is not None:
        candidate = artifacts_dir / name
        if not candidate.is_file():
            raise BootstrapError(f"--artifacts-dir {artifacts_dir} does not contain {name}")
        raw_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(candidate, target)
        source = f"artifacts-dir:{candidate}"
        log(f"[artifact] {name}: copied from {candidate}")
    else:
        if not token:
            raise BootstrapError(
                "PROJECT_TOKEN is not set: pass --artifacts-dir with pre-downloaded "
                f"{EXPORT_ARTIFACT_NAME} and {SCRIPTS_ARTIFACT_NAME}, or export PROJECT_TOKEN"
            )
        log(f"[artifact] {name}: downloading artifact {artifact_id} from {CI_REPO_SLUG} ...")
        download_artifact(CI_REPO_SLUG, artifact_id, target, token)
        source = f"github-actions-artifact:{artifact_id}"

    info = verify_file(target, expected_bytes, expected_sha, f"outer artifact {name}")
    info["source"] = source
    log(f"[artifact] {name}: OK {expected_bytes} bytes sha256={expected_sha}")
    return info


def ensure_ci_repo(ci_dir: Path, ci_repo_url: str, ci_repo_dir: Path | None, log) -> dict:
    if ci_repo_dir is not None:
        if not ci_repo_dir.is_dir():
            raise BootstrapError(f"--ci-repo-dir not found: {ci_repo_dir}")
        commit = None
        proc = run(["git", "-C", str(ci_repo_dir), "rev-parse", "HEAD"], check=False)
        if proc.returncode == 0:
            commit = proc.stdout.strip()
        log(f"[ci-repo] using existing {ci_repo_dir} commit={commit}")
        return {"path": str(ci_repo_dir), "commit": commit, "source": "ci-repo-dir"}

    if not (ci_dir / ".git").is_dir():
        ci_dir.parent.mkdir(parents=True, exist_ok=True)
        log(f"[ci-repo] cloning {ci_repo_url} -> {ci_dir}")
        run(["git", "-c", "core.autocrlf=false", "clone", "--quiet", ci_repo_url, str(ci_dir)], timeout=300)
    head = run(["git", "-C", str(ci_dir), "rev-parse", "HEAD"], check=False).stdout.strip()
    if head != CI_COMMIT:
        log(f"[ci-repo] checking out pinned commit {CI_COMMIT} (was {head or 'unknown'})")
        run(["git", "-C", str(ci_dir), "fetch", "--quiet", "origin", CI_COMMIT], check=False)
        run(["git", "-C", str(ci_dir), "checkout", "--quiet", "--detach", CI_COMMIT])
        head = run(["git", "-C", str(ci_dir), "rev-parse", "HEAD"]).stdout.strip()
    if head != CI_COMMIT:
        raise BootstrapError(f"ci-repo HEAD {head} != pinned {CI_COMMIT}")
    log(f"[ci-repo] OK commit={head}")
    return {"path": str(ci_dir), "commit": head, "source": "clone"}


def prepare_tools(ci_repo: Path, tools_dir: Path, log) -> dict:
    tools_dir.mkdir(parents=True, exist_ok=True)
    src_dir = ci_repo / "scripts" / "taming"
    prepare_raw = normalize_lf((src_dir / "prepare_project.py").read_bytes())
    ios_raw = normalize_lf((src_dir / "iOSBuild.cs").read_bytes())
    if sha256_bytes(prepare_raw) != UPSTREAM_PREPARE_SHA256:
        raise BootstrapError(
            f"upstream prepare_project.py LF sha256 {sha256_bytes(prepare_raw)} != pinned {UPSTREAM_PREPARE_SHA256}"
        )
    if sha256_bytes(ios_raw) != UPSTREAM_IOSBUILD_SHA256:
        raise BootstrapError(
            f"upstream iOSBuild.cs LF sha256 {sha256_bytes(ios_raw)} != pinned {UPSTREAM_IOSBUILD_SHA256}"
        )
    patched_text = apply_upstream_patches(prepare_raw.decode("utf-8"))
    patched_bytes = patched_text.encode("utf-8")
    if sha256_bytes(patched_bytes) != PATCHED_PREPARE_SHA256:
        raise BootstrapError(
            f"patched prepare_project.py sha256 {sha256_bytes(patched_bytes)} != pinned {PATCHED_PREPARE_SHA256}"
        )
    (tools_dir / "prepare_project.py").write_bytes(patched_bytes)
    (tools_dir / "iOSBuild.cs").write_bytes(ios_raw)
    log(f"[tools] prepare_project.py patched sha256={PATCHED_PREPARE_SHA256}")
    log(f"[tools] iOSBuild.cs LF sha256={UPSTREAM_IOSBUILD_SHA256}")
    return {
        "upstream_prepare_sha256": UPSTREAM_PREPARE_SHA256,
        "patched_prepare_sha256": PATCHED_PREPARE_SHA256,
        "iosbuild_sha256": UPSTREAM_IOSBUILD_SHA256,
        "patches": [
            {"old": old, "new": new, "why": why} for old, new, why in UPSTREAM_PATCHES
        ],
    }


def run_prepare(work_dir: Path, inner_export_zip: Path, log) -> dict:
    tools_dir = work_dir / "tools"
    project = work_dir / "UnityProject"
    if project.exists():
        # prepare_project.py itself preserves Library/ across the clean re-extract.
        log("[prepare] UnityProject exists; re-running prepare_project.py (Library preserved if present)")

    selftest = run([sys.executable, str(tools_dir / "prepare_project.py"), "--selftest"])
    if "selftest OK" not in selftest.stdout:
        raise BootstrapError(f"prepare_project.py --selftest did not print selftest OK: {selftest.stdout!r}")
    log("[prepare] selftest OK")

    proc = run([sys.executable, str(tools_dir / "prepare_project.py"), str(inner_export_zip), str(project)])
    stdout = proc.stdout.strip()
    log("[prepare] " + stdout.replace("\n", " | "))
    parsed = parse_prepare_output(stdout)
    for key, expected in EXPECTED_PREPARED.items():
        if parsed.get(key) != expected:
            raise BootstrapError(f"prepare_project output mismatch for {key}: {parsed.get(key)!r} != {expected!r}")
    return {
        "selftest": selftest.stdout.strip(),
        "stdout": stdout,
        "parsed": parsed,
        "library_preserved": parsed.get("library_preserved", False),
    }


def check_postconditions(work_dir: Path) -> tuple[list[dict], dict]:
    project = work_dir / "UnityProject"
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = ""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add("project_dir_exists", project.is_dir(), str(project))
    if not project.is_dir():
        return checks, {}

    pv = project / "ProjectSettings" / "ProjectVersion.txt"
    version = None
    if pv.is_file():
        m = re.search(r"m_EditorVersion:\s*(\S+)", pv.read_text(encoding="utf-8", errors="replace"))
        version = m.group(1) if m else None
    add("unity_version", version == EXPECTED_PREPARED["unity_version"], str(version))

    scripts = sorted((project / "Assets" / "Scripts").rglob("*.cs")) if (project / "Assets" / "Scripts").is_dir() else []
    add("scripts_count", len(scripts) == EXPECTED_PREPARED["scripts"], f"{len(scripts)} .cs under Assets/Scripts")

    plugin_dir = project / "Assets" / "Plugins"
    dlls = sorted(p for p in plugin_dir.iterdir() if p.suffix == ".dll") if plugin_dir.is_dir() else []
    add("plugin_dlls_count", len(dlls) == EXPECTED_PREPARED["plugin_dlls"], f"{len(dlls)} DLLs")

    meta_editor_on = meta_editor_off = meta_crlf = 0
    for dll in dlls:
        meta = dll.with_name(dll.name + ".meta")
        if not meta.is_file():
            continue
        raw = meta.read_bytes()
        meta_crlf += raw.count(b"\r\n")
        text = raw.decode("utf-8", "replace")
        if re.search(r"\n    Editor:\n      enabled: 1\n", text):
            meta_editor_on += 1
        if re.search(r"\n    Editor:\n      enabled: 0\n", text):
            meta_editor_off += 1
    add("plugin_metas_editor_enabled", meta_editor_on == 24 and meta_editor_off == 0, f"enabled=1:{meta_editor_on} enabled=0:{meta_editor_off}")
    add("plugin_metas_lf_only", meta_crlf == 0, f"CRLF count in 24 .dll.meta = {meta_crlf}")

    dropped_absent = [rel for rel in EXPECTED_DROPPED if not (project / rel).exists()]
    add("dropped_files_absent", len(dropped_absent) == len(EXPECTED_DROPPED), f"{len(dropped_absent)}/{len(EXPECTED_DROPPED)} absent")

    scene_cfg = project / "ProjectSettings" / "EditorBuildSettings.asset"
    listed: list[str] = []
    if scene_cfg.is_file():
        listed = re.findall(r"path: (Assets/[^\n]+\.unity)", scene_cfg.read_text(encoding="utf-8", errors="replace"))
    scenes_match = tuple(listed) == EXPECTED_SCENES and all(
        (project / p).is_file() and (project / (p + ".meta")).is_file() for p in EXPECTED_SCENES
    )
    add("scenes_9_with_meta", scenes_match, f"listed={len(listed)}")

    editor_script = project / "Assets" / "Editor" / "iOSBuild.cs"
    editor_sha = sha256_file(editor_script) if editor_script.is_file() else None
    add("iosbuild_installed_lf", editor_sha == UPSTREAM_IOSBUILD_SHA256, f"sha256={editor_sha}")

    missing_cs_meta = sorted(
        p.relative_to(project).as_posix()
        for p in (project / "Assets").rglob("*.cs")
        if not p.with_name(p.name + ".meta").is_file()
    )
    expected_missing = sorted(list(EXPECTED_EXPORTED_MISSING_CS_META) + ["Assets/Editor/iOSBuild.cs"])
    add(
        "missing_cs_meta_exact_11",
        missing_cs_meta == expected_missing,
        f"{len(missing_cs_meta)} missing: {missing_cs_meta}",
    )

    full = work_dir / "full" / "taming"
    aux = full / "AuxiliaryFiles" / "GameAssemblies"
    aux_dlls = sorted(aux.glob("*.dll")) if aux.is_dir() else []
    add("aux_gameassemblies_72", len(aux_dlls) == EXPECTED_GAME_ASSEMBLY_COUNT, f"{len(aux_dlls)} DLLs in AuxiliaryFiles/GameAssemblies")
    ac_dll = aux / "Assembly-CSharp.dll"
    ac_info = None
    if ac_dll.is_file():
        ac_info = {"bytes": ac_dll.stat().st_size, "sha256": sha256_file(ac_dll)}
        ac_ok = ac_info["bytes"] == ASSEMBLY_CSHARP_BYTES and ac_info["sha256"] == ASSEMBLY_CSHARP_SHA256
        add("aux_assembly_csharp_pinned", ac_ok, json.dumps(ac_info))
    else:
        add("aux_assembly_csharp_pinned", False, "missing taming/AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll")

    aux_proj = full / "ExportedProject"
    aux_files = sum(1 for r, _d, fs in os.walk(aux_proj) for _f in fs) if aux_proj.is_dir() else 0
    add("full_exportedproject_7136", aux_files == EXPECTED_AUX_PROJECT_FILES, f"{aux_files} files")

    tree = tree_digest(project) if project.is_dir() else {}
    add("project_tree_hashed", bool(tree.get("files")), json.dumps(tree))
    return checks, {"project_tree": tree, "assembly_csharp": ac_info, "missing_cs_meta": missing_cs_meta}


def read_existing_report(report_path: Path) -> dict | None:
    try:
        if report_path.is_file():
            return json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return None


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Reproducible Taming Unity export bootstrap (tam01)")
    p.add_argument("--work-dir", default=r"C:\taming" if os.name == "nt" else "./taming",
                   help="workspace directory (layout mirrors the CI workflow)")
    p.add_argument("--artifacts-dir", default=None,
                   help="directory containing pre-downloaded outer taming-unity-export.zip and taming-scripts.zip")
    p.add_argument("--ci-repo-dir", default=None, help="existing clone of the public CI repo")
    p.add_argument("--ci-repo-url", default=CI_REPO_URL)
    p.add_argument("--token-env", default="PROJECT_TOKEN", help="env var holding the GitHub token (never printed)")
    p.add_argument("--report", default=None, help="report json path (default: <work>/reports/bootstrap_report.json)")
    p.add_argument("--check-only", action="store_true", help="verify an existing workspace without modifying it")
    p.add_argument("--force", action="store_true", help="re-download artifacts and rebuild UnityProject")
    p.add_argument("--timeout", type=int, default=300)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    work_dir = Path(args.work_dir).resolve()
    artifacts_dir = Path(args.artifacts_dir).resolve() if args.artifacts_dir else None
    ci_repo_dir = Path(args.ci_repo_dir).resolve() if args.ci_repo_dir else None
    report_path = Path(args.report).resolve() if args.report else work_dir / "reports" / "bootstrap_report.json"

    messages: list[str] = []

    def log(msg: str):
        messages.append(msg)
        print(msg, flush=True)

    report: dict = {
        "schema": SCHEMA,
        "work_dir": str(work_dir),
        "check_only": bool(args.check_only),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "expected": {
            "export_artifact_id": EXPORT_ARTIFACT_ID,
            "scripts_artifact_id": SCRIPTS_ARTIFACT_ID,
            "run_id": EXPORT_RUN_ID,
            "ci_repo_slug": CI_REPO_SLUG,
            "ci_commit": CI_COMMIT,
            "hashes": {
                "export_artifact_sha256": EXPORT_ARTIFACT_SHA256,
                "scripts_artifact_sha256": SCRIPTS_ARTIFACT_SHA256,
                "inner_export_sha256": INNER_EXPORT_SHA256,
                "inner_scripts_sha256": INNER_SCRIPTS_SHA256,
                "upstream_prepare_sha256": UPSTREAM_PREPARE_SHA256,
                "patched_prepare_sha256": PATCHED_PREPARE_SHA256,
                "iosbuild_sha256": UPSTREAM_IOSBUILD_SHA256,
            },
        },
        "ok": False,
        "errors": [],
        "steps": {},
    }
    exit_code = 0
    checks: list[dict] = []
    try:
        raw_dir = work_dir / "artifacts" / "raw"
        exp_dir = work_dir / "artifacts" / "taming-unity-export"
        scr_dir = work_dir / "artifacts" / "taming-scripts"
        ci_dir = work_dir / "ci-repo"
        tools_dir = work_dir / "tools"
        full_dir = work_dir / "full"

        if args.check_only:
            exp_info = verify_file(raw_dir / EXPORT_ARTIFACT_NAME, EXPORT_ARTIFACT_BYTES, EXPORT_ARTIFACT_SHA256, "outer export artifact")
            scr_info = verify_file(raw_dir / SCRIPTS_ARTIFACT_NAME, SCRIPTS_ARTIFACT_BYTES, SCRIPTS_ARTIFACT_SHA256, "outer scripts artifact")
            report["steps"]["artifacts"] = {"export": exp_info, "scripts": scr_info}
            inner_exp = exp_dir / INNER_EXPORT_NAME
            inner_scr = exp_dir / INNER_SCRIPTS_NAME
            inner_exp_info = verify_file(inner_exp, INNER_EXPORT_BYTES, INNER_EXPORT_SHA256, "inner export zip")
            inner_scr_info = verify_file(inner_scr, INNER_SCRIPTS_BYTES, INNER_SCRIPTS_SHA256, "inner scripts zip")
            inner_scr2 = verify_file(scr_dir / INNER_SCRIPTS_NAME, INNER_SCRIPTS_BYTES, INNER_SCRIPTS_SHA256, "scripts artifact inner zip")
            report["steps"]["inner_zips"] = {"export": inner_exp_info, "scripts": inner_scr_info, "scripts_artifact": inner_scr2}
            if args.ci_repo_dir:
                ci_dir = ci_repo_dir
            elif not (ci_dir / ".git").is_dir() and report_path.is_file():
                # A bootstrap run may have reused an external --ci-repo-dir; its
                # path is recorded in the existing report.
                old = read_existing_report(report_path) or {}
                recorded = ((old.get("steps") or {}).get("ci_repo") or {}).get("path")
                if recorded:
                    ci_dir = Path(recorded)
            ci_head = run(["git", "-C", str(ci_dir), "rev-parse", "HEAD"]).stdout.strip() if (ci_dir / ".git").is_dir() else None
            report["steps"]["ci_repo"] = {"path": str(ci_dir), "commit": ci_head}
            if ci_head != CI_COMMIT:
                raise BootstrapError(f"ci-repo commit {ci_head} != pinned {CI_COMMIT}")
            prep = tools_dir / "prepare_project.py"
            ios = tools_dir / "iOSBuild.cs"
            prep_sha = sha256_file(prep) if prep.is_file() else None
            ios_sha = sha256_file(ios) if ios.is_file() else None
            report["steps"]["tools"] = {"prepare_sha256": prep_sha, "iosbuild_sha256": ios_sha}
            if prep_sha != PATCHED_PREPARE_SHA256:
                raise BootstrapError(f"patched prepare_project.py sha256 {prep_sha} != pinned {PATCHED_PREPARE_SHA256}")
            if ios_sha != UPSTREAM_IOSBUILD_SHA256:
                raise BootstrapError(f"iOSBuild.cs sha256 {ios_sha} != pinned {UPSTREAM_IOSBUILD_SHA256}")
            ci_info = {"commit": ci_head}
            tools_info = {"patched_prepare_sha256": prep_sha, "iosbuild_sha256": ios_sha}
            log("[check] artifacts + inner zips + ci-repo + tools hashes OK")
        else:
            token = os.environ.get(args.token_env) or None
            exp_info = ensure_artifact(EXPORT_ARTIFACT_NAME, EXPORT_ARTIFACT_ID, EXPORT_ARTIFACT_BYTES, EXPORT_ARTIFACT_SHA256,
                                       raw_dir, artifacts_dir, token, args.force, log)
            scr_info = ensure_artifact(SCRIPTS_ARTIFACT_NAME, SCRIPTS_ARTIFACT_ID, SCRIPTS_ARTIFACT_BYTES, SCRIPTS_ARTIFACT_SHA256,
                                       raw_dir, artifacts_dir, token, args.force, log)
            report["steps"]["artifacts"] = {"export": exp_info, "scripts": scr_info}

            if args.force or not (exp_dir / INNER_EXPORT_NAME).is_file():
                if exp_dir.exists():
                    shutil.rmtree(exp_dir)
                n = safe_extract(raw_dir / EXPORT_ARTIFACT_NAME, exp_dir)
                log(f"[artifact] extracted outer export artifact: {n} files")
            if args.force or not (scr_dir / INNER_SCRIPTS_NAME).is_file():
                if scr_dir.exists():
                    shutil.rmtree(scr_dir)
                n = safe_extract(raw_dir / SCRIPTS_ARTIFACT_NAME, scr_dir)
                log(f"[artifact] extracted outer scripts artifact: {n} files")

            inner_exp_info = verify_file(exp_dir / INNER_EXPORT_NAME, INNER_EXPORT_BYTES, INNER_EXPORT_SHA256, "inner export zip")
            inner_scr_info = verify_file(exp_dir / INNER_SCRIPTS_NAME, INNER_SCRIPTS_BYTES, INNER_SCRIPTS_SHA256, "inner scripts zip")
            inner_scr2 = verify_file(scr_dir / INNER_SCRIPTS_NAME, INNER_SCRIPTS_BYTES, INNER_SCRIPTS_SHA256, "scripts artifact inner zip")
            report["steps"]["inner_zips"] = {"export": inner_exp_info, "scripts": inner_scr_info, "scripts_artifact": inner_scr2}
            log(f"[artifact] inner taming-unity-export.zip OK {INNER_EXPORT_BYTES} bytes sha256={INNER_EXPORT_SHA256}")
            log(f"[artifact] inner taming-scripts.zip OK {INNER_SCRIPTS_BYTES} bytes sha256={INNER_SCRIPTS_SHA256}")

            ci_info = ensure_ci_repo(ci_dir, args.ci_repo_url, ci_repo_dir, log)
            report["steps"]["ci_repo"] = ci_info
            tools_info = prepare_tools(Path(ci_info["path"]), tools_dir, log)
            report["steps"]["tools"] = tools_info

            # Full inner export (ExportedProject + AuxiliaryFiles/GameAssemblies).
            if args.force or not (full_dir / "taming" / "AuxiliaryFiles" / "GameAssemblies").is_dir():
                if full_dir.exists():
                    shutil.rmtree(full_dir)
                n = safe_extract(exp_dir / INNER_EXPORT_NAME, full_dir)
                log(f"[extract] full inner export extracted: {n} files -> {full_dir}")
            else:
                n = sum(1 for _r, _d, fs in os.walk(full_dir / "taming") for _f in fs)
                log(f"[extract] full inner export already present: {n} files")
            scripts_full = work_dir / "scripts-full"
            if args.force or not (scripts_full / "Assets").is_dir():
                if scripts_full.exists():
                    shutil.rmtree(scripts_full)
                n2 = safe_extract(exp_dir / INNER_SCRIPTS_NAME, scripts_full)
                log(f"[extract] inner scripts extracted: {n2} files -> {scripts_full}")

            report["steps"]["prepare"] = run_prepare(work_dir, exp_dir / INNER_EXPORT_NAME, log)

        checks, extras = check_postconditions(work_dir)
        report["checks"] = checks
        report["extras"] = extras
        failed = [c for c in checks if not c["ok"]]
        if failed:
            raise BootstrapError("post-condition checks failed: " + "; ".join(f"{c['name']} ({c['detail']})" for c in failed))
        if args.check_only and report_path.is_file():
            old = read_existing_report(report_path)
            if old and isinstance(old.get("extras"), dict) and old["extras"].get("project_tree"):
                old_tree = old["extras"]["project_tree"]
                new_tree = extras.get("project_tree")
                if old_tree != new_tree:
                    raise BootstrapError(f"project tree drifted: {new_tree} != recorded {old_tree}")
                report["tree_matches_recorded_report"] = True
        report["ok"] = True
        log(f"[done] bootstrap OK: project_tree={json.dumps(extras.get('project_tree'))}")
    except Exception as exc:  # fail closed, keep report
        exit_code = 1
        report["ok"] = False
        report["errors"].append(str(exc))
        if checks:
            report["checks"] = checks
        print(f"BOOTSTRAP ERROR: {exc}", file=sys.stderr, flush=True)

    report["generated_utc"] = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["log"] = messages
    if not args.check_only:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(f"[report] {report_path}", flush=True)
    else:
        print(f"[check-only] ok={report['ok']} tree_matches_recorded_report={report.get('tree_matches_recorded_report', 'n/a')}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
