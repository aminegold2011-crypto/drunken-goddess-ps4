#!/usr/bin/env python3
"""Independent runtime-complete PKG v2.1 verifier (p93 helper, agent-48).

Verifies a split v2.1 release directory (``release-manifest.json``,
``SHA256SUMS.txt``, ``package-report.json``, ``build-info.txt``,
``reproduce.sh`` and the ``.pkg.part-aa/ab`` parts) plus the joined/complete
PKG with OpenOrbis v0.5.4 ``PkgTool.Core`` and a fresh extract:

  integrity (always blocking)
    * SHA256SUMS.txt hashes every release file and the parts;
    * release-manifest.json schema, part list, bytes/sha, split limits;
    * parts (or an explicit ``--pkg``) hash to the manifest package sha/bytes
      and carry the fake-PKG magic ``7f434e54``;
    * package-report.json is full/non-dry-run/ok, its package/app/extract
      sections are self-consistent, ``package.app.elf.sha256`` equals the
      canonical final GNM-ON ELF ``a1b86d9f...`` (never the superseded v2.0,
      rehearsal or rejected ``be81fbd2...`` ELFs) and build-info.txt agrees
      with the report;
    * independent ``pkg_validate`` (>= 28 OK, 0 FAIL), ``pkg_listentries``
      (>= 14 entries incl. PARAM_SFO/ICON0_PNG) and a *fresh* ``pkg_extract``
      into the work dir; every staged inner-PFS file listed in
      package-report.json is re-hashed (size+SHA-256); only
      ``sce_sys/keystone`` may appear as an extra extracted file;
    * the extracted ``eboot.bin`` hash/magic/bytes equal the report's app.eboot
      (fSELF ``4f153d1d`` from create-from-elf);
    * assets/shaders/*.sb are validated by scripts/ps4/opengnm/validate_sb.py
      (PS4 base target) and the generated shader manifest hashes to
      ``8cfd506e...``.

  runtime staging completeness (blocking in ``--staging-mode runtime-complete``,
  reported as non-blocking warnings in ``--staging-mode baseline``)
    * all PS4 entry-required /app0 files exist in staging and extraction:
      analysis fonts/ui/gameplay/video, data ui/audio/localization/config,
      movies manifest + payloads, assets manifest/packs/shaders/prepared;
    * analysis/fonts/font_atlas_manifest.json lists 47 pages and every
      analysis/fonts/atlas/font_atlas_NNN.r8 matches its manifest bytes+sha;
    * data/ui/font_manifest.json parses;
    * analysis/ui/layouts/index.json lists 101 layout packages and every
      referenced widget_output file exists; screens.json/widget_inventory.json
      parse; ui_texture_index.json/p18_flow_bindings.json parse;
    * analysis/gameplay/extracted/text/index.json lists 17 text tables and
      every table file exists;
    * the prepared movies manifest lists 85 movies; each
      /app0/movies/movie_XX.mp4 payload exists with the manifest
      bytes+sha256 and matches the /app0/assets/video/ copy.

The tool is fail-closed and stdlib-only.  It works against a fresh live
download directory as well as a local build's ``release/`` + ``--pkg``.  It
does not claim console/hardware execution; it proves artifact integrity and
that the staged runtime inputs required by ``ps4_entry.cpp`` /
``RuntimeEngine`` are present and consistent.

Exit codes: 0 all blocking checks pass, 2 any blocking check failed.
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
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent48-staged-v21-verification/1"
REPORT_SCHEMA = "dg.ps4-package-report/1"
MANIFEST_SCHEMA = "dg.ps4-release-split/1"

# Canonical final ELF (owner agent-51 decision 2027-01-01T00:27Z):
# source p95 a900566a + p87 (5ad3c14a), 0 host tokens, clean
# /app0/assets/shaders at 0x5459b5, 16 /app0 refs.  Replaces the earlier
# be81fbd2 ELF which carried the Git-Bash host shader path.
FINAL_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
FINAL_ELF_BYTES = 8561560
SUPERSEDED_ELF_SHAS = (
    "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c",  # v2.0 p21
    "abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d",  # rehearsal
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8",  # rejected: host shader dir
)
SHADER_MANIFEST_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
EXPECTED_ATLAS_PAGES = 47
EXPECTED_LAYOUT_PACKAGES = 101
EXPECTED_TEXT_TABLES = 17
EXPECTED_MOVIES = 85
EXPECTED_SHADERS = 7

SHADER_NAMES = (
    "clear.frag.sb",
    "dg_2d.frag.sb",
    "dg_2d.vert.sb",
    "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb",
    "tri_static.frag.sb",
    "tri_static.vert.sb",
)

REQUIRED_RUNTIME_FILES = (
    "analysis/fonts/font_atlas_manifest.json",
    "analysis/ui/runtime/ui_texture_index.json",
    "analysis/ui/runtime/p18_flow_bindings.json",
    "analysis/ui/layouts/index.json",
    "analysis/ui/layouts/screens.json",
    "analysis/ui/widget_inventory.json",
    "analysis/gameplay/story_bundle.json",
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "analysis/video/video_inventory.json",
    "analysis/gameplay/extracted/text/index.json",
    "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json",
    "analysis/gameplay/extracted/text/DA_LocalizeTextData_System.json",
    "analysis/gameplay/extracted/text/DA_LocalizeTextData_Trick.json",
    "analysis/video/prepared_movies_manifest.json",
    "data/ui/font_manifest.json",
    "data/audio/audio_cue_manifest.json",
    "data/localization/localization.json",
    "data/config/input_map.json",
    "movies/prepared_movies_manifest.json",
    "assets/manifest.json",
    "assets/prepared_movies_manifest.json",
    "assets/packs/ui.dgpack",
    "assets/packs/data.dgpack",
    "assets/packs/core.dgpack",
    "assets/video/movie_00.mp4",
    "assets/video/movie_84.mp4",
)
OPTIONAL_RUNTIME_FILES = ("analysis/ui/inputs/p44/ui_nav_rules.json",)
ALLOWED_EXTRACT_EXTRAS = ("sce_sys/keystone",)

PKG_MAGIC = "7f434e54"
FSELF_MAGIC = "4f153d1d"
ELF_MAGIC = "7f454c46"

LISTENTRY_LINE_RE = re.compile(
    r"^\s*0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+\s+[0-9A-Fa-f]{8}\s+\d+", re.MULTILINE
)
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
SHA256SUM_RE = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def sha256_file(path: Path, block: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(block), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_hash(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.match(value))


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def read_json(path: Path) -> tuple[Any, str | None]:
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception as exc:  # noqa: BLE001 - report any parse/read failure
        return None, f"{type(exc).__name__}: {exc}"


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def parse_sha256sums(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    entries: list[tuple[str, str]] = []
    errors: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = SHA256SUM_RE.match(line)
        if not m:
            errors.append(f"line {lineno}: malformed: {raw[:80]!r}")
            continue
        digest, name = m.group(1), m.group(2).strip()
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            errors.append(f"line {lineno}: unsafe file name {name!r}")
            continue
        entries.append((digest, name))
    return entries, errors


class Verifier:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def check(self, cid: str, ok: bool, detail: str, *, blocking: bool = True) -> bool:
        self.checks.append(
            {"id": cid, "ok": bool(ok), "blocking": bool(blocking), "detail": detail}
        )
        return bool(ok)

    def summary(self) -> dict[str, Any]:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c["ok"])
        blocking_failed = [c for c in self.checks if c["blocking"] and not c["ok"]]
        return {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "blocking_failed": len(blocking_failed),
        }


def apply_staging_mode(checks: list[dict[str, Any]], mode: str) -> None:
    """Baseline mode: runtime completeness checks are reported, not blocking."""
    if mode != "baseline":
        return
    for c in checks:
        if c["id"].startswith("runtime.") and not c["id"].startswith("runtime.shaders"):
            c["blocking"] = False


# --------------------------------------------------------------------------- #
# pure audit functions (unit-testable)
# --------------------------------------------------------------------------- #
def audit_extract_tree(
    root: Path,
    staged_files: list[dict[str, Any]],
    allowed_extras: tuple[str, ...] = ALLOWED_EXTRACT_EXTRAS,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Re-hash every staged inner-PFS file under ``root`` (uroot)."""
    checks: list[dict[str, Any]] = []

    def add(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "blocking": True, "detail": detail})

    expected = {
        rec["path"]: rec
        for rec in staged_files
        if rec.get("kind") != "icon" and rec.get("header_entry") is not True
    }
    extracted: dict[str, Path] = {}
    if root.is_dir():
        for p in sorted(root.rglob("*")):
            if p.is_file():
                extracted[p.relative_to(root).as_posix()] = p
    add("extract.uroot", root.is_dir(), str(root))
    missing = sorted(set(expected) - set(extracted))
    extra = sorted(set(extracted) - set(expected))
    add(
        "extract.all_staged_present",
        not missing,
        f"staged={len(expected)} extracted={len(extracted)} missing={missing[:5]}",
    )
    add(
        "extract.extra_files",
        extra == sorted(allowed_extras),
        f"extra={extra} allowed={sorted(allowed_extras)}",
    )
    bad: list[str] = []
    for rel, rec in expected.items():
        p = extracted.get(rel)
        if p is None:
            continue
        if (
            p.stat().st_size != rec.get("bytes")
            or sha256_file(p) != rec.get("sha256")
        ):
            bad.append(rel)
    add(
        "extract.staged_hashes",
        not bad,
        f"checked={len(expected)} mismatched={len(bad)} sample={bad[:5]}",
    )
    info = {
        "staged_nonheader": len(expected),
        "extracted_files": len(extracted),
        "missing": missing,
        "extra": extra,
        "mismatched": bad,
    }
    return checks, info


def _audit_font_atlas(root: Path, blocking: bool, add) -> bool:
    p = root / "analysis/fonts/font_atlas_manifest.json"
    if not p.is_file():
        add("runtime.font_atlas_pages", False, "manifest missing", blocking)
        return False
    data, err = read_json(p)
    if err or not isinstance(data, dict) or not isinstance(data.get("pages"), list):
        add("runtime.font_atlas_pages", False, f"bad manifest: {err or 'pages missing'}", blocking)
        return False
    pages = data["pages"]
    bad: list[str] = []
    total = 0
    for pg in pages:
        if not isinstance(pg, dict):
            bad.append("<non-dict page>")
            continue
        name = pg.get("file")
        if not isinstance(name, str) or "/" in name or "\\" in name:
            bad.append(repr(name))
            continue
        fp = root / "analysis/fonts/atlas" / name
        if (
            not fp.is_file()
            or fp.stat().st_size != pg.get("bytes")
            or sha256_file(fp) != pg.get("sha256")
        ):
            bad.append(name)
        else:
            total += fp.stat().st_size
    ok = (
        len(pages) == EXPECTED_ATLAS_PAGES
        and not bad
        and (data.get("page_count") in (None, len(pages)))
    )
    add(
        "runtime.font_atlas_pages",
        ok,
        f"pages={len(pages)} expected={EXPECTED_ATLAS_PAGES} bad={bad[:5]} atlas_bytes={total}",
        blocking,
    )
    return ok


def _audit_ui_layouts(root: Path, blocking: bool, add) -> bool:
    idx_p = root / "analysis/ui/layouts/index.json"
    if not idx_p.is_file():
        add("runtime.ui_layouts", False, "index.json missing", blocking)
        return False
    idx, err = read_json(idx_p)
    if err or not isinstance(idx, dict) or not isinstance(idx.get("packages"), list):
        add("runtime.ui_layouts", False, f"bad index: {err or 'packages missing'}", blocking)
        return False
    pkgs = idx["packages"]
    missing: list[str] = []
    for pkg in pkgs:
        rel = pkg.get("widget_output") if isinstance(pkg, dict) else None
        if not isinstance(rel, str) or not rel:
            missing.append("<no widget_output>")
            continue
        fp = (root / "analysis/ui/layouts" / rel)
        try:
            fp.resolve().relative_to((root / "analysis/ui/layouts").resolve())
        except ValueError:
            missing.append(f"unsafe:{rel}")
            continue
        if not fp.is_file() or fp.stat().st_size == 0:
            missing.append(rel)
    ok = len(pkgs) == EXPECTED_LAYOUT_PACKAGES and not missing
    add(
        "runtime.ui_layouts",
        ok,
        f"packages={len(pkgs)} expected={EXPECTED_LAYOUT_PACKAGES} missing={missing[:5]}",
        blocking,
    )
    for name in ("screens.json", "widget_inventory.json"):
        p = root / "analysis/ui/layouts" / name if name == "screens.json" else root / "analysis/ui/widget_inventory.json"
        data, err = read_json(p)
        ok2 = err is None and isinstance(data, (dict, list))
        add(f"runtime.ui_{name}", ok2, f"{p.relative_to(root).as_posix()}: {err or type(data).__name__}", blocking)
        if not ok2:
            ok = False
    for rel in ("analysis/ui/runtime/ui_texture_index.json", "analysis/ui/runtime/p18_flow_bindings.json"):
        data, err = read_json(root / rel)
        ok3 = err is None and isinstance(data, dict) and len(data) > 0
        add(f"runtime.{rel.split('/')[-1].replace('.json', '')}", ok3, f"{rel}: {err or 'ok'}", blocking)
        if not ok3:
            ok = False
    return ok


def _audit_text_tables(root: Path, blocking: bool, add) -> bool:
    base = root / "analysis/gameplay/extracted/text"
    idx, err = read_json(base / "index.json") if (base / "index.json").is_file() else (None, "index missing")
    if err or not isinstance(idx, dict) or not isinstance(idx.get("tables"), list):
        add("runtime.text_tables", False, f"bad index: {err or 'tables missing'}", blocking)
        return False
    tables = idx["tables"]
    missing: list[str] = []
    for t in tables:
        rel = t.get("file") if isinstance(t, dict) else None
        if not isinstance(rel, str) or not rel:
            missing.append("<no file>")
            continue
        name = Path(rel).name
        fp = base / name
        if not fp.is_file() or fp.stat().st_size == 0:
            missing.append(name)
    ok = len(tables) == EXPECTED_TEXT_TABLES and not missing
    add(
        "runtime.text_tables",
        ok,
        f"tables={len(tables)} expected={EXPECTED_TEXT_TABLES} missing={missing[:5]}",
        blocking,
    )
    return ok


def _audit_movies(root: Path, blocking: bool, add) -> bool:
    # ps4_entry.cpp resolve_movies_manifest() probes in this exact order:
    #   /app0/movies/, <asset_root>=/app0/assets/, /app0/, /app0/analysis/video/
    manifest_copies = (
        "movies/prepared_movies_manifest.json",
        "assets/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
    )
    present = [rel for rel in manifest_copies if (root / rel).is_file()]
    digests = {rel: sha256_file(root / rel) for rel in present}
    copies_ok = bool(present) and len(set(digests.values())) == 1
    add(
        "runtime.movie_manifest_copies",
        copies_ok,
        f"copies={ {k: v[:12] for k, v in digests.items()} }",
        blocking,
    )
    manifest_p = root / present[0] if present else root / manifest_copies[0]
    if not manifest_p.is_file():
        add("runtime.movies", False, "prepared_movies_manifest.json missing", blocking)
        return False
    man, err = read_json(manifest_p)
    if err or not isinstance(man, dict) or not isinstance(man.get("videos"), list):
        add("runtime.movies", False, f"bad manifest: {err or 'videos missing'}", blocking)
        return False
    videos = man["videos"]
    bad: list[str] = []
    referenced: set[str] = set()
    for v in videos:
        if not isinstance(v, dict):
            bad.append("<non-dict video>")
            continue
        out_rel = v.get("output_relpath")
        out = v.get("output") if isinstance(v.get("output"), dict) else {}
        app0 = v.get("app0_path")
        if not isinstance(out_rel, str) or not out_rel.startswith("movies/"):
            bad.append(f"bad output_relpath {out_rel!r}")
            continue
        name = out_rel.split("/", 1)[1]
        if "/" in name or "\\" in name:
            bad.append(f"unsafe {out_rel!r}")
            continue
        if app0 != "/app0/" + out_rel:
            bad.append(f"{out_rel}: app0_path={app0!r}")
        referenced.add(name)
        mp = root / out_rel
        vp = root / "assets/video" / name
        want_bytes = out.get("bytes")
        want_sha = out.get("sha256")
        if not is_hash(want_sha) or not is_int(want_bytes):
            bad.append(f"{name}: bad manifest output hash")
            continue
        if (
            not mp.is_file()
            or mp.stat().st_size != want_bytes
            or sha256_file(mp) != want_sha
        ):
            bad.append(f"movies/{name}")
            continue
        if (
            not vp.is_file()
            or vp.stat().st_size != want_bytes
            or sha256_file(vp) != want_sha
        ):
            bad.append(f"assets/video/{name}")
    movies_dir = root / "movies"
    actual_names = (
        {p.name for p in movies_dir.glob("*.mp4")} if movies_dir.is_dir() else set()
    )
    unreferenced = sorted(actual_names - referenced)
    ok = (
        len(videos) == EXPECTED_MOVIES
        and not bad
        and not unreferenced
        and len(referenced) == EXPECTED_MOVIES
    )
    add(
        "runtime.movies",
        ok,
        f"videos={len(videos)} expected={EXPECTED_MOVIES} mismatched={len(bad)} bad={bad[:5]} unreferenced={unreferenced[:5]}",
        blocking,
    )
    return ok and copies_ok


def _audit_shaders(
    root: Path,
    work_dir: Path,
    validate_sb_script: Path,
    expect_manifest_sha: str,
    add,
) -> bool:
    sb_dir = root / "assets/shaders"
    present = sorted(p.name for p in sb_dir.glob("*.sb")) if sb_dir.is_dir() else []
    ok_set = sorted(present) == sorted(SHADER_NAMES) and len(present) == EXPECTED_SHADERS
    add("runtime.shaders.present", ok_set, f"present={present}", True)
    if not ok_set:
        return False
    if not validate_sb_script.is_file():
        add("runtime.shaders.validate_sb", False, f"validator missing: {validate_sb_script}", True)
        return False
    work_dir.mkdir(parents=True, exist_ok=True)
    manifest_out = work_dir / "shader-manifest.json"
    if manifest_out.exists():
        manifest_out.unlink()
    cmd = [
        sys.executable,
        str(validate_sb_script),
        "--sb-dir",
        str(sb_dir),
        "--target",
        "base",
        "--manifest",
        str(manifest_out),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        rc = proc.returncode
        out = (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:  # noqa: BLE001
        rc, out = 99, f"{type(exc).__name__}: {exc}"
    valid = rc == 0 and manifest_out.is_file()
    digest = sha256_file(manifest_out) if manifest_out.is_file() else ""
    add(
        "runtime.shaders.validate_sb",
        valid,
        f"rc={rc} manifest_sha256={digest or 'none'} out={out.strip().splitlines()[-1] if out.strip() else ''}"[:500],
        True,
    )
    match = valid and digest == expect_manifest_sha
    add(
        "runtime.shaders.manifest_sha256",
        match,
        f"sha256={digest} expected={expect_manifest_sha}",
        True,
    )
    return ok_set and valid and match


def audit_runtime_staging(
    root: Path,
    staged_paths: dict[str, dict[str, Any]],
    *,
    work_dir: Path,
    validate_sb_script: Path,
    expect_shader_manifest_sha256: str = SHADER_MANIFEST_SHA256,
) -> tuple[list[dict[str, Any]], bool, dict[str, Any]]:
    """Audit PS4 /app0 runtime staging in the extracted uroot tree."""
    checks: list[dict[str, Any]] = []

    def add(cid: str, ok: bool, detail: str, blocking: bool = True) -> None:
        checks.append({"id": cid, "ok": bool(ok), "blocking": blocking, "detail": detail})

    required = list(REQUIRED_RUNTIME_FILES) + [f"assets/shaders/{n}" for n in SHADER_NAMES]
    missing_staged: list[str] = []
    missing_extracted: list[str] = []
    for rel in required:
        rec = staged_paths.get(rel)
        if rec is None or not is_int(rec.get("bytes")) or rec.get("bytes", 0) <= 0:
            missing_staged.append(rel)
        fp = root / rel
        if not fp.is_file() or fp.stat().st_size == 0:
            missing_extracted.append(rel)
    add(
        "runtime.required_files",
        not missing_staged and not missing_extracted,
        f"required={len(required)} missing_staged={missing_staged[:5]} missing_extracted={missing_extracted[:5]}",
    )
    optional_present = [r for r in OPTIONAL_RUNTIME_FILES if (root / r).is_file()]
    add(
        "runtime.optional_nav_rules",
        True,
        f"present={optional_present} (optional: geometric fallback when absent)",
        blocking=False,
    )

    atlas_ok = _audit_font_atlas(root, True, add)
    fm, fm_err = read_json(root / "data/ui/font_manifest.json") if (root / "data/ui/font_manifest.json").is_file() else (None, "missing")
    fm_ok = fm_err is None and isinstance(fm, dict) and bool(fm.get("faces") or fm.get("stacks"))
    add("runtime.font_manifest", fm_ok, f"data/ui/font_manifest.json: {fm_err or 'ok'}", True)
    ui_ok = _audit_ui_layouts(root, True, add)
    text_ok = _audit_text_tables(root, True, add)
    movies_ok = _audit_movies(root, True, add)
    shader_ok = _audit_shaders(root, work_dir, validate_sb_script, expect_shader_manifest_sha256, add)

    runtime_complete = bool(
        not missing_staged
        and not missing_extracted
        and atlas_ok
        and fm_ok
        and ui_ok
        and text_ok
        and movies_ok
        and shader_ok
    )
    info = {
        "required": len(required),
        "missing_staged": missing_staged,
        "missing_extracted": missing_extracted,
        "optional_nav_rules_present": optional_present,
        "font_atlas_ok": atlas_ok,
        "font_manifest_ok": fm_ok,
        "ui_layouts_ok": ui_ok,
        "text_tables_ok": text_ok,
        "movies_ok": movies_ok,
        "shaders_ok": shader_ok,
    }
    return checks, runtime_complete, info


# --------------------------------------------------------------------------- #
# PkgTool helpers
# --------------------------------------------------------------------------- #
def find_pkgtool(toolchain: Path, override: str | None) -> Path | None:
    if override:
        p = Path(override)
        return p if p.is_file() else None
    candidates = [
        toolchain / "bin" / "windows" / "PkgTool.Core.exe",
        toolchain / "bin" / "windows" / "PkgTool.Core",
        toolchain / "bin" / "linux" / "PkgTool.Core",
        toolchain / "bin" / "PkgTool.Core",
        toolchain / "bin" / "macos" / "PkgTool.Core",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def pkgtool_env(toolchain: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["OO_PS4_TOOLCHAIN"] = str(toolchain.resolve())
    env.setdefault("DOTNET_ROLL_FORWARD", "Major")
    env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
    return env


def run_pkgtool(
    pkgtool: Path,
    args: list[str],
    env: dict[str, str],
    log_path: Path,
    timeout: int = 900,
) -> tuple[int, str]:
    cmd = [str(pkgtool), *args]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        rc = proc.returncode
    except Exception as exc:  # noqa: BLE001
        rc = 99
        out = f"{type(exc).__name__}: {exc}"
    log_path.write_text(out, encoding="utf-8", errors="replace")
    return rc, out


# --------------------------------------------------------------------------- #
# main verification
# --------------------------------------------------------------------------- #
def run_verification(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    v = Verifier()
    mode = args.staging_mode
    release_dir = Path(args.release_dir)
    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    toolchain = Path(args.toolchain)

    result: dict[str, Any] = {
        "schema": SCHEMA,
        "inputs": {
            "release_dir": str(release_dir),
            "work_dir": str(work_dir),
            "toolchain": str(toolchain),
            "pkg_arg": args.pkg,
            "staging_mode": mode,
            "expect_elf_sha256": args.expect_elf_sha256,
            "expect_shader_manifest_sha256": args.expect_shader_manifest_sha256,
            "generated_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }

    if not release_dir.is_dir():
        v.check("release.dir", False, f"not a directory: {release_dir}")
        return _finish(result, v, False, mode, {})
    v.check("release.dir", True, str(release_dir))

    # ---- release manifest ----
    manifest, manifest_err = read_json(release_dir / "release-manifest.json")
    manifest_ok = manifest_err is None and isinstance(manifest, dict)
    v.check("release.manifest", manifest_ok, f"release-manifest.json: {manifest_err or 'ok'}")
    manifest = manifest if isinstance(manifest, dict) else {}
    pkg_info = manifest.get("package") if isinstance(manifest.get("package"), dict) else {}
    parts = manifest.get("parts") if isinstance(manifest.get("parts"), list) else []
    files = manifest.get("files") if isinstance(manifest.get("files"), list) else []
    split = manifest.get("split") if isinstance(manifest.get("split"), dict) else {}

    v.check(
        "release.manifest.schema",
        manifest.get("schema") == MANIFEST_SCHEMA,
        f"schema={manifest.get('schema')!r}",
    )
    pkg_name = pkg_info.get("name")
    pkg_bytes = pkg_info.get("bytes")
    pkg_sha = pkg_info.get("sha256")
    manifest_pkg_ok = (
        isinstance(pkg_name, str)
        and pkg_name.endswith(".pkg")
        and "/" not in pkg_name
        and is_int(pkg_bytes)
        and pkg_bytes > 0
        and is_hash(pkg_sha)
        and pkg_info.get("magic") == PKG_MAGIC
    )
    v.check(
        "release.manifest.package",
        manifest_pkg_ok,
        f"name={pkg_name!r} bytes={pkg_bytes!r} sha256={pkg_sha!r} magic={pkg_info.get('magic')!r}",
    )
    part_meta_ok = (
        isinstance(parts, list)
        and len(parts) >= 1
        and is_int(split.get("part_count"))
        and split.get("part_count") == len(parts)
        and all(
            isinstance(p, dict)
            and isinstance(p.get("name"), str)
            and (p.get("name") or "").endswith((".part-aa", ".part-ab"))
            and is_int(p.get("bytes"))
            and is_hash(p.get("sha256"))
            for p in parts
        )
    )
    if part_meta_ok and is_int(pkg_bytes):
        part_meta_ok = sum(int(p["bytes"]) for p in parts) == pkg_bytes
        chunk = split.get("chunk_bytes")
        limit = split.get("part_size_limit_bytes")
        if is_int(chunk) and is_int(limit):
            part_meta_ok = part_meta_ok and chunk <= limit and all(int(p["bytes"]) <= limit for p in parts)
    v.check("release.manifest.parts", part_meta_ok, f"parts={len(parts)} split={split}")

    # ---- SHA256SUMS.txt ----
    sums_path = release_dir / "SHA256SUMS.txt"
    sums_errors: list[str] = []
    sums_entries: list[tuple[str, str]] = []
    sums_actual: dict[str, str] = {}
    if sums_path.is_file():
        sums_entries, sums_errors = parse_sha256sums(sums_path.read_text(encoding="utf-8", errors="replace"))
        for digest, name in sums_entries:
            fp = release_dir / name
            if not fp.is_file():
                sums_errors.append(f"missing file: {name}")
                continue
            actual = sha256_file(fp)
            if actual != digest:
                sums_errors.append(f"sha256 mismatch: {name}")
            sums_actual[name] = actual
    else:
        sums_errors.append("SHA256SUMS.txt missing")
    expected_sum_names = {
        "package-report.json",
        "build-info.txt",
        "reproduce.sh",
        "release-manifest.json",
        *[str(p.get("name")) for p in parts if isinstance(p, dict) and p.get("name")],
    }
    listed_names = {name for _, name in sums_entries}
    uncovered = sorted(expected_sum_names - listed_names)
    v.check(
        "release.sha256sums",
        sums_path.is_file() and bool(sums_entries) and not sums_errors and not uncovered,
        f"entries={len(sums_entries)} errors={sums_errors[:5]} uncovered={uncovered}",
    )

    # ---- parts ----
    parts_actual: list[dict[str, Any]] = []
    parts_errors: list[str] = []
    for p in parts:
        if not isinstance(p, dict):
            continue
        name = p.get("name")
        fp = release_dir / str(name)
        if not fp.is_file():
            parts_errors.append(f"missing {name}")
            continue
        size = fp.stat().st_size
        digest = sha256_file(fp)
        parts_actual.append({"name": name, "bytes": size, "sha256": digest})
        if size != p.get("bytes") or digest != p.get("sha256"):
            parts_errors.append(f"mismatch {name} bytes={size} sha={digest[:12]}")
    v.check(
        "release.parts",
        part_meta_ok and len(parts_actual) == len(parts) and not parts_errors,
        f"parts={[(p['name'], p['bytes']) for p in parts_actual]} errors={parts_errors[:5]}",
    )

    # ---- release metadata files vs manifest.files ----
    file_errors: list[str] = []
    for rec in files:
        if not isinstance(rec, dict):
            file_errors.append("non-dict")
            continue
        name = rec.get("name")
        fp = release_dir / str(name)
        if not fp.is_file() or fp.stat().st_size != rec.get("bytes") or sha256_file(fp) != rec.get("sha256"):
            file_errors.append(str(name))
    if not any(isinstance(r, dict) and r.get("name") == "release-manifest.json" for r in files):
        # manifest lists package-report.json/build-info.txt/reproduce.sh
        pass
    v.check(
        "release.manifest.files",
        bool(files) and not file_errors,
        f"files={[r.get('name') for r in files if isinstance(r, dict)]} errors={file_errors[:5]}",
    )

    # ---- report / build-info ----
    report, report_err = read_json(release_dir / "package-report.json")
    report_ok = report_err is None and isinstance(report, dict)
    v.check("report.json", report_ok, f"package-report.json: {report_err or 'ok'}")
    report = report if isinstance(report, dict) else {}
    v.check(
        "report.schema",
        report.get("schema") == REPORT_SCHEMA and report.get("status") == "ok" and report.get("mode") == "full" and report.get("dry_run") is False,
        f"schema={report.get('schema')!r} status={report.get('status')!r} mode={report.get('mode')!r} dry_run={report.get('dry_run')!r}",
    )
    rep_pkg = report.get("package") if isinstance(report.get("package"), dict) else {}
    pkg_ok = (
        manifest_pkg_ok
        and rep_pkg.get("name") == pkg_name
        and rep_pkg.get("bytes") == pkg_bytes
        and rep_pkg.get("sha256") == pkg_sha
        and rep_pkg.get("magic") == PKG_MAGIC
    )
    v.check(
        "report.package",
        pkg_ok,
        f"report={ {k: rep_pkg.get(k) for k in ('name', 'bytes', 'sha256', 'magic')} } vs manifest={ {k: pkg_info.get(k) for k in ('name', 'bytes', 'sha256', 'magic')} }",
    )
    rep_pv = rep_pkg.get("pkg_validate") if isinstance(rep_pkg.get("pkg_validate"), dict) else {}
    v.check(
        "report.pkg_validate",
        rep_pv.get("exit_code") == 0
        and rep_pv.get("fail_checks") == 0
        and is_int(rep_pv.get("ok_checks"))
        and rep_pv.get("ok_checks", 0) >= 28,
        f"pkg_validate={rep_pv}",
    )
    rep_pl = rep_pkg.get("pkg_listentries") if isinstance(rep_pkg.get("pkg_listentries"), dict) else {}
    v.check(
        "report.pkg_listentries",
        is_int(rep_pl.get("entries"))
        and rep_pl.get("entries", 0) >= 14
        and rep_pl.get("has_param_sfo") is True
        and rep_pl.get("has_icon0_png") is True,
        f"pkg_listentries={rep_pl}",
    )

    app = report.get("app") if isinstance(report.get("app"), dict) else {}
    app_elf = app.get("elf") if isinstance(app.get("elf"), dict) else {}
    app_eboot = app.get("eboot") if isinstance(app.get("eboot"), dict) else {}
    elf_ok = (
        app_elf.get("sha256") == args.expect_elf_sha256
        and app_elf.get("bytes") == args.expect_elf_bytes
        and app_elf.get("magic") == ELF_MAGIC
        and app_elf.get("sha256") not in SUPERSEDED_ELF_SHAS
    )
    v.check(
        "app.elf",
        elf_ok,
        f"sha256={app_elf.get('sha256')} bytes={app_elf.get('bytes')} magic={app_elf.get('magic')} expected={args.expect_elf_sha256}",
    )
    eboot_ok = (
        app_eboot.get("magic") == FSELF_MAGIC
        and is_hash(app_eboot.get("sha256"))
        and is_int(app_eboot.get("bytes"))
        and app_eboot.get("bytes", 0) > 0
        and app.get("fself") == "created-from-elf"
    )
    v.check(
        "app.eboot",
        eboot_ok,
        f"sha256={app_eboot.get('sha256')} bytes={app_eboot.get('bytes')} magic={app_eboot.get('magic')} fself={app.get('fself')!r}",
    )
    if args.elf:
        elf_p = Path(args.elf)
        actual_ok = elf_p.is_file() and elf_p.stat().st_size == args.expect_elf_bytes and sha256_file(elf_p) == args.expect_elf_sha256
        v.check(
            "app.elf.file",
            actual_ok,
            f"file={elf_p} bytes={elf_p.stat().st_size if elf_p.is_file() else None} sha256={sha256_file(elf_p) if elf_p.is_file() else None}",
        )

    extraction = report.get("validation", {}).get("pkg_extract") if isinstance(report.get("validation"), dict) else {}
    extraction = extraction if isinstance(extraction, dict) else {}
    v.check(
        "report.pkg_extract",
        extraction.get("exit_code") == 0
        and is_int(extraction.get("checked_files"))
        and extraction.get("checked_files", 0) > 0
        and extraction.get("matched_files") == extraction.get("checked_files")
        and extraction.get("mismatches") in ([], None),
        f"pkg_extract={ {k: extraction.get(k) for k in ('exit_code', 'checked_files', 'matched_files', 'mismatches')} }",
    )

    # ---- build-info.txt consistency ----
    bi_path = release_dir / "build-info.txt"
    bi: dict[str, str] = {}
    bi_err: str | None = None
    if bi_path.is_file():
        bi = parse_kv(bi_path.read_text(encoding="utf-8", errors="replace"))
    else:
        bi_err = "build-info.txt missing"
    bi_required = (
        "elf_sha256",
        "eboot_sha256",
        "pkg_sha256",
        "pkg_bytes",
        "report_status",
        "package_mode",
        "package_dry_run",
        "pkg_validate_ok_checks",
        "pkg_validate_fail_checks",
        "pkg_extract_checked_files",
        "pkg_extract_matched_files",
    )
    bi_missing = [k for k in bi_required if k not in bi]
    bi_errors: list[str] = []
    if not bi_missing:
        want = {
            "elf_sha256": app_elf.get("sha256"),
            "eboot_sha256": app_eboot.get("sha256"),
            "pkg_sha256": pkg_sha,
            "pkg_bytes": pkg_bytes,
            "report_status": report.get("status"),
            "package_mode": report.get("mode"),
            "pkg_validate_ok_checks": rep_pv.get("ok_checks"),
            "pkg_validate_fail_checks": rep_pv.get("fail_checks"),
            "pkg_extract_checked_files": extraction.get("checked_files"),
            "pkg_extract_matched_files": extraction.get("matched_files"),
            "pkg_magic": rep_pkg.get("magic"),
            "pkg_listentries_entries": rep_pl.get("entries"),
            "extra_asset_file_count": report.get("extra_asset_file_count"),
        }
        for key, report_value in want.items():
            if key in bi and report_value is not None and str(report_value) != bi[key]:
                bi_errors.append(f"{key}: build-info={bi[key]!r} report={report_value!r}")
        if "elf_bytes" in bi and str(app_elf.get("bytes")) != bi["elf_bytes"]:
            bi_errors.append(f"elf_bytes: build-info={bi['elf_bytes']!r} report={app_elf.get('bytes')!r}")
        if "eboot_bytes" in bi and str(app_eboot.get("bytes")) != bi["eboot_bytes"]:
            bi_errors.append(f"eboot_bytes: build-info={bi['eboot_bytes']!r} report={app_eboot.get('bytes')!r}")
        if "app_eboot_sha256" in bi and bi["app_eboot_sha256"] != bi.get("eboot_sha256"):
            bi_errors.append("app_eboot_sha256 != eboot_sha256")
        if "package_dry_run" in bi and bi["package_dry_run"] not in ("0", "false", "False"):
            bi_errors.append(f"package_dry_run={bi['package_dry_run']!r}")
        if "render_ps4_gnm" in bi and bi["render_ps4_gnm"] != "ON":
            bi_errors.append(f"render_ps4_gnm={bi['render_ps4_gnm']!r}")
    v.check(
        "build_info",
        bi_path.is_file() and not bi_missing and not bi_errors,
        f"missing={bi_missing} errors={bi_errors[:6]}",
    )

    # ---- staging accounting ----
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    staged_files = staging.get("files") if isinstance(staging.get("files"), list) else []
    staged_ok = all(
        isinstance(r, dict) and isinstance(r.get("path"), str) and isinstance(r.get("sha256"), str) for r in staged_files
    )
    paths = [r["path"] for r in staged_files] if staged_ok else []
    dup_paths = sorted({p for p in paths if paths.count(p) > 1})
    unsafe = [p for p in paths if p.startswith("/") or "\\" in p or ".." in p.split("/")]
    v.check(
        "staging.paths",
        staged_ok and bool(staged_files) and not dup_paths and not unsafe,
        f"files={len(staged_files)} duplicate={dup_paths[:3]} unsafe={unsafe[:3]}",
    )
    staged_paths = {r["path"]: r for r in staged_files if isinstance(r, dict) and isinstance(r.get("path"), str)}
    extras = [r for r in staged_files if isinstance(r, dict) and r.get("kind") in ("extra", "shader")]
    extras_paths = sorted(r["path"] for r in extras)
    extras_bytes = sum(int(r.get("bytes", 0)) for r in extras)
    rep_extra_count = report.get("extra_asset_file_count")
    rep_extra_bytes = report.get("extra_asset_total_bytes")
    acct_ok = (
        rep_extra_count == len(extras)
        and rep_extra_bytes == extras_bytes
        and staging.get("extra_asset_file_count") == len(extras)
        and staging.get("extra_asset_total_bytes") == extras_bytes
    )
    v.check(
        "staging.extras_accounting",
        acct_ok,
        f"extras={len(extras)} bytes={extras_bytes} report={rep_extra_count}/{rep_extra_bytes} staging={staging.get('extra_asset_file_count')}/{staging.get('extra_asset_total_bytes')}",
    )
    if mode == "baseline":
        expected_baseline = sorted([f"assets/shaders/{n}" for n in SHADER_NAMES] + ["assets/prepared_movies_manifest.json"])
        v.check(
            "staging.baseline_extras",
            extras_paths == expected_baseline,
            f"extras={len(extras_paths)} expected={len(expected_baseline)} missing={sorted(set(expected_baseline) - set(extras_paths))} unexpected={sorted(set(extras_paths) - set(expected_baseline))[:5]}",
        )

    # ---- joined/complete PKG ----
    pkg_path: Path | None = None
    if args.pkg:
        pkg_path = Path(args.pkg)
        if not pkg_path.is_file():
            v.check("package.present", False, f"--pkg not found: {pkg_path}")
            pkg_path = None
        else:
            v.check("package.present", True, str(pkg_path))
    else:
        if part_meta_ok and parts_actual:
            joined = work_dir / "joined" / str(pkg_name)
            joined.parent.mkdir(parents=True, exist_ok=True)
            if joined.exists():
                joined.unlink()
            try:
                with joined.open("wb") as out_fh:
                    for p in parts:
                        src = release_dir / str(p["name"])
                        with src.open("rb") as in_fh:
                            shutil.copyfileobj(in_fh, out_fh, length=8 * 1024 * 1024)
                pkg_path = joined
                v.check("package.joined", True, f"joined {len(parts)} parts -> {joined}")
            except Exception as exc:  # noqa: BLE001
                v.check("package.joined", False, f"join failed: {type(exc).__name__}: {exc}")
        else:
            v.check("package.present", False, "cannot join: manifest parts invalid")
    if pkg_path is not None:
        size = pkg_path.stat().st_size
        digest = sha256_file(pkg_path)
        with pkg_path.open("rb") as fh:
            magic = fh.read(4).hex()
        v.check(
            "package.identity",
            size == pkg_bytes and digest == pkg_sha and magic == PKG_MAGIC,
            f"bytes={size} (want {pkg_bytes}) sha256={digest} (want {pkg_sha}) magic={magic}",
        )
    else:
        v.check("package.identity", False, "no PKG available")

    # ---- PkgTool independent validation + fresh extract ----
    extract_root: Path | None = None
    extract_info: dict[str, Any] = {}
    pkgtool = find_pkgtool(toolchain, args.pkgtool)
    if pkgtool is None:
        v.check("pkgtool.present", False, f"PkgTool.Core not found under {toolchain}")
    else:
        v.check("pkgtool.present", True, str(pkgtool))
    if pkgtool is not None and pkg_path is not None:
        env = pkgtool_env(toolchain)

        rc, out = run_pkgtool(pkgtool, ["pkg_validate", str(pkg_path)], env, work_dir / "a48_pkg_validate.log")
        ok_count = len(re.findall(r"\[OK\]", out))
        fail_count = len(re.findall(r"\[FAIL\]", out))
        ok_types = {}
        for m in re.finditer(r"\[OK\]\s*\(([^)]+)\)", out):
            ok_types[m.group(1)] = ok_types.get(m.group(1), 0) + 1
        v.check(
            "pkgtool.validate",
            rc == 0 and fail_count == 0 and ok_count >= 28,
            f"rc={rc} ok={ok_count} fail={fail_count} types={ok_types}",
        )
        expected_types = {"Limit": 1, "Hash": 25, "Signature": 2}
        v.check(
            "pkgtool.validate.types",
            rc == 0 and ok_types == expected_types,
            f"types={ok_types} expected={expected_types}",
        )

        rc, out = run_pkgtool(pkgtool, ["pkg_listentries", str(pkg_path)], env, work_dir / "a48_pkg_listentries.log")
        entries = LISTENTRY_LINE_RE.findall(out)
        has_sfo = "PARAM_SFO" in out
        has_icon = "ICON0_PNG" in out
        v.check(
            "pkgtool.listentries",
            rc == 0 and len(entries) >= 14 and has_sfo and has_icon,
            f"rc={rc} entries={len(entries)} has_param_sfo={has_sfo} has_icon0_png={has_icon}",
        )

        extract_dir = work_dir / "extract_a48"
        if extract_dir.exists():
            shutil.rmtree(extract_dir, ignore_errors=True)
        rc, out = run_pkgtool(
            pkgtool,
            ["pkg_extract", "--verbose", str(pkg_path), str(extract_dir)],
            env,
            work_dir / "a48_pkg_extract.log",
            timeout=1800,
        )
        candidate_root = extract_dir / "uroot"
        if not candidate_root.is_dir() and (extract_dir / "eboot.bin").is_file():
            candidate_root = extract_dir
        v.check(
            "pkgtool.extract",
            rc == 0 and candidate_root.is_dir(),
            f"rc={rc} root={candidate_root} exists={candidate_root.is_dir()}",
        )
        if rc == 0 and candidate_root.is_dir():
            extract_root = candidate_root
            ex_checks, extract_info = audit_extract_tree(candidate_root, staged_files)
            for c in ex_checks:
                v.check(c["id"], c["ok"], c["detail"])
            eboot_file = candidate_root / "eboot.bin"
            eboot_file_ok = (
                eboot_file.is_file()
                and eboot_file.stat().st_size == app_eboot.get("bytes")
                and sha256_file(eboot_file) == app_eboot.get("sha256")
                and eboot_file.read_bytes()[:4].hex() == FSELF_MAGIC
            )
            v.check(
                "app.eboot.extracted",
                eboot_file_ok,
                f"extracted eboot.bin bytes={eboot_file.stat().st_size if eboot_file.is_file() else None} sha256={sha256_file(eboot_file) if eboot_file.is_file() else None} expected={app_eboot.get('sha256')}",
            )
            v.check(
                "report.pkg_extract.count_matches_extract",
                extraction.get("checked_files") == len(staged_files) - sum(
                    1 for r in staged_files if r.get("kind") == "icon" or r.get("header_entry") is True
                ),
                f"report checked={extraction.get('checked_files')} non-header staged={extract_info.get('staged_nonheader')}",
            )

    # ---- runtime staging audit (extracted tree) ----
    runtime_complete = False
    runtime_info: dict[str, Any] = {}
    if extract_root is not None:
        validate_sb = Path(args.validate_sb_script)
        if args.validate_sb_script is None:
            validate_sb = Path(__file__).resolve().parents[4] / "scripts" / "ps4" / "opengnm" / "validate_sb.py"
        rt_checks, runtime_complete, runtime_info = audit_runtime_staging(
            extract_root,
            staged_paths,
            work_dir=work_dir,
            validate_sb_script=validate_sb,
            expect_shader_manifest_sha256=args.expect_shader_manifest_sha256,
        )
        for c in rt_checks:
            v.check(c["id"], c["ok"], c["detail"], blocking=c["blocking"])
        # runtime completeness requires the PKG itself to be valid & final-ELF anchored
        runtime_complete = bool(runtime_complete and elf_ok and pkg_ok)
    else:
        v.check("runtime.audit", False, "extract tree unavailable; runtime staging not audited")
        runtime_info = {"error": "extract tree unavailable"}

    apply_staging_mode(v.checks, mode)
    if extract_root is not None and not args.keep_extract:
        shutil.rmtree(work_dir / "extract_a48", ignore_errors=True)
    return _finish(result, v, runtime_complete, mode, runtime_info)


def _finish(
    result: dict[str, Any],
    v: Verifier,
    runtime_complete: bool,
    mode: str,
    runtime_info: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    summary = v.summary()
    result.update(
        {
            "checks": v.checks,
            "summary": summary,
            "runtime_complete": bool(runtime_complete),
            "runtime_staging": runtime_info,
            "staging_mode": mode,
            "verdict": "PASS" if summary["blocking_failed"] == 0 else "FAIL",
            "note": "Artifact/runtime-staging verification only; PS4 console/hardware boot remains PENDING.",
        }
    )
    code = 0 if summary["blocking_failed"] == 0 else 2
    return result, code


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Independent runtime-complete PKG v2.1 verifier (p93 agent-48).",
    )
    ap.add_argument("--release-dir", required=True, help="split release dir (manifest, SHA256SUMS, parts, report, build-info, reproduce.sh)")
    ap.add_argument("--work-dir", required=True, help="scratch dir for logs, fresh extract, optional joined PKG")
    ap.add_argument("--toolchain", required=True, help="OpenOrbis PS4Toolchain root (v0.5.4)")
    ap.add_argument("--pkgtool", default=None, help="override PkgTool.Core path")
    ap.add_argument("--pkg", default=None, help="joined PKG to verify instead of joining the parts")
    ap.add_argument("--elf", default=None, help="optional ELF file to hash against the expected final ELF")
    ap.add_argument("--staging-mode", choices=("runtime-complete", "baseline"), default="runtime-complete")
    ap.add_argument("--expect-elf-sha256", default=FINAL_ELF_SHA256)
    ap.add_argument("--expect-elf-bytes", type=int, default=FINAL_ELF_BYTES)
    ap.add_argument("--expect-shader-manifest-sha256", default=SHADER_MANIFEST_SHA256)
    ap.add_argument("--validate-sb-script", default=None, help="override scripts/ps4/opengnm/validate_sb.py")
    ap.add_argument("--keep-extract", action="store_true", help="keep the fresh pkg_extract tree")
    ap.add_argument("--json-out", default=None, help="write result JSON to this path")
    ap.add_argument("--json", action="store_true", help="print result JSON instead of check lines")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result, code = run_verification(args)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for c in result["checks"]:
            tag = "PASS" if c["ok"] else ("FAIL" if c["blocking"] else "WARN")
            print(f"[{tag}] {c['id']} :: {c['detail']}")
        print(
            f"SUMMARY total={result['summary']['total']} passed={result['summary']['passed']} "
            f"failed={result['summary']['failed']} blocking_failed={result['summary']['blocking_failed']} "
            f"runtime_complete={result['runtime_complete']} mode={result['staging_mode']} verdict={result['verdict']}"
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
