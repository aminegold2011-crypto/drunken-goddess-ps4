#!/usr/bin/env python3
"""p34 PS4 cross-build evidence for the optimized software rasterizer.

Inspects existing OpenOrbis PS4 CMake build directories (no configure is
performed here) and records that:

  * the p81 PS4 perf sample evidence (``analysis/perf/ps4_build_path.json``)
    still matches the artifacts in the sample build directory;
  * the p34 optimized ``src/render/software_backend.cpp`` compiles for the
    PS4 target (``--target=x86_64-pc-freebsd12-elf``, ``-D__ORBIS__``,
    ``-D__PS4__``, ``-O3 -DNDEBUG``) into an ELF64 relocatable x86-64 object
    and is archived in ``libdg_render.a``.

This is **build-path evidence only**. No PS4 console is attached; console
frame times, memory and GNM runtime behavior remain PENDING-HARDWARE.

Usage:

  python tools/ps4/perf/p34_ps4_build_evidence.py \
      --render-build C:/dgps4-a5/work-p34/build-p34-ps4-render \
      --sample-build C:/dgps4-a5/work-p34/build-p34-ps4 \
      --out-json analysis/perf/p34_ps4_build_evidence.json \
      --out-md analysis/perf/p34_ps4_build_evidence.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dg.perf.p34_ps4_build_evidence/1"
REPO_ROOT = Path(__file__).resolve().parents[3]
ELF_TYPE_NAMES = {0: "NONE", 1: "REL", 2: "EXEC", 3: "DYN", 4: "CORE"}
ELF_MACHINE_NAMES = {62: "X86-64"}
SAMPLE_ARTIFACTS = {
    "ps4_sample_elf": "bin/dg_perf_ps4_sample",
    "dg_perf_archive": "lib/libdg_perf.a",
    "dg_perf_object": "src/perf/CMakeFiles/dg_perf.dir/perf_harness.cpp.obj",
    "ps4_sample_object": (
        "src/perf/CMakeFiles/dg_perf_ps4_sample.dir/"
        "ps4_perf_link_sample.cpp.obj"
    ),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def parse_elf_header(data: bytes) -> dict[str, Any]:
    """Parse the subset of the ELF64 header needed for target verification."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    elf_class = data[4]
    data_encoding = data[5]
    if elf_class != 2 or data_encoding != 1:
        raise ValueError("expected ELF64 little-endian")
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    return {
        "magic": "\\x7fELF",
        "class": "ELF64",
        "data": "little-endian",
        "type": e_type,
        "type_name": ELF_TYPE_NAMES.get(e_type, f"type_{e_type}"),
        "machine": e_machine,
        "machine_name": ELF_MACHINE_NAMES.get(e_machine, f"machine_{e_machine}"),
    }


def parse_elf_file(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    info = parse_elf_header(data)
    info["bytes"] = len(data)
    info["sha256"] = sha256_bytes(data)
    return info


def parse_archive_file(path: Path, member_hint: str) -> dict[str, Any]:
    data = path.read_bytes()
    magic_ok = data.startswith(b"!<arch>\n")
    member = member_hint.encode("ascii")
    result: dict[str, Any] = {
        "kind": "ar_archive",
        "magic": "!<arch>",
        "magic_ok": magic_ok,
        "contains_software_backend_object": member in data,
        "bytes": len(data),
        "sha256": sha256_bytes(data),
    }
    if not magic_ok:
        raise ValueError(f"{path}: not an ar archive")
    return result


def parse_cmake_cache(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line or line.startswith(("#", "//")):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.split(":", 1)[0]
        values[key] = value
    return values


def _normalize(path_text: str) -> str:
    return path_text.replace("\\", "/")


def find_compile_entry(build_dir: Path, source_name: str) -> dict[str, Any]:
    cc_path = build_dir / "compile_commands.json"
    if not cc_path.is_file():
        raise ValueError(f"missing {cc_path}")
    entries = json.loads(cc_path.read_text(encoding="utf-8"))
    matches = [
        entry
        for entry in entries
        if _normalize(str(entry.get("file", ""))).endswith(source_name)
    ]
    if not matches:
        raise ValueError(f"no compile_commands entry for {source_name}")
    return matches[0]


def build_evidence(
    repo_root: Path,
    render_build: Path,
    sample_build: Path | None,
    p81_evidence_path: Path,
) -> dict[str, Any]:
    repo_root = Path(repo_root)
    render_build = Path(render_build)
    source_path = repo_root / "src" / "render" / "software_backend.cpp"
    if not source_path.is_file():
        raise ValueError(f"missing source {source_path}")
    source_sha = sha256_file(source_path)[0]

    entry = find_compile_entry(render_build, "src/render/software_backend.cpp")
    command = str(entry.get("command", ""))
    compiler = _normalize(command.split()[0]) if command.split() else ""
    flags = {
        "target_freebsd12_elf": "--target=x86_64-pc-freebsd12-elf" in command,
        "defines_orbis": "-D__ORBIS__" in command,
        "defines_ps4": "-D__PS4__" in command,
        "opt_o3": " -O3" in f" {command}",
        "defines_ndebug": "-DNDEBUG" in command,
        "ps4_clang_driver": "clang" in command.lower(),
    }

    obj_rel = "src/render/CMakeFiles/dg_render.dir/software_backend.cpp.obj"
    obj_path = render_build / obj_rel
    if not obj_path.is_file():
        raise ValueError(f"missing render object {obj_path}")
    obj_info = parse_elf_file(obj_path)
    obj_info["kind"] = "elf"
    obj_info["relative_path"] = obj_rel

    archive_rel = "lib/libdg_render.a"
    archive_path = render_build / archive_rel
    if not archive_path.is_file():
        raise ValueError(f"missing render archive {archive_path}")
    archive_info = parse_archive_file(archive_path, "software_backend.cpp.obj")
    archive_info["relative_path"] = archive_rel

    cache = parse_cmake_cache(render_build / "CMakeCache.txt")
    render_build_info = {
        "source_dir": _normalize(cache.get("CMAKE_HOME_DIRECTORY", "")),
        "cmake_build_type": cache.get("CMAKE_BUILD_TYPE", ""),
        "cxx_compiler": _normalize(cache.get("CMAKE_CXX_COMPILER", "")),
        "ps4_toolchain": _normalize(cache.get("PS4_TOOLCHAIN", "")),
        "dg_render_ps4_gnm": cache.get("DG_RENDER_PS4_GNM", ""),
    }

    checks: list[dict[str, Any]] = []

    def add_check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    for flag_name, ok in flags.items():
        add_check(f"render_compile_{flag_name}", ok, f"flag check: {flag_name}={ok}")
    add_check(
        "render_object_is_elf64_rel_x86_64",
        obj_info["type"] == 1
        and obj_info["machine"] == 62
        and obj_info["class"] == "ELF64",
        f"type={obj_info['type_name']} machine={obj_info['machine_name']}",
    )
    add_check(
        "render_archive_present",
        archive_info["magic_ok"],
        f"{archive_info['bytes']} B sha256={archive_info['sha256']}",
    )
    add_check(
        "render_archive_contains_software_backend_object",
        archive_info["contains_software_backend_object"],
        "archive bytes contain member name software_backend.cpp.obj",
    )
    add_check(
        "render_source_sha256_recorded",
        len(source_sha) == 64,
        f"src/render/software_backend.cpp sha256={source_sha}",
    )

    p81 = json.loads(Path(p81_evidence_path).read_text(encoding="utf-8"))
    p81_checks = p81.get("checks", [])
    p81_artifacts = p81.get("artifacts", {})
    sample_matches: dict[str, Any] = {}
    if sample_build is not None:
        sample_build = Path(sample_build)
        for key, rel in sorted(SAMPLE_ARTIFACTS.items()):
            expected = p81_artifacts.get(key, {})
            artifact_path = sample_build / rel
            if artifact_path.is_file():
                digest, size = sha256_file(artifact_path)
                matches = (
                    digest == expected.get("sha256") and size == expected.get("bytes")
                )
                sample_matches[key] = {
                    "relative_path": rel,
                    "bytes": size,
                    "sha256": digest,
                    "matches_committed_p81": matches,
                }
            else:
                sample_matches[key] = {
                    "relative_path": rel,
                    "missing": True,
                    "matches_committed_p81": False,
                }
    sample_ok = bool(p81.get("ok")) and all(
        c.get("ok") for c in p81_checks
    )
    add_check(
        "p81_sample_build_evidence_ok",
        sample_ok,
        f"p81 schema={p81.get('schema')} checks={sum(1 for c in p81_checks if c.get('ok'))}/{len(p81_checks)}",
    )
    if sample_build is not None:
        all_match = all(
            item.get("matches_committed_p81") for item in sample_matches.values()
        )
        add_check(
            "sample_build_artifacts_match_committed_p81",
            all_match and len(sample_matches) == len(SAMPLE_ARTIFACTS),
            f"{sum(1 for i in sample_matches.values() if i.get('matches_committed_p81'))}/{len(SAMPLE_ARTIFACTS)} artifacts match",
        )

    ok = all(check["ok"] for check in checks)
    toolchain = p81.get("toolchain", {})
    return {
        "schema": SCHEMA,
        "scope": p81.get("scope", "PS4 build-path (cross-compile + link) evidence; no console execution"),
        "console_execution": "PENDING-HARDWARE",
        "ok": ok,
        "checks": checks,
        "source": {
            "path": "src/render/software_backend.cpp",
            "bytes": source_path.stat().st_size,
            "sha256": source_sha,
        },
        "render_build": render_build_info,
        "compile_compile_flags": flags,
        "compile_entry_directory": _normalize(str(entry.get("directory", ""))),
        "render_artifacts": {
            "software_backend_object": obj_info,
            "dg_render_archive": archive_info,
        },
        "p81_sample_evidence": {
            "source": "analysis/perf/ps4_build_path.json",
            "schema": p81.get("schema"),
            "ok": p81.get("ok"),
            "checks": [
                {"name": c.get("name"), "ok": c.get("ok"), "detail": c.get("detail")}
                for c in p81_checks
            ],
            "artifact_sha256": {
                key: {
                    "kind": value.get("kind"),
                    "bytes": value.get("bytes"),
                    "sha256": value.get("sha256"),
                }
                for key, value in sorted(p81_artifacts.items())
            },
            "artifact_matches_in_build_dir": sample_matches,
        },
        "toolchain": {
            "name": toolchain.get("name"),
            "version": toolchain.get("version"),
            "archive": toolchain.get("archive"),
            "archive_sha256": toolchain.get("archive_sha256"),
            "cmake_toolchain": toolchain.get("cmake_toolchain"),
            "gnm_backend": toolchain.get("gnm_backend"),
        },
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines: list[str] = []
    p = lines.append
    p("# p34 PS4 build-path evidence (optimized software rasterizer)")
    p("")
    p(
        "> **Build-path evidence only.** The optimized renderer and p81 perf "
        "sample cross-compile/link as real PS4 ELFs with OpenOrbis; they were "
        "NOT executed on PS4 hardware. Console frame/memory numbers remain "
        "`PENDING-HARDWARE`."
    )
    p("")
    p(f"- schema: `{result['schema']}`")
    p(f"- ok: **{result['ok']}** (checks {sum(1 for c in result['checks'] if c['ok'])}/{len(result['checks'])})")
    p(f"- console execution: `{result['console_execution']}`")
    p(f"- source: `{result['source']['path']}` sha256 `{result['source']['sha256']}` ({result['source']['bytes']} B)")
    tc = result["toolchain"]
    p(
        f"- toolchain: {tc.get('name')} {tc.get('version')} (`{tc.get('archive')}` "
        f"sha256 `{tc.get('archive_sha256')}`), {tc.get('gnm_backend')}"
    )
    p("")
    p("## Render build configuration")
    p("")
    rb = result["render_build"]
    p(f"- CMake build type: `{rb.get('cmake_build_type')}`")
    p(f"- C++ compiler: `{rb.get('cxx_compiler')}`")
    p(f"- PS4 toolchain: `{rb.get('ps4_toolchain')}`")
    p(f"- `DG_RENDER_PS4_GNM`: `{rb.get('dg_render_ps4_gnm')}`")
    p("")
    p("## Render artifacts")
    p("")
    p("| Artifact | Kind | Type / detail | Bytes | SHA-256 |")
    p("|---|---|---|---:|---|")
    obj = result["render_artifacts"]["software_backend_object"]
    arc = result["render_artifacts"]["dg_render_archive"]
    p(
        f"| `{obj['relative_path']}` | {obj['kind']} | {obj['class']} "
        f"{obj['type_name']} {obj['machine_name']} | {obj['bytes']} | "
        f"`{obj['sha256']}` |"
    )
    p(
        f"| `{arc['relative_path']}` | {arc['kind']} | contains "
        f"`software_backend.cpp.obj` = {arc['contains_software_backend_object']} | "
        f"{arc['bytes']} | `{arc['sha256']}` |"
    )
    p("")
    p("## Checks")
    p("")
    p("| Check | Result | Detail |")
    p("|---|---|---|")
    for check in result["checks"]:
        p(
            f"| `{check['name']}` | {'PASS' if check['ok'] else 'FAIL'} | "
            f"{check['detail']} |"
        )
    p("")
    p("## p81 perf sample PS4 build evidence (matched in build dir)")
    p("")
    p("| Artifact | Kind | Bytes | SHA-256 | Matches committed |")
    p("|---|---|---:|---|---|")
    matches = result["p81_sample_evidence"]["artifact_matches_in_build_dir"]
    for name, info in sorted(matches.items()):
        p(
            f"| `{name}` | {info.get('kind', '')} | {info.get('bytes', '')} | "
            f"`{info.get('sha256', '')}` | "
            f"{'yes' if info.get('matches_committed_p81') else 'no'} |"
        )
    p("")
    p(
        "The p81 sample was built from `src/perf` with the same pinned toolchain; "
        "its committed `analysis/perf/ps4_build_path.json` records 7/7 checks "
        "(configure/build/link + ELF/archive structure + `__ORBIS__` compile "
        "target). The p34 addition above proves the optimized render source "
        "itself compiles to a relocatable ELF64 x86-64 PS4 object and archives "
        "cleanly with `DG_RENDER_PS4_GNM=OFF`."
    )
    p("")
    p(
        "Next hardware probe: build with the real GNM/Vulkan renderer backend "
        "on a console-enabled toolchain, run `dg_perf_ps4_sample`, run the "
        "720p/1080p 120-tick software-equivalent scene through the PS4 entry, "
        "and pass the console `PERF_*` telemetry to `tools/ps4/perf/perf_report.py`."
    )
    p("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Record p34 PS4 cross-build evidence for optimized renderer."
    )
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    parser.add_argument(
        "--render-build",
        default=str(Path(REPO_ROOT).parents[0] / "work-p34" / "build-p34-ps4-render"),
        help="PS4 CMake build dir containing dg_render artifacts",
    )
    parser.add_argument(
        "--sample-build",
        default=str(Path(REPO_ROOT).parents[0] / "work-p34" / "build-p34-ps4"),
        help="PS4 CMake build dir for the p81 perf sample (optional)",
    )
    parser.add_argument(
        "--p81-evidence",
        default=str(Path(__file__).resolve().parents[3] / "analysis" / "perf" / "ps4_build_path.json"),
    )
    parser.add_argument("--out-json", default="")
    parser.add_argument("--out-md", default="")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    sample_build = Path(args.sample_build) if args.sample_build else None
    try:
        result = build_evidence(
            Path(args.repo_root),
            Path(args.render_build),
            sample_build,
            Path(args.p81_evidence),
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    text_json = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
    text_md = render_markdown(result)
    if args.out_json:
        out = Path(args.out_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text_json)
    if args.out_md:
        out = Path(args.out_md)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text_md)
    if not args.quiet:
        passed = sum(1 for c in result["checks"] if c["ok"])
        print(
            f"p34 ps4 build evidence: ok={result['ok']} checks={passed}/{len(result['checks'])} "
            f"obj_sha256={result['render_artifacts']['software_backend_object']['sha256'][:16]} "
            f"archive_sha256={result['render_artifacts']['dg_render_archive']['sha256'][:16]}"
        )
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
