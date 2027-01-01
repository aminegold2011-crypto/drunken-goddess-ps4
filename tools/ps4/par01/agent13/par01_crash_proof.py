#!/usr/bin/env python3
"""par01 agent-13 crash-fix proof tool (row P01-B, independent slice).

Reproduces the user-reported interim TEST-ONLY package crash condition
(gofile izfkEH6A, PKG sha256 6c411665...) against the canonical package
(gofile mIkbc6ge, PKG sha256 c1d9a22a...) from freshly extracted /app0 uroots:

  * package bytes/sha256 + extracted-uroot inventory / tree diff
  * 3 boot pins, boot_config.json, assets manifest, prepared movie manifest
    copies (interim stale 1df0c144 vs canonical uniform720 370f53cf)
  * manifest-to-payload verification of all 85 movies on disk
  * eboot.bin static audit (sha256/bytes, clean /app0/assets/shaders token vs
    Git-mangled C:/Program Files/Git/app0/assets/shaders, decoder-OFF stubs)
  * dg_boot_slice_cli matrix: interim / canonical (+ any extra --uroot labels)
  * hardlink negative controls on canonical: minus all 3 boot pins, minus each
    pin singly, stale action-policy manifest swap, minus boot_config, minus
    WB_Boot layout
  * original-side compare: cooked DefaultEngine/DefaultGame.ini (GameDefaultMap
    Boot.Boot, 15 SupportedLanguages), original shipping exe hash/tokens
  * optional source checks (OpenH264 OFF default, metadata-only boot logo)

Usage:
  python par01_crash_proof.py \\
      --cli C:/dgps4-a13/work/par01_a13/build/bin/dg_boot_slice_cli.exe \\
      --work-dir D:/par01_a13/proof \\
      --pkg interim=D:/par01_a13/interim/TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg \\
      --pkg canonical=D:/par01_a13/canonical/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \\
      --uroot interim=D:/par01_a13/interim/extract/extract/uroot \\
      --uroot canonical=D:/par01_a13/canonical/extract/extract/uroot \\
      --orig-configs D:/par01_a13/orig_configs \\
      --orig-cache C:/dgps4-cache/original \\
      --source-root C:/dgps4-a13/work/par01_a13/cand \\
      --controls --json-out D:/par01_a13/proof/crash_proof.json

Exit code 0 only when every check passes.  Host-only proof: PS4 console
retesting is NOT claimed by this tool.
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
import time
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Pinned expectations (canonical c1d9a22a vs interim 6c411665, 2027-01-01)
# ---------------------------------------------------------------------------
SCHEMA = "dgps4.par01.agent13.crash_proof/1"

PKG_EXPECT: dict[str, dict[str, Any]] = {
    "interim": {
        "bytes": 2783248384,
        "sha256": "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191",
    },
    "canonical": {
        "bytes": 2784952320,
        "sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    },
}

UROOT_EXPECT: dict[str, dict[str, Any]] = {
    "interim": {"files": 419, "bytes": 2761293162},
    "canonical": {"files": 422, "bytes": 2762823233},
}

BOOT_PINS: dict[str, dict[str, Any]] = {
    "analysis/gameplay/blueprint_probe.json": {
        "bytes": 119926,
        "sha256": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    },
    "analysis/gameplay/extracted/event_scripts/title.json": {
        "bytes": 8457,
        "sha256": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    },
    "analysis/video/video_inventory.json": {
        "bytes": 491557,
        "sha256": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    },
}

BOOT_CONFIG = {
    "rel": "data/config/boot_config.json",
    "bytes": 43321,
    "sha256": "79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2",
}
ASSETS_MANIFEST = {
    "rel": "assets/manifest.json",
    "bytes": 1131680,
    "sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
}
MANIFEST_COPIES = [
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
]
MANIFEST_EXPECT = {
    "interim": {
        "sha256": "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab",
        "bytes": 165744,
        "policy": "action",
        "verified_count": 66,
        "mismatch_count": 19,
        "mismatch_by_action": {"copy": 18, "remux_faststart": 1},
        "pack_digest": "0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d",
        "output_resolutions": {"1280x720": 66, "1320x600": 1, "1920x1080": 18},
    },
    "canonical": {
        "sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
        "bytes": 292017,
        "policy": "uniform720",
        "verified_count": 85,
        "mismatch_count": 0,
        "mismatch_by_action": {},
        "pack_digest": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
        "output_resolutions": {"1280x720": 85},
    },
}
MOVIES_EXPECT = {
    "count": 85,
    "bytes": 118386369,
    "digest": "578fdd9c29ab9a2471ec0c4365452723fa94a299150d0f034410a365d4a61659",
    "digest_recipe": "sha256 over sorted ASCII lines 'rel\\tsize\\tsha256\\n' "
    "for movies/*.mp4 (rel = 'movies/<name>')",
}
LOGO_EXPECT = {
    "EN": {
        "filename": "T_PRERENDER_OP_EN.mp4",
        "input_bytes": 83715183,
        "input_sha256": "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423",
        "output_bytes": 20567661,
        "output_sha256": "6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05",
    },
    "JP": {
        "filename": "T_PRERENDER_OP_JP.mp4",
        "input_bytes": 83685215,
        "input_sha256": "d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57",
        "output_bytes": 20693764,
        "output_sha256": "a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974",
    },
    "SC": {
        "filename": "T_PRERENDER_OP_SC.mp4",
        "input_bytes": 53918832,
        "input_sha256": "a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a",
        "output_bytes": 20171956,
        "output_sha256": "bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a",
    },
}
EBOOT_EXPECT: dict[str, dict[str, Any]] = {
    "interim": {
        "bytes": 6372928,
        "sha256": "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f",
        "clean_standalone_shader_token": 0,
        "mangled_git_shader_token": 1,
        "program_files": 1,
    },
    "canonical": {
        "bytes": 6904240,
        "sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
        "clean_standalone_shader_token": 1,
        "mangled_git_shader_token": 0,
        "program_files": 0,
    },
}
DECODER_OFF_OPENH264 = b"OpenH264 software decode hook not compiled in this build"
DECODER_OFF_FFMPEG_PREFIX = b"FFmpeg software decode hook"
DECODER_OFF_FFMPEG_INTERIM = b"FFmpeg software decode hook not compiled in this build"
DECODER_OFF_FFMPEG_CANONICAL = (
    b"FFmpeg software decode hook is not compiled in this build "
    b"(FFmpeg development files were not found at configure time)"
)

RUN_EXPECT: dict[str, dict[str, Any]] = {
    "canonical": {
        "rc": 0,
        "ok": True,
        "reached_title": True,
        "final_phase": "title",
        "ticks": 2482,
        "trace_hash": "f476557f2ade1144",
        "assets_loaded": "12/12",
        "logo_played": True,
        "error_code": "",
        "trace_sha256": "1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb",
        "golden_sha256": "afe9dde26c261d5fe32ed5ec87fc9f96f17d1ee53dd8ea671b90be1d1e0243ab",
        "summary_sha256": "a6e33e15a562f6fef45a3b94d1469d91af6f354a4c3a6655c6b3cde44086be7a",
        "trace_lines": 35,
    },
    "interim": {
        "rc": 1,
        "ok": False,
        "reached_title": False,
        "final_phase": "error",
        "ticks": 1,
        "trace_hash": "8aa089cfd8f274bd",
        "assets_loaded": "0/12",
        "logo_played": False,
        "error_code": "AssetMissing",
        "error": "AssetMissing: missing asset: Boot.umap",
        "trace_sha256": "2d19630483d0700adc43689d5e7ee6f3a7e31b086e713eb62c7e99bcbbb2f3dd",
        "golden_sha256": "7b2f009dd6f3c5ce48deeeb88a3651e79b92bca16c262bea6d04defc8fc538a8",
        "trace_lines": 9,
    },
}

WB_BOOT_REL = "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json"

# Hardlink negative controls derived from the canonical uroot.
CONTROL_DEFS: list[dict[str, Any]] = [
    {"name": "missing_3_boot_pins", "remove": sorted(BOOT_PINS.keys())},
    {
        "name": "missing_blueprint_probe",
        "remove": ["analysis/gameplay/blueprint_probe.json"],
    },
    {
        "name": "missing_title_scripts",
        "remove": ["analysis/gameplay/extracted/event_scripts/title.json"],
    },
    {"name": "missing_video_inventory", "remove": ["analysis/video/video_inventory.json"]},
    {"name": "stale_action_movie_manifest", "replace_with_interim_manifest": True},
    {"name": "missing_boot_config", "remove": ["data/config/boot_config.json"]},
    {"name": "missing_wb_boot", "remove": [WB_BOOT_REL]},
]
CONTROL_EXPECT: dict[str, dict[str, Any]] = {
    "missing_3_boot_pins": {
        "rc": 1,
        "ticks": 1,
        "trace_hash": "8aa089cfd8f274bd",
        "error_code": "AssetMissing",
        "error": "AssetMissing: missing asset: Boot.umap",
        "trace_sha256": "2d19630483d0700adc43689d5e7ee6f3a7e31b086e713eb62c7e99bcbbb2f3dd",
        "golden_sha256": "7b2f009dd6f3c5ce48deeeb88a3651e79b92bca16c262bea6d04defc8fc538a8",
        "trace_lines": 9,
    },
    "missing_blueprint_probe": {
        "rc": 1,
        "ticks": 1,
        "trace_hash": "8aa089cfd8f274bd",
        "error_code": "AssetMissing",
        "error": "AssetMissing: missing asset: Boot.umap",
        "trace_sha256": "2d19630483d0700adc43689d5e7ee6f3a7e31b086e713eb62c7e99bcbbb2f3dd",
        "golden_sha256": "71bde1598febd55f808155ddd0306da13b4e53c26e385e26c086a23b1d45c914",
        "trace_lines": 9,
    },
    "missing_title_scripts": {
        "rc": 1,
        "ticks": 1,
        "trace_hash": "7a16c07247bdba74",
        "error_code": "AssetMissing",
        "error_contains": "CS_Title_NewGame",
        "trace_sha256": "ca531ebf58d8708f4dbdcd459c6b49cc5a41e9b90d46ed1f8192038065714bfb",
        "golden_sha256": "3efc9706fe2974cb2b9fe4d16a8beccdfd000b83b380754e9529913e54031716",
        "trace_lines": 9,
    },
    "missing_video_inventory": {
        "rc": 1,
        "error_code": "MediaPlaybackFailed",
        "error_contains": "video_inventory.json",
        "trace_lines": 26,
        "path_dependent": True,
    },
    "stale_action_movie_manifest": {
        "rc": 0,
        "ticks": 2482,
        "trace_hash": "f476557f2ade1144",
        "trace_sha256": "1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb",
        "golden_sha256": "afe9dde26c261d5fe32ed5ec87fc9f96f17d1ee53dd8ea671b90be1d1e0243ab",
        "trace_lines": 35,
        "manifest_mismatches": 19,
    },
    "missing_boot_config": {
        "rc": 1,
        "ticks": 0,
        "assets_loaded": "0/0",
        "final_phase": "",
        "trace_hash": "cbf29ce484222325",
        "error_contains": "boot config: load data/config/boot_config.json: cannot open file",
        "trace_lines": 0,
        "path_dependent": True,
    },
    "missing_wb_boot": {
        "rc": 1,
        "ticks": 1,
        "trace_hash": "7b5962f01915f97e",
        "assets_loaded": "0/12",
        "final_phase": "error",
        "error_code": "AssetMissing",
        "error": "AssetMissing: missing asset: WB_Boot",
        "trace_sha256": "0272029ac75eee8b5e9162806d760f87cc7164d9685b3774c7f41c7268412d75",
        "golden_sha256": "89ecb4507362e374276992e70c47760f258f09a7a24c5b559570d2581564072e",
        "trace_lines": 9,
    },
}

ORIG_CONFIG_EXPECT = {
    "DefaultEngine.ini": {
        "bytes": 31594,
        "sha256": "ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8",
    },
    "DefaultGame.ini": {
        "bytes": 52843,
        "sha256": "186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881",
    },
}
ORIG_EXE = {
    "rel": "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    "bytes": 151393064,
    "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
}
ORIG_LANGUAGE_CODES = [
    "en",
    "ja",
    "zh-Hans",
    "zh-Hant",
    "ko",
    "ru",
    "fr",
    "de",
    "es-ES",
    "es-419",
    "it",
    "pt-BR",
    "pl",
    "tr",
    "th",
]


# ---------------------------------------------------------------------------
# Checker
# ---------------------------------------------------------------------------
class Checker:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def check(self, group: str, cid: str, ok: bool, detail: str = "") -> bool:
        entry = {"group": group, "id": cid, "ok": bool(ok)}
        if detail:
            entry["detail"] = detail
        self.checks.append(entry)
        if not ok:
            print(f"  FAIL [{group}] {cid}: {detail}", file=sys.stderr)
        return bool(ok)

    def eq(self, group: str, cid: str, actual: Any, expected: Any) -> bool:
        ok = actual == expected
        detail = "" if ok else f"actual={actual!r} expected={expected!r}"
        return self.check(group, cid, ok, detail)

    def summary(self) -> dict[str, int]:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c["ok"])
        return {"total": total, "passed": passed, "failed": total - passed}


# ---------------------------------------------------------------------------
# Hashing helpers
# ---------------------------------------------------------------------------
def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inventory(root: Path) -> dict[str, dict[str, Any]]:
    files: dict[str, dict[str, Any]] = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            files[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return files


def tree_digest(files: dict[str, dict[str, Any]]) -> str:
    h = hashlib.sha256()
    for rel in sorted(files):
        h.update(f"{rel}\t{files[rel]['bytes']}\t{files[rel]['sha256']}\n".encode("ascii"))
    return h.hexdigest()


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            k = key.strip()
            if k and re.fullmatch(r"[A-Za-z0-9_]+", k):
                out[k] = value.strip()
    return out


# ---------------------------------------------------------------------------
# Package + uroot audits
# ---------------------------------------------------------------------------
def audit_pkg(label: str, path: Path, checker: Checker) -> dict[str, Any]:
    exists = path.is_file()
    info: dict[str, Any] = {"path": str(path), "exists": exists}
    checker.check("pkg", f"{label}.exists", exists, str(path))
    if not exists:
        return info
    info["bytes"] = path.stat().st_size
    info["sha256"] = sha256_file(path)
    exp = PKG_EXPECT.get(label)
    if exp:
        checker.eq("pkg", f"{label}.bytes", info["bytes"], exp["bytes"])
        checker.eq("pkg", f"{label}.sha256", info["sha256"], exp["sha256"])
    return info


def audit_eboot(root: Path, label: str, checker: Checker) -> dict[str, Any]:
    path = root / "eboot.bin"
    info: dict[str, Any] = {"rel": "eboot.bin", "exists": path.is_file()}
    checker.check("eboot", f"{label}.eboot_exists", path.is_file(), str(path))
    if not path.is_file():
        return info
    data = path.read_bytes()
    info["bytes"] = len(data)
    info["sha256"] = sha256_bytes(data)
    info["header_magic_hex"] = data[:8].hex()

    token = b"/app0/assets/shaders"
    mangled = b"C:/Program Files/Git/app0/assets/shaders"
    clean = 0
    start = 0
    while True:
        idx = data.find(token, start)
        if idx < 0:
            break
        prefix = data[max(0, idx - len(b"C:/Program Files/Git")) : idx]
        if prefix != b"C:/Program Files/Git":
            clean += 1
        start = idx + 1
    info["shader_token_total"] = data.count(token)
    info["clean_standalone_shader_token"] = clean
    info["mangled_git_shader_token"] = data.count(mangled)
    info["program_files"] = data.count(b"Program Files")
    info["git_path_token"] = data.count(b"C:/Program Files/Git")
    info["host_build_paths"] = sorted(
        {m.group(0).decode("ascii", "replace") for m in re.finditer(rb"C:/dgps4-[A-Za-z0-9_./-]+", data)}
    )
    info["decoder_stub"] = {
        "openh264_off": data.count(DECODER_OFF_OPENH264),
        "ffmpeg_prefix": data.count(DECODER_OFF_FFMPEG_PREFIX),
        "ffmpeg_off_interim": data.count(DECODER_OFF_FFMPEG_INTERIM),
        "ffmpeg_off_canonical": data.count(DECODER_OFF_FFMPEG_CANONICAL),
        "not_compiled_in_this_build": data.count(b"not compiled in this build"),
    }

    exp = EBOOT_EXPECT.get(label)
    if exp:
        checker.eq("eboot", f"{label}.bytes", info["bytes"], exp["bytes"])
        checker.eq("eboot", f"{label}.sha256", info["sha256"], exp["sha256"])
        checker.eq(
            "eboot",
            f"{label}.clean_standalone_shader_token",
            info["clean_standalone_shader_token"],
            exp["clean_standalone_shader_token"],
        )
        checker.eq(
            "eboot",
            f"{label}.mangled_git_shader_token",
            info["mangled_git_shader_token"],
            exp["mangled_git_shader_token"],
        )
        checker.eq("eboot", f"{label}.program_files", info["program_files"], exp["program_files"])

    # Both packages ship decoder-OFF compile stubs in eboot.
    if label in ("interim", "canonical"):
        checker.check(
            "eboot",
            f"{label}.openh264_stub_off",
            info["decoder_stub"]["openh264_off"] >= 1,
            str(info["decoder_stub"]),
        )
        checker.check(
            "eboot",
            f"{label}.ffmpeg_stub_off",
            info["decoder_stub"]["ffmpeg_prefix"] >= 1,
            str(info["decoder_stub"]),
        )
    return info


def audit_movies(root: Path, files: dict[str, dict[str, Any]]) -> dict[str, Any]:
    lines: list[str] = []
    count = 0
    total = 0
    for rel in sorted(files):
        if rel.startswith("movies/") and rel.endswith(".mp4"):
            entry = files[rel]
            lines.append(f"{rel}\t{entry['bytes']}\t{entry['sha256']}\n")
            count += 1
            total += entry["bytes"]
    digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    return {
        "count": count,
        "bytes": total,
        "digest": digest,
        "digest_recipe": MOVIES_EXPECT["digest_recipe"],
    }


def audit_manifest(
    label: str, root: Path, files: dict[str, dict[str, Any]], checker: Checker | None
) -> dict[str, Any]:
    rel = MANIFEST_COPIES[0]
    path = root / rel
    info: dict[str, Any] = {"rel": rel, "exists": path.is_file()}
    copies: dict[str, Any] = {}
    for copy_rel in MANIFEST_COPIES:
        cp = root / copy_rel
        if cp.is_file():
            copies[copy_rel] = {"bytes": cp.stat().st_size, "sha256": sha256_file(cp)}
        else:
            copies[copy_rel] = None
    info["copies"] = copies
    if not path.is_file():
        return info
    raw = path.read_bytes()
    info["bytes"] = len(raw)
    info["sha256"] = sha256_bytes(raw)
    manifest = json.loads(raw.decode("utf-8"))
    info["schema"] = manifest.get("schema")
    info["policy"] = manifest.get("policy")
    info["generated_utc"] = manifest.get("generated_utc")
    summary = manifest.get("summary", {})
    info["summary"] = {
        "inputs": summary.get("inputs"),
        "outputs": summary.get("outputs"),
        "actions": summary.get("actions"),
        "input_bytes": summary.get("input_bytes"),
        "output_bytes": summary.get("output_bytes"),
        "output_resolutions": summary.get("output_resolutions"),
        "output_video_profiles": summary.get("output_video_profiles"),
        "pack_digest_sha256": summary.get("pack_digest_sha256"),
        "input_duration_seconds": summary.get("input_duration_seconds"),
        "output_duration_seconds": summary.get("output_duration_seconds"),
    }

    videos = manifest.get("videos", [])
    verified = 0
    mismatches: list[dict[str, Any]] = []
    by_action: dict[str, int] = {}
    digest_lines: list[str] = []
    logos: dict[str, dict[str, Any]] = {}
    for video in sorted(videos, key=lambda v: v.get("index", 0)):
        action = video.get("action", "")
        output = video.get("output", {})
        out_rel = video.get("output_relpath", "")
        on_disk = files.get(out_rel)
        digest_lines.append(
            f"{video.get('index')}\t{action}\t{video.get('input', {}).get('sha256')}\t"
            f"{output.get('sha256')}\t{output.get('bytes')}\n"
        )
        match = (
            on_disk is not None
            and on_disk["bytes"] == output.get("bytes")
            and on_disk["sha256"] == output.get("sha256")
        )
        if match:
            verified += 1
        else:
            by_action[action] = by_action.get(action, 0) + 1
            if len(mismatches) < 25:
                mismatches.append(
                    {
                        "index": video.get("index"),
                        "filename": video.get("filename"),
                        "action": action,
                        "output_relpath": out_rel,
                        "manifest_output_bytes": output.get("bytes"),
                        "manifest_output_sha256": output.get("sha256"),
                        "actual_bytes": on_disk["bytes"] if on_disk else None,
                        "actual_sha256": on_disk["sha256"] if on_disk else None,
                    }
                )
        if video.get("category") == "Logo":
            inp = video.get("input", {})
            logos[video.get("filename", "")] = {
                "index": video.get("index"),
                "filename": video.get("filename"),
                "output_relpath": out_rel,
                "action": action,
                "input": {
                    "bytes": inp.get("bytes"),
                    "sha256": inp.get("sha256"),
                    "width": inp.get("width"),
                    "height": inp.get("height"),
                    "profile": inp.get("profile"),
                    "level": inp.get("level"),
                    "nb_frames": inp.get("nb_frames"),
                    "duration": inp.get("duration"),
                },
                "output": {
                    "bytes": output.get("bytes"),
                    "sha256": output.get("sha256"),
                    "width": output.get("width"),
                    "height": output.get("height"),
                    "profile": output.get("profile"),
                    "level": output.get("level"),
                    "nb_frames": output.get("nb_frames"),
                    "duration": output.get("duration"),
                },
                "on_disk_matches_manifest": bool(match),
            }
    recomputed_pack_digest = hashlib.sha256("".join(digest_lines).encode("ascii")).hexdigest()
    info["video_count"] = len(videos)
    info["verified_count"] = verified
    info["mismatch_count"] = len(videos) - verified
    info["mismatch_by_action"] = by_action
    info["mismatches_sample"] = mismatches
    info["recomputed_pack_digest"] = recomputed_pack_digest
    info["pack_digest_matches_summary"] = (
        recomputed_pack_digest == summary.get("pack_digest_sha256")
    )
    info["logos"] = logos

    if checker is not None:
        checker.check("manifest", f"{label}.manifest_exists", path.is_file(), str(path))
        exp = MANIFEST_EXPECT.get(label)
        if exp:
            checker.eq("manifest", f"{label}.manifest_sha256", info["sha256"], exp["sha256"])
            checker.eq("manifest", f"{label}.manifest_bytes", info["bytes"], exp["bytes"])
            checker.eq("manifest", f"{label}.manifest_policy", info["policy"], exp["policy"])
            checker.eq("manifest", f"{label}.copies_sha256", [copies[c]["sha256"] if copies[c] else None for c in MANIFEST_COPIES], [exp["sha256"]] * 3)
            checker.eq("manifest", f"{label}.verified_count", verified, exp["verified_count"])
            checker.eq(
                "manifest", f"{label}.mismatch_count", info["mismatch_count"], exp["mismatch_count"]
            )
            checker.eq(
                "manifest",
                f"{label}.mismatch_by_action",
                by_action,
                exp["mismatch_by_action"],
            )
            checker.eq(
                "manifest",
                f"{label}.pack_digest",
                summary.get("pack_digest_sha256"),
                exp["pack_digest"],
            )
            checker.eq(
                "manifest",
                f"{label}.output_resolutions",
                summary.get("output_resolutions"),
                exp["output_resolutions"],
            )
            checker.check(
                "manifest",
                f"{label}.pack_digest_recomputed",
                info["pack_digest_matches_summary"],
                recomputed_pack_digest,
            )
            if label == "canonical":
                checker.eq("manifest", "canonical.output_video_profiles", summary.get("output_video_profiles"), {"High@L4.0": 85})
                checker.eq("manifest", "canonical.output_bytes", summary.get("output_bytes"), MOVIES_EXPECT["bytes"])
    return info


def audit_boot_config(root: Path, label: str, checker: Checker | None) -> dict[str, Any]:
    path = root / BOOT_CONFIG["rel"]
    info: dict[str, Any] = {"rel": BOOT_CONFIG["rel"], "exists": path.is_file()}
    if path.is_file():
        raw = path.read_bytes()
        info["bytes"] = len(raw)
        info["sha256"] = sha256_bytes(raw)
        cfg = json.loads(raw.decode("utf-8"))
        info["schema"] = cfg.get("schema")
        info["default_language"] = cfg.get("default_language")
        info["maps"] = cfg.get("maps")
        info["languages"] = [lang.get("code") for lang in cfg.get("languages", [])]
        info["logo_movies"] = cfg.get("logo_movies")
        info["logo_variants"] = cfg.get("logo_variants")
        info["show_splash"] = cfg.get("show_splash")
        info["title_actions"] = cfg.get("title_actions")
        info["required_assets"] = cfg.get("required_assets")
        logo_media = cfg.get("logo_media", {})
        movies = logo_media.get("movies", {})
        info["logo_media_movies"] = {
            variant: {
                "bytes": m.get("bytes"),
                "sha256": m.get("sha256"),
                "relative_path": m.get("relative_path"),
                "duration_seconds": logo_media.get("movie_duration_seconds"),
                "video": m.get("video"),
                "audio": m.get("audio"),
            }
            for variant, m in movies.items()
        }
    if checker is not None:
        checker.check("boot_config", f"{label}.boot_config_exists", path.is_file(), str(path))
        if path.is_file():
            checker.eq("boot_config", f"{label}.boot_config_bytes", info["bytes"], BOOT_CONFIG["bytes"])
            checker.eq("boot_config", f"{label}.boot_config_sha256", info["sha256"], BOOT_CONFIG["sha256"])
        am_path = root / ASSETS_MANIFEST["rel"]
        am_ok = am_path.is_file()
        checker.check("boot_config", f"{label}.assets_manifest_exists", am_ok, str(am_path))
        if am_ok:
            checker.eq("boot_config", f"{label}.assets_manifest_bytes", am_path.stat().st_size, ASSETS_MANIFEST["bytes"])
            checker.eq("boot_config", f"{label}.assets_manifest_sha256", sha256_file(am_path), ASSETS_MANIFEST["sha256"])
    return info


def audit_uroot(
    label: str,
    root: Path,
    checker: Checker,
    *,
    full_hash: bool = True,
    files_cache: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    info: dict[str, Any] = {"path": str(root), "exists": root.is_dir()}
    checker.check("uroot", f"{label}.exists", info["exists"], str(root))
    if not info["exists"]:
        return info
    files = files_cache if files_cache is not None else inventory(root)
    info["files"] = len(files)
    info["bytes"] = sum(entry["bytes"] for entry in files.values())
    info["tree_digest"] = tree_digest(files)

    # Boot pins
    pins: dict[str, Any] = {}
    pins_present = 0
    for rel, exp in BOOT_PINS.items():
        entry = files.get(rel)
        pins[rel] = {
            "exists": entry is not None,
            "bytes": entry["bytes"] if entry else None,
            "sha256": entry["sha256"] if entry else None,
            "expected_bytes": exp["bytes"],
            "expected_sha256": exp["sha256"],
            "matches_expected": bool(
                entry and entry["bytes"] == exp["bytes"] and entry["sha256"] == exp["sha256"]
            ),
        }
        if entry:
            pins_present += 1
    info["boot_pins"] = pins
    info["boot_pins_present"] = pins_present
    info["boot_pins_matching"] = sum(1 for p in pins.values() if p["matches_expected"])

    info["boot_config_audit"] = audit_boot_config(root, label, checker=None)
    info["eboot"] = audit_eboot(root, label, checker)
    info["movies"] = audit_movies(root, files)
    info["manifest"] = audit_manifest(label, root, files, checker)

    exp = UROOT_EXPECT.get(label)
    if exp:
        checker.eq("uroot", f"{label}.file_count", info["files"], exp["files"])
        checker.eq("uroot", f"{label}.total_bytes", info["bytes"], exp["bytes"])
    checker.eq(
        "uroot",
        f"{label}.movies_count",
        info["movies"]["count"],
        MOVIES_EXPECT["count"],
    )
    checker.eq(
        "uroot",
        f"{label}.movies_bytes",
        info["movies"]["bytes"],
        MOVIES_EXPECT["bytes"],
    )
    checker.eq(
        "uroot",
        f"{label}.movies_digest",
        info["movies"]["digest"],
        MOVIES_EXPECT["digest"],
    )
    if label == "interim":
        checker.eq("uroot", "interim.boot_pins_present", pins_present, 0)
    elif label == "canonical":
        checker.eq("uroot", "canonical.boot_pins_present", pins_present, 3)
        checker.eq("uroot", "canonical.boot_pins_matching", info["boot_pins_matching"], 3)
        # boot_config content cross-check
        cfg = audit_boot_config(root, label, checker=None)
        checker.eq("boot_config", "canonical.boot_map", cfg.get("maps", {}).get("boot_map"), "/Game/Bacchus/Maps/Boot.Boot")
        checker.eq("boot_config", "canonical.title_map", cfg.get("maps", {}).get("title_map"), "/Game/Bacchus/Maps/Boot.Boot")
        checker.eq("boot_config", "canonical.languages", cfg.get("languages"), ORIG_LANGUAGE_CODES)
        checker.eq("boot_config", "canonical.logo_variants", cfg.get("logo_variants"), ["EN", "JP", "SC"])
        checker.eq("boot_config", "canonical.default_language", cfg.get("default_language"), "en")
        logos = info["manifest"]["logos"]
        for variant, lexp in LOGO_EXPECT.items():
            filename = lexp["filename"]
            cfg_movie = cfg.get("logo_media_movies", {}).get(variant, {})
            man_logo = logos.get(filename, {}).get("input", {})
            checker.eq(
                "boot_config",
                f"canonical.logo_{variant}_bytes_vs_manifest_input",
                cfg_movie.get("bytes"),
                man_logo.get("bytes"),
            )
            checker.eq(
                "boot_config",
                f"canonical.logo_{variant}_sha_vs_manifest_input",
                cfg_movie.get("sha256"),
                man_logo.get("sha256"),
            )
            checker.eq(
                "boot_config",
                f"canonical.logo_{variant}_input_original_media",
                (man_logo.get("bytes"), man_logo.get("sha256")),
                (lexp["input_bytes"], lexp["input_sha256"]),
            )
            checker.eq(
                "boot_config",
                f"canonical.logo_{variant}_input_1920x1080_High42",
                (
                    man_logo.get("width"),
                    man_logo.get("height"),
                    man_logo.get("profile"),
                    man_logo.get("level"),
                    man_logo.get("nb_frames"),
                    man_logo.get("duration"),
                ),
                (1920, 1080, "High", 42, 973, 40.541667),
            )
            man_out = logos.get(filename, {}).get("output", {})
            if label == "canonical":
                checker.eq(
                    "manifest",
                    f"canonical.logo_{variant}_output_payload_on_disk",
                    (man_out.get("bytes"), man_out.get("sha256")),
                    (lexp["output_bytes"], lexp["output_sha256"]),
                )
                checker.eq(
                    "manifest",
                    f"canonical.logo_{variant}_output_720p_High40",
                    (
                        man_out.get("width"),
                        man_out.get("height"),
                        man_out.get("profile"),
                        man_out.get("level"),
                    ),
                    (1280, 720, "High", 40),
                )
        checker.eq("manifest", "canonical.logo_count", len(logos), 3)
    return {"inventory": files, "audit": info}


# ---------------------------------------------------------------------------
# Boot-slice runs and hardlink controls
# ---------------------------------------------------------------------------
def run_boot_slice(cli: Path, uroot: Path, outdir: Path, max_ticks: int = 12000) -> dict[str, Any]:
    if outdir.exists():
        shutil.rmtree(outdir)
    cmd = [
        str(cli),
        "--repo-root",
        str(uroot),
        "--output-dir",
        str(outdir),
        "--fresh",
        "--memory-save",
        "--max-ticks",
        str(max_ticks),
    ]
    started = time.time()
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300,
        cwd=str(outdir.parent if outdir.parent.exists() else Path.cwd()),
    )
    elapsed = round(time.time() - started, 3)
    fields = parse_kv(proc.stdout)
    result: dict[str, Any] = {
        "cmd": cmd,
        "rc": proc.returncode,
        "elapsed_seconds": elapsed,
        "fields": fields,
        "stdout": proc.stdout,
        "stderr": proc.stderr[-2000:] if proc.stderr else "",
        "outputs": {},
        "error": fields.get("error", ""),
        "error_code": fields.get("error_code", ""),
    }
    for name in ("trace.txt", "golden.txt", "summary.json"):
        path = outdir / name
        if path.is_file():
            raw = path.read_bytes()
            entry: dict[str, Any] = {"bytes": len(raw), "sha256": sha256_bytes(raw)}
            if name == "trace.txt":
                text = raw.decode("utf-8", "replace")
                lines = text.splitlines()
                entry["line_count"] = len(lines)
                entry["last_lines"] = lines[-3:]
            result["outputs"][name] = entry
        else:
            result["outputs"][name] = None
    result["trace_sha256"] = (result["outputs"]["trace.txt"] or {}).get("sha256")
    result["golden_sha256"] = (result["outputs"]["golden.txt"] or {}).get("sha256")
    result["summary_sha256"] = (result["outputs"]["summary.json"] or {}).get("sha256")
    result["trace_lines"] = (result["outputs"]["trace.txt"] or {}).get("line_count")
    # Compact excerpt of summary.json (the full document is large; the raw
    # file stays in <outdir>/summary.json).  Summary JSON embeds absolute
    # paths in error/warnings strings, so its sha256 is path-dependent on
    # failing runs while trace.txt/golden.txt stay byte-identical.
    summary_path = outdir / "summary.json"
    if summary_path.is_file():
        try:
            doc = json.loads(summary_path.read_text(encoding="utf-8"))
        except Exception as exc:  # pragma: no cover - defensive
            result["summary_excerpt"] = {"parse_error": str(exc)}
        else:
            media = []
            for item in doc.get("media", []) or []:
                if isinstance(item, dict):
                    media.append(
                        {
                            "name": item.get("name"),
                            "variant": item.get("variant"),
                            "uri": item.get("uri"),
                            "data_size": item.get("data_size"),
                            "sha256": item.get("sha256"),
                            "width": item.get("width"),
                            "height": item.get("height"),
                            "duration_seconds": item.get("duration_seconds"),
                            "metadata_verified": item.get("metadata_verified"),
                            "payload_present": item.get("payload_present"),
                            "detail": item.get("detail"),
                        }
                    )
            assets = []
            for item in doc.get("assets", []) or []:
                if isinstance(item, dict):
                    assets.append(
                        {
                            "asset_id": item.get("asset_id"),
                            "role": item.get("role"),
                            "loaded": item.get("loaded"),
                            "bytes": item.get("bytes"),
                            "sha256": item.get("sha256"),
                        }
                    )
            languages = doc.get("languages", []) or []
            result["summary_excerpt"] = {
                "ok": doc.get("ok"),
                "reached_title": doc.get("reached_title"),
                "error": doc.get("error"),
                "error_code": doc.get("error_code"),
                "final_phase": doc.get("final_phase"),
                "entered_states": doc.get("entered_states"),
                "ticks": doc.get("ticks"),
                "simulated_seconds": doc.get("simulated_seconds"),
                "active_language": doc.get("active_language"),
                "ui_language": doc.get("ui_language"),
                "logo": doc.get("logo"),
                "notice_shown": (doc.get("notice") or {}).get("shown"),
                "notice_heading_key": (doc.get("notice") or {}).get("heading_key"),
                "title": doc.get("title"),
                "save": doc.get("save"),
                "trace": doc.get("trace"),
                "media": media,
                "warnings": doc.get("warnings"),
                "golden_format": doc.get("golden_format"),
                "golden_entry_count": doc.get("golden_entry_count"),
                "languages_found": sum(1 for lang in languages if isinstance(lang, dict) and lang.get("found")),
                "languages_total": len(languages),
                "assets": assets,
            }
    return result


def check_run(label: str, run: dict[str, Any], exp: dict[str, Any], checker: Checker) -> None:
    fields = run["fields"]
    if "rc" in exp:
        checker.eq("boot_run", f"{label}.rc", run["rc"], exp["rc"])
    for key in ("final_phase", "trace_hash", "assets_loaded", "error_code", "error"):
        if key in exp:
            checker.eq("boot_run", f"{label}.{key}", fields.get(key), exp[key])
    for key in ("ok", "reached_title", "logo_played"):
        if key in exp:
            checker.eq("boot_run", f"{label}.{key}", fields.get(key), "true" if exp[key] else "false")
    for key in ("ticks",):
        if key in exp:
            checker.eq("boot_run", f"{label}.{key}", fields.get(key), str(exp[key]))
    if "error_contains" in exp:
        checker.check(
            "boot_run",
            f"{label}.error_contains",
            exp["error_contains"] in (fields.get("error", "") + " " + run.get("stderr", "")),
            fields.get("error", ""),
        )
    if "trace_lines" in exp:
        checker.eq("boot_run", f"{label}.trace_lines", run["trace_lines"], exp["trace_lines"])
    if not exp.get("path_dependent"):
        for key, field in (("trace_sha256", "trace_sha256"), ("golden_sha256", "golden_sha256"), ("summary_sha256", "summary_sha256")):
            if key in exp:
                checker.eq("boot_run", f"{label}.{key}", run.get(field), exp[key])


def make_hardlink_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for dirpath, _dirnames, filenames in os.walk(src):
        rel_dir = Path(dirpath).relative_to(src)
        (dst / rel_dir).mkdir(parents=True, exist_ok=True)
        for name in filenames:
            s = Path(dirpath) / name
            d = dst / rel_dir / name
            try:
                os.link(s, d)
            except OSError:
                shutil.copy2(s, d)


# ---------------------------------------------------------------------------
# Original-side audit
# ---------------------------------------------------------------------------
def audit_original(
    orig_configs: Path | None,
    orig_cache: Path | None,
    canonical_audit: dict[str, Any],
    checker: Checker,
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if orig_configs is not None:
        cfg_info: dict[str, Any] = {"dir": str(orig_configs), "files": {}}
        for name, exp in ORIG_CONFIG_EXPECT.items():
            p = orig_configs / name
            entry = {"exists": p.is_file()}
            if p.is_file():
                raw = p.read_bytes()
                entry["bytes"] = len(raw)
                entry["sha256"] = sha256_bytes(raw)
                checker.eq("original", f"config.{name}.bytes", entry["bytes"], exp["bytes"])
                checker.eq("original", f"config.{name}.sha256", entry["sha256"], exp["sha256"])
            cfg_info["files"][name] = entry
        engine = orig_configs / "DefaultEngine.ini"
        game = orig_configs / "DefaultGame.ini"
        if engine.is_file():
            text = engine.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"^\s*GameDefaultMap\s*=\s*(.+?)\s*$", text, re.M)
            game_default_map = m.group(1).strip() if m else None
            cfg_info["game_default_map"] = game_default_map
            checker.eq(
                "original",
                "engine.GameDefaultMap_is_Boot.Boot",
                game_default_map,
                "/Game/Bacchus/Maps/Boot.Boot",
            )
            bc = canonical_audit["audit"]["boot_config_audit"]
            checker.eq(
                "original",
                "port_boot_map_matches_original_GameDefaultMap",
                bc.get("maps", {}).get("boot_map"),
                game_default_map,
            )
        if game.is_file():
            text = game.read_text(encoding="utf-8", errors="replace")
            codes = re.findall(r'\+SupportedLanguages=\(CultureName="([^"]+)"', text)
            cfg_info["supported_languages"] = codes
            checker.eq("original", "game.SupportedLanguages_15", codes, ORIG_LANGUAGE_CODES)
            bc = canonical_audit["audit"]["boot_config_audit"]
            checker.eq(
                "original",
                "port_languages_match_original_SupportedLanguages",
                bc.get("languages"),
                codes,
            )
        out["configs"] = cfg_info
    if orig_cache is not None:
        cache_info: dict[str, Any] = {"dir": str(orig_cache)}
        count = 0
        marker_present = False
        for dp, _dn, fn in os.walk(orig_cache):
            count += len(fn)
            if ".dgps4-core-ready-v1" in fn and Path(dp) == orig_cache:
                marker_present = True
        cache_info["all_files_including_ready_marker"] = count
        cache_info["payload_file_count"] = count - (1 if marker_present else 0)
        cache_info["ready_marker_present"] = marker_present
        checker.eq("original", "cache.payload_file_count_107", cache_info["payload_file_count"], 107)
        checker.check("original", "cache.ready_marker_present", marker_present)
        marker = orig_cache / ".dgps4-core-ready-v1"
        if marker.is_file():
            marker_text = marker.read_text(encoding="utf-8", errors="replace").strip()
            cache_info["ready_marker_text"] = marker_text
            checker.check(
                "original",
                "cache.ready_marker_references_zip_221beba2",
                "221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7" in marker_text,
                marker_text,
            )
        exe = orig_cache / ORIG_EXE["rel"]
        if exe.is_file():
            data = exe.read_bytes()
            exe_info = {
                "rel": ORIG_EXE["rel"],
                "bytes": len(data),
                "sha256": sha256_bytes(data),
                "tokens": {
                    "HasPlayedBootFlow_ascii": data.count(b"HasPlayedBootFlow"),
                    "NoEOS_utf16le": data.count("-NoEOS".encode("utf-16le")),
                    "BCS_BootFlowSubsystem_utf16le": data.count("BCS_BootFlowSubsystem".encode("utf-16le")),
                    "SaveGames_slash_utf16le": data.count("SaveGames/".encode("utf-16le")),
                    "ElectraPlayer_ascii": data.count(b"ElectraPlayer"),
                },
            }
            cache_info["exe"] = exe_info
            checker.eq("original", "exe.bytes", exe_info["bytes"], ORIG_EXE["bytes"])
            checker.eq("original", "exe.sha256", exe_info["sha256"], ORIG_EXE["sha256"])
            checker.check("original", "exe.token_HasPlayedBootFlow", exe_info["tokens"]["HasPlayedBootFlow_ascii"] >= 1)
            checker.check("original", "exe.token_NoEOS", exe_info["tokens"]["NoEOS_utf16le"] >= 1)
            checker.check(
                "original",
                "exe.token_BCS_BootFlowSubsystem",
                exe_info["tokens"]["BCS_BootFlowSubsystem_utf16le"] >= 1,
            )
            checker.check(
                "original",
                "exe.token_SaveGames",
                exe_info["tokens"]["SaveGames_slash_utf16le"] >= 1,
            )
            checker.check("original", "exe.token_ElectraPlayer", exe_info["tokens"]["ElectraPlayer_ascii"] >= 1)
        out["cache"] = cache_info
    return out


def audit_source(source_root: Path, checker: Checker) -> dict[str, Any]:
    out: dict[str, Any] = {"root": str(source_root)}
    head = None
    try:
        head = subprocess.run(
            ["git", "-C", str(source_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if head.returncode == 0:
            out["git_head"] = head.stdout.strip()
    except Exception:  # pragma: no cover - provenance only
        pass
    video_cmake = source_root / "src" / "video" / "CMakeLists.txt"
    if video_cmake.is_file():
        text = video_cmake.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"option\(DG_VIDEO_ENABLE_OPENH264\b[^)]*\)", text, re.S)
        option_text = " ".join(m.group(0).split()) if m else None
        out["openh264_option_default_line"] = option_text
        checker.check(
            "source",
            "source.openh264_default_off",
            bool(option_text and re.search(r"\bOFF\s*\)$", option_text)),
            str(option_text),
        )
    boot_slice_cpp = source_root / "src" / "bootslice" / "boot_slice.cpp"
    if boot_slice_cpp.is_file():
        text = boot_slice_cpp.read_text(encoding="utf-8", errors="replace")
        out["payload_present_false_assignments"] = text.count("info.payload_present = false;")
        out["boot_media_payload_note_present"] = (
            "MP4 payload is original media and not committed" in text
        )
        checker.check(
            "source",
            "source.boot_logo_metadata_only_literal",
            out["payload_present_false_assignments"] >= 1
            and out["boot_media_payload_note_present"],
            f"assignments={out['payload_present_false_assignments']} note={out['boot_media_payload_note_present']}",
        )
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def parse_named_paths(values: list[str] | None, what: str) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for value in values or []:
        if "=" not in value:
            raise SystemExit(f"--{what} expects LABEL=PATH, got {value!r}")
        label, raw = value.split("=", 1)
        out[label] = Path(raw)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cli", required=True, help="path to dg_boot_slice_cli.exe")
    parser.add_argument("--work-dir", required=True, help="work dir for runs/controls")
    parser.add_argument("--pkg", action="append", metavar="LABEL=PATH", help="PKG file to hash/verify")
    parser.add_argument("--uroot", action="append", required=True, metavar="LABEL=PATH", help="extracted uroot dir")
    parser.add_argument("--orig-configs", help="dir with cooked Default*.ini extracted from original pak")
    parser.add_argument("--orig-cache", help="original cache dir (C:/dgps4-cache/original)")
    parser.add_argument("--source-root", help="candidate source checkout used to build --cli")
    parser.add_argument("--controls", action="store_true", help="run hardlink negative controls from canonical")
    parser.add_argument("--keep-control-trees", action="store_true")
    parser.add_argument("--json-out", help="write full JSON evidence")
    parser.add_argument("--max-ticks", type=int, default=12000)
    args = parser.parse_args(argv)

    cli = Path(args.cli)
    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    check = Checker()

    check.check("cli", "cli.exists", cli.is_file(), str(cli))
    if not cli.is_file():
        print("PAR01_AGENT13_CRASH_PROOF_FAIL: cli missing", file=sys.stderr)
        return 1
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cli": {
            "path": str(cli),
            "bytes": cli.stat().st_size,
            "sha256": sha256_file(cli),
        },
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "packages": {},
        "uroots": {},
        "boot_runs": {},
        "controls": {},
    }

    pkgs = parse_named_paths(args.pkg, "pkg")
    for label, path in pkgs.items():
        evidence["packages"][label] = audit_pkg(label, path, check)

    uroots = parse_named_paths(args.uroot, "uroot")
    canonical_inventory: dict[str, dict[str, Any]] | None = None
    canonical_audit: dict[str, Any] | None = None
    for label, root in uroots.items():
        print(f"audit uroot {label}: {root}")
        result = audit_uroot(label, root, check)
        evidence["uroots"][label] = result["audit"]
        if label == "canonical":
            canonical_inventory = result["inventory"]
            canonical_audit = result["audit"]

    # Tree diff interim -> canonical
    if "interim" in uroots and "canonical" in uroots:
        inv_i = inventory(uroots["interim"])
        inv_c = inventory(uroots["canonical"])
        only_interim = sorted(set(inv_i) - set(inv_c))
        only_canonical = sorted(set(inv_c) - set(inv_i))
        changed = sorted(
            rel
            for rel in set(inv_i) & set(inv_c)
            if inv_i[rel]["bytes"] != inv_c[rel]["bytes"] or inv_i[rel]["sha256"] != inv_c[rel]["sha256"]
        )
        diff = {
            "only_interim": only_interim,
            "only_canonical": only_canonical,
            "changed": changed,
        }
        evidence["tree_diff_interim_to_canonical"] = diff
        check.eq("tree_diff", "only_interim", only_interim, [])
        check.eq("tree_diff", "only_canonical", only_canonical, sorted(BOOT_PINS.keys()))
        check.eq(
            "tree_diff",
            "changed",
            changed,
            sorted(["eboot.bin"] + MANIFEST_COPIES),
        )
        check.eq(
            "tree_diff",
            "interim_movies_digest_equals_canonical",
            evidence["uroots"]["interim"]["movies"]["digest"],
            evidence["uroots"]["canonical"]["movies"]["digest"],
        )
        for rel in BOOT_PINS:
            exp = BOOT_PINS[rel]
            actual = inv_c.get(rel, {})
            check.eq(
                "tree_diff",
                f"canonical_pin_matches_expected.{os.path.basename(rel)}",
                (actual.get("bytes"), actual.get("sha256")),
                (exp["bytes"], exp["sha256"]),
            )
            check.check(
                "tree_diff",
                f"interim_lacks.{os.path.basename(rel)}",
                rel not in inv_i,
            )

    # Boot-slice runs
    for label, root in uroots.items():
        print(f"boot slice {label}: {root}")
        outdir = work_dir / "runs" / label
        run = run_boot_slice(cli, root, outdir, args.max_ticks)
        evidence["boot_runs"][label] = run
        exp = RUN_EXPECT.get(label)
        if exp:
            check_run(label, run, exp, check)

    # Summary-level facts (boot-slice output JSON) for the two real packages.
    canon_ex = evidence["boot_runs"].get("canonical", {}).get("summary_excerpt", {})
    if canon_ex:
        check.eq("boot_run", "canonical.golden_entry_count", canon_ex.get("golden_entry_count"), 319)
        check.eq("boot_run", "canonical.golden_format", canon_ex.get("golden_format"), "boot-slice-golden-v1")
        check.eq("boot_run", "canonical.notice_heading_key", canon_ex.get("notice_heading_key"), "SYS_ATTENTION_010")
        check.eq("boot_run", "canonical.languages_found", canon_ex.get("languages_found"), 15)
        check.eq("boot_run", "canonical.languages_total", canon_ex.get("languages_total"), 15)
        check.eq("boot_run", "canonical.warnings_empty", canon_ex.get("warnings"), [])
        check.eq("boot_run", "canonical.simulated_seconds", canon_ex.get("simulated_seconds"), 41.366667)
        check.eq("boot_run", "canonical.entered_states", canon_ex.get("entered_states"), [
            "boot_checks", "loading", "boot_notice", "boot_logo", "language_select", "title"
        ])
        logo = canon_ex.get("logo") or {}
        check.eq(
            "boot_run",
            "canonical.logo_record",
            (logo.get("variant"), logo.get("uri"), logo.get("played"), logo.get("finished"), logo.get("duration_seconds")),
            ("EN", "Movie/Logo/T_PRERENDER_OP_EN.mp4", True, True, 40.541667),
        )
        save = canon_ex.get("save") or {}
        check.eq(
            "boot_run",
            "canonical.memory_save_state",
            (save.get("mode"), save.get("has_played_boot_flow"), save.get("has_saved_language"), save.get("saved_language"), save.get("writes")),
            ("memory", True, True, "en", 2),
        )
        media = canon_ex.get("media") or []
        check.eq("boot_run", "canonical.media_logo_variant_count", len(media), 3)
        exp_media = [
            ("EN", "T_PRERENDER_OP_EN", "Movie/Logo/T_PRERENDER_OP_EN.mp4", 83715183,
             "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423"),
            ("JP", "T_PRERENDER_OP_JP", "Movie/Logo/T_PRERENDER_OP_JP.mp4", 83685215,
             "d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57"),
            ("SC", "T_PRERENDER_OP_SC", "Movie/Logo/T_PRERENDER_OP_SC.mp4", 53918832,
             "a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a"),
        ]
        for idx, (variant, name, uri, size, sha) in enumerate(exp_media):
            if idx >= len(media):
                check.check("boot_run", f"canonical.media_{variant}_present", False, "missing")
                continue
            m0 = media[idx]
            check.eq(
                "boot_run",
                f"canonical.media_{variant}_original_input_metadata",
                (m0.get("name"), m0.get("variant"), m0.get("uri"), m0.get("data_size"), m0.get("sha256"),
                 m0.get("width"), m0.get("height"), m0.get("duration_seconds"), m0.get("metadata_verified")),
                (name, variant, uri, size, sha, 1920, 1080, 40.541667, True),
            )
            check.check(
                "boot_run",
                f"canonical.media_{variant}_payload_note",
                "MP4 payload is original media and not committed" in (m0.get("detail") or ""),
                str(m0.get("detail")),
            )
            # Known MISMATCH vs original: boot logo card is metadata/timer only in
            # this build (no video decode payload opened/rendered).
            check.eq(
                "boot_run",
                f"MISMATCH_canonical.media_{variant}_payload_present_false",
                m0.get("payload_present"),
                False,
            )
        check.eq(
            "boot_run",
            "canonical.assets_loaded_all_12",
            sorted((a.get("asset_id"), a.get("loaded")) for a in canon_ex.get("assets", [])),
            sorted(
                (name, True)
                for name in (
                    "Boot.umap", "BP_GameMode_Boot", "BP_PlayerController_Boot", "WB_Boot",
                    "WB_LanguageSelect", "WB_Title", "WB_Title_Logo", "WB_Setting",
                    "CS_Title_NewGame", "CS_Title_Continue", "CS_Title_Settings", "CS_Title_Exit",
                )
            ),
        )

    interim_ex = evidence["boot_runs"].get("interim", {}).get("summary_excerpt", {})
    if interim_ex:
        warnings = interim_ex.get("warnings") or []
        check.check(
            "boot_run",
            "interim.warning_missing_video_inventory",
            any("analysis/video/video_inventory.json" in w for w in warnings),
            str(warnings),
        )
        # Why interim summary sha256 is NOT pinned: failing summaries embed the
        # absolute uroot path in warnings (trace/golden remain invariant).
        check.check(
            "boot_run",
            "interim.summary_path_dependence_documented",
            any(re.search(r"[A-Za-z]:/", w) for w in warnings),
            str(warnings),
        )

    # Determinism: repeat canonical run
    if "canonical" in uroots:
        repeat = run_boot_slice(cli, uroots["canonical"], work_dir / "runs" / "canonical_repeat", args.max_ticks)
        evidence["boot_runs"]["canonical_repeat"] = repeat
        base = evidence["boot_runs"]["canonical"]
        for field in ("rc", "trace_sha256", "golden_sha256", "summary_sha256", "trace_lines"):
            check.eq("determinism", f"canonical_repeat.{field}", repeat.get(field), base.get(field))
        check.eq(
            "determinism",
            "canonical_repeat.trace_hash",
            repeat["fields"].get("trace_hash"),
            base["fields"].get("trace_hash"),
        )

    # Hardlink negative controls
    if args.controls:
        if canonical_inventory is None or canonical_audit is None or "canonical" not in uroots:
            check.check("controls", "canonical_available", False, "--controls needs --uroot canonical=...")
        else:
            interim_manifest = None
            if "interim" in uroots:
                cand = uroots["interim"] / MANIFEST_COPIES[0]
                if cand.is_file():
                    interim_manifest = cand.read_bytes()
            controls_root = work_dir / "controls"
            controls_root.mkdir(parents=True, exist_ok=True)
            for spec in CONTROL_DEFS:
                name = spec["name"]
                print(f"control {name}")
                cdir = controls_root / name
                curoot = cdir / "uroot"
                make_hardlink_tree(uroots["canonical"], curoot)
                for rel in spec.get("remove", []):
                    target = curoot / rel
                    if target.exists():
                        target.unlink()
                if spec.get("replace_with_interim_manifest"):
                    if interim_manifest is None:
                        check.check("controls", f"{name}.interim_manifest_available", False)
                    else:
                        for rel in MANIFEST_COPIES:
                            target = curoot / rel
                            if target.exists():
                                target.unlink()
                            target.write_bytes(interim_manifest)
                run = run_boot_slice(cli, curoot, cdir / "run", args.max_ticks)
                entry: dict[str, Any] = {"spec": spec, "run": run}
                exp = CONTROL_EXPECT.get(name)
                if exp:
                    check_run(f"control.{name}", run, exp, check)
                if name == "stale_action_movie_manifest":
                    # Verify the swapped manifest is really stale relative to on-disk payloads.
                    man = audit_manifest("stale_control", curoot, canonical_inventory, checker=None)
                    entry["stale_manifest_audit"] = {
                        "sha256": man.get("sha256"),
                        "policy": man.get("policy"),
                        "verified_count": man.get("verified_count"),
                        "mismatch_count": man.get("mismatch_count"),
                        "mismatch_by_action": man.get("mismatch_by_action"),
                    }
                    if exp and "manifest_mismatches" in exp:
                        check.eq(
                            "controls",
                            "stale_action_movie_manifest.manifest_mismatches",
                            man.get("mismatch_count"),
                            exp["manifest_mismatches"],
                        )
                evidence["controls"][name] = entry
                if not args.keep_control_trees:
                    shutil.rmtree(curoot, ignore_errors=True)

            # Causal identity: minus-3-pins hardlink control reproduces the interim
            # package's boot-slice trace and golden byte-for-byte.
            c3 = evidence["controls"].get("missing_3_boot_pins")
            interim_run = evidence["boot_runs"].get("interim")
            if c3 and interim_run:
                run = c3["run"]
                check.eq(
                    "controls",
                    "minus_3_pins.trace_sha256_equals_interim",
                    run.get("trace_sha256"),
                    interim_run.get("trace_sha256"),
                )
                check.eq(
                    "controls",
                    "minus_3_pins.golden_sha256_equals_interim",
                    run.get("golden_sha256"),
                    interim_run.get("golden_sha256"),
                )
                check.eq(
                    "controls",
                    "minus_3_pins.trace_hash_equals_interim",
                    run["fields"].get("trace_hash"),
                    interim_run["fields"].get("trace_hash"),
                )
            stale = evidence["controls"].get("stale_action_movie_manifest")
            canon_run = evidence["boot_runs"].get("canonical")
            if stale and canon_run:
                check.eq(
                    "controls",
                    "stale_manifest_does_not_change_boot_slice_trace",
                    stale["run"].get("trace_sha256"),
                    canon_run.get("trace_sha256"),
                )

    # Original-side compare
    if canonical_audit is not None:
        evidence["original"] = audit_original(
            Path(args.orig_configs) if args.orig_configs else None,
            Path(args.orig_cache) if args.orig_cache else None,
            {"audit": canonical_audit},
            check,
        )
    if args.source_root:
        evidence["source"] = audit_source(Path(args.source_root), check)

    summary = check.summary()
    evidence["checks"] = check.checks
    evidence["summary"] = summary
    verdict = "PASS" if summary["failed"] == 0 else "FAIL"
    evidence["verdict_host"] = verdict
    evidence["console_status"] = "PENDING_BLOCKED (host-only proof; no PS4 console retest performed)"
    evidence["completed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    print("\n== boot-slice summary ==")
    for label, run in evidence["boot_runs"].items():
        fields = run["fields"]
        print(
            f"  {label}: rc={run['rc']} ok={fields.get('ok')} reached_title={fields.get('reached_title')} "
            f"phase={fields.get('final_phase')} ticks={fields.get('ticks')} trace_hash={fields.get('trace_hash')} "
            f"assets={fields.get('assets_loaded')} err={fields.get('error', '')!r} trace_sha={run.get('trace_sha256')}"
        )
    if evidence["controls"]:
        print("== controls summary ==")
        for name, entry in evidence["controls"].items():
            run = entry["run"]
            fields = run["fields"]
            print(
                f"  {name}: rc={run['rc']} ticks={fields.get('ticks')} trace_hash={fields.get('trace_hash')} "
                f"err={fields.get('error', '')!r} trace_lines={run.get('trace_lines')} trace_sha={run.get('trace_sha256')}"
            )

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=1, sort_keys=False) + "\n", encoding="utf-8")
        print(f"json_out={out_path} ({out_path.stat().st_size} bytes)")

    print(f"PAR01_AGENT13_CRASH_PROOF_{verdict}: total={summary['total']} passed={summary['passed']} failed={summary['failed']}")
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
