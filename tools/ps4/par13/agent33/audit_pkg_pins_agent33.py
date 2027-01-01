#!/usr/bin/env python3
"""P13-A (par13, agent-33): independent PKG pin / payload / provenance audit.

Audits the canonical final PS4 PKG and the rejected interim crash PKG against
the declared p93/p95 release metadata, the extracted uroot trees, PkgTool logs,
and the original Windows UE5 build in C:\\dgps4-cache\\original.

No original game binaries or media are written into the repo: only hashes,
counts, mismatch lists and small derived JSON/Markdown evidence are emitted.

Exit code: 0 when the final package passes all verifiable declared pins and the
interim package is rejected as stale/mismatched; 2 when the final package fails
or the audit inputs are inconsistent.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.par13.agent33.pkg-pin-audit/1"
BOOT_PIN_RELS = [
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "analysis/video/video_inventory.json",
]
HEADER_ENTRY_PATHS = ["sce_sys/icon0.png", "sce_sys/param.sfo"]
KNOWN_CRASH_INTERIM = {
    "filename": "TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg",
    "bytes": 2783248384,
    "sha256": "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191",
    "md5": "b969116a7c79717b5c768f4bb501d628",
    "url": "https://gofile.io/d/izfkEH6A",
}
CHUNK = 8 * 1024 * 1024


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def pkg_digests(path: Path) -> dict:
    """Single-pass size + sha256 + md5 + leading magic."""
    h256 = hashlib.sha256()
    hmd5 = hashlib.md5()
    size = 0
    magic = b""
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            if not magic:
                magic = b[:4]
            size += len(b)
            h256.update(b)
            hmd5.update(b)
    return {
        "path": str(path),
        "filename": Path(path).name,
        "bytes": size,
        "sha256": h256.hexdigest(),
        "md5": hmd5.hexdigest(),
        "magic": magic.hex(),
        "magic_ascii": magic.decode("latin-1"),
    }


def scan_tree(root: Path) -> dict:
    files = {}
    for dp, _dn, fn in os.walk(root):
        for name in fn:
            p = Path(dp) / name
            rel = p.relative_to(root).as_posix()
            files[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return files


def diff_tree_maps(a: dict, b: dict) -> dict:
    sa, sb = set(a), set(b)
    only_a = sorted(sa - sb)
    only_b = sorted(sb - sa)
    changed = sorted(k for k in (sa & sb) if a[k] != b[k])
    return {
        "a_files": len(sa),
        "b_files": len(sb),
        "a_bytes": sum(v["bytes"] for v in a.values()),
        "b_bytes": sum(v["bytes"] for v in b.values()),
        "only_a": {k: a[k] for k in only_a},
        "only_b": {k: b[k] for k in only_b},
        "changed": {k: {"a": a[k], "b": b[k]} for k in changed},
    }


def check(aid: str, ok: bool, detail: str) -> dict:
    return {"id": aid, "ok": bool(ok), "detail": detail}


def pin_check(aid: str, actual: dict | None, want_bytes: int, want_sha: str) -> dict:
    """Compare an observed file pin (bytes+sha256) against declared pins."""
    if actual is None:
        return check(aid, False, f"missing; want bytes={want_bytes} sha256={want_sha}")
    ok = actual.get("bytes") == want_bytes and actual.get("sha256") == want_sha
    detail = (
        f"bytes={actual.get('bytes')} (want {want_bytes}), "
        f"sha256={actual.get('sha256')} (want {want_sha})"
    )
    return check(aid, ok, detail)


# --------------------------------------------------------------------------- #
# parsers
# --------------------------------------------------------------------------- #
def parse_sfo_bytes(data: bytes) -> dict:
    """Minimal PSF/SFO parser (0x0204 UTF-8 string, 0x0404 uint32)."""
    if len(data) < 0x14 or data[:4] != b"\x00PSF":
        raise ValueError("not an SFO (missing \\x00PSF magic)")
    version, key_start, data_start, count = struct.unpack_from("<IIII", data, 4)
    fields = {}
    for i in range(count):
        koff, fmt, plen, _pmax, doff = struct.unpack_from("<HHIII", data, 0x14 + i * 16)
        kend = data.index(b"\x00", key_start + koff)
        key = data[key_start + koff : kend].decode("utf-8")
        raw = data[data_start + doff : data_start + doff + plen]
        if fmt == 0x0204:
            fields[key] = raw.rstrip(b"\x00").decode("utf-8")
        elif fmt == 0x0404:
            fields[key] = struct.unpack("<I", raw[:4].ljust(4, b"\x00"))[0]
        else:
            fields[key] = {"fmt": f"0x{fmt:04x}", "hex": raw.hex()}
    return {"version": version, "fields": fields}


def parse_build_info(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def parse_sha256sums(text: str) -> list:
    out = []
    for line in text.splitlines():
        line = line.rstrip("\r\n")
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if m:
            out.append({"sha256": m.group(1).lower(), "name": m.group(2).strip()})
    return out


def movie_pack_digest(videos: list) -> str:
    """Pack digest recipe declared in prepared_movies_manifest.summary."""
    h = hashlib.sha256()
    for v in sorted(videos, key=lambda x: x["index"]):
        line = (
            f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t"
            f"{v['output']['sha256']}\t{v['output']['bytes']}\n"
        )
        h.update(line.encode("ascii"))
    return h.hexdigest()


def movie_manifest_semantics(mf: dict) -> dict:
    """Semantic expectations for the shipped uniform720 prepared-movies manifest."""
    problems = []
    summary = mf.get("summary", {})
    videos = mf.get("videos", [])
    if mf.get("schema") != "dgps4.prepared-movies.v1":
        problems.append(f"schema={mf.get('schema')!r}")
    if mf.get("policy") != "uniform720":
        problems.append(f"policy={mf.get('policy')!r} (want 'uniform720')")
    if len(videos) != 85:
        problems.append(f"videos={len(videos)} (want 85)")
    if summary.get("inputs") != 85 or summary.get("outputs") != 85:
        problems.append(
            f"summary inputs/outputs={summary.get('inputs')}/{summary.get('outputs')}"
        )
    if summary.get("failed") != 0 or summary.get("passed") != 85:
        problems.append(f"summary passed/failed={summary.get('passed')}/{summary.get('failed')}")
    if summary.get("actions") != {"transcode": 85}:
        problems.append(f"summary.actions={summary.get('actions')}")
    if summary.get("output_resolutions") != {"1280x720": 85}:
        problems.append(f"summary.output_resolutions={summary.get('output_resolutions')}")
    try:
        got = movie_pack_digest(videos)
        if got != summary.get("pack_digest_sha256"):
            problems.append(
                f"pack_digest recomputed={got} declared={summary.get('pack_digest_sha256')}"
            )
    except Exception as exc:  # pragma: no cover - defensive
        problems.append(f"pack_digest_error={exc}")
        got = None
    for i, v in enumerate(videos):
        if v.get("action") != "transcode":
            problems.append(f"video[{i}].action={v.get('action')}")
            break
    for i, v in enumerate(videos):
        out = v.get("output", {})
        if out.get("width") != 1280 or out.get("height") != 720 or out.get("video_codec") != "h264":
            problems.append(f"video[{i}].output geometry/codec mismatch")
            break
    return {
        "uniform720": not problems,
        "problems": problems,
        "schema": mf.get("schema"),
        "policy": mf.get("policy"),
        "summary_actions": summary.get("actions"),
        "output_resolutions": summary.get("output_resolutions"),
        "pack_digest_declared": summary.get("pack_digest_sha256"),
        "pack_digest_recomputed": got,
        "input_bytes": summary.get("input_bytes"),
        "output_bytes": summary.get("output_bytes"),
        "videos": len(videos),
    }


def scan_eboot_tokens(data: bytes) -> dict:
    """Scan the PS4 eboot (FSELF) for runtime path tokens (crash-relevant)."""
    clean_nul_token = b"\x00/app0/assets/shaders\x00" in data
    bad_git_path = b"C:/Program Files/Git" in data
    bad_git_shader_path = b"C:/Program Files/Git/app0/assets/shaders" in data
    drive_app0 = len(re.findall(rb"[A-Za-z]:[\\/][^\x00]{0,96}?/app0/assets/shaders", data))
    movies_token = b"\x00/app0/movies/prepared_movies_manifest.json\x00" in data
    return {
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "magic": data[:4].hex(),
        "clean_nul_delimited_app0_shader_token": clean_nul_token,
        "bad_git_shader_path_present": bad_git_shader_path,
        "bad_git_prefix_count": data.count(b"C:/Program Files/Git"),
        "drive_qualified_app0_shader_paths": drive_app0,
        "movie_manifest_token_nul_delimited": movies_token,
        "open264_marker_count": data.count(b"OPENH264"),
        "ffmpeg_marker_count": data.count(b"FFMPEG"),
        "elf_magic_count": data.count(b"\x7fELF"),
    }


def parse_validate_log(text: str) -> dict:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    ok_lines = [l for l in lines if l.startswith("[OK]")]
    fail_lines = [l for l in lines if l.startswith("[FAIL]")]
    warn_lines = [l for l in lines if l.startswith("[WARN]")]
    return {
        "lines": len(lines),
        "ok_lines": len(ok_lines),
        "fail_lines": len(fail_lines),
        "warn_lines": len(warn_lines),
        "fails": fail_lines,
        "checks": lines,
    }


def parse_listentries_log(text: str) -> dict:
    entries = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("Offset"):
            continue
        parts = s.split()
        if len(parts) < 5 or not parts[0].startswith("0x"):
            continue
        rest = parts[4:]
        encrypted = len(rest) >= 2 and rest[0].isdigit()
        name = " ".join(rest[1:] if encrypted else rest)
        entries.append(
            {
                "offset": parts[0],
                "size": parts[1],
                "flags": parts[2],
                "index": int(parts[3]),
                "encrypted": encrypted,
                "name": name,
                "raw": s,
            }
        )
    return {"entry_count": len(entries), "entries": entries}


# --------------------------------------------------------------------------- #
# metadata + pins
# --------------------------------------------------------------------------- #
def load_declared_metadata(declared_dir: Path, final_delivery_path: Path) -> dict:
    names = [
        "package-report.json",
        "build-info.txt",
        "release-manifest.json",
        "SHA256SUMS.txt",
        "reproduce.sh",
    ]
    files = {}
    for name in names:
        p = declared_dir / name
        if not p.exists():
            raise FileNotFoundError(f"declared metadata missing: {p}")
        files[name] = {
            "path": str(p),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        }
    p = final_delivery_path
    files["final_delivery.json"] = {
        "path": str(p),
        "bytes": p.stat().st_size,
        "sha256": sha256_file(p),
    }
    report = json.loads((declared_dir / "package-report.json").read_text(encoding="utf-8"))
    final_delivery = json.loads(final_delivery_path.read_text(encoding="utf-8"))
    build_info = parse_build_info((declared_dir / "build-info.txt").read_text(encoding="utf-8"))
    release_manifest = json.loads(
        (declared_dir / "release-manifest.json").read_text(encoding="utf-8")
    )
    sha_sums = parse_sha256sums((declared_dir / "SHA256SUMS.txt").read_text(encoding="utf-8"))
    reproduce_text = (declared_dir / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    return {
        "files": files,
        "report": report,
        "final_delivery": final_delivery,
        "build_info": build_info,
        "release_manifest": release_manifest,
        "sha256sums": sha_sums,
        "reproduce": {
            "lines": len(reproduce_text.splitlines()),
            "work_p93_line_count": sum(1 for l in reproduce_text.splitlines() if "work/p93" in l),
            "c_dgps4_host_tokens": sorted(set(re.findall(r"[Cc]:[/\\](dgps4-a\d+)", reproduce_text))),
            "c_dgps4_token_count": len(re.findall(r"[Cc]:[/\\]dgps4-a", reproduce_text)),
        },
    }


def build_pins_snapshot(meta: dict) -> dict:
    report = meta["report"]
    fd = meta["final_delivery"]
    staging = report["staging"]
    staging_files = {
        f["path"]: {
            "kind": f.get("kind"),
            "bytes": f["bytes"],
            "sha256": f["sha256"],
        }
        for f in staging["files"]
    }
    extras = [
        {"path": f["path"], "kind": f.get("kind"), "bytes": f["bytes"], "sha256": f["sha256"]}
        for f in staging["extras"]
    ]
    boot = {}
    for rel in BOOT_PIN_RELS:
        e = staging_files.get(rel)
        boot[rel] = (
            {"bytes": e["bytes"], "sha256": e["sha256"], "kind": e["kind"]} if e else None
        )
    shaders = [e for e in extras if e["kind"] == "shader"]
    toolchain_samples = [
        {"path": p, **v}
        for p, v in staging_files.items()
        if v["kind"] == "toolchain-sample"
    ]
    return {
        "schema": SCHEMA,
        "declared_metadata_files": meta["files"],
        "final_delivery": fd,
        "package_report": {
            "schema": report.get("schema"),
            "status": report.get("status"),
            "mode": report.get("mode"),
            "generated_utc": report.get("generated_utc"),
            "metadata": report.get("metadata"),
            "package": report.get("package"),
            "app": report.get("app"),
            "bundle": {
                "build_id": report["bundle"].get("build_id"),
                "counts": report["bundle"].get("counts"),
                "lock": report["bundle"].get("lock"),
                "aux": report["bundle"].get("aux"),
                "reference_verified": report["bundle"].get("reference_verified"),
            },
            "validation": report.get("validation"),
            "staging": {
                "file_count": staging.get("file_count"),
                "total_bytes": staging.get("total_bytes"),
                "asset_file_count": staging.get("asset_file_count"),
                "asset_total_bytes": staging.get("asset_total_bytes"),
                "extra_asset_file_count": staging.get("extra_asset_file_count"),
                "extra_asset_total_bytes": staging.get("extra_asset_total_bytes"),
                "methods": staging.get("methods"),
            },
            "extra_asset_file_count": report.get("extra_asset_file_count"),
            "extra_asset_total_bytes": report.get("extra_asset_total_bytes"),
        },
        "build_info": meta["build_info"],
        "release_manifest": meta["release_manifest"],
        "sha256sums": meta["sha256sums"],
        "staging_files": staging_files,
        "extras": extras,
        "boot_pins": boot,
        "shaders": shaders,
        "toolchain_samples": toolchain_samples,
        "header_entry_paths": HEADER_ENTRY_PATHS,
    }


def audit_metadata(meta: dict, args, final_tree: dict, interim_tree: dict | None = None) -> dict:
    """Cross-check release metadata files against each other and repo claims."""
    checks = []
    anomalies = []
    files = meta["files"]
    report = meta["report"]
    fd = meta["final_delivery"]
    bi = meta["build_info"]
    pkg_sha = fd["sha256"]

    # SHA256SUMS over metadata dir files
    for row in meta["sha256sums"]:
        name = row["name"]
        if name in files:
            actual = files[name]
            checks.append(
                check(
                    f"sha256sums:{name}",
                    actual["sha256"] == row["sha256"],
                    f"declared={row['sha256']} actual={actual['sha256']} bytes={actual['bytes']}",
                )
            )
        else:
            anomalies.append(
                f"SHA256SUMS entry {name!r} ({row['sha256']}) is not in release_metadata dir "
                "(expected: the .pkg itself is distributed separately)"
            )

    # release-manifest files
    for f in meta["release_manifest"].get("files", []):
        actual = files.get(f["name"])
        ok = (
            actual is not None
            and actual["sha256"] == f["sha256"]
            and actual["bytes"] == f["bytes"]
        )
        checks.append(
            check(
                f"release_manifest:{f['name']}",
                ok,
                f"declared={f['sha256']}/{f['bytes']} actual="
                f"{(actual['sha256'] + '/' + str(actual['bytes'])) if actual else 'MISSING'}",
            )
        )
    rm_pkg = meta["release_manifest"].get("package", {})
    checks.append(
        check(
            "release_manifest:package",
            rm_pkg.get("sha256") == pkg_sha
            and rm_pkg.get("bytes") == fd["bytes"]
            and rm_pkg.get("magic") == fd["magic"],
            f"declared={rm_pkg.get('sha256')}/{rm_pkg.get('bytes')}/{rm_pkg.get('magic')} "
            f"final_delivery={pkg_sha}/{fd['bytes']}/{fd['magic']}",
        )
    )

    # final_delivery <-> package-report
    checks.append(
        check(
            "final_delivery:package_report_sha256",
            fd.get("package_report_sha256") == files["package-report.json"]["sha256"],
            f"declared={fd.get('package_report_sha256')} actual={files['package-report.json']['sha256']}",
        )
    )
    pkg = report["package"]
    checks.append(
        check(
            "final_delivery:pkg_matches_report",
            fd["sha256"] == pkg["sha256"]
            and fd["bytes"] == pkg["bytes"]
            and fd["magic"] == pkg["magic"],
            f"fd={fd['sha256']}/{fd['bytes']}/{fd['magic']} "
            f"report={pkg['sha256']}/{pkg['bytes']}/{pkg['magic']}",
        )
    )
    app = report["app"]
    checks.append(
        check(
            "final_delivery:eboot_matches_report",
            fd["embedded_eboot_sha256"] == app["eboot"]["sha256"]
            and bi.get("eboot_sha256") == app["eboot"]["sha256"]
            and bi.get("eboot_bytes") == str(app["eboot"]["bytes"]),
            f"fd={fd['embedded_eboot_sha256']} report={app['eboot']['sha256']} "
            f"build_info={bi.get('eboot_sha256')}/{bi.get('eboot_bytes')}",
        )
    )
    checks.append(
        check(
            "final_delivery:elf_matches_report_build_info",
            fd["embedded_elf_sha256"] == app["elf"]["sha256"]
            and fd["embedded_elf_bytes"] == app["elf"]["bytes"]
            and bi.get("elf_sha256") == app["elf"]["sha256"]
            and bi.get("elf_bytes") == str(app["elf"]["bytes"]),
            f"fd={fd['embedded_elf_sha256']}/{fd['embedded_elf_bytes']} "
            f"report={app['elf']['sha256']}/{app['elf']['bytes']} "
            f"build_info={bi.get('elf_sha256')}/{bi.get('elf_bytes')}",
        )
    )
    checks.append(
        check(
            "final_delivery:oelf_matches_build_info",
            fd["embedded_oelf_sha256"] == bi.get("oelf_sha256")
            and bi.get("oelf_bytes") == "8797320",
            f"fd={fd['embedded_oelf_sha256']} build_info={bi.get('oelf_sha256')}/"
            f"{bi.get('oelf_bytes')} (report.app.oelf={app.get('oelf')!r})",
        )
    )
    checks.append(
        check(
            "final_delivery:prepared_manifest_pin",
            fd["prepared_movies_manifest_sha256"] == bi.get("prepared_movies_manifest_sha256")
            and any(
                f["path"] == "assets/prepared_movies_manifest.json"
                and f["sha256"] == fd["prepared_movies_manifest_sha256"]
                for f in report["staging"]["extras"]
            ),
            f"fd={fd['prepared_movies_manifest_sha256']} bi={bi.get('prepared_movies_manifest_sha256')}",
        )
    )
    checks.append(
        check(
            "final_delivery:extra_asset_counts",
            fd["extra_asset_file_count"]
            == report["staging"]["extra_asset_file_count"]
            == 321
            and report["extra_asset_file_count"] == 321
            and report["staging"]["extra_asset_total_bytes"] == report["extra_asset_total_bytes"],
            f"fd={fd['extra_asset_file_count']} staging={report['staging']['extra_asset_file_count']} "
            f"total_bytes={report['extra_asset_total_bytes']}",
        )
    )
    checks.append(
        check(
            "final_delivery:bundle_manifest_pin",
            fd["bundle_manifest_sha256"] == bi.get("bundle_manifest_sha256")
            and any(
                f["path"] == "assets/manifest.json"
                and f["sha256"] == fd["bundle_manifest_sha256"]
                for f in report["staging"]["files"]
            ),
            f"fd={fd['bundle_manifest_sha256']} bi={bi.get('bundle_manifest_sha256')}",
        )
    )
    checks.append(
        check(
            "metadata:content_id/title",
            all(
                [
                    fd.get("name", "").startswith("IV0000-DGOD00001_00-DRUNKENGODDESS00"),
                    report["metadata"].get("content_id") == "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                    report["metadata"].get("title_id") == "DGOD00001",
                    report["metadata"].get("title") == "Drunken Goddess Reflux",
                    report["metadata"].get("version") == "1.00",
                    bi.get("content_id") == "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                    bi.get("title") == "Drunken Goddess Reflux",
                ]
            ),
            f"fd.name={fd.get('name')} metadata={report['metadata']}",
        )
    )

    # build-info pkg_report_sha256 anomaly: declared value equals PKG sha, not report sha
    bi_pkg_report = bi.get("pkg_report_sha256")
    report_sha = files["package-report.json"]["sha256"]
    is_anomaly = bi_pkg_report == pkg_sha and bi_pkg_report != report_sha
    checks.append(
        check(
            "build_info:pkg_report_sha256_is_package_report_hash",
            not is_anomaly,
            f"build_info.pkg_report_sha256={bi_pkg_report} package-report.json actual="
            f"{report_sha}; value equals PKG sha256={pkg_sha} "
            f"({'MISLABELED: holds PKG hash' if is_anomaly else 'ok'})",
        )
    )
    if is_anomaly:
        anomalies.append(
            "build-info.txt key `pkg_report_sha256` holds the PKG sha256 "
            f"({pkg_sha}) instead of the package-report.json sha256 ({report_sha}); "
            "the `package-report.json` file itself is listed correctly in SHA256SUMS.txt "
            "and release-manifest.json."
        )

    # build-info packaging provenance
    checks.append(
        check(
            "build_info:pkg_pin",
            bi.get("pkg_sha256") == pkg_sha
            and bi.get("pkg_bytes") == str(fd["bytes"])
            and bi.get("pkg_magic") == fd["magic"]
            and bi.get("split_release") == "0"
            and bi.get("package_mode") == "full",
            f"build_info={bi.get('pkg_sha256')}/{bi.get('pkg_bytes')}/{bi.get('pkg_magic')} "
            f"split_release={bi.get('split_release')} mode={bi.get('package_mode')}",
        )
    )
    checks.append(
        check(
            "metadata:openorbis_sha256",
            fd.get("openorbis_sha256") == bi.get("openorbis_sha256"),
            f"fd={fd.get('openorbis_sha256')} bi={bi.get('openorbis_sha256')}",
        )
    )

    # Rebuild / staging provenance notes
    rep = meta["reproduce"]
    ext_refs = []
    if rep["work_p93_line_count"] > 0:
        ext_refs.append(
            f"reproduce.sh has {rep['work_p93_line_count']} lines referencing build-host path "
            f"`work/p93` ({rep['c_dgps4_token_count']} `C:/dgps4-a*` tokens, hosts="
            f"{rep['c_dgps4_host_tokens']})"
        )
    if bi.get("prepared_movies_manifest", "").startswith("C:/"):
        ext_refs.append(
            f"build-info prepared_movies_manifest={bi.get('prepared_movies_manifest')} (absolute build-host path)"
        )
    if bi.get("elf_sha256"):
        ext_refs.append(
            "ELF/OELF were prebuilt inputs to the packaging step (compiler=unused linker=unused "
            "cmake=unused in build-info); this audit did not rerun a from-source rebuild."
        )
    anomalies.append(
        "Packaging provenance: canonical package pins match, but the package is not reproducible "
        "from the committed repo tree alone without external build-host inputs: "
        + "; ".join(ext_refs)
    )

    # shader manifest pin (CRLF vs LF)
    shader_info = None
    if args.shader_manifest:
        sp = Path(args.shader_manifest)
        sbytes = sp.read_bytes()
        lf_sha = sha256_bytes(sbytes)
        crlf_sha = sha256_bytes(sbytes.replace(b"\n", b"\r\n"))
        sm = json.loads(sbytes.decode("utf-8"))
        shaders = [
            {"file": s["file"], "size": s["size"], "sha256": s["sha256"]}
            for s in sm["shaders"]
        ]
        shader_info = {
            "path": str(sp),
            "bytes_lf": len(sbytes),
            "sha256_lf": lf_sha,
            "sha256_crlf": crlf_sha,
            "entries": shaders,
        }
        checks.append(
            check(
                "shader_manifest:crlf_pin",
                crlf_sha == fd.get("shader_manifest_sha256"),
                f"source LF sha256={lf_sha} ({len(sbytes)} B); converted CRLF sha256={crlf_sha}; "
                f"declared final_delivery pin={fd.get('shader_manifest_sha256')}",
            )
        )
        if lf_sha != fd.get("shader_manifest_sha256"):
            anomalies.append(
                "final_delivery.shader_manifest_sha256 (8cfd506e...) is the CRLF-converted hash of "
                f"{sp.name} (LF form hash 456d857f.../{len(sbytes)} B, git working copy); "
                "the 7 shader blob pins themselves match (see final.tree.shaders)."
            )
    return {
        "checks": checks,
        "anomalies": anomalies,
        "shader_manifest": shader_info,
    }


def audit_repo_trees(meta: dict, repo_trees: list, tree_data: dict, interim_data: dict) -> dict:
    """Compare tracked repo defaults and git provenance against shipped payload pins."""
    fd = meta["final_delivery"]
    shipped_manifest_pin = fd["prepared_movies_manifest_sha256"]
    results = []
    for label, root in repo_trees:
        root = Path(root)
        row = {"label": label, "path": str(root)}
        try:
            head = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            row["head"] = head
            anc = subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "merge-base",
                    "--is-ancestor",
                    fd["source_commit"],
                    "HEAD",
                ],
                capture_output=True,
                text=True,
            )
            row["contains_source_commit_5ad3c14a"] = anc.returncode == 0
            status = subprocess.run(
                ["git", "-C", str(root), "status", "--porcelain"],
                capture_output=True,
                text=True,
            ).stdout.strip()
            row["dirty_lines"] = len(status.splitlines()) if status else 0
        except Exception as exc:
            row["git_error"] = str(exc)
        tm = root / "analysis" / "video" / "prepared_movies_manifest.json"
        if tm.exists():
            b = tm.read_bytes()
            row["tracked_prepared_movies_manifest"] = {
                "path": "analysis/video/prepared_movies_manifest.json",
                "bytes": len(b),
                "sha256": sha256_bytes(b),
                "matches_shipped_pin_370f53cf": sha256_bytes(b) == shipped_manifest_pin,
            }
            try:
                mf = json.loads(b.decode("utf-8"))
                row["tracked_prepared_movies_manifest"]["policy"] = mf.get("policy")
                row["tracked_prepared_movies_manifest"]["summary_actions"] = mf.get(
                    "summary", {}
                ).get("actions")
            except Exception:
                pass
        results.append(row)

    failures = []
    stale = [
        r
        for r in results
        if r.get("tracked_prepared_movies_manifest", {}).get("matches_shipped_pin_370f53cf")
        is False
    ]
    if stale:
        failures.append(
            "Tracked repo `analysis/video/prepared_movies_manifest.json` is stale (stale "
            "action-policy manifest) in: "
            + ", ".join(
                f"{r['label']}@{r.get('head', '?')[:8]}="
                f"{r['tracked_prepared_movies_manifest']['sha256'][:8]}/"
                f"{r['tracked_prepared_movies_manifest']['bytes']}B"
                for r in stale
            )
            + f"; shipped PKG payload uses uniform720 {shipped_manifest_pin[:8]}/"
            f"{tree_data['movies']['final_manifest']['bytes']}B. The packaged payload is correct, "
            "but a rebuild from the repo default would pick the stale manifest."
        )
    for r in results:
        if "contains_source_commit_5ad3c14a" in r:
            if not r["contains_source_commit_5ad3c14a"]:
                failures.append(
                    f"declared final_delivery.source_commit {fd['source_commit'][:8]} is NOT an "
                    f"ancestor of {r['label']} HEAD {r.get('head', '?')[:8]}"
                )
    return {"repo_trees": results, "failures": failures}


# --------------------------------------------------------------------------- #
# PKG + payload audit
# --------------------------------------------------------------------------- #
def audit_pkg_file(pkg_path: Path, pins: dict, mode: str) -> dict:
    fd = pins["final_delivery"]
    d = pkg_digests(pkg_path)
    checks = []
    if mode == "final":
        checks.append(
            check(
                "pkg:filename",
                d["filename"] == fd["filename"],
                f"actual={d['filename']} declared={fd['filename']}",
            )
        )
        checks.append(
            check(
                "pkg:bytes",
                d["bytes"] == fd["bytes"],
                f"actual={d['bytes']} declared={fd['bytes']}",
            )
        )
        checks.append(
            check(
                "pkg:sha256",
                d["sha256"] == fd["sha256"],
                f"actual={d['sha256']} declared={fd['sha256']}",
            )
        )
        checks.append(
            check(
                "pkg:md5",
                d["md5"] == fd["md5"],
                f"actual={d['md5']} declared={fd['md5']}",
            )
        )
        checks.append(
            check(
                "pkg:magic",
                d["magic"] == fd["magic"],
                f"actual={d['magic']} declared={fd['magic']}",
            )
        )
    else:
        # compared against the declared FINAL pins: these are expected mismatches
        checks.append(
            check(
                "pkg_vs_final:filename",
                d["filename"] == fd["filename"],
                f"actual={d['filename']} final={fd['filename']}",
            )
        )
        checks.append(
            check(
                "pkg_vs_final:bytes",
                d["bytes"] == fd["bytes"],
                f"actual={d['bytes']} final={fd['bytes']} delta={d['bytes'] - fd['bytes']}",
            )
        )
        checks.append(
            check(
                "pkg_vs_final:sha256",
                d["sha256"] == fd["sha256"],
                f"actual={d['sha256']} final={fd['sha256']}",
            )
        )
        checks.append(
            check(
                "pkg_vs_final:md5",
                d["md5"] == fd["md5"],
                f"actual={d['md5']} final={fd['md5']}",
            )
        )
        checks.append(
            check(
                "pkg_vs_final:magic",
                d["magic"] == fd["magic"],
                f"actual={d['magic']} final={fd['magic']}",
            )
        )

    # single-file check: no split companions in the parent directory
    siblings = []
    parent = pkg_path.parent
    for p in sorted(parent.iterdir()):
        if p.is_file() and p.name != pkg_path.name:
            if re.search(r"(\.pkg\.\d+|\.part\d+|\.pkgpart|\.split)$", p.name, re.I):
                siblings.append(p.name)
    pkg_files = sorted(p.name for p in parent.glob("*.pkg"))
    single_ok = len(pkg_files) == 1 and pkg_files[0] == pkg_path.name and not siblings
    if mode == "final":
        checks.append(
            check(
                "pkg:single_file",
                single_ok,
                f"parent_pkg_files={pkg_files} split_companions={siblings} "
                f"declared single_file={fd.get('single_file')} split_release={fd.get('split_release')}",
            )
        )
    d["single_file"] = {
        "ok": single_ok,
        "parent_pkg_files": pkg_files,
        "split_companions": siblings,
    }
    if mode == "interim":
        identity = (
            d["filename"] == KNOWN_CRASH_INTERIM["filename"]
            and d["bytes"] == KNOWN_CRASH_INTERIM["bytes"]
            and d["sha256"] == KNOWN_CRASH_INTERIM["sha256"]
            and d["md5"] == KNOWN_CRASH_INTERIM["md5"]
        )
        d["identity_matches_known_crash_interim"] = identity
        d["known_crash_reference"] = KNOWN_CRASH_INTERIM
    d["checks"] = checks
    d["failures"] = [c for c in checks if not c["ok"]]
    d["pin_ok"] = not d["failures"]
    return d


def load_pkgtool_logs(logs_dir: Path | None, copy_to: Path | None, tag: str) -> dict | None:
    if not logs_dir:
        return None
    out = {"dir": str(logs_dir)}
    for key, name in [
        ("validate", "validate.txt"),
        ("listentries", "listentries.txt"),
        ("extract_log", "extract_log.txt"),
    ]:
        p = logs_dir / name
        if not p.exists():
            out[key] = {"exists": False}
            continue
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        row = {
            "exists": True,
            "path": str(p),
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "text": text,
        }
        if key == "validate":
            row["parsed"] = parse_validate_log(text)
        elif key == "listentries":
            row["parsed"] = parse_listentries_log(text)
        if copy_to:
            copy_to.mkdir(parents=True, exist_ok=True)
            dst = copy_to / f"{tag}_{name}"
            dst.write_bytes(raw)
            row["copied_to"] = str(dst)
            row["copied_sha256"] = sha256_file(dst)
        out[key] = row
    return out


def audit_param_and_icon(
    pins: dict, mode: str, param_path: Path | None, icon_path: Path | None
) -> dict:
    report = pins["package_report"]
    meta = report["metadata"]
    staging = pins["staging_files"]
    out = {"checks": []}
    if icon_path and icon_path.exists():
        ib = icon_path.read_bytes()
        icon = {"bytes": len(ib), "sha256": sha256_bytes(ib)}
        want = staging["sce_sys/icon0.png"]
        out["icon0"] = icon
        out["checks"].append(
            check(
                "header:icon0_sha256",
                icon["bytes"] == want["bytes"] and icon["sha256"] == want["sha256"],
                f"actual={icon['sha256']}/{icon['bytes']} declared={want['sha256']}/{want['bytes']}",
            )
        )
    else:
        out["icon0"] = None
        out["checks"].append(check("header:icon0_sha256", False, "icon0.png missing"))
    if param_path and param_path.exists():
        pb = param_path.read_bytes()
        parsed = parse_sfo_bytes(pb)
        f = parsed["fields"]
        out["param_sfo"] = {"bytes": len(pb), "sha256": sha256_bytes(pb), "fields": f}
        want = staging["sce_sys/param.sfo"]
        out["pre_pack_sfo_staging"] = {"bytes": want["bytes"], "sha256": want["sha256"]}
        out["sfo_rewritten_by_pkgtool"] = (
            len(pb) != want["bytes"] or sha256_bytes(pb) != want["sha256"]
        )
        expected_fields = {
            "CONTENT_ID": meta["content_id"],
            "TITLE_ID": meta["title_id"],
            "TITLE": meta["title"],
            "VERSION": meta["version"],
            "APP_VER": meta["version"],
            "CATEGORY": meta["category"],
            "APP_TYPE": meta["app_type"],
            "ATTRIBUTE": meta["attribute"],
            "SYSTEM_VER": meta["system_ver"],
            "DOWNLOAD_DATA_SIZE": meta["download_data_size"],
        }
        mismatches = {
            k: {"actual": f.get(k), "expected": v}
            for k, v in expected_fields.items()
            if f.get(k) != v
        }
        out["checks"].append(
            check(
                "header:param_sfo_fields",
                not mismatches,
                f"parsed fields={json.dumps(f, sort_keys=True)} mismatches={mismatches}",
            )
        )
        out["checks"].append(
            check(
                "header:param_sfo_identity_label",
                f.get("CONTENT_ID") == "IV0000-DGOD00001_00-DRUNKENGODDESS00"
                and f.get("TITLE") == "Drunken Goddess Reflux"
                and f.get("TITLE_ID") == "DGOD00001"
                and f.get("CATEGORY") == "gd"
                and f.get("VERSION") == "1.00",
                f"CONTENT_ID={f.get('CONTENT_ID')} TITLE={f.get('TITLE')} "
                f"TITLE_ID={f.get('TITLE_ID')} CATEGORY={f.get('CATEGORY')} VERSION={f.get('VERSION')}",
            )
        )
    else:
        out["param_sfo"] = None
        out["checks"].append(check("header:param_sfo_fields", False, "param.sfo missing"))
    out["failures"] = [c for c in out["checks"] if not c["ok"]]
    return out


def audit_tree(root: Path, pins: dict, mode: str) -> dict:
    tree = scan_tree(root)
    report = pins["package_report"]
    staging = pins["staging_files"]
    extras = pins["extras"]
    fd = pins["final_delivery"]
    out = {"root": str(root), "files": len(tree), "total_bytes": sum(v["bytes"] for v in tree.values())}

    # top-level directory rollup
    top = {}
    for rel, v in tree.items():
        k = rel.split("/", 1)[0] if "/" in rel else "(root)"
        top.setdefault(k, {"files": 0, "bytes": 0})
        top[k]["files"] += 1
        top[k]["bytes"] += v["bytes"]
    out["top"] = dict(sorted(top.items()))

    checks = []

    # 1) staging entries reconciliation (declared 423 = 421 uroot expected + 2 header entries;
    #    PkgTool adds 96 B sce_sys/keystone on extraction)
    expected_uroot = {
        p: v for p, v in staging.items() if p not in HEADER_ENTRY_PATHS
    }
    mismatches = []
    matched = 0
    missing = []
    for p, want in sorted(expected_uroot.items()):
        actual = tree.get(p)
        if actual is None:
            missing.append(p)
            mismatches.append(
                {"path": p, "kind": want.get("kind"), "problem": "missing", "want": want}
            )
        elif actual["bytes"] != want["bytes"] or actual["sha256"] != want["sha256"]:
            mismatches.append(
                {
                    "path": p,
                    "kind": want.get("kind"),
                    "problem": "hash_or_size_mismatch",
                    "want": want,
                    "actual": actual,
                }
            )
        else:
            matched += 1
    extract_extra = sorted(set(tree) - set(expected_uroot) - set(HEADER_ENTRY_PATHS))
    staging_header = {
        p: {"bytes": staging[p]["bytes"], "sha256": staging[p]["sha256"]}
        for p in HEADER_ENTRY_PATHS
        if p in staging
    }
    missing_in_tree_all = sorted(set(staging) - set(tree))  # includes 2 header entries
    out["staging_audit"] = {
        "declared_staging_files": len(staging),
        "declared_staging_total_bytes": report["staging"]["total_bytes"],
        "expected_uroot_entries_excluding_header": len(expected_uroot),
        "matched": matched,
        "mismatch_count": len(mismatches),
        "missing": missing,
        "mismatches": mismatches,
        "extract_files_not_in_staging_excluding_header": extract_extra,
        "staging_header_entries": staging_header,
        "declared_minus_extracted_bytes": report["staging"]["total_bytes"] - out["total_bytes"],
        "byte_reconciliation": {
            "staging_total": report["staging"]["total_bytes"],
            "extract_total": out["total_bytes"],
            "delta": report["staging"]["total_bytes"] - out["total_bytes"],
            "explanation": "staging_total - extract_total = pre-pack param.sfo + icon0 - auto-added keystone",
            "prepack_param_sfo": staging["sce_sys/param.sfo"]["bytes"],
            "icon0": staging["sce_sys/icon0.png"]["bytes"],
            "keystone_actual": tree.get("sce_sys/keystone", {}).get("bytes"),
        },
    }
    recon = out["staging_audit"]["byte_reconciliation"]
    ks = recon["keystone_actual"] or 0
    out["staging_audit"]["byte_reconciliation"]["expected_delta"] = (
        recon["prepack_param_sfo"] + recon["icon0"] - ks
    )
    out["staging_audit"]["byte_reconciliation"]["ok"] = (
        recon["delta"] == recon["expected_delta"]
    )
    checks.append(
        check(
            "tree:staging_entries",
            len(mismatches) == 0,
            f"{matched}/{len(expected_uroot)} pinned staging entries match in extract; "
            f"missing={missing}; mismatched={[m['path'] for m in mismatches if m['problem']!='missing']}",
        )
    )
    checks.append(
        check(
            "tree:staging_byte_reconciliation",
            out["staging_audit"]["byte_reconciliation"]["ok"]
            and extract_extra == ["sce_sys/keystone"],
            f"staging_total={report['staging']['total_bytes']} extract_total={out['total_bytes']} "
            f"delta={recon['delta']} expected_delta={recon['expected_delta']} "
            f"(prepack param.sfo {recon['prepack_param_sfo']} + icon0 {recon['icon0']} - "
            f"keystone {recon['keystone_actual']}); extract-only paths={extract_extra}",
        )
    )

    # 2) boot pins (3 files) explicit
    boot = []
    for rel in BOOT_PIN_RELS:
        want = pins["boot_pins"].get(rel)
        actual = tree.get(rel)
        if want is None:
            boot.append({"rel": rel, "want": None, "exists": actual is not None, "ok": False,
                         "detail": "declared pin absent from metadata extras"})
            continue
        c = pin_check(
            f"boot:{rel}",
            actual,
            want["bytes"],
            want["sha256"],
        )
        boot.append(
            {
                "rel": rel,
                "want": want,
                "exists": actual is not None,
                "actual": actual,
                "ok": c["ok"],
                "detail": c["detail"],
            }
        )
    out["boot_pins"] = {
        "count": len(boot),
        "present_and_match": sum(1 for b in boot if b["ok"]),
        "missing": [b["rel"] for b in boot if not b["exists"]],
        "entries": boot,
    }
    checks.append(
        check(
            "boot:pins",
            all(b["ok"] for b in boot),
            f"{sum(1 for b in boot if b['ok'])}/3 boot pins present and hash-match; missing="
            f"{out['boot_pins']['missing']}",
        )
    )

    # 3) shaders (7) explicit, plus optional shader-manifest entry comparison
    shaders = []
    for e in pins["shaders"]:
        rel = e["path"]
        actual = tree.get(rel)
        c = pin_check(f"shader:{rel}", actual, e["bytes"], e["sha256"])
        shaders.append({"rel": rel, "want": e, "actual": actual, "ok": c["ok"], "detail": c["detail"]})
    out["shaders"] = {
        "count": len(shaders),
        "match": sum(1 for s in shaders if s["ok"]),
        "entries": shaders,
    }
    checks.append(
        check(
            "shaders:pins",
            all(s["ok"] for s in shaders),
            f"{sum(1 for s in shaders if s['ok'])}/{len(shaders)} shader blobs match declared pins",
        )
    )

    # 4) extras (321: 314 extra + 7 shader) explicit
    extra_stats = {"total": len(extras), "match": 0, "missing": [], "mismatch": []}
    for e in extras:
        rel = e["path"]
        actual = tree.get(rel)
        if actual is None:
            extra_stats["missing"].append(rel)
        elif actual["bytes"] == e["bytes"] and actual["sha256"] == e["sha256"]:
            extra_stats["match"] += 1
        else:
            extra_stats["mismatch"].append(
                {"rel": rel, "want": {"bytes": e["bytes"], "sha256": e["sha256"]}, "actual": actual}
            )
    extra_stats["total_bytes"] = sum(e["bytes"] for e in extras)
    extra_stats["ok"] = extra_stats["match"] == extra_stats["total"] and not extra_stats["mismatch"]
    out["extras"] = extra_stats
    checks.append(
        check(
            "extras:all",
            extra_stats["ok"],
            f"{extra_stats['match']}/{extra_stats['total']} extras match (bytes={extra_stats['total_bytes']}); "
            f"missing={len(extra_stats['missing'])} mismatched={len(extra_stats['mismatch'])}",
        )
    )

    # 5) toolchain samples (3)
    tcs = []
    for e in pins["toolchain_samples"]:
        actual = tree.get(e["path"])
        c = pin_check(f"toolchain:{e['path']}", actual, e["bytes"], e["sha256"])
        tcs.append({"path": e["path"], "want": e, "actual": actual, "ok": c["ok"], "detail": c["detail"]})
    out["toolchain_samples"] = {
        "count": len(tcs),
        "match": sum(1 for t in tcs if t["ok"]),
        "entries": tcs,
    }
    checks.append(
        check(
            "toolchain:samples",
            all(t["ok"] for t in tcs),
            f"{sum(1 for t in tcs if t['ok'])}/{len(tcs)} toolchain sample dependencies match",
        )
    )

    # 6) eboot + runtime path tokens
    eboot_pin = pins["package_report"]["app"]["eboot"]
    eboot_path = root / "eboot.bin"
    if eboot_path.exists():
        eb = eboot_path.read_bytes()
        scan = scan_eboot_tokens(eb)
        pin = pin_check("eboot:pin", {"bytes": len(eb), "sha256": scan["sha256"]},
                        eboot_pin["bytes"], eboot_pin["sha256"])
        clean_tokens_ok = (
            scan["clean_nul_delimited_app0_shader_token"]
            and not scan["bad_git_shader_path_present"]
            and scan["bad_git_prefix_count"] == 0
            and scan["drive_qualified_app0_shader_paths"] == 0
        )
        out["eboot"] = {
            "exists": True,
            "expected": eboot_pin,
            "bytes": len(eb),
            "sha256": scan["sha256"],
            "pin_ok": pin["ok"],
            "pin_detail": pin["detail"],
            "tokens": scan,
            "runtime_tokens_ok": clean_tokens_ok,
        }
        checks.append(check("eboot:pin", pin["ok"], pin["detail"]))
        checks.append(
            check(
                "eboot:runtime_paths",
                clean_tokens_ok,
                f"clean NUL-delimited /app0/assets/shaders={scan['clean_nul_delimited_app0_shader_token']} "
                f"bad Git prefix count={scan['bad_git_prefix_count']} "
                f"drive-qualified app0 paths={scan['drive_qualified_app0_shader_paths']} "
                f"movie manifest token={scan['movie_manifest_token_nul_delimited']}",
            )
        )
    else:
        out["eboot"] = None
        checks.append(check("eboot:pin", False, "eboot.bin missing"))
        checks.append(check("eboot:runtime_paths", False, "eboot.bin missing"))

    # 7) header entries (icon0 + param.sfo) are audited separately with audit_param_and_icon

    # 8) bundle manifest + packs + loose files
    bundle_checks = []
    manifest_path = root / "assets" / "manifest.json"
    bundle = {"manifest": None}
    if manifest_path.exists():
        mb = manifest_path.read_bytes()
        msha = sha256_bytes(mb)
        want_sha = fd["bundle_manifest_sha256"]
        bundle["manifest"] = {"bytes": len(mb), "sha256": msha, "pin": want_sha, "pin_ok": msha == want_sha}
        bundle_checks.append(
            check(
                "bundle:manifest_pin",
                msha == want_sha,
                f"assets/manifest.json sha256={msha} ({len(mb)} B) declared={want_sha}",
            )
        )
        mf = json.loads(mb.decode("utf-8"))
        bundle["schema"] = mf.get("schema")
        bundle["build_id"] = mf.get("build_id")
        bundle["game_id"] = mf.get("game_id")
        bundle["asset_root"] = mf.get("asset_root")
        bundle["counts"] = {
            "packs": len(mf.get("packs", [])),
            "entries": len(mf.get("entries", [])),
            "packed_entries": sum(1 for e in mf.get("entries", []) if e.get("storage") == "pack"),
            "loose_entries": sum(1 for e in mf.get("entries", []) if e.get("storage") == "loose"),
        }
        bundle["total_pack_bytes"] = sum(p["bytes"] for p in mf.get("packs", []))
        bundle["total_loose_bytes"] = sum(
            e["bytes"] if "bytes" in e else e.get("size", 0)
            for e in mf.get("entries", [])
            if e.get("storage") == "loose"
        )
        counts = pins["package_report"]["bundle"]["counts"]
        bundle_checks.append(
            check(
                "bundle:manifest_counts",
                bundle["counts"]["packs"] == counts["packs"] == 10
                and bundle["counts"]["entries"] == counts["entries"] == 2681
                and bundle["counts"]["packed_entries"] == counts["packed_entries"] == 2596
                and bundle["counts"]["loose_entries"] == counts["loose_entries"] == 85
                and bundle["schema"] == "dg.asset-manifest/1"
                and bundle["build_id"] == "game-bundle-v2",
                f"parsed={bundle['counts']} declared={counts} schema={bundle['schema']} build_id={bundle['build_id']}",
            )
        )
        # packs vs manifest + staging pack pins
        packs_ok = 0
        pack_rows = []
        for p in mf.get("packs", []):
            rel = "assets/" + p["path"]
            actual = tree.get(rel)
            staging_pin = staging.get(rel)
            ok = (
                actual is not None
                and actual["bytes"] == p["bytes"]
                and actual["sha256"] == p["sha256"]
                and staging_pin is not None
                and staging_pin["bytes"] == p["bytes"]
                and staging_pin["sha256"] == p["sha256"]
            )
            packs_ok += 1 if ok else 0
            pack_rows.append(
                {
                    "rel": rel,
                    "bytes": p["bytes"],
                    "sha256": p["sha256"],
                    "actual": actual,
                    "staging_pin": bool(staging_pin),
                    "ok": ok,
                }
            )
        bundle["packs"] = {"count": len(pack_rows), "ok": packs_ok, "entries": pack_rows}
        bundle_checks.append(
            check(
                "bundle:packs",
                packs_ok == len(mf.get("packs", [])) == 10,
                f"{packs_ok}/{len(mf.get('packs', []))} pack files match manifest + staging pins; "
                f"pack_bytes={bundle['total_pack_bytes']}",
            )
        )
        # loose entries vs manifest + staging + actual file
        loose_ok = 0
        loose_rows = []
        for e in mf.get("entries", []):
            if e.get("storage") != "loose":
                continue
            rel = "assets/" + e["path"]
            actual = tree.get(rel)
            staging_pin = staging.get(rel)
            ok = (
                actual is not None
                and staging_pin is not None
                and actual["bytes"] == staging_pin["bytes"]
                and actual["sha256"] == staging_pin["sha256"]
                and actual["bytes"] == e.get("bytes", e.get("size"))
                and actual["sha256"] == e.get("sha256")
            )
            loose_ok += 1 if ok else 0
            loose_rows.append({"rel": rel, "ok": ok, "actual": actual, "entry": e})
        bundle["loose"] = {"count": len(loose_rows), "ok": loose_ok, "entries": loose_rows}
        bundle_checks.append(
            check(
                "bundle:loose",
                loose_ok == len(loose_rows) == 85,
                f"{loose_ok}/{len(loose_rows)} loose entries present in assets/video and match "
                "manifest + staging pins; total_loose_bytes="
                f"{sum((r['actual'] or {}).get('bytes', 0) for r in loose_rows)}",
            )
        )
        # entries storage counts and unique paths
        paths = [e.get("path") for e in mf.get("entries", [])]
        bundle["entries_unique_paths"] = len(set(paths)) == len(paths)
        bundle_checks.append(
            check(
                "bundle:entries_unique",
                bundle["entries_unique_paths"],
                f"unique_paths={len(set(paths))} entries={len(paths)}",
            )
        )
    else:
        bundle_checks.append(check("bundle:manifest_pin", False, "assets/manifest.json missing"))
    bundle["checks"] = bundle_checks
    bundle["failures"] = [c for c in bundle_checks if not c["ok"]]
    out["bundle"] = bundle
    checks.extend(bundle_checks)

    # 9) movies: three manifest copies + 85 outputs x2 locations
    manifest_rels = [
        p
        for p in sorted(set(tree))
        if p.endswith("prepared_movies_manifest.json")
    ]
    want_mf_sha = fd["prepared_movies_manifest_sha256"]
    mf_copies = []
    parsed_final_mf = None
    for rel in manifest_rels:
        active = tree[rel]
        b = (root / rel).read_bytes()
        mf = json.loads(b.decode("utf-8"))
        sem = movie_manifest_semantics(mf)
        mf_copies.append(
            {
                "rel": rel,
                "bytes": active["bytes"],
                "sha256": active["sha256"],
                "matches_declared_pin": active["sha256"] == want_mf_sha,
                "policy": mf.get("policy"),
                "summary_actions": mf.get("summary", {}).get("actions"),
                "output_bytes": mf.get("summary", {}).get("output_bytes"),
                "semantics": sem,
            }
        )
        if rel == "assets/prepared_movies_manifest.json":
            parsed_final_mf = mf
    # find any manifest copy that matches declared final pin for cross-checking payload
    declared_mf = None
    for rel in manifest_rels:
        b = (root / rel).read_bytes()
        if sha256_bytes(b) == want_mf_sha:
            declared_mf = json.loads(b.decode("utf-8"))
            break

    # actual media files: 85 in movies/ and 85 in assets/video/
    movie_dir = sorted(
        p for p in tree if re.match(r"^movies/movie_\d+\.mp4$", p)
    )
    av_dir = sorted(
        p for p in tree if re.match(r"^assets/video/movie_\d+\.mp4$", p)
    )
    movies_check = {
        "manifest_copies": mf_copies,
        "manifest_copy_count": len(mf_copies),
        "movies_dir_count": len(movie_dir),
        "assets_video_count": len(av_dir),
        "movies_total_bytes": sum(tree[p]["bytes"] for p in movie_dir),
        "assets_video_total_bytes": sum(tree[p]["bytes"] for p in av_dir),
        "copies_identical": all(
            p in tree and tree["movies/" + Path(p).name]["sha256"] == tree[p]["sha256"]
            for p in av_dir
        ),
    }
    # Manifest->actual output verification using the manifest present in this tree
    active_mf = None
    if "assets/prepared_movies_manifest.json" in tree:
        active_mf = json.loads((root / "assets/prepared_movies_manifest.json").read_text(encoding="utf-8"))
    out_matches = 0
    out_mismatch = []
    if active_mf:
        for v in active_mf.get("videos", []):
            rel = v.get("output_relpath") or f"movies/movie_{v['index']:02d}.mp4"
            actual = tree.get(rel)
            want = v.get("output", {})
            ok = (
                actual is not None
                and actual["bytes"] == want.get("bytes")
                and actual["sha256"] == want.get("sha256")
            )
            if ok:
                out_matches += 1
            else:
                out_mismatch.append(
                    {
                        "index": v.get("index"),
                        "rel": rel,
                        "action": v.get("action"),
                        "want": {"bytes": want.get("bytes"), "sha256": want.get("sha256")},
                        "actual": actual,
                    }
                )
    movies_check["active_manifest_policy"] = active_mf.get("policy") if active_mf else None
    movies_check["active_manifest_output_bytes_declared"] = (
        active_mf.get("summary", {}).get("output_bytes") if active_mf else None
    )
    movies_check["active_manifest_outputs_match_actual"] = out_matches
    movies_check["active_manifest_outputs_checked"] = len(active_mf.get("videos", [])) if active_mf else 0
    movies_check["active_manifest_output_mismatches_sample"] = out_mismatch[:5]
    movies_check["active_manifest_output_mismatch_count"] = len(out_mismatch)
    movies_check["active_manifest_semantics"] = (
        movie_manifest_semantics(active_mf) if active_mf else None
    )
    # Compare active manifest output hashes against declared final manifest output hashes (if any)
    if active_mf and declared_mf:
        same_outputs = 0
        for a, d in zip(
            sorted(active_mf.get("videos", []), key=lambda x: x["index"]),
            sorted(declared_mf.get("videos", []), key=lambda x: x["index"]),
        ):
            if a.get("output", {}).get("sha256") == d.get("output", {}).get("sha256"):
                same_outputs += 1
        movies_check["active_manifest_matches_declared_outputs_count"] = same_outputs
    else:
        movies_check["active_manifest_matches_declared_outputs_count"] = None
    movies_check["final_manifest"] = {
        "bytes": len((root / "assets/prepared_movies_manifest.json").read_bytes())
        if "assets/prepared_movies_manifest.json" in tree
        else None,
        "declared_pin_sha256": want_mf_sha,
    }

    # Checks for movies section
    movies_checks = []
    movies_checks.append(
        check(
            "movies:three_manifest_copies_pinned",
            len(mf_copies) == 3 and all(c["matches_declared_pin"] for c in mf_copies),
            f"copies={[(c['rel'], c['sha256'][:8], c['bytes'], c['matches_declared_pin']) for c in mf_copies]} "
            f"declared_pin={want_mf_sha}",
        )
    )
    movies_checks.append(
        check(
            "movies:manifest_uniform720_semantics",
            all(c["semantics"]["uniform720"] for c in mf_copies),
            f"policies={[c['policy'] for c in mf_copies]} "
            f"actions={[c['summary_actions'] for c in mf_copies]} "
            f"problems={[c['semantics']['problems'][:2] for c in mf_copies]}",
        )
    )
    movies_checks.append(
        check(
            "movies:outputs_match_active_manifest",
            active_mf is not None
            and out_matches == len(active_mf.get("videos", [])) == 85,
            f"{out_matches}/{len(active_mf.get('videos', [])) if active_mf else 0} manifest output "
            f"size+sha256 match movies/movie_NN.mp4; manifest policy="
            f"{active_mf.get('policy') if active_mf else None}; declared output_bytes="
            f"{active_mf.get('summary', {}).get('output_bytes') if active_mf else None} vs actual "
            f"{movies_check['movies_total_bytes']}",
        )
    )
    movies_checks.append(
        check(
            "movies:counts_and_copies",
            len(movie_dir) == 85
            and len(av_dir) == 85
            and movies_check["copies_identical"],
            f"movies/={len(movie_dir)} ({movies_check['movies_total_bytes']} B), "
            f"assets/video/={len(av_dir)} ({movies_check['assets_video_total_bytes']} B), "
            f"identical={movies_check['copies_identical']}",
        )
    )
    movies_check["checks"] = movies_checks
    movies_check["failures"] = [c for c in movies_checks if not c["ok"]]
    out["movies"] = movies_check
    checks.extend(movies_checks)

    # overall
    out["checks"] = checks
    out["failures"] = [c for c in checks if not c["ok"]]
    out["failure_count"] = len(out["failures"])
    out["tree_scan"] = tree
    return out


# --------------------------------------------------------------------------- #
# original game comparison
# --------------------------------------------------------------------------- #
def ffprobe_file(ffprobe: Path, path: Path) -> dict | None:
    try:
        r = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode != 0:
            return {"error": f"rc={r.returncode}", "stderr": r.stderr.strip()[:300]}
        d = json.loads(r.stdout)
        v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
        a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
        return {
            "width": v.get("width"),
            "height": v.get("height"),
            "codec": v.get("codec_name"),
            "profile": v.get("profile"),
            "level": v.get("level"),
            "pix_fmt": v.get("pix_fmt"),
            "nb_frames": int(v["nb_frames"]) if str(v.get("nb_frames", "")).isdigit() else None,
            "duration": float(d.get("format", {}).get("duration", 0) or 0),
            "has_audio": a is not None,
            "audio_codec": a.get("codec_name") if a else None,
        }
    except Exception as exc:
        return {"error": str(exc)}


def audit_original(args, final_tree_data: dict, interim_tree_data: dict, pins: dict) -> dict:
    fd = pins["final_delivery"]
    root = Path(args.final_extract)
    original_pak = Path(args.original_pak)
    original_exe = Path(args.original_exe) if args.original_exe else None
    out = {"checks": [], "failures": []}
    checks = out["checks"]

    # original files
    if original_exe and original_exe.exists():
        out["original_exe"] = {
            "path": str(original_exe),
            "bytes": original_exe.stat().st_size,
            "sha256": sha256_file(original_exe),
        }
    else:
        out["original_exe"] = None
    if not original_pak.exists():
        checks.append(check("original:pak_exists", False, f"missing {original_pak}"))
        out["failures"] = [c for c in checks if not c["ok"]]
        return out
    out["original_pak"] = {
        "path": str(original_pak),
        "bytes": original_pak.stat().st_size,
        "sha256": sha256_file(original_pak),
    }

    # inventory from shipped payload
    inv_b = (root / "analysis" / "video" / "video_inventory.json").read_bytes()
    inv = json.loads(inv_b.decode("utf-8"))
    out["shipped_video_inventory"] = {
        "rel": "analysis/video/video_inventory.json",
        "bytes": len(inv_b),
        "sha256": sha256_bytes(inv_b),
        "schema": inv.get("schema"),
        "source": inv.get("source", {}).get("pak"),
        "movie_count": len(inv.get("movies", [])),
        "total_bytes": sum(m["data_size"] for m in inv.get("movies", [])),
    }
    src = inv["source"]["pak"]
    checks.append(
        check(
            "original:pak_hash_vs_shipped_inventory",
            src["sha256"] == out["original_pak"]["sha256"]
            and src["size_bytes"] == out["original_pak"]["bytes"],
            f"inventory source pin={src['sha256']}/{src['size_bytes']} actual original pak="
            f"{out['original_pak']['sha256']}/{out['original_pak']['bytes']}",
        )
    )

    # 85 original movie entries: extract/read from pak, hash; compare to shipped inventory + manifests
    final_mf = json.loads(
        (root / "assets" / "prepared_movies_manifest.json").read_text(encoding="utf-8")
    )
    interim_root = Path(args.interim_extract)
    interim_mf = json.loads(
        (interim_root / "assets" / "prepared_movies_manifest.json").read_text(encoding="utf-8")
    )
    extraction_dir = Path(args.original_extract_dir) if args.original_extract_dir else None
    if extraction_dir:
        extraction_dir.mkdir(parents=True, exist_ok=True)
    movies = inv["movies"]
    final_by_name = {v["filename"]: v for v in final_mf["videos"]}
    rows = []
    pak_hash_ok = 0
    input_pin_ok = 0
    with open(original_pak, "rb") as pk:
        for i, m in enumerate(movies):
            pk.seek(m["data_offset"])
            data = pk.read(m["data_size"])
            got = sha256_bytes(data)
            is_ok = got == m["sha256"]
            pak_hash_ok += 1 if is_ok else 0
            fm = final_by_name.get(m["relative_path"].split("/")[-1])
            input_ok = (
                fm is not None
                and fm["input"]["sha256"] == got
                and fm["input"]["bytes"] == len(data)
            )
            input_pin_ok += 1 if input_ok else 0
            extracted_path = None
            if extraction_dir:
                op = extraction_dir / f"orig_{i:02d}_{m['relative_path'].split('/')[-1]}"
                if not (op.exists() and op.stat().st_size == len(data) and sha256_file(op) == got):
                    op.write_bytes(data)
                extracted_path = str(op)
            rows.append(
                {
                    "index": i,
                    "name": m["name"],
                    "relative_path": m["relative_path"],
                    "data_offset": m["data_offset"],
                    "data_size": m["data_size"],
                    "sha256": got,
                    "original_pak_hash_ok": is_ok,
                    "final_manifest_input_pin_ok": input_ok,
                    "extracted_path": extracted_path,
                }
            )
    out["original_movies"] = {
        "count": len(rows),
        "total_bytes": sum(r["data_size"] for r in rows),
        "pak_entry_hash_ok": pak_hash_ok,
        "final_manifest_input_pin_ok": input_pin_ok,
        "all_original_entries_match_inventory": pak_hash_ok == len(rows) == 85,
        "all_final_manifest_inputs_match_original_pak_bytes": input_pin_ok == len(rows) == 85,
        "rows": rows,
    }
    checks.append(
        check(
            "original:85_movie_entries_in_pak",
            pak_hash_ok == len(rows) == 85,
            f"{pak_hash_ok}/{len(rows)} original pak movie entry data ranges hash to inventory sha256; "
            f"total_bytes={out['original_movies']['total_bytes']}",
        )
    )
    checks.append(
        check(
            "original:final_manifest_inputs_match_original_bytes",
            input_pin_ok == len(rows) == 85,
            f"{input_pin_ok}/{len(rows)} final prepared-movies manifest input sha256+bytes match "
            "the original pak bytes",
        )
    )

    # final vs interim manifest vs actual payload
    interim_output_match = 0
    interim_mismatch_actions = {}
    interim_mismatch_sample = []
    for v in interim_mf["videos"]:
        rel = v.get("output_relpath") or f"movies/movie_{v['index']:02d}.mp4"
        actual = final_tree_data["tree_scan"].get(rel)
        ok = bool(
            actual
            and actual["sha256"] == v.get("output", {}).get("sha256")
            and actual["bytes"] == v.get("output", {}).get("bytes")
        )
        if ok:
            interim_output_match += 1
        else:
            act = v.get("action")
            interim_mismatch_actions[act] = interim_mismatch_actions.get(act, 0) + 1
            if len(interim_mismatch_sample) < 5:
                interim_mismatch_sample.append(
                    {
                        "index": v.get("index"),
                        "action": act,
                        "manifest_output": v.get("output", {}),
                        "actual": actual,
                    }
                )
    interim_declared_bytes = interim_mf.get("summary", {}).get("output_bytes")
    actual_movie_bytes = final_tree_data["movies"]["movies_total_bytes"]
    interim_stale_detected = (
        interim_mf.get("policy") != "uniform720"
        and interim_output_match < len(interim_mf["videos"])
        and interim_declared_bytes != actual_movie_bytes
    )
    out["interim_manifest_vs_payload"] = {
        "manifest_sha256": sha256_file(
            Path(args.interim_extract) / "assets" / "prepared_movies_manifest.json"
        ),
        "manifest_policy": interim_mf.get("policy"),
        "summary_actions": interim_mf.get("summary", {}).get("actions"),
        "declared_output_bytes": interim_declared_bytes,
        "actual_payload_movies_bytes": actual_movie_bytes,
        "output_hash_matches_actual": interim_output_match,
        "output_hash_mismatches_actual": len(interim_mf["videos"]) - interim_output_match,
        "outputs_checked": len(interim_mf["videos"]),
        "mismatched_by_action": interim_mismatch_actions,
        "mismatched_indices_sample": interim_mismatch_sample,
        "stale_manifest_detected": interim_stale_detected,
        "output_resolutions_declared": interim_mf.get("summary", {}).get("output_resolutions"),
        "actions_declared": interim_mf.get("summary", {}).get("actions"),
    }
    checks.append(
        check(
            "original:interim_manifest_stale_detected",
            interim_stale_detected,
            f"interim (6c411665) manifest {sha256_file(Path(args.interim_extract)/'assets'/'prepared_movies_manifest.json')[:8]} "
            f"policy={interim_mf.get('policy')} actions={interim_mf.get('summary', {}).get('actions')}; "
            f"output hashes match actual payload {interim_output_match}/{len(interim_mf['videos'])} "
            f"({len(interim_mf['videos'])-interim_output_match} mismatch: {interim_mismatch_actions}); "
            f"declared output_bytes={interim_declared_bytes} vs actual {actual_movie_bytes} "
            "(STALE action-policy manifest does not describe the shipped uniform720 payload)",
        )
    )

    # final manifest pack digest
    sem = movie_manifest_semantics(final_mf)
    checks.append(
        check(
            "original:final_manifest_pack_digest",
            sem["uniform720"]
            and sem["pack_digest_recomputed"] == sem["pack_digest_declared"],
            f"policy={sem['policy']} actions={sem['summary_actions']} "
            f"recomputed_pack_digest={sem['pack_digest_recomputed']} declared={sem['pack_digest_declared']}",
        )
    )

    # ffprobe comparisons (if tool provided)
    ffprobe = Path(args.ffprobe) if args.ffprobe else None
    if ffprobe and ffprobe.exists():
        out["ffprobe"] = {
            "path": str(ffprobe),
            "bytes": ffprobe.stat().st_size,
            "sha256": sha256_file(ffprobe),
        }
        port_rows = []
        port_bad = []
        for v in sorted(final_mf["videos"], key=lambda x: x["index"]):
            rel = v.get("output_relpath") or f"movies/movie_{v['index']:02d}.mp4"
            pr = ffprobe_file(ffprobe, root / rel)
            width = pr.get("width") if pr else None
            height = pr.get("height") if pr else None
            ok = (
                pr is not None
                and "error" not in pr
                and width == 1280
                and height == 720
                and pr.get("codec") == "h264"
            )
            if not ok:
                port_bad.append({"rel": rel, "probe": pr})
            port_rows.append(
                {
                    "index": v["index"],
                    "rel": rel,
                    "probe": pr,
                    "port_uniform720_ok": ok,
                    "duration_delta_vs_original": None,
                }
            )
        out["port_movies_probe"] = {
            "count": len(port_rows),
            "uniform720_ok": sum(1 for r in port_rows if r["port_uniform720_ok"]),
            "bad": port_bad,
            "resolutions": sorted({f"{r['probe'].get('width')}x{r['probe'].get('height')}" for r in port_rows if r["probe"]}),
            "profiles": sorted({str(r['probe'].get('profile')) for r in port_rows if r["probe"]}),
            "rows": port_rows,
        }
        checks.append(
            check(
                "original:port_85_movies_1280x720_h264",
                len(port_rows) == 85 and not port_bad,
                f"{sum(1 for r in port_rows if r['port_uniform720_ok'])}/{len(port_rows)} port movies "
                f"probed 1280x720 h264; resolutions={out['port_movies_probe']['resolutions']} "
                f"profiles={out['port_movies_probe']['profiles']} bad={port_bad[:2]}",
            )
        )
        orig_rows = []
        if extraction_dir and all(r.get("extracted_path") for r in rows):
            by_name = {r["relative_path"].split("/")[-1]: r for r in rows}
            orig_bad = []
            deltas = []
            for pr_row in port_rows:
                fname = final_mf["videos"][pr_row["index"]]["filename"]
                orow = by_name[fname]
                pr = ffprobe_file(ffprobe, Path(orow["extracted_path"]))
                orig_rows.append({"index": pr_row["index"], "filename": fname, "probe": pr})
                if not pr or "error" in pr:
                    orig_bad.append({"filename": fname, "probe": pr})
                    continue
                if pr_row["probe"] and "error" not in pr_row["probe"]:
                    delta = abs(pr_row["probe"]["duration"] - pr["duration"])
                    pr_row["duration_delta_vs_original"] = round(delta, 4)
                    deltas.append(delta)
            out["original_movies_probe"] = {
                "count": len(orig_rows),
                "bad": orig_bad,
                "resolutions": sorted({f"{r['probe'].get('width')}x{r['probe'].get('height')}" for r in orig_rows if r["probe"] and 'width' in r['probe']}),
                "profiles": sorted({str(r['probe'].get('profile')) for r in orig_rows if r["probe"]}),
                "max_duration_delta_s": round(max(deltas), 4) if deltas else None,
                "mean_duration_delta_s": round(sum(deltas) / len(deltas), 4) if deltas else None,
                "rows": orig_rows,
            }
            checks.append(
                check(
                    "original:original_85_movies_probed",
                    len(orig_rows) == 85 and not orig_bad,
                    f"{len(orig_rows)-len(orig_bad)}/{len(orig_rows)} original movies probed; "
                    f"resolutions={out['original_movies_probe']['resolutions']} "
                    f"profiles={out['original_movies_probe']['profiles']}",
                )
            )
            checks.append(
                check(
                    "original:duration_preserved_vs_original",
                    out["original_movies_probe"]["max_duration_delta_s"] is not None
                    and out["original_movies_probe"]["max_duration_delta_s"] <= 0.1,
                    f"max duration delta={out['original_movies_probe']['max_duration_delta_s']}s "
                    f"mean={out['original_movies_probe']['mean_duration_delta_s']}s "
                    "(tolerance 0.1s; port 1280x720 uniform transcode vs original mixed resolutions)",
                )
            )
        else:
            checks.append(
                check(
                    "original:original_85_movies_probed",
                    False,
                    "skipped: --original-extract-dir not provided",
                )
            )
    else:
        out["ffprobe"] = None
        checks.append(check("original:port_85_movies_1280x720_h264", False, "ffprobe not provided/found"))

    out["failures"] = [c for c in checks if not c["ok"]]
    out["checks"] = checks
    return out


# --------------------------------------------------------------------------- #
# markdown report
# --------------------------------------------------------------------------- #
def render_markdown(ev: dict) -> str:
    v = ev["verdict"]
    fd = ev["pins_snapshot"]["final_delivery"]
    f = ev["final"]
    i = ev["interim"]
    o = ev["original"]
    lines = []
    a = lines.append
    a("# P13-A — independent PKG pin / payload / original-provenance audit (agent-33)")
    a("")
    a(f"- Generated (UTC): `{ev['generated_utc']}`")
    a(f"- Tool: `{ev['tool']['relpath']}` sha256 `{ev['tool']['sha256']}`")
    a(f"- Schema: `{ev['schema']}`")
    a("")
    a("## Verdict")
    a("")
    a(f"- Final artifact pin audit: **{v['final_artifact_pins']}** "
      f"(artifact checks {f['summary']['artifact_checks_passed']}/{f['summary']['artifact_checks_total']} pass, "
      f"pin failures {f['summary']['artifact_pin_failures']}; all checks incl. metadata claims "
      f"{f['summary']['checks_passed']}/{f['summary']['checks_total']} pass)")
    a(f"- Final original-vs-port provenance: **{v['original_comparison']}**")
    a(f"- Interim crash package: **{v['interim_findings']}** "
      f"(identity matches reported crash PKG 6c411665: {i['pkg'].get('identity_matches_known_crash_interim')})")
    a(f"- P13-A overall status: **{v['p13a_status']}**")
    a(f"- Release-ready claim: **{'YES' if v['release_ready'] else 'NO'}** — {v['release_ready_reason']}")
    a("")
    a("### Caveats / blockers")
    a("")
    for c in v["caveats"]:
        a(f"- {c}")
    a("")
    a("## Declared identity")
    a("")
    a(f"- Canonical final PKG: `{fd['filename']}` — {fd['bytes']} B, sha256 `{fd['sha256']}`, md5 `{fd['md5']}`, magic `{fd['magic']}`")
    a(f"- Declared label: `{fd['label']}`; release tag `{fd['release_tag']}`; source_commit `{fd['source_commit']}`")
    a(f"- Declared ELF sha256 `{fd['embedded_elf_sha256']}` ({fd['embedded_elf_bytes']} B); OELF sha256 `{fd['embedded_oelf_sha256']}`")
    a(f"- Prepared movies manifest pin `{fd['prepared_movies_manifest_sha256']}`; bundle manifest pin `{fd['bundle_manifest_sha256']}`")
    a(f"- Declared metadata files: " + "; ".join(
        f"`{k}` {m['bytes']} B `{m['sha256'][:16]}…`"
        for k, m in ev["pins_snapshot"]["declared_metadata_files"].items()
    ))
    a("")
    a("## Final PKG audit (`{0}`)".format(f["pkg"]["filename"]))
    a("")
    a("| Item | Result | Evidence |")
    a("|---|---|---|")
    a(f"| PKG bytes/sha256/md5/magic | {'PASS' if f['pkg']['pin_ok'] else 'FAIL'} | "
      f"{f['pkg']['bytes']} B / `{f['pkg']['sha256']}` / `{f['pkg']['md5']}` / `{f['pkg']['magic']}`; "
      f"single-file={f['pkg']['single_file']['ok']} |")
    a(f"| PkgTool validate | {'PASS' if f['pkgtool']['validate']['parsed']['ok_lines']==28 and f['pkgtool']['validate']['parsed']['fail_lines']==0 else 'FAIL'} | "
      f"{f['pkgtool']['validate'].get('parsed', {}).get('ok_lines')} OK / "
      f"{f['pkgtool']['validate'].get('parsed', {}).get('fail_lines')} FAIL (structural PKG hashes/signatures) |")
    a(f"| PkgTool listentries | {'PASS' if f['pkgtool']['listentries']['parsed']['entry_count']==14 else 'FAIL'} | "
      f"{f['pkgtool']['listentries']['parsed']['entry_count']} header entries incl. PARAM_SFO + ICON0_PNG |")
    a(f"| Extracted tree | {f['tree']['files']} files / {f['tree']['total_bytes']} B | staging {f['tree']['staging_audit']['matched']}/{f['tree']['staging_audit']['expected_uroot_entries_excluding_header']} pinned entries match |")
    a(f"| Boot pins | {f['tree']['boot_pins']['present_and_match']}/3 | " +
      "; ".join(f"`{b['rel']}` {b['actual']['sha256'][:12]}…" if b['actual'] else f"`{b['rel']}` MISSING" for b in f['tree']['boot_pins']['entries']) + " |")
    a(f"| Shaders | {f['tree']['shaders']['match']}/7 | " +
      ", ".join(f"`{s['rel'].split('/')[-1]}` {s['actual']['bytes']}" for s in f['tree']['shaders']['entries'] if s['actual']) + " |")
    a(f"| Extras | {f['tree']['extras']['match']}/{f['tree']['extras']['total']} | {f['tree']['extras']['total_bytes']} B; 314 extra + 7 shader |")
    a(f"| EBoot | {'PASS' if f['tree']['eboot']['pin_ok'] else 'FAIL'} | {f['tree']['eboot']['bytes']} B `{f['tree']['eboot']['sha256']}`; clean NUL token={f['tree']['eboot']['tokens']['clean_nul_delimited_app0_shader_token']}, bad Git prefix={f['tree']['eboot']['tokens']['bad_git_prefix_count']} |")
    a(f"| Bundle manifest/packs/loose | {'PASS' if not f['tree']['bundle']['failures'] else 'FAIL'} | "
      f"`assets/manifest.json` {f['tree']['bundle']['manifest']['sha256']}; "
      f"packs {f['tree']['bundle']['packs']['ok']}/10, entries {f['tree']['bundle']['counts']['entries']} "
      f"(packed {f['tree']['bundle']['counts']['packed_entries']}, loose {f['tree']['bundle']['loose']['ok']}/85) |")
    a(f"| Prepared movies manifests | {'PASS' if all(c['ok'] for c in f['tree']['movies']['checks']) else 'FAIL'} | 3 copies `{f['tree']['movies']['manifest_copies'][0]['sha256'][:12]}…` "
      f"{f['tree']['movies']['manifest_copies'][0]['bytes']} B policy=`{f['tree']['movies']['manifest_copies'][0]['policy']}`, outputs match active manifest "
      f"{f['tree']['movies']['active_manifest_outputs_match_actual']}/85 |")
    a(f"| SFO labels | {'PASS' if not f['header']['failures'] else 'FAIL'} | "
      f"CONTENT_ID=`{f['header']['param_sfo']['fields'].get('CONTENT_ID')}`, TITLE=`{f['header']['param_sfo']['fields'].get('TITLE')}`, "
      f"TITLE_ID=`{f['header']['param_sfo']['fields'].get('TITLE_ID')}`, VERSION=`{f['header']['param_sfo']['fields'].get('VERSION')}`; "
      f"icon0 `{f['header']['icon0']['sha256'][:12]}…`; post-pack SFO {f['header']['param_sfo']['bytes']} B "
      f"vs pre-pack staging {f['header']['pre_pack_sfo_staging']['bytes']} B (PkgTool rewrite={f['header']['sfo_rewritten_by_pkgtool']}) |")
    a("")
    a("Staging byte reconciliation: " + json.dumps(f['tree']['staging_audit']['byte_reconciliation']))
    a("")
    a("## Interim crash package audit (`{0}`)".format(i["pkg"]["filename"]))
    a("")
    a(f"- Observed: {i['pkg']['bytes']} B, sha256 `{i['pkg']['sha256']}`, md5 `{i['pkg']['md5']}`, magic `{i['pkg']['magic']}`")
    a(f"- Identity equals reported user-crash interim package: **{i['pkg'].get('identity_matches_known_crash_interim')}**")
    a(f"- PkgTool validate: {i['pkgtool']['validate']['parsed']['ok_lines']} OK / {i['pkgtool']['validate']['parsed']['fail_lines']} FAIL "
      "(structurally valid PKG; rejection is due to stale/mismatched payload, not corrupt header hashes)")
    a(f"- Tree: {i['tree']['files']} files / {i['tree']['total_bytes']} B; boot pins {i['tree']['boot_pins']['present_and_match']}/3; "
      f"extras {i['tree']['extras']['match']}/{i['tree']['extras']['total']}; "
      f"staging entries {i['tree']['staging_audit']['matched']}/{i['tree']['staging_audit']['expected_uroot_entries_excluding_header']}")
    a(f"- Manifests in tree: {[(c['rel'], c['sha256'][:8], c['bytes'], c['policy'], c['summary_actions']) for c in i['tree']['movies']['manifest_copies']]}")
    a(f"- Interim manifest output hashes match shipped payload: {i['tree']['movies']['active_manifest_outputs_match_actual']}/85 "
      f"(mismatch {i['tree']['movies']['active_manifest_output_mismatch_count']}/85: "
      f"{o['interim_manifest_vs_payload']['mismatched_by_action']}); "
      f"declared output_bytes={i['tree']['movies']['active_manifest_output_bytes_declared']} vs actual {i['tree']['movies']['movies_total_bytes']}")
    a(f"- EBoot: {i['tree']['eboot']['bytes']} B `{i['tree']['eboot']['sha256']}`; clean NUL token={i['tree']['eboot']['tokens']['clean_nul_delimited_app0_shader_token']}, "
      f"bad Git shader path={i['tree']['eboot']['tokens']['bad_git_shader_path_present']} (`C:/Program Files/Git/app0/assets/shaders`)")
    a("")
    a("### Final vs interim tree diff")
    a("")
    d = ev["diff"]
    a(f"- Only in final ({len(d['only_a'])}): " + ", ".join(f"`{k}` ({v['sha256'][:12]}…, {v['bytes']} B)" for k, v in d["only_a"].items()))
    a(f"- Only in interim ({len(d['only_b'])}): " + (", ".join(d["only_b"]) or "none"))
    a(f"- Changed ({len(d['changed'])}):")
    for k, vv in d["changed"].items():
        a(f"  - `{k}`: final {vv['a']['bytes']} B `{vv['a']['sha256'][:12]}…` → interim {vv['b']['bytes']} B `{vv['b']['sha256'][:12]}…`")
    a("")
    a("## Original-vs-port provenance")
    a("")
    op = o.get("original_pak", {})
    a(f"- Original exe: {o['original_exe']['bytes']} B `{o['original_exe']['sha256']}` (`{Path(o['original_exe']['path']).name}`)")
    a(f"- Original pak: {op.get('bytes')} B `{op.get('sha256')}` — shipped `video_inventory.json` source pin matches: "
      f"{next(c['ok'] for c in o['checks'] if c['id']=='original:pak_hash_vs_shipped_inventory')}")
    a(f"- Original movie entries verified from pak bytes: {o['original_movies']['pak_entry_hash_ok']}/85 "
      f"({o['original_movies']['total_bytes']} B); final manifest inputs match original bytes: "
      f"{o['original_movies']['final_manifest_input_pin_ok']}/85")
    if o.get("port_movies_probe"):
        a(f"- Port movies (ffprobe): {o['port_movies_probe']['uniform720_ok']}/85 = 1280x720 h264; "
          f"profiles={o['port_movies_probe']['profiles']}")
    if o.get("original_movies_probe"):
        a(f"- Original movies (ffprobe): {o['original_movies_probe']['count']} probed; "
          f"resolutions={o['original_movies_probe']['resolutions']}; profiles={o['original_movies_probe']['profiles']}; "
          f"max duration delta={o['original_movies_probe']['max_duration_delta_s']}s")
    a(f"- Final prepared manifest pack digest: `{o['final_manifest_pack_digest'] if 'final_manifest_pack_digest' in o else ev['final']['tree']['movies']['checks'][2]['detail']}`")
    a("")
    a("## Metadata / repo claims audit")
    a("")
    for c in ev["metadata_audit"]["checks"]:
        if not c["ok"]:
            a(f"- FAIL `{c['id']}`: {c['detail']}")
    for an in ev["metadata_audit"]["anomalies"]:
        a(f"- Note: {an}")
    if ev.get("repo_trees"):
        a("")
        a("| Repo tree | HEAD | contains 5ad3c14a | tracked movies manifest |")
        a("|---|---|---|---|")
        for r in ev["repo_trees"]["repo_trees"]:
            tm = r.get("tracked_prepared_movies_manifest", {})
            a(f"| {r['label']} | `{str(r.get('head','?'))[:12]}` | {r.get('contains_source_commit_5ad3c14a')} | "
              f"`{str(tm.get('sha256','?'))[:12]}` {tm.get('bytes','?')} B policy={tm.get('policy')} matches shipped={tm.get('matches_shipped_pin_370f53cf')} |")
        for fmsg in ev["repo_trees"]["failures"]:
            a(f"- Repository finding: {fmsg}")
    a("")
    a("## Inputs pinned by this audit")
    a("")
    for k, v in ev["inputs"].items():
        if isinstance(v, dict) and "sha256" in v:
            a(f"- {k}: `{v.get('path')}` — {v.get('bytes')} B `{v['sha256']}`")
    a("")
    a("Full structured evidence (all checks, 321 extra pins, 85 movie rows, 423 staging entries): `pkg_audit_agent33.json`.")
    a("")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--final-pkg", required=True)
    ap.add_argument("--final-extract", required=True)
    ap.add_argument("--interim-pkg", required=True)
    ap.add_argument("--interim-extract", required=True)
    ap.add_argument("--declared-dir", required=True)
    ap.add_argument("--final-delivery", required=True)
    ap.add_argument("--shader-manifest")
    ap.add_argument("--bundle-reference")
    ap.add_argument("--final-param-sfo")
    ap.add_argument("--final-icon0")
    ap.add_argument("--interim-param-sfo")
    ap.add_argument("--interim-icon0")
    ap.add_argument("--final-logs-dir")
    ap.add_argument("--interim-logs-dir")
    ap.add_argument("--copy-logs-to")
    ap.add_argument("--original-pak", required=True)
    ap.add_argument("--original-exe")
    ap.add_argument("--original-extract-dir")
    ap.add_argument("--ffprobe")
    ap.add_argument("--repo-tree", action="append", default=[],
                    help="LABEL=PATH git worktree to audit (tracked defaults/ancestry)")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--md-out", required=True)
    args = ap.parse_args(argv)

    meta = load_declared_metadata(Path(args.declared_dir), Path(args.final_delivery))
    pins = build_pins_snapshot(meta)
    fd = pins["final_delivery"]
    repo_trees = []
    for item in args.repo_tree:
        label, path = item.split("=", 1)
        repo_trees.append((label, path))

    logs_dst = Path(args.copy_logs_to) if args.copy_logs_to else None
    pkgtool_logs = {
        "final": load_pkgtool_logs(
            Path(args.final_logs_dir) if args.final_logs_dir else None, logs_dst, "final"
        ),
        "interim": load_pkgtool_logs(
            Path(args.interim_logs_dir) if args.interim_logs_dir else None, logs_dst, "interim"
        ),
    }

    final_pkg = audit_pkg_file(Path(args.final_pkg), pins, "final")
    interim_pkg = audit_pkg_file(Path(args.interim_pkg), pins, "interim")
    final_tree = audit_tree(Path(args.final_extract), pins, "final")
    interim_tree = audit_tree(Path(args.interim_extract), pins, "interim")

    final_header = audit_param_and_icon(
        pins, "final",
        Path(args.final_param_sfo) if args.final_param_sfo else None,
        Path(args.final_icon0) if args.final_icon0 else None,
    )
    interim_header = audit_param_and_icon(
        pins, "interim",
        Path(args.interim_param_sfo) if args.interim_param_sfo else None,
        Path(args.interim_icon0) if args.interim_icon0 else None,
    )

    metadata_audit = audit_metadata(meta, args, final_tree, interim_tree)
    # optional bundle reference file pin
    if args.bundle_reference:
        bp = Path(args.bundle_reference)
        if bp.exists():
            bsha = sha256_file(bp)
            metadata_audit["bundle_reference"] = {
                "path": str(bp),
                "bytes": bp.stat().st_size,
                "sha256": bsha,
                "declared_pin": fd.get("bundle_reference_file_sha256"),
                "ok": bsha == fd.get("bundle_reference_file_sha256"),
            }
            metadata_audit["checks"].append(
                check(
                    "metadata:bundle_reference_file",
                    bsha == fd.get("bundle_reference_file_sha256"),
                    f"sha256={bsha} declared={fd.get('bundle_reference_file_sha256')}",
                )
            )
    repo_trees_result = audit_repo_trees(meta, repo_trees, final_tree, interim_tree)
    final_scan = final_tree["tree_scan"]
    interim_scan = interim_tree["tree_scan"]
    diff = diff_tree_maps(final_scan, interim_scan)
    final_tree.pop("tree_scan")
    interim_tree.pop("tree_scan")
    original = audit_original(
        args, {"tree_scan": final_scan, **final_tree}, interim_tree, pins
    )

    # PkgTool log checks into final/interim checks
    pkgtool_checks = {"final": [], "interim": []}
    for tag, plogs, tree_res, pkg_res in [
        ("final", pkgtool_logs["final"], final_tree, final_pkg),
        ("interim", pkgtool_logs["interim"], interim_tree, interim_pkg),
    ]:
        if plogs:
            val = plogs.get("validate", {})
            le = plogs.get("listentries", {})
            if val.get("exists"):
                p = val["parsed"]
                pkgtool_checks[tag].append(
                    check(
                        f"pkgtool:{tag}:validate",
                        p["ok_lines"] == 28 and p["fail_lines"] == 0,
                        f"ok={p['ok_lines']} fail={p['fail_lines']} warn={p['warn_lines']}",
                    )
                )
            if le.get("exists"):
                p = le["parsed"]
                pkgtool_checks[tag].append(
                    check(
                        f"pkgtool:{tag}:listentries",
                        p["entry_count"] == 14,
                        f"entries={p['entry_count']}",
                    )
                )
    # Header audit failures merged into tree result
    final_header_failures = final_header["failures"]
    interim_header_failures = interim_header["failures"]

    # Final combined checks
    artifact_checks = (
        final_pkg["checks"]
        + final_tree["checks"]
        + final_header["checks"]
        + pkgtool_checks["final"]
    )
    metadata_checks = list(metadata_audit["checks"])
    final_checks = artifact_checks + metadata_checks
    final_failures = [c for c in final_checks if not c["ok"]]
    # Metadata checks include known-claim audit failures (tracked repo, build-info etc.)
    # Distinguish artifact-pin failures from repository/metadata-claim findings.
    claim_ids = {
        "build_info:pkg_report_sha256_is_package_report_hash",
        "shader_manifest:crlf_pin",
    }
    repo_claim_fail_ids = set()
    for c in metadata_audit["checks"]:
        if not c["ok"] and c["id"] not in claim_ids and not c["id"].startswith("sha256sums:"):
            # For example bundle reference mismatch etc. Keep claim checks visible; treat as claim failure.
            repo_claim_fail_ids.add(c["id"])
    artifact_pin_failure_ids = [
        c for c in final_pkg["failures"] + final_tree["failures"] + final_header["failures"]
    ] + [c for c in pkgtool_checks["final"] if not c["ok"]]
    artifact_pin_failures = (
        final_pkg["failures"]
        + final_tree["failures"]
        + final_header["failures"]
        + [c for c in pkgtool_checks["final"] if not c["ok"]]
    )

    final_ok = len(artifact_pin_failures) == 0
    interim_pkg_failures = interim_pkg["failures"]
    interim_tree_failures = interim_tree["failures"]
    interim_header_failures = interim_header["failures"]
    interim_mismatch_count = (
        len(interim_pkg_failures)
        + len(interim_tree_failures)
        + len(interim_header_failures)
    )
    interim_rejected = (
        bool(interim_pkg.get("identity_matches_known_crash_interim"))
        and len(interim_pkg_failures) > 0
        and len(interim_tree_failures) > 0
    )
    original_ok = len(original["failures"]) == 0

    caveats = [
        "Embedded ELF (a1b86d9f…, 8,561,560 B) and OELF (8314eaeb…, 8,797,320 B) exact pins were NOT "
        "re-derived from the extracted PKG: PkgTool converts the ELF/OELF into the shipped eboot.bin "
        "(FSELF, 6,904,240 B 38ff5b9e…). The eboot pin itself matches declared metadata and the eboot "
        "contains a clean NUL-delimited /app0/assets/shaders token (1 embedded \\x7fELF magic). "
        "Clean-room/from-source ELF rebuild claims belong to other parity rows and were not re-run here.",
        "The canonical package was assembled from prebuilt inputs; reproduce.sh/build-info reference "
        "absolute build-host paths on dgps4-a30 (636 `C:/dgps4-a*` tokens in reproduce.sh) and ELF/OELF "
        "were built with compiler/linker/cmake=unused in build-info. Pins match, but this audit does not "
        "claim a from-source reproducible rebuild of the ELF/OELF.",
        "No PS4 hardware exists in this fleet: final package was extracted/validated on host only. "
        "Owner p93/p95 truth gate states 0/12 physical console gates PASS and release_ready=false; "
        "the interim crash root causes are fixed in the payload metadata/paths, but actual console "
        "install/boot/play verification of c1d9a22a remains BLOCKED/PENDING.",
        "Tracked repo defaults differ from the shipped payload: analysis/video/prepared_movies_manifest.json "
        "is stale 1df0c144/165,744 B (action policy) at main b2ebf335, p93 d8d0a25f and p95 a520f1f1, while "
        "the PKG payload ships uniform720 370f53cf/292,017 B. The PKG itself is correct; rebuilding from "
        "repo defaults would regress unless the manifest is fixed (tracked as a finding for P13-C).",
        "build-info.txt `pkg_report_sha256` mislabels the PKG hash (c1d9a22a…) as package-report hash; "
        "actual package-report.json sha256 is acecfb6f… (correctly pinned in SHA256SUMS.txt, "
        "release-manifest.json and final_delivery.package_report_sha256).",
        "PkgTool rewrites the 504 B pre-pack param.sfo (f8b6ad25…) into the 1,076 B header PARAM_SFO "
        "(f2d9feb3…, fields/identity match) and adds a 96 B sce_sys/keystone on extraction; this explains "
        "staging 423 files/2,762,861,862 B vs extracted 422 files/2,762,823,233 B (delta 38,629 = 504 + "
        "38,221 - 96). build-info `pkg_extract_checked_files=421` equals staging minus the 2 header entries.",
    ]

    verdict = {
        "p13a_row": "P13-A",
        "p13a_status": "PASS_WITH_CAVEATS" if (final_ok and original_ok and interim_rejected) else "FAIL",
        "final_artifact_pins": "PASS" if final_ok else "FAIL",
        "original_comparison": "PASS" if original_ok else "FAIL",
        "interim_findings": "MISMATCH_REJECTED" if interim_rejected else "UNEXPECTED",
        "release_ready": False,
        "release_ready_reason": (
            "owner p93/p95 final verdicts report BLOCKED/NOT_RELEASE_READY with 0/12 console gates PASS; "
            "this host-only pin audit verifies artifact identity/pins/provenance but cannot verify PS4 install/boot"
        ),
        "final_artifact_pin_failures": artifact_pin_failures,
        "metadata_claim_failures": [c for c in metadata_audit["checks"] if not c["ok"]]
        + [
            {"id": f"repo_trees:{i}", "ok": False, "detail": f}
            for i, f in enumerate(repo_trees_result["failures"])
        ],
        "original_failures": original["failures"],
        "interim_mismatch_count": interim_mismatch_count,
        "caveats": caveats,
    }

    # inputs summary
    tool_path = Path(__file__).resolve()
    inputs = {
        "final_pkg": pkg_digests(Path(args.final_pkg)),
        "interim_pkg": pkg_digests(Path(args.interim_pkg)),
        "original_pak": original.get("original_pak"),
        "original_exe": original.get("original_exe"),
        "final_param_sfo": final_header.get("param_sfo"),
        "final_icon0": final_header.get("icon0"),
        "interim_param_sfo": {
            k: v for k, v in (interim_header.get("param_sfo") or {}).items()
        },
        "interim_icon0": interim_header.get("icon0"),
    }

    ev = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "argv": sys.argv,
        "tool": {
            "relpath": "tools/ps4/par13/agent33/audit_pkg_pins_agent33.py",
            "path": str(tool_path),
            "sha256": sha256_file(tool_path),
            "bytes": tool_path.stat().st_size,
        },
        "inputs": inputs,
        "pins_snapshot": pins,
        "metadata_audit": metadata_audit,
        "repo_trees": repo_trees_result,
        "pkgtool_logs": pkgtool_logs,
        "final": {
            "pkg": final_pkg,
            "tree": final_tree,
            "header": final_header,
            "pkgtool": pkgtool_logs["final"],
            "checks": final_checks,
            "summary": {
                "checks_total": len(final_checks),
                "checks_passed": sum(1 for c in final_checks if c["ok"]),
                "failures": len(final_failures),
                "artifact_checks_total": len(artifact_checks),
                "artifact_checks_passed": sum(1 for c in artifact_checks if c["ok"]),
                "metadata_claim_checks_total": len(metadata_checks),
                "metadata_claim_checks_passed": sum(1 for c in metadata_checks if c["ok"]),
                "artifact_pin_failures": len(artifact_pin_failures),
            },
        },
        "interim": {
            "pkg": interim_pkg,
            "tree": interim_tree,
            "header": interim_header,
            "pkgtool": pkgtool_logs["interim"],
            "checks": interim_pkg["checks"]
            + interim_tree["checks"]
            + interim_header["checks"]
            + pkgtool_checks["interim"],
            "mismatch_count": interim_mismatch_count,
        },
        "diff": diff,
        "original": original,
        "verdict": verdict,
    }
    # expose pack digest for md renderer
    ev["original"]["final_manifest_pack_digest"] = next(
        (c["detail"] for c in original["checks"] if c["id"] == "original:final_manifest_pack_digest"), None
    )

    json_path = Path(args.json_out)
    md_path = Path(args.md_out)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(ev, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(ev), encoding="utf-8")

    print(json.dumps(
        {
            "schema": SCHEMA,
            "verdict": {
                "p13a_status": verdict["p13a_status"],
                "final_artifact_pins": verdict["final_artifact_pins"],
                "original_comparison": verdict["original_comparison"],
                "interim_findings": verdict["interim_findings"],
                "final_checks": f"{sum(1 for c in final_checks if c['ok'])}/{len(final_checks)}",
                "artifact_pin_failures": [c["id"] for c in artifact_pin_failures],
                "metadata_claim_failures": [c["id"] for c in verdict["metadata_claim_failures"]],
                "interim_mismatch_count": interim_mismatch_count,
                "original_failures": [c["id"] for c in original["failures"]],
            },
            "json_out": str(json_path),
            "md_out": str(md_path),
        },
        indent=2,
    ))
    return 0 if verdict["p13a_status"] == "PASS_WITH_CAVEATS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
