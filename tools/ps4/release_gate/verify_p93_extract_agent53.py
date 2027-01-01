#!/usr/bin/env python3
"""p93 helper (agent-53): independent verifier for an extracted canonical v2.1 PKG.

Runs only over local bytes extracted from the single-file PKG with OpenOrbis
PkgTool.Core (plus the standalone ELF and package-report.json when supplied).
Checks the crash-fix invariants on the real packaged payload:

  * extracted tree inventory (422 files / 2,762,823,233 B expected) and every
    staging entry recorded in package-report.json (321 extras + 96 assets + app)
    present in the extraction with matching sha256/bytes (only PKG system
    entries param.sfo/icon0.png live outside the extraction; keystone is
    emitted by PkgTool on extract);
  * 3 boot-required /app0 files (the interim 6c411665 crash root cause):
    blueprint_probe.json f65d1295, title.json f393fbe3, video_inventory.json
    a706f8b9, exact sha256 + bytes;
  * 7 GNM shader .sb files, exact sha256 + bytes;
  * 3 byte-identical uniform720 movie-manifest copies (292,017 B sha256
    370f53cf...), semantic identity (policy uniform720, 85/85 outputs 1280x720
    High@L4.0, output_bytes 118,386,369), recomputed pack_digest a670e088...,
    and all 85 packaged movies present at movies/movie_XX.mp4 AND
    assets/video/movie_XX.mp4 with the manifest output sha256/bytes;
  * standalone canonical ELF a1b86d9f (8,561,560 B): 0 host path tokens, exactly
    one NUL-wrapped '/app0/assets/shaders';
  * extracted eboot.bin (6,904,240 B): 1 NUL-wrapped '/app0/assets/shaders',
    0 'Program Files', only benign create-fself source-path 'C:/' metadata,
    SELF RX/RO payload segment byte-identical to standalone ELF
    [0x4000:0x638000] at eboot offset 0x3940;
  * no stale action-policy movie manifest 1df0c144 anywhere in the extraction.

No network, no original-game media required. Fail-closed: any missing or
mismatching check -> exit 1. Output is a small JSON evidence record.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
import zlib
from pathlib import Path

SCHEMA = "dgps4.p93.agent53-extract-verify/1"
TOOL = "tools/ps4/release_gate/verify_p93_extract_agent53.py"

CANONICAL_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANONICAL_ELF_BYTES = 8561560
CANONICAL_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANONICAL_PKG_BYTES = 2784952320
EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    "analysis/video/video_inventory.json": (
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
}

SHADER_PINS = {
    "assets/shaders/clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "assets/shaders/dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "assets/shaders/dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "assets/shaders/dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "assets/shaders/dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "assets/shaders/tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "assets/shaders/tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}

MANIFEST_COPIES = (
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017
MANIFEST_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
MANIFEST_OUTPUT_BYTES = 118386369
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
STALE_MANIFEST_BYTES = 165744

# Semantic bundle manifest (assets/manifest.json) pins for canonical c1d9a22a.
BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_MANIFEST_BYTES = 1131680
BUNDLE_SCHEMA = "dg.asset-manifest/1"
BUNDLE_BUILD_ID = "game-bundle-v2"
BUNDLE_GAME_ID = "drunken-goddess-reflux"
BUNDLE_ASSET_ROOT = "/app0/assets"
BUNDLE_PACK_COUNT = 10
BUNDLE_PACK_BYTES = 2444803422
BUNDLE_ENTRY_COUNT = 2681
BUNDLE_PACK_ENTRIES = 2596
BUNDLE_LOOSE_ENTRIES = 85
BUNDLE_LOOSE_BYTES = 118386369
BUNDLE_PACK_PINS = {
    "core": ("packs/core.dgpack", 952163, "c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940"),
    "data": ("packs/data.dgpack", 3393121, "504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89"),
    "fonts": ("packs/fonts.dgpack", 41789450, "fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e"),
    "ui": ("packs/ui.dgpack", 92409984, "b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662"),
    "audio": ("packs/audio.dgpack", 5059540, "cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6"),
    "audio_bgm": ("packs/audio_bgm.dgpack", 566989288, "c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378"),
    "audio_se": ("packs/audio_se.dgpack", 59436256, "c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48"),
    "audio_voice": ("packs/audio_voice.dgpack", 358782048, "fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db"),
    "textures": ("packs/textures.dgpack", 1064824576, "7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94"),
    "misc": ("packs/misc.dgpack", 251166996, "a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a"),
}
EXPECTED_EXTRAS = 321
EXPECTED_ASSETS = 96
EXPECTED_EXTRACT_FILES = 422
EXPECTED_EXTRACT_BYTES = 2762823233
EXPECTED_STAGING_FILES = 423
# PKG system entries that PkgTool keeps as package entries rather than writing
# into the extracted tree, plus the keystone file it emits on extract.
STAGING_ONLY_SYSTEM = {"sce_sys/icon0.png", "sce_sys/param.sfo"}
EXTRACT_ONLY_SYSTEM = {"sce_sys/keystone"}

HOST_TOKENS = (b"C:/", b"C:\\", b"D:/", b"D:\\", b"Program Files", b"\\Users\\")
SHADER_TOKEN = b"/app0/assets/shaders\x00"

SCHEMA_EXPECTED = "dgps4.prepared-movies.v1"


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def find_all(data: bytes, needle: bytes) -> list[int]:
    out = []
    i = 0
    while True:
        j = data.find(needle, i)
        if j < 0:
            break
        out.append(j)
        i = j + 1
    return out


def token_scan(data: bytes) -> dict:
    """Return host-token offsets and NUL-wrapped /app0 shader token offsets."""
    hits = {}
    for tok in HOST_TOKENS:
        offs = find_all(data, tok)
        if offs:
            hits[tok.decode("latin-1")] = [hex(o) for o in offs[:20]]
    shader_nul = find_all(data, SHADER_TOKEN)
    shader_any = find_all(data, b"/app0/assets/shaders")
    return {
        "host_token_offsets": hits,
        "host_token_count": sum(len(v) for v in hits.values()),
        "shader_token_nul_offsets": [hex(o) for o in shader_nul],
        "shader_token_nul_count": len(shader_nul),
        "shader_token_any_count": len(shader_any),
    }


def verify_manifest(uroot: Path, checks: list, blockers: list) -> dict:
    out = {"copies": {}, "semantic": None, "videos_checked": 0, "pack_digest_recomputed": None}
    raw_by_copy = {}
    for rel in MANIFEST_COPIES:
        p = uroot / rel
        if not p.is_file():
            checks.append({"id": f"manifest_present:{rel}", "ok": False, "detail": "missing"})
            blockers.append(f"movie manifest missing: {rel}")
            continue
        sha, n = sha256_file(p)
        ok = sha == MANIFEST_SHA and n == MANIFEST_BYTES
        checks.append({
            "id": f"manifest_copy:{rel}",
            "ok": ok,
            "detail": f"bytes={n} sha256={sha}",
        })
        if not ok:
            blockers.append(f"movie manifest copy mismatch: {rel} bytes={n} sha={sha}")
        out["copies"][rel] = {"bytes": n, "sha256": sha, "ok": ok}
        raw_by_copy[rel] = p.read_bytes()

    same_bytes = len(set(raw_by_copy.values())) == 1 and len(raw_by_copy) == len(MANIFEST_COPIES)
    checks.append({"id": "manifest_copies_byte_identical", "ok": same_bytes, "detail": f"distinct={len(set(raw_by_copy.values()))}"})
    if not same_bytes:
        blockers.append("three movie manifest copies are not byte-identical")

    if not raw_by_copy:
        return out
    first = next(iter(raw_by_copy.values()))
    try:
        doc = json.loads(first.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        checks.append({"id": "manifest_parse", "ok": False, "detail": f"{type(exc).__name__}: {exc}"})
        blockers.append(f"movie manifest unparseable: {exc}")
        return out

    videos = doc.get("videos")
    summary = doc.get("summary") if isinstance(doc.get("summary"), dict) else {}
    videos = videos if isinstance(videos, list) else []
    problems = []
    if doc.get("schema") != SCHEMA_EXPECTED:
        problems.append(f"schema={doc.get('schema')!r}")
    if doc.get("policy") != "uniform720":
        problems.append(f"policy={doc.get('policy')!r}")
    if len(videos) != 85:
        problems.append(f"videos={len(videos)}")
    if summary.get("inputs") != 85 or summary.get("outputs") != 85 or summary.get("passed") != 85:
        problems.append(f"summary counts inputs/outputs/passed={summary.get('inputs')}/{summary.get('outputs')}/{summary.get('passed')}")
    if summary.get("failed") != 0:
        problems.append(f"summary.failed={summary.get('failed')}")
    if summary.get("output_resolutions") != {"1280x720": 85}:
        problems.append(f"output_resolutions={summary.get('output_resolutions')!r}")
    if summary.get("output_bytes") != MANIFEST_OUTPUT_BYTES:
        problems.append(f"summary.output_bytes={summary.get('output_bytes')!r}")
    if summary.get("pack_digest_sha256") != MANIFEST_PACK_DIGEST:
        problems.append(f"summary.pack_digest_sha256={summary.get('pack_digest_sha256')!r}")
    if summary.get("input_bytes") != 484012981:
        problems.append(f"summary.input_bytes={summary.get('input_bytes')!r}")

    # Recompute the pack digest exactly as documented in the manifest recipe:
    # sha256 over ASCII lines 'index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n'
    # for index 0..84 in ascending order.
    lines = []
    total_out = 0
    ordered = sorted(videos, key=lambda v: v.get("index", -1))
    if [v.get("index") for v in ordered] != list(range(85)):
        problems.append("video indices are not 0..84")
    for v in ordered:
        inp = v.get("input") if isinstance(v.get("input"), dict) else {}
        outp = v.get("output") if isinstance(v.get("output"), dict) else {}
        lines.append(
            f"{v.get('index')}\t{v.get('action')}\t{inp.get('sha256')}\t{outp.get('sha256')}\t{outp.get('bytes')}\n"
        )
        total_out += int(outp.get("bytes") or 0)
    digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    out["pack_digest_recomputed"] = digest
    if digest != MANIFEST_PACK_DIGEST:
        problems.append(f"recomputed pack_digest={digest}")
    if total_out != MANIFEST_OUTPUT_BYTES:
        problems.append(f"sum output bytes={total_out}")

    # every packaged movie present in both /movies and /assets/video copies
    missing = 0
    mismatched = 0
    for v in ordered:
        outp = v.get("output") if isinstance(v.get("output"), dict) else {}
        idx = v.get("index")
        exp_sha = str(outp.get("sha256") or "")
        exp_bytes = int(outp.get("bytes") or -1)
        for copy_rel in (f"movies/movie_{int(idx):02d}.mp4" if isinstance(idx, int) else "", f"assets/video/movie_{int(idx):02d}.mp4" if isinstance(idx, int) else ""):
            if not copy_rel:
                continue
            p = uroot / copy_rel
            if not p.is_file():
                missing += 1
                continue
            got_sha, got_n = sha256_file(p)
            if got_sha != exp_sha or got_n != exp_bytes:
                mismatched += 1
            out["videos_checked"] += 1
    if missing:
        problems.append(f"missing packaged movie copies={missing}")
    if mismatched:
        problems.append(f"packaged movie copies mismatching manifest={mismatched}")

    # check outputs are all 1280x720 per manifest metadata
    bad_res = [v.get("index") for v in videos if (v.get("output") or {}).get("width") != 1280 or (v.get("output") or {}).get("height") != 720]
    if bad_res:
        problems.append(f"videos not 1280x720 in manifest metadata={bad_res[:5]}")

    out["semantic"] = {
        "schema": doc.get("schema"),
        "policy": doc.get("policy"),
        "videos": len(videos),
        "summary_output_bytes": summary.get("output_bytes"),
        "summary_pack_digest": summary.get("pack_digest_sha256"),
        "recomputed_pack_digest": digest,
        "sum_output_bytes": total_out,
        "missing_movie_copies": missing,
        "mismatched_movie_copies": mismatched,
        "problems": problems,
    }
    ok = not problems
    checks.append({
        "id": "manifest_semantic_uniform720",
        "ok": ok,
        "detail": f"videos={len(videos)} out_bytes={total_out} pack_digest={digest} movie_copies_checked={out['videos_checked']} problems={problems}",
    })
    if not ok:
        blockers.append("uniform720 manifest semantic check failed: " + "; ".join(problems))
    return out


def verify_bundle(root: Path, checks: list, blockers: list) -> dict:
    """Semantic audit of assets/manifest.json against the extracted tree.

    Re-derives, from bytes alone: pack file hashes/sizes, every pack entry
    (raw sha256 for codec none; zlib-decompressed sha256+raw_size for codec
    zlib), every loose entry present under assets/<path>, and the manifest
    identity pins. Any mismatch fails closed.
    """
    out = {"manifest": None, "packs": 0, "pack_entries_verified": 0,
           "loose_entries_verified": 0, "pack_entry_sha_mismatches": [],
           "loose_problems": [], "packs_meta": {}}
    mpath = root / "assets/manifest.json"
    if not mpath.is_file():
        checks.append({"id": "bundle_manifest_present", "ok": False, "detail": "missing"})
        blockers.append("bundle manifest missing: assets/manifest.json")
        return out
    raw = mpath.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    ok = sha == BUNDLE_MANIFEST_SHA and len(raw) == BUNDLE_MANIFEST_BYTES
    checks.append({"id": "bundle_manifest_pin", "ok": ok, "detail": f"bytes={len(raw)} sha256={sha}"})
    if not ok:
        blockers.append(f"bundle manifest pin mismatch: bytes={len(raw)} sha={sha}")
    out["manifest"] = {"bytes": len(raw), "sha256": sha}
    try:
        doc = json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        checks.append({"id": "bundle_manifest_parse", "ok": False, "detail": f"{type(exc).__name__}: {exc}"})
        blockers.append(f"bundle manifest unparseable: {exc}")
        return out

    problems = []
    if doc.get("schema") != BUNDLE_SCHEMA:
        problems.append(f"schema={doc.get('schema')!r}")
    if doc.get("build_id") != BUNDLE_BUILD_ID:
        problems.append(f"build_id={doc.get('build_id')!r}")
    if doc.get("game_id") != BUNDLE_GAME_ID:
        problems.append(f"game_id={doc.get('game_id')!r}")
    if doc.get("asset_root") != BUNDLE_ASSET_ROOT:
        problems.append(f"asset_root={doc.get('asset_root')!r}")

    packs = doc.get("packs") if isinstance(doc.get("packs"), list) else []
    entries = doc.get("entries") if isinstance(doc.get("entries"), list) else []
    if len(packs) != BUNDLE_PACK_COUNT:
        problems.append(f"packs={len(packs)}")
    if len(entries) != BUNDLE_ENTRY_COUNT:
        problems.append(f"entries={len(entries)}")
    pack_map = {}
    total_pack_bytes = 0
    for p in packs:
        pid = p.get("id")
        rel = f"assets/{p.get('path')}"
        pack_map[pid] = p
        total_pack_bytes += int(p.get("bytes") or 0)
        pin = BUNDLE_PACK_PINS.get(pid)
        if pin is not None:
            if (p.get("path"), p.get("bytes"), p.get("sha256")) != pin:
                problems.append(f"pack manifest pin mismatch: {pid}")
        pp = root / rel
        if not pp.is_file():
            problems.append(f"pack missing: {rel}")
            out["packs_meta"][pid] = {"present": False}
            continue
        psha, pn = sha256_file(pp)
        pok = psha == p.get("sha256") and pn == p.get("bytes")
        if not pok:
            problems.append(f"pack bytes mismatch: {pid} bytes={pn} sha={psha}")
        out["packs_meta"][pid] = {"present": True, "bytes": pn, "sha256": psha, "ok": pok}
        out["packs"] += 1
    if total_pack_bytes != BUNDLE_PACK_BYTES:
        problems.append(f"pack total bytes={total_pack_bytes}")

    pack_entries = [e for e in entries if e.get("storage") == "pack"]
    loose_entries = [e for e in entries if e.get("storage") == "loose"]
    if len(pack_entries) != BUNDLE_PACK_ENTRIES:
        problems.append(f"pack_entries={len(pack_entries)}")
    if len(loose_entries) != BUNDLE_LOOSE_ENTRIES:
        problems.append(f"loose_entries={len(loose_entries)}")
    if sum(int(e.get("size") or 0) for e in loose_entries) != BUNDLE_LOOSE_BYTES:
        problems.append("loose total bytes mismatch")

    # Pack entry byte verification, grouped per pack in offset order.
    by_pack = {}
    for e in pack_entries:
        by_pack.setdefault(e.get("pack"), []).append(e)
    for pid, elist in by_pack.items():
        meta = out["packs_meta"].get(pid)
        if not meta or not meta.get("present"):
            problems.append(f"entries reference missing pack {pid}")
            continue
        pp = root / f"assets/{pack_map[pid].get('path')}"
        with pp.open("rb") as f:
            for e in sorted(elist, key=lambda x: int(x.get("offset") or 0)):
                off = int(e.get("offset") or 0)
                size = int(e.get("size") or 0)
                raw_size = int(e.get("raw_size") or 0)
                if off < 0 or size < 0 or off + size > meta["bytes"]:
                    problems.append(f"entry out of pack bounds: {pid}:{e.get('path')}")
                    continue
                f.seek(off)
                blob = f.read(size)
                if len(blob) != size:
                    problems.append(f"short read: {pid}:{e.get('path')}")
                    continue
                codec = e.get("codec")
                if codec == "zlib":
                    try:
                        blob = zlib.decompress(blob)
                    except Exception as exc:  # noqa: BLE001
                        out["pack_entry_sha_mismatches"].append(f"{pid}:{e.get('path')}:zlib:{exc}")
                        continue
                    if len(blob) != raw_size:
                        out["pack_entry_sha_mismatches"].append(f"{pid}:{e.get('path')}:raw_size")
                        continue
                elif codec != "none":
                    out["pack_entry_sha_mismatches"].append(f"{pid}:{e.get('path')}:codec={codec}")
                    continue
                got = hashlib.sha256(blob).hexdigest()
                if got != e.get("sha256"):
                    out["pack_entry_sha_mismatches"].append(f"{pid}:{e.get('path')}:sha")
                out["pack_entries_verified"] += 1
    if out["pack_entry_sha_mismatches"]:
        problems.append(f"pack entry mismatches={len(out['pack_entry_sha_mismatches'])}")

    # Loose entries live under assets/<path>.
    for e in loose_entries:
        rel = f"assets/{e.get('path')}"
        p = root / rel
        if not p.is_file():
            out["loose_problems"].append(f"missing:{rel}")
            continue
        lsha, ln = sha256_file(p)
        if lsha != e.get("sha256") or ln != e.get("size"):
            out["loose_problems"].append(f"mismatch:{rel}")
        out["loose_entries_verified"] += 1
    if out["loose_problems"]:
        problems.append(f"loose mismatches={len(out['loose_problems'])}")

    ok = not problems
    checks.append({
        "id": "bundle_semantics_packs_entries_loose",
        "ok": ok,
        "detail": (f"packs={out['packs']}/{len(packs)} pack_entries_verified={out['pack_entries_verified']} "
                   f"loose_entries_verified={out['loose_entries_verified']} problems={problems[:8]}"),
    })
    if not ok:
        blockers.append("bundle semantic check failed: " + "; ".join(problems[:8]))
    return out


def verify_extract(root: Path, elf_path: Path | None = None, eboot_path: Path | None = None,
                   package_report: Path | None = None) -> dict:
    root = Path(root).resolve()
    checks = []
    blockers = []

    def add(cid: str, ok: bool, detail) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        if not ok:
            blockers.append(f"{cid}: {detail}")
        return bool(ok)

    # ---- inventory
    files = sorted(p for p in root.rglob("*") if p.is_file())
    rels = {p.relative_to(root).as_posix(): p for p in files}
    total_bytes = sum(p.stat().st_size for p in files)
    add("extract_file_count", len(files) == EXPECTED_EXTRACT_FILES, f"{len(files)} files (expected {EXPECTED_EXTRACT_FILES})")
    add("extract_total_bytes", total_bytes == EXPECTED_EXTRACT_BYTES, f"{total_bytes} B (expected {EXPECTED_EXTRACT_BYTES})")
    add("no_hidden_temp_files", not any(".hidden" in r or r.endswith(".part") for r in rels), f"count={len(rels)}")

    # ---- boot pins
    boot_res = {}
    for rel, (exp_n, exp_sha) in BOOT_PINS.items():
        p = root / rel
        if not p.is_file():
            add(f"boot:{rel}", False, "missing")
            boot_res[rel] = {"present": False, "ok": False}
            continue
        sha, n = sha256_file(p)
        ok = sha == exp_sha and n == exp_n
        add(f"boot:{rel}", ok, f"bytes={n} sha256={sha}")
        boot_res[rel] = {"present": True, "bytes": n, "sha256": sha, "ok": ok}

    # ---- shader pins
    shader_res = {}
    for rel, (exp_n, exp_sha) in SHADER_PINS.items():
        p = root / rel
        if not p.is_file():
            add(f"shader:{rel}", False, "missing")
            shader_res[rel] = {"present": False, "ok": False}
            continue
        sha, n = sha256_file(p)
        ok = sha == exp_sha and n == exp_n
        add(f"shader:{rel}", ok, f"bytes={n} sha256={sha}")
        shader_res[rel] = {"bytes": n, "sha256": sha, "ok": ok}

    # ---- movie manifest + movies
    manifest_res = verify_manifest(root, checks, blockers)

    # ---- asset bundle manifest semantics (packs/entries/loose)
    bundle_res = verify_bundle(root, checks, blockers)

    # ---- stale manifest scan (any file with old sha / size)
    stale_hits = []
    for rel, p in rels.items():
        if p.stat().st_size == STALE_MANIFEST_BYTES:
            sha, _ = sha256_file(p)
            if sha == STALE_MANIFEST_SHA:
                stale_hits.append(rel)
    add("no_stale_manifest_1df0c144", not stale_hits, f"hits={stale_hits}")

    # ---- ELF checks
    elf_res = None
    elf_bytes = None
    if elf_path is not None:
        elf_path = Path(elf_path)
        if not elf_path.is_file():
            add("elf_present", False, f"missing: {elf_path}")
        else:
            elf_bytes = elf_path.read_bytes()
            sha = hashlib.sha256(elf_bytes).hexdigest()
            add("elf_sha256", sha == CANONICAL_ELF_SHA and len(elf_bytes) == CANONICAL_ELF_BYTES,
                f"bytes={len(elf_bytes)} sha256={sha}")
            scan = token_scan(elf_bytes)
            add("elf_no_host_tokens", scan["host_token_count"] == 0, f"host_tokens={scan['host_token_offsets']}")
            add("elf_one_nul_shader_token", scan["shader_token_nul_count"] == 1, f"offsets={scan['shader_token_nul_offsets']}")
            elf_res = {"bytes": len(elf_bytes), "sha256": sha, **scan}

    # ---- eboot checks
    eb = Path(eboot_path) if eboot_path is not None else (root / "eboot.bin")
    eboot_res = None
    eb_bytes = None
    if eb.is_file():
        eb_bytes = eb.read_bytes()
        sha = hashlib.sha256(eb_bytes).hexdigest()
        add("eboot_sha256", sha == EBOOT_SHA and len(eb_bytes) == EBOOT_BYTES, f"bytes={len(eb_bytes)} sha256={sha}")
        scan = token_scan(eb_bytes)
        # permitted 'C:/' occurrence is only the create-fself source-path metadata
        c_hits = scan["host_token_offsets"].get("C:/", [])
        other_host = {k: v for k, v in scan["host_token_offsets"].items() if k != "C:/"}
        add("eboot_no_program_files_tokens", not other_host, f"tokens={other_host}")
        c_ctx = []
        for hx in c_hits[:5]:
            off = int(hx, 16)
            c_ctx.append(eb_bytes[off:off + 96].split(b"\x00", 1)[0].decode("latin-1", "replace"))
        # the only permitted 'C:/' is the -in ELF source path ending in .elf
        benign = len(c_hits) == 1 and all(c.endswith(".elf") for c in c_ctx)
        add("eboot_only_benign_c_path", benign, f"C:/ offsets={c_hits} values={c_ctx}")
        add("eboot_one_nul_shader_token", scan["shader_token_nul_count"] == 1, f"offsets={scan['shader_token_nul_offsets']}")
        seg_ok = None
        if elf_bytes is not None:
            seg = eb_bytes[0x3940:0x3940 + 0x634000]
            seg_ok = seg == elf_bytes[0x4000:0x638000]
            add("eboot_embedded_elf_segment_matches", seg_ok, f"eboot[0x3940:+0x634000] == elf[0x4000:0x638000] checked={len(seg)}")
            # embedded ELF header at 0x120: e_ident magic/class/data/version (first 7
            # bytes) must match standalone ELF; the SELF header sets EI_OSABI=9 and
            # e_type=0xFE10 (as create-fself emits), so those two fields differ.
            hdr_prefix_ok = eb_bytes[0x120:0x127] == elf_bytes[0:7]
            osabi = eb_bytes[0x127]
            etype = int.from_bytes(eb_bytes[0x130:0x132], "little")
            add("eboot_embedded_elf_header", hdr_prefix_ok and etype == 0xFE10,
                f"ident_prefix_match={hdr_prefix_ok} EI_OSABI={osabi} e_type=0x{etype:04x}")
        eboot_res = {"bytes": len(eb_bytes), "sha256": sha, **scan, "c_path_values": c_ctx, "segment_matches_elf": seg_ok}
    else:
        add("eboot_present", False, f"missing: {eb}")

    # ---- package-report staging cross-check
    pr_res = None
    if package_report is not None:
        pr_path = Path(package_report)
        if not pr_path.is_file():
            add("package_report_present", False, f"missing: {pr_path}")
        else:
            try:
                pr = json.loads(pr_path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                pr = None
                add("package_report_parse", False, f"{type(exc).__name__}: {exc}")
            if isinstance(pr, dict):
                pkg = pr.get("package") if isinstance(pr.get("package"), dict) else {}
                app = pr.get("app") if isinstance(pr.get("app"), dict) else {}
                elfrep = app.get("elf") if isinstance(app.get("elf"), dict) else {}
                staging = pr.get("staging") if isinstance(pr.get("staging"), dict) else {}
                add("package_report_pkg_sha", pkg.get("sha256") == CANONICAL_PKG_SHA and pkg.get("bytes") == CANONICAL_PKG_BYTES,
                    f"sha={pkg.get('sha256')} bytes={pkg.get('bytes')}")
                add("package_report_elf_sha", elfrep.get("sha256") == CANONICAL_ELF_SHA and elfrep.get("bytes") == CANONICAL_ELF_BYTES,
                    f"sha={elfrep.get('sha256')} bytes={elfrep.get('bytes')}")
                extras = staging.get("extras") if isinstance(staging.get("extras"), list) else []
                assets = staging.get("assets") if isinstance(staging.get("assets"), list) else []
                st_files = staging.get("files") if isinstance(staging.get("files"), list) else []
                add("package_report_counts",
                    len(extras) == EXPECTED_EXTRAS and len(assets) == EXPECTED_ASSETS and len(st_files) == EXPECTED_STAGING_FILES
                    and pr.get("extra_asset_file_count") == EXPECTED_EXTRAS,
                    f"extras={len(extras)} assets={len(assets)} files={len(st_files)} extra_asset_file_count={pr.get('extra_asset_file_count')}")
                st_rels = {e.get("path") for e in st_files if isinstance(e, dict)}
                missing_st = sorted(r for r in st_rels if r not in rels)
                extra_st = sorted(r for r in rels if r not in st_rels)
                expected_missing = sorted(STAGING_ONLY_SYSTEM)
                expected_extra = sorted(EXTRACT_ONLY_SYSTEM)
                add("staging_vs_extract_inventory", missing_st == expected_missing and extra_st == expected_extra,
                    f"missing_in_extract={missing_st} extra_in_extract={extra_st}")
                bad = []
                checked = 0
                for e in st_files:
                    if not isinstance(e, dict):
                        continue
                    rel = e.get("path")
                    if rel not in rels:
                        continue
                    p = rels[rel]
                    sha, n = sha256_file(p)
                    checked += 1
                    if sha != e.get("sha256") or n != e.get("bytes"):
                        bad.append(rel)
                add("staging_files_match_extract_bytes", not bad and checked >= 420,
                    f"checked={checked} mismatched={bad[:10]}")
                pr_res = {
                    "package_sha256": pkg.get("sha256"),
                    "package_bytes": pkg.get("bytes"),
                    "elf_sha256": elfrep.get("sha256"),
                    "extra_asset_file_count": pr.get("extra_asset_file_count"),
                    "staging_files_checked": checked,
                    "mismatched": bad[:10],
                    "missing_in_extract": missing_st,
                    "extra_in_extract": extra_st,
                }

    ok = not blockers
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "root": str(root),
        "ok": ok,
        "verdict": "PASS" if ok else "FAIL",
        "summary": {
            "files": len(files),
            "bytes": total_bytes,
            "checks": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "failed": sum(1 for c in checks if not c["ok"]),
        },
        "boot_files": boot_res,
        "shaders": shader_res,
        "movie_manifest": manifest_res,
        "bundle": bundle_res,
        "stale_manifest_hits": stale_hits,
        "elf": elf_res,
        "eboot": eboot_res,
        "package_report": pr_res,
        "checks": checks,
        "blockers": blockers,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--uroot", required=True, help="extracted /app0 root (contains assets/, data/, movies/, analysis/, eboot.bin)")
    ap.add_argument("--elf", default=None, help="standalone canonical ELF to verify (enables ELF/SELF checks)")
    ap.add_argument("--eboot", default=None, help="eboot.bin path (default: <uroot>/eboot.bin)")
    ap.add_argument("--package-report", default=None, help="a44 package-report.json for staging cross-check")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    res = verify_extract(Path(args.uroot), Path(args.elf) if args.elf else None,
                         Path(args.eboot) if args.eboot else None,
                         Path(args.package_report) if args.package_report else None)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        print(f"P93_EXTRACT_VERIFY {res['verdict']} passed={res['summary']['passed']}/{res['summary']['checks']} files={res['summary']['files']} bytes={res['summary']['bytes']}")
        for b in res["blockers"]:
            print("BLOCKER:", b)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
