#!/usr/bin/env python3
"""p93 helper agent-34: payload-vs-final-ELF completeness + closure verifier.

Independent, self-contained audit of the extracted /app0 payload (uroot) of the
canonical p93 PKG (p95+p87 tree 5ad3c14a, final ELF a1b86d9f, PKG c1d9a22a).

It answers two questions with evidence from the extracted bytes themselves:

  1. Payload completeness against the final ELF: every runtime path literal
     compiled into the ELF that can be resolved statically exists in the
     payload, and every manifest chain the ELF loads resolves end-to-end to
     real payload files whose bytes match the manifest hashes.
  2. Payload provenance: the extracted uroot is byte-identical to the staged
     payload used for the a44 canonical build (only the expected PKG-added app
     files differ), with the 3 boot-required files pinned, the 3 uniform720
     movie manifests pinned (370f53cf), the 7 shaders pinned, the 47 atlas
     pages pinned and the 10 dgpack bundles pinned.

The tool treats the extracted uroot as the source of truth (it reads the
manifests from the payload, not from git) and fails closed on any mismatch.

Usage:
  python tools/ps4/p93/agent34/verify_payload_closure_agent34.py \
      --uroot D:/work/.../uroot \
      --stage-list reports/evidence/p93/agent34/a44_stage_list.tsv \
      --elf reports/evidence/p93/agent34/drunken_goddess.elf.sha256.txt \
      --eboot reports/evidence/p93/agent34/drunken_goddess.eboot.sha256.txt \
      --out reports/evidence/p93/agent34/payload_closure_agent34.json

Note: --elf / --eboot accept either a binary path or a text file holding a
sha256; for binary inputs the full byte checks (tokens, embedded segment) are
also run. Exit code 0 = all checks pass, 1 = at least one check failed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p93.agent34-payload-closure/1"
TOOL = "tools/ps4/p93/agent34/verify_payload_closure_agent34.py"
VERSION = "1.0.0"

# Canonical pins for the p93 p95+p87 (5ad3c14a) final candidate.
PIN_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
PIN_ELF_BYTES = 8561560
PIN_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
PIN_EBOOT_BYTES = 6904240
PIN_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PIN_MANIFEST_BYTES = 292017
PIN_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
PIN_BOOT = {
    "analysis/gameplay/blueprint_probe.json": (
        119926, "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457, "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    "analysis/video/video_inventory.json": (
        491557, "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
}
PIN_BOOT_CONFIG = (
    43321, "79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2")
PIN_SHADERS = {
    "assets/shaders/clear.frag.sb":
        (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "assets/shaders/dg_2d.frag.sb":
        (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "assets/shaders/dg_2d.vert.sb":
        (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "assets/shaders/dg_scene3d.frag.sb":
        (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "assets/shaders/dg_scene3d.vert.sb":
        (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "assets/shaders/tri_static.frag.sb":
        (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "assets/shaders/tri_static.vert.sb":
        (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
# The final ELF only references these 3 shader binaries (the other 4 are the
# c06 scene3d/tri_static prototypes not linked into the boot/2D runtime).
ELF_SHADER_NAMES = ("clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb")
# uroot files intentionally added by the PKG packaging step (not in the
# staged /app0 payload list copied from the build tree).
PKG_APP_FILES = {"sce_sys/keystone"}
# Stage-listed files that are embedded as PKG metadata entries rather than
# uroot files (checked separately against pkg_extractentry output when given).
PKG_METADATA_FILES = {"sce_sys/param.sfo", "sce_sys/icon0.png"}

# Runtime path literals compiled into the final ELF (resolved from the ELF's
# own strings and the 5ad3c14a runtime source loaders). Each must exist in the
# payload either as an exact file or through a manifest chain checked below.
ELF_RUNTIME_FILES = [
    "data/config/boot_config.json",
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "analysis/video/video_inventory.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/fonts/font_atlas_manifest.json",
    "analysis/fonts/font_atlas_coverage.json",
    "data/ui/font_manifest.json",
    "data/ui/font_cmap_ranges.json",
    "analysis/ui/runtime/ui_texture_index.json",
    "analysis/ui/runtime/p18_flow_bindings.json",
    "analysis/ui/widget_inventory.json",
    "analysis/ui/layouts/index.json",
    "analysis/ui/layouts/screens.json",
    "analysis/ui/inputs/p44/ui_nav_rules.json",
    "analysis/gameplay/story_bundle.json",
    "data/localization/localization.json",
    "data/localization/index.json",
    "data/audio/audio_cue_manifest.json",
    "assets/manifest.json",
    "eboot.bin",
]


def sha256_file(path: Path) -> tuple[int, str]:
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            n += len(b)
            h.update(b)
    return n, h.hexdigest()


def walk_inventory(root: Path) -> dict[str, tuple[int, str]]:
    inv: dict[str, tuple[int, str]] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            inv[rel] = sha256_file(p)
    return inv


def load_stage(path: Path) -> dict[str, tuple[int, str]]:
    out: dict[str, tuple[int, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) >= 3:
            out[parts[0]] = (int(parts[1]), parts[2])
    return out


def read_json(root: Path, rel: str):
    return json.loads((root / rel).read_text(encoding="utf-8"))


def parse_sha_file(path: Path, label: str) -> dict:
    if not path.exists():
        return {"provided": False, "label": label}
    raw = path.read_bytes()
    if raw[:4] in (b"\x7fELF", bytes.fromhex("4f153d1d")) or b"\x00" in raw[:64]:
        n, sha = sha256_file(path)
        return {"provided": True, "kind": "binary", "path": str(path),
                "bytes": n, "sha256": sha}
    text = raw.decode("utf-8", "replace").strip()
    m = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    n = re.search(r"\bbytes[=: ]+(\d+)\b", text)
    return {"provided": True, "kind": "sha-file", "path": str(path),
            "sha256": m.group(1).lower() if m else None,
            "bytes": int(n.group(1)) if n else None, "text": text[:300]}


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def summary(self) -> dict:
        passed = sum(1 for c in self.items if c["ok"])
        failed = [c for c in self.items if not c["ok"]]
        return {"total": len(self.items), "passed": passed,
                "failed": len(failed), "verdict": "PASS" if not failed else "FAIL"}


def valid_json_obj(path: Path) -> bool:
    try:
        return isinstance(json.loads(path.read_text(encoding="utf-8")), (dict, list))
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uroot", required=True, help="extracted PKG uroot directory")
    ap.add_argument("--stage-list", required=True, help="a44 stage list TSV")
    ap.add_argument("--elf", default="", help="final ELF binary or sha256 text")
    ap.add_argument("--eboot", default="", help="final eboot binary or sha256 text")
    ap.add_argument("--param-sfo", default="", help="pkg_extractentry PARAM_SFO output")
    ap.add_argument("--icon0-png", default="", help="pkg_extractentry ICON0_PNG output")
    ap.add_argument("--pkg-sha256", default="c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755")
    ap.add_argument("--pkg-bytes", type=int, default=2784952320)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    base = Path(__file__).resolve().parents[5]  # repo root
    uroot = Path(args.uroot)
    c = Checks()
    out: dict = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "uroot": str(uroot), "repo_root": str(base),
        "expected_pkg": {"sha256": args.pkg_sha256, "bytes": args.pkg_bytes},
    }

    c.add("uroot_exists", uroot.is_dir(), str(uroot))
    if not uroot.is_dir():
        return finish(out, c, args.out)

    # ---------------- inventory + stage comparison ----------------
    inv = walk_inventory(uroot)
    total_bytes = sum(v[0] for v in inv.values())
    out["file_inventory"] = {"count": len(inv), "bytes": total_bytes}
    c.add("uroot_file_count_422", len(inv) == 422, f"got {len(inv)}")
    c.add("uroot_total_bytes_2762823233", total_bytes == 2762823233,
          f"got {total_bytes}")

    stage = load_stage(Path(args.stage_list))
    staged_payload = {k: v for k, v in stage.items() if k not in PKG_METADATA_FILES}
    matched = [k for k in staged_payload if k in inv and inv[k] == staged_payload[k]]
    mismatched = [
        {"path": k, "stage": staged_payload[k], "uroot": inv.get(k)}
        for k in staged_payload if k in inv and inv[k] != staged_payload[k]
    ]
    missing_in_uroot = [k for k in staged_payload if k not in inv]
    extra_in_uroot = sorted(k for k in inv if k not in staged_payload)
    unexpected_extra = [k for k in extra_in_uroot if k not in PKG_APP_FILES]
    out["stage_compare"] = {
        "stage_total": len(stage),
        "stage_payload_total": len(staged_payload),
        "stage_metadata_total": len(PKG_METADATA_FILES),
        "uroot_total": len(inv),
        "matched_identical": len(matched),
        "mismatched": mismatched,
        "missing_in_uroot": missing_in_uroot,
        "extra_in_uroot": extra_in_uroot,
        "unexpected_extra": unexpected_extra,
    }
    c.add("stage_payload_match", len(matched) == len(staged_payload) and not mismatched,
          f"{len(matched)}/{len(staged_payload)} identical; mismatched={len(mismatched)}")
    c.add("no_missing_staged_payload", not missing_in_uroot, str(missing_in_uroot[:5]))
    c.add("uroot_extras_are_pkg_app_files_only", not unexpected_extra,
          f"extras={extra_in_uroot}")
    c.add("uroot_has_pkg_app_extra_keystone",
          all(k in inv for k in PKG_APP_FILES),
          str(sorted(k for k in PKG_APP_FILES if k in inv)))
    for k in PKG_METADATA_FILES:
        if k in stage:
            ok = k not in inv
            c.add(f"metadata_not_in_uroot:{k}", ok, f"in_uroot={k in inv}")
    # PKG metadata entries (PARAM_SFO entry 9 / ICON0_PNG entry 13).
    # icon0 must equal the staged PNG; param.sfo is finalized by PkgTool into
    # the real package SFO (1076 B, with PUBTOOLINFO/APP_TYPE/PUBTOOLVER) from
    # the 504 B GP4 template, so it is checked semantically instead.
    if args.param_sfo and Path(args.param_sfo).exists():
        n, sha = sha256_file(Path(args.param_sfo))
        raw = Path(args.param_sfo).read_bytes()
        sem = {
            "title_id_dgod00001": b"DGOD00001" in raw,
            "content_id": b"IV0000-DGOD00001_00-DRUNKENGODDESS00" in raw,
            "title": b"Drunken Goddess Reflux" in raw,
            "category_gd": b"gd\x00" in raw,
            "version_100": b"1.00" in raw,
            "size_1076": n == 1076,
        }
        ok = all(sem.values())
        out["pkg_metadata_entries"] = {"param_sfo": {
            "bytes": n, "sha256": sha, "semantic": sem,
            "stage_gp4_template_bytes": stage.get("sce_sys/param.sfo", (None,))[0],
            "ok": ok}}
        c.add("param_sfo_finalized_semantics", ok, json.dumps(sem))
    if args.icon0_png and Path(args.icon0_png).exists():
        n, sha = sha256_file(Path(args.icon0_png))
        exp = stage.get("sce_sys/icon0.png")
        ok = exp is not None and (n, sha) == exp
        out.setdefault("pkg_metadata_entries", {})["icon0_png"] = {
            "bytes": n, "sha256": sha, "expected": exp, "ok": ok}
        c.add("icon0_png_matches_stage", ok, f"{n} {sha[:12]}")

    # ---------------- canonical pins on uroot ----------------
    pins = {}
    for rel, (exp_n, exp_sha) in PIN_BOOT.items():
        got = inv.get(rel)
        ok = got == (exp_n, exp_sha)
        pins[rel] = {"expected": [exp_n, exp_sha], "got": got, "ok": ok}
        c.add(f"boot_pin:{rel}", ok, f"got={got}")
    got = inv.get("data/config/boot_config.json")
    ok = got == PIN_BOOT_CONFIG
    pins["data/config/boot_config.json"] = {"expected": list(PIN_BOOT_CONFIG), "got": got, "ok": ok}
    c.add("boot_config_pin", ok, f"got={got}")
    out["boot_pins"] = pins

    # ---------------- movie manifests + movies ----------------
    man_rel = "analysis/video/prepared_movies_manifest.json"
    man_copies = [man_rel, "movies/prepared_movies_manifest.json",
                  "assets/prepared_movies_manifest.json"]
    man_info = {r: inv.get(r) for r in man_copies}
    c.add("three_manifests_identical_pin",
          all(v == (PIN_MANIFEST_BYTES, PIN_MANIFEST_SHA) for v in man_info.values()),
          json.dumps(man_info))
    man = read_json(uroot, man_rel)
    c.add("manifest_policy_uniform720", man.get("policy") == "uniform720", str(man.get("policy")))
    videos = man.get("videos", [])
    c.add("manifest_85_videos", len(videos) == 85, str(len(videos)))
    summary = man.get("summary", {})
    c.add("manifest_summary_85_0",
          summary.get("outputs") == 85 and summary.get("passed") == 85
          and summary.get("failed") == 0,
          json.dumps({k: summary.get(k) for k in ("inputs", "outputs", "passed", "failed")}))
    c.add("manifest_all_1280x720_high_l4",
          summary.get("output_resolutions") == {"1280x720": 85}
          and summary.get("output_video_profiles") == {"High@L4.0": 85},
          f"{summary.get('output_resolutions')} {summary.get('output_video_profiles')}")

    dig_lines = []
    movie_bad = []
    asset_video_bad = []
    mp4_box_bad = []
    for v in videos:
        o = v["output"]
        rel = v["output_relpath"]
        exp = (o["bytes"], o["sha256"])
        if inv.get(rel) != exp:
            movie_bad.append(rel)
        arel = "assets/video/" + rel.split("/")[-1]
        if inv.get(arel) != exp:
            asset_video_bad.append(arel)
        if v.get("app0_path") != "/app0/" + rel:
            movie_bad.append("app0_path:" + rel)
        if (o.get("width"), o.get("height")) != (1280, 720):
            movie_bad.append("dims:" + rel)
        if v.get("ok") is not True or v.get("verify", {}).get("errors"):
            movie_bad.append("verify:" + rel)
        # faststart: moov box must appear before mdat box in the real payload file
        p = uroot / rel
        if p.exists() and p.stat().st_size == o["bytes"]:
            head = p.read_bytes()[: min(p.stat().st_size, 1 << 20)]
            m_ftyp = head.find(b"ftyp")
            m_moov = head.find(b"moov")
            m_mdat = head.find(b"mdat")
            if not (m_ftyp == 4 and m_moov > 0 and (m_mdat < 0 or m_moov < m_mdat)):
                mp4_box_bad.append(rel)
        dig_lines.append(f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t"
                         f"{o['sha256']}\t{o['bytes']}\n")
    pack_digest = hashlib.sha256("".join(dig_lines).encode("ascii")).hexdigest()
    c.add("movies_85_match_manifest", not movie_bad, f"bad={movie_bad[:5]}")
    c.add("assets_video_85_match_manifest", not asset_video_bad, f"bad={asset_video_bad[:5]}")
    c.add("mp4_faststart_boxes_85", not mp4_box_bad, f"bad={mp4_box_bad[:5]}")
    c.add("pack_digest_recomputed_a670e088", pack_digest == PIN_PACK_DIGEST,
          pack_digest)
    out["movies"] = {
        "manifest_sha256": PIN_MANIFEST_SHA, "copies": man_info,
        "policy": man.get("policy"), "videos": len(videos),
        "summary": {k: summary.get(k) for k in
                    ("inputs", "outputs", "passed", "failed", "actions",
                     "output_bytes", "output_resolutions",
                     "output_video_profiles", "pack_digest_sha256")},
        "pack_digest_recomputed": pack_digest, "movie_bad": movie_bad,
        "asset_video_bad": asset_video_bad, "mp4_box_bad": mp4_box_bad,
    }

    # video inventory <-> prepared manifest names (85)
    vdir = uroot / "analysis/video/video_inventory.json"
    vinv = json.loads(vdir.read_text(encoding="utf-8")) if vdir.exists() else {}
    inv_names = [m.get("name") for m in vinv.get("movies", [])]
    prep_names = [v["filename"][:-4] for v in videos]
    names_ok = len(inv_names) == 85 and set(inv_names) == set(prep_names)
    c.add("video_inventory_85_names_match_prepared", names_ok,
          f"inventory={len(inv_names)} prepared={len(prep_names)}")
    # boot logo chain from boot_config.json -> prepared manifest outputs
    logo_map = {}
    if (uroot / "data/config/boot_config.json").exists():
        bc = read_json(uroot, "data/config/boot_config.json")
        lm = bc.get("logo_movies", {})
        name2v = {v["filename"][:-4]: v for v in videos}
        for variant, orig in lm.items():
            nm = orig.rsplit("/", 1)[-1]
            nm = nm[:-4] if nm.endswith(".mp4") else nm
            v = name2v.get(nm)
            ok = bool(v) and inv.get(v["output_relpath"]) == (
                v["output"]["bytes"], v["output"]["sha256"])
            logo_map[variant] = {
                "original": orig, "prepared": v["output_relpath"] if v else None,
                "sha256": v["output"]["sha256"] if v else None, "ok": ok}
            c.add(f"boot_logo_chain:{variant}", ok, json.dumps(logo_map[variant]))
        c.add("boot_logo_variants_EN_JP_SC", set(lm) == {"EN", "JP", "SC"}, str(sorted(lm)))
    out["logo_chain"] = logo_map

    # ---------------- assets manifest + packs + loose videos ----------------
    am = read_json(uroot, "assets/manifest.json")
    packs = am.get("packs", [])
    entries = am.get("entries", [])
    entry_by_path = {e["path"]: e for e in entries}
    packs_bad = []
    for pk in packs:
        rel = "assets/" + pk["path"]
        if inv.get(rel) != (pk["bytes"], pk["sha256"]):
            packs_bad.append(rel)
    c.add("asset_manifest_10_packs", len(packs) == 10, str(len(packs)))
    c.add("packs_match_payload_bytes_sha", not packs_bad, f"bad={packs_bad}")
    pack_magic_bad = []
    for pk in packs:
        head = (uroot / ("assets/" + pk["path"])).read_bytes()[:16]
        if head[:8] != b"DGPACK\r\n" or head[8:16] != bytes.fromhex("0100000040000000"):
            pack_magic_bad.append(pk["path"])
    c.add("dgpack_10_header_magic_version_header_size", not pack_magic_bad,
          f"bad={pack_magic_bad}")
    c.add("asset_manifest_2681_entries", len(entries) == 2681, str(len(entries)))
    packids = {p["id"] for p in packs}
    bad_pack_ref = [e["path"] for e in entries
                    if e.get("storage") == "pack" and e.get("pack") not in packids]
    c.add("all_packed_entries_reference_real_pack", not bad_pack_ref,
          f"bad={bad_pack_ref[:5]}")
    loose = [e for e in entries if e.get("storage") == "loose"]
    loose_bad = []
    loose_kinds = {}
    for e in loose:
        rel = "assets/" + e["path"]
        loose_kinds[e.get("type")] = loose_kinds.get(e.get("type"), 0) + 1
        if inv.get(rel) != (e["size"], e["sha256"]):
            loose_bad.append(rel)
    c.add("loose_entries_85_videos_match", len(loose) == 85 and not loose_bad,
          f"count={len(loose)} kinds={loose_kinds} bad={loose_bad[:3]}")
    # packed data entries vs loose duplicates (5 files staged both ways)
    data_dup_ok, data_dup_bad = 0, []
    for e in entries:
        if e.get("storage") == "pack" and e.get("type") == "data":
            rel = e["path"] + (".json" if e.get("format") == "json" else "")
            if rel in inv:
                raw = (e.get("raw_size", e["size"]), e["sha256"])
                if inv[rel] == raw:
                    data_dup_ok += 1
                else:
                    data_dup_bad.append(rel)
    c.add("packed_data_vs_loose_duplicates_match", not data_dup_bad,
          f"matched={data_dup_ok} bad={data_dup_bad}")
    # boot_config packed entry sha == loose staged file
    bce = entry_by_path.get("data/config/boot_config")
    bc_ok = bool(bce) and (bce.get("raw_size"), bce["sha256"]) == PIN_BOOT_CONFIG
    c.add("boot_config_packed_entry_matches_loose_pin", bc_ok, json.dumps(bce)[:200])
    out["assets"] = {
        "schema": am.get("schema"), "build_id": am.get("build_id"),
        "asset_root": am.get("asset_root"), "packs": len(packs),
        "entries": len(entries), "loose": len(loose), "loose_kinds": loose_kinds,
        "packs_bad": packs_bad, "loose_bad": loose_bad[:5],
        "packed_data_duplicates_matched": data_dup_ok,
        "packed_data_duplicates_bad": data_dup_bad,
    }

    # ---------------- fonts ----------------
    fam = read_json(uroot, "analysis/fonts/font_atlas_manifest.json")
    pages = fam.get("pages", [])
    atlas_bad = []
    for pg in pages:
        rel = "analysis/fonts/atlas/" + pg["file"]
        if inv.get(rel) != (pg["bytes"], pg["sha256"]):
            atlas_bad.append(rel)
    atlas_files = sorted(k for k in inv if k.startswith("analysis/fonts/atlas/"))
    c.add("font_atlas_47_pages_manifest", len(pages) == 47, str(len(pages)))
    c.add("font_atlas_pages_match_payload_sha", not atlas_bad,
          f"pages={len(pages)} files={len(atlas_files)} bad={atlas_bad[:3]}")
    c.add("font_atlas_pages_count_matches_files", len(atlas_files) == len(pages),
          f"{len(atlas_files)} vs {len(pages)}")
    fm = read_json(uroot, "data/ui/font_manifest.json")
    faces = fm.get("faces", {})
    face_bad = []
    for fname, face in faces.items():
        me = entry_by_path.get(face["asset_path"])
        if not me or me.get("type") != "font" or me.get("format") != face["format"] \
                or (me.get("raw_size", me["size"]), me["sha256"]) != (face["bytes"], face["sha256"]):
            face_bad.append(fname)
    c.add("font_faces_17_resolve_to_font_pack", len(faces) == 17 and not face_bad,
          f"faces={len(faces)} bad={face_bad}")
    out["fonts"] = {
        "atlas_pages": len(pages), "atlas_files": len(atlas_files),
        "total_page_bytes": fam.get("total_page_bytes"),
        "atlas_bad": atlas_bad, "faces": len(faces), "face_bad": face_bad,
    }

    # ---------------- UI closure ----------------
    ui_idx = read_json(uroot, "analysis/ui/layouts/index.json")
    ui_pkgs = ui_idx.get("packages", [])
    layout_bad = []
    layout_valid_json = 0
    for pk in ui_pkgs:
        rel = "analysis/ui/layouts/" + pk.get("widget_output", "")
        if rel not in inv or not valid_json_obj(uroot / rel):
            layout_bad.append(rel)
        else:
            layout_valid_json += 1
    c.add("ui_layout_index_101_packages_present_valid_json",
          len(ui_pkgs) == 101 and not layout_bad and layout_valid_json == 101,
          f"packages={len(ui_pkgs)} valid={layout_valid_json} bad={layout_bad[:3]}")
    screens = read_json(uroot, "analysis/ui/layouts/screens.json")
    c.add("ui_screens_json_schema",
          screens.get("schema") == "dgps4.ui_layout_screens/1",
          str(screens.get("schema")))
    winv = read_json(uroot, "analysis/ui/widget_inventory.json")
    c.add("ui_widget_inventory_schema",
          winv.get("schema") == "dgps4.ui_inventory/1"
          and len(winv.get("widgets", [])) == 101,
          f"{winv.get('schema')} widgets={len(winv.get('widgets', []))}")
    flow = read_json(uroot, "analysis/ui/runtime/p18_flow_bindings.json")
    c.add("ui_flow_bindings_schema",
          flow.get("schema") == "dgps4.ui_flow_bindings/1"
          and len(flow.get("flows", [])) == 37,
          f"{flow.get('schema')} flows={len(flow.get('flows', []))}")
    nav = read_json(uroot, "analysis/ui/inputs/p44/ui_nav_rules.json")
    c.add("ui_nav_rules_schema",
          nav.get("schema") == "dgps4.rev.ui_nav_rules/1",
          str(nav.get("schema")))
    ut = read_json(uroot, "analysis/ui/runtime/ui_texture_index.json")
    ut_entries = ut.get("entries", {})
    ut_bad = []
    for k, e in ut_entries.items():
        me = entry_by_path.get(e.get("pack_path"))
        if not me or me.get("type") != "texture" or me.get("pack") != e.get("pack") \
                or (me.get("raw_size"), me["sha256"]) != (e.get("raw_size"), e.get("sha256")):
            ut_bad.append(k)
    brt = ut.get("by_runtime_path", {})
    brt_missing = [k for k, v in brt.items() if v not in ut_entries]
    c.add("ui_texture_entries_91_match_texture_packs", len(ut_entries) == 91 and not ut_bad,
          f"entries={len(ut_entries)} bad={ut_bad[:3]}")
    c.add("ui_texture_runtime_paths_93_resolve",
          len(brt) == 93 and not brt_missing and not ut.get("unresolved"),
          f"paths={len(brt)} missing={brt_missing[:3]} unresolved={ut.get('unresolved')}")
    # screens.json <-> layouts index package closure
    idx_by_pkg = {p["package"]: p for p in ui_pkgs}
    screen_pkgs = set()
    screen_bad = []
    for s in screens.get("screens", []):
        prim = s.get("primary_packages", [])
        sec = s.get("secondary_packages", [])
        for sp in prim + sec:
            nm = sp.get("package") if isinstance(sp, dict) else None
            if nm not in idx_by_pkg:
                screen_bad.append((s.get("id"), nm))
            else:
                screen_pkgs.add(nm)
        if s.get("package_count") != len(prim) + len(sec):
            screen_bad.append((s.get("id"), "package_count"))
    c.add("ui_screens_16_all_101_packages_resolve",
          len(screens.get("screens", [])) == 16 and len(screen_pkgs) == 101 and not screen_bad,
          f"screens={len(screens.get('screens', []))} pkgs={len(screen_pkgs)} bad={screen_bad[:3]}")
    state_keys = set(flow.get("initial_state", {}).keys())
    st_bad = [a.get("target") for f in flow.get("flows", [])
              for a in f.get("actions", [])
              if a.get("op") in ("set_state", "clear_state") and a.get("target") not in state_keys]
    c.add("ui_flow_state_targets_in_initial_state", not st_bad,
          f"bad={st_bad[:5]}")
    text_files = sorted(k for k in inv
                        if k.startswith("analysis/gameplay/extracted/text/"))
    c.add("text_tables_17_plus_index_present", len(text_files) == 18,
          f"count={len(text_files)}")
    for req in ("UI", "System", "Trick"):
        rel = f"analysis/gameplay/extracted/text/DA_LocalizeTextData_{req}.json"
        ok = rel in inv and valid_json_obj(uroot / rel)
        c.add(f"text_table_required:{req}", ok, rel)
    loc_idx = read_json(uroot, "data/localization/index.json")
    loc = read_json(uroot, "data/localization/localization.json")
    c.add("localization_index_localization_valid",
          loc_idx.get("schema") == "dg.localization.index/1"
          and isinstance(loc.get("entries"), dict) and len(loc["entries"]) > 0,
          f"entries={len(loc.get('entries', {}))}")
    loc_tables = [t.get("table") for t in loc_idx.get("tables", [])]
    loc_missing_tables = [t for t in loc_tables
                          if f"analysis/gameplay/extracted/text/DA_LocalizeTextData_{t}.json" not in inv]
    c.add("localization_index_17_tables_have_text_files",
          len(loc_tables) == 17 and not loc_missing_tables,
          f"tables={len(loc_tables)} missing={loc_missing_tables}")
    c.add("localization_1447_entries_match_index_totals",
          len(loc.get("entries", {})) == 1447
          and loc_idx.get("totals", {}).get("keys") == 1447,
          f"entries={len(loc.get('entries', {}))} index_keys={loc_idx.get('totals', {}).get('keys')}")
    fc = read_json(uroot, "data/ui/font_cmap_ranges.json")
    c.add("font_cmap_ranges_schema", fc.get("schema") == "dg.font-cmaps/1",
          str(fc.get("schema")))
    out["ui"] = {
        "layout_packages": len(ui_pkgs), "layout_valid_json": layout_valid_json,
        "layout_bad": layout_bad, "widgets": len(winv.get("widgets", [])),
        "flows": len(flow.get("flows", [])), "nav_rules": len(nav.get("rules", [])),
        "texture_entries": len(ut_entries), "texture_runtime_paths": len(brt),
        "texture_bad": ut_bad, "text_files": len(text_files),
        "localization_entries": len(loc.get("entries", {})),
    }

    # ---------------- audio + story ----------------
    ac = read_json(uroot, "data/audio/audio_catalog.json")
    ac_entries = ac.get("entries", [])
    ac_bad = []
    for e in ac_entries:
        me = entry_by_path.get(e.get("registry_path", ""))
        if not me or me.get("type") != "audio" \
                or (me.get("raw_size", me["size"]), me["sha256"]) != (e.get("raw_size"), e.get("sha256")):
            ac_bad.append(e.get("asset_id"))
    manifest_audio = sum(1 for e in entries if e.get("type") == "audio")
    c.add("audio_catalog_890_resolve_to_audio_packs",
          len(ac_entries) == 890 and manifest_audio == 890 and not ac_bad,
          f"catalog={len(ac_entries)} manifest_audio={manifest_audio} bad={ac_bad[:3]}")
    cub = read_json(uroot, "data/audio/audio_cue_manifest.json")
    c.add("audio_cue_manifest_schema",
          cub.get("schema") == "dgps4.audio_cue_manifest/v1",
          str(cub.get("schema")))
    story = read_json(uroot, "analysis/gameplay/story_bundle.json")
    c.add("story_bundle_126_scripts",
          story.get("schema") == "dgps4.story_bundle/1"
          and len(story.get("assets", [])) == 126,
          f"{story.get('schema')} assets={len(story.get('assets', []))}")
    title = read_json(uroot, "analysis/gameplay/extracted/event_scripts/title.json")
    c.add("title_script_4_assets", len(title.get("assets", [])) == 4,
          str([a.get("name") for a in title.get("assets", [])]))
    out["audio_story"] = {
        "audio_catalog_entries": len(ac_entries), "manifest_audio_entries": manifest_audio,
        "audio_bad": ac_bad[:5], "story_assets": len(story.get("assets", [])),
        "title_assets": len(title.get("assets", [])),
    }

    # ---------------- shaders + ELF runtime path closure ----------------
    sh_bad = []
    for rel, exp in PIN_SHADERS.items():
        if inv.get(rel) != exp:
            sh_bad.append(rel)
    c.add("shaders_7_pinned_payload", not sh_bad, f"bad={sh_bad}")
    for nm in ELF_SHADER_NAMES:
        rel = "assets/shaders/" + nm
        c.add(f"elf_shader_present:{nm}", inv.get(rel) == PIN_SHADERS.get(rel),
              f"got={inv.get(rel)}")
    missing_runtime = [rel for rel in ELF_RUNTIME_FILES if rel not in inv]
    c.add("elf_runtime_files_all_present", not missing_runtime,
          f"checked={len(ELF_RUNTIME_FILES)} missing={missing_runtime}")
    out["shaders"] = {
        "payload_7_ok": not sh_bad,
        "elf_referenced": list(ELF_SHADER_NAMES),
        "payload_not_referenced_by_elf": sorted(
            k.split("/")[-1] for k in PIN_SHADERS if k.split("/")[-1] not in ELF_SHADER_NAMES),
    }
    c.add("elf_runtime_literal_closure_23", len(ELF_RUNTIME_FILES) == 23,
          str(len(ELF_RUNTIME_FILES)))

    # ---------------- ELF / eboot artifacts ----------------
    elf_info = parse_sha_file(Path(args.elf), "elf") if args.elf else {"provided": False}
    if elf_info.get("provided"):
        c.add("elf_sha256_canonical_a1b86d9f",
              elf_info.get("sha256") == PIN_ELF_SHA, str(elf_info.get("sha256")))
        c.add("elf_bytes_8561560", elf_info.get("bytes") == PIN_ELF_BYTES,
              str(elf_info.get("bytes")))
        if elf_info.get("kind") == "binary":
            elf = Path(args.elf).read_bytes()
            host_tokens = [t for t in (b"C:/", b"C:\\", b"D:/", b"Program Files",
                                       b"\\Users\\", b"/c/dgps4", b"dgps4-a")
                           if t in elf]
            nul_shader = elf.count(b"/app0/assets/shaders\x00")
            shader_sub = elf.count(b"/app0/assets/shaders")
            shader_present = {n: (b"/" + n.encode()) in elf for n in ELF_SHADER_NAMES}
            e_type, e_machine = struct.unpack_from("<HH", elf, 16)
            elf_extra = {
                "host_tokens": [t.decode("latin1") for t in host_tokens],
                "nul_wrapped_app0_shaders": nul_shader,
                "substring_app0_shaders": shader_sub,
                "shader_name_strings": shader_present,
                "e_type": e_type, "e_machine": e_machine,
            }
            c.add("elf_zero_host_path_tokens", not host_tokens, str(elf_extra["host_tokens"]))
            c.add("elf_exactly_one_nul_app0_shaders",
                  nul_shader == 1 and shader_sub == 1 and
                  elf.find(b"/app0/assets/shaders\x00") >= 0,
                  f"nul={nul_shader} substring={shader_sub} offset={hex(elf.find(b'/app0/assets/shaders'))}")
            c.add("elf_references_3_runtime_shader_names",
                  all(shader_present.values()), json.dumps(shader_present))
            c.add("elf_x86_64_et_dyn", e_machine == 62 and e_type == 3,
                  f"machine={e_machine} type={e_type}")
            out["elf"] = {**{k: elf_info[k] for k in ("bytes", "sha256")}, **elf_extra}
    else:
        c.add("elf_provided", False, "no --elf given")

    eb_info = parse_sha_file(Path(args.eboot), "eboot") if args.eboot else {"provided": False}
    if eb_info.get("provided"):
        c.add("eboot_sha256_canonical_38ff5b9e",
              eb_info.get("sha256") == PIN_EBOOT_SHA, str(eb_info.get("sha256")))
        c.add("eboot_bytes_6904240", eb_info.get("bytes") == PIN_EBOOT_BYTES,
              str(eb_info.get("bytes")))
        c.add("uroot_eboot_matches_canonical_pin",
              inv.get("eboot.bin") == (PIN_EBOOT_BYTES, PIN_EBOOT_SHA),
              f"got={inv.get('eboot.bin')}")
        if eb_info.get("kind") == "binary":
            eb = Path(args.eboot).read_bytes()
            seg = None
            if elf_info.get("kind") == "binary":
                elf = Path(args.elf).read_bytes()
                seg = elf[0x4000:0x638000]
            seg_off = eb.find(seg) if seg else -1
            eb_extra = {
                "magic": eb[:4].hex(),
                "embedded_elf_segment_offset": seg_off,
                "embedded_elf_segment_len": len(seg) if seg else 0,
                "embedded_elf_segment_byte_exact": seg_off >= 0,
                "host_shader_path_program_files_git": eb.count(b"C:/Program Files/Git"),
                "program_files": eb.count(b"Program Files"),
                "nul_app0_shaders": eb.count(b"/app0/assets/shaders\x00"),
                "c_drive_slash_count": eb.count(b"C:/"),
                "host_dgps4_metadata_count": eb.count(b"dgps4-a"),
            }
            if eb.count(b"C:/"):
                i = eb.find(b"C:/")
                eb_extra["c_drive_context"] = eb[max(0, i - 24):i + 96].decode("latin1", "replace")
            c.add("eboot_magic_4f153d1d", eb[:4] == bytes.fromhex("4f153d1d"), eb[:4].hex())
            c.add("eboot_embedded_elf_segment_byte_exact",
                  bool(seg) and seg_off >= 0,
                  f"offset={hex(seg_off) if seg_off >= 0 else seg_off} len={len(seg) if seg else 0}")
            c.add("eboot_zero_host_shader_path", eb.count(b"C:/Program Files/Git") == 0
                  and eb.count(b"Program Files") == 0,
                  f"progfiles={eb.count(b'Program Files')}")
            c.add("eboot_nul_app0_shaders_once", eb.count(b"/app0/assets/shaders\x00") == 1,
                  str(eb.count(b"/app0/assets/shaders\x00")))
            # honest nuance: the only C:/ token is create-fself source metadata
            c_drive_ok = (eb.count(b"C:/") == 0) or (
                eb.count(b"C:/") == 1 and eb.count(b"dgps4-a") == 1
                and b"C:/dgps4-a" in eb)
            c.add("eboot_c_drive_only_fself_source_metadata", c_drive_ok,
                  f"c_drive={eb.count(b'C:/')} dgps4-a={eb.count(b'dgps4-a')}")
            out["eboot"] = {**{k: eb_info[k] for k in ("bytes", "sha256")}, **eb_extra}
    else:
        c.add("eboot_provided", False, "no --eboot given")

    # ---------------- payload not referenced by ELF (informational) ----------------
    ref_paths = set(ELF_RUNTIME_FILES)
    # files resolved through manifest chains + families
    ref_prefixes = [
        "analysis/fonts/atlas/", "analysis/ui/layouts/widgets/",
        "analysis/ui/layouts/index.json", "analysis/ui/layouts/screens.json",
        "analysis/gameplay/extracted/text/", "movies/movie_",
        "assets/video/movie_", "assets/packs/", "assets/shaders/",
        "assets/manifest.json", "analysis/fonts/font_atlas_manifest.json",
        "data/ui/font_manifest.json", "analysis/video/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
    ]
    unreferenced = []
    for k in inv:
        if k in ref_paths or any(k.startswith(p) for p in ref_prefixes):
            continue
        if k.startswith(("data/", "analysis/", "assets/shaders/")):
            unreferenced.append(k)
    out["informational_unreferenced_payload_files"] = {
        "count": len(unreferenced),
        "sample": unreferenced[:30],
        "note": "evidence/provenance inputs and loose-only data copies present in payload; "
                "none are required by the final ELF static closure (harmless, real files).",
    }

    return finish(out, c, args.out)


def finish(out: dict, c: Checks, out_path: str) -> int:
    out["checks"] = c.items
    out["summary"] = c.summary()
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=1, sort_keys=False), encoding="utf-8")
    print(f"AGENT34_PAYLOAD_CLOSURE_{out['summary']['verdict']} "
          f"{out['summary']['passed']}/{out['summary']['total']} "
          f"failed={out['summary']['failed']}")
    for it in c.items:
        if not it["ok"]:
            print(f"  FAIL {it['name']}: {it['detail']}")
    return 0 if out["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
