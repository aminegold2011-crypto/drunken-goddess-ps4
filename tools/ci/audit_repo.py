#!/usr/bin/env python3
"""Repository hygiene audit for the Drunken Goddess Reflux PS4 port.

The audit enforces four port-hygiene invariants on the committed repository
tree and on git history:

1. No original game binaries, archives, cooked assets or media.  A small,
   explicit allowlist of deterministic synthetic test fixtures / renderer
   goldens (with pinned SHA-256 digests and size caps) is permitted.
2. No secret-like literals, tokens, private keys or embedded URL credentials.
3. No file larger than the configured threshold (default 5 MiB).
4. The root ``.gitignore`` covers the forbidden artifact categories, original
   dump directories, credential files and build outputs.

History findings for forbidden artifacts and oversized blobs are errors unless
the historical path is an allowlisted synthetic fixture.  Secret hits in
historical blobs are reported as advisory warnings by default (force-pushing
to rewrite history is forbidden by the fleet rules); pass
``--strict-history-secrets`` to make them fatal.  Secrets in the current tree
are always fatal.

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
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "credentials.json",
}

FORBIDDEN_PATH_SEGMENTS = {"original", "dgps4-cache", ".agent"}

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
    ("objects/mod.pyc", ".pyc"),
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
    history_paths: int = 0
    history_blobs: int = 0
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
    for entry in entries:
        if entry.path == ".gitignore" or entry.path.endswith("/.gitignore"):
            text = _decode_text(entry.data or b"")
            if text is not None:
                base = "" if entry.path == ".gitignore" else entry.path.rsplit("/", 1)[0]
                ignore_files[base] = text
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
    }
    for finding in result.tree_violations:
        tree_counts[finding.kind] = tree_counts.get(finding.kind, 0) + 1
    lines.append(f"  forbidden artifacts: {tree_counts.get('forbidden-artifact', 0)}")
    lines.append(f"  secret findings: {tree_counts.get('secret', 0)}")
    lines.append(f"  oversized files: {tree_counts.get('oversized', 0)}")
    lines.append(f"  allowlist/hash failures: {tree_counts.get('allowlist', 0)}")
    lines.append(
        f"  gitignore coverage: {result.gitignore_covered}/{result.gitignore_required} "
        f"required samples covered"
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
        },
        "history": {
            "skipped": result.history_skipped,
            "label": result.history_label,
            "commits": result.history_commits,
            "shallow": result.history_shallow,
            "paths": result.history_paths,
            "blobs": result.history_blobs,
            "allowlisted_fixtures": sorted(result.allowlist_history_matched),
            "secret_warnings": [f.as_dict() for f in result.history_secret_warnings],
        },
        "config": {
            "max_file_bytes": result.max_file_bytes,
            "allowlist_entries": len(ALLOWED_FIXTURES),
            "strict_history_secrets": result.strict_history_secrets,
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
