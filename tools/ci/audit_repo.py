#!/usr/bin/env python3
"""Repository hygiene audit for the Drunken Goddess Reflux PS4 port.

The audit enforces port-hygiene invariants on the committed repository tree
and on git history:

1. No original game binaries, archives, cooked assets or media.  A small,
   explicit allowlist of deterministic synthetic test fixtures / renderer
   goldens (with pinned SHA-256 digests and size caps) is permitted.
2. No secret-like literals, tokens, private keys or embedded URL credentials;
   no credential/key paths or tracked logs/build caches.
3. No iOS-port source files, project files, assets or actionable references
   (explicit clean-room prohibition statements, engine platform-name metadata,
   self-referential scanner rule names and the separate Taming Massage Parlor
   Unity/iOS recompile workstream scoped to ``docs/taming/``, ``taming/``,
   ``reports/taming/``, Taming reports and board tasks with area ``taming`` are
   distinguished and allowed).
4. No file larger than the configured threshold (default 5 MiB).
5. The root ``.gitignore`` covers the forbidden artifact categories, original
   dump directories, credential files, generated build/test/compiler outputs
   and logs.
6. Board/report invariants: ``board/tasks.json`` is structurally valid (unique
   IDs, valid dependencies, report path mapping) and all present task/helper
   reports pass the length/required-headings/no-unchecked-box gate; report
   attachments must be referenced by a report.
7. Git text attributes/LF policy: ``.gitattributes`` pins the repository text
   policy and no tracked text file outside ``-text``/allowlisted areas has CR
   or CRLF line endings.

History findings for forbidden artifacts and oversized blobs are errors unless
the historical path is an allowlisted synthetic fixture or the blob is a
pinned historical oversize exemption.  Secret hits in historical blobs are
reported as advisory warnings by default (force-pushing to rewrite history is
forbidden by the fleet rules); pass ``--strict-history-secrets`` to make them
fatal.  Secrets in the current tree are always fatal.

Usage:
    python tools/ci/audit_repo.py
    python tools/ci/audit_repo.py --ref origin/main --history-ref origin/main
    python tools/ci/audit_repo.py --max-file-mib 2
    python tools/ci/audit_repo.py --json
    python tools/ci/audit_repo.py --show-allowlist

Exit code 0 means PASS, 1 means one or more violations, 2 means usage/git
error.  Standard library only (Python 3.8+).
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

DEFAULT_MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB
REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Forbidden artifact classes
# ---------------------------------------------------------------------------

FORBIDDEN_EXTENSIONS: Dict[str, str] = {
    # Engine / host binaries, debug symbols and object files
    ".exe": "executable",
    ".dll": "executable",
    ".so": "executable",
    ".dylib": "executable",
    ".pdb": "debug-symbols",
    ".lib": "static-library",
    ".a": "static-library",
    ".o": "object-file",
    ".obj": "object-file",
    ".pyc": "bytecode",
    ".pyo": "bytecode",
    # Unreal Engine / IoStore cooked content and packages
    ".pak": "UE package",
    ".ucas": "IoStore container",
    ".utoc": "IoStore container",
    ".uasset": "cooked asset",
    ".uexp": "cooked asset",
    ".ubulk": "cooked asset",
    ".uptnl": "cooked asset",
    ".umap": "cooked map",
    ".ue": "UE asset",
    ".usmap": "UE mapping",
    ".locres": "localization data",
    ".locmeta": "localization metadata",
    ".sig": "signature",
    # Console / packaged build outputs
    ".ps4": "console package",
    ".pkg": "console package",
    ".self": "console executable",
    ".prx": "console module",
    ".sprx": "console module",
    ".oelf": "console executable",
    ".elf": "console executable",
    ".pup": "console update",
    ".sfo": "console metadata",
    ".iso": "disk image",
    ".img": "disk image",
    ".vpk": "game archive",
    ".nsp": "game archive",
    ".xci": "game archive",
    # Archives / large dumps
    ".zip": "archive",
    ".rar": "archive",
    ".7z": "archive",
    ".tar": "archive",
    ".gz": "archive",
    ".tgz": "archive",
    ".bz2": "archive",
    ".xz": "archive",
    ".zst": "archive",
    ".lz4": "archive",
    ".cab": "archive",
    # Audio
    ".wav": "audio",
    ".wem": "audio",
    ".ogg": "audio",
    ".mp3": "audio",
    ".flac": "audio",
    ".bnk": "audio bank",
    ".adx": "audio",
    ".hca": "audio",
    ".awb": "audio bank",
    ".acb": "audio bank",
    ".opus": "audio",
    ".m4a": "audio",
    ".aac": "audio",
    # Video
    ".mp4": "video",
    ".bk2": "video",
    ".usm": "video",
    ".mov": "video",
    ".avi": "video",
    ".wmv": "video",
    ".mkv": "video",
    ".webm": "video",
    # Images / fonts
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".gif": "image",
    ".tga": "image",
    ".dds": "image",
    ".bmp": "image",
    ".tif": "image",
    ".tiff": "image",
    ".ppm": "image",
    ".pgm": "image",
    ".pbm": "image",
    ".ico": "image",
    ".psd": "image",
    ".exr": "image",
    ".ttf": "font",
    ".otf": "font",
    ".ttc": "font",
    ".ufont": "font",
    ".woff": "font",
    ".woff2": "font",
    ".fnt": "font",
    # Raw pre-decoded video frames / uncompressed frame containers
    ".rgba": "raw frame container",
    ".dgfv": "raw frame container",
    ".yuv": "raw frame container",
    ".nv12": "raw frame container",
    ".p010": "raw frame container",
    # Fixture-only converted packs and raw synthetic payload blobs
    ".dgpack": "converted pack / fixture binary",
    ".bin": "raw binary payload / fixture binary",
    # Credential material
    ".pem": "credential material",
    ".key": "credential material",
    ".p12": "credential material",
    ".pfx": "credential material",
    ".jks": "credential material",
    ".keystore": "credential material",
    ".ppk": "credential material",
}

FORBIDDEN_BASENAMES = {
    ".env",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".git-credentials",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "credentials.json",
}

FORBIDDEN_PATH_SEGMENTS = {
    "original",
    "dgps4-cache",
    ".agent",
    ".ssh",
    ".gnupg",
    ".aws",
}

# iOS-port artifacts/paths.  The project is a clean-room PS4 port; no iOS-port
# repository, code, project files or assets may enter the tree.
IOS_FORBIDDEN_EXTENSIONS = {
    ".swift",
    ".m",
    ".mm",
    ".xcodeproj",
    ".xcworkspace",
    ".storyboard",
    ".xib",
    ".xcassets",
    ".plist",
    ".ipa",
    ".mobileprovision",
    ".entitlements",
    ".pbxproj",
}
IOS_FORBIDDEN_FILENAMES = {
    "podfile",
    "podfile.lock",
    "cartfile",
    "cartfile.resolved",
    "package.swift",
    "info.plist",
}
IOS_FORBIDDEN_SEGMENTS = {
    "ios-port",
    "ios_port",
    "iosport",
    "ios-port-artifacts",
}

# Text policy / board / report constants.
REQUIRED_GITATTRIBUTE_RULES = (
    "* text=auto eol=lf",
    "tests/fixtures/** -text",
    "*.dgpack -text",
    "*.ppm -text",
)
BOARD_PATH = "board/tasks.json"
BOARD_REQUIRED_FIELDS = (
    "id",
    "title",
    "area",
    "priority",
    "deps",
    "mode",
    "report",
    "brief",
    "acceptance",
)
# "taming" is the separate The Taming Massage Parlor Unity/iOS recompile
# workstream assigned by the project owner (NOT Drunken Goddess).
BOARD_AREAS = {"analysis", "assets", "core", "extraction", "gameplay", "ps4", "taming"}
TASK_REPORT_MIN_BYTES = 900
HELPER_REPORT_MIN_BYTES = 400
TASK_REPORT_HEADINGS = (
    "## Summary",
    "## Findings",
    "## Changes",
    "## Verification",
    "## Handoff / Next steps",
)
HELPER_REPORT_HEADINGS = ("## Summary", "## Verification")
_UNCHECKED_RE = re.compile(r"(?m)^\s*-\s*\[ \]\s+")
_REPORT_HEADING_RE = re.compile(r"(?m)^#{1,3}\s+\S")
_TASK_ID_RE = re.compile(r"^(?:[a-z][0-9]{2}|tam[0-9]{2})$")
_TAMING_TASK_ID_RE = re.compile(r"^tam[0-9]{2}$")

# Wave3 directories that must be visibly covered by the scanner/tests
# (including runtime/story/gameplay, asset compilers and analysis metadata).
WAVE3_COVERAGE_PREFIXES: Sequence[str] = (
    "src/assets/",
    "src/audio/",
    "src/avsync/",
    "src/core/",
    "src/gameplay/",
    "src/host/",
    "src/input/",
    "src/platform/",
    "src/render/",
    "src/replay/",
    "src/save/",
    "src/slice/",
    "src/story/",
    "src/text/",
    "src/ui/",
    "src/video/",
    "tools/assets/",
    "tools/rendering/",
    "analysis/metadata/",
    "analysis/gameplay/",
    "tests/assets/",
    "tests/gameplay/",
    "tests/slice/",
)

# Pinned immutable historical blobs that are accepted without rewriting
# history.  Only exact blob SHA + path + size match is exempted.
HISTORICAL_OVERSIZE_EXEMPTIONS: Dict[str, Dict[str, object]] = {
    "c9ebaa597406bb802859507b53ec7e88be932c0b": {
        "path": "analysis/extraction/manifest.jsonl",
        "bytes": 10406847,
        "reason": (
            "Pre-q05 monolithic extraction manifest (10,406,847 bytes) was split "
            "into three deterministic <=4 MiB line-boundary parts "
            "(manifest.part-000..002.jsonl) whose concatenation is byte-identical "
            "(sha256 e81eca7fcc3332decfbd75685e7379c4d8a8a7087845b7689e1f2459a2fa3772). "
            "The old blob remains in immutable history because force-pushing is forbidden."
        ),
    }
}

# ---------------------------------------------------------------------------
# Explicit synthetic fixture / golden allowlist
# ---------------------------------------------------------------------------

_DGPACK_SOURCE_GEN = (
    "python tools/assets/make_fixture.py --check tests/fixtures/dgpack "
    "(deterministic payload builders in tools/assets/make_fixture.py)"
)
_DGPACK_PACK_GEN = (
    "python tools/assets/make_fixture.py --check tests/fixtures/dgpack "
    "(bundles the synthetic sources listed in tests/fixtures/dgpack/manifest.json)"
)
_DGPACK_SOURCE_REASON = (
    "Deterministic synthetic dgpack payload written by tools/assets/make_fixture.py "
    "from fixed patterns/SHA-256 counters; no original game files or media."
)
_DGPACK_PACK_REASON = (
    "Deterministic synthetic .dgpack v1.0 fixture pack generated from the 13 "
    "synthetic sources in tests/fixtures/dgpack/manifest.json; no original game data."
)
_PPM_REASON = (
    "Procedural CPU-renderer golden frame emitted by `dg_render_tests --emit-golden` "
    "from the synthetic triangle/quad/textured scenes in tests/render/test_renderer.cpp; "
    "not an extracted game image."
)
_PPM_GEN = "dg_render_tests --emit-golden tests/render/golden"
_D05_PPM_REASON = (
    "Procedural UI text-renderer sample frame emitted by `dg_ui_text_demo` from "
    "host system fonts and synthetic layout strings; committed as the d05 sample "
    "artifact (960x540 P6, 1,555,215 bytes), not an extracted game image."
)
_D05_PPM_GEN = (
    "dg_ui_text_demo --out docs/artifacts/d05_sample_text.ppm "
    "(or --backend d04 --out docs/artifacts/d05_sample_text_d04.ppm)"
)
_R06_PPM_REASON = (
    "Deterministic UI extracted-screen runtime golden frame emitted by dg_ui_tests "
    "(test r06_extracted_wb_title_renders_deterministic_golden; 960x540 P6, "
    "1,555,215 bytes) from the committed extracted WB_Title layout dataset; "
    "not an extracted game image."
)
_R06_PPM_GEN = (
    "dg_ui_tests --out-dir <build>/ui_test_output (writes r06_title_golden.ppm); "
    "ctest -R dg_ui_title_golden_match compares it to docs/artifacts/r06_title_golden.ppm"
)
_MB_SOURCE_GEN = (
    "python tools/assets/check_manifest_builder_fixtures.py --check "
    "(deterministic synthetic bytes defined in that checker, matching e11 fixtures)"
)
_MB_SOURCE_REASON = (
    "Tiny deterministic synthetic manifest-builder fixture (procedure/pattern bytes, "
    "no original game content) from commit 358a665 / task e11; pinned by SHA-256."
)


def _allow(
    path: str,
    sha256: str,
    max_bytes: int,
    reason: str,
    generator: str,
    *,
    current: bool = True,
) -> Tuple[str, Dict[str, object]]:
    return path, {
        "sha256": sha256,
        "max_bytes": max_bytes,
        "reason": reason,
        "generator": generator,
        "current": current,
    }


_HIST_DGPACK_REASON = (
    "Superseded synthetic .dgpack prototype fixture added in commit 31c7c56 by "
    "tests/assets/synthetic_fixture.py (deterministic SHA-256 counter/pattern data; "
    "its fixtures README states no original game files); removed from current tree."
)
_HIST_DGPACK_GEN = (
    "python tests/assets/synthetic_fixture.py --work-dir build/dgpack_fixture "
    "--pack tests/assets/fixtures/synthetic.dgpack (historical commit 31c7c56)"
)

ALLOWED_FIXTURES: Dict[str, Dict[str, object]] = dict(
    [
        _allow(
            "tests/fixtures/dgpack/sample.dgpack",
            "eca6e06e2e1799b10b74482a5652995478abaa346f9283e89934e75c93f6f783",
            65536,
            _DGPACK_PACK_REASON,
            _DGPACK_PACK_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/audio/beep_pcm16.bin",
            "010da68ac550f10d9e512758cfd08694daf1d0874849b2aff1258e3ec6787042",
            16384,
            "Synthetic 8 kHz mono PCM16 sawtooth (DGFIX-AUDIO header); " + _DGPACK_SOURCE_REASON,
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/fonts/synthetic_glyphs.bin",
            "b6265417aafdb8decaba7ee8740f8858cd60fc109b1473ac6cfde78a133d481a",
            4096,
            "Synthetic 64x 8x8 1bpp glyph bitmap atlas (DGFIX-FONT header); not a real font.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/misc/empty.bin",
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            64,
            "Zero-byte synthetic payload for stored-empty test coverage.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/misc/empty_zlib.bin",
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            64,
            "Zero-byte synthetic payload forced through a zlib stream at pack time.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/misc/mixed_8k_fixed.bin",
            "e643a9717f34e28e7faf559d8fc00e8ffcfe234c096715e40b0a7aca3ec6df52",
            16384,
            "Synthetic 8 KiB mixed entropy payload for Z_FIXED Huffman coverage.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/misc/mixed_8k_lvl0.bin",
            "7016701fa94e6ea800964c985892c9c7e60d1f68f2088ca05169e13249da8616",
            16384,
            "Synthetic 8 KiB mixed entropy payload for zlib level-0 stored-block coverage.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/misc/random_2k.bin",
            "b647837d9b31adadf7fb0649ee77db323dee3a0d8276aacb1b28e3702aa8c313",
            8192,
            "Synthetic 2 KiB incompressible SHA-256 counter stream for stored-fallback coverage.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/misc/repetitive_48k.bin",
            "f90ffc88d61c7739d4a2ef43561bae27d2ab6c49329da96e6e70bd885c353a9e",
            65536,
            "Synthetic 48 KiB repetitive pattern for dynamic-Huffman/long-match coverage.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/textures/checker_rgba.bin",
            "da80443910c3e57fe9de6a80209baeb8e798aacc7ad323d74b70de425c3d6a81",
            16384,
            "Synthetic 32x32 RGBA checker texture payload (DGFIX-TEXTURE header); procedural, not game art.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/textures/gradient_r8.bin",
            "2fd488997f1043f3b06c9d5d1bb63ce0f54465f4570cf3637bc590763908f716",
            4096,
            "Synthetic 64x16 R8 gradient texture payload (DGFIX-TEXTURE header); procedural, not game art.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/dgpack/source/video/intro_rgb24.bin",
            "c14f2c4aa93ff210f01547fe9b46519800ce59412a4da15fef3f4d3519c19ff6",
            16384,
            "Synthetic 8-frame 16x16 RGB24 color-block video payload (DGFIX-VIDEO header); not game video.",
            _DGPACK_SOURCE_GEN,
        ),
        _allow(
            "tests/render/golden/quad_64x48.ppm",
            "d31755841c8ab7d93a9f9984ace1dd4ed38f324ddb431c56e86f936bcbee46a2",
            32768,
            _PPM_REASON,
            _PPM_GEN,
        ),
        _allow(
            "tests/render/golden/textured_32x32.ppm",
            "b51f89cbdde1b04a5c6bd3d843a5c43d800036d8ef963df10f41b48539a262f7",
            16384,
            _PPM_REASON,
            _PPM_GEN,
        ),
        _allow(
            "tests/render/golden/triangle_32x32.ppm",
            "e007cdc510b66062401128f4b7fe2d43ad31c69108ccce538d71872a5959a824",
            16384,
            _PPM_REASON,
            _PPM_GEN,
        ),
        _allow(
            "docs/artifacts/d05_sample_text.ppm",
            "a261806a57fe3b74091995a1f7d095eb680fe0fd7bf2bf2ea8223338a3067ed0",
            2000000,
            _D05_PPM_REASON,
            _D05_PPM_GEN,
        ),
        _allow(
            "docs/artifacts/d05_sample_text_d04.ppm",
            "a0c6bf6f6bd2788a83c437b383fa539286107eebdbb3e6cfc87578609517fdf9",
            2000000,
            _D05_PPM_REASON,
            _D05_PPM_GEN,
        ),
        _allow(
            "docs/artifacts/r06_title_golden.ppm",
            "02c3fce4ba0c30d4bd125fae99589c4077916077aa4f47efc2c380b8311e1745",
            2000000,
            _R06_PPM_REASON,
            _R06_PPM_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/audio/bgm_title_theme.bin",
            "b39ce6572138c0b7173e7dd0e6837461410dc50b505156e9de731e2f5cf9436c",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=11, d=29, n=2048).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/audio/se_click.bin",
            "f75e9fe66ffe91b519d2529200b650e256bcc684b881fba8cdae3489c2ff10e8",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=7, d=23, n=512).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/audio/voice_tutorial_01.bin",
            "31abbc590fb06d37e703bb02e48f75c17601697d13e6e476961a97c6451b87f6",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=4, d=31, n=1024).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/data/raw_probe.bin",
            "e0e7c059db06939539da5e1e3eb665f003da755749f8ada5e89f9d308283e30f",
            4096,
            _MB_SOURCE_REASON + " LCG x=1664525*x+1013904223 seed 0x12345678, high byte.",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/fonts/glyph_atlas.bin",
            "5763dd37433372e7aa849e278c414d53b73cbff671f774a8c6bb34b3c2fbf809",
            4096,
            _MB_SOURCE_REASON + " Repeating ASCII glyph-atlas label (19x33 bytes).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/fonts/ui_regular.bin",
            "7183fd1625231eed772405fb968b5c82b1219509c56cddc224839041bb78713e",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=2, d=19, n=256).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/shaders/gnm_fullscreen.bin",
            "06ca10023649e2cff1a28c88e62aa6d8d72769c7bdf867716599291f403351ce",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=3, d=11, n=64).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/textures/chara_fam_albedo.bin",
            "72308eeeeeeefd2d990b098ff9f38a6089348e64260d804b72b493edfac8f208",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=9, d=13, n=256).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/textures/ui_title_bg.bin",
            "2d7f580fd47106545e24f104f1eef10e75818a87473ffe9a43ac698a39dde7f2",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=1, d=7, n=256).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/fixtures/manifest_builder/source/video/intro_synthetic.bin",
            "330975cd0c71f1d040190f459e746a6b7a4338a605138ec6e6dcdbbfba8a819d",
            4096,
            _MB_SOURCE_REASON + " Arithmetic byte pattern (a=13, d=37, n=1500).",
            _MB_SOURCE_GEN,
        ),
        _allow(
            "tests/assets/fixtures/synthetic.dgpack",
            "f39472e068584c32f10407e128f9caffcc42f956b193552c5c5eb9ff4d325ee6",
            131072,
            _HIST_DGPACK_REASON,
            _HIST_DGPACK_GEN,
            current=False,
        ),
    ]
)

# ---------------------------------------------------------------------------
# Secret-like pattern rules (reported with value redacted)
# ---------------------------------------------------------------------------

_PLACEHOLDER_RE = re.compile(
    r"(?i)(?:^[$<{]|\$\{|\$env:|process\.env|os\.environ|<[^>]+>|"
    r"changeme|change_me|example|placeholder|redacted|dummy|sample|"
    r"your[_-]|x{4,}|\.\.\.)"
)

SINGLE_LINE_SECRET_RULES: Sequence[Tuple[str, re.Pattern[str]]] = (
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github-fine-grained-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws-access-key-id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    (
        "private-key-block",
        re.compile(
            r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----"
        ),
    ),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("openai-key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    (
        "tailscale-key",
        re.compile(r"\btskey-(?:auth|api|client|tailnet)-[A-Za-z0-9_-]{10,}\b"),
    ),
    ("stripe-key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    (
        "jwt",
        re.compile(
            r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
        ),
    ),
    ("npm-token", re.compile(r"\bnpm_[A-Za-z0-9]{30,}\b")),
    ("pypi-token", re.compile(r"\bpypi-[A-Za-z0-9_-]{30,}\b")),
    ("gitlab-token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("docker-pat", re.compile(r"\bdckr_pat_[A-Za-z0-9_-]{20,}\b")),
    (
        "url-embedded-credentials",
        re.compile(r"\bhttps?://[^\s/:@]+:[^\s/@]{4,}@[^\s]+"),
    ),
    (
        "bearer-literal",
        re.compile(
            r"(?i)\bAuthorization\s*[:=]\s*[\"']?Bearer\s+(?!\$)[A-Za-z0-9._~+/=-]{20,}"
        ),
    ),
    (
        "literal-credential-assignment",
        re.compile(
            r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|"
            r"auth[_-]?token|client[_-]?secret)\b\s*(?:=|:)\s*(['\"])([^'\"\n]{8,})\1"
        ),
    ),
)

_PASSWORD_KEY_RE = re.compile(r"(?i)^\s*(?:password|passwd|pwd|secret|token)\s*:\s*$")
_DEFAULT_VALUE_RE = re.compile(r"(?i)^\s*default\s*:\s*(['\"]?)([^'\"#\n]+?)\1\s*(?:#.*)?$")

# ---------------------------------------------------------------------------
# .gitignore coverage requirements
# ---------------------------------------------------------------------------

REQUIRED_IGNORE_SAMPLES: Sequence[Tuple[str, str]] = (
    ("original/Content/example.txt", "original game dump directory"),
    ("dgps4-cache/notes.txt", "dgps4-cache directory"),
    (".agent/state.json", "agent runtime state directory"),
    ("__pycache__/module.cpython-312.pyc", "Python bytecode cache"),
    ("build/CMakeCache.txt", "build output directory"),
    ("dist/bundle.txt", "dist output directory"),
    ("Content/game.txt", "root Content directory"),
    ("samples/evil.exe", ".exe"),
    ("libs/evil.dll", ".dll"),
    ("symbols.pdb", ".pdb"),
    ("Content/game.pak", ".pak"),
    ("Content/game.ucas", ".ucas"),
    ("Content/game.utoc", ".utoc"),
    ("Content/game.uasset", ".uasset"),
    ("Content/game.uexp", ".uexp"),
    ("Content/game.ubulk", ".ubulk"),
    ("Content/game.uptnl", ".uptnl"),
    ("Content/game.umap", ".umap"),
    ("Content/game.ue", ".ue"),
    ("Content/game.usmap", ".usmap"),
    ("Content/game.locres", ".locres"),
    ("Content/game.locmeta", ".locmeta"),
    ("Content/game.sig", ".sig"),
    ("audio/x.wav", ".wav"),
    ("audio/x.wem", ".wem"),
    ("audio/x.ogg", ".ogg"),
    ("audio/x.mp3", ".mp3"),
    ("audio/x.flac", ".flac"),
    ("audio/x.bnk", ".bnk"),
    ("audio/x.adx", ".adx"),
    ("audio/x.hca", ".hca"),
    ("audio/x.awb", ".awb"),
    ("audio/x.acb", ".acb"),
    ("audio/x.opus", ".opus"),
    ("audio/x.m4a", ".m4a"),
    ("audio/x.aac", ".aac"),
    ("video/x.mp4", ".mp4"),
    ("video/x.usm", ".usm"),
    ("video/x.bk2", ".bk2"),
    ("video/x.mov", ".mov"),
    ("video/x.avi", ".avi"),
    ("video/x.mkv", ".mkv"),
    ("video/x.webm", ".webm"),
    ("images/x.png", ".png"),
    ("images/x.jpg", ".jpg"),
    ("images/x.jpeg", ".jpeg"),
    ("images/x.webp", ".webp"),
    ("images/x.gif", ".gif"),
    ("images/x.tga", ".tga"),
    ("images/x.dds", ".dds"),
    ("images/x.bmp", ".bmp"),
    ("images/x.tif", ".tif"),
    ("images/x.tiff", ".tiff"),
    ("images/x.ppm", ".ppm"),
    ("images/x.pgm", ".pgm"),
    ("images/x.pbm", ".pbm"),
    ("images/x.psd", ".psd"),
    ("images/x.exr", ".exr"),
    ("fonts/x.ttf", ".ttf"),
    ("fonts/x.otf", ".otf"),
    ("fonts/x.ttc", ".ttc"),
    ("fonts/x.ufont", ".ufont"),
    ("fonts/x.woff", ".woff"),
    ("fonts/x.woff2", ".woff2"),
    ("fonts/x.fnt", ".fnt"),
    ("archives/dump.zip", ".zip"),
    ("archives/dump.rar", ".rar"),
    ("archives/dump.7z", ".7z"),
    ("archives/dump.tar", ".tar"),
    ("archives/dump.gz", ".gz"),
    ("archives/dump.tgz", ".tgz"),
    ("archives/dump.bz2", ".bz2"),
    ("archives/dump.xz", ".xz"),
    ("archives/dump.zst", ".zst"),
    ("frames/frame.rgba", ".rgba"),
    ("frames/frame.dgfv", ".dgfv"),
    ("frames/frame.yuv", ".yuv"),
    ("frames/frame.nv12", ".nv12"),
    ("frames/frame.p010", ".p010"),
    ("packs/blob.bin", ".bin"),
    ("packs/test.dgpack", ".dgpack"),
    ("build/out.ps4", ".ps4"),
    ("build/out.pkg", ".pkg"),
    ("build/out.self", ".self"),
    ("build/out.prx", ".prx"),
    ("build/out.sprx", ".sprx"),
    ("build/out.oelf", ".oelf"),
    ("build/out.elf", ".elf"),
    ("build/out.iso", ".iso"),
    ("build/out.img", ".img"),
    ("certs/server.pem", ".pem"),
    ("certs/server.key", ".key"),
    ("certs/server.p12", ".p12"),
    ("certs/server.pfx", ".pfx"),
    ("certs/server.jks", ".jks"),
    ("certs/server.keystore", ".keystore"),
    (".env", ".env"),
    (".env.local", ".env.*"),
    ("ssh/id_rsa", "id_rsa"),
    ("ssh/id_ed25519", "id_ed25519"),
    (".npmrc", ".npmrc"),
    (".pypirc", ".pypirc"),
    (".git-credentials", ".git-credentials"),
    (".ssh/id_rsa", ".ssh directory"),
    ("objects/mod.pyc", ".pyc"),
    # Generated build/test/compiler outputs and logs (wave3 coverage).
    ("src/story/build/generated_story.json", "build output inside source tree"),
    ("tools/rendering/probe/obj/project.assets.json", ".NET obj output"),
    ("tools/rendering/probe/bin/Debug/Probe.dll", ".NET Debug bin output"),
    ("tools/rendering/probe/bin/Release/Probe.dll", ".NET Release bin output"),
    ("tests/assets/TestResults/results.trx", "test results"),
    ("tests/assets/CMakeFiles/generated.txt", "CMake internal files"),
    ("compile_commands.json", "compile commands database"),
    ("CMakeCache.txt", "CMake cache"),
    ("coverage/lcov.info", "coverage output"),
    ("htmlcov/index.html", "HTML coverage report"),
    (".coverage", "coverage data"),
    (".pytest_cache/v/cache/lastfailed", "pytest cache"),
    (".mypy_cache/3.12/state.json", "mypy cache"),
    (".ruff_cache/state", "ruff cache"),
    ("node_modules/pkg/index.js", "node modules"),
    (".venv/bin/python", "virtual environment"),
    ("tools/gameplay/cue_meta_dump/census.log", "log file"),
    ("src/gameplay/scratch.tmp", "temp file"),
    ("src/gameplay/backup.bak", "backup file"),
    (".DS_Store", "macOS metadata"),
    ("Thumbs.db", "Windows thumbnail cache"),
)

# ---------------------------------------------------------------------------
# Data types / helpers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    kind: str
    path: str
    message: str
    rule: str = ""
    line: int = 0
    blob: str = ""

    def as_dict(self) -> Dict[str, object]:
        data: Dict[str, object] = {
            "kind": self.kind,
            "path": self.path,
            "message": self.message,
        }
        if self.rule:
            data["rule"] = self.rule
        if self.line:
            data["line"] = self.line
        if self.blob:
            data["blob"] = self.blob
        return data


@dataclass
class TreeEntry:
    path: str
    size: int
    mode: str = ""
    sha: str = ""
    data: Optional[bytes] = None


@dataclass
class AuditResult:
    root: str
    tree_label: str
    tree_commit: str = ""
    history_label: str = ""
    history_commits: int = 0
    history_shallow: bool = False
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES
    tree_files: int = 0
    tree_bytes: int = 0
    tree_text_scanned: int = 0
    allowlist_current_matched: List[str] = field(default_factory=list)
    allowlist_history_matched: List[str] = field(default_factory=list)
    gitignore_required: int = 0
    gitignore_covered: int = 0
    board_tasks: int = 0
    task_reports_checked: int = 0
    helper_reports_checked: int = 0
    report_attachments_checked: int = 0
    ios_references_checked: int = 0
    wave3_coverage: Dict[str, int] = field(default_factory=dict)
    history_paths: int = 0
    history_blobs: int = 0
    history_oversize_exemptions: List[str] = field(default_factory=list)
    tree_violations: List[Finding] = field(default_factory=list)
    history_violations: List[Finding] = field(default_factory=list)
    history_secret_warnings: List[Finding] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    history_skipped: bool = False
    strict_history_secrets: bool = False

    @property
    def errors(self) -> List[Finding]:
        return self.tree_violations + self.history_violations

    @property
    def passed(self) -> bool:
        if self.tree_violations or self.history_violations:
            return False
        if self.strict_history_secrets and self.history_secret_warnings:
            return False
        return True


def run_git(root: Path, args: Sequence[str], *, input_bytes: Optional[bytes] = None) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(root)] + list(args),
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {' '.join(args)} failed ({proc.returncode}): {err}")
    return proc.stdout


def git_repo_root(root: Path) -> Optional[Path]:
    try:
        out = run_git(root, ["rev-parse", "--show-toplevel"])
    except (RuntimeError, OSError):
        return None
    text = out.decode("utf-8", "surrogateescape").strip()
    if not text:
        return None
    return Path(text)


def read_git_blobs_batch(root: Path, shas: Sequence[str]) -> Dict[str, bytes]:
    """Read many git blobs in one `git cat-file --batch` invocation."""
    if not shas:
        return {}
    unique = list(dict.fromkeys(shas))
    payload = ("\n".join(unique) + "\n").encode("ascii")
    out = run_git(root, ["cat-file", "--batch"], input_bytes=payload)
    result: Dict[str, bytes] = {}
    pos = 0
    for sha in unique:
        nl = out.find(b"\n", pos)
        if nl < 0:
            break
        header = out[pos:nl].decode("utf-8", "replace")
        pos = nl + 1
        parts = header.split()
        if len(parts) < 2 or parts[1] == "missing":
            continue
        obj_type = parts[1]
        if obj_type != "blob":
            continue
        size = int(parts[2])
        data = out[pos : pos + size]
        pos += size + 1  # trailing newline
        result[sha] = data
    return result


def _decode_text(data: bytes) -> Optional[str]:
    if b"\x00" in data[:8192]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


@dataclass(frozen=True)
class SecretHit:
    rule: str
    line: int


def scan_text_secrets(text: str) -> List[SecretHit]:
    """Scan already-decoded text line-by-line; never return secret values."""
    hits: List[SecretHit] = []
    lines = text.splitlines()
    for lineno, line in enumerate(lines, 1):
        for rule_name, rx in SINGLE_LINE_SECRET_RULES:
            for match in rx.finditer(line):
                if rule_name in ("literal-credential-assignment",):
                    value = match.group(2)
                    if _PLACEHOLDER_RE.search(value):
                        continue
                hits.append(SecretHit(rule_name, lineno))
        if _PASSWORD_KEY_RE.match(line):
            for look in range(lineno, min(lineno + 6, len(lines) + 1)):
                candidate = lines[look - 1]
                m = _DEFAULT_VALUE_RE.match(candidate)
                if not m:
                    continue
                value = m.group(2).strip()
                if not value or _PLACEHOLDER_RE.search(value):
                    continue
                hits.append(SecretHit("yaml-credential-default", look))
                break
    return hits


def scan_bytes_secrets(data: bytes) -> List[SecretHit]:
    text = _decode_text(data)
    if text is None:
        return []
    return scan_text_secrets(text)


def classify_forbidden_path(path: str) -> Optional[str]:
    posix = path.replace("\\", "/")
    lower = posix.lower()
    parts = lower.split("/")
    filename = parts[-1]
    for seg in parts[:-1]:
        if seg in FORBIDDEN_PATH_SEGMENTS:
            return f"forbidden directory segment '{seg}'"
    if filename in FORBIDDEN_BASENAMES or filename.startswith(".env."):
        return f"credential filename ({filename})"
    suffix = PurePosixPath(lower).suffix
    if suffix in FORBIDDEN_EXTENSIONS:
        return f"{FORBIDDEN_EXTENSIONS[suffix]} ({suffix})"
    return None


def classify_ios_port_path(path: str) -> Optional[str]:
    """Return a reason when a path is an iOS-port artifact/project path."""
    posix = path.replace("\\", "/")
    lower = posix.lower()
    parts = lower.split("/")
    filename = parts[-1]
    for seg in parts[:-1]:
        if seg in IOS_FORBIDDEN_SEGMENTS:
            return f"iOS-port directory segment '{seg}'"
        seg_suffix = PurePosixPath(seg).suffix
        if seg_suffix in IOS_FORBIDDEN_EXTENSIONS:
            return f"iOS-port bundle directory ({seg_suffix})"
    if filename in IOS_FORBIDDEN_FILENAMES:
        return f"iOS-port project filename ({filename})"
    suffix = PurePosixPath(lower).suffix
    if suffix in IOS_FORBIDDEN_EXTENSIONS:
        return f"iOS-port artifact ({suffix})"
    return None


# Strong markers that only occur in real iOS/Swift/Objective-C/Xcode code.
_IOS_CODE_MARKER_RE = re.compile(
    r"(?i)(?:"
    r"\b(?:UIKit|SwiftUI|UIViewController|UIApplication|SKScene|"
    r"XCUIApplication|CocoaPods|TestFlight|mobileprovision|xcodebuild)\b"
    r"|\.(?:swift|storyboard|xib|xcassets|xcworkspace|xcodeproj|ipa|pbxproj)\b"
    r"|\b(?:Podfile(?:\.lock)?|Info\.plist)\b"
    r")"
)
_IOS_PORT_REF_RE = re.compile(r"(?i)\bios[-_ ]port\b|\bobjective-c\b|\bobjc\b")
_IOS_PLATFORM_RE = re.compile(r"(?i)\b(?:ios|iphone|ipad|ipod)\b")
_IOS_POLICY_CONTEXT_RE = re.compile(
    r"(?i)(?:\bnever\b|\bno\b|\bnot\b|\bnone\b|\bwithout\b|"
    r"\bprohibit(?:ed|ion)?\b|\bforbid(?:den)?\b|\bexclude[ds]?\b|\bavoid\b|"
    r"clean[- ]room|\bmust\s+not\b|\bdo\s+not\b|\bfree\s+of\b|n't\b|"
    r"\brefuse[ds]?\b|\bdisallow(?:ed)?\b)"
)
_IOS_SAFE_PLATFORM_RE = re.compile(
    r"(?i)mac\s*/\s*ios|ios\s*/\s*mac|ios_port_used\"\s*:\s*false"
)
_STD_IOS_RE = re.compile(r"(?i)std::\s*ios(?:_base)?(?:::\w+)?")
_IOS_QUICK_TOKENS = (
    "ios",
    "iphone",
    "ipad",
    "ipod",
    "uikit",
    "swiftui",
    "uiviewcontroller",
    "uiapplication",
    "skscene",
    "xcuiapplication",
    "cocoapods",
    "testflight",
    "mobileprovision",
    "xcodebuild",
    "swift",
    "storyboard",
    "xib",
    "xcassets",
    "xcworkspace",
    "xcodeproj",
    ".ipa",
    "pbxproj",
    "podfile",
    "info.plist",
    "objective-c",
    "objc",
)
# The scanner source and its tests intentionally contain the marker literals.
_IOS_SELF_SCAN_EXEMPT = {"tools/ci/audit_repo.py", "tools/ci/test_audit_repo.py"}
# Vendored third-party decoder (public-domain stb_image.h): upstream comments/API
# name its "iPhone PNG" (CgBI) handling; unrelated to the clean-room iOS port.
_IOS_VENDOR_SCAN_EXEMPT = {"tools/assets/native/third_party/stb_image.h"}
_IOS_POLICY_DOC_PREFIXES = (
    "docs/",
    "reports/",
    "board/",
    "README.md",
    "AGENTS.md",
    "agent-kit/AGENTS.md",
    "tools/ci/README.md",
)
# The Taming Massage Parlor workstream is a separate Unity/iOS recompile project
# explicitly assigned by the project owner (NOT Drunken Goddess and not the
# forbidden iOS port).  Its docs, deliverables and board task entries legitimately
# name iOS targets and Unity/Xcode build tooling (xcodebuild, Info.plist,
# *.xcodeproj/project.pbxproj, *.ipa).  Those platform/build-tooling references
# are allowed only inside Taming-scoped paths / board tasks with area "taming";
# real iOS-port code markers outside that scope and explicit iOS-port/ObjC
# references anywhere (including Taming scope) remain fatal.
_TAMING_SCOPE_PATH_PREFIXES = ("docs/taming/", "taming/", "reports/taming/")
_TAMING_SCOPE_REPORT_RE = re.compile(
    r"^reports/(?:helpers|tasks)/tam[0-9]{2}(?:-|\.)"
)
_TAMING_ALLOWED_CODE_TOKENS_RE = re.compile(
    r"(?i)\b(?:xcodebuild|Info\.plist)\b|"
    r"\.(?:xcodeproj|xcworkspace|pbxproj|ipa)\b"
)
# Self-referential scanner rule identifiers (for example "ios-reference" in
# hygiene notes/reports) are not iOS references.
_IOS_SELF_RULE_RE = re.compile(
    r"(?i)\bios[-_](?:reference|port-reference|code-marker|platform-reference)\b"
)


def _is_taming_text_path(posix_path: str) -> bool:
    return posix_path.startswith(_TAMING_SCOPE_PATH_PREFIXES) or bool(
        _TAMING_SCOPE_REPORT_RE.match(posix_path)
    )


def _board_taming_line_numbers(text: str) -> set:
    """Return 1-based line numbers inside board tasks with area "taming".

    ``board/tasks.json`` is scanned as plain text, so a flagged line inside a
    Taming workstream task entry (``area: "taming"`` or a ``tamNN`` id) must be
    attributed to that task scope.  The board JSON is parsed structurally
    (string-aware brace matching from the ``"tasks"`` array) so formatting
    changes do not silently widen the scope.
    """
    if '"taming"' not in text:
        return set()
    match = re.search(r'"tasks"\s*:\s*\[', text)
    if match is None:
        return set()
    n = len(text)
    i = match.end()
    depth = 1
    obj_start: Optional[int] = None
    in_string = False
    escaped = False
    spans: List[Tuple[int, int]] = []
    while i < n:
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            if ch == "{" and depth == 1 and obj_start is None:
                obj_start = i
            depth += 1
        elif ch in "]}":
            if ch == "}" and depth == 2 and obj_start is not None:
                spans.append((obj_start, i + 1))
                obj_start = None
            depth -= 1
            if depth <= 0:
                break
        i += 1
    if not spans:
        return set()
    newlines = [pos for pos, ch in enumerate(text) if ch == "\n"]
    lines: set = set()
    for start, end in spans:
        try:
            obj = json.loads(text[start:end])
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        tid = obj.get("id")
        if obj.get("area") == "taming" or (
            isinstance(tid, str) and bool(_TAMING_TASK_ID_RE.match(tid))
        ):
            first = bisect.bisect_right(newlines, start) + 1
            last = bisect.bisect_right(newlines, end - 1) + 1
            lines.update(range(first, last + 1))
    return lines


def scan_ios_references(path: str, text: str) -> List[Tuple[str, int]]:
    """Scan decoded text for iOS-port code/artifact references.

    Explicit clean-room prohibition statements (for example "never use the iOS
    port"), C++ ``std::ios``, Unreal platform metadata enum values (``"IOS"``),
    third-party platform comments (``Mac/iOS``), self-referential scanner rule
    names (``ios-reference`` and friends) and Taming workstream platform/build
    tooling references (scoped to Taming paths and board tasks with area
    ``taming``) are allowed.  Returns ``(rule, line_number)`` pairs without
    echoing the full line.
    """
    posix_path = path.replace("\\", "/")
    if posix_path in _IOS_SELF_SCAN_EXEMPT or posix_path in _IOS_VENDOR_SCAN_EXEMPT:
        return []
    policy_doc = posix_path.startswith(_IOS_POLICY_DOC_PREFIXES)
    taming_path = _is_taming_text_path(posix_path)
    taming_board_lines = (
        _board_taming_line_numbers(text) if posix_path == BOARD_PATH else set()
    )
    hits: List[Tuple[str, int]] = []
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        low = line.lower()
        if not any(tok in low for tok in _IOS_QUICK_TOKENS):
            continue
        lineno = idx + 1
        # C++ iostreams (`std::ios::binary`) are not iOS references.
        cleaned = _STD_IOS_RE.sub("", line)
        cleaned = _IOS_SELF_RULE_RE.sub("", cleaned)
        context = "\n".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)])
        context = _STD_IOS_RE.sub("", context)
        policy_context = bool(_IOS_POLICY_CONTEXT_RE.search(context))
        in_taming_scope = taming_path or (lineno in taming_board_lines)
        marker_text = (
            _TAMING_ALLOWED_CODE_TOKENS_RE.sub("", cleaned)
            if in_taming_scope
            else cleaned
        )
        if _IOS_CODE_MARKER_RE.search(marker_text):
            # Documentation may mention a forbidden marker only as part of a
            # clean-room prohibition statement; real code markers stay fatal.
            if policy_doc and policy_context:
                continue
            hits.append(("ios-code-marker", lineno))
            continue
        if _IOS_PORT_REF_RE.search(cleaned):
            if not policy_context:
                hits.append(("ios-port-reference", lineno))
            continue
        if _IOS_PLATFORM_RE.search(cleaned):
            stripped = line.strip()
            if posix_path == "analysis/metadata/engine.json" and (
                stripped in ('"IOS"', '"IOS",', "'IOS'", "'IOS',")
            ):
                continue
            if _IOS_SAFE_PLATFORM_RE.search(line):
                continue
            if policy_context or in_taming_scope:
                continue
            hits.append(("ios-platform-reference", lineno))
    return hits


_GENERATED_DIR_SEGMENTS = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "CMakeFiles",
    "TestResults",
    "obj",
    "build",
    "dist",
    "out",
    "coverage",
    "htmlcov",
    ".vs",
    ".idea",
    ".venv",
    "venv",
    ".cache",
    ".tox",
}
_GENERATED_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".log",
    ".tmp",
    ".bak",
    ".swp",
    ".orig",
    ".rej",
    ".gcda",
    ".gcno",
    ".profraw",
    ".trx",
    ".ninja_log",
    ".ninja_deps",
    ".suo",
    ".user",
}
_GENERATED_BASENAMES = {
    ".DS_Store",
    "Thumbs.db",
    "CMakeCache.txt",
    "compile_commands.json",
    ".coverage",
}


def classify_generated_artifact_path(path: str) -> Optional[str]:
    """Identify tracked generated files/caches/logs that must stay ignored."""
    posix = path.replace("\\", "/")
    parts = posix.split("/")
    filename = parts[-1]
    for seg in parts[:-1]:
        if seg in _GENERATED_DIR_SEGMENTS:
            return f"generated/cache directory '{seg}'"
    lower = filename.lower()
    if filename in _GENERATED_BASENAMES or filename.startswith(".coverage."):
        return f"generated file ({filename})"
    if lower.endswith("~"):
        return "editor backup file"
    suffix = PurePosixPath(lower).suffix
    if suffix in _GENERATED_SUFFIXES:
        return f"generated/log file ({suffix})"
    if "/bin/Debug/" in posix or "/bin/Release/" in posix:
        return ".NET Debug/Release binary output"
    return None


def is_oversize_exemption(sha: str, size: int, path: str) -> bool:
    entry = HISTORICAL_OVERSIZE_EXEMPTIONS.get(sha)
    if not entry:
        return False
    return str(entry["path"]) == path and int(entry["bytes"]) == size


# ---------------------------------------------------------------------------
# Git attributes (.gitattributes) simple evaluator for -text/line endings
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GitAttrRule:
    pattern: str
    text: bool


def parse_gitattributes(text: str) -> List[GitAttrRule]:
    rules: List[GitAttrRule] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        # Ignore comments after whitespace-hash for these simple policy files.
        bits = line.split()
        if len(bits) < 2:
            continue
        pattern = bits[0]
        attrs = bits[1:]
        if "-text" in attrs:
            text_flag = False
        elif any(
            a == "text" or a.startswith("text=") or a.startswith("eol=")
            for a in attrs
        ):
            text_flag = True
        else:
            continue
        rules.append(GitAttrRule(pattern, text_flag))
    return rules


def _gitattr_pattern_matches(pattern: str, path: str) -> bool:
    if "/" in pattern:
        return bool(_glob_to_regex(pattern).match(path))
    return bool(_glob_to_regex(pattern).match(path.rsplit("/", 1)[-1]))


def gitattr_is_text(path: str, rules: Sequence[GitAttrRule]) -> bool:
    # Default repository policy: text=auto eol=lf.
    is_text = True
    for rule in rules:
        if _gitattr_pattern_matches(rule.pattern, path):
            is_text = rule.text
    return is_text


# ---------------------------------------------------------------------------
# Board and report validation
# ---------------------------------------------------------------------------


def _report_gate_errors(
    rel: str,
    raw: bytes,
    *,
    helper: bool,
) -> List[str]:
    errors: List[str] = []
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"{rel}: not valid UTF-8 ({exc})"]
    min_bytes = HELPER_REPORT_MIN_BYTES if helper else TASK_REPORT_MIN_BYTES
    if len(raw) < min_bytes:
        errors.append(f"{rel}: too short ({len(raw)} bytes, need >= {min_bytes})")
    if _UNCHECKED_RE.search(text):
        errors.append(f"{rel}: contains unchecked '- [ ]' checklist items")
    if len(_REPORT_HEADING_RE.findall(text)) < 2:
        errors.append(f"{rel}: needs Markdown section headings (at least 2)")
    required = HELPER_REPORT_HEADINGS if helper else TASK_REPORT_HEADINGS
    for heading in required:
        if heading not in text:
            errors.append(f"{rel}: missing required heading '{heading}'")
    return errors


def validate_board_and_reports(
    entries: Sequence[TreeEntry],
    result: AuditResult,
) -> None:
    data_by_path = {e.path: (e.data or b"") for e in entries}
    board_raw = data_by_path.get(BOARD_PATH)
    board_ids: set = set()
    if board_raw is None:
        result.tree_violations.append(
            Finding("board", BOARD_PATH, "board/tasks.json is missing")
        )
    else:
        try:
            board = json.loads(board_raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            result.tree_violations.append(
                Finding("board", BOARD_PATH, f"invalid JSON: {exc}")
            )
            board = None
        if board is not None:
            if not isinstance(board, dict):
                result.tree_violations.append(
                    Finding("board", BOARD_PATH, "top-level JSON must be an object")
                )
            else:
                for key in ("schema", "generated", "wave", "description", "tasks"):
                    if key not in board:
                        result.tree_violations.append(
                            Finding("board", BOARD_PATH, f"missing top-level key '{key}'")
                        )
                tasks = board.get("tasks")
                if not isinstance(tasks, list) or not tasks:
                    result.tree_violations.append(
                        Finding("board", BOARD_PATH, "'tasks' must be a non-empty list")
                    )
                    tasks = []
                seen: set = set()
                dep_records: List[Tuple[str, List[str]]] = []
                for idx, task in enumerate(tasks):
                    prefix = f"tasks[{idx}]"
                    if not isinstance(task, dict):
                        result.tree_violations.append(
                            Finding("board", BOARD_PATH, f"{prefix}: task must be an object")
                        )
                        continue
                    missing = [f for f in BOARD_REQUIRED_FIELDS if f not in task]
                    for fieldname in missing:
                        result.tree_violations.append(
                            Finding(
                                "board",
                                BOARD_PATH,
                                f"{prefix}: missing required field '{fieldname}'",
                            )
                        )
                    tid = task.get("id")
                    if not isinstance(tid, str) or not _TASK_ID_RE.match(tid):
                        result.tree_violations.append(
                            Finding("board", BOARD_PATH, f"{prefix}: invalid task id {tid!r}")
                        )
                        tid = f"index-{idx}"
                    else:
                        prefix = f"task {tid}"
                        if tid in seen:
                            result.tree_violations.append(
                                Finding("board", BOARD_PATH, f"duplicate task id '{tid}'")
                            )
                        seen.add(tid)
                        board_ids.add(tid)
                    for name in ("title", "brief", "acceptance", "mode"):
                        value = task.get(name)
                        if not isinstance(value, str) or not value.strip():
                            result.tree_violations.append(
                                Finding(
                                    "board",
                                    BOARD_PATH,
                                    f"{prefix}: field '{name}' must be a non-empty string",
                                )
                            )
                    area = task.get("area")
                    if area not in BOARD_AREAS:
                        result.tree_violations.append(
                            Finding(
                                "board",
                                BOARD_PATH,
                                f"{prefix}: unknown area {area!r}",
                            )
                        )
                    priority = task.get("priority")
                    if isinstance(priority, bool) or not isinstance(priority, int):
                        result.tree_violations.append(
                            Finding(
                                "board",
                                BOARD_PATH,
                                f"{prefix}: priority must be an integer",
                            )
                        )
                    deps = task.get("deps")
                    if not isinstance(deps, list) or any(
                        not isinstance(d, str) for d in deps
                    ):
                        result.tree_violations.append(
                            Finding(
                                "board",
                                BOARD_PATH,
                                f"{prefix}: deps must be a list of task ids",
                            )
                        )
                        deps = []
                    dep_records.append((str(tid), list(deps)))
                    report = task.get("report")
                    if area == "taming":
                        expected_report = f"reports/taming/{tid}.md"
                    else:
                        expected_report = f"reports/tasks/{tid}.md"
                    if report != expected_report:
                        result.tree_violations.append(
                            Finding(
                                "board",
                                BOARD_PATH,
                                f"{prefix}: report path {report!r} != {expected_report!r}",
                            )
                        )
                result.board_tasks = len(tasks)
                for tid, deps in dep_records:
                    for dep in deps:
                        if dep == tid:
                            result.tree_violations.append(
                                Finding(
                                    "board",
                                    BOARD_PATH,
                                    f"task {tid}: self-dependency",
                                )
                            )
                        elif dep not in board_ids:
                            result.tree_violations.append(
                                Finding(
                                    "board",
                                    BOARD_PATH,
                                    f"task {tid}: unknown dependency '{dep}'",
                                )
                            )

    # Reports and attachments.
    report_texts: List[str] = [
        data_by_path[rel].decode("utf-8", "replace")
        for rel in sorted(data_by_path)
        if rel.endswith(".md")
        and (
            rel.startswith("reports/tasks/")
            or rel.startswith("reports/helpers/")
            or rel.startswith("reports/taming/")
        )
    ]
    for rel in sorted(data_by_path):
        if not rel.startswith("reports/"):
            continue
        if rel.endswith(".md") and (
            rel.startswith("reports/tasks/") or rel.startswith("reports/taming/")
        ):
            raw = data_by_path[rel]
            stem = PurePosixPath(rel).stem
            if board_ids and stem not in board_ids:
                result.tree_violations.append(
                    Finding(
                        "report",
                        rel,
                        "task report has no matching board task id",
                    )
                )
            for msg in _report_gate_errors(rel, raw, helper=False):
                result.tree_violations.append(Finding("report", rel, msg))
            result.task_reports_checked += 1
        elif rel.endswith(".md") and rel.startswith("reports/helpers/"):
            raw = data_by_path[rel]
            for msg in _report_gate_errors(rel, raw, helper=True):
                result.tree_violations.append(Finding("report", rel, msg))
            result.helper_reports_checked += 1
        elif not rel.endswith(".md") and (
            rel.startswith("reports/tasks/")
            or rel.startswith("reports/helpers/")
            or rel.startswith("reports/taming/")
        ):
            # Non-Markdown attachments (e.g. timing evidence) must be referenced
            # by a sibling Markdown report.
            result.report_attachments_checked += 1
            fname = rel.rsplit("/", 1)[-1]
            if not any(fname in text for text in report_texts):
                result.tree_violations.append(
                    Finding(
                        "report",
                        rel,
                        "unreferenced non-Markdown report attachment",
                    )
                )


# ---------------------------------------------------------------------------
# .gitignore evaluator
# ---------------------------------------------------------------------------

_GLOB_CACHE: Dict[str, re.Pattern[str]] = {}


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    cached = _GLOB_CACHE.get(pattern)
    if cached is not None:
        return cached
    out: List[str] = []
    i = 0
    n = len(pattern)
    while i < n:
        c = pattern[i]
        if c == "*":
            if i + 1 < n and pattern[i + 1] == "*":
                if i + 2 < n and pattern[i + 2] == "/":
                    out.append("(?:.*/)?")
                    i += 3
                    continue
                out.append(".*")
                i += 2
                continue
            out.append("[^/]*")
            i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        elif c == "[":
            j = pattern.find("]", i + 1)
            if j == -1:
                out.append(re.escape(c))
                i += 1
            else:
                stuff = pattern[i + 1 : j]
                if stuff.startswith("!"):
                    stuff = "^" + stuff[1:]
                out.append("[" + stuff + "]")
                i = j + 1
        elif c == "\\" and i + 1 < n:
            out.append(re.escape(pattern[i + 1]))
            i += 2
        else:
            out.append(re.escape(c))
            i += 1
    compiled = re.compile("^" + "".join(out) + "$")
    _GLOB_CACHE[pattern] = compiled
    return compiled


@dataclass(frozen=True)
class IgnoreRule:
    base: str
    pattern: str
    negated: bool
    dir_only: bool
    anchored: bool

    def matches(self, rel_path: str) -> bool:
        regex = _glob_to_regex(self.pattern)
        parts = rel_path.split("/")
        if self.dir_only:
            # Only directory prefixes can match.
            candidates = ["/".join(parts[:k]) for k in range(1, len(parts))]
        else:
            candidates = [
                "/".join(parts[:k]) for k in range(1, len(parts) + 1)
            ]
        for candidate in candidates:
            target = candidate
            if not self.anchored:
                target = candidate.rsplit("/", 1)[-1]
            if regex.match(target):
                return True
        return False


def _parse_gitignore(base: str, text: str) -> List[IgnoreRule]:
    rules: List[IgnoreRule] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        # Unescape leading \# or \! later; keep simple.
        negated = line.startswith("!")
        if negated:
            line = line[1:]
        elif line.startswith("\\#") or line.startswith("\\!"):
            line = line[1:]
        line = line.strip()
        if not line:
            continue
        dir_only = line.endswith("/")
        if dir_only:
            line = line.rstrip("/")
        anchored = line.startswith("/") or "/" in line
        if line.startswith("/"):
            line = line[1:]
        if not line:
            continue
        rules.append(IgnoreRule(base, line, negated, dir_only, anchored))
    return rules


def collect_ignore_rules(ignore_files: Dict[str, str]) -> List[IgnoreRule]:
    rules: List[IgnoreRule] = []
    for base, text in sorted(
        ignore_files.items(), key=lambda kv: (kv[0].count("/"), kv[0])
    ):
        rules.extend(_parse_gitignore(base, text))
    return rules


def is_ignored(path: str, rules: Sequence[IgnoreRule]) -> bool:
    rel = path.replace("\\", "/").lstrip("/")
    ignored = False
    for rule in rules:
        if rule.base:
            prefix = rule.base.rstrip("/") + "/"
            if not rel.startswith(prefix):
                continue
            sub = rel[len(prefix) :]
        else:
            sub = rel
        if rule.matches(sub):
            ignored = not rule.negated
    return ignored


# ---------------------------------------------------------------------------
# Tree loading
# ---------------------------------------------------------------------------


def load_tree_from_ref(root: Path, ref: str) -> Tuple[List[TreeEntry], str]:
    commit = run_git(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"]).decode().strip()
    raw = run_git(root, ["ls-tree", "-r", "-l", "-z", ref])
    entries: List[TreeEntry] = []
    for rec in raw.split(b"\x00"):
        if not rec:
            continue
        meta, sep, path_b = rec.partition(b"\t")
        if not sep:
            continue
        bits = meta.decode("utf-8", "replace").split()
        if len(bits) < 4:
            continue
        mode, obj_type, sha, size_s = bits[0], bits[1], bits[2], bits[3]
        if obj_type != "blob":
            continue
        path = path_b.decode("utf-8", "surrogateescape").replace("\\", "/")
        size = int(size_s) if size_s != "-" else 0
        entries.append(TreeEntry(path=path, size=size, mode=mode, sha=sha))
    blob_map = read_git_blobs_batch(root, [e.sha for e in entries])
    for entry in entries:
        entry.data = blob_map.get(entry.sha, b"")
        if entry.size == 0 and entry.data:
            entry.size = len(entry.data)
    entries.sort(key=lambda e: e.path)
    return entries, commit


def load_tree_from_worktree(root: Path) -> List[TreeEntry]:
    repo_top = git_repo_root(root)
    paths: List[str] = []
    if repo_top is not None:
        # Tracked plus untracked-but-not-ignored files; ignored build outputs stay out.
        raw = run_git(root, ["ls-files", "-z", "--cached", "--others", "--exclude-standard"])
        for item in raw.split(b"\x00"):
            if not item:
                continue
            rel = item.decode("utf-8", "surrogateescape").replace("\\", "/")
            paths.append(rel)
        paths = list(dict.fromkeys(paths))
    else:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != ".git"]
            for name in filenames:
                full = Path(dirpath) / name
                paths.append(full.relative_to(root).as_posix())
    entries: List[TreeEntry] = []
    for rel in sorted(paths):
        full = root / rel
        if not full.is_file():
            continue
        data = full.read_bytes()
        entries.append(TreeEntry(path=rel, size=len(data), data=data))
    return entries


# ---------------------------------------------------------------------------
# History loading
# ---------------------------------------------------------------------------


def load_history_paths(root: Path, ref: str) -> List[str]:
    raw = run_git(root, ["log", "--format=", "--name-only", "--no-renames", ref])
    paths = set()
    for line in raw.decode("utf-8", "surrogateescape").splitlines():
        p = line.strip().replace("\\", "/")
        if p:
            paths.add(p)
    return sorted(paths)


def resolve_history_blob(root: Path, ref: str, path: str) -> Optional[str]:
    """Resolve a blob SHA for a path that existed at some point in history.

    ``git rev-list --objects`` de-duplicates identical blobs, so two historical
    paths with identical content (for example empty fixture payloads) can share
    a single object-list entry.  Walk commits that touched the path to resolve
    the omitted alias explicitly.
    """
    raw = run_git(root, ["log", "--format=%H", ref, "--", path])
    for commit in raw.decode("ascii", "replace").split():
        tree = run_git(root, ["ls-tree", commit, "--", path])
        if not tree:
            continue
        first = tree.splitlines()[0]
        meta, _, _ = first.partition(b"\t")
        bits = meta.decode("utf-8", "replace").split()
        if len(bits) >= 3 and bits[1] == "blob":
            return bits[2]
    return None


def load_history_blobs(root: Path, ref: str) -> List[Tuple[str, int, str]]:
    """Return unique historical blobs as (sha, size, first_seen_path)."""
    objects = run_git(root, ["rev-list", "--objects", ref])
    lines = [l for l in objects.splitlines() if l.strip()]
    if not lines:
        return []
    fmt = "%(objecttype) %(objectname) %(objectsize) %(rest)"
    proc = subprocess.run(
        ["git", "-C", str(root), "cat-file", f"--batch-check={fmt}"],
        input=b"\n".join(lines) + b"\n",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "git cat-file --batch-check failed: "
            + proc.stderr.decode("utf-8", "replace").strip()
        )
    blobs: List[Tuple[str, int, str]] = []
    for line in proc.stdout.decode("utf-8", "surrogateescape").splitlines():
        parts = line.split(" ", 3)
        if len(parts) < 3 or parts[0] != "blob":
            continue
        sha = parts[1]
        try:
            size = int(parts[2])
        except ValueError:
            continue
        path = parts[3].replace("\\", "/") if len(parts) == 4 else ""
        blobs.append((sha, size, path))
    return blobs


# ---------------------------------------------------------------------------
# Audit core
# ---------------------------------------------------------------------------


def _validate_allowance(path: str, data: bytes, size: int) -> List[str]:
    entry = ALLOWED_FIXTURES[path]
    problems: List[str] = []
    max_bytes = int(entry["max_bytes"])
    if size > max_bytes:
        problems.append(f"size {size} exceeds allowlist cap {max_bytes}")
    digest = hashlib.sha256(data).hexdigest()
    expected = str(entry["sha256"])
    if digest != expected:
        problems.append(f"sha256 {digest} != pinned {expected}")
    return problems


def audit_tree(
    root: Path,
    entries: Sequence[TreeEntry],
    max_file_bytes: int,
    result: AuditResult,
) -> None:
    ignore_files: Dict[str, str] = {}
    gitattributes_text: Optional[str] = None
    for entry in entries:
        if entry.path == ".gitignore" or entry.path.endswith("/.gitignore"):
            text = _decode_text(entry.data or b"")
            if text is not None:
                base = "" if entry.path == ".gitignore" else entry.path.rsplit("/", 1)[0]
                ignore_files[base] = text
        if entry.path == ".gitattributes":
            gitattributes_text = _decode_text(entry.data or b"")
        for prefix in WAVE3_COVERAGE_PREFIXES:
            if entry.path.startswith(prefix):
                result.wave3_coverage[prefix] = result.wave3_coverage.get(prefix, 0) + 1
        result.tree_files += 1
        result.tree_bytes += entry.size
        data = entry.data or b""
        label = classify_forbidden_path(entry.path)
        if label is not None:
            if entry.path in ALLOWED_FIXTURES:
                problems = _validate_allowance(entry.path, data, entry.size)
                if problems:
                    result.tree_violations.append(
                        Finding(
                            "allowlist",
                            entry.path,
                            "allowlisted synthetic fixture failed verification: "
                            + "; ".join(problems),
                        )
                    )
                elif entry.path not in result.allowlist_current_matched:
                    result.allowlist_current_matched.append(entry.path)
            else:
                result.tree_violations.append(
                    Finding(
                        "forbidden-artifact",
                        entry.path,
                        f"forbidden original/binary artifact: {label} ({entry.size} bytes)",
                    )
                )
        ios_label = classify_ios_port_path(entry.path)
        if ios_label is not None:
            result.tree_violations.append(
                Finding(
                    "ios-reference",
                    entry.path,
                    f"forbidden iOS-port path/artifact: {ios_label}",
                )
            )
        generated_label = classify_generated_artifact_path(entry.path)
        if generated_label is not None:
            result.tree_violations.append(
                Finding(
                    "generated-artifact",
                    entry.path,
                    f"tracked generated/cache artifact: {generated_label}",
                )
            )
        if entry.size > max_file_bytes:
            result.tree_violations.append(
                Finding(
                    "oversized",
                    entry.path,
                    f"file size {entry.size} bytes exceeds limit {max_file_bytes} bytes",
                )
            )
        text = _decode_text(data)
        if text is not None:
            result.tree_text_scanned += 1
            result.ios_references_checked += 1
            for hit in scan_text_secrets(text):
                result.tree_violations.append(
                    Finding(
                        "secret",
                        entry.path,
                        f"secret-like literal detected ({hit.rule}; value redacted)",
                        rule=hit.rule,
                        line=hit.line,
                    )
                )
            for rule, lineno in scan_ios_references(entry.path, text):
                result.tree_violations.append(
                    Finding(
                        "ios-reference",
                        entry.path,
                        f"forbidden iOS-port code/reference detected ({rule})",
                        rule=rule,
                        line=lineno,
                    )
                )

    # .gitattributes policy and LF line endings for text files.
    attr_rules: List[GitAttrRule] = []
    if gitattributes_text is None:
        result.tree_violations.append(
            Finding("gitattributes", ".gitattributes", ".gitattributes is missing")
        )
    else:
        present_rules = {line.strip() for line in gitattributes_text.splitlines()}
        for rule in REQUIRED_GITATTRIBUTE_RULES:
            if rule not in present_rules:
                result.tree_violations.append(
                    Finding(
                        "gitattributes",
                        ".gitattributes",
                        f"missing required text-attribute rule '{rule}'",
                    )
                )
        attr_rules = parse_gitattributes(gitattributes_text)
        for entry in entries:
            if entry.path == ".gitattributes" or entry.path in ALLOWED_FIXTURES:
                continue
            data = entry.data or b""
            text = _decode_text(data)
            if text is None:
                continue
            if not gitattr_is_text(entry.path, attr_rules):
                continue
            if "\r" in text:
                result.tree_violations.append(
                    Finding(
                        "line-ending",
                        entry.path,
                        "text file contains CR/CRLF line endings; repository policy requires LF",
                    )
                )

    validate_board_and_reports(entries, result)

    # .gitignore coverage
    if ".gitignore" not in {e.path for e in entries}:
        result.tree_violations.append(
            Finding("gitignore", ".gitignore", "root .gitignore is missing")
        )
    rules = collect_ignore_rules(ignore_files)
    result.gitignore_required = len(REQUIRED_IGNORE_SAMPLES)
    for sample, label in REQUIRED_IGNORE_SAMPLES:
        if is_ignored(sample, rules):
            result.gitignore_covered += 1
        else:
            result.tree_violations.append(
                Finding(
                    "gitignore",
                    ".gitignore",
                    f"missing ignore coverage for {label}: sample '{sample}' is not ignored",
                )
            )


def audit_history(
    root: Path,
    ref: str,
    max_file_bytes: int,
    result: AuditResult,
    *,
    strict_history_secrets: bool,
) -> None:
    try:
        commit = run_git(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"]).decode().strip()
    except RuntimeError as exc:
        result.history_violations.append(
            Finding("history", ref, f"cannot resolve history ref: {exc}")
        )
        return
    result.history_label = f"{ref} @ {commit[:12]}"
    result.history_commits = int(
        run_git(root, ["rev-list", "--count", ref]).decode().strip() or "0"
    )
    shallow = run_git(root, ["rev-parse", "--is-shallow-repository"]).decode().strip()
    result.history_shallow = shallow == "true"
    if result.history_shallow:
        result.notes.append(
            "shallow clone detected; history scan covers only locally available commits"
        )

    hist_paths = load_history_paths(root, ref)
    result.history_paths = len(hist_paths)
    blobs = load_history_blobs(root, ref)
    result.history_blobs = len(blobs)
    blob_by_path: Dict[str, Tuple[str, int]] = {}
    for sha, size, path in blobs:
        if path and path not in blob_by_path:
            blob_by_path[path] = (sha, size)
    blob_data = read_git_blobs_batch(root, [sha for sha, _, _ in blobs])

    # Historical paths: forbidden extensions / directory / credential names.
    for path in hist_paths:
        label = classify_forbidden_path(path)
        if label is None:
            continue
        if path in ALLOWED_FIXTURES:
            loc = blob_by_path.get(path)
            if loc is None:
                resolved = resolve_history_blob(root, ref, path)
                if resolved is not None:
                    if resolved not in blob_data:
                        blob_data.update(read_git_blobs_batch(root, [resolved]))
                    loc = (resolved, len(blob_data.get(resolved, b"")))
            if loc is None:
                result.history_violations.append(
                    Finding(
                        "history-allowlist",
                        path,
                        "allowlisted historical path has no resolvable blob to verify",
                    )
                )
                continue
            sha, size = loc
            data = blob_data.get(sha, b"")
            problems = _validate_allowance(path, data, size)
            if problems:
                result.history_violations.append(
                    Finding(
                        "history-allowlist",
                        path,
                        "allowlisted historical synthetic fixture failed verification: "
                        + "; ".join(problems),
                        blob=sha[:12],
                    )
                )
            elif path not in result.allowlist_history_matched:
                result.allowlist_history_matched.append(path)
        else:
            loc = blob_by_path.get(path)
            size = loc[1] if loc else 0
            blob_sha = loc[0][:12] if loc else ""
            result.history_violations.append(
                Finding(
                    "history-forbidden-artifact",
                    path,
                    f"forbidden artifact exists in git history: {label} ({size} bytes)",
                    blob=blob_sha,
                )
            )

    # Oversized historical blobs (unique blob objects, not per path).
    seen_large = set()
    for sha, size, path in blobs:
        if size <= max_file_bytes or sha in seen_large:
            continue
        seen_large.add(sha)
        if is_oversize_exemption(sha, size, path):
            result.history_oversize_exemptions.append(f"{sha[:12]} {path} ({size} bytes)")
            continue
        result.history_violations.append(
            Finding(
                "history-oversized",
                path or "<unknown>",
                f"historical blob {sha[:12]} is {size} bytes > limit {max_file_bytes}",
                blob=sha[:12],
            )
        )

    # Historical secret-like literals: advisory unless strict (current tree is fatal).
    seen_secret = set()
    for sha, size, path in blobs:
        data = blob_data.get(sha)
        if data is None:
            continue
        hits = scan_bytes_secrets(data)
        for hit in hits:
            key = (path, sha, hit.rule, hit.line)
            if key in seen_secret:
                continue
            seen_secret.add(key)
            result.history_secret_warnings.append(
                Finding(
                    "history-secret-warning",
                    path or "<unknown>",
                    f"historical blob contains secret-like literal "
                    f"({hit.rule}; value redacted; line {hit.line})",
                    rule=hit.rule,
                    line=hit.line,
                    blob=sha[:12],
                )
            )
    if strict_history_secrets:
        result.strict_history_secrets = True


# ---------------------------------------------------------------------------
# Rendering / CLI
# ---------------------------------------------------------------------------


def render_text(result: AuditResult, *, show_allowlist: bool = False) -> str:
    lines: List[str] = []
    lines.append("audit_repo: repository hygiene audit")
    lines.append(f"root: {result.root}")
    lines.append(f"tree: {result.tree_label}")
    if not result.history_skipped:
        lines.append(
            f"history: {result.history_label} ({result.history_commits} commits"
            + (", shallow clone" if result.history_shallow else "")
            + ")"
        )
    lines.append(
        f"config: max_file_bytes={result.max_file_bytes} "
        f"({result.max_file_bytes / (1024 * 1024):.2f} MiB), "
        f"allowlist_entries={len(ALLOWED_FIXTURES)}"
    )
    lines.append("")
    lines.append("Tree summary:")
    lines.append(
        f"  files: {result.tree_files} ({result.tree_bytes} bytes), "
        f"text secret-scanned: {result.tree_text_scanned}"
    )
    lines.append(
        f"  allowlisted synthetic fixtures matched: "
        f"{len(result.allowlist_current_matched)}"
    )
    tree_counts = {
        "forbidden-artifact": 0,
        "allowlist": 0,
        "secret": 0,
        "oversized": 0,
        "gitignore": 0,
        "ios-reference": 0,
        "generated-artifact": 0,
        "board": 0,
        "report": 0,
        "line-ending": 0,
        "gitattributes": 0,
    }
    for finding in result.tree_violations:
        tree_counts[finding.kind] = tree_counts.get(finding.kind, 0) + 1
    lines.append(f"  forbidden artifacts: {tree_counts.get('forbidden-artifact', 0)}")
    lines.append(f"  secret findings: {tree_counts.get('secret', 0)}")
    lines.append(f"  oversized files: {tree_counts.get('oversized', 0)}")
    lines.append(f"  allowlist/hash failures: {tree_counts.get('allowlist', 0)}")
    lines.append(
        f"  iOS-port references/artifacts: {tree_counts.get('ios-reference', 0)} "
        f"({result.ios_references_checked} text files checked)"
    )
    lines.append(
        f"  generated/cache artifacts: {tree_counts.get('generated-artifact', 0)}"
    )
    lines.append(
        f"  board tasks: {result.board_tasks}; task reports checked: "
        f"{result.task_reports_checked}; helper reports checked: "
        f"{result.helper_reports_checked}; attachments checked: "
        f"{result.report_attachments_checked}"
    )
    lines.append(
        f"  board violations: {tree_counts.get('board', 0)}; "
        f"report violations: {tree_counts.get('report', 0)}"
    )
    lines.append(
        f"  line-ending violations: {tree_counts.get('line-ending', 0)}; "
        f"gitattributes policy violations: {tree_counts.get('gitattributes', 0)}"
    )
    lines.append(
        f"  gitignore coverage: {result.gitignore_covered}/{result.gitignore_required} "
        f"required samples covered"
    )
    lines.append(
        "  wave3 coverage: "
        + ", ".join(
            f"{prefix}={result.wave3_coverage.get(prefix, 0)}"
            for prefix in WAVE3_COVERAGE_PREFIXES
        )
    )
    if show_allowlist:
        lines.append("Allowlist (current tree):")
        for path in sorted(result.allowlist_current_matched):
            entry = ALLOWED_FIXTURES[path]
            lines.append(
                f"  - {path} (max {entry['max_bytes']} bytes, sha256 {str(entry['sha256'])[:16]}...)"
            )
            lines.append(f"    reason: {entry['reason']}")
            lines.append(f"    generator: {entry['generator']}")
        if result.allowlist_history_matched:
            lines.append("Allowlist (historical only):")
            for path in sorted(result.allowlist_history_matched):
                entry = ALLOWED_FIXTURES[path]
                lines.append(
                    f"  - {path} (max {entry['max_bytes']} bytes, sha256 {str(entry['sha256'])[:16]}...)"
                )
                lines.append(f"    reason: {entry['reason']}")
                lines.append(f"    generator: {entry['generator']}")
    if result.tree_violations:
        lines.append(f"Tree violations ({len(result.tree_violations)}):")
        for finding in result.tree_violations:
            where = finding.path
            if finding.line:
                where += f":{finding.line}"
            if finding.blob:
                where += f" (blob {finding.blob})"
            lines.append(f"  - [{finding.kind}] {where}: {finding.message}")
    else:
        lines.append("Tree violations: none")

    lines.append("")
    if result.history_skipped:
        lines.append("History summary: skipped (--skip-history or not a git repository)")
    else:
        lines.append("History summary:")
        lines.append(f"  commits scanned: {result.history_commits}")
        lines.append(f"  distinct historical paths: {result.history_paths}")
        lines.append(f"  unique historical blobs: {result.history_blobs}")
        lines.append(
            f"  allowlisted historical synthetic fixtures: "
            f"{len(result.allowlist_history_matched)}"
        )
        if result.history_oversize_exemptions:
            lines.append(
                "  pinned historical oversize exemptions (advisory): "
                f"{len(result.history_oversize_exemptions)}"
            )
            for item in result.history_oversize_exemptions:
                lines.append(f"    - {item}")
        hist_counts = {
            "history-forbidden-artifact": 0,
            "history-allowlist": 0,
            "history-oversized": 0,
            "history": 0,
        }
        for finding in result.history_violations:
            hist_counts[finding.kind] = hist_counts.get(finding.kind, 0) + 1
        lines.append(
            f"  forbidden artifacts in history: "
            f"{hist_counts.get('history-forbidden-artifact', 0)}"
        )
        lines.append(
            f"  oversized blobs in history: {hist_counts.get('history-oversized', 0)}"
        )
        lines.append(
            f"  historical secret warnings (advisory): "
            f"{len(result.history_secret_warnings)}"
        )
        for finding in result.history_secret_warnings:
            lines.append(
                f"    - {finding.path} (blob {finding.blob}, line {finding.line}, "
                f"{finding.rule}; value redacted)"
            )
        if result.history_violations:
            lines.append(f"History violations ({len(result.history_violations)}):")
            for finding in result.history_violations:
                where = finding.path
                if finding.blob:
                    where += f" (blob {finding.blob})"
                lines.append(f"  - [{finding.kind}] {where}: {finding.message}")
        else:
            lines.append("History violations: none")
    if result.notes:
        lines.append("Notes:")
        for note in result.notes:
            lines.append(f"  - {note}")
    lines.append("")
    if result.passed:
        lines.append("RESULT: PASS (exit 0)")
    else:
        total = len(result.tree_violations) + len(result.history_violations)
        if result.strict_history_secrets:
            total += len(result.history_secret_warnings)
        lines.append(f"RESULT: FAIL ({total} violation(s); exit 1)")
    return "\n".join(lines)


def result_as_dict(result: AuditResult) -> Dict[str, object]:
    return {
        "root": result.root,
        "tree": {
            "label": result.tree_label,
            "commit": result.tree_commit,
            "files": result.tree_files,
            "bytes": result.tree_bytes,
            "text_scanned": result.tree_text_scanned,
            "allowlisted_fixtures": sorted(result.allowlist_current_matched),
            "gitignore_covered": result.gitignore_covered,
            "gitignore_required": result.gitignore_required,
            "ios_references_checked": result.ios_references_checked,
            "board_tasks": result.board_tasks,
            "task_reports_checked": result.task_reports_checked,
            "helper_reports_checked": result.helper_reports_checked,
            "report_attachments_checked": result.report_attachments_checked,
            "wave3_coverage": {
                prefix: result.wave3_coverage.get(prefix, 0)
                for prefix in WAVE3_COVERAGE_PREFIXES
            },
        },
        "history": {
            "skipped": result.history_skipped,
            "label": result.history_label,
            "commits": result.history_commits,
            "shallow": result.history_shallow,
            "paths": result.history_paths,
            "blobs": result.history_blobs,
            "allowlisted_fixtures": sorted(result.allowlist_history_matched),
            "oversize_exemptions": list(result.history_oversize_exemptions),
            "secret_warnings": [f.as_dict() for f in result.history_secret_warnings],
        },
        "config": {
            "max_file_bytes": result.max_file_bytes,
            "allowlist_entries": len(ALLOWED_FIXTURES),
            "strict_history_secrets": result.strict_history_secrets,
            "oversize_exemptions": len(HISTORICAL_OVERSIZE_EXEMPTIONS),
        },
        "violations": [f.as_dict() for f in result.errors],
        "tree_violations": [f.as_dict() for f in result.tree_violations],
        "history_violations": [f.as_dict() for f in result.history_violations],
        "notes": result.notes,
        "passed": result.passed,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit repository hygiene: forbidden original game artifacts, "
            "secret-like literals, oversized files and .gitignore coverage."
        )
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT_DEFAULT,
        help="Repository root (default: parent of tools/ci).",
    )
    parser.add_argument(
        "--ref",
        default=None,
        help="Audit the tree at this git ref instead of the working tree.",
    )
    parser.add_argument(
        "--history-ref",
        default=None,
        help="Git ref whose reachable history to audit (default: HEAD when in a git repo).",
    )
    parser.add_argument(
        "--skip-history",
        action="store_true",
        help="Skip git history scanning.",
    )
    parser.add_argument(
        "--max-file-bytes",
        type=int,
        default=None,
        help=f"Maximum allowed file/blob size in bytes (default: {DEFAULT_MAX_FILE_BYTES}).",
    )
    parser.add_argument(
        "--max-file-mib",
        type=float,
        default=None,
        help="Maximum allowed file/blob size in MiB (overrides --max-file-bytes).",
    )
    parser.add_argument(
        "--strict-history-secrets",
        action="store_true",
        help="Treat historical secret warnings as fatal (default: advisory).",
    )
    parser.add_argument(
        "--show-allowlist",
        action="store_true",
        help="List matched allowlist entries with synthetic provenance rationale.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of the text report.",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    if not root.is_dir():
        print(f"audit_repo: root is not a directory: {root}", file=sys.stderr)
        return 2
    if args.max_file_mib is not None:
        if args.max_file_mib <= 0:
            print("audit_repo: --max-file-mib must be positive", file=sys.stderr)
            return 2
        max_file_bytes = int(args.max_file_mib * 1024 * 1024)
    elif args.max_file_bytes is not None:
        if args.max_file_bytes <= 0:
            print("audit_repo: --max-file-bytes must be positive", file=sys.stderr)
            return 2
        max_file_bytes = args.max_file_bytes
    else:
        max_file_bytes = DEFAULT_MAX_FILE_BYTES

    repo_top = git_repo_root(root)
    result = AuditResult(
        root=str(root),
        tree_label="working tree",
        max_file_bytes=max_file_bytes,
        strict_history_secrets=args.strict_history_secrets,
    )

    try:
        if args.ref:
            if repo_top is None:
                print("audit_repo: --ref requires a git repository", file=sys.stderr)
                return 2
            entries, commit = load_tree_from_ref(root, args.ref)
            result.tree_label = f"git ref {args.ref} @ {commit[:12]}"
            result.tree_commit = commit
        else:
            entries = load_tree_from_worktree(root)

        audit_tree(root, entries, max_file_bytes, result)

        history_ref = args.history_ref
        if args.skip_history:
            result.history_skipped = True
        elif repo_top is not None:
            if history_ref is None:
                history_ref = "HEAD"
            audit_history(
                root,
                history_ref,
                max_file_bytes,
                result,
                strict_history_secrets=args.strict_history_secrets,
            )
        else:
            result.history_skipped = True
            result.notes.append("not a git repository; history scan skipped")
    except RuntimeError as exc:
        print(f"audit_repo: error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result_as_dict(result), indent=2))
    else:
        print(render_text(result, show_allowlist=args.show_allowlist))
    return 0 if result.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
