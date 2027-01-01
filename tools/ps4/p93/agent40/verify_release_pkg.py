#!/usr/bin/env python3
"""agent-40 p93 helper: independent fail-closed audit of a PKG release directory.

The tool is intentionally self-contained (stdlib only) and does not trust the
release's own verifier code.  It audits a flat release directory (the seven
shipped GitHub release assets for ``ps4-fake-pkg-v2.1`` or a local equivalent):

1. ``release-manifest.json`` (``dg.ps4-release-split/1``): package anchor,
   split parameters, contiguous part list (all parts < 2 GiB, all but last
   equal to ``chunk_bytes``), shipped-file anchors; ``SHA256SUMS.txt`` coverage
   and on-disk hashes for every part and metadata file; exact file set.
2. Re-joins the split parts into a full PKG and verifies size, SHA-256 and the
   fake-PKG magic ``7f434e54`` against the manifest.
3. Embedded provenance in ``package-report.json`` + ``build-info.txt``:
   - final p92 GNM-ON runtime ELF anchor by SHA-256 and size (and explicit
     rejection of the known non-final ELFs: v2.0 p21 ``796913c1``, auto-flow
     ``931aa31a``, rehearsal baselines ``abc48516`` / ``f4434e7d``);
   - versioned bundle reference ``bundle-uniform720-v2`` (manifest/lock/
     SHA256SUMS/sha256_index anchors, 10 packs, 2681 entries, 2596 packed,
     85 loose, totals, budget), validator result ``payloads=verified``;
   - extra staged files: the 7 pinned GNM ``.sb`` shaders and
     ``assets/prepared_movies_manifest.json`` (SHA-256/bytes), 8 extras total;
   - full staging inventory: 96 bundle assets + 8 extras + eboot + 3 toolchain
     samples + icon + sfo = 110 staged files, exact paths/bytes/hashes;
   - ``pkg_validate`` 28 OK / 0 FAIL (Hash 25, Limit 1, Signature 2),
     ``pkg_listentries`` 14 entries, ``pkg_extract`` parity.
4. When ``--pkgtool`` (a directory holding ``PkgTool.Core.exe``) is given:
   re-runs ``pkg_validate``, ``pkg_listentries`` and ``pkg_extract`` against
   the independently joined PKG bytes.
5. When the extraction tree is available (fresh ``pkg_extract`` or
   ``--extract-dir``):
   - compares every extracted file under ``uroot`` against the package
     report's staging records (all assets incl. 7 shaders + prepared manifest);
   - runs ``tools/ps4/validate_asset_manifest.py --root uroot/assets
     --verify-payloads`` (all 2596 packed entries inflated + hashed, 85 loose
     videos hashed);
   - reads the p86 scoring/result data inputs straight out of the extracted
     ``packs/data.dgpack``/``packs/core.dgpack`` and compares byte-for-byte
     with the source tree, asserting the ``gameplay/scoring`` anchor and
     semantics;
   - checks the 7 extracted ``assets/shaders/*.sb`` against the pinned p92
     shader manifest hashes/sizes;
   - checks ``assets/prepared_movies_manifest.json`` (hash, 85 videos matching
     the bundle's 85 loose movie entries, optional byte-compare with
     ``--prepared-source``);
   - checks the extracted ``eboot.bin`` fSELF: SHA-256/bytes equal the report
     and build-info anchors; with ``--elf`` + ``--create-fself-dir`` it
     re-runs ``create-fself`` on the expected ELF (two equal-length staging
     paths) and proves the extracted eboot is byte-identical outside the
     path-dependent 32-byte field + embedded input-path region.

Exit codes: 0 = all blocking checks passed; 2 = blocking failure; 1 = usage/IO.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

SCHEMA = "dgps4.p93.agent40.release-pkg-audit/1"

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_MAGIC = "7f434e54"
ELF_MAGIC = "7f454c46"
FSELF_MAGIC = "4f153d1d"
CHUNK_BYTES = 1992294400
MAX_PART_BYTES = 2147483648
MAX_PACK_BYTES = 2 * 1024 * 1024 * 1024
EXPECTED_PARTS = 2

# Final v2.1 runtime ELF: a51/help-p92 @ef7b95f + 5 GNM files (p95 base + p29
# hooks + p28 GNM + input-driven runtime_entry_flow); first packaged in a51
# v21/final_out/release 18:34:45Z (PKG 2,578,644,992 B sha 50899a05...).
FINAL_ELF_SHA256 = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
FINAL_ELF_BYTES = 8424520
SUPERSEDED_ELFS = {
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35": "a48/p92 p28-chain runtime (input-driven, no p29/p86 hooks; superseded)",
    "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c": "v2.0 p21 runtime (superseded)",
}
REJECTED_ELFS = {
    "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c": "v2.0 p21 runtime (superseded)",
    "931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db": "p91 6d4211a auto-flow runtime (RecoveredFlowDriver; REJECT)",
    "abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d": "p28 rehearsal baseline",
    "f4434e7d": "a30 independent rehearsal baseline (prefix)",
    "d2711b859b4bb6ad3858682757f7618ead7cba9d19944aa98f3cb9856c090ebc": "pkg sha of rehearsal release, not an ELF",
}

BUNDLE_LABEL = "bundle-uniform720-v2"
BUNDLE_REFERENCE_FILE_SHA256 = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
BUNDLE_META = {
    "manifest.json": (1131680, "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"),
    "bundle_lock.json": (21630, "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"),
    "sha256_index.json": (15061, "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6"),
    "SHA256SUMS": (8165, "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8"),
}
BUNDLE_PACKS = {
    "core": (952163, "c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940"),
    "data": (3393121, "504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89"),
    "fonts": (41789450, "fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e"),
    "ui": (92409984, "b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662"),
    "audio": (5059540, "cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6"),
    "audio_bgm": (566989288, "c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378"),
    "audio_se": (59436256, "c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48"),
    "audio_voice": (358782048, "fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db"),
    "textures": (1064824576, "7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94"),
    "misc": (251166996, "a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a"),
}
BUNDLE_TOTALS = {
    "packs": 10,
    "entries": 2681,
    "entries_packed": 2596,
    "entries_loose": 85,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
    "budget_bytes": 2684354560,
    "headroom_bytes": 121164769,
}
BUNDLE_ASSETS_BYTES = 2564321471  # manifest + 10 packs + 85 loose videos

# p92 final shader manifest (reports/evidence/p92/shader-manifest.json on
# origin/agent-48/p92 @078516f5); build-info anchors its file sha256 at
# shader_manifest_sha256=8cfd506e...
SHADER_MANIFEST_SHA256_ANCHOR = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SHADERS = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
EXTRA_PREPARED_PATH = "assets/prepared_movies_manifest.json"
PREPARED_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
PREPARED_BYTES = 165744
TOOLCHAIN_SAMPLES = {
    "sce_sys/about/right.sprx": (102864, "e3416f9c6152276b494982baf7b65ebcd8052274ffc42f95a776318022842b64"),
    "sce_module/libc.prx": (52800, "39ad53672bb0b14895f8465eb1619478ab935f5afe5dbf69c15f02cfc0a75ce6"),
    "sce_module/libSceFios2.prx": (52816, "3f8236c5996cf8e9917b8d27706d9743f6603d89de3b9859eacbb9f466b19c01"),
}
ICON0_SHA256 = "594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e"
ICON0_BYTES = 38221

SCORING_SHA256 = "5a9e1baaf6411134c04f265ea8d65d65920c10f5c03cc9c9211d5ab4ec9340ea"
SCORING_BYTES = 4235
SCORING_PACK = "data"
SCORING_OFFSET = 2836320
SCORING_SIZE = 951

# p86 scoring/result/session-controller runtime data inputs carried by the bundle.
P86_INPUT_PATHS = [
    "gameplay/scoring", "gameplay/config", "gameplay/levels", "gameplay/drinks",
    "gameplay/fam_rules", "gameplay/skill_items", "gameplay/souls", "gameplay/bar_rules",
    "gameplay/search_mode", "gameplay/decks", "gameplay/text", "gameplay/curves",
    "gameplay/localization_keys", "gameplay/asset_census",
    "data/config/boot_config", "data/config/save_schema", "data/config/input_map",
    "data/config/audio_cues", "data/config/replay_version",
    "data/ui/font_atlas", "data/ui/layouts",
]
# Generated aggregate bundle payloads that have no single source file in the
# repo tree at the tested commits (atlas/font_atlas_manifest.json and
# runtime/ui_layouts_bundle.json are not checked in); their manifest payload
# hash/size is verified, source byte-compare is deferred to the generator.
P86_AGGREGATE_DEFERRED = {"data/ui/font_atlas", "data/ui/layouts"}
SCORING_SOURCE_BY_ENTRY = {
    "gameplay/scoring": "data/gameplay/scoring.json",
    "gameplay/config": "data/gameplay/config.json",
    "gameplay/levels": "data/gameplay/levels.json",
    "gameplay/drinks": "data/gameplay/drinks.json",
    "gameplay/fam_rules": "data/gameplay/fam_rules.json",
    "gameplay/skill_items": "data/gameplay/skill_items.json",
    "gameplay/souls": "data/gameplay/souls.json",
    "gameplay/bar_rules": "data/gameplay/bar_rules.json",
    "gameplay/search_mode": "data/gameplay/search_mode.json",
    "gameplay/decks": "data/gameplay/decks.json",
    "gameplay/text": "data/gameplay/text.json",
    "gameplay/curves": "data/gameplay/curves.json",
    "gameplay/localization_keys": "data/gameplay/localization_keys.json",
    "gameplay/asset_census": "data/gameplay/asset_census.json",
    "data/config/boot_config": "data/config/boot_config.json",
    "data/config/save_schema": "data/config/save_schema.json",
    "data/config/input_map": "data/config/input_map.json",
    "data/config/audio_cues": "data/config/audio_cues.json",
    "data/config/replay_version": "data/config/replay_version.json",
}

PACKAGE_REPORT_SCHEMA = "dg.ps4-package-report/1"
RELEASE_MANIFEST_SCHEMA = "dg.ps4-release-split/1"
META_FILES = ("release-manifest.json", "SHA256SUMS.txt", "package-report.json", "build-info.txt", "reproduce.sh")
EXPECTED_EXTRAS_COUNT = 8
EXPECTED_STAGING_ASSETS = 96
EXPECTED_STAGING_FILES = 110
# Every staged file except eboot.bin is content-pinned; the eboot fSELF bytes
# depend on the embedded -in ELF path, so the expected total is dynamic:
#   STAGING_NON_EBOOT_BYTES + eboot.bytes
STAGING_NON_EBOOT_BYTES = (
    BUNDLE_ASSETS_BYTES            # 96 bundle assets (manifest + 10 packs + 85 movies)
    + sum(b for b, _ in SHADERS.values())  # 7 shaders = 2052
    + PREPARED_BYTES               # assets/prepared_movies_manifest.json
    + sum(b for b, _ in TOOLCHAIN_SAMPLES.values())  # 208480
    + ICON0_BYTES                  # 38221
    + 504                          # generated sce_sys/param.sfo
)
EXPECTED_STAGING_KINDS = {
    "loose": 85, "pack": 10, "shader": 7, "toolchain-sample": 3,
    "app": 1, "icon": 1, "manifest": 1, "extra": 1, "generated-sfo": 1,
}
EXPECTED_INNER_CHECKED = 108
EXPECTED_PKG_VALIDATE_OK_TYPES = {"Hash": 25, "Limit": 1, "Signature": 2}


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def magic_of(path: Path) -> str:
    with path.open("rb") as fh:
        return fh.read(4).hex()


def part_suffix(index: int) -> str | None:
    """Excel-style split suffix: 0->aa, 1->ab, ..., 25->az, 26->ba."""
    letters = "abcdefghijklmnopqrstuvwxyz"
    if index < 0 or index >= len(letters) * len(letters):
        return None
    return letters[index // len(letters)] + letters[index % len(letters)]


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict] = []
        self.observations: list[str] = []

    def check(self, cid: str, ok: bool, detail: str, blocking: bool = True, **extra) -> bool:
        item = {"id": cid, "ok": bool(ok), "blocking": bool(blocking), "detail": detail}
        item.update(extra)
        self.checks.append(item)
        return bool(ok)

    def summary(self) -> dict:
        failed_blocking = [c["id"] for c in self.checks if c["blocking"] and not c["ok"]]
        failed_nonblocking = [c["id"] for c in self.checks if not c["blocking"] and not c["ok"]]
        return {
            "total": len(self.checks),
            "passed": sum(1 for c in self.checks if c["ok"]),
            "failed": sum(1 for c in self.checks if not c["ok"]),
            "failed_blocking": failed_blocking,
            "failed_nonblocking": failed_nonblocking,
            "blocking_failures": len(failed_blocking),
            "verdict": "PASS" if not failed_blocking else "FAIL",
        }


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def parse_sums_text(text: str) -> tuple[dict[str, str], list[str]]:
    sums: dict[str, str] = {}
    problems: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            problems.append(f"line {lineno}: malformed: {raw!r}")
            continue
        digest, name = parts
        name = name.strip()
        if name.startswith("*"):
            name = name[1:]
        if name in sums:
            problems.append(f"line {lineno}: duplicate {name!r}")
            continue
        sums[name] = digest.lower()
    return sums, problems


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def join_parts(release_dir: Path, manifest: dict, out_path: Path) -> tuple[int, str]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    total = 0
    with out_path.open("wb") as out:
        for part in manifest["parts"]:
            p = release_dir / part["name"]
            with p.open("rb") as fh:
                while True:
                    b = fh.read(8 * 1024 * 1024)
                    if not b:
                        break
                    out.write(b)
                    h.update(b)
                    total += len(b)
    return total, h.hexdigest()


def run_cmd(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None, timeout: int = 2400) -> tuple[int, str]:
    e = dict(os.environ)
    if env:
        e.update(env)
    try:
        proc = subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None, env=e,
                              capture_output=True, text=True, errors="replace", timeout=timeout)
        out = (proc.stdout or "")
        if proc.stderr:
            out += ("\n" if out and not out.endswith("\n") else "") + proc.stderr
        return proc.returncode, out
    except Exception as exc:  # noqa: BLE001
        return -1, f"run failed: {exc!r}"


def extract_entry(assets_root: Path, manifest: dict, entry: dict) -> bytes:
    pack = next(p for p in manifest["packs"] if p["id"] == entry["pack"])
    fpath = assets_root / pack["path"]
    with fpath.open("rb") as fh:
        if "blocks" in entry:
            parts = []
            for blk in entry["blocks"]:
                fh.seek(blk["offset"])
                parts.append(zlib.decompress(fh.read(blk["size"])))
            raw = b"".join(parts)
        else:
            fh.seek(entry["offset"])
            data = fh.read(entry["size"])
            raw = zlib.decompress(data) if entry.get("codec") == "zlib" else data
    return raw


def walk_files(root: Path) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for dp, _dn, fns in os.walk(root):
        for fn in fns:
            p = Path(dp) / fn
            out[p.relative_to(root).as_posix()] = p
    return out


def audit_release(args) -> tuple[Audit, dict]:
    a = Audit()
    release_dir = Path(args.release_dir).resolve()
    work_dir = Path(args.work_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    src_root = Path(args.source_root).resolve() if args.source_root else None
    validator = Path(args.validator).resolve() if args.validator else (src_root / "tools" / "ps4" / "validate_asset_manifest.py" if src_root else None)
    schema = Path(args.schema).resolve() if args.schema else (src_root / "docs" / "ps4" / "asset_manifest.schema.json" if src_root else None)
    expect_elf_sha = args.expect_elf_sha256.lower()
    expect_elf_bytes = args.expect_elf_bytes
    expect_prep_sha = args.expect_prepared_sha256.lower()
    expect_prep_bytes = args.expect_prepared_bytes

    evidence: dict = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "label": args.label,
        "inputs": {"release_dir": str(release_dir), "work_dir": str(work_dir)},
        "expectations": {
            "elf_sha256": expect_elf_sha, "elf_bytes": expect_elf_bytes,
            "shader_manifest_anchor": SHADER_MANIFEST_SHA256_ANCHOR,
            "prepared_sha256": expect_prep_sha, "prepared_bytes": expect_prep_bytes,
            "bundle_label": BUNDLE_LABEL,
        },
    }

    if not release_dir.is_dir():
        a.check("release.dir_exists", False, f"missing release dir {release_dir}")
        return a, evidence

    # ------------------------------------------------------------ 1. metadata files
    meta_present = {n: (release_dir / n).is_file() for n in META_FILES}
    a.check("release.metadata_present", all(meta_present.values()),
            ", ".join(f"{k}={'yes' if v else 'MISSING'}" for k, v in meta_present.items()))
    if not all(meta_present.values()):
        return a, evidence

    manifest_text = (release_dir / "release-manifest.json").read_text(encoding="utf-8")
    manifest = json.loads(manifest_text)
    report = load_json(release_dir / "package-report.json")
    build_info = parse_kv((release_dir / "build-info.txt").read_text(encoding="utf-8"))
    sums_text = (release_dir / "SHA256SUMS.txt").read_text(encoding="utf-8")
    sums, sum_problems = parse_sums_text(sums_text)

    a.check("release.manifest_schema",
            manifest.get("schema") == RELEASE_MANIFEST_SCHEMA
            and isinstance(manifest.get("package"), dict)
            and isinstance(manifest.get("split"), dict)
            and isinstance(manifest.get("parts"), list),
            f"schema={manifest.get('schema')} keys={sorted(manifest.keys())}")
    pkg = manifest.get("package", {})
    split = manifest.get("split", {})
    parts = manifest.get("parts", [])
    shipped_files = manifest.get("files", [])
    evidence["release_manifest"] = {
        "generated_utc": manifest.get("generated_utc"),
        "package": pkg,
        "split": split,
        "parts": parts,
        "files": shipped_files,
        "manifest_sha256": sha256_bytes(manifest_text.encode("utf-8")),
    }

    # parts layout
    part_errors: list[str] = []
    if part_count_bad := (split.get("part_count") != len(parts)):
        part_errors.append(f"split.part_count {split.get('part_count')} != len(parts) {len(parts)}")
    if split.get("chunk_bytes") != CHUNK_BYTES:
        part_errors.append(f"chunk_bytes {split.get('chunk_bytes')} != {CHUNK_BYTES}")
    if split.get("part_size_limit_bytes") != MAX_PART_BYTES:
        part_errors.append(f"part_size_limit_bytes {split.get('part_size_limit_bytes')} != {MAX_PART_BYTES}")
    if len(parts) != EXPECTED_PARTS:
        part_errors.append(f"parts count {len(parts)} != expected {EXPECTED_PARTS}")
    total_part_bytes = 0
    for i, part in enumerate(parts):
        want_name = f"{PKG_NAME}.part-{part_suffix(i)}" if part_suffix(i) else None
        if part.get("name") != want_name:
            part_errors.append(f"part[{i}] name {part.get('name')!r} != {want_name!r}")
        b = part.get("bytes")
        if not isinstance(b, int) or b <= 0 or b > MAX_PART_BYTES:
            part_errors.append(f"part[{i}] bytes {b} out of (0, {MAX_PART_BYTES}]")
        if i < len(parts) - 1 and b != CHUNK_BYTES:
            part_errors.append(f"part[{i}] bytes {b} != chunk_bytes {CHUNK_BYTES} for non-final part")
        total_part_bytes += b if isinstance(b, int) else 0
    if total_part_bytes != pkg.get("bytes"):
        part_errors.append(f"sum(part bytes) {total_part_bytes} != package.bytes {pkg.get('bytes')}")
    if pkg.get("name") != PKG_NAME:
        part_errors.append(f"package.name {pkg.get('name')!r} != {PKG_NAME!r}")
    if pkg.get("magic") != PKG_MAGIC:
        part_errors.append(f"package.magic {pkg.get('magic')!r} != {PKG_MAGIC!r}")
    a.check("release.parts_layout", not part_errors,
            f"parts={len(parts)} part_bytes={total_part_bytes} package.bytes={pkg.get('bytes')} errors={part_errors}")

    # on-disk hashes of parts + shipped files
    disk_rows = []
    bad_rows = []
    for part in parts:
        fp = release_dir / part["name"]
        if not fp.is_file():
            bad_rows.append({"name": part["name"], "error": "missing"})
            continue
        size = fp.stat().st_size
        digest = sha256_file(fp)
        ok = size == part.get("bytes") and digest == part.get("sha256")
        row = {"name": part["name"], "bytes": size, "sha256": digest, "ok": ok, "size_match": size == part.get("bytes"),
               "sha_match": digest == part.get("sha256")}
        disk_rows.append(row)
        if not ok:
            bad_rows.append(row)
    for rec in shipped_files:
        fp = release_dir / rec["name"]
        if not fp.is_file():
            bad_rows.append({"name": rec["name"], "error": "missing"})
            continue
        size = fp.stat().st_size
        digest = sha256_file(fp)
        ok = size == rec.get("bytes") and digest == rec.get("sha256")
        row = {"name": rec["name"], "bytes": size, "sha256": digest, "ok": ok, "size_match": size == rec.get("bytes"),
               "sha_match": digest == rec.get("sha256")}
        disk_rows.append(row)
        if not ok:
            bad_rows.append(row)
    a.check("release.file_hashes", not bad_rows and len(disk_rows) == len(parts) + len(shipped_files),
            f"hashed={len(disk_rows)}/{len(parts) + len(shipped_files)} bad={bad_rows}")
    evidence["release_files"] = disk_rows

    # SHA256SUMS coverage
    expected_sum_names = {p["name"] for p in parts} | {f["name"] for f in shipped_files} | {"release-manifest.json"}
    manifest_sha = sha256_file(release_dir / "release-manifest.json")
    sums_ok = (set(sums) == expected_sum_names and not sum_problems
               and sums.get("release-manifest.json") == manifest_sha
               and all(sums.get(n) == r["sha256"] for n, r in
                       [(r["name"], r) for r in disk_rows]))
    a.check("release.sha256sums",
            sums_ok,
            f"entries={len(sums)} expected={len(expected_sum_names)} problems={sum_problems[:3]} "
            f"manifest_sha_anchor_ok={sums.get('release-manifest.json') == manifest_sha} "
            f"missing={sorted(expected_sum_names - set(sums))[:5]} extra={sorted(set(sums) - expected_sum_names)[:5]}")
    evidence["sha256sums"] = {"entries": len(sums), "manifest_sha256": manifest_sha, "sums": sums}

    actual_names = {p.name for p in release_dir.iterdir() if p.is_file()}
    expected_names = expected_sum_names | {"SHA256SUMS.txt"}
    extra_names = sorted(actual_names - expected_names)
    a.check("release.file_set", not extra_names,
            f"files={len(actual_names)} expected={len(expected_names)} unexpected={extra_names}",
            blocking=False)

    # ------------------------------------------------------------ 2. join PKG
    joined = Path(args.joined_pkg).resolve() if args.joined_pkg else work_dir / PKG_NAME
    join_info = {"path": str(joined)}
    join_ok = False
    if args.joined_pkg and joined.is_file():
        size = joined.stat().st_size
        digest = sha256_file(joined)
        join_info.update({"prejoined": True, "bytes": size, "sha256": digest})
        join_ok = size == pkg.get("bytes") and digest == pkg.get("sha256")
    else:
        size, digest = join_parts(release_dir, manifest, joined)
        join_info.update({"prejoined": False, "bytes": size, "sha256": digest})
        join_ok = size == pkg.get("bytes") and digest == pkg.get("sha256") and total_part_bytes == size
    magic = magic_of(joined) if joined.is_file() else None
    join_info["magic"] = magic
    a.check("join.pkg_anchor", join_ok and magic == PKG_MAGIC,
            f"bytes={join_info.get('bytes')} sha256={join_info.get('sha256')} magic={magic} "
            f"expected_bytes={pkg.get('bytes')} expected_sha={pkg.get('sha256')}")
    evidence["joined_pkg"] = join_info

    # ------------------------------------------------------------ 3. package-report + build-info
    rpkg = report.get("package", {}) if isinstance(report.get("package"), dict) else {}
    rval = report.get("validation", {}) if isinstance(report.get("validation"), dict) else {}
    rv = rpkg.get("pkg_validate", {}) if isinstance(rpkg.get("pkg_validate"), dict) else {}
    rl = rpkg.get("pkg_listentries", {}) if isinstance(rpkg.get("pkg_listentries"), dict) else {}
    rex = rval.get("pkg_extract", {}) if isinstance(rval.get("pkg_extract"), dict) else {}
    staging = report.get("staging", {}) if isinstance(report.get("staging"), dict) else {}
    extras = staging.get("extras", []) if isinstance(staging.get("extras"), list) else []
    assets = staging.get("assets", []) if isinstance(staging.get("assets"), list) else []
    staged_files = staging.get("files", []) if isinstance(staging.get("files"), list) else []
    expected_inner = [r for r in staged_files if r.get("kind") != "icon" and r.get("header_entry") is not True]

    a.check("report.schema",
            report.get("schema") == PACKAGE_REPORT_SCHEMA and report.get("mode") == "full"
            and report.get("dry_run") is False and report.get("status") == "ok" and report.get("fixture") is None,
            f"schema={report.get('schema')} mode={report.get('mode')} dry_run={report.get('dry_run')} "
            f"status={report.get('status')} fixture={report.get('fixture')} generated_utc={report.get('generated_utc')}")

    a.check("report.package_matches",
            rpkg.get("name") == PKG_NAME and rpkg.get("bytes") == join_info.get("bytes")
            and rpkg.get("sha256") == join_info.get("sha256") and rpkg.get("magic") == PKG_MAGIC,
            f"name={rpkg.get('name')} bytes={rpkg.get('bytes')} sha256={rpkg.get('sha256')} magic={rpkg.get('magic')}")

    ok_types = rv.get("ok_types") if isinstance(rv.get("ok_types"), dict) else {}
    a.check("report.pkg_validate",
            rv.get("exit_code") == 0 and rv.get("ok_checks") == 28 and rv.get("fail_checks") == 0
            and ok_types == EXPECTED_PKG_VALIDATE_OK_TYPES,
            f"exit={rv.get('exit_code')} ok={rv.get('ok_checks')} fail={rv.get('fail_checks')} types={ok_types}")
    a.check("report.pkg_listentries",
            rl.get("entries") == 14 and rl.get("has_param_sfo") is True and rl.get("has_icon0_png") is True,
            f"entries={rl.get('entries')} sfo={rl.get('has_param_sfo')} icon={rl.get('has_icon0_png')}")
    a.check("report.pkg_extract",
            rex.get("exit_code") == 0 and rex.get("mismatches") == [] and rex.get("root") == "uroot"
            and rex.get("checked_files") == len(expected_inner) == rex.get("matched_files") == EXPECTED_INNER_CHECKED,
            f"exit={rex.get('exit_code')} checked={rex.get('checked_files')} matched={rex.get('matched_files')} "
            f"expected_inner={len(expected_inner)} mismatches={rex.get('mismatches')}")

    # app / ELF anchors
    app = report.get("app", {}) if isinstance(report.get("app"), dict) else {}
    elf = app.get("elf", {}) if isinstance(app.get("elf"), dict) else {}
    eboot = app.get("eboot", {}) if isinstance(app.get("eboot"), dict) else {}
    elf_sha = str(elf.get("sha256", "")).lower()
    a.check("report.app.elf_anchor",
            elf_sha == expect_elf_sha and elf.get("bytes") == expect_elf_bytes and elf.get("magic") == ELF_MAGIC,
            f"elf sha256={elf_sha} bytes={elf.get('bytes')} magic={elf.get('magic')} "
            f"expected={expect_elf_sha} / {expect_elf_bytes}")
    rejected = {k: v for k, v in REJECTED_ELFS.items() if elf_sha.startswith(k) or k.startswith(elf_sha[:8])}
    a.check("report.app.elf_not_rejected", not rejected,
            f"embedded ELF sha256={elf_sha} rejected_matches={rejected}", blocking=True)
    a.check("report.app.fself",
            app.get("fself") == "created-from-elf" and eboot.get("magic") == FSELF_MAGIC
            and isinstance(eboot.get("bytes"), int) and eboot.get("bytes", 0) > 0
            and isinstance(eboot.get("sha256"), str) and len(eboot.get("sha256", "")) == 64,
            f"fself={app.get('fself')} eboot={ {k: eboot.get(k) for k in ('bytes', 'sha256', 'magic')} }")
    evidence["report_app"] = {"fself": app.get("fself"), "elf": elf, "eboot": eboot}

    # bundle reference
    bundle = report.get("bundle", {}) if isinstance(report.get("bundle"), dict) else {}
    b_counts = bundle.get("counts", {})
    b_totals = bundle.get("totals", {})
    b_manifest = bundle.get("manifest", {})
    b_lock = bundle.get("lock", {})
    b_ref = bundle.get("reference", {})
    b_aux = bundle.get("aux", {})
    b_packs = bundle.get("packs", [])
    b_loose = bundle.get("loose", [])
    b_validator = bundle.get("validator", {}) if isinstance(bundle.get("validator"), dict) else {}
    ref_meta = b_ref.get("reference_meta", {}) if isinstance(b_ref.get("reference_meta"), dict) else {}
    bundle_ok = (
        b_counts.get("packs") == 10 and b_counts.get("entries") == 2681
        and b_counts.get("packed_entries") == 2596 and b_counts.get("loose_entries") == 85
        and b_counts.get("loose_hashes_verified") == 85
        and b_totals.get("pack_bytes") == BUNDLE_TOTALS["pack_bytes"]
        and b_totals.get("loose_bytes") == BUNDLE_TOTALS["loose_bytes"]
        and b_totals.get("total_bytes") == BUNDLE_TOTALS["total_bytes"]
        and b_totals.get("budget_bytes") == BUNDLE_TOTALS["budget_bytes"]
        and b_totals.get("budget_headroom") == BUNDLE_TOTALS["headroom_bytes"]
        and b_totals.get("budget_compliant") is True
        and b_manifest.get("sha256") == BUNDLE_META["manifest.json"][1]
        and b_manifest.get("bytes") == BUNDLE_META["manifest.json"][0]
        and b_manifest.get("schema") == "dg.asset-manifest/1" and b_manifest.get("build_id") == "game-bundle-v2"
        and b_lock.get("sha256") == BUNDLE_META["bundle_lock.json"][1]
        and b_lock.get("build_id") == "game-bundle-v2" and b_lock.get("complete") is True
        and b_lock.get("fragment_count") == 12
        and b_ref.get("reference_kind") == "versioned-reference-json"
        and b_ref.get("reference_label") == BUNDLE_LABEL
        and b_ref.get("reference_verified") is True and b_ref.get("allow_nonreference") is False
        and b_ref.get("expected_hashes", {}).get("manifest.json") == BUNDLE_META["manifest.json"][1]
        and b_ref.get("expected_hashes", {}).get("bundle_lock.json") == BUNDLE_META["bundle_lock.json"][1]
        and b_ref.get("expected_hashes", {}).get("SHA256SUMS") == BUNDLE_META["SHA256SUMS"][1]
        and b_ref.get("expected_hashes", {}).get("sha256_index.json") == BUNDLE_META["sha256_index.json"][1]
        and ref_meta.get("reference_file_sha256") == BUNDLE_REFERENCE_FILE_SHA256
        and b_aux.get("bundle_lock.json", {}).get("sha256") == BUNDLE_META["bundle_lock.json"][1]
        and b_aux.get("SHA256SUMS", {}).get("sha256") == BUNDLE_META["SHA256SUMS"][1]
        and b_aux.get("sha256_index.json", {}).get("sha256") == BUNDLE_META["sha256_index.json"][1]
    )
    a.check("report.bundle_reference", bundle_ok,
            f"build_id={b_manifest.get('build_id')} manifest={b_manifest.get('sha256')} lock={b_lock.get('sha256')} "
            f"ref_kind={b_ref.get('reference_kind')} label={b_ref.get('reference_label')} "
            f"ref_verified={b_ref.get('reference_verified')} ref_file={ref_meta.get('reference_file_sha256')}")
    b_validator_line = str(b_validator.get("line", ""))
    a.check("report.bundle_validator",
            b_validator.get("exit_code") == 0 and b_validator.get("verify_payloads") is True
            and "packs=10 entries=2681 pack_bytes=2444803422" in b_validator_line
            and "payloads=verified" in b_validator_line,
            f"exit={b_validator.get('exit_code')} verify_payloads={b_validator.get('verify_payloads')} "
            f"line_tail={b_validator_line[-120:]}")
    packs_ok = len(b_packs) == 10 and {
        p.get("id"): (p.get("bytes"), p.get("sha256")) for p in b_packs
    } == BUNDLE_PACKS
    loose_ok = len(b_loose) == 85 and all(
        str(r.get("path", "")).startswith("video/") and len(str(r.get("sha256", ""))) == 64
        and isinstance(r.get("bytes"), int) and r.get("bytes", 0) > 0 for r in b_loose
    )
    a.check("report.bundle_packs", packs_ok, f"packs={len(b_packs)} match_pinned={packs_ok}")
    a.check("report.bundle_loose", loose_ok,
            f"loose={len(b_loose)} bytes={sum(r.get('bytes', 0) for r in b_loose)} sha_present={loose_ok}")
    a.check("report.validation_flags",
            rval.get("reference_verified") is True
            and rval.get("budget", {}).get("compliant") is True
            and rval.get("budget", {}).get("headroom_bytes") == BUNDLE_TOTALS["headroom_bytes"]
            and rval.get("budget", {}).get("total_bytes") == BUNDLE_TOTALS["total_bytes"],
            f"reference_verified={rval.get('reference_verified')} budget={rval.get('budget')}")

    # extras: 7 shaders + prepared manifest
    exp_shader_paths = {f"assets/shaders/{n}": (b, s) for n, (b, s) in SHADERS.items()}
    ex_rows = []
    ex_bad = []
    for e in extras:
        p = e.get("path")
        row = {"path": p, "kind": e.get("kind"), "bytes": e.get("bytes"), "sha256": e.get("sha256")}
        ex_rows.append(row)
        if p in exp_shader_paths:
            b, s = exp_shader_paths[p]
            ok = e.get("kind") == "shader" and e.get("bytes") == b and e.get("sha256") == s
        elif p == EXTRA_PREPARED_PATH:
            ok = e.get("kind") == "extra" and e.get("bytes") == expect_prep_bytes and e.get("sha256") == expect_prep_sha
        else:
            ok = False
        row["ok"] = ok
        if not ok:
            ex_bad.append(row)
    a.check("report.extras",
            len(extras) == EXPECTED_EXTRAS_COUNT and not ex_bad
            and {e["path"] for e in extras} == set(exp_shader_paths) | {EXTRA_PREPARED_PATH}
            and staging.get("extra_asset_file_count") == EXPECTED_EXTRAS_COUNT
            and staging.get("extra_asset_total_bytes") == 167796
            and report.get("extra_asset_file_count") == EXPECTED_EXTRAS_COUNT,
            f"extras={len(extras)} bad={len(ex_bad)} total_bytes={staging.get('extra_asset_total_bytes')} paths={[e['path'] for e in extras]}")
    evidence["extras"] = ex_rows

    # staging assets: 96 bundle entries
    a_ok = 0
    a_bad = []
    want_bundle_assets = {"assets/manifest.json": BUNDLE_META["manifest.json"]}
    for pid, (b, s) in BUNDLE_PACKS.items():
        want_bundle_assets[f"assets/packs/{pid}.dgpack"] = (b, s)
    for r in b_loose:
        want_bundle_assets[f"assets/{r['path']}"] = (r.get("bytes"), r.get("sha256"))
    for rec in assets:
        p = rec.get("path")
        want = want_bundle_assets.get(p)
        ok = want is not None and rec.get("bytes") == want[0] and rec.get("sha256") == want[1]
        if ok:
            a_ok += 1
        else:
            a_bad.append({"path": p, "bytes": rec.get("bytes"), "sha256": rec.get("sha256"), "want": want})
    a.check("report.staging_assets",
            len(assets) == EXPECTED_STAGING_ASSETS and a_ok == EXPECTED_STAGING_ASSETS and not a_bad
            and {r["path"] for r in assets} == set(want_bundle_assets)
            and staging.get("asset_file_count") == EXPECTED_STAGING_ASSETS
            and staging.get("asset_total_bytes") == BUNDLE_ASSETS_BYTES,
            f"assets={len(assets)} matched={a_ok}/{EXPECTED_STAGING_ASSETS} total_bytes={staging.get('asset_total_bytes')} bad={a_bad[:3]}")

    # staging files: 110 exact
    sf_by_path = {r.get("path"): r for r in staged_files}
    sf_bad = []
    want_sf = {}
    want_sf["eboot.bin"] = ("app", eboot.get("bytes"), eboot.get("sha256"))
    for p, (b, s) in TOOLCHAIN_SAMPLES.items():
        want_sf[p] = ("toolchain-sample", b, s)
    want_sf["sce_sys/icon0.png"] = ("icon", ICON0_BYTES, ICON0_SHA256)
    for p, (b, s) in exp_shader_paths.items():
        want_sf[p] = ("shader", b, s)
    want_sf[EXTRA_PREPARED_PATH] = ("extra", expect_prep_bytes, expect_prep_sha)
    for p, (b, s) in want_bundle_assets.items():
        want_sf[p] = ("manifest" if p == "assets/manifest.json" else ("pack" if "/packs/" in p else "loose"), b, s)
    for rec in staged_files:
        p = rec.get("path")
        k = rec.get("kind")
        if k == "generated-sfo":
            if not (rec.get("bytes") == 504 and isinstance(rec.get("sha256"), str) and len(rec["sha256"]) == 64
                    and rec.get("header_entry") is True):
                sf_bad.append({"path": p, "error": "generated-sfo unexpected", "rec": rec})
            continue
        want = want_sf.get(p)
        if want is None or k != want[0] or rec.get("bytes") != want[1] or rec.get("sha256") != want[2]:
            sf_bad.append({"path": p, "kind": k, "bytes": rec.get("bytes"), "sha256": rec.get("sha256"), "want": want})
    kinds: dict[str, int] = {}
    for r in staged_files:
        kinds[r.get("kind")] = kinds.get(r.get("kind"), 0) + 1
    expected_total_bytes = STAGING_NON_EBOOT_BYTES + (eboot.get("bytes") if isinstance(eboot.get("bytes"), int) else 0)
    a.check("report.staging_files",
            len(staged_files) == EXPECTED_STAGING_FILES and not sf_bad and kinds == EXPECTED_STAGING_KINDS
            and set(sf_by_path) == set(want_sf) | {"sce_sys/param.sfo"}
            and staging.get("file_count") == EXPECTED_STAGING_FILES
            and staging.get("total_bytes") == expected_total_bytes,
            f"files={len(staged_files)} kinds={kinds} bad={len(sf_bad)} total_bytes={staging.get('total_bytes')} "
            f"expected_total_bytes={expected_total_bytes} "
            f"unexpected_paths={sorted(set(sf_by_path) - (set(want_sf) | {'sce_sys/param.sfo'}))[:5]}")
    evidence["staging_summary"] = {
        "file_count": len(staged_files), "kinds": kinds, "total_bytes": staging.get("total_bytes"),
        "asset_file_count": len(assets), "extra_asset_file_count": len(extras),
        "sfo": sf_by_path.get("sce_sys/param.sfo"),
    }

    # optional cross-check of report loose/pack hashes against independent bundle SHA256SUMS
    if args.bundle_sums:
        bs_path = Path(args.bundle_sums).resolve()
        bs, bs_problems = parse_sums_text(bs_path.read_text(encoding="utf-8"))
        rep = {f"assets/{r['path']}": (r.get("bytes"), r.get("sha256")) for r in b_loose}
        rep.update({f"assets/packs/{p['id']}.dgpack": (p.get("bytes"), p.get("sha256")) for p in b_packs})
        rep["assets/manifest.json"] = (b_manifest.get("bytes"), b_manifest.get("sha256"))
        mism = []
        for name, digest in bs.items():
            key = f"assets/{name}"
            rv2 = rep.get(key)
            if rv2 is None or rv2[1] != digest:
                mism.append({"bundle_sums": name, "digest": digest, "report": rv2})
        a.check("report.bundle_sums_crosscheck",
                len(bs) == 96 and not bs_problems and not mism and len(rep) == 96,
                f"bundle_sums_lines={len(bs)} report_assets={len(rep)} mismatches={mism[:3]} problems={bs_problems[:2]}")

    # build-info consistency
    report_sha = sha256_file(release_dir / "package-report.json")
    bi_ok = (
        build_info.get("elf_sha256", "").lower() == expect_elf_sha
        and build_info.get("elf_bytes") == str(expect_elf_bytes)
        and build_info.get("pkg_name") == PKG_NAME
        and build_info.get("pkg_bytes") == str(join_info.get("bytes"))
        and build_info.get("pkg_sha256", "").lower() == str(join_info.get("sha256", "")).lower()
        and build_info.get("pkg_magic") == PKG_MAGIC
        # build-ps4-full-package.sh emits pkg_report_sha256 = package.sha256
        # (observed in rehearsal + final builds); the field name is misleading
        # but the value is the PKG anchor, not the package-report.json hash.
        and build_info.get("pkg_report_sha256", "").lower() == str(join_info.get("sha256", "")).lower()
        and build_info.get("report_status") == "ok"
        and build_info.get("packaging") == "ok"
        and build_info.get("package_mode") == "full" and build_info.get("package_dry_run") == "0"
        and build_info.get("render_ps4_gnm") == "ON"
        and build_info.get("extra_file_count") == "0"
        and build_info.get("extra_asset_file_count") == str(EXPECTED_EXTRAS_COUNT)
        and build_info.get("extra_asset_total_bytes") == "167796"
        and build_info.get("app_fself") == "created-from-elf"
        and build_info.get("eboot_sha256", "").lower() == str(eboot.get("sha256", "")).lower()
        and build_info.get("eboot_bytes") == str(eboot.get("bytes"))
        and build_info.get("pkg_validate_ok_checks") == "28"
        and build_info.get("pkg_validate_fail_checks") == "0"
        and build_info.get("pkg_listentries_entries") == "14"
        and build_info.get("pkg_extract_checked_files") == str(EXPECTED_INNER_CHECKED)
        and build_info.get("pkg_extract_matched_files") == str(EXPECTED_INNER_CHECKED)
        and build_info.get("bundle_build_id") == "game-bundle-v2"
        and build_info.get("bundle_manifest_sha256", "").lower() == BUNDLE_META["manifest.json"][1]
        and build_info.get("bundle_packs") == "10"
        and build_info.get("bundle_entries") == "2681"
        and build_info.get("bundle_loose_entries") == "85"
        and build_info.get("bundle_loose_hashes_verified") == "85"
        and build_info.get("bundle_pack_bytes") == str(BUNDLE_TOTALS["pack_bytes"])
        and build_info.get("bundle_loose_bytes") == str(BUNDLE_TOTALS["loose_bytes"])
        and build_info.get("bundle_total_bytes") == str(BUNDLE_TOTALS["total_bytes"])
        and build_info.get("bundle_budget_bytes") == str(BUNDLE_TOTALS["budget_bytes"])
        and build_info.get("bundle_budget_headroom") == str(BUNDLE_TOTALS["headroom_bytes"])
        and build_info.get("bundle_budget_compliant") == "true"
        and build_info.get("bundle_reference_verified") == "true"
        and build_info.get("bundle_reference_kind") == "versioned-reference-json"
        and build_info.get("bundle_reference_label") == BUNDLE_LABEL
        and "payloads=verified" in build_info.get("bundle_manifest_validator", "")
    )
    a.check("build_info.consistency", bi_ok,
            f"elf={build_info.get('elf_sha256')} ({build_info.get('elf_bytes')}) pkg={build_info.get('pkg_sha256')} "
            f"report_sha={build_info.get('pkg_report_sha256')} eboot={build_info.get('eboot_sha256')} "
            f"bundle_ref={build_info.get('bundle_reference_verified')} validator_tail={build_info.get('bundle_manifest_validator', '')[-60:]}")
    if build_info.get("pkg_report_sha256", "").lower() == report_sha.lower():
        a.observations.append("build-info pkg_report_sha256 equals the package-report.json file hash")
    else:
        a.observations.append(
            f"build-info pkg_report_sha256={build_info.get('pkg_report_sha256')} is the PKG sha256 "
            f"(build-ps4-full-package.sh emits package.sha256); package-report.json file sha256={report_sha}")
    shader_anchor_line = build_info.get("shader_manifest_sha256")
    if shader_anchor_line:
        a.check("build_info.shader_manifest_anchor", shader_anchor_line.lower() == SHADER_MANIFEST_SHA256_ANCHOR,
                f"shader_manifest_sha256={shader_anchor_line}")
    else:
        a.observations.append(
            "build-info.txt has no shader_manifest_sha256 line (ELF arrived prebuilt from p92); "
            "the 7 shaders are verified by pinned per-file sha256/bytes from the p92 shader manifest"
            + (f"; shader_dir={build_info.get('shader_dir')}" if build_info.get("shader_dir") else ""))
    evidence["build_info"] = build_info

    # ------------------------------------------------------------ 4. PkgTool independent runs
    pkgtool_dir = Path(args.pkgtool).resolve() if args.pkgtool else None
    pkgtool = (pkgtool_dir / "PkgTool.Core.exe") if pkgtool_dir else None
    extract_dir = Path(args.extract_dir).resolve() if args.extract_dir else None
    extract_uroot = None
    rt_env = {"DOTNET_ROLL_FORWARD": "Major", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"}
    pkgtool_evidence: dict = {}
    if pkgtool is not None:
        if not pkgtool.is_file():
            a.check("pkgtool.present", False, f"PkgTool.Core.exe not found in {pkgtool_dir}")
        else:
            a.check("pkgtool.present", True, f"{pkgtool} ({pkgtool.stat().st_size} bytes)")
            rc, out = run_cmd([pkgtool, "pkg_validate", joined], cwd=work_dir, env=rt_env)
            ok_lines = re.findall(r"^\[OK\]", out, re.MULTILINE)
            fail_lines = re.findall(r"^\[FAIL\]", out, re.MULTILINE)
            types: dict[str, int] = {}
            for kind in re.findall(r"^\[OK\]\s+\((\w+)\)", out, re.MULTILINE):
                types[kind] = types.get(kind, 0) + 1
            pv_ok = rc == 0 and len(ok_lines) == 28 and not fail_lines and types == EXPECTED_PKG_VALIDATE_OK_TYPES
            pkgtool_evidence["pkg_validate"] = {"rc": rc, "ok": len(ok_lines), "fail": len(fail_lines), "types": types,
                                                "tail": "\n".join(out.strip().splitlines()[-4:])}
            a.check("pkgtool.validate", pv_ok,
                    f"rc={rc} ok={len(ok_lines)} fail={len(fail_lines)} types={types}",
                    tail="\n".join(out.strip().splitlines()[-6:]))
            rc, out = run_cmd([pkgtool, "pkg_listentries", joined], cwd=work_dir, env=rt_env)
            ent_lines = [ln for ln in out.splitlines() if ln.strip()]
            has_sfo = "PARAM_SFO" in out
            has_icon = "ICON0_PNG" in out
            pkgtool_evidence["pkg_listentries"] = {"rc": rc, "entries_detected": len(ent_lines), "has_sfo": has_sfo,
                                                   "has_icon": has_icon, "text": out.strip()[:1500]}
            a.check("pkgtool.listentries", rc == 0 and has_sfo and has_icon,
                    f"rc={rc} lines={len(ent_lines)} PARAM_SFO={has_sfo} ICON0_PNG={has_icon}")
            if extract_dir is None:
                extract_dir = work_dir / "extract"
            if extract_dir.exists():
                shutil.rmtree(extract_dir)
            extract_dir.mkdir(parents=True, exist_ok=True)
            rc, out = run_cmd([pkgtool, "pkg_extract", "--verbose", joined, extract_dir], cwd=work_dir, env=rt_env)
            uroot = extract_dir / "uroot"
            pkgtool_evidence["pkg_extract"] = {"rc": rc, "uroot": uroot.is_dir(),
                                               "tail": "\n".join(out.strip().splitlines()[-4:])}
            a.check("pkgtool.extract", rc == 0 and uroot.is_dir(), f"rc={rc} uroot={uroot.is_dir()} dir={extract_dir}",
                    tail="\n".join(out.strip().splitlines()[-6:]))
            if uroot.is_dir():
                extract_uroot = uroot
    else:
        a.observations.append("--pkgtool not supplied: pkg_validate/listentries/extract were not re-run independently")

    if extract_uroot is None and extract_dir is not None:
        cand = extract_dir / "uroot"
        if cand.is_dir():
            extract_uroot = cand
    evidence["pkgtool"] = pkgtool_evidence

    # ------------------------------------------------------------ 5. extracted tree audit
    if extract_uroot is not None:
        actual = walk_files(extract_uroot)
        actual_paths = set(actual)
        expected_inner_paths = {r["path"] for r in expected_inner}
        expected_all_paths = {r["path"] for r in staged_files}
        missing_inner = sorted(expected_inner_paths - actual_paths)
        extra_actual = sorted(actual_paths - expected_inner_paths)
        # PkgTool pkg_extract materialises the in-image files plus a generated
        # 96-byte sce_sys/keystone; icon0.png and param.sfo are header entries
        # that are not written into uroot.
        ALLOWED_EXTRACT_EXTRA = {"sce_sys/keystone"}
        unexpected_extra = sorted(set(extra_actual) - ALLOWED_EXTRACT_EXTRA)
        mism = []
        for rec in expected_inner:
            p = rec["path"]
            fp = actual.get(p)
            if fp is None:
                continue
            if fp.stat().st_size != rec["bytes"] or sha256_file(fp) != rec["sha256"]:
                mism.append({"path": p, "bytes": fp.stat().st_size, "sha256": sha256_file(fp),
                             "want_bytes": rec["bytes"], "want_sha256": rec["sha256"]})
        a.check("extract.inner_files_match_staging",
                not missing_inner and not mism and not unexpected_extra,
                f"extracted_files={len(actual_paths)} expected_inner={len(expected_inner_paths)} "
                f"matched_hashes={len(expected_inner_paths) - len(mism) - len(missing_inner)} missing={missing_inner[:5]} "
                f"pkgtool_generated_extra={extra_actual} unexpected={unexpected_extra[:5]} mismatches={mism[:5]}")
        staged_not_extracted = sorted(expected_all_paths - actual_paths)
        if staged_not_extracted:
            a.observations.append(
                f"staged files not written into uroot by pkg_extract (header/metadata entries): {staged_not_extracted}")
        gen_extras = {}
        for name in extra_actual:
            fp = actual[name]
            gen_extras[name] = {"bytes": fp.stat().st_size, "sha256": sha256_file(fp)}
        if gen_extras:
            a.observations.append(f"pkg_extract generated extras not in staging.files: {gen_extras}")
        evidence["extracted"] = {"uroot": str(extract_uroot), "file_count": len(actual_paths),
                                 "matched_staging_hashes": len(expected_inner_paths) - len(mism) - len(missing_inner),
                                 "pkgtool_generated_extras": gen_extras,
                                 "staged_not_extracted": staged_not_extracted}

        # 5a. eboot fSELF + create-fself reproduction
        eb = actual["eboot.bin"] if "eboot.bin" in actual else None
        eb_ok = False
        eb_extra: dict = {}
        if eb is not None:
            eb_size = eb.stat().st_size
            eb_sha = sha256_file(eb)
            eb_magic = magic_of(eb)
            eb_ok = (eb_size == eboot.get("bytes") and eb_sha == eboot.get("sha256") and eb_magic == FSELF_MAGIC
                     and build_info.get("eboot_sha256", "").lower() == eb_sha)
            eb_extra = {"bytes": eb_size, "sha256": eb_sha, "magic": eb_magic}
        a.check("extract.eboot_anchor", eb_ok,
                f"eboot={ {k: v for k, v in eb_extra.items()} } report_eboot={ {k: eboot.get(k) for k in ('bytes', 'sha256')} }")

        cf_dir = Path(args.create_fself_dir).resolve() if args.create_fself_dir else None
        elf_path = Path(args.elf).resolve() if args.elf else None
        if eb is not None and cf_dir is not None and elf_path is not None and (cf_dir / "create-fself.exe").is_file():
            cf_exe = cf_dir / "create-fself.exe"
            tc_root = cf_dir.parent
            cf_env = {"OO_PS4_TOOLCHAIN": tc_root.as_posix()}
            elf_sha_file = sha256_file(elf_path)
            elf_bytes = elf_path.read_bytes()
            extracted_bytes = eb.read_bytes()
            marker = b"drunken_goddess.elf\x00"
            embedded_path = None
            if marker in extracted_bytes:
                pos = extracted_bytes.rfind(marker)
                start = pos
                while start > 0 and 32 <= extracted_bytes[start - 1] < 127:
                    start -= 1
                embedded_path = extracted_bytes[start:pos + len(marker) - 1].decode("latin-1")
            stage = work_dir / "fself_repro"
            if stage.exists():
                shutil.rmtree(stage)
            stage.mkdir(parents=True)
            exact_oelf = stage / "exact.oelf"
            exact_out = stage / "exact_eboot.bin"
            # create-fself embeds the literal -in string (and a 32-byte field
            # derived from it) in the fSELF.  Reproduce byte-for-byte by
            # recreating the exact embedded input path locally, running
            # create-fself with that literal string, then cleaning up only the
            # paths we created.
            ok_path = bool(
                embedded_path and len(embedded_path) >= 3 and embedded_path[0].isalpha()
                and embedded_path[1] == ":"
                and embedded_path.replace("\\", "/").endswith("/drunken_goddess.elf")
            )
            repro_err = ""
            exact_bytes = None
            exact_sha = None
            created_root: Path | None = None
            created_file = False
            local_in: Path | None = Path(embedded_path) if ok_path else None
            try:
                if ok_path and local_in is not None:
                    if local_in.exists():
                        if not (local_in.is_file() and local_in.read_bytes() == elf_bytes):
                            ok_path = False
                            repro_err = f"embedded input path exists with different content: {local_in}"
                    else:
                        cur = local_in.parent
                        while not cur.exists() and cur.parent != cur:
                            cur = cur.parent
                        created_root = cur
                        local_in.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(elf_path, local_in)
                        created_file = True
                    if ok_path:
                        rc, out = run_cmd([cf_exe, f"-in={embedded_path}", f"-out={exact_oelf.as_posix()}",
                                           f"-eboot={exact_out.as_posix()}", "--paid", "0x3800000000000011"],
                                          cwd=cf_dir, env=cf_env, timeout=900)
                        if rc == 0 and exact_out.is_file():
                            exact_bytes = exact_out.read_bytes()
                            exact_sha = sha256_bytes(exact_bytes)
                        else:
                            ok_path = False
                            repro_err = f"rc={rc} out={out.strip()[:300]}"
            finally:
                if created_file and local_in is not None:
                    try:
                        if local_in.is_file():
                            local_in.unlink()
                        d = local_in.parent
                        while created_root is not None and d != created_root and d.parent != d:
                            try:
                                d.rmdir()
                            except OSError:
                                break
                            d = d.parent
                    except Exception:  # noqa: BLE001
                        pass
            if exact_sha is not None and exact_bytes is not None:
                same = extracted_bytes == exact_bytes
                cf_ok = (elf_sha_file == expect_elf_sha and same and exact_sha == eb_extra.get("sha256"))
                eb_extra.update({
                    "create_fself_input_elf_sha256": elf_sha_file,
                    "embedded_input_path": embedded_path,
                    "embedded_path_absolute_windows": bool(embedded_path and len(embedded_path) > 2 and embedded_path[1] == ":"),
                    "repro_eboot_sha256": exact_sha,
                    "repro_eboot_bytes": len(exact_bytes),
                    "repro_byte_identical": same,
                })
                a.check("extract.eboot_create_fself_provenance", cf_ok,
                        f"input_elf_sha={elf_sha_file} (expected {expect_elf_sha}) embedded_path={embedded_path!r} "
                        f"repro_sha={exact_sha} extracted_sha={eb_extra.get('sha256')} "
                        f"bytes={len(exact_bytes)}/{len(extracted_bytes)} byte_identical={same} "
                        f"exact_embedded_path_reproduced=True")
            else:
                a.check("extract.eboot_create_fself_provenance", False,
                        f"create-fself reproduction failed: {repro_err or 'no embeddable path found in eboot'} "
                        f"(input_elf_sha={elf_sha_file})")
        elif eb is not None and args.create_fself_dir:
            a.check("extract.eboot_create_fself_provenance", False,
                    f"create-fself.exe or --elf missing: create_fself_dir={cf_dir} elf={elf_path}")
        elif eb is not None:
            a.observations.append(
                "--elf/--create-fself-dir not both supplied: eboot provenance checked via report/build-info anchors only")
        evidence["extracted"]["eboot"] = eb_extra

        # 5b. full asset manifest payload verification on extracted assets
        assets_root = extract_uroot / "assets"
        if validator is not None and validator.is_file() and assets_root.is_dir():
            cmd = [sys.executable, str(validator), str(assets_root / "manifest.json"), "--root", str(assets_root),
                   "--verify-payloads"]
            if schema is not None and schema.is_file():
                cmd += ["--schema", str(schema)]
            rc, out = run_cmd(cmd, cwd=src_root, timeout=2400)
            last = out.strip().splitlines()[-1] if out.strip() else ""
            val_ok = rc == 0 and "payloads=verified" in out and "packs=10 entries=2681 pack_bytes=2444803422" in out
            a.check("extract.assets_validator", val_ok, last, rc=rc,
                    cmd=" ".join(str(c) for c in cmd))
            evidence["extracted"]["validator_line"] = last
        else:
            a.check("extract.assets_validator", False,
                    f"validator or extracted assets missing: validator={validator} assets_root={assets_root.is_dir()}")
            rc, out = -1, ""

        # 5c. p86 scoring/result inputs read out of the extracted packs
        xmanifest_path = assets_root / "manifest.json"
        if xmanifest_path.is_file():
            xmanifest = load_json(xmanifest_path)
            xby = {e["path"]: e for e in xmanifest.get("entries", [])}
            p86_rows = []
            p86_bad = []
            for p in P86_INPUT_PATHS:
                e = xby.get(p)
                if e is None:
                    p86_bad.append({"path": p, "error": "not in extracted assets manifest"})
                    continue
                try:
                    raw = extract_entry(assets_root, xmanifest, e)
                except Exception as exc:  # noqa: BLE001
                    p86_bad.append({"path": p, "error": f"extract failed: {exc!r}"})
                    continue
                digest = sha256_bytes(raw)
                src_rel = SCORING_SOURCE_BY_ENTRY.get(p)
                src_file = (src_root / src_rel) if (src_root is not None and src_rel) else None
                src_ok = None
                src_sha = None
                if src_file is not None and src_file.is_file():
                    sb = src_file.read_bytes()
                    src_sha = sha256_bytes(sb)
                    src_ok = sb == raw
                row = {"path": p, "pack": e.get("pack"), "offset": e.get("offset"), "size": e.get("size"),
                       "raw_size": e.get("raw_size"), "codec": e.get("codec"),
                       "manifest_sha256": e.get("sha256"), "extracted_sha256": digest, "extracted_bytes": len(raw),
                       "manifest_match": digest == e.get("sha256") and len(raw) == e.get("raw_size"),
                       "source": src_rel, "source_sha256": src_sha, "source_byte_equal": src_ok}
                p86_rows.append(row)
                if not row["manifest_match"] or src_ok is False:
                    p86_bad.append(row)
            avail = [r for r in p86_rows if r["path"] not in P86_AGGREGATE_DEFERRED]
            agg = [r for r in p86_rows if r["path"] in P86_AGGREGATE_DEFERRED]
            a.check("extract.p86_inputs",
                    not p86_bad and len(p86_rows) == len(P86_INPUT_PATHS)
                    and len(avail) == 19 and len(agg) == 2
                    and all(r["source_byte_equal"] is True for r in avail)
                    and all(r["manifest_match"] and r["source"] is None for r in agg),
                    f"inputs={len(p86_rows)}/{len(P86_INPUT_PATHS)} manifest_match={sum(1 for r in p86_rows if r['manifest_match'])} "
                    f"source_byte_equal={sum(1 for r in avail if r['source_byte_equal'] is True)}/{len(avail)} "
                    f"generated_aggregates_deferred={len(agg)} ({[r['path'] for r in agg]}) bad={len(p86_bad)}",
                    bad=p86_bad[:3])
            if agg:
                a.observations.append(
                    "p86 entries with no single tree source file verified by manifest payload only: "
                    + ", ".join(f"{r['path']} sha256={r['extracted_sha256']} bytes={r['extracted_bytes']}" for r in agg))
            sc = next((r for r in p86_rows if r["path"] == "gameplay/scoring"), None)
            a.check("extract.scoring_anchor",
                    bool(sc and sc["extracted_sha256"] == SCORING_SHA256 and sc["extracted_bytes"] == SCORING_BYTES
                         and sc["pack"] == SCORING_PACK and sc["offset"] == SCORING_OFFSET and sc["size"] == SCORING_SIZE),
                    f"gameplay/scoring={None if sc is None else {k: sc[k] for k in ('pack', 'offset', 'size', 'raw_size', 'codec', 'extracted_sha256')}}")
            scoring_sem = {}
            if sc is not None:
                try:
                    raw = extract_entry(assets_root, xmanifest, xby["gameplay/scoring"])
                    sj = json.loads(raw.decode("utf-8"))
                    plt = sj.get("data", {}).get("playerLevelTable", {})
                    scoring_sem = {"schema": sj.get("schema"), "counts": sj.get("counts"),
                                   "rows": len(plt.get("rows", [])), "rowCount": plt.get("rowCount"),
                                   "asset": plt.get("asset")}
                    a.check("extract.scoring_semantics",
                            scoring_sem["schema"] == "dgps4.gameplay.scoring/1"
                            and scoring_sem["counts"] == {"characters": 2, "maxLevel": 20, "minLevel": 1,
                                                         "playerLevelRows": 20, "totalXpToLevelHard": 1934,
                                                         "totalXpToLevelNormal": 1372}
                            and scoring_sem["rows"] == 20 == scoring_sem["rowCount"],
                            f"{scoring_sem}")
                except Exception as exc:  # noqa: BLE001
                    a.check("extract.scoring_semantics", False, f"parse failed: {exc!r}")
            evidence["extracted"]["p86_inputs"] = p86_rows
            evidence["extracted"]["scoring_semantics"] = scoring_sem
        else:
            a.check("extract.p86_inputs", False, "extracted assets manifest missing")

        # 5d. 7 shaders in the extracted tree
        sh_dir = assets_root / "shaders"
        actual_sh = {}
        if sh_dir.is_dir():
            for p in sorted(sh_dir.iterdir()):
                if p.is_file():
                    actual_sh[p.name] = (p.stat().st_size, sha256_file(p))
        sh_ok = actual_sh == SHADERS
        a.check("extract.shaders", sh_ok,
                f"extracted={len(actual_sh)} expected=7 all_sha_size_match={sh_ok}",
                shaders=[{"file": n, "bytes": b, "sha256": s} for n, (b, s) in sorted(actual_sh.items())])
        evidence["extracted"]["shaders"] = [{"file": n, "bytes": b, "sha256": s} for n, (b, s) in sorted(actual_sh.items())]

        # 5e. prepared movies manifest in the extracted tree
        prep = assets_root / "prepared_movies_manifest.json"
        if prep.is_file():
            pb = prep.read_bytes()
            psha = sha256_bytes(pb)
            prep_ok = len(pb) == expect_prep_bytes and psha == expect_prep_sha
            byte_eq_src = None
            src_prep = Path(args.prepared_source).resolve() if args.prepared_source else None
            if src_prep is not None and src_prep.is_file():
                byte_eq_src = src_prep.read_bytes() == pb
            pj = json.loads(pb.decode("utf-8"))
            videos = pj.get("videos", [])
            out_names = {Path(v.get("output_relpath", "")).name for v in videos if isinstance(v, dict)}
            bundle_movie_names = {Path(r["path"]).name for r in b_loose}
            a.check("extract.prepared_manifest",
                    prep_ok and len(videos) == 85 and out_names == bundle_movie_names
                    and (byte_eq_src is not False),
                    f"sha256={psha} bytes={len(pb)} videos={len(videos)} names_match_bundle_loose={out_names == bundle_movie_names} "
                    f"source_byte_equal={byte_eq_src} schema={pj.get('schema')} task={pj.get('task')}",
                    summary=pj.get("summary"))
            evidence["extracted"]["prepared_manifest"] = {
                "sha256": psha, "bytes": len(pb), "videos": len(videos),
                "names_match_bundle_loose": out_names == bundle_movie_names,
                "source_byte_equal": byte_eq_src, "summary": pj.get("summary"),
            }
        else:
            a.check("extract.prepared_manifest", False, f"missing {prep}")
    else:
        a.observations.append(
            "no extracted tree available: extracted staged-asset audit (bundle payloads, 7 shaders, prepared manifest, "
            "eboot create-fself provenance) was not executed")

    return a, evidence


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--release-dir", required=True, help="flat dir with release-manifest.json, parts, metadata")
    ap.add_argument("--work-dir", required=True, help="scratch dir for joined PKG + extract + create-fself staging")
    ap.add_argument("--joined-pkg", default="", help="use an existing joined PKG instead of joining parts")
    ap.add_argument("--pkgtool", default="", help="dir containing PkgTool.Core.exe (enables independent validate/listentries/extract)")
    ap.add_argument("--extract-dir", default="", help="dir holding an existing pkg_extract result (uroot/)")
    ap.add_argument("--elf", default="", help="expected runtime ELF file for create-fself reproduction")
    ap.add_argument("--create-fself-dir", default="", help="dir containing create-fself.exe (toolchain root = parent)")
    ap.add_argument("--source-root", default="", help="repo tree with data/** sources for p86 scoring comparison + validator")
    ap.add_argument("--validator", default="", help="validate_asset_manifest.py path (default <source-root>/tools/ps4/...)")
    ap.add_argument("--schema", default="", help="asset_manifest.schema.json path (default <source-root>/docs/ps4/...)")
    ap.add_argument("--bundle-sums", default="", help="optional independent bundle-uniform720-v2 SHA256SUMS for 96-asset cross-check")
    ap.add_argument("--prepared-source", default="", help="optional prepared_movies_manifest.json source to byte-compare")
    ap.add_argument("--expect-elf-sha256", default=FINAL_ELF_SHA256)
    ap.add_argument("--expect-elf-bytes", type=int, default=FINAL_ELF_BYTES)
    ap.add_argument("--expect-prepared-sha256", default=PREPARED_SHA256)
    ap.add_argument("--expect-prepared-bytes", type=int, default=PREPARED_BYTES)
    ap.add_argument("--label", default="")
    ap.add_argument("--out", default="", help="write JSON evidence to this path")
    args = ap.parse_args(argv)

    a, evidence = audit_release(args)
    s = a.summary()
    evidence["summary"] = s
    evidence["checks"] = a.checks
    evidence["observations"] = a.observations
    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(evidence, indent=1), encoding="utf-8")
    print(f"{s['verdict']}: checks={s['passed']}/{s['total']} passed blocking_failures={s['blocking_failures']} "
          f"nonblocking={s['failed_nonblocking']}")
    for c in a.checks:
        print(f"  [{'OK' if c['ok'] else ('WARN' if not c['blocking'] else 'FAIL')}] {c['id']}: {c['detail']}")
    for o in a.observations:
        print(f"  OBS: {o}")
    return 0 if s["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
