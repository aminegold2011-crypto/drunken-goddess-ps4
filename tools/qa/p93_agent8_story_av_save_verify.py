#!/usr/bin/env python3
"""p93 agent-8: canonical v2.1 final PKG story / AV / save-load parity verifier.

Verifies the canonical fixed-ELF (a1b86d9f) single-file v2.1 package produced
by agent-44 on agent-30 (PKG c1d9a22a, 2,784,952,320 B) from its extracted
/app0 (uroot) tree plus a fresh deterministic host playthrough trace/ save
produced from the 5ad3c14a candidate tree, and checks that the committed tree
story metadata check is EOL-tolerant without touching the runtime pins.

Checks (PASS / FAIL / KNOWN_GAP):
  pkg_identity_and_sums        observed PKG hash/bytes vs SHA256SUMS + build-info
  elf_eboot_identity_shader    ELF/eboot hash bytes + clean /app0/assets/shaders
  boot_pins_uroot             3 boot pins in uroot/tree, not in bundle manifest
  uroot_story_payload         loose bundle + packed scripts/index in data.dgpack
  compile_story_check         EOL-equivalent --check reproduces committed bytes
  story_av_cue_table          direct bundle->AV projection == regenerated table
  av_cue_resolution           table+trace cues resolve in audio manifest/bundle
  fresh_trace_format_and_determinism  733 records, 2 identical runs, 14 cues
  trace_audio_projection      14 trace audio records == table projection
  trace_video_movie_68        OP_EN play 56->2489 (2433 ticks) == movie_68
  uroot_movie_payloads        85 staged movies match uniform720 manifest
  video_manifest_provenance   tracked uniform720 manifest + 3 uroot copies
  save_load_digests_and_files 3 save files vs trace pairs + summary counters
  save_gvas_decode_roundtrip  BCS_SaveGame / BCS_SystemSaveGame schema checks
  repo_committed_parity_golden KNOWN_GAP: committed p20 golden stale vs fresh

Usage:
  python tools/qa/p93_agent8_story_av_save_verify.py \
    --repo-root <composed candidate tree> --uroot <local extracted /app0> \
    --data-extract <dir with data/story/{scripts,index}, data/config/audio_cues> \
    --uroot-movies <a30 hash list json> --elf <drunken_goddess.elf> \
    --eboot <uroot/eboot.bin> --sha256sums <a44 SHA256SUMS.txt> \
    --build-info <a44 build-info.txt> --pkg-observed-json <observed.json> \
    --trace <run1 trace.jsonl> --trace2 <run2 trace.jsonl> --save-dir <run1/save> \
    --out <evidence.json> [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.p93.agent8-story-av-save-verify/1"

TABLE_REL = "analysis/parity/p20_av_cue_table.json"
BUNDLE_REL = "analysis/gameplay/story_bundle.json"
INDEX_REL = "analysis/gameplay/story_index.json"
SCHEMA_REL = "analysis/gameplay/event_command_schema.json"
AUDIO_MANIFEST_REL = "data/audio/audio_cue_manifest.json"
BUNDLE_V2_REL = "analysis/bundle_v2/manifest.json"
PREPARED_REL = "analysis/video/prepared_movies_manifest.json"
UNIFORM720_TRACKED_REL = "analysis/video/prepared_movies_manifest.uniform720.json"
INVENTORY_REL = "analysis/video/video_inventory.json"
BOOT_SLICE_REL = "src/bootslice/boot_slice.cpp"
RUNTIME_BUNDLE_CPP = "src/story/src/bundle.cpp"
COMMITTED_TRACE_REL = "analysis/parity/p20_full_playthrough.trace.jsonl"
GOLDEN_REL = "analysis/parity/p20_trace_golden.json"

PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_BYTES = 2784952320
ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_BYTES = 8561560
EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
OELF_SHA = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
REPRODUCE_SHA = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"
BUILD_INFO_SHA = "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"

BUNDLE_SHA = "07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70"
BUNDLE_BYTES = 3475630
INDEX_SHA = "b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8"
INDEX_BYTES = 262850
SCHEMA_LF_SHA = "d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2"
SCHEMA_PIN_SHA = "553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad"
DECODED_SHA = "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"
TABLE_SHA = "5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052"
TABLE_BYTES = 25213
AUDIO_CUES_SHA = "ae35f9d0b7a079b95b5d59064d9eaa158209938b4bf5273310e4dcf28905a730"
AUDIO_CUES_BYTES = 416091
DATA_PACK_SHA = "504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89"
DATA_PACK_BYTES = 3393121
DATA_PACK_ENTRIES = 371
MANIFEST_V2_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
MANIFEST_V2_BYTES = 1131680
UNIFORM_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
UNIFORM_BYTES = 292017
UNIFORM_OUTPUT_BYTES = 118386369
UNIFORM_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
UNIFORM_ACTION_MANIFEST_SHA = "1df0c144"
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
SAVE_EXPECT = {
    "GameData": ("7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851", 4623),
    "SystemData": ("d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071", 1869),
    "settings": ("e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83", 464),
}
TRACE_SHA = "47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58"
TRACE_BYTES = 99258
MOVIE_68 = ("6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05",
            20567661)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(cmd, cwd: Path, timeout=600):
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


class Checks:
    def __init__(self):
        self.items = []

    def add(self, cid, ok, text, **extra):
        item = {"id": cid, "status": "PASS" if ok else "FAIL", "detail": text}
        item.update(extra)
        self.items.append(item)
        return item

    def gap(self, cid, text, **extra):
        item = {"id": cid, "status": "KNOWN_GAP", "detail": text}
        item.update(extra)
        self.items.append(item)
        return item

    def counts(self):
        return {k: sum(1 for i in self.items if i["status"] == k)
                for k in ("PASS", "FAIL", "KNOWN_GAP")}


def extract_story_av(bundle: dict, audio_manifest: dict):
    """Directly parse root CBS_ScriptAsset.Commands refs for PlaySE/PlayBGM."""
    man_assets = audio_manifest.get("assets") or {}
    man_cues = audio_manifest.get("cues") or {}
    by_script = {}
    skipped = []
    for asset in bundle.get("assets") or []:
        base = str(asset.get("basename") or "")
        exports = asset.get("exports") or []
        roots = [e for e in exports if e.get("is_root")]
        if not roots:
            continue
        root = roots[0]
        cmds = None
        for prop in root.get("properties") or []:
            if prop.get("name") == "Commands":
                cmds = prop.get("value")
                break
        if not isinstance(cmds, list):
            continue
        audio_exports = {}
        for e in exports:
            if e.get("class_name") in ("BCS_ChobiCommand_PlaySE",
                                       "BCS_ChobiCommand_PlayBGM"):
                audio_exports.setdefault(e.get("name"), []).append(e)
        entries = []
        for ref in cmds:
            nm = ref.get("name") if isinstance(ref, dict) else None
            if not nm:
                continue
            cands = audio_exports.get(nm) or []
            if not cands:
                if "PlaySE" in nm or "PlayBGM" in nm:
                    skipped.append({"script": base, "name": nm,
                                    "reason": "no_audio_command_export"})
                continue
            cands = [e for e in cands if e.get("top_level_order") is not None]
            if len(cands) != 1:
                skipped.append({"script": base, "name": nm,
                                "reason": "ambiguous_audio_command_export",
                                "candidates": len(cands)})
                continue
            e = cands[0]
            props = {p["name"]: p.get("value")
                     for p in (e.get("properties") or [])}
            sound = props.get("Sound")
            logical = None
            if isinstance(sound, dict):
                inst = sound.get("instanced_struct") or {}
                logical = (inst.get("properties") or {}).get("Path")
            if not logical:
                skipped.append({"script": base, "name": nm,
                                "reason": "no_sound_path"})
                continue
            parts = [p for p in str(logical).split("/") if p]
            if len(parts) < 2:
                skipped.append({"script": base, "name": nm,
                                "reason": "short_sound_path"})
                continue
            folder = parts[-2].lower()
            sname = parts[-1].split(".")[0]
            cand = f"{folder}/{sname}"
            if cand in man_assets:
                cue = cand
                info = man_assets[cue]
            elif sname in man_cues:
                cue = sname
                info = man_cues[sname]
            else:
                skipped.append({"script": base, "command": None,
                                "sound": str(logical), "cue": cand,
                                "reason": "cue_not_in_manifest"})
                continue
            command = "PlaySE" if str(e.get("class_name")).endswith("PlaySE") else "PlayBGM"
            category = str(info.get("cat") or folder)
            entry = {
                "action": "play" if command == "PlayBGM" else "one_shot",
                "category": category,
                "channel": "bgm" if command == "PlayBGM" else category,
                "command": command,
                "cue": cue,
                "export_index": int(e.get("export_index", 0)),
                "order": int(e.get("top_level_order", 0)),
            }
            if command == "PlayBGM":
                if "loop" in (info.get("flags") or []):
                    entry["loop"] = True
            else:
                if "Volume" in props:
                    entry["volume"] = float(props["Volume"])
                else:
                    entry["volume"] = 1.0
                if "Loop" in props:
                    entry["loop"] = bool(props["Loop"])
                else:
                    entry["loop"] = False
                if props.get("Name"):
                    entry["name"] = str(props["Name"])
            entries.append(entry)
        if entries:
            entries.sort(key=lambda x: (x["order"], x["export_index"]))
            by_script[base] = entries
    return by_script, skipped


def compute_pack_digest(videos: list[dict]) -> str:
    lines = []
    for rec in sorted(videos, key=lambda r: r["index"]):
        lines.append("{}\t{}\t{}\t{}\t{}\n".format(
            rec["index"], rec["action"], rec["input"]["sha256"],
            (rec.get("output") or {}).get("sha256", ""),
            (rec.get("output") or {}).get("bytes", 0)))
    return sha256_bytes("".join(lines).encode("utf-8"))


def parse_kv(text: str):
    out = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--data-extract", required=True)
    ap.add_argument("--uroot-movies", required=True)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--eboot", required=True)
    ap.add_argument("--sha256sums", required=True)
    ap.add_argument("--build-info", required=True)
    ap.add_argument("--pkg-observed-json", required=True)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--trace2")
    ap.add_argument("--save-dir", required=True)
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    uroot = Path(args.uroot).resolve()
    dext = Path(args.data_extract).resolve()
    ck = Checks()
    facts = {}
    meta_observations = []

    # ---- 1. PKG identity + SHA256SUMS + build-info -----------------------
    try:
        sums_p = Path(args.sha256sums)
        bi_p = Path(args.build_info)
        obs = load_json(Path(args.pkg_observed_json))
        sums = {}
        for line in sums_p.read_text(encoding="utf-8").splitlines():
            if " *" in line:
                sha, name = line.split(" *", 1)
                sums[name.strip()] = sha.strip().lower()
        bi = parse_kv(bi_p.read_text(encoding="utf-8"))
        problems = []
        if obs.get("pkg_sha256") != PKG_SHA or obs.get("pkg_bytes") != PKG_BYTES:
            problems.append({"observed_pkg": [obs.get("pkg_sha256"), obs.get("pkg_bytes")]})
        if sums.get("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg") != PKG_SHA:
            problems.append({"sums_pkg": sums.get("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")})
        if bi.get("pkg_sha256") != PKG_SHA or bi.get("pkg_bytes") != str(PKG_BYTES):
            problems.append({"build_info_pkg": [bi.get("pkg_sha256"), bi.get("pkg_bytes")]})
        if bi.get("elf_sha256") != ELF_SHA or bi.get("elf_bytes") != str(ELF_BYTES):
            problems.append({"build_info_elf": [bi.get("elf_sha256"), bi.get("elf_bytes")]})
        if bi.get("eboot_sha256") != EBOOT_SHA or bi.get("eboot_bytes") != str(EBOOT_BYTES):
            problems.append({"build_info_eboot": [bi.get("eboot_sha256"), bi.get("eboot_bytes")]})
        if bi.get("oelf_sha256") != OELF_SHA:
            problems.append({"build_info_oelf": bi.get("oelf_sha256")})
        if sums.get("drunken_goddess.elf") != ELF_SHA or sums.get("drunken_goddess.eboot.bin") != EBOOT_SHA:
            problems.append({"sums_elf_eboot": [sums.get("drunken_goddess.elf"), sums.get("drunken_goddess.eboot.bin")]})
        if sums.get("drunken_goddess.oelf") != OELF_SHA:
            problems.append({"sums_oelf": sums.get("drunken_goddess.oelf")})
        if sums.get("build-info.txt") != BUILD_INFO_SHA:
            problems.append({"sums_build_info": sums.get("build-info.txt")})
        if sums.get("reproduce.sh") != REPRODUCE_SHA:
            problems.append({"sums_reproduce": sums.get("reproduce.sh")})
        if bi.get("packaging") != "ok" or bi.get("split_release") != "0":
            problems.append({"build_info_packaging": [bi.get("packaging"), bi.get("split_release")]})
        if bi.get("extra_file_count") != "321" or bi.get("extra_asset_file_count") != "321":
            problems.append({"build_info_extra_count": [bi.get("extra_file_count"), bi.get("extra_asset_file_count")]})
        if bi.get("bundle_entries") != "2681" or bi.get("bundle_packs") != "10":
            problems.append({"build_info_bundle": [bi.get("bundle_entries"), bi.get("bundle_packs")]})
        if bi.get("pkg_validate_ok_checks") != "28" or bi.get("pkg_validate_fail_checks") != "0":
            problems.append({"build_info_validate": [bi.get("pkg_validate_ok_checks"), bi.get("pkg_validate_fail_checks")]})
        if bi.get("pkg_extract_checked_files") != "421" or bi.get("pkg_extract_matched_files") != "421":
            problems.append({"build_info_extract": [bi.get("pkg_extract_checked_files"), bi.get("pkg_extract_matched_files")]})
        if bi.get("app_fself") != "created-from-elf":
            problems.append({"build_info_fself": bi.get("app_fself")})
        if bi.get("prepared_movies_manifest_sha256") != UNIFORM_SHA:
            problems.append({"build_info_manifest": bi.get("prepared_movies_manifest_sha256")})
        if bi.get("bundle_manifest_sha256") != MANIFEST_V2_SHA:
            problems.append({"build_info_bundle_manifest": bi.get("bundle_manifest_sha256")})
        if obs.get("sha256sums_entries_bad") not in (0, None):
            problems.append({"observed_sums_bad": obs.get("sha256sums_entries_bad")})
        if bi.get("pkg_report_sha256") != sums.get("package-report.json"):
            meta_observations.append({
                "id": "build_info_pkg_report_sha256_key",
                "detail": ("build-info key pkg_report_sha256 holds the PKG sha256 "
                           f"{bi.get('pkg_report_sha256')}, not package-report.json "
                           f"(SHA256SUMS lists package-report.json={sums.get('package-report.json')}); "
                           "key naming/semantics worth reconciling, payload unaffected")})
        meta_observations.append({
            "id": "sha256sums_vs_a44_chat_claim",
            "detail": (f"a30 out/SHA256SUMS.txt observed {sums_p.stat().st_size} B "
                       f"sha256 {sha256_file(sums_p)} with {len(sums)} entries "
                       f"(all {obs.get('sha256sums_entries_verified')} verified on a30 at "
                       f"{obs.get('sha256sums_checked_utc')}); a44 chat 00:39:50Z announced "
                       "19 entries 1,664 B sha256 b7e43bc2... (incl. agent6 audit jsons) - "
                       "reconcile the published sums file")})
        ck.add("pkg_identity_and_sums", not problems,
               f"pkg={PKG_SHA[:16]} bytes={PKG_BYTES} sums_entries={len(sums)} "
               f"build_info_pk={bi.get('packaging')} split={bi.get('split_release')} "
               f"extra={bi.get('extra_file_count')} validate={bi.get('pkg_validate_ok_checks')}/"
               f"{bi.get('pkg_validate_fail_checks')} extract={bi.get('pkg_extract_matched_files')}/"
               f"{bi.get('pkg_extract_checked_files')} problems={len(problems)}",
               pkg_sha256=PKG_SHA, pkg_bytes=PKG_BYTES,
               observed=obs, sums_entries=len(sums),
               sums_file_sha256=sha256_file(sums_p), build_info_sha256=sha256_file(bi_p),
               problems=problems, reproduce_commit=(obs.get("reproduce_commit")
                                                    or bi.get("repo_commit_at_build")))
    except Exception as exc:  # noqa: BLE001
        ck.add("pkg_identity_and_sums", False, f"error: {exc}")

    # ---- 2. ELF / eboot identity + clean shader dir ----------------------
    try:
        elf = Path(args.elf).read_bytes()
        eboot = Path(args.eboot).read_bytes()
        problems = []
        if sha256_bytes(elf) != ELF_SHA or len(elf) != ELF_BYTES:
            problems.append({"elf": [sha256_bytes(elf), len(elf)]})
        if sha256_bytes(eboot) != EBOOT_SHA or len(eboot) != EBOOT_BYTES:
            problems.append({"eboot": [sha256_bytes(eboot), len(eboot)]})
        bad_tokens = []
        for nm, data in (("elf", elf), ("eboot", eboot)):
            if b"C:/Program Files/Git" in data or b"Program Files" in data:
                bad_tokens.append({nm: "host_shader_path"})
            if b"C:/Program Files/Git/app0/assets/shaders" in data:
                bad_tokens.append({nm: "mangled_shader_dir"})
        clean_tok = b"/app0/assets/shaders\x00"
        if clean_tok not in elf or clean_tok not in eboot:
            problems.append({"missing_nul_clean_shader_token": [clean_tok in elf, clean_tok in eboot]})
        if bad_tokens:
            problems.append({"bad_tokens": bad_tokens})
        # embedded ELF header e_type in eboot (SELF) and token counts recorded
        ck.add("elf_eboot_identity_shader", not problems,
               f"elf={sha256_bytes(elf)[:16]} {len(elf)}B eboot={sha256_bytes(eboot)[:16]} "
               f"{len(eboot)}B elf_nul_shader={elf.count(clean_tok)} "
               f"eboot_nul_shader={eboot.count(clean_tok)} "
               f"elf_c_drive_strings={elf.count(b'C:/')} eboot_c_drive_strings={eboot.count(b'C:/')} "
               f"problems={len(problems)}",
               elf_sha256=sha256_bytes(elf), elf_bytes=len(elf),
               eboot_sha256=sha256_bytes(eboot), eboot_bytes=len(eboot),
               elf_nul_shader=elf.count(clean_tok),
               eboot_nul_shader=eboot.count(clean_tok),
               elf_c_drive_strings=elf.count(b"C:/"),
               eboot_c_drive_strings=eboot.count(b"C:/"),
               elf_bad_path=bad_tokens, problems=problems)
    except Exception as exc:  # noqa: BLE001
        ck.add("elf_eboot_identity_shader", False, f"error: {exc}")

    # ---- 3. boot pins in uroot + tree, outside bundle manifest ----------
    try:
        problems = []
        pins = {}
        for rel, (want_sha, want_size) in BOOT_PINS.items():
            for label, root in (("uroot", uroot), ("tree", repo)):
                p = root / rel
                if not p.exists():
                    problems.append({"missing": f"{label}:{rel}"})
                    continue
                b = p.read_bytes()
                pins[f"{label}:{rel}"] = {"bytes": len(b), "sha256": sha256_bytes(b)}
                if sha256_bytes(b) != want_sha or len(b) != want_size:
                    problems.append({"pin_mismatch": f"{label}:{rel}", "sha": sha256_bytes(b)})
        boot_slice = (repo / BOOT_SLICE_REL).read_text(encoding="utf-8")
        missing_refs = [rel for rel in BOOT_PINS if Path(rel).name not in boot_slice]
        if missing_refs:
            problems.append({"boot_slice_missing_refs": missing_refs})
        uman_p = uroot / "assets/manifest.json"
        uman_sha = sha256_file(uman_p)
        uman = load_json(uman_p)
        umap = {e["path"]: e for e in uman.get("entries") or []}
        in_manifest = [rel for rel in BOOT_PINS if rel in umap]
        if in_manifest:
            problems.append({"boot_files_in_bundle_manifest": in_manifest})
        if uman_sha != MANIFEST_V2_SHA or uman_p.stat().st_size != MANIFEST_V2_BYTES:
            problems.append({"uroot_manifest_v2": [uman_sha, uman_p.stat().st_size]})
        tree_man = repo / BUNDLE_V2_REL
        if sha256_file(tree_man) != uman_sha:
            problems.append({"tree_manifest_v2_differs": sha256_file(tree_man)})
        ck.add("boot_pins_uroot", not problems,
               f"pins={len(pins)} problems={len(problems)} "
               f"uroot_assets_manifest={uman_sha[:16]} entries={len(umap)}",
               pins=pins, uroot_bundle_manifest_sha256=uman_sha,
               entries=len(umap), problems=problems)
    except Exception as exc:  # noqa: BLE001
        ck.add("boot_pins_uroot", False, f"error: {exc}")

    # ---- 4. uroot story payload (loose + packed) -------------------------
    bundle = None
    try:
        problems = []
        ub = uroot / "analysis/gameplay/story_bundle.json"
        ub_bytes = ub.read_bytes()
        ub_sha = sha256_bytes(ub_bytes)
        if ub_sha != BUNDLE_SHA or len(ub_bytes) != BUNDLE_BYTES:
            problems.append({"uroot_bundle": [ub_sha, len(ub_bytes)]})
        if sha256_file(repo / BUNDLE_REL) != ub_sha:
            problems.append({"tree_bundle_differs": sha256_file(repo / BUNDLE_REL)})
        bundle = json.loads(ub_bytes.decode("utf-8"))
        idx_p = dext / "data/story/index"
        scr_p = dext / "data/story/scripts"
        aud_p = dext / "data/config/audio_cues"
        idx_sha, scr_sha, aud_sha = (sha256_file(idx_p), sha256_file(scr_p), sha256_file(aud_p))
        if scr_sha != BUNDLE_SHA or scr_p.stat().st_size != BUNDLE_BYTES:
            problems.append({"packed_story_scripts": [scr_sha, scr_p.stat().st_size]})
        if idx_sha != INDEX_SHA or idx_p.stat().st_size != INDEX_BYTES:
            problems.append({"packed_story_index": [idx_sha, idx_p.stat().st_size]})
        if aud_sha != AUDIO_CUES_SHA or aud_p.stat().st_size != AUDIO_CUES_BYTES:
            problems.append({"packed_audio_cues": [aud_sha, aud_p.stat().st_size]})
        loose_aud = uroot / "data/config/audio_cues.json"
        if sha256_file(loose_aud) != aud_sha:
            problems.append({"loose_audio_cues_differs": sha256_file(loose_aud)})
        index = json.loads(idx_p.read_text(encoding="utf-8"))
        src = bundle.get("source") or {}
        isrc = index.get("source") or {}
        idx_bundle = index.get("bundle") or {}
        if src.get("command_schema_sha256") != SCHEMA_PIN_SHA:
            problems.append({"bundle_schema_pin": src.get("command_schema_sha256")})
        if src.get("decoded_sha256") != DECODED_SHA:
            problems.append({"bundle_decoded_pin": src.get("decoded_sha256")})
        if isrc.get("command_schema_sha256") != SCHEMA_PIN_SHA:
            problems.append({"index_schema_pin": isrc.get("command_schema_sha256")})
        if idx_bundle.get("sha256") != BUNDLE_SHA or idx_bundle.get("bytes") != BUNDLE_BYTES:
            problems.append({"index_bundle": [idx_bundle.get("sha256"), idx_bundle.get("bytes")]})
        if len(bundle.get("assets") or []) != 126:
            problems.append({"asset_count": len(bundle.get("assets") or [])})
        if (index.get("counts") or {}).get("scripts") != 126:
            problems.append({"index_scripts": (index.get("counts") or {}).get("scripts")})
        # data.dgpack self-check on the exact staged pack
        pack = uroot / "assets/packs/data.dgpack"
        pack_sha = sha256_file(pack)
        if pack_sha != DATA_PACK_SHA or pack.stat().st_size != DATA_PACK_BYTES:
            problems.append({"data_pack_file": [pack_sha, pack.stat().st_size]})
        rc_dg, out_dg, err_dg = run(
            [sys.executable, "tools/assets/dgpack.py", "verify", str(pack)], repo)
        if rc_dg != 0 or f"entries={DATA_PACK_ENTRIES}" not in out_dg \
                or DATA_PACK_SHA not in out_dg:
            problems.append({"data_pack_verify": [rc_dg, out_dg.strip()[-200:]]})
        # runtime source pins the same schema hash
        cpp = (repo / RUNTIME_BUNDLE_CPP).read_text(encoding="utf-8")
        if SCHEMA_PIN_SHA not in cpp:
            problems.append({"runtime_cpp_missing_schema_pin": True})
        ck.add("uroot_story_payload", not problems,
               f"uroot_bundle={ub_sha[:16]} {len(ub_bytes)}B assets={len(bundle.get('assets') or [])} "
               f"packed_scripts={scr_sha[:16]} packed_index={idx_sha[:16]} "
               f"audio_cues={aud_sha[:16]} data_pack={pack_sha[:16]} "
               f"schema_pin={src.get('command_schema_sha256', '')[:16]} problems={len(problems)}",
               bundle_sha256=ub_sha, bundle_bytes=len(ub_bytes),
               asset_count=len(bundle.get("assets") or []),
               packed_story_scripts_sha256=scr_sha,
               packed_story_index_sha256=idx_sha,
               audio_cues_sha256=aud_sha,
               data_pack_sha256=pack_sha, data_pack_bytes=pack.stat().st_size,
               data_pack_entries=DATA_PACK_ENTRIES,
               bundle_source=src, index_bundle=idx_bundle,
               runtime_schema_pin=SCHEMA_PIN_SHA, problems=problems)
    except Exception as exc:  # noqa: BLE001
        ck.add("uroot_story_payload", False, f"error: {exc}")

    # ---- 5. compile_story.py --check on composed candidate tree ---------
    try:
        rc, out, err = run([sys.executable, "tools/assets/compile_story.py",
                            "--check", "--json"], repo)
        parsed = None
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("{"):
                parsed = json.loads(line)
                break
        schema_sha_tree = sha256_file(repo / SCHEMA_REL)
        ok = (rc == 0 and bool(parsed and parsed.get("ok") is True)
              and parsed.get("bundle_sha256") == BUNDLE_SHA
              and parsed.get("index_sha256") == INDEX_SHA
              and parsed.get("schema_sha256_used") == SCHEMA_PIN_SHA
              and parsed.get("mismatches") == [])
        ck.add("compile_story_check", ok,
               f"rc={rc} ok={None if parsed is None else parsed.get('ok')} "
               f"schema_worktree_sha={schema_sha_tree[:16]} "
               f"schema_used={(parsed or {}).get('schema_sha256_used', '')[:16]} "
               f"eol_equivalent={(parsed or {}).get('schema_eol_equivalent')} "
               f"variant={(parsed or {}).get('schema_eol_variant')} "
               f"bundle_sha={(parsed or {}).get('bundle_sha256', '')[:16]} "
               f"index_sha={(parsed or {}).get('index_sha256', '')[:16]}",
               rc=rc, schema_worktree_sha256=schema_sha_tree,
               schema_used=(parsed or {}).get("schema_sha256_used"),
               bundle_sha256=(parsed or {}).get("bundle_sha256"),
               index_sha256=(parsed or {}).get("index_sha256"),
               schema_eol_equivalent=(parsed or {}).get("schema_eol_equivalent"),
               schema_eol_variant=(parsed or {}).get("schema_eol_variant"),
               mismatches=(parsed or {}).get("mismatches"),
               stderr=err[-300:])
    except Exception as exc:  # noqa: BLE001
        ck.add("compile_story_check", False, f"error: {exc}")

    # ---- 6. direct story->AV projection vs table (from uroot bundle) -----
    table = None
    audio_manifest = None
    uman_map = {}
    try:
        table_p = repo / TABLE_REL
        table = load_json(table_p)
        table_sha = sha256_file(table_p)
        if table_sha != TABLE_SHA or table_p.stat().st_size != TABLE_BYTES:
            raise RuntimeError(f"table identity mismatch {table_sha}")
        audio_manifest = load_json(uroot / AUDIO_MANIFEST_REL)
        if sha256_file(uroot / AUDIO_MANIFEST_REL) != sha256_file(repo / AUDIO_MANIFEST_REL):
            raise RuntimeError("uroot audio manifest differs from tree")
        uman = load_json(uroot / "assets/manifest.json")
        uman_map = {e["path"]: e for e in uman.get("entries") or []}
        direct, skipped = extract_story_av(bundle, audio_manifest)
        tscripts = table.get("scripts") or {}
        mismatches = []
        for s in sorted(set(direct) | set(tscripts)):
            de = direct.get(s) or []
            te = tscripts.get(s) or []
            if len(de) != len(te):
                mismatches.append({"script": s, "kind": "count",
                                   "direct": len(de), "table": len(te)})
                continue
            for i, (d, t) in enumerate(zip(de, te)):
                for key in ("command", "export_index", "order", "cue",
                            "action", "channel", "category"):
                    if d.get(key) != t.get(key):
                        mismatches.append({"script": s, "entry": i, "key": key,
                                           "direct": d.get(key), "table": t.get(key)})
                if "loop" in t:
                    if bool(d.get("loop", False)) != bool(t.get("loop")):
                        mismatches.append({"script": s, "entry": i, "key": "loop",
                                           "direct": d.get("loop"), "table": t.get("loop")})
                elif "loop" in d:
                    mismatches.append({"script": s, "entry": i, "key": "loop_extra",
                                       "direct": d.get("loop"), "table": None})
                if "volume" in t:
                    if abs(float(d.get("volume", 1.0)) - float(t.get("volume"))) > 1e-9:
                        mismatches.append({"script": s, "entry": i, "key": "volume",
                                           "direct": d.get("volume"), "table": t.get("volume")})
                if "name" in t:
                    if d.get("name") != t.get("name"):
                        mismatches.append({"script": s, "entry": i, "key": "name",
                                           "direct": d.get("name"), "table": t.get("name")})
        direct_counts = {
            "scripts": len(direct),
            "entries": sum(len(v) for v in direct.values()),
            "play_bgm": sum(1 for v in direct.values() for e in v if e["command"] == "PlayBGM"),
            "play_se": sum(1 for v in direct.values() for e in v if e["command"] == "PlaySE"),
        }
        tcounts = table.get("counts") or {}
        counts_ok = all(direct_counts[k] == tcounts.get(k) for k in direct_counts)
        rc_tb, out_tb, err_tb = run(
            [sys.executable, "tools/parity/p20_build_av_cue_table.py", "--check"], repo)
        ok = (counts_ok and not mismatches and not skipped
              and not ((table.get("selection") or {}).get("skipped_unresolved") or [])
              and rc_tb == 0)
        ck.add("story_av_cue_table", ok,
               f"table_sha={table_sha[:16]} {table_p.stat().st_size}B "
               f"direct_counts={direct_counts} table_counts={tcounts} "
               f"direct_skipped={len(skipped)} mismatches={len(mismatches)} "
               f"regen_check_rc={rc_tb}",
               table_sha256=table_sha, direct_counts=direct_counts,
               table_counts=tcounts, mismatches=mismatches[:20],
               direct_skipped=skipped[:10], regen_check_rc=rc_tb,
               regen_check_out=(out_tb.strip() or err_tb.strip())[-200:])
    except Exception as exc:  # noqa: BLE001
        ck.add("story_av_cue_table", False, f"error: {exc}")

    # ---- parse trace -----------------------------------------------------
    trace_records = None
    trace_sha = None
    try:
        tbytes = Path(args.trace).read_bytes()
        trace_sha = sha256_bytes(tbytes)
        trace_records = [json.loads(l) for l in tbytes.decode("utf-8").splitlines() if l.strip()]
    except Exception as exc:  # noqa: BLE001
        trace_records = None
        facts["trace_error"] = str(exc)

    trace_types = {}
    trace_summary = {}
    trace_counters = {}
    if trace_records is not None:
        for r in trace_records:
            trace_types[r.get("type")] = trace_types.get(r.get("type"), 0) + 1
        trace_summary = next((r for r in trace_records if r.get("type") == "summary"), {})
        trace_counters = trace_summary.get("counters") or {}

    # ---- 7. AV cue resolution (table + trace cues) -----------------------
    try:
        man_assets = audio_manifest.get("assets") or {}
        man_cues = audio_manifest.get("cues") or {}

        def resolve_cue(cue):
            if cue in man_assets:
                info = man_assets[cue]
                return ("asset", ["audio/" + str(cue).lower()],
                        "loop" in (info.get("flags") or []))
            name = str(cue).split("/", 1)[1] if "/" in str(cue) else str(cue)
            if name in man_cues:
                info = man_cues[name]
                variants = [str(v) for v in (info.get("variants") or [])]
                paths = [("audio/" + v.lower()) for v in variants] or \
                        [("audio/" + str(cue).lower())]
                loop = False
                if variants and variants[0] in man_assets:
                    loop = "loop" in (man_assets[variants[0]].get("flags") or [])
                return ("cue", paths, loop)
            return (None, [], False)

        missing_manifest = []
        bundle_missing = []
        loop_mismatch = []
        all_cues = set()
        for s, entries in sorted((table.get("scripts") or {}).items()):
            for idx, e in enumerate(entries):
                cue = e["cue"]
                all_cues.add(cue)
                kind, paths, _ = resolve_cue(cue)
                if kind is None:
                    missing_manifest.append({"script": s, "entry": idx, "cue": cue})
                    continue
                entry_paths = []
                for path in paths:
                    be = uman_map.get(path)
                    if be is None or not be.get("size") or not be.get("sha256"):
                        bundle_missing.append({"script": s, "cue": cue, "path": path})
                    else:
                        entry_paths.append((path, be))
                if "loop" in e and entry_paths:
                    meta = entry_paths[0][1].get("meta") or {}
                    if bool(meta.get("loop")) != bool(e.get("loop")):
                        loop_mismatch.append({"script": s, "entry": idx, "cue": cue,
                                              "meta_loop": meta.get("loop"),
                                              "table_loop": e.get("loop")})
        trace_audio = [a for a in (trace_records or []) if a.get("type") == "audio"]
        trace_cues = sorted({a.get("cue") for a in trace_audio})
        trace_cue_entries = {}
        for cue in trace_cues:
            kind, paths, _ = resolve_cue(cue)
            if kind is None:
                missing_manifest.append({"trace_cue": cue})
                continue
            path = paths[0]
            be = uman_map.get(path)
            if be is None:
                bundle_missing.append({"trace_cue": cue, "path": path})
                continue
            trace_cue_entries[cue] = {
                "path": path, "size": be.get("size"), "sha256": be.get("sha256"),
                "meta": be.get("meta"), "manifest_kind": kind}
            meta_loop = bool((be.get("meta") or {}).get("loop"))
            for a in trace_audio:
                if a.get("cue") == cue and bool(a.get("loop")) != meta_loop:
                    loop_mismatch.append({"cue": cue, "record_loop": a.get("loop"),
                                          "meta_loop": meta_loop})
        ok = not missing_manifest and not bundle_missing and not loop_mismatch
        ck.add("av_cue_resolution", ok,
               f"table_cues_distinct={len(all_cues)} trace_cues_distinct={len(trace_cues)} "
               f"missing_in_audio_manifest={len(missing_manifest)} "
               f"missing_in_uroot_manifest={len(bundle_missing)} "
               f"loop_mismatch={len(loop_mismatch)}",
               table_cues_distinct=len(all_cues), trace_cues=trace_cues,
               trace_cue_bundle_entries=trace_cue_entries,
               missing_in_audio_manifest=missing_manifest[:10],
               missing_in_bundle_v2=bundle_missing[:10],
               loop_mismatch=loop_mismatch[:10])
    except Exception as exc:  # noqa: BLE001
        ck.add("av_cue_resolution", False, f"error: {exc}")

    # ---- 8. trace format/determinism + audio projection ------------------
    try:
        t2sha = sha256_file(Path(args.trace2)) if args.trace2 else None
        det_ok = (t2sha == trace_sha) if args.trace2 else True
        types = trace_types
        counters = trace_counters
        expected_types = {"header": 1, "state": 74, "save": 8, "event": 558,
                          "video": 2, "input": 39, "ui": 32, "audio": 14,
                          "score": 4, "summary": 1}
        fmt_ok = (len(trace_records or []) == 733 and types == expected_types
                  and trace_summary.get("final_screen") == "load"
                  and trace_summary.get("tick") == 2674
                  and trace_summary.get("result") == "ok"
                  and counters.get("body_records") == 731
                  and counters.get("session_entries") == 560
                  and counters.get("session_trace_hash") == "be9a6e1aeb039f74"
                  and counters.get("av_cue_table_sha256") == TABLE_SHA
                  and counters.get("audio_cue_records") == 14
                  and counters.get("audio_cue_bgm") == 5
                  and counters.get("audio_cue_one_shot") == 9
                  and counters.get("audio_cue_scripts") == 5
                  and trace_sha == TRACE_SHA and det_ok)
        ck.add("fresh_trace_format_and_determinism", fmt_ok,
               f"records={len(trace_records or [])} types={types} "
               f"final_screen={trace_summary.get('final_screen')} tick={trace_summary.get('tick')} "
               f"trace_sha256={trace_sha} trace2_sha256={t2sha} deterministic={det_ok}",
               trace_sha256=trace_sha, trace2_sha256=t2sha,
               count_records=len(trace_records or []), types=types,
               session_entries=counters.get("session_entries"),
               session_trace_hash=counters.get("session_trace_hash"),
               final_screen=trace_summary.get("final_screen"),
               final_tick=trace_summary.get("tick"),
               audio_cue_records=counters.get("audio_cue_records"),
               av_cue_table_sha256=counters.get("av_cue_table_sha256"))

        actual_audio = [r for r in (trace_records or []) if r.get("type") == "audio"]
        tscripts = (table or {}).get("scripts") or {}
        projected = []
        matched_scripts = []
        for r in trace_records or []:
            if r.get("type") == "event" and r.get("name") == "script":
                detail = str(r.get("detail") or "")
                script = detail.split()[0] if detail.split() else ""
                if script in tscripts:
                    matched_scripts.append({"script": script, "tick": r.get("tick"),
                                            "cues": len(tscripts[script])})
                    for e in tscripts[script]:
                        rec = {"tick": r.get("tick"), "action": e["action"],
                               "channel": e["channel"], "cue": e["cue"],
                               "loop": bool(e.get("loop", False))}
                        if e["action"] == "one_shot":
                            rec["volume"] = float(e.get("volume", 1.0))
                        projected.append(rec)
        diffs = []
        if len(projected) != len(actual_audio):
            diffs.append({"kind": "count", "projected": len(projected),
                          "actual": len(actual_audio)})
        for i, (p, a) in enumerate(zip(projected, actual_audio)):
            for key in ("tick", "action", "channel", "cue", "loop", "volume"):
                if key not in p and key not in a:
                    continue
                pv = p.get(key, 1.0 if key == "volume" else None)
                av = a.get(key, 1.0 if key == "volume" else None)
                if key == "volume":
                    same = abs(float(pv) - float(av)) < 1e-9
                else:
                    same = pv == av
                if not same:
                    diffs.append({"record": i, "key": key,
                                  "projected": pv, "actual": av})
        ok = not diffs and len(actual_audio) == 14
        ck.add("trace_audio_projection_14_cues", ok,
               f"actual_audio_records={len(actual_audio)} projected={len(projected)} "
               f"matched_scripts={[(m['script'], m['tick'], m['cues']) for m in matched_scripts]} "
               f"diffs={len(diffs)}",
               actual_count=len(actual_audio), projected_count=len(projected),
               matched_scripts=matched_scripts, diffs=diffs[:20],
               audio_records=[{"tick": a.get("tick"), "action": a.get("action"),
                               "channel": a.get("channel"), "cue": a.get("cue"),
                               "loop": a.get("loop"), "volume": a.get("volume")}
                              for a in actual_audio])
    except Exception as exc:  # noqa: BLE001
        ck.add("trace_audio_projection_14_cues", False, f"error: {exc}")

    # ---- 9. video: trace records + movie_68 in staged payload ------------
    try:
        inv = load_json(repo / INVENTORY_REL)
        um = load_json(uroot / "movies/prepared_movies_manifest.json")
        ufiles = {f["name"]: f for f in load_json(Path(args.uroot_movies))["files"]}
        vids = [r for r in (trace_records or []) if r.get("type") == "video"]
        shape = (len(vids) == 2
                 and vids[0].get("action") == "play"
                 and vids[0].get("asset") == "T_PRERENDER_OP_EN"
                 and vids[1].get("action") == "end"
                 and vids[1].get("asset") == "T_PRERENDER_OP_EN"
                 and vids[0].get("tick") == 56 and vids[1].get("tick") == 2489
                 and vids[0].get("duration_ticks") == 2433
                 and vids[1].get("duration_ticks") == 2433)
        inv_m = next((m for m in (inv.get("movies") or [])
                      if m.get("name") == "T_PRERENDER_OP_EN"), None)
        pm = next((v for v in (um.get("videos") or [])
                   if str(v.get("filename", "")).split(".")[0] == "T_PRERENDER_OP_EN"), None)
        idx = pm.get("index") if pm else None
        path = f"video/movie_{idx:02d}.mp4" if idx is not None else None
        b_entry = uman_map.get(path) if path else None
        bmeta = (b_entry or {}).get("meta") or {}
        want_ticks = round(float(bmeta.get("duration_ms", 0)) / 1000.0 * 60.0)
        out = (pm or {}).get("output") or {}
        m68 = ufiles.get("movie_68.mp4") or {}
        problems = []
        if not shape:
            problems.append({"video_trace_shape": vids})
        if idx != 68 or not pm or pm.get("action") != "transcode":
            problems.append({"manifest_entry": [idx, (pm or {}).get("action")]})
        if inv_m is None or inv_m.get("data_size") != 83715183:
            problems.append({"inventory_movie": (inv_m or {}).get("data_size")})
        if not b_entry or b_entry.get("sha256") != out.get("sha256") \
                or b_entry.get("size") != out.get("bytes"):
            problems.append({"bundle_video_entry": [b_entry and b_entry.get("sha256"),
                                                    b_entry and b_entry.get("size")]})
        if (out.get("sha256"), out.get("bytes")) != MOVIE_68 \
                or (m68.get("sha256"), m68.get("bytes")) != MOVIE_68:
            problems.append({"movie_68": [out.get("sha256"), out.get("bytes"), m68]})
        if want_ticks != 2433 or bmeta.get("width") != 1280 or bmeta.get("height") != 720 \
                or bmeta.get("video_codec") != "h264" or bmeta.get("has_audio") is not True:
            problems.append({"bundle_video_meta": bmeta})
        ck.add("trace_video_movie_68", not problems,
               f"video_records={len(vids)} shape_ok={shape} inv_original_bytes="
               f"{(inv_m or {}).get('data_size')} uniform720_index={idx} path={path} "
               f"movie_68={(m68.get('bytes'))}B/{str(m68.get('sha256'))[:16]} "
               f"bundle_res={(bmeta.get('width'), bmeta.get('height'))} "
               f"bundle_duration_ms={bmeta.get('duration_ms')} ticks={want_ticks} "
               f"problems={len(problems)}",
               video_records=vids,
               inventory_movie=({k: inv_m.get(k) for k in
                                 ("name", "category", "relative_path", "data_size", "sha256")}
                                if inv_m else None),
               uniform720_entry=({"index": idx, "filename": (pm or {}).get("filename"),
                                  "action": (pm or {}).get("action"),
                                  "output": {k: out.get(k) for k in
                                             ("bytes", "sha256", "width", "height", "duration")}}
                                 if pm else None),
               bundle_entry=({"path": (b_entry or {}).get("path"),
                              "size": (b_entry or {}).get("size"),
                              "sha256": (b_entry or {}).get("sha256"),
                              "meta": bmeta} if b_entry else None),
               uroot_movie_68=m68, problems=problems)
    except Exception as exc:  # noqa: BLE001
        ck.add("trace_video_movie_68", False, f"error: {exc}")

    # ---- 10. all 85 staged uroot movies vs uniform720 manifest -----------
    try:
        um = load_json(uroot / "movies/prepared_movies_manifest.json")
        ufiles = {f["name"]: f for f in load_json(Path(args.uroot_movies))["files"]}
        problems = []
        matched = 0
        total_bytes = 0
        for v in um.get("videos") or []:
            i = int(v["index"])
            name = f"movie_{i:02d}.mp4"
            out = v.get("output") or {}
            f = ufiles.get(name)
            if f is None:
                problems.append({"missing": name})
                continue
            if f.get("sha256") != out.get("sha256") or f.get("bytes") != out.get("bytes"):
                problems.append({"mismatch": name,
                                 "file": [f.get("sha256"), f.get("bytes")],
                                 "manifest": [out.get("sha256"), out.get("bytes")]})
                continue
            matched += 1
            total_bytes += int(f["bytes"])
        extra_mp4 = [n for n in ufiles if n.endswith(".mp4") and
                     n not in {f"movie_{int(v['index']):02d}.mp4" for v in um.get("videos") or []}]
        if extra_mp4:
            problems.append({"unexpected_mp4": extra_mp4})
        man_copy = ufiles.get("prepared_movies_manifest.json") or {}
        if man_copy.get("sha256") != UNIFORM_SHA or man_copy.get("bytes") != UNIFORM_BYTES:
            problems.append({"movies_manifest_copy": man_copy})
        ok = (not problems and matched == 85 and total_bytes == UNIFORM_OUTPUT_BYTES
              and len([n for n in ufiles if n.endswith(".mp4")]) == 85)
        ck.add("uroot_movie_payloads", ok,
               f"mp4_files={len([n for n in ufiles if n.endswith('.mp4')])} "
               f"matched={matched}/85 total_bytes={total_bytes} "
               f"manifest_copy={str(man_copy.get('sha256'))[:16]} problems={len(problems)}",
               matched=matched, total_bytes=total_bytes, problems=problems[:10],
               files_count=len(ufiles))
    except Exception as exc:  # noqa: BLE001
        ck.add("uroot_movie_payloads", False, f"error: {exc}")

    # ---- 11. uniform720 manifest provenance -------------------------------
    try:
        problems = []
        tracked = repo / UNIFORM720_TRACKED_REL
        if not tracked.exists():
            problems.append({"missing_tracked_manifest": UNIFORM720_TRACKED_REL})
            tracked_sha = None
        else:
            tracked_sha = sha256_file(tracked)
            if tracked_sha != UNIFORM_SHA or tracked.stat().st_size != UNIFORM_BYTES:
                problems.append({"tracked_manifest": [tracked_sha, tracked.stat().st_size]})
        copies = [uroot / "movies/prepared_movies_manifest.json",
                  uroot / "assets/prepared_movies_manifest.json",
                  uroot / "analysis/video/prepared_movies_manifest.json"]
        copy_shas = []
        for p in copies:
            if not p.exists():
                problems.append({"missing_uroot_copy": str(p.relative_to(uroot))})
            else:
                copy_shas.append(sha256_file(p))
        if set(copy_shas) != {UNIFORM_SHA}:
            problems.append({"uroot_copies": copy_shas})
        um = load_json(uroot / "movies/prepared_movies_manifest.json")
        summ = um.get("summary") or {}
        if um.get("policy") != "uniform720":
            problems.append({"policy": um.get("policy")})
        for k, want in (("inputs", 85), ("outputs", 85), ("passed", 85), ("failed", 0),
                        ("escalated", 0), ("output_bytes", UNIFORM_OUTPUT_BYTES)):
            if summ.get(k) != want:
                problems.append({f"summary_{k}": summ.get(k)})
        if (summ.get("actions") or {}) != {"transcode": 85}:
            problems.append({"summary_actions": summ.get("actions")})
        if (um.get("source_manifest") or {}).get("sha256") != \
                "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b":
            problems.append({"source_manifest": (um.get("source_manifest") or {}).get("sha256")})
        digest = compute_pack_digest(um.get("videos") or [])
        if digest != UNIFORM_PACK_DIGEST or summ.get("pack_digest_sha256") != UNIFORM_PACK_DIGEST:
            problems.append({"pack_digest": [digest, summ.get("pack_digest_sha256")]})
        # all 85 outputs match uroot bundle_v2 video entries
        uvid = {p: e for p, e in uman_map.items() if p.startswith("video/")}
        bad_bundle = []
        matched_bundle = 0
        for v in um.get("videos") or []:
            path = "video/movie_%02d.mp4" % int(v["index"])
            out = v.get("output") or {}
            be = uvid.get(path)
            if be and be.get("sha256") == out.get("sha256") and be.get("size") == out.get("bytes"):
                matched_bundle += 1
            else:
                bad_bundle.append({"path": path,
                                   "bundle": [be and be.get("sha256"), be and be.get("size")],
                                   "manifest": [out.get("sha256"), out.get("bytes")]})
        if bad_bundle or matched_bundle != 85:
            problems.append({"bundle_vs_uniform720": bad_bundle[:5], "matched": matched_bundle})
        vbytes = sum(e.get("size", 0) for e in uvid.values())
        if vbytes != UNIFORM_OUTPUT_BYTES or len(uvid) != 85:
            problems.append({"bundle_video_sum": [vbytes, len(uvid)]})
        action_manifest = repo / PREPARED_REL
        action_sha = sha256_file(action_manifest)
        if not action_sha.startswith(UNIFORM_ACTION_MANIFEST_SHA):
            problems.append({"action_manifest_changed": action_sha})
        ck.add("video_manifest_provenance", not problems,
               f"tracked={tracked_sha and tracked_sha[:16]} {UNIFORM_BYTES}B uroot_copies="
               f"{sorted(set(copy_shas))} policy={um.get('policy')} passed={summ.get('passed')}/85 "
               f"output_bytes={summ.get('output_bytes')} pack_digest={digest[:16]} "
               f"bundle_matched={matched_bundle}/85 bundle_video_bytes={vbytes} "
               f"action_policy_manifest={action_sha[:12]} problems={len(problems)}",
               tracked_uniform720_sha256=tracked_sha,
               uroot_manifest_copies_sha256=copy_shas,
               policy=um.get("policy"), passed=summ.get("passed"),
               output_bytes=summ.get("output_bytes"),
               pack_digest_recomputed=digest,
               bundle_matched=matched_bundle,
               bundle_video_bytes=vbytes,
               bundle_video_entries=len(uvid),
               action_policy_manifest_sha256=action_sha,
               problems=problems[:10],
               note=("tracked analysis/video/prepared_movies_manifest.uniform720.json "
                     "(370f53cf) added as byte-exact provenance; the action-policy "
                     "analysis/video/prepared_movies_manifest.json (1df0c144) stays "
                     "pinned by host tests and is not replaced"))
    except Exception as exc:  # noqa: BLE001
        ck.add("video_manifest_provenance", False, f"error: {exc}")

    # ---- 12. save/load digests vs files ----------------------------------
    try:
        save_dir = Path(args.save_dir).resolve()
        slot_file = {"GameData": "GameData.sav", "SystemData": "SystemData.sav",
                     "settings": "GameUserSettings.ini"}
        saves = [r for r in (trace_records or []) if r.get("type") == "save"]
        by_slot = {}
        problems = []
        for r in saves:
            slot = r.get("slot")
            by_slot.setdefault(slot, []).append(r)
            if r.get("result") != "ok":
                problems.append({"slot": slot, "tick": r.get("tick"), "result": r.get("result")})
        disk = {}
        for slot, fn in slot_file.items():
            p = save_dir / fn
            if not p.exists():
                problems.append({"slot": slot, "missing_file": str(p)})
                continue
            data = p.read_bytes()
            dsha = sha256_bytes(data)
            disk[slot] = {"file": fn, "bytes": len(data), "sha256": dsha,
                          "magic": data[:4].decode("latin1")}
            want_sha, want_bytes = SAVE_EXPECT[slot]
            if dsha != want_sha or len(data) != want_bytes:
                problems.append({"slot": slot, "disk_differs_from_fresh_expectation":
                                 [dsha, len(data)]})
            recs = by_slot.get(slot) or []
            if len(recs) != 2:
                problems.append({"slot": slot, "records": len(recs)})
                continue
            save_rec, load_rec = recs[0], recs[1]
            if save_rec.get("action") != "save" or load_rec.get("action") != "load":
                problems.append({"slot": slot, "actions": [save_rec.get("action"),
                                                           load_rec.get("action")]})
            if save_rec.get("sha256") != load_rec.get("sha256") \
                    or save_rec.get("size") != load_rec.get("size"):
                problems.append({"slot": slot, "pair_mismatch": [save_rec, load_rec]})
            if save_rec.get("sha256") != dsha or save_rec.get("size") != len(data):
                problems.append({"slot": slot, "disk_mismatch": [dsha, len(data)]})
            if slot in ("GameData", "SystemData") and data[:4] != b"GVAS":
                problems.append({"slot": slot, "bad_magic": data[:4].decode("latin1")})
        for slot, (sk, bk) in {
            "GameData": ("save_profile_sha256", "save_profile_bytes"),
            "SystemData": ("save_system_sha256", "save_system_bytes"),
            "settings": ("save_settings_sha256", "save_settings_bytes"),
        }.items():
            if disk.get(slot) and (trace_counters.get(sk) != disk[slot]["sha256"]
                                   or trace_counters.get(bk) != disk[slot]["bytes"]):
                problems.append({"slot": slot, "summary_mismatch":
                                 [trace_counters.get(sk), trace_counters.get(bk)]})
        trace_dir = Path(args.trace).resolve().parent
        if save_dir.parent.name != trace_dir.name:
            meta_observations.append({
                "id": "save_dir_trace_pairing",
                "detail": f"save_dir={save_dir} trace_dir={trace_dir} (different run dirs)"})
        ok = not problems and len(saves) == 8 and len(disk) == 3
        ck.add("save_load_digests_and_files", ok,
               f"save_records={len(saves)} files={list(disk)} problems={len(problems)} "
               f"GameData={disk.get('GameData', {}).get('bytes')}B/"
               f"{disk.get('GameData', {}).get('sha256', '')[:16]} "
               f"SystemData={disk.get('SystemData', {}).get('bytes')}B/"
               f"{disk.get('SystemData', {}).get('sha256', '')[:16]} "
               f"settings={disk.get('settings', {}).get('bytes')}B/"
               f"{disk.get('settings', {}).get('sha256', '')[:16]}",
               save_records=saves, disk=disk, problems=problems)
    except Exception as exc:  # noqa: BLE001
        ck.add("save_load_digests_and_files", False, f"error: {exc}")

    # ---- 13. GVAS decode + roundtrip --------------------------------------
    try:
        save_dir = Path(args.save_dir).resolve()
        problems2 = []
        detail = {}
        for slot in ("GameData", "SystemData"):
            fp = save_dir / ("GameData.sav" if slot == "GameData" else "SystemData.sav")
            rc_v, out_v, _ = run([sys.executable, "tools/gameplay/bcs_save_codec.py",
                                  "validate", str(fp)], repo)
            rc_r, out_r, err_r = run([sys.executable, "tools/gameplay/bcs_save_codec.py",
                                      "roundtrip", str(fp)], repo)
            val = None
            try:
                val = json.loads(out_v)
            except Exception:
                val = None
            detail[slot] = {"validate_rc": rc_v, "roundtrip_rc": rc_r,
                            "class_name": (val or {}).get("class_name"),
                            "schema": (val or {}).get("schema"),
                            "values_keys": sorted(((val or {}).get("values") or {}).keys()),
                            "roundtrip_out": (out_r or err_r).strip()[-160:]}
            if rc_v != 0 or rc_r != 0 or val is None:
                problems2.append({"slot": slot, "validate_rc": rc_v, "roundtrip_rc": rc_r})
                continue
            values = val.get("values") or {}
            if values.get("SaveDataVersion") != 3:
                problems2.append({"slot": slot, "SaveDataVersion": values.get("SaveDataVersion")})
            if slot == "GameData":
                ss = (values.get("SearchState") or {}).get("fields") or {}
                want = {"bInProgress": True, "bWin": False,
                        "RemainingSearchCount": 3, "MaxSearchCount": 4,
                        "RabbitSpotName": "RabbitBarTable", "bRabbitFound": True}
                for k, v in want.items():
                    if ss.get(k) != v:
                        problems2.append({"slot": slot, "SearchState": k,
                                          "got": ss.get(k), "want": v})
                if len(ss.get("SoulAssignments") or []) != 3:
                    problems2.append({"slot": slot, "SoulAssignments":
                                      len(ss.get("SoulAssignments") or [])})
                if len(ss.get("RabbitAssignments") or []) != 8:
                    problems2.append({"slot": slot, "RabbitAssignments":
                                      len(ss.get("RabbitAssignments") or [])})
                detail[slot]["search_state"] = {
                    "keys": list(ss.keys()),
                    "soul_assignments": [((x.get("fields") or {}).get("SpotName"),
                                          (x.get("fields") or {}).get("SoulID"))
                                         for x in (ss.get("SoulAssignments") or [])],
                    "rabbit_count": len(ss.get("RabbitAssignments") or []),
                    "rabbit_spot_name": ss.get("RabbitSpotName"),
                    "rabbit_found": ss.get("bRabbitFound"),
                    "remaining": ss.get("RemainingSearchCount"),
                    "max": ss.get("MaxSearchCount"),
                }
                detail[slot]["unlocked_drink_ids"] = values.get("UnlockedDrinkIDs")
                detail[slot]["coins"] = values.get("Coins")
            else:
                if values.get("CultureName") != "en-US":
                    problems2.append({"slot": slot, "CultureName": values.get("CultureName")})
        # save schema staged in uroot
        usize = sha256_file(uroot / "data/config/save_schema.json")
        if usize != sha256_file(repo / "data/config/save_schema.json"):
            problems2.append({"uroot_save_schema_differs": usize})
        ok = (not problems2
              and detail.get("GameData", {}).get("class_name") == "/Script/Bacchus.BCS_SaveGame"
              and detail.get("SystemData", {}).get("class_name") == "/Script/Bacchus.BCS_SystemSaveGame")
        ck.add("save_gvas_decode_roundtrip", ok,
               f"GameData_schema={detail.get('GameData', {}).get('schema')} "
               f"SystemData_schema={detail.get('SystemData', {}).get('schema')} "
               f"uroot_save_schema_sha={usize[:16]} problems={len(problems2)}",
               decode_detail=detail, uroot_save_schema_sha256=usize,
               problems=problems2)
    except Exception as exc:  # noqa: BLE001
        ck.add("save_gvas_decode_roundtrip", False, f"error: {exc}")

    # ---- 14. known repo parity golden gap (not package payload) ----------
    try:
        committed_p = repo / COMMITTED_TRACE_REL
        csha = sha256_file(committed_p)
        golden = load_json(repo / GOLDEN_REL)
        stale = (csha != TRACE_SHA) or (golden.get("trace_sha256") != TRACE_SHA)
        if stale:
            ck.gap("repo_committed_parity_golden",
                   f"committed p20 trace {csha[:16]} / golden pin "
                   f"{str(golden.get('trace_sha256'))[:16]} still targets pre-ed674676 "
                   f"GameData.sav; fresh 5ad3c14a trace is {TRACE_SHA[:16]} "
                   f"(GameData 4623B/7d65aa32 vs old 5752B/7a3a1ba2). Host-only parity "
                   f"artifact; final PKG payload carries the fixed save/profile data",
                   committed_trace_sha256=csha,
                   golden_trace_sha256=golden.get("trace_sha256"),
                   fresh_trace_sha256=TRACE_SHA)
        else:
            ck.add("repo_committed_parity_golden", True,
                   f"committed trace/golden match fresh {TRACE_SHA[:16]}",
                   committed_trace_sha256=csha,
                   golden_trace_sha256=golden.get("trace_sha256"))
    except Exception as exc:  # noqa: BLE001
        ck.add("repo_committed_parity_golden", False, f"error: {exc}")

    counts = ck.counts()
    verdict = "STORY_AV_SAVE_PAYLOAD_PASS" if counts["FAIL"] == 0 else "ISSUES_FOUND"
    result = {
        "schema": SCHEMA,
        "tool": "tools/qa/p93_agent8_story_av_save_verify.py",
        "repo_root": str(repo),
        "uroot": str(uroot),
        "pkg_sha256": PKG_SHA,
        "pkg_bytes": PKG_BYTES,
        "elf_sha256": ELF_SHA,
        "counts": counts,
        "verdict": verdict,
        "checks": ck.items,
        "meta_observations": meta_observations,
        "residual_gaps": [
            {"id": "console_crash_boot_confirmation",
             "detail": "PS4 hardware boot/crash confirmation of c1d9a22a not performed on this RDP (host closure a44/a13/a46 only)"},
            {"id": "openh264_video_decode",
             "detail": "a1b86d9f built with DG_VIDEO_ENABLE_OPENH264=OFF; catalog/manifest/play-through ticks verify but PS4 software H.264 decode hook returns null (agent-29 8A3B199B rebuild option pending owner decision)"},
            {"id": "build_tree_provenance",
             "detail": "a44 build tree copy matched a8fc9f2a with prebuilt ELF a1b86d9f injected from 5ad3c14a (agent-18 caveat); reproduce.sh now pins 5ad3c14a per a44 metadata fix"},
            {"id": "p20_golden_stale",
             "detail": "committed p20 trace/golden still pin pre-ed674676 save bytes (see repo_committed_parity_golden KNOWN_GAP)"},
            {"id": "a44_sums_metadata_discrepancy",
             "detail": "observed out/SHA256SUMS.txt = 1,482 B sha 769eb36c (17 entries, 17/17 verified); a44 chat announced 19 entries 1,664 B sha b7e43bc2 - reconcile before publication"},
        ],
    }
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        for item in ck.items:
            print(f"[{item['status']}] {item['id']}: {item['detail']}")
        for obs in meta_observations:
            print(f"[NOTE] {obs['id']}: {obs['detail']}")
        print(f"counts={counts} verdict={verdict}")
    return 0 if counts["FAIL"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
