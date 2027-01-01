#!/usr/bin/env python3
"""Generate the ``reproduce.sh`` provenance/replay script for a full PKG build.

The script is written into ``$PS4_OUT_DIR/reproduce.sh`` by the wrapper
``scripts/ps4/ci/build-ps4-full-package.sh`` and, when split-release output is
enabled, shipped inside ``release/`` and covered by ``SHA256SUMS.txt``.

It records:
* the packaging mode (fixture or full), dry-run flag, package metadata,
  toolchain path/version/archive SHA-256, python interpreter, repo commit;
* optional reference metadata dir, GNM renderer setting
  (``PS4_RENDER_PS4_GNM``, default ON; diagnostic ``--allow-gnm-off``),
  glslang/PSBC inputs (``GLSLANG_ROOT``/``GLSLANG_VALIDATOR``,
  ``PS4_PSBC_WORK``/``PS4_PSBC_DIST``), optional user-supplied GNM shader dir,
  prepared-movies manifest, pinned OpenH264 / FDK-AAC source roots (required
  by the fix05 decode closure when the wrapper builds the ELF) and any
  ``--extra-file HOST STAGE_REL`` mappings;
* split-release settings (enabled + chunk size);
* observed output provenance from ``package-report.json`` (status, bundle
  build_id/manifest sha256, counts/totals, PKG bytes/sha256).

Fixture replay is directly runnable; full replay requires the caller to point
``PS4_BUNDLE_DIR`` at the validated bundle-v2 payload directory and
``PS4_REFERENCE_DIR`` at the committed reference metadata (e.g.
``analysis/bundle_v2``).  ``create-gp4``/PkgTool embed timestamps
(``volume_ts``, ``PUBTOOLINFO c_date``), so reruns do NOT produce a
byte-identical PKG; the deterministic expectations are the report/bundle
metadata hashes, counts/totals, pkg_validate 28/28 checks and extract
verification (all checked by the wrapper itself).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

DEFAULT_CHUNK_BYTES = 1900 * 1024 * 1024


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sh(value: object) -> str:
    """Shell-single-quote a value."""
    text = "" if value is None else str(value)
    return "'" + text.replace("'", "'\\''") + "'"


def dq_inner(value: object) -> str:
    """Escape text for use inside a bash double-quoted string or ${VAR:-...}."""
    text = "" if value is None else str(value)
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("`", "\\`")
    )


def sh_default(var: str, default: object) -> str:
    """Emit ``export VAR="${VAR:-<default>}"`` (default safely double-quote escaped)."""
    return f'export {var}="${{{var}:-{dq_inner(default)}}}"'


def sh_bash_dynamic(var: str, default_expr: str) -> str:
    """Emit ``export VAR="${VAR:-<shell expression>}"`` (e.g. ``$PWD/artifacts``)."""
    return f'export {var}="${{{var}:-{default_expr}}}"'


def ansi_c_quote(text: str) -> str:
    """Quote text for bash $'...' (escapes backslash, single quote, tab, newline)."""
    escaped = (
        text.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("\t", "\\t")
        .replace("\n", "\\n")
    )
    return "$'" + escaped + "'"


def load_observed(report_path: Path | None) -> dict:
    observed: dict = {}
    if report_path is None or not report_path.is_file():
        return observed
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return observed
    if not isinstance(report, dict):
        return observed
    observed["report_generated_utc"] = report.get("generated_utc")
    observed["report_status"] = report.get("status")
    observed["report_dry_run"] = report.get("dry_run")
    bundle = report.get("bundle") if isinstance(report.get("bundle"), dict) else {}
    manifest = bundle.get("manifest") if isinstance(bundle.get("manifest"), dict) else {}
    counts = bundle.get("counts") if isinstance(bundle.get("counts"), dict) else {}
    totals = bundle.get("totals") if isinstance(bundle.get("totals"), dict) else {}
    observed["bundle_build_id"] = manifest.get("build_id")
    observed["bundle_manifest_sha256"] = manifest.get("sha256")
    observed["bundle_packs"] = counts.get("packs")
    observed["bundle_entries"] = counts.get("entries")
    observed["bundle_loose_entries"] = counts.get("loose_entries")
    observed["bundle_total_bytes"] = totals.get("total_bytes")
    reference = bundle.get("reference") if isinstance(bundle.get("reference"), dict) else {}
    observed["bundle_reference_verified"] = reference.get("reference_verified")
    observed["bundle_reference_kind"] = reference.get("reference_kind")
    observed["bundle_reference_label"] = reference.get("reference_label")
    package = report.get("package") if isinstance(report.get("package"), dict) else {}
    observed["pkg_name"] = package.get("name")
    observed["pkg_bytes"] = package.get("bytes")
    observed["pkg_sha256"] = package.get("sha256")
    app = report.get("app") if isinstance(report.get("app"), dict) else {}
    eboot = app.get("eboot") if isinstance(app.get("eboot"), dict) else {}
    observed["eboot_sha256"] = eboot.get("sha256")
    observed["app_fself"] = app.get("fself")
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    observed["extra_asset_file_count"] = staging.get("extra_asset_file_count")
    observed["extra_asset_total_bytes"] = staging.get("extra_asset_total_bytes")
    return observed


def render_script(args: argparse.Namespace, observed: dict, generated_utc: str) -> str:
    mode = args.mode
    dry_run = bool(args.dry_run)
    extra_files = list(args.extra_file or [])
    if getattr(args, "extra_file_list", None):
        for raw in Path(args.extra_file_list).read_text(encoding="utf-8").splitlines():
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            parts = raw.split("\t")
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise SystemExit(f"--extra-file-list bad line: {raw!r}")
            extra_files.append((parts[0], parts[1]))
    lines: list[str] = []
    add = lines.append

    add("#!/usr/bin/env bash")
    add("# Generated by scripts/ps4/ci/write_reproduce.py -- do not hand-edit;")
    add("# regenerate with scripts/ps4/ci/build-ps4-full-package.sh.")
    add("#")
    add("# Replays the full PS4 fake-PKG build that produced this artifact dir.")
    add("# Timestamps embedded by create-gp4/PkgTool make PKG bytes/hashes differ")
    add("# across runs; deterministic expectations are recorded below.")
    add("set -euo pipefail")
    add("")
    add(f"# generated_utc={generated_utc}")
    add(f"# repo_root_at_build={sh(args.repo_root)}")
    add(f"# repo_commit_at_build={sh(args.repo_commit)}")
    add(f"# mode={mode} dry_run={1 if dry_run else 0}")
    add(f"# split_release={1 if args.split_release else 0} split_chunk_bytes={args.split_chunk_bytes}")
    if args.bundle_dir:
        add(f"# bundle_dir_at_build={sh(args.bundle_dir)}")
    if args.reference_dir:
        add(f"# reference_dir_at_build={sh(args.reference_dir)}")
    render_gnm = getattr(args, "render_ps4_gnm", "") or ""
    allow_gnm_off = bool(getattr(args, "allow_gnm_off", False))
    if render_gnm:
        add(f"# render_ps4_gnm_at_build={sh(render_gnm)}")
    if allow_gnm_off:
        add("# allow_gnm_off_at_build=1")
    if getattr(args, "glslang_root", ""):
        add(f"# glslang_root_at_build={sh(args.glslang_root)}")
    if getattr(args, "glslang_validator", ""):
        add(f"# glslang_validator_at_build={sh(args.glslang_validator)}")
    if getattr(args, "psbc_work", ""):
        add(f"# psbc_work_at_build={sh(args.psbc_work)}")
    if getattr(args, "psbc_dist", ""):
        add(f"# psbc_dist_at_build={sh(args.psbc_dist)}")
    if args.shader_dir:
        add(f"# shader_dir_at_build={sh(args.shader_dir)}")
    if args.prepared_movies_manifest:
        add(f"# prepared_movies_manifest_at_build={sh(args.prepared_movies_manifest)}")
    if args.openh264_src:
        add(f"# openh264_src_at_build={sh(args.openh264_src)}")
    if args.aac_src:
        add(f"# aac_src_at_build={sh(args.aac_src)}")
    for host, stage in extra_files:
        add(f"# extra_file_at_build={sh(host)} -> {sh(stage)}")
    add("#")
    add("# Observed build provenance (informational, not byte-identity assertions):")
    for key in (
        "report_generated_utc",
        "report_status",
        "report_dry_run",
        "bundle_build_id",
        "bundle_manifest_sha256",
        "bundle_packs",
        "bundle_entries",
        "bundle_loose_entries",
        "bundle_total_bytes",
        "bundle_reference_verified",
        "bundle_reference_kind",
        "bundle_reference_label",
        "app_fself",
        "eboot_sha256",
        "pkg_name",
        "pkg_bytes",
        "pkg_sha256",
        "extra_asset_file_count",
        "extra_asset_total_bytes",
    ):
        value = observed.get(key)
        if value is not None:
            add(f"# observed.{key}={value}")
    add(
        "# Deterministic checks on replay: package-report status=ok (or dry-run-ok), "
        "bundle_manifest_sha256 / build_id / counts / totals identical, "
        "pkg_validate 28/28 [OK] 0 [FAIL], pkg_extract all staged files matched, "
        "and (when enabled) release_split.py verify OK."
    )
    add("")
    add('REPO_ROOT="${DG_REPO_ROOT:-' + dq_inner(args.repo_root) + '}"')
    add('if [[ ! -f "$REPO_ROOT/scripts/ps4/ci/build-ps4-full-package.sh" ]]; then')
    add('    echo "reproduce.sh: build script not found under DG_REPO_ROOT=$REPO_ROOT" >&2')
    add("    exit 1")
    add("fi")
    add('PYTHON_BIN="${PYTHON:-' + dq_inner(args.python) + '}"')
    add("")
    add(f"export PS4_PACKAGE_MODE={sh(mode)}")
    add(f"export PS4_PACKAGE_DRY_RUN={sh('1' if dry_run else '0')}")
    add(f"export PS4_CONTENT_ID={sh(args.content_id)}")
    add(f"export PS4_TITLE_ID={sh(args.title_id)}")
    add(f"export PS4_TITLE={sh(args.title)}")
    add(f"export PS4_VERSION={sh(args.version)}")
    add(f"export PS4_SPLIT_RELEASE={sh('1' if args.split_release else '0')}")
    add(f"export PS4_SPLIT_CHUNK_BYTES={sh(args.split_chunk_bytes)}")
    if render_gnm:
        add(f"export PS4_RENDER_PS4_GNM={sh(render_gnm)}")
    if allow_gnm_off:
        add("export PS4_ALLOW_GNM_OFF='1'")
    add(sh_default("OO_PS4_TOOLCHAIN", args.toolchain))
    add(sh_default("OPENORBIS_VERSION", args.toolchain_version))
    add(sh_default("OPENORBIS_SHA256", args.toolchain_sha256))
    add(sh_bash_dynamic("PS4_OUT_DIR", "$PWD/artifacts-reproduce"))
    add(sh_bash_dynamic("PS4_BUILD_ROOT", "${TMPDIR:-/tmp}/dgps4-ps4-full-package-reproduce"))
    add(sh_default("PYTHON", args.python))
    add('PYTHON_BIN="${PYTHON}"')

    if mode == "fixture":
        add("# Fixture mode is directly runnable: synthetic bundle from committed fixtures.")
    else:
        add("# Full mode requires the validated real bundle payloads and reference metadata:")
        add(': "${PS4_BUNDLE_DIR:?Set PS4_BUNDLE_DIR to the validated bundle-v2 payload directory}"')
        if args.reference_dir:
            add(sh_default("PS4_REFERENCE_DIR", args.reference_dir))
            add("# (override PS4_REFERENCE_DIR to use another checkout of the reference metadata)")
        else:
            add(': "${PS4_REFERENCE_DIR:?Set PS4_REFERENCE_DIR to the bundle-v2 reference metadata dir}"')
    if args.shader_dir:
        add(sh_default("PS4_SHADER_DIR", args.shader_dir))
    if args.prepared_movies_manifest:
        add(sh_default("PS4_PREPARED_MOVIES_MANIFEST", args.prepared_movies_manifest))
    # fix05 decode-closure inputs: the wrapper refuses to build an ELF without
    # the pinned OpenH264 and FDK-AAC source trees.
    if args.openh264_src:
        add(sh_default("OPENH264_SRC", args.openh264_src))
    if args.aac_src:
        add(sh_default("AAC_SRC", args.aac_src))
    # fix05 GNM closure inputs: preserve the exact glslang/PSBC inputs used to
    # compile the .sb shaders; with GNM=ON and no PS4_SHADER_DIR the replayed
    # build re-runs gnm_prepare.sh (opengnm-psbc + 7 shaders + libopengnm.a).
    if getattr(args, "glslang_root", ""):
        add(sh_default("GLSLANG_ROOT", args.glslang_root))
    if getattr(args, "glslang_validator", ""):
        add(sh_default("GLSLANG_VALIDATOR", args.glslang_validator))
    if getattr(args, "psbc_work", ""):
        add(sh_default("PS4_PSBC_WORK", args.psbc_work))
    if getattr(args, "psbc_dist", ""):
        add(sh_default("PS4_PSBC_DIST", args.psbc_dist))
    if extra_files:
        mapping = "".join(f"{host}\t{stage}\n" for host, stage in extra_files)
        add('if [[ -z "${PS4_EXTRA_FILES+x}" ]]; then')
        add(f"    export PS4_EXTRA_FILES={ansi_c_quote(mapping)}")
        add("fi")
    add("")
    add('"$REPO_ROOT/scripts/ps4/ci/build-ps4-full-package.sh"')
    add("")
    add('if [[ "${PS4_SPLIT_RELEASE}" == 1 && -d "$PS4_OUT_DIR/release" && ! -f "$PS4_OUT_DIR/release/release-manifest.json" ]]; then')
    add('    echo "reproduce.sh: PS4_SPLIT_RELEASE=1 but no split release was produced" >&2')
    add("    exit 1")
    add("fi")
    add('if [[ -f "$PS4_OUT_DIR/release/SHA256SUMS.txt" ]]; then')
    add('    "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/release_split.py" verify --release-dir "$PS4_OUT_DIR/release"')
    add("fi")
    add("")
    add("# ---- observed build provenance (informational) ----")
    for key in (
        "bundle_manifest_sha256",
        "bundle_build_id",
        "bundle_packs",
        "bundle_entries",
        "bundle_loose_entries",
        "bundle_total_bytes",
        "bundle_reference_verified",
        "pkg_bytes",
        "pkg_sha256",
    ):
        value = observed.get(key)
        if value is not None:
            add(f"# replay-compare {key}: {value}")
    add('echo "[reproduce] done: artifacts in $PS4_OUT_DIR"')
    add("# Compare $PS4_OUT_DIR/package-report.json against observed.bundle_manifest_sha256")
    add("# above; the PKG sha256 will differ because of embedded GP4/PKG timestamps.")
    return "\n".join(lines) + "\n"


def write_reproduce(args: argparse.Namespace) -> Path:
    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    observed = load_observed(Path(args.build_report).expanduser().resolve() if args.build_report else None)
    generated_utc = args.generated_utc or utc_now()
    text = render_script(args, observed, generated_utc)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    try:
        out_path.chmod(0o755)
    except OSError:
        pass
    return out_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Write reproduce.sh for a full PS4 fake-PKG build.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--out", required=True, help="output reproduce.sh path")
    parser.add_argument("--repo-root", required=True, help="repo root path at build time (POSIX)")
    parser.add_argument("--repo-commit", default="unknown")
    parser.add_argument("--mode", choices=("fixture", "full"), required=True)
    parser.add_argument("--dry-run", type=int, choices=(0, 1), default=0)
    parser.add_argument("--content-id", required=True)
    parser.add_argument("--title-id", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--reference-dir", default="")
    parser.add_argument("--shader-dir", default="")
    parser.add_argument("--prepared-movies-manifest", default="")
    parser.add_argument("--openh264-src", default="", help="pinned OpenH264 v2.6.0 source tree at build time")
    parser.add_argument("--aac-src", default="", help="pinned FDK-AAC v2.0.3 source tree at build time")
    parser.add_argument(
        "--render-ps4-gnm",
        choices=("ON", "OFF", ""),
        default="",
        help="PS4_RENDER_PS4_GNM value used at build time (ON for release packages)",
    )
    parser.add_argument(
        "--allow-gnm-off",
        action="store_true",
        help="record PS4_ALLOW_GNM_OFF=1 (diagnostic GNM-OFF build)",
    )
    parser.add_argument("--glslang-root", default="", help="GLSLANG_ROOT install prefix at build time")
    parser.add_argument("--glslang-validator", default="", help="GLSLANG_VALIDATOR CLI path at build time")
    parser.add_argument("--psbc-work", default="", help="PS4_PSBC_WORK cache dir at build time")
    parser.add_argument("--psbc-dist", default="", help="PS4_PSBC_DIST cache dir at build time")
    parser.add_argument(
        "--extra-file", action="append", nargs=2, metavar=("HOST_PATH", "STAGE_REL"), default=None
    )
    parser.add_argument("--extra-file-list", default=None, metavar="TSV")
    parser.add_argument("--split-release", type=int, choices=(0, 1), default=0)
    parser.add_argument("--split-chunk-bytes", type=int, default=DEFAULT_CHUNK_BYTES)
    parser.add_argument("--toolchain", required=True)
    parser.add_argument("--toolchain-version", default="unknown")
    parser.add_argument("--toolchain-sha256", default="unknown")
    parser.add_argument("--python", default="python3")
    parser.add_argument("--build-report", default=None, help="package-report.json for observed provenance")
    parser.add_argument("--generated-utc", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out_path = write_reproduce(args)
    print(f"[write-reproduce] wrote {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
