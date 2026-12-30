#!/usr/bin/env python3
"""Package a staged PS4 homebrew app into an unsigned fake PKG.

Thin wrapper around the OpenOrbis PS4 Toolchain v0.5.4 helper tools:
  create-gp4, PkgTool.Core (sfo_new/sfo_setentry/pkg_build/pkg_validate).

It does not compile or link code and does not create art/assets. Staging is a
directory laid out per docs/ps4/packaging.md, for example:

    dist/ps4/stage/
      eboot.bin
      sce_sys/param.sfo
      sce_sys/icon0.png
      sce_sys/about/right.sprx
      sce_module/libc.prx
      sce_module/libSceFios2.prx
      assets/...

Requires Python 3.8+ and OO_PS4_TOOLCHAIN (or --toolchain) pointing at the
extracted OpenOrbis PS4Toolchain directory containing bin/{windows,linux,macos}.
"""

from __future__ import annotations

import argparse
import os
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DEFAULT_TITLE_ID = "DGOD00001"
DEFAULT_PRODUCT_CODE = "DRUNKENGODDESS00"
DEFAULT_TITLE = "Drunken Goddess Reflux"
DEFAULT_VERSION = "1.00"

CONTENT_ID_RE = re.compile(r"^[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_00-[A-Z0-9]{16}$")
TITLE_ID_RE = re.compile(r"^[A-Z]{4}[0-9]{5}$")

SFO_SIGNATURE = b"\x00PSF"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Entries used by the OpenOrbis sample Makefile/build.bat (verified).
# name, type, maxsize, metadata key
SFO_FIELDS = (
    ("APP_TYPE", "Integer", 4, "app_type"),
    ("APP_VER", "Utf8", 8, "version"),
    ("ATTRIBUTE", "Integer", 4, "attribute"),
    ("CATEGORY", "Utf8", 4, "category"),
    ("CONTENT_ID", "Utf8", 48, "content_id"),
    ("DOWNLOAD_DATA_SIZE", "Integer", 4, "download_data_size"),
    ("SYSTEM_VER", "Integer", 4, "system_ver"),
    ("TITLE", "Utf8", 128, "title"),
    ("TITLE_ID", "Utf8", 12, "title_id"),
    ("VERSION", "Utf8", 8, "version"),
)


def fail(message: str) -> None:
    raise SystemExit("error: " + message)


def platform_tools() -> tuple[str, str]:
    if sys.platform.startswith("win"):
        return "windows", ".exe"
    if sys.platform == "darwin":
        return "macos", ""
    return "linux", ""


class Tools:
    def __init__(self, root: Path, bindir: Path, ext: str):
        self.root = root
        self.pkgtool = bindir / ("PkgTool.Core" + ext)
        self.create_gp4 = bindir / ("create-gp4" + ext)


def find_tools(cli_value: str | None) -> Tools:
    raw = cli_value or os.environ.get("OO_PS4_TOOLCHAIN")
    if not raw:
        fail("OO_PS4_TOOLCHAIN is not set (or pass --toolchain <PS4Toolchain dir>)")
    root = Path(raw).expanduser().resolve()
    if not root.is_dir():
        fail(f"toolchain directory not found: {root}")
    subdir, ext = platform_tools()
    bindir = root / "bin" / subdir
    tools = Tools(root, bindir, ext)
    missing = [str(p) for p in (tools.pkgtool, tools.create_gp4) if not p.is_file()]
    if missing:
        fail("missing toolchain helper(s): " + ", ".join(missing))
    return tools


def make_env(tools: Tools) -> dict[str, str]:
    env = os.environ.copy()
    env["OO_PS4_TOOLCHAIN"] = str(tools.root)
    # PkgTool.Core targets netcoreapp3.0; let newer .NET runtimes load it.
    env.setdefault("DOTNET_ROLL_FORWARD", "Major")
    return env


def run(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> None:
    display = subprocess.list2cmdline(cmd)
    print("+ " + display, flush=True)
    result = subprocess.run(cmd, cwd=str(cwd), env=env)
    if result.returncode != 0:
        fail(f"command failed with exit code {result.returncode}: {display}")


def resolve_metadata(args: argparse.Namespace) -> dict[str, object]:
    title_id = args.title_id.strip()
    if not TITLE_ID_RE.match(title_id):
        fail(
            f"--title-id must be 4 uppercase letters + 5 digits (e.g. DGOD00001), got {title_id!r}"
        )
    content_id = (args.content_id or f"IV0000-{title_id}_00-{DEFAULT_PRODUCT_CODE}").strip()
    if len(content_id) != 36:
        fail(f"CONTENT_ID must be 36 characters long, got {len(content_id)}: {content_id!r}")
    if not CONTENT_ID_RE.match(content_id):
        fail(
            "CONTENT_ID must match ^[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_00-[A-Z0-9]{16}$ "
            f"(example IV0000-BREW00083_00-HELLOWORLD000000), got {content_id!r}"
        )
    if not content_id[7:].startswith(title_id):
        fail(
            f"TITLE_ID {title_id!r} must match the start of CONTENT_ID after 'XX0000-' "
            f"(expected {content_id[7:7 + len(title_id)]!r})"
        )
    title = args.title
    if not title or "\x00" in title or len(title.encode("utf-8")) > 128:
        fail("TITLE must be non-empty UTF-8 and fit in 128 bytes")
    version = args.version
    if not version or len(version.encode("utf-8")) > 8:
        fail("VERSION must be non-empty and fit in 8 bytes (e.g. 1.00)")
    category = args.category
    if not category or len(category.encode("utf-8")) > 4 or not category.startswith("g"):
        fail("CATEGORY must start with 'g' and fit in 4 bytes (use 'gd' for pkg_ps4_app)")
    for key in ("app_type", "attribute", "system_ver", "download_data_size"):
        value = getattr(args, key)
        if not (0 <= value <= 0xFFFFFFFF):
            fail(f"--{key.replace('_', '-')} must fit in an unsigned 32-bit integer")
    return {
        "title_id": title_id,
        "content_id": content_id,
        "title": title,
        "version": version,
        "category": category,
        "app_type": args.app_type,
        "attribute": args.attribute,
        "system_ver": args.system_ver,
        "download_data_size": args.download_data_size,
    }


def read_sfo(path: Path) -> dict[str, object]:
    data = path.read_bytes()
    if len(data) < 0x14 or data[:4] != SFO_SIGNATURE:
        raise ValueError("not an SFO file (missing \\0PSF header)")
    key_start, data_start, count = struct.unpack_from("<III", data, 8)
    entries: dict[str, object] = {}
    for index in range(count):
        entry_off = 0x14 + index * 0x10
        if entry_off + 0x10 > len(data):
            raise ValueError("truncated SFO entry table")
        key_off, fmt, data_len, _max_len, data_off = struct.unpack_from("<HHIII", data, entry_off)

        def read_cstr(offset: int) -> str:
            if offset < 0 or offset >= len(data):
                raise ValueError("bad SFO string offset")
            end = data.find(b"\x00", offset)
            if end < 0:
                end = len(data)
            return data[offset:end].decode("utf-8", "replace")

        name = read_cstr(key_start + key_off)
        if fmt == 0x0404:  # uint32
            if data_start + data_off + 4 > len(data):
                raise ValueError("truncated SFO integer")
            value: object = struct.unpack_from("<I", data, data_start + data_off)[0]
        elif fmt == 0x0204:  # utf8 string
            start = data_start + data_off
            raw = data[start:start + data_len]
            value = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
        else:
            start = data_start + data_off
            value = data[start:start + data_len]
        entries[name] = value
    return entries


def generate_sfo(staging: Path, meta: dict[str, object], tools: Tools, env: dict[str, str]) -> None:
    sfo = staging / "sce_sys" / "param.sfo"
    sfo.parent.mkdir(parents=True, exist_ok=True)
    if sfo.exists():
        sfo.unlink()
    run([str(tools.pkgtool), "sfo_new", "sce_sys/param.sfo"], cwd=staging, env=env)
    for name, typ, maxsize, key in SFO_FIELDS:
        value = meta[key]
        run(
            [
                str(tools.pkgtool),
                "sfo_setentry",
                "sce_sys/param.sfo",
                name,
                "--type",
                typ,
                "--maxsize",
                str(maxsize),
                "--value",
                str(value),
            ],
            cwd=staging,
            env=env,
        )


def check_icon(path: Path) -> None:
    if not path.is_file():
        fail(f"missing required icon: {path} (OpenOrbis requires a 512x512 24-bit RGB PNG)")
    data = path.read_bytes()
    if len(data) < 33 or data[:8] != PNG_SIGNATURE:
        fail(f"{path} is not a PNG file (bad signature)")
    chunk_len, chunk_type = struct.unpack_from(">I4s", data, 8)
    if chunk_type != b"IHDR" or chunk_len < 13:
        fail(f"{path} has no valid IHDR chunk")
    width, height, bit_depth, color_type = struct.unpack_from(">IIBB", data, 16)
    if (width, height) != (512, 512):
        fail(f"{path} is {width}x{height}; OpenOrbis requires 512x512")
    if bit_depth != 8 or color_type != 2:
        fail(
            f"{path} has bit depth {bit_depth} / PNG color type {color_type}; "
            "OpenOrbis requires 8-bit truecolor RGB (color type 2, no alpha)"
        )


def ensure_param_sfo(
    staging: Path,
    meta: dict[str, object],
    tools: Tools,
    env: dict[str, str],
    *,
    regenerate: bool,
) -> None:
    sfo = staging / "sce_sys" / "param.sfo"
    if regenerate:
        generate_sfo(staging, meta, tools, env)
        return
    if not sfo.is_file():
        print("sce_sys/param.sfo missing; generating it", flush=True)
        generate_sfo(staging, meta, tools, env)
        return
    try:
        entries = read_sfo(sfo)
    except (OSError, ValueError) as exc:
        fail(f"cannot read existing {sfo}: {exc}; pass --force-sfo to regenerate")
    sfo_content_id = entries.get("CONTENT_ID")
    if sfo_content_id != meta["content_id"]:
        fail(
            f"existing param.sfo CONTENT_ID={sfo_content_id!r} does not match "
            f"--content-id {meta['content_id']!r}; pass --force-sfo to regenerate"
        )
    sfo_title_id = entries.get("TITLE_ID")
    if sfo_title_id != meta["title_id"]:
        fail(
            f"existing param.sfo TITLE_ID={sfo_title_id!r} does not match "
            f"--title-id {meta['title_id']!r}; pass --force-sfo to regenerate"
        )


def collect_files(staging: Path, gp4_path: Path, skip_icon_check: bool) -> list[str]:
    if not staging.is_dir():
        fail(f"staging directory not found: {staging}")
    files: list[str] = []
    gp4_resolved = gp4_path.resolve()
    for root, dirs, names in os.walk(staging):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            if name.startswith("."):
                continue
            path = Path(root) / name
            if path.resolve() == gp4_resolved:
                continue
            rel = path.relative_to(staging).as_posix()
            if rel.lower().endswith(".pkg"):
                continue
            files.append(rel)
    files.sort()

    for rel in files:
        if any(ch.isspace() for ch in rel) or any(ch in '&<>"' for ch in rel):
            fail(
                f"unsupported character in staged path {rel!r}: create-gp4 splits --files on "
                "spaces and writes XML without escaping; rename to ASCII without spaces or &<>\""
            )

    if "eboot.bin" not in files:
        fail(f"missing required file eboot.bin in {staging}")
    if "sce_sys/param.sfo" not in files:
        fail(f"missing required file sce_sys/param.sfo in {staging}; run the sfo subcommand first")
    if not skip_icon_check:
        check_icon(staging / "sce_sys" / "icon0.png")

    for recommended in (
        "sce_sys/about/right.sprx",
        "sce_module/libc.prx",
        "sce_module/libSceFios2.prx",
    ):
        if recommended not in files:
            print(
                f"warning: recommended OpenOrbis package file missing: {recommended} "
                "(included in all upstream samples)",
                flush=True,
            )
    return files


def required_gp4_dirs(files: list[str]) -> set[str]:
    """Return every parent directory path needed to place ``files`` in a GP4."""
    required: set[str] = set()
    for rel in files:
        parts = rel.split("/")[:-1]
        for index in range(1, len(parts) + 1):
            required.add("/".join(parts[:index]))
    return required


def rootdir_xml(files: list[str]) -> str:
    """Render a <rootdir> element covering every staged file's parent dirs."""
    tree: dict[str, dict] = {}
    for rel in files:
        node = tree
        for part in rel.split("/")[:-1]:
            node = node.setdefault(part, {})
    lines = ["\t<rootdir>"]

    def emit(name: str, children: dict[str, dict], depth: int) -> None:
        indent = "\t" * depth
        if children:
            lines.append(f'{indent}<dir targ_name="{name}">')
            for child in sorted(children):
                emit(child, children[child], depth + 1)
            lines.append(f"{indent}</dir>")
        else:
            lines.append(f'{indent}<dir targ_name="{name}" />')

    for name in sorted(tree):
        emit(name, tree[name], 2)
    lines.append("\t</rootdir>")
    return "\n".join(lines)


def patch_gp4_rootdir(gp4_path: Path, files: list[str]) -> set[str]:
    """Add directories missing from the <rootdir> tree create-gp4 emitted.

    OpenOrbis v0.5.4 ships create-gp4 v1.0, which hard-codes <rootdir> to
    sce_sys/about, sce_module and assets/{audio,fonts,images,misc,videos}.
    PkgTool.Core (LibOrbisPkg PfsProperties.BuildFSTree) resolves each file's
    parent directory against that tree and throws "Sequence contains no
    elements" for any other nested directory, e.g. assets/shaders/*.sb.
    Rewrite <rootdir> from the real file list only when a required directory
    is absent, leaving GP4s that create-gp4 already got right untouched.
    """
    text = gp4_path.read_text(encoding="utf-8")
    required = required_gp4_dirs(files)
    try:
        root = ET.fromstring(text)
        rootdir = root.find("rootdir")
    except ET.ParseError as exc:
        fail(f"create-gp4 wrote unparsable XML to {gp4_path}: {exc}")
    existing: set[str] = set()
    if rootdir is not None:
        def walk(element: ET.Element, prefix: str) -> None:
            for child in element.findall("dir"):
                name = child.get("targ_name", "")
                path = f"{prefix}/{name}" if prefix else name
                existing.add(path)
                walk(child, path)

        walk(rootdir, "")
    missing = sorted(required - existing)
    if not missing:
        return set()
    pattern = re.compile(r"[ \t]*<rootdir>.*?</rootdir>[ \t]*\n?", re.DOTALL)
    replacement = rootdir_xml(files) + "\n"
    patched, count = pattern.subn(lambda _match: replacement, text, count=1)
    if count != 1:
        fail(f"cannot patch <rootdir> in {gp4_path}: expected one <rootdir> block, found {count}")
    gp4_path.write_text(patched, encoding="utf-8", newline="\n")
    print(
        f"Patched {gp4_path} <rootdir> with missing directory entries: {', '.join(missing)}",
        flush=True,
    )
    return set(missing)


def write_gp4(
    staging: Path,
    gp4_path: Path,
    meta: dict[str, object],
    tools: Tools,
    env: dict[str, str],
    skip_icon_check: bool,
) -> list[str]:
    files = collect_files(staging, gp4_path, skip_icon_check)
    gp4_path.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            str(tools.create_gp4),
            "-out",
            str(gp4_path),
            f"--content-id={meta['content_id']}",
            "--files",
            " ".join(files),
        ],
        cwd=staging,
        env=env,
    )
    if not gp4_path.is_file():
        fail(f"create-gp4 did not write {gp4_path}")
    patch_gp4_rootdir(gp4_path, files)
    print(f"Wrote {gp4_path} ({len(files)} files)", flush=True)
    return files


def build_package(
    staging: Path,
    outdir: Path,
    gp4_path: Path,
    meta: dict[str, object],
    tools: Tools,
    env: dict[str, str],
    *,
    regenerate_sfo: bool,
    skip_icon_check: bool,
    validate: bool,
) -> None:
    ensure_param_sfo(staging, meta, tools, env, regenerate=regenerate_sfo)
    write_gp4(staging, gp4_path, meta, tools, env, skip_icon_check)
    outdir.mkdir(parents=True, exist_ok=True)
    run(
        [str(tools.pkgtool), "pkg_build", str(gp4_path), str(outdir)],
        cwd=staging,
        env=env,
    )
    pkg_path = outdir / f"{meta['content_id']}.pkg"
    if not pkg_path.is_file():
        fail(f"pkg_build did not create {pkg_path}")
    print(f"Built {pkg_path} ({pkg_path.stat().st_size} bytes)", flush=True)
    if validate:
        run([str(tools.pkgtool), "pkg_validate", str(pkg_path)], cwd=staging, env=env)


def add_metadata_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--title-id", default=DEFAULT_TITLE_ID, help="9-char TITLE_ID (default: %(default)s)")
    parser.add_argument(
        "--content-id",
        default=None,
        help="36-char CONTENT_ID (default: IV0000-<title-id>_00-" + DEFAULT_PRODUCT_CODE + ")",
    )
    parser.add_argument("--title", default=DEFAULT_TITLE, help="display title (default: %(default)s)")
    parser.add_argument("--version", default=DEFAULT_VERSION, help="APP_VER / VERSION (default: %(default)s)")
    parser.add_argument("--category", default="gd", help="SFO CATEGORY (default: %(default)s)")
    parser.add_argument("--app-type", type=int, default=1, help="SFO APP_TYPE (default: %(default)s)")
    parser.add_argument("--attribute", type=int, default=0, help="SFO ATTRIBUTE (default: %(default)s)")
    parser.add_argument("--system-ver", type=int, default=0, help="SFO SYSTEM_VER (default: %(default)s)")
    parser.add_argument(
        "--download-data-size",
        type=int,
        default=0,
        help="SFO DOWNLOAD_DATA_SIZE (default: %(default)s)",
    )
    parser.add_argument("--toolchain", default=None, help="OpenOrbis PS4Toolchain dir (default: $OO_PS4_TOOLCHAIN)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Package a staged PS4 homebrew app into an unsigned fake PKG using OpenOrbis tools."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sfo = sub.add_parser("sfo", help="create sce_sys/param.sfo in the staging directory")
    sfo.add_argument("--staging", required=True, help="staging directory (contains eboot.bin, sce_sys/, ...)")
    sfo.add_argument("--force", action="store_true", help="overwrite an existing sce_sys/param.sfo")
    add_metadata_args(sfo)

    gp4 = sub.add_parser("gp4", help="validate staging and write pkg.gp4 (requires existing param.sfo)")
    gp4.add_argument("--staging", required=True, help="staging directory")
    gp4.add_argument("--gp4", default=None, help="GP4 output path (default: <staging>/pkg.gp4)")
    gp4.add_argument("--skip-icon-check", action="store_true", help="skip 512x512 RGB PNG icon check")
    add_metadata_args(gp4)

    pkg = sub.add_parser("package", help="write param.sfo if needed, create GP4, build fake PKG and validate")
    pkg.add_argument("--staging", required=True, help="staging directory")
    pkg.add_argument("--out", default="dist/ps4", help="output directory for <CONTENT_ID>.pkg (default: %(default)s)")
    pkg.add_argument("--gp4", default=None, help="GP4 output path (default: <staging>/pkg.gp4)")
    pkg.add_argument("--force-sfo", action="store_true", help="regenerate sce_sys/param.sfo even if present")
    pkg.add_argument("--skip-icon-check", action="store_true", help="skip 512x512 RGB PNG icon check")
    pkg.add_argument("--skip-validate", action="store_true", help="skip PkgTool.Core pkg_validate")
    add_metadata_args(pkg)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    staging = Path(args.staging).expanduser().resolve()
    tools = find_tools(args.toolchain)
    env = make_env(tools)
    meta = resolve_metadata(args)

    if args.command == "sfo":
        sfo = staging / "sce_sys" / "param.sfo"
        if sfo.exists() and not args.force:
            fail(f"{sfo} already exists; pass --force to regenerate")
        staging.mkdir(parents=True, exist_ok=True)
        generate_sfo(staging, meta, tools, env)
        print(f"Wrote {sfo}")
        return 0

    gp4_path = Path(args.gp4).expanduser().resolve() if args.gp4 else (staging / "pkg.gp4")
    if args.command == "gp4":
        write_gp4(staging, gp4_path, meta, tools, env, args.skip_icon_check)
        return 0

    if args.command == "package":
        outdir = Path(args.out).expanduser().resolve()
        build_package(
            staging,
            outdir,
            gp4_path,
            meta,
            tools,
            env,
            regenerate_sfo=args.force_sfo,
            skip_icon_check=args.skip_icon_check,
            validate=not args.skip_validate,
        )
        return 0

    fail(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
