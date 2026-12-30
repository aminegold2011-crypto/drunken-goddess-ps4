#!/usr/bin/env python3
"""Deterministic planner/verifier for the wave-5 PS4 asset bundle v2 rebuild.

The plan is derived from committed repository evidence only:

* validates the committed bundle-uniform720-v1 manifest, lock, budget report,
  sha256 index and SHA256SUMS (schema, semantic, canonical order, dgpack layout
  recalculated for all 10 packs, cross-file consistency);
* validates the live x11 config payloads and x13 font-atlas manifest/fragment;
* simulates the v2 manifest delta (48 x13 additions, 4 x11 config updates,
  4 x02 audio loop metadata patches, 0 removals/exclusions) and projects the
  exact core/data pack layouts plus the anchored and rule-bound ui pack sizes;
* documents budget headroom and the p30/p66 packaging + <2 GiB split contract.

Modes:
  python tools/assets/bundle_v2_plan.py
      Validate inputs and print a summary (exit 1 on any failed check).
  python tools/assets/bundle_v2_plan.py --write
      Regenerate analysis/bundle/bundle_v2_plan.json and
      docs/assets/bundle_v2_plan.md.
  python tools/assets/bundle_v2_plan.py --check
      Recompute and byte-check both committed plan artifacts.
  python tools/assets/bundle_v2_plan.py --json
      Print the plan JSON without writing files.
  python tools/assets/bundle_v2_plan.py --emit-overlay DIR
      Write DIR/analysis/audio/audio_fragment.json (x02 with the four
      authoritative meta.loop=true patches) for build_game_bundle
      --fragment-overlay DIR. No payloads are written.

No compressed page sizes, pack hashes or final PKG part counts are invented:
x13 R8 page payloads are absent from this VM, so their compressed sizes are
handled with the recorded isolated x13 builder output and explicit zlib bounds.
"""
from __future__ import annotations

import argparse
import bisect
import copy
import hashlib
import json
import sys
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

TOOLS_ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_ASSETS_DIR.parents[1]
for _p in (str(TOOLS_ASSETS_DIR), str(REPO_ROOT / "tools" / "ps4")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_manifest as bm  # noqa: E402
import validate_asset_manifest as vam  # noqa: E402

PLAN_SCHEMA = "dg.bundle-v2-plan/1"
PLAN_VERSION = 1
GENERATOR = "tools/assets/bundle_v2_plan.py/1.0"
PLAN_DATE = "2026-12-30"
PLAN_JSON_REL = "analysis/bundle/bundle_v2_plan.json"
PLAN_MD_REL = "docs/assets/bundle_v2_plan.md"

BUILD_ID_V2 = "game-bundle-v2"
GENERATED_UTC_V2 = "2026-01-01T00:00:00Z"
VIDEO_VARIANT = "uniform720"
BUDGET_BYTES = 2684354560            # 2.5 GiB pipeline ceiling
MAX_PACK_BYTES = 2147483648          # 2 GiB schema pack cap
MAX_PACKS = 64
SPLIT_THRESHOLD = 1610612736         # 1.5 GiB build_manifest pack split target
ZLIB_LEVEL = 6
DG_HEADER_SIZE = 64                  # dgpack HEADER_SIZE
DG_INDEX_HEADER_SIZE = 16            # dgpack INDEX_HEADER_SIZE
DG_ENTRY_SIZE = 48                   # dgpack entry record size

# p66 release_split.py (branch origin/agent-31/p66, commit 3cef8721...).
RELEASE_CHUNK_BYTES = 1992294400     # 1900 MiB default chunk
RELEASE_HARD_CAP_BYTES = 2147483648  # strictly < 2 GiB per release part

# x13 documented verified isolated builder output (docs/ui/font_atlas.md,
# 2026-12-29, fixed generated_utc 2026-12-29T00:00:00Z). The page payloads
# themselves are cache-only and not present on this VM; see blockers.
X13_ISOLATED_UI_BYTES = 18806322
X13_ISOLATED_UI_SHA = "65c47ecaadcb9d5af529b52528598e8c7a4e37f511d968d3f2e8ffdbe0a71ac1"
X13_ISOLATED_DATA_BYTES = 1071581
X13_ISOLATED_DATA_SHA = "4870e3ea696c104e0015840346ef8cfdbf6e93b1efcacfd482e48094d5566a0b"
X13_UI_PAGE_SAVING_RATIO = 0.3814

FRAGMENT_REGISTRY = [
    ("x01", "analysis/textures/texture_fragment.json"),
    ("x02", "analysis/audio/audio_fragment.json"),
    ("x03", "analysis/fonts/font_fragment.json"),
    ("x04", "analysis/localization/localization_fragment.json"),
    ("x05", "analysis/gameplay/gameplay_fragment.json"),
    ("x06", "analysis/gameplay/story_fragment.json"),
    ("x07", "analysis/ui/ui_fragment.json"),
    ("x08", "analysis/models/model_fragment.json"),
    ("x09", "analysis/flipbooks/flipbook_fragment.json"),
    ("x10", "analysis/video/video_fragment_uniform720.json"),
    ("x11", "analysis/config/config_fragment.json"),
]

CONFIG_FRAGMENT = "analysis/config/config_fragment.json"
FONT_ATLAS_FRAGMENT = "analysis/fonts/font_atlas_fragment.json"
FONT_ATLAS_MANIFEST = "analysis/fonts/font_atlas_manifest.json"
AUDIO_FRAGMENT = "analysis/audio/audio_fragment.json"
AUDIO_METADATA = "data/gameplay/audio_metadata.json"
CONFIG_DIR = "data/config"

META_FILES = {
    "manifest": "analysis/bundle/manifest.json",
    "lock": "analysis/bundle/bundle_lock.json",
    "budget": "analysis/bundle/budget_report.json",
    "sha256_index": "analysis/bundle/sha256_index.json",
    "sha256sums": "analysis/bundle/SHA256SUMS",
}

AUDIO_LOOP_PATCHES = [
    "audio/se/eve_end09_se_noise",
    "audio/se/footstep_outside",
    "audio/se/t_prerender_painful",
    "audio/se/texttype_soul",
]

EDITOR_UI_WAVS = [
    "UI_Drop_Item_From_ContentBrowser",
    "UI_Gizmo_Handle_Clicked",
    "UI_Object_PickUp",
    "UI_Object_Snaps_To_Another_Actor",
    "UI_Object_Snaps_To_Grid",
    "UI_Scaling_Down",
    "UI_Scaling_Up",
    "UI_Selection_Changes",
]

P53_NON_WIDGET_PACKAGES = [
    "/CommonUI/M_UI_HoldProgress",
    "/CommonUI/M_UI_VirtualPointer",
    "/Game/Bacchus/Art/PostProcess/PP_RunSkill_Inst",
    "/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite",
    "/Game/Bacchus/Art/Prop/Skill/BurnFX/M_BurnPBake",
    "/Game/Bacchus/Art/Prop/Skill/BurnFX/M_UI_BurnFireField",
    "/Game/Bacchus/Art/Prop/Skill/BurnFX/NS_CardBurnFX",
    "/Game/Bacchus/Art/Prop/Skill/Material/M_SkillCard",
    "/Game/Bacchus/Art/Prop/Skill/Material/M_SkillCardBurn",
    "/Game/Bacchus/Art/Shared/BaseMaterial/BaseM_ChromaKeySimple",
    "/Game/Bacchus/Art/Shared/BaseMaterial/BaseM_T2DArrayAnimation",
    "/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey",
    "/Game/Bacchus/Art/UI/Font/MI_FontGlow_Outline",
    "/Game/Bacchus/Art/UI/Font/MI_FontGlow_Outline_BlackBelt",
    "/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill_Video",
    "/Game/Bacchus/EventScript/Battle/CS_Battle_GameOver",
    "/Game/Bacchus/EventScript/Battle/CS_Battle_Pose",
    "/Game/Bacchus/EventScript/Menu/CS_Menu_Exit",
    "/Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll",
    "/Game/Bacchus/EventScript/Title/CS_Title_Continue",
    "/Game/Bacchus/EventScript/Title/CS_Title_Exit",
    "/Game/Bacchus/EventScript/Title/CS_Title_NewGame",
    "/Game/Bacchus/EventScript/Title/CS_Title_Settings",
    "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus",
    "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010",
    "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0020",
    "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0040",
    "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0001",
    "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003",
    "/Game/Bacchus/Gameplay/MainGame/Tips/DA_Tips",
    "/Game/Bacchus/Movie/Event/M_EventScript",
    "/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat",
]


class PlanError(RuntimeError):
    pass


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def _json_bytes(doc: Any) -> bytes:
    return (json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _read_json(rel_path: str) -> tuple[Any, bytes]:
    path = REPO_ROOT / rel_path
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), raw


def _file_info(rel_path: str) -> dict[str, Any]:
    path = REPO_ROOT / rel_path
    raw = path.read_bytes()
    return {"path": rel_path, "bytes": len(raw), "sha256": _sha256_bytes(raw)}


def _align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment


def _zlib_compress(raw: bytes, level: int = ZLIB_LEVEL) -> bytes:
    comp = zlib.compressobj(level, zlib.DEFLATED, 15, 8, zlib.Z_DEFAULT_STRATEGY)
    return comp.compress(raw) + comp.flush()


def _saves_enough(compressed_len: int, raw_len: int) -> bool:
    return compressed_len >= 1 and compressed_len < raw_len and compressed_len * 10 <= raw_len * 9


def _layout_pack(entries: list[tuple[str, int, int]]) -> dict[str, Any]:
    """Reproduce dgpack's deterministic layout.

    entries: (path, stored_size, entry_align), any order. Returns index_size,
    pack_alignment, offsets by path and final pack bytes.
    """
    ordered = sorted(entries, key=lambda item: item[0].encode("ascii"))
    if not ordered:
        index_size = DG_INDEX_HEADER_SIZE
        return {"index_size": index_size, "pack_alignment": 0, "offsets": {}, "bytes": DG_HEADER_SIZE + index_size}
    pack_alignment = max(a for _, _, a in ordered)
    index_size = (
        DG_INDEX_HEADER_SIZE
        + DG_ENTRY_SIZE * len(ordered)
        + sum(len(p) for p, _, _ in ordered)
    )
    cursor = DG_HEADER_SIZE + index_size
    offsets: dict[str, int] = {}
    for path, size, align in ordered:
        offset = _align_up(cursor, pack_alignment)
        if offset % align != 0:
            raise PlanError(f"layout invariant: offset {offset} for {path} not aligned to {align}")
        offsets[path] = offset
        cursor = offset + size
    return {
        "index_size": index_size,
        "pack_alignment": pack_alignment,
        "offsets": offsets,
        "bytes": cursor,
    }


def _parse_sums(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            raise PlanError(f"SHA256SUMS line {line_no}: malformed line {line!r}")
        out.append((parts[0], parts[1]))
    return out


def _canonical_entry_sort_key(entry: dict[str, Any]) -> tuple[Any, ...]:
    return (
        entry["priority"],
        bm.RESIDENCY_RANK[entry["residency"]],
        bm.TYPE_RANK[entry["type"]],
        entry["path"].encode("ascii"),
    )


def _validate_baseline() -> dict[str, Any]:
    """Validate bundle-uniform720-v1 metadata and return parsed documents."""
    failures: list[str] = []
    manifest, manifest_raw = _read_json(META_FILES["manifest"])
    lock, lock_raw = _read_json(META_FILES["lock"])
    budget, _ = _read_json(META_FILES["budget"])
    index, _ = _read_json(META_FILES["sha256_index"])
    sums_raw = (REPO_ROOT / META_FILES["sha256sums"]).read_bytes()
    sums_text = sums_raw.decode("utf-8")
    schema, _ = _read_json("docs/ps4/asset_manifest.schema.json")

    schema_errors = vam.validate_with_builtin(manifest, schema)
    semantic_errors = vam.validate_semantics(manifest, root=None, verify_payloads=False)
    js_errors = vam.validate_with_jsonschema(manifest, schema)
    if js_errors:
        schema_errors.extend(e for e in js_errors if e not in schema_errors)
    failures += [f"schema: {e}" for e in schema_errors]
    failures += [f"semantics: {e}" for e in semantic_errors]

    manifest_path = REPO_ROOT / META_FILES["manifest"]
    lock_path = REPO_ROOT / META_FILES["lock"]
    budget_path = REPO_ROOT / META_FILES["budget"]
    index_path = REPO_ROOT / META_FILES["sha256_index"]
    sums_path = REPO_ROOT / META_FILES["sha256sums"]
    file_meta = {
        "manifest": {"bytes": len(manifest_raw), "sha256": _sha256_bytes(manifest_raw)},
        "lock": {"bytes": len(lock_raw), "sha256": _sha256_bytes(lock_raw)},
        "budget": {"bytes": budget_path.stat().st_size, "sha256": _sha256_file(budget_path)},
        "sha256_index": {"bytes": index_path.stat().st_size, "sha256": _sha256_bytes(index_path.read_bytes())},
        "sha256sums": {"bytes": len(sums_raw), "sha256": _sha256_bytes(sums_raw)},
    }
    if not manifest_raw:
        failures.append("manifest is empty")

    packs = manifest.get("packs", [])
    entries = manifest.get("entries", [])
    pack_by_id = {p["id"]: p for p in packs}
    entry_by_path = {e["path"]: e for e in entries}

    # Canonical ordering of packs and entries.
    if packs != sorted(packs, key=lambda p: (p["priority"], p["id"])):
        failures.append("manifest packs are not in canonical (priority, id) order")
    if entries != sorted(entries, key=_canonical_entry_sort_key):
        failures.append("manifest entries are not in canonical (priority, residency, type, path) order")

    # Recompute the exact dgpack layout of every v1 pack.
    pack_layouts: list[dict[str, Any]] = []
    for pack in packs:
        pid = pack["id"]
        p_entries = [e for e in entries if e.get("storage") == "pack" and e.get("pack") == pid]
        layout = _layout_pack([(e["path"], e["size"], e["align"]) for e in p_entries])
        actual_offsets = {e["path"]: e["offset"] for e in p_entries}
        ok = layout["offsets"] == actual_offsets and layout["bytes"] == pack["bytes"]
        if not ok:
            failures.append(
                f"layout mismatch for pack {pid}: layout_bytes={layout['bytes']} manifest_bytes={pack['bytes']}"
            )
        pack_layouts.append(
            {
                "id": pid,
                "entries": len(p_entries),
                "manifest_bytes": pack["bytes"],
                "recomputed_bytes": layout["bytes"],
                "pack_alignment": layout["pack_alignment"],
                "index_size": layout["index_size"],
                "matches": ok,
            }
        )

    pack_sum = sum(p["bytes"] for p in packs)
    loose_entries = [e for e in entries if e.get("storage") == "loose"]
    loose_bytes = sum(e["size"] for e in loose_entries)
    total_bytes = pack_sum + loose_bytes
    packed_entries = [e for e in entries if e.get("storage") == "pack"]
    computed_totals = {
        "entries_total": len(entries),
        "entries_packed": len(packed_entries),
        "entries_loose": len(loose_entries),
        "packs": len(packs),
        "pack_bytes": pack_sum,
        "loose_bytes": loose_bytes,
        "total_bytes": total_bytes,
        "budget_bytes": BUDGET_BYTES,
        "headroom_bytes": BUDGET_BYTES - total_bytes,
        "budget_compliant": total_bytes <= BUDGET_BYTES,
    }

    # Lock consistency.
    if lock.get("schema") != "dg.game-bundle-lock/1":
        failures.append(f"lock schema unexpected: {lock.get('schema')!r}")
    if lock.get("build_id") != manifest.get("build_id"):
        failures.append("lock build_id != manifest build_id")
    if lock.get("generated_utc") != manifest.get("generated_utc"):
        failures.append("lock generated_utc != manifest generated_utc")
    if lock.get("complete") is not True:
        failures.append("lock complete is not true")
    lock_manifest = lock.get("manifest", {})
    if (
        lock_manifest.get("path") != "manifest.json"
        or lock_manifest.get("bytes") != file_meta["manifest"]["bytes"]
        or lock_manifest.get("sha256") != file_meta["manifest"]["sha256"]
        or lock_manifest.get("entries") != len(entries)
        or lock_manifest.get("packs") != len(packs)
        or lock_manifest.get("loose") != len(loose_entries)
    ):
        failures.append("lock.manifest does not match manifest file/counts")
    for key in ("sha256_index", "sha256sums"):
        rec = lock.get(key, {})
        if rec.get("bytes") != file_meta[key]["bytes"] or rec.get("sha256") != file_meta[key]["sha256"]:
            failures.append(f"lock.{key} does not match actual file bytes/sha")
    if lock.get("totals") != computed_totals:
        failures.append("lock.totals != computed totals")

    lock_packs = {p["id"]: p for p in lock.get("packs", [])}
    if len(lock_packs) != len(packs):
        failures.append("lock pack count != manifest pack count")
    for pack in packs:
        pid = pack["id"]
        lp = lock_packs.get(pid)
        if lp is None:
            failures.append(f"lock missing pack {pid}")
            continue
        for field in ("path", "kind", "bytes", "sha256", "priority"):
            if lp.get(field) != pack.get(field):
                failures.append(f"lock pack {pid} field {field} differs from manifest")
        p_entries = [e for e in packed_entries if e["pack"] == pid]
        n_zlib = sum(1 for e in p_entries if e["codec"] == "zlib")
        n_none = sum(1 for e in p_entries if e["codec"] == "none")
        if lp.get("entries") != len(p_entries):
            failures.append(f"lock pack {pid} entries count mismatch")
        if lp.get("stored_entries") != n_none or lp.get("zlib_entries") != n_zlib:
            failures.append(f"lock pack {pid} stored/zlib counts mismatch")
        if lp.get("stored_entries", 0) + lp.get("zlib_entries", 0) != lp.get("entries", -1):
            failures.append(f"lock pack {pid} stored+zlib != entries")

    lock_loose = lock.get("loose", [])
    if len(lock_loose) != len(loose_entries):
        failures.append("lock loose count != manifest loose count")
    lock_loose_by_path = {e["path"]: e for e in lock_loose}
    for e in loose_entries:
        le = lock_loose_by_path.get(e["path"])
        if le is None or le.get("bytes") != e["size"] or le.get("sha256") != e["sha256"]:
            failures.append(f"lock loose record mismatch for {e['path']}")
    gaps = lock.get("gaps", {})
    if gaps.get("budget_overage_bytes") != 0 or gaps.get("missing_fragments") or gaps.get("missing_payloads") or gaps.get("omitted_empty_fragments"):
        failures.append(f"lock reports gaps: {gaps!r}")

    # Budget report consistency.
    if budget.get("build_id") != manifest.get("build_id") or budget.get("generated_utc") != manifest.get("generated_utc"):
        failures.append("budget report build_id/generated_utc mismatch")
    if budget.get("complete") is not True:
        failures.append("budget report complete is not true")
    expected_budget_totals = dict(computed_totals)
    expected_budget_totals["all_packs_within_2gib"] = True
    expected_budget_totals["max_pack_bytes_observed"] = max(p["bytes"] for p in packs)
    if budget.get("totals") != expected_budget_totals:
        failures.append("budget totals != computed totals")
    if budget.get("budget") != {
        "budget_bytes": BUDGET_BYTES,
        "budget_gib": 2.5,
        "max_pack_bytes": MAX_PACK_BYTES,
    }:
        failures.append("budget policy block differs from expected 2.5 GiB policy")
    bgaps = budget.get("gaps", {})
    if bgaps.get("budget_overage_bytes") != 0 or bgaps.get("missing_fragments") or bgaps.get("missing_payloads") or bgaps.get("omitted_empty_fragments") or bgaps.get("complete") is not True:
        failures.append(f"budget report gaps unexpected: {bgaps!r}")
    if len(budget.get("packs", [])) != len(packs):
        failures.append("budget pack list count mismatch")
    b_pack_by_id = {p["id"]: p for p in budget.get("packs", [])}
    for pack in packs:
        bp = b_pack_by_id.get(pack["id"])
        if bp is None:
            failures.append(f"budget missing pack {pack['id']}")
            continue
        for field in ("path", "kind", "bytes", "sha256", "priority"):
            if bp.get(field) != pack.get(field):
                failures.append(f"budget pack {pack['id']} field {field} mismatch")
    if len(budget.get("loose", [])) != len(loose_entries):
        failures.append("budget loose count mismatch")
    b_frags = {f.get("id"): f for f in budget.get("fragments", [])}
    l_frags = {f.get("id"): f for f in lock.get("fragments", [])}
    if set(b_frags) != set(l_frags):
        failures.append("budget fragment ids differ from lock fragment ids")
    for fid in sorted(set(b_frags) & set(l_frags)):
        bf, lf = b_frags[fid], l_frags[fid]
        if (
            bf.get("fragment") != lf.get("fragment")
            or bf.get("fragment_sha256") != lf.get("sha256")
            or bf.get("fragment_bytes") != lf.get("bytes")
            or bf.get("entries_in_fragment") != lf.get("entries_in_fragment")
            or bf.get("entries_included") != lf.get("entries_included")
            or bf.get("kind") != lf.get("kind")
            or bf.get("name") != lf.get("name")
            or bf.get("producer") != lf.get("producer")
            or bf.get("present") is not True
            or bf.get("entries_skipped_missing_payloads") != 0
        ):
            failures.append(f"budget fragment record {fid} differs from lock record")

    # sha256_index / SHA256SUMS consistency.
    sums_pairs = _parse_sums(sums_text)
    sums_paths = [p for _, p in sums_pairs]
    if sums_paths != sorted(sums_paths):
        failures.append("SHA256SUMS paths are not sorted")
    if len(set(sums_paths)) != len(sums_paths):
        failures.append("SHA256SUMS has duplicate paths")
    sums_map = {p: h for h, p in sums_pairs}
    expected_files: dict[str, tuple[int, str]] = {
        "manifest.json": (file_meta["manifest"]["bytes"], file_meta["manifest"]["sha256"])
    }
    for pack in packs:
        expected_files[pack["path"]] = (pack["bytes"], pack["sha256"])
    for e in loose_entries:
        expected_files[e["path"]] = (e["size"], e["sha256"])
    if index.get("schema") != "dg.bundle-sha256-index/1" or index.get("algorithm") != "sha256":
        failures.append("sha256_index schema/algorithm mismatch")
    idx_files = index.get("files", [])
    idx_paths = [f["path"] for f in idx_files]
    if idx_paths != sorted(idx_paths):
        failures.append("sha256_index paths are not sorted")
    if len(idx_files) != len(expected_files):
        failures.append(f"sha256_index file count {len(idx_files)} != expected {len(expected_files)}")
    idx_map = {f["path"]: f for f in idx_files}
    if set(idx_map) != set(expected_files):
        failures.append("sha256_index path set != manifest+packs+loose path set")
    for path, (size, digest) in expected_files.items():
        rec = idx_map.get(path)
        if rec is None or rec.get("bytes") != size or rec.get("sha256") != digest:
            failures.append(f"sha256_index record mismatch for {path}")
    expected_idx_totals = {
        "files": len(expected_files),
        "bytes": sum(s for s, _ in expected_files.values()),
    }
    if index.get("totals") != expected_idx_totals:
        failures.append("sha256_index totals mismatch")
    if len(sums_map) != len(idx_map):
        failures.append("SHA256SUMS count != sha256_index count")
    for path, rec in idx_map.items():
        if sums_map.get(path) != rec.get("sha256"):
            failures.append(f"SHA256SUMS mismatch vs index for {path}")
    for path in sums_map:
        if path not in idx_map:
            failures.append(f"SHA256SUMS extra path {path}")

    if failures:
        raise PlanError("baseline v1 validation failed:\n  - " + "\n  - ".join(failures))

    validator_state = (
        "builtin-only (jsonschema package not installed)"
        if js_errors is None
        else "builtin+draft2020-12"
    )
    pack_summary = []
    for pack in packs:
        p_entries = [e for e in packed_entries if e["pack"] == pack["id"]]
        lp = lock_packs[pack["id"]]
        pack_summary.append(
            {
                "id": pack["id"],
                "path": pack["path"],
                "kind": pack["kind"],
                "priority": pack["priority"],
                "bytes": pack["bytes"],
                "sha256": pack["sha256"],
                "entries": len(p_entries),
                "stored_entries": lp["stored_entries"],
                "zlib_entries": lp["zlib_entries"],
            }
        )

    return {
        "manifest": manifest,
        "lock": lock,
        "budget": budget,
        "index": index,
        "sums_pairs": sums_pairs,
        "file_meta": file_meta,
        "computed_totals": computed_totals,
        "validator_state": validator_state,
        "schema_error_count": 0,
        "semantic_error_count": 0,
        "pack_layouts": pack_layouts,
        "pack_summary": pack_summary,
    }


def _compare_fragment_entries(
    doc: dict[str, Any],
    manifest_by_path: dict[str, dict[str, Any]],
    resolved_sizes: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Compare a current dg.asset-fragment/1 against v1 manifest entries."""
    resolved_sizes = resolved_sizes or {}
    missing: list[str] = []
    not_in_fragment = sorted(set(manifest_by_path) - {e.get("path") for e in doc.get("entries", []) if isinstance(e, dict)})
    diffs: dict[str, dict[str, Any]] = {}
    field_counts: Counter[str] = Counter()
    for item in doc.get("entries", []):
        if not isinstance(item, dict):
            continue
        path = item.get("path")
        m = manifest_by_path.get(path)
        if m is None:
            missing.append(str(path))
            continue
        d: dict[str, Any] = {}
        etype = item.get("type")
        residency = item.get("residency")
        gpu = bool(item.get("gpu_direct", False))
        storage = item.get("storage", "pack")
        for field, got in (
            ("type", etype),
            ("format", item.get("format")),
            ("storage", storage),
            ("residency", residency),
            ("priority", item.get("priority")),
        ):
            if m.get(field) != got:
                d[field] = {"v1_manifest": m.get(field), "current_fragment": got}
        # Fragments may omit payload-derived raw_size/sha256/meta; the builder
        # resolves them from the payload source. Compare only explicit fields.
        for field in ("raw_size", "sha256"):
            if field in item and m.get(field) != item.get(field):
                d[field] = {"v1_manifest": m.get(field), "current_fragment": item.get(field)}
        if "meta" in item and m.get("meta") != item.get("meta"):
            d["meta"] = {"v1_manifest": m.get("meta"), "current_fragment": item.get("meta")}
        if bool(m.get("gpu_direct", False)) != gpu:
            d["gpu_direct"] = {"v1_manifest": bool(m.get("gpu_direct", False)), "current_fragment": gpu}
        deps = sorted(item.get("deps") or [])
        if sorted(m.get("deps") or []) != deps:
            d["deps"] = {"v1_manifest": sorted(m.get("deps") or []), "current_fragment": deps}
        if m.get("chunk_size") != item.get("chunk_size"):
            d["chunk_size"] = {"v1_manifest": m.get("chunk_size"), "current_fragment": item.get("chunk_size")}
        if etype in bm.VALID_TYPES and residency in bm.RESIDENCY_RANK:
            try:
                align = bm._resolve_align(etype, residency, gpu, item.get("align"), 16)
            except Exception as exc:  # noqa: BLE001
                align = None
                d["align_error"] = str(exc)
            if align is not None and m.get("align") != align:
                d["align"] = {"v1_manifest": m.get("align"), "current_fragment": align}
            if storage == "pack":
                pack = bm._classify_pack(etype, residency, path)
                if m.get("pack") != pack:
                    d["pack"] = {"v1_manifest": m.get("pack"), "current_fragment": pack}
        raw_size = item.get("raw_size")
        codec_req = item.get("codec", "auto")
        eligible = residency in bm.ZLIB_RESIDENCIES and etype in bm.ZLIB_TYPES
        if storage == "loose":
            if m.get("codec") != "none":
                d["codec"] = {"v1_manifest": m.get("codec"), "current_fragment": "none"}
            if isinstance(raw_size, int) and m.get("size") != raw_size:
                d["size"] = {"v1_manifest": m.get("size"), "current_fragment": raw_size}
        elif codec_req == "none" or residency == "stream":
            if m.get("codec") != "none":
                d["codec"] = {"v1_manifest": m.get("codec"), "current_fragment": "none"}
            if isinstance(raw_size, int) and m.get("size") != raw_size:
                d["size"] = {"v1_manifest": m.get("size"), "current_fragment": raw_size}
        elif codec_req == "zlib":
            if not eligible:
                d["codec_eligibility"] = {"current_fragment": "zlib requested but ineligible"}
            elif m.get("codec") != "zlib":
                d["codec"] = {"v1_manifest": m.get("codec"), "current_fragment": "zlib"}
            elif isinstance(raw_size, int) and not (isinstance(m.get("size"), int) and m["size"] < raw_size):
                d["size"] = {"v1_manifest": m.get("size"), "current_fragment": "must be < raw_size"}
        else:  # auto
            if m.get("codec") == "zlib":
                if not eligible:
                    d["codec_eligibility"] = {"current_fragment": "v1 zlib on ineligible entry"}
                elif isinstance(raw_size, int) and not (isinstance(m.get("size"), int) and m["size"] < raw_size):
                    d["size"] = {"v1_manifest": m.get("size"), "current_fragment": "must be < raw_size"}
            elif isinstance(raw_size, int) and m.get("size") != raw_size:
                d["size"] = {"v1_manifest": m.get("size"), "current_fragment": raw_size}
        if path in resolved_sizes and m.get("size") != resolved_sizes[path]:
            d["size"] = {"v1_manifest": m.get("size"), "current_fragment": resolved_sizes[path]}
        if d:
            diffs[path] = d
            for field in d:
                field_counts[field] += 1
    return {
        "entries": len(doc.get("entries", [])),
        "missing_in_v1_manifest": missing,
        "not_in_fragment": not_in_fragment,
        "entries_with_diffs": len(diffs),
        "diff_field_counts": dict(sorted(field_counts.items())),
        "diffs": diffs,
    }


def _fragment_drift(
    baseline: dict[str, Any],
    config_resolved_sizes: dict[str, int],
) -> list[dict[str, Any]]:
    manifest = baseline["manifest"]
    lock = baseline["lock"]
    by_path = {e["path"]: e for e in manifest["entries"]}
    lock_fragments = {f["id"]: f for f in lock["fragments"]}
    out: list[dict[str, Any]] = []
    for fid, rel in FRAGMENT_REGISTRY:
        doc, raw = _read_json(rel)
        resolved = config_resolved_sizes if fid == "x11" else None
        cmp_result = _compare_fragment_entries(doc, by_path, resolved_sizes=resolved)
        lf = lock_fragments.get(fid, {})
        examples = [
            {"path": p, "diffs": d}
            for p, d in sorted(cmp_result["diffs"].items())[:6]
        ]
        out.append(
            {
                "id": fid,
                "fragment": rel,
                "bytes": len(raw),
                "sha256": _sha256_bytes(raw),
                "matches_v1_lock": _sha256_bytes(raw) == lf.get("sha256") and len(raw) == lf.get("bytes"),
                "v1_lock": {
                    "fragment": lf.get("fragment"),
                    "bytes": lf.get("bytes"),
                    "sha256": lf.get("sha256"),
                    "entries_included": lf.get("entries_included"),
                },
                "entries": cmp_result["entries"],
                "entries_missing_in_v1_manifest": len(cmp_result["missing_in_v1_manifest"]),
                "entries_with_diffs": cmp_result["entries_with_diffs"],
                "diff_field_counts": cmp_result["diff_field_counts"],
                "diff_examples": examples,
            }
        )
    return out


def _validate_config(manifest: dict[str, Any]) -> dict[str, Any]:
    """Validate x11's five committed config payloads and resolve v2 fields."""
    doc, raw = _read_json(CONFIG_FRAGMENT)
    manifest_by_path = {e["path"]: e for e in manifest["entries"]}
    updates: list[dict[str, Any]] = []
    unchanged: list[dict[str, Any]] = []
    entries_v2: dict[str, dict[str, Any]] = {}
    resolved_sizes: dict[str, int] = {}
    zlib_audit: list[dict[str, Any]] = []
    if doc.get("schema") != bm.FRAGMENT_SCHEMA:
        raise PlanError(f"config fragment schema unexpected: {doc.get('schema')!r}")
    for item in doc.get("entries", []):
        path = item.get("path")
        src = item.get("source")
        if not isinstance(path, str) or not isinstance(src, str):
            raise PlanError("config fragment entry missing path/source")
        if path not in manifest_by_path:
            raise PlanError(f"config fragment path not present in v1 manifest: {path}")
        source_path = REPO_ROOT / src
        if not source_path.is_file():
            raise PlanError(f"config payload source not found: {src}")
        payload = source_path.read_bytes()
        digest = _sha256_bytes(payload)
        if len(payload) != item.get("raw_size"):
            raise PlanError(f"{path}: source size {len(payload)} != fragment raw_size {item.get('raw_size')}")
        if digest != item.get("sha256"):
            raise PlanError(f"{path}: source sha256 {digest} != fragment sha256 {item.get('sha256')}")
        etype = item["type"]
        residency = item["residency"]
        storage = item.get("storage", "pack")
        if storage != "pack":
            raise PlanError(f"{path}: config entries must be packed")
        gpu = bool(item.get("gpu_direct", False))
        align = bm._resolve_align(etype, residency, gpu, item.get("align"), 16)
        pack = bm._classify_pack(etype, residency, path)
        zbytes = _zlib_compress(payload)
        zlen = len(zbytes)
        codec_req = item.get("codec", "auto")
        eligible = residency in bm.ZLIB_RESIDENCIES and etype in bm.ZLIB_TYPES
        if codec_req == "zlib" and not _saves_enough(zlen, len(payload)):
            raise PlanError(f"{path}: codec=zlib requested but output {zlen} does not save >=10%")
        if codec_req == "none" or residency == "stream":
            codec, stored = "none", len(payload)
        elif codec_req == "zlib":
            codec, stored = "zlib", zlen
        else:  # auto
            if eligible and _saves_enough(zlen, len(payload)):
                codec, stored = "zlib", zlen
            else:
                codec, stored = "none", len(payload)
        resolved_sizes[path] = stored
        zlib_audit.append(
            {
                "path": path,
                "source": src,
                "raw_size": len(payload),
                "raw_sha256": digest,
                "zlib_level": ZLIB_LEVEL,
                "zlib_bytes": zlen,
                "zlib_saves_enough": _saves_enough(zlen, len(payload)),
                "eligible_for_zlib": eligible,
                "codec_requested": codec_req,
                "resolved_codec": codec,
                "stored_size": stored,
            }
        )
        new_public = {
            "path": path,
            "type": etype,
            "format": item["format"],
            "pack": pack,
            "size": stored,
            "raw_size": len(payload),
            "codec": codec,
            "align": align,
            "residency": residency,
            "priority": item["priority"],
            "sha256": digest,
            "meta": item["meta"],
        }
        entries_v2[path] = new_public
        old = manifest_by_path[path]
        old_public = {
            "type": old["type"],
            "format": old["format"],
            "pack": old["pack"],
            "offset": old["offset"],
            "size": old["size"],
            "raw_size": old["raw_size"],
            "codec": old["codec"],
            "align": old["align"],
            "residency": old["residency"],
            "priority": old["priority"],
            "sha256": old["sha256"],
            "meta": old["meta"],
        }
        changed = sorted(
            k
            for k in ("type", "format", "pack", "size", "raw_size", "codec", "align", "residency", "priority", "sha256", "meta")
            if old_public.get(k) != new_public.get(k)
        )
        if changed:
            updates.append(
                {
                    "path": path,
                    "source": src,
                    "source_bytes": len(payload),
                    "source_sha256": digest,
                    "zlib_candidate_bytes": zlen,
                    "changed_fields": changed,
                    "old": old_public,
                    "new": dict(new_public),
                }
            )
        else:
            unchanged.append(
                {
                    "path": path,
                    "source": src,
                    "size": stored,
                    "raw_size": len(payload),
                    "codec": codec,
                    "pack": pack,
                    "sha256": digest,
                    "zlib_bytes": zlen,
                }
            )
    updates.sort(key=lambda r: r["path"])
    unchanged.sort(key=lambda r: r["path"])
    if len(doc.get("entries", [])) != 5:
        raise PlanError(f"config fragment expected 5 entries, got {len(doc.get('entries', []))}")
    if len(updates) != 4 or len(unchanged) != 1:
        raise PlanError(f"config delta invariant failed: updates={len(updates)} unchanged={len(unchanged)}")
    if [u["path"] for u in updates] != [
        "data/config/boot_config",
        "data/config/input_map",
        "data/config/replay_version",
        "data/config/save_schema",
    ]:
        raise PlanError(f"unexpected config update set: {[u['path'] for u in updates]}")
    return {
        "fragment": {"path": CONFIG_FRAGMENT, "bytes": len(raw), "sha256": _sha256_bytes(raw)},
        "entries_v2": entries_v2,
        "updates": updates,
        "unchanged": unchanged,
        "resolved_sizes": resolved_sizes,
        "zlib_audit": zlib_audit,
    }


def _validate_font_atlas() -> dict[str, Any]:
    """Validate x13 fragment against the committed font atlas manifest."""
    fragment, fragment_raw = _read_json(FONT_ATLAS_FRAGMENT)
    manifest_doc, manifest_raw = _read_json(FONT_ATLAS_MANIFEST)
    failures: list[str] = []
    if fragment.get("schema") != bm.FRAGMENT_SCHEMA:
        failures.append(f"fragment schema {fragment.get('schema')!r}")
    if fragment.get("producer") != "x13-bake-font-atlas/1.0":
        failures.append(f"fragment producer {fragment.get('producer')!r}")
    entries = fragment.get("entries", [])
    pages = [e for e in entries if e.get("type") == "texture"]
    data_entries = [e for e in entries if e.get("type") == "data"]
    if len(entries) != 48 or len(pages) != 47 or len(data_entries) != 1:
        failures.append(f"expected 48 entries (47 texture + 1 data), got {len(entries)}/{len(pages)}/{len(data_entries)}")
    manifest_sha = _sha256_bytes(manifest_raw)
    manifest_pages = manifest_doc.get("pages", [])
    if manifest_doc.get("schema") != "dg.font-atlas/1":
        failures.append(f"font atlas manifest schema {manifest_doc.get('schema')!r}")
    if manifest_doc.get("page_count") != 47 or len(manifest_pages) != 47:
        failures.append("font atlas manifest page count != 47")
    if manifest_doc.get("total_page_bytes") != 47 * 1048576:
        failures.append("font atlas manifest total_page_bytes != 47*1048576")
    if manifest_doc.get("page_width") != 1024 or manifest_doc.get("page_height") != 1024 or manifest_doc.get("pixel_format") != "r8":
        failures.append("font atlas manifest page format unexpected")

    pages_out: list[dict[str, Any]] = []
    max_comp = 1048576 * 9 // 10
    for i, page in enumerate(pages):
        expected_path = f"textures/ui/font_atlas/font_atlas_{i:03d}"
        if page.get("path") != expected_path:
            failures.append(f"page {i}: path {page.get('path')!r} != {expected_path!r}")
        if manifest_pages[i].get("path") != expected_path:
            failures.append(f"manifest page {i}: path mismatch")
        if manifest_pages[i].get("sha256") != page.get("sha256"):
            failures.append(f"page {i}: manifest sha != fragment sha")
        if page.get("raw_size") != 1048576 or manifest_pages[i].get("bytes") != 1048576:
            failures.append(f"page {i}: raw/bytes != 1048576")
        if page.get("format") != "r8" or page.get("codec") != "zlib" or page.get("align") != 256:
            failures.append(f"page {i}: format/codec/align unexpected")
        if page.get("residency") != "preload" or page.get("priority") != 32 or page.get("gpu_direct") is not True:
            failures.append(f"page {i}: residency/priority/gpu_direct unexpected")
        if page.get("source") != f"atlas/font_atlas_{i:03d}.r8":
            failures.append(f"page {i}: source {page.get('source')!r}")
        if bm._classify_pack("texture", "preload", expected_path) != "ui":
            failures.append(f"page {i}: pack rule != ui")
        try:
            resolved_align = bm._resolve_align("texture", "preload", True, page.get("align"), 16)
            if resolved_align != 256:
                failures.append(f"page {i}: resolved align {resolved_align} != 256")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"page {i}: align resolution failed: {exc}")
        expected_meta = {
            "width": 1024,
            "height": 1024,
            "pixel_format": "r8",
            "mip_count": 1,
            "pitch_bytes": 1024,
            "srgb": False,
        }
        if page.get("meta") != expected_meta:
            failures.append(f"page {i}: meta mismatch")
        pages_out.append(
            {
                "path": expected_path,
                "type": "texture",
                "format": "r8",
                "storage": "pack",
                "pack": "ui",
                "align": 256,
                "residency": "preload",
                "priority": 32,
                "codec": "zlib",
                "gpu_direct": True,
                "raw_size": 1048576,
                "sha256": page.get("sha256"),
                "stored_size": None,
                "stored_size_bounds": [1, max_comp],
                "source": page.get("source"),
                "fragment_entry_index": i,
                "meta": expected_meta,
                "note": page.get("note"),
            }
        )
    page_shas = [p["sha256"] for p in pages_out]
    if len(set(page_shas)) != 47:
        failures.append("font atlas page sha256 values are not unique")
    data_entry = data_entries[0] if data_entries else {}
    comp_len = len(_zlib_compress(manifest_raw))
    if data_entry.get("path") != "data/ui/font_atlas":
        failures.append(f"data entry path {data_entry.get('path')!r}")
    if data_entry.get("raw_size") != len(manifest_raw) or data_entry.get("sha256") != manifest_sha:
        failures.append("data entry raw_size/sha256 != committed font_atlas_manifest.json")
    if data_entry.get("source") != "atlas/font_atlas_manifest.json":
        failures.append(f"data entry source {data_entry.get('source')!r}")
    if data_entry.get("codec") != "auto" or data_entry.get("align", 16) != 16:
        failures.append("data entry codec/align unexpected")
    if not _saves_enough(comp_len, len(manifest_raw)):
        failures.append("font atlas manifest zlib output does not save >=10%")
    data_out = {
        "path": "data/ui/font_atlas",
        "type": "data",
        "format": "json",
        "storage": "pack",
        "pack": "data",
        "align": 16,
        "residency": data_entry.get("residency"),
        "priority": data_entry.get("priority"),
        "codec": "zlib",
        "gpu_direct": False,
        "raw_size": len(manifest_raw),
        "sha256": manifest_sha,
        "stored_size": comp_len,
        "stored_size_bounds": [comp_len, comp_len],
        "source": data_entry.get("source"),
        "fragment_entry_index": 47,
        "meta": data_entry.get("meta"),
        "note": data_entry.get("note"),
    }
    if data_out["residency"] != "preload" or data_out["priority"] != 32:
        failures.append("data entry residency/priority unexpected")
    if bm._classify_pack("data", "preload", "data/ui/font_atlas") != "data":
        failures.append("data entry pack rule != data")
    if failures:
        raise PlanError("x13 font atlas validation failed:\n  - " + "\n  - ".join(failures))
    return {
        "fragment": {
            "path": FONT_ATLAS_FRAGMENT,
            "bytes": len(fragment_raw),
            "sha256": _sha256_bytes(fragment_raw),
            "source_root": fragment.get("source_root"),
        },
        "manifest": {
            "path": FONT_ATLAS_MANIFEST,
            "bytes": len(manifest_raw),
            "sha256": manifest_sha,
            "schema": manifest_doc.get("schema"),
            "generator": manifest_doc.get("generator"),
            "page_count": manifest_doc.get("page_count"),
            "total_page_bytes": manifest_doc.get("total_page_bytes"),
            "manifest_zlib_bytes": comp_len,
        },
        "pages": pages_out,
        "data_entry": data_out,
        "required_cache_payloads": {
            "declared_source_root": fragment.get("source_root"),
            "files": [p["source"] for p in pages_out] + [data_entry.get("source")],
            "count": 48,
            "total_raw_bytes": 47 * 1048576 + len(manifest_raw),
        },
    }


def _project_core_and_data(
    manifest: dict[str, Any],
    config: dict[str, Any],
    font_atlas: dict[str, Any],
) -> dict[str, Any]:
    """Recompute exact v2 layouts for the core and data packs."""
    manifest_by_path = {e["path"]: e for e in manifest["entries"]}
    old_pack_bytes = {p["id"]: p["bytes"] for p in manifest["packs"]}
    layouts: dict[str, Any] = {}
    out_bytes: dict[str, int] = {}

    for pid in ("core", "data"):
        v1_entries = sorted(
            [e for e in manifest["entries"] if e.get("storage") == "pack" and e.get("pack") == pid],
            key=lambda e: e["path"].encode("ascii"),
        )
        old_layout = _layout_pack([(e["path"], e["size"], e["align"]) for e in v1_entries])
        if old_layout["bytes"] != old_pack_bytes[pid]:
            raise PlanError(f"v1 {pid} layout baseline failed: {old_layout['bytes']} != {old_pack_bytes[pid]}")
        new_tuples: list[tuple[str, int, int]] = []
        for e in v1_entries:
            if e["path"] in config["entries_v2"]:
                rec = config["entries_v2"][e["path"]]
                if rec["pack"] != pid:
                    raise PlanError(f"{e['path']}: config pack {rec['pack']} != {pid}")
                new_tuples.append((e["path"], rec["size"], rec["align"]))
            else:
                new_tuples.append((e["path"], e["size"], e["align"]))
        if pid == "data":
            fd = font_atlas["data_entry"]
            if any(p == fd["path"] for p, _, _ in new_tuples):
                raise PlanError("font atlas data entry duplicates an existing data path")
            new_tuples.append((fd["path"], fd["stored_size"], fd["align"]))
        new_layout = _layout_pack(new_tuples)
        out_bytes[pid] = new_layout["bytes"]
        layouts[pid] = {
            "entries_v1": len(v1_entries),
            "entries_v2": len(new_tuples),
            "pack_alignment": new_layout["pack_alignment"],
            "index_size_v1": old_layout["index_size"],
            "index_size_v2": new_layout["index_size"],
            "first_entry_offset_v1": min(old_layout["offsets"].values()),
            "first_entry_offset_v2": min(new_layout["offsets"].values()),
            "bytes_v1": old_layout["bytes"],
            "bytes_v2": new_layout["bytes"],
            "delta_bytes": new_layout["bytes"] - old_layout["bytes"],
        }
        # Attach exact projected offsets to delta entries.
        for path, rec in config["entries_v2"].items():
            if rec["pack"] == pid:
                rec["offset"] = new_layout["offsets"][path]
        for upd in config["updates"]:
            if upd["path"] in new_layout["offsets"] and upd["new"]["pack"] == pid:
                upd["new"]["offset"] = new_layout["offsets"][upd["path"]]
                upd["old"]["offset"] = manifest_by_path[upd["path"]]["offset"]
        if pid == "data":
            font_atlas["data_entry"]["offset"] = new_layout["offsets"][font_atlas["data_entry"]["path"]]
            layouts[pid]["font_atlas_offset"] = font_atlas["data_entry"]["offset"]
    return {"pack_bytes": out_bytes, "layouts": layouts}


def _project_ui_pack(manifest: dict[str, Any], font_atlas: dict[str, Any]) -> dict[str, Any]:
    """Project ui pack bytes using the recorded x13 isolated pack + zlib bounds."""
    ui_pack = next(p for p in manifest["packs"] if p["id"] == "ui")
    ui_entries = sorted(
        [e for e in manifest["entries"] if e.get("storage") == "pack" and e.get("pack") == "ui"],
        key=lambda e: e["path"].encode("ascii"),
    )
    page_paths = [p["path"] for p in font_atlas["pages"]]
    if page_paths != sorted(page_paths):
        raise PlanError("x13 page paths not sorted")
    v1_paths = [e["path"] for e in ui_entries]
    k = bisect.bisect_left(v1_paths, page_paths[0])
    if any(not (page_paths[-1] < p) for p in v1_paths[k:]):
        raise PlanError("x13 page paths are not contiguous at ui insertion point")
    if k == 0 or v1_paths[k - 1] >= page_paths[0]:
        raise PlanError("x13 insertion index boundary invalid")
    pack_align = max(e["align"] for e in ui_entries)
    if pack_align != 256 or any(p["align"] != 256 for p in font_atlas["pages"]):
        raise PlanError("ui pack alignment invariant failed")
    old_idx = DG_INDEX_HEADER_SIZE + DG_ENTRY_SIZE * len(ui_entries) + sum(len(p) for p in v1_paths)
    new_paths = v1_paths[:k] + page_paths + v1_paths[k:]
    new_idx = DG_INDEX_HEADER_SIZE + DG_ENTRY_SIZE * len(new_paths) + sum(len(p) for p in new_paths)
    old_first = _align_up(DG_HEADER_SIZE + old_idx, pack_align)
    new_first = _align_up(DG_HEADER_SIZE + new_idx, pack_align)
    if old_first != min(e["offset"] for e in ui_entries):
        raise PlanError("ui old first offset != v1 manifest")
    delta_first = new_first - old_first
    # Simulate prefix in canonical path order to prove block start and delta.
    cursor = DG_HEADER_SIZE + new_idx
    old_by_path = {e["path"]: e for e in ui_entries}
    for path in v1_paths[:k]:
        cursor = _align_up(cursor, pack_align)
        old_e = old_by_path[path]
        if cursor != old_e["offset"] + delta_first:
            raise PlanError(f"ui prefix shift invariant failed at {path}")
        cursor += old_e["size"]
    block_start = _align_up(cursor, pack_align)
    v1_next_offset = ui_entries[k]["offset"]
    if block_start != v1_next_offset + delta_first:
        raise PlanError("ui block start != insertion offset + prefix shift")
    iso_index = DG_INDEX_HEADER_SIZE + DG_ENTRY_SIZE * len(page_paths) + sum(len(p) for p in page_paths)
    iso_first = _align_up(DG_HEADER_SIZE + iso_index, pack_align)
    block_span = X13_ISOLATED_UI_BYTES - iso_first
    block_tail_rounded = _align_up(block_span, pack_align)
    new_bytes = ui_pack["bytes"] + delta_first + block_tail_rounded

    max_comp = 1048576 * 9 // 10
    block_span_min = 46 * 256 + 1
    block_span_max = 46 * (max_comp + 255) + max_comp
    ui_min_bytes = ui_pack["bytes"] + delta_first + _align_up(block_span_min, pack_align)
    ui_max_bytes = ui_pack["bytes"] + delta_first + _align_up(block_span_max, pack_align)
    if not (ui_min_bytes <= new_bytes <= ui_max_bytes):
        raise PlanError(f"ui projection {new_bytes} outside rule bounds [{ui_min_bytes}, {ui_max_bytes}]")
    return {
        "pack_id": "ui",
        "bytes_v1": ui_pack["bytes"],
        "entries_v1": len(ui_entries),
        "entries_v2": len(ui_entries) + len(page_paths),
        "insertion_index_v1": k,
        "inserted_after": v1_paths[k - 1],
        "inserted_before": v1_paths[k],
        "first_inserted_path": page_paths[0],
        "last_inserted_path": page_paths[-1],
        "pack_alignment": pack_align,
        "index_size_v1": old_idx,
        "index_size_v2": new_idx,
        "first_entry_offset_v1": old_first,
        "first_entry_offset_v2": new_first,
        "prefix_first_entry_shift_bytes": delta_first,
        "prefix_entries_checked": k,
        "block_start_offset_v2": block_start,
        "isolated_x13_index_size": iso_index,
        "isolated_x13_first_entry_offset": iso_first,
        "isolated_x13_pack_bytes_recorded": X13_ISOLATED_UI_BYTES,
        "isolated_x13_pack_sha256_recorded": X13_ISOLATED_UI_SHA,
        "isolated_x13_data_pack_bytes_recorded": X13_ISOLATED_DATA_BYTES,
        "isolated_x13_data_pack_sha256_recorded": X13_ISOLATED_DATA_SHA,
        "isolated_page_compression_ratio_recorded": X13_UI_PAGE_SAVING_RATIO,
        "block_span_from_recorded_isolated_pack": block_span,
        "block_span_tail_rounded_to_256": block_tail_rounded,
        "projected_bytes_anchored": new_bytes,
        "projected_delta_bytes_anchored": new_bytes - ui_pack["bytes"],
        "rule_only_pages_zlib_bounds": [1, max_comp],
        "rule_only_block_span_bounds": [block_span_min, block_span_max],
        "rule_only_bytes_bounds": [ui_min_bytes, ui_max_bytes],
        "anchor_explanation": (
            "The 47 R8 page payloads are cache-only and absent from this VM. "
            "The verified x13 isolated ui.dgpack output (18,806,322 B) fixes the "
            "page block span; because the first page starts at a 256-byte aligned "
            "offset in both the isolated and merged packs, the merged block span is "
            "identical and only the prefix index shift (3,840 B at first entry) and "
            "the final 256-byte boundary rounding are added to the v1 ui pack bytes."
        ),
    }


def _validate_audio_loop_patch(manifest: dict[str, Any]) -> dict[str, Any]:
    """Validate the four authoritative SE loop flags and build the x02 overlay."""
    fragment, fragment_raw = _read_json(AUDIO_FRAGMENT)
    metadata, metadata_raw = _read_json(AUDIO_METADATA)
    if fragment.get("schema") != bm.FRAGMENT_SCHEMA:
        raise PlanError(f"audio fragment schema unexpected: {fragment.get('schema')!r}")
    entries = fragment.get("entries", [])
    cues = metadata.get("data", {}).get("cues", [])
    if len(entries) != 890 or len(cues) != 890:
        raise PlanError(f"audio entry/cue count mismatch: {len(entries)}/{len(cues)}")
    cue_by_path: dict[str, dict[str, Any]] = {}
    for cue in cues:
        path = f"audio/{cue['audioCategory'].lower()}/{cue['name'].lower()}"
        if path in cue_by_path:
            raise PlanError(f"duplicate audio cue path: {path}")
        cue_by_path[path] = cue
    entry_by_path = {e["path"]: e for e in entries}
    if set(entry_by_path) != set(cue_by_path):
        raise PlanError("x02 entry paths do not equal audio_metadata cue paths")
    by_path = {e["path"]: e for e in manifest["entries"]}
    mismatches: list[str] = []
    for path, entry in entry_by_path.items():
        looping = bool(cue_by_path[path].get("properties", {}).get("looping", False))
        hint = bool(entry.get("meta", {}).get("loop", False))
        if looping != hint:
            mismatches.append(path)
    if sorted(mismatches) != sorted(AUDIO_LOOP_PATCHES):
        raise PlanError(f"audio loop mismatches {sorted(mismatches)} != expected four")

    patched = copy.deepcopy(fragment)
    patches: list[dict[str, Any]] = []
    for entry in patched["entries"]:
        path = entry["path"]
        if path not in AUDIO_LOOP_PATCHES:
            continue
        if entry.get("meta", {}).get("loop") is not False:
            raise PlanError(f"{path}: expected pre-patch meta.loop=false")
        entry["meta"]["loop"] = True
        m = by_path[path]
        if m.get("meta", {}).get("loop") is not False:
            raise PlanError(f"{path}: v1 manifest meta.loop is not false")
        if (
            entry.get("raw_size") != m.get("raw_size")
            or entry.get("sha256") != m.get("sha256")
            or entry.get("codec") != "none"
            or m.get("codec") != "none"
            or entry.get("residency") != "ondemand"
            or entry.get("priority") != 64
        ):
            raise PlanError(f"{path}: loop patch touched payload/metadata outside meta.loop")
        if bm._classify_pack(entry["type"], entry["residency"], path) != "audio_se":
            raise PlanError(f"{path}: expected audio_se pack")
        align = bm._resolve_align(entry["type"], entry["residency"], bool(entry.get("gpu_direct", False)), entry.get("align"), 16)
        if align != 256 or m.get("align") != 256:
            raise PlanError(f"{path}: expected align 256")
        cue = cue_by_path[path]
        patches.append(
            {
                "path": path,
                "cue_id": cue.get("id"),
                "cue_name": cue.get("name"),
                "cue_category": cue.get("audioCategory"),
                "authority": "data/gameplay/audio_metadata.json properties.looping=true",
                "metadata_looping": True,
                "metadata_duration_seconds": cue.get("properties", {}).get("durationSeconds"),
                "old": {
                    "meta.loop": False,
                    "pack": m["pack"],
                    "size": m["size"],
                    "raw_size": m["raw_size"],
                    "codec": m["codec"],
                    "residency": m["residency"],
                    "priority": m["priority"],
                    "align": m["align"],
                    "sha256": m["sha256"],
                },
                "new": {
                    "meta.loop": True,
                    "pack": m["pack"],
                    "size": m["size"],
                    "raw_size": m["raw_size"],
                    "codec": m["codec"],
                    "residency": m["residency"],
                    "priority": m["priority"],
                    "align": m["align"],
                    "sha256": m["sha256"],
                },
                "payload_bytes_unchanged": True,
                "manifest_bytes_changed": False,
            }
        )
    patches.sort(key=lambda p: p["path"])
    if len(patches) != 4:
        raise PlanError(f"expected 4 audio loop patches, got {len(patches)}")
    if sum(1 for e in patched["entries"] if e.get("meta", {}).get("loop") is True) != 37:
        raise PlanError("patched audio fragment loop=true count != 37")
    # The original fragment must round-trip through the same serializer; this
    # guarantees the overlay changes only the four booleans.
    roundtrip = (json.dumps(fragment, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if roundtrip != fragment_raw:
        raise PlanError("x02 fragment does not round-trip through indent=2 serializer; overlay format unsafe")
    overlay_bytes = (json.dumps(patched, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if overlay_bytes.count(b'"loop": true') != 37:
        raise PlanError("overlay serialization loop=true count unexpected")
    return {
        "fragment": {"path": AUDIO_FRAGMENT, "bytes": len(fragment_raw), "sha256": _sha256_bytes(fragment_raw)},
        "metadata": {
            "path": AUDIO_METADATA,
            "bytes": len(metadata_raw),
            "sha256": _sha256_bytes(metadata_raw),
            "cues": len(cues),
            "looping_true": sum(1 for c in cues if c.get("properties", {}).get("looping") is True),
            "pre_patch_fragment_looping_true": sum(1 for e in entries if e.get("meta", {}).get("loop") is True),
        },
        "patches": patches,
        "overlay": {
            "repo_rel": AUDIO_FRAGMENT,
            "emitted_rel": "analysis/audio/audio_fragment.json",
            "bytes": len(overlay_bytes),
            "sha256": _sha256_bytes(overlay_bytes),
            "entry_count": len(patched["entries"]),
            "loop_true_after_patch": 37,
            "source_fragment_unchanged": True,
            "requested_sha256": _sha256_bytes(fragment_raw),
            "serializer": "json.dumps(ensure_ascii=False, indent=2) + '\\n'",
        },
        "_overlay_bytes": overlay_bytes,
    }


BASE_MAIN_COMMIT = "3465752bcd2e667b08ffd4f3a5f4b640377ec3fc"


def _upstream_evidence() -> dict[str, Any]:
    return {
        "p53": {
            "branch": "origin/agent-41/p53",
            "commit": "9dc0cd988774e4a124ab609652f15314f00f2cde",
            "artifacts": {
                "analysis/ui/widget_assets_map.json": {
                    "bytes": 782952,
                    "sha256": "6ed5943a80ce3342b50be8bd076da392e0c27f902fc12251d42a7859c1b50b5d",
                },
                "reports/tasks/p53.md": {
                    "bytes": 12817,
                    "sha256": "f65ed18bb2fe59357f482544f2d0ab4699712f8ffb9a672522543bb7e0f10c76",
                },
            },
        },
        "p56": {
            "branch": "origin/agent-14/p56",
            "commit": "7a94c9beb3af6e2d469e20bfcbf6a2b50b784c18",
            "artifacts": {
                "analysis/audio/av_asset_inventory.json": {
                    "bytes": 6637542,
                    "sha256": "0f50f4e8d43199420fd17a1173bd0f808bbc391a8cad78c6c379213c7405a15b",
                },
                "reports/tasks/p56.md": {
                    "bytes": 11904,
                    "sha256": "67f302a437fb851ecc2cc93beb53d85ed6249c79914d3f024d24b75ab894c3b2",
                },
            },
        },
        "p58": {
            "branch": "origin/agent-13/p58",
            "commit": "483f654031c43e15f09195fca5950dd19c489062",
            "artifacts": {
                "analysis/gameplay/dataasset_catalog.json": {
                    "bytes": 1936766,
                    "sha256": "c62f6b73bf7d238a6383014b4abccb4d2f9592e51644bfc771baef234ec208bc",
                },
                "reports/tasks/p58.md": {
                    "bytes": 14925,
                    "sha256": "f75ea76d7394ce841d469a86e2bdf328315e0120d11c9eceeb2b0b7cb0d3b289",
                },
            },
        },
        "p59": {
            "branch": "origin/agent-40/p59",
            "commit": "a00be0fe7c7cb6d20faf8072e14f8cfc1cfc15da",
            "artifacts": {
                "analysis/asset_gap_audit.json": {
                    "bytes": 154015,
                    "sha256": "a81b2539bf9ea1fd956b7d316145609bf1f463e574b7d9f83bab68ab640e49ba",
                },
                "reports/tasks/p59.md": {
                    "bytes": 19896,
                    "sha256": "43e2856748b8caa3ac837a21980a679c8ac67a917b1c2c7a28cd8875810866de",
                },
            },
        },
        "p66": {
            "branch": "origin/agent-31/p66",
            "commit": "3cef87212ba3789496efa2f8ed0afff81c927991",
            "artifacts": {
                "docs/ps4/packaging.md": {
                    "bytes": 68620,
                    "sha256": "f0d5a40d170ce74fbe6081b1151ba43bf0a505cab8da6cf04aee181b5e8232b7",
                },
                "scripts/ps4/bundle_reference.py": {
                    "bytes": 20939,
                    "sha256": "3f1bb0d92685e89222f382fd87fd65247088dfe80c309c77c2aeaf669dd5a0b1",
                },
                "scripts/ps4/package_full.py": {
                    "bytes": 75874,
                    "sha256": "e2059985c8c48bd79f34b24cc67948a193693a2d2790ec6685c06595dfec07de",
                },
                "scripts/ps4/release_split.py": {
                    "bytes": 33470,
                    "sha256": "a64e8feba93decf8e94473f0fcaa2e0a010fe5b01302da381e3ed95af2d5cb06",
                },
                "reports/tasks/p66.md": {
                    "bytes": 20364,
                    "sha256": "60adb7a08297654559c5bfc68f5e2dc64a6de3928fa6104dac0dead68310e0ab",
                },
            },
        },
        "p57": {
            "status": "pending_upstream_at_plan_date",
            "board": "p57 claimed (agent-30; progress 5)",
            "branch": "origin/claims/p57 only; no code/report branch or analysis/models/scene3d_inventory.json observed on main",
            "observed_date": PLAN_DATE,
        },
    }


def _blockers() -> list[dict[str, Any]]:
    return [
        {
            "id": "p53_missing_media_texture_mp_main_game_runskill_video",
            "source_task": "p53",
            "status": "blocked_no_converted_payload",
            "package": "/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill_Video",
            "asset_name": "MP_MainGame_Runskill_Video",
            "classes": ["MediaTexture"],
            "export_class": "UMediaTexture",
            "roles": ["media_texture", "texture"],
            "uasset_bytes": 495,
            "uasset_sha256": "bd75a5b523a15881d0cad488b0755d91504f8473f3508feb2d3671d4fa7c17f4",
            "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill_Video.uasset",
            "package_type": "uasset",
            "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
            "container_id": "d974a3e09175fabc",
            "package_id": "0a054877787501e2",
            "chunk_count": 1,
            "referenced_by_widget": "/Game/Bacchus/Art/UI/MainGame/RunSkill/WB_MainGame_RunSkill",
            "derived_status": "skipped",
            "derived_inventory_match": True,
            "converted_file_count": 0,
            "bundle_fragment": None,
            "bundle_action": "not_added_no_fake_entry",
            "reason": "Texture inventory marks this MediaTexture skipped with zero converted payloads; no source texture bytes or x01 fragment entry exist to hash or size.",
            "unblock": "Decode/represent the MediaTexture runtime source or converted payload, then add a real texture/data fragment entry with observed size+sha256 and re-run bundle_v2_plan.py.",
        },
        {
            "id": "p53_non_widget_payloads_without_committed_decoders",
            "source_task": "p53",
            "status": "blocked_upstream_decoders",
            "count": 32,
            "packages": P53_NON_WIDGET_PACKAGES,
            "classes_present": [
                "Material",
                "MaterialInstanceConstant",
                "PaperSprite",
                "NiagaraSystem",
                "MediaTexture",
                "CBS_ScriptAsset",
                "BCS_StaffRollDataAsset",
                "DataTable",
                "BCS_DrinkDataAsset",
                "BCS_SkillItemDataAsset",
                "BCS_TipsDataAsset",
            ],
            "bundle_action": "not_added_no_fake_entries",
            "reason": "p53 records real package hashes/paths but these payload graphs are owned by material/flipbook/data/script decoders and have no converted bundle payloads yet.",
            "unblock": "Each owning decoder delivers real converted payloads + fragment entries; then extend delta and re-check the 2.5 GiB budget.",
        },
        {
            "id": "p53_media_player_runtime_source_binding",
            "source_task": "p53",
            "status": "blocked_runtime_binding",
            "count": 4,
            "packages": [
                "/Game/Bacchus/Art/UI/Boot/MP_Boot_Fam",
                "/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill",
                "/Game/Bacchus/Movie/Event/MP_EventScript",
                "/Game/Bacchus/Movie/Logo/MP_Logo",
            ],
            "bundle_action": "not_added_no_fake_entries",
            "reason": "MediaPlayer packages have empty imports; the played movie source is assigned at runtime. The 85 real uniform720 MP4 payloads are already in v1 and unchanged.",
            "unblock": "Recover runtime Kismet/widget property assignments and map them to the existing video/movie_XX entries or add missing sources only if real payloads exist.",
        },
        {
            "id": "p58_dataasset_catalog_extracted_analysis_only",
            "source_task": "p58",
            "status": "extracted_analysis_json_not_bundle_fragment",
            "catalog_counts": {
                "catalog_classes_total": 25,
                "classes_with_extracted_assets": 24,
                "extracted_assets": 235,
                "tables": 3,
                "table_rows": 1384,
                "inventory_bcs_dataasset_assets": 237,
                "schema_only_assets": 2,
            },
            "bundle_action": "not_added_no_fragment",
            "reason": "The 235 DataAssets and 3 tables exist as extracted analysis JSON under analysis/gameplay/extracted; x05/x06 fragments on main are unchanged and no new dg.asset-fragment/1 was delivered.",
            "unblock": "If gameplay runtime needs additional serialized assets, the owning task must emit a real committed fragment plus converted payloads/hashes; do not synthesize entries from catalog summaries.",
        },
        {
            "id": "p59_audit_no_new_bundle_payloads",
            "source_task": "p59",
            "status": "no_new_bundle_payloads",
            "audit": "analysis/asset_gap_audit.json",
            "finding": "T_SRS_G_NoGradient is a real shipped texture already present in v1 at entry index 1371.",
            "existing_v1_entry": {
                "index": 1371,
                "path": "textures/fab/stylizedrenderingsystem/textures/gradients/t_srs_g_nogradient",
                "type": "texture",
                "format": "bgra8",
                "pack": "textures",
                "size": 4092,
                "raw_size": 4092,
                "codec": "none",
                "sha256": "aa42d1223310c839aafe27a1ef5709396349d0f6abbe4a4b3c5d991ee293dbb0",
            },
            "bundle_action": "already_present_no_delta",
            "unblock": "None for bundle v2; runtime material bindings remain a renderer task.",
        },
        {
            "id": "p57_scene3d_inventory_pending",
            "source_task": "p57",
            "status": "pending_upstream_inventory",
            "observed": "p57 claimed by agent-30 (progress 5); only origin/claims/p57 visible, no delivered scene3d_inventory.json or extra 3D/material payload fragment.",
            "bundle_action": "not_added_until_real_inventory_and_payloads",
            "budget_impact_warning": "Anchored v2 headroom is 121,164,769 B (95,600,609 B even at the rule-only ui maximum). Any new 3D/material/texture/audio payloads beyond that require a new plan and budget decision; do not silently exceed 2.5 GiB or 2 GiB packs.",
            "unblock": "p57 owner delivers real converted payloads, hashes and fragment entries; p84 owner folds them into a v2.1 delta with measured sizes before p30 final build if materially incomplete.",
        },
    ]


def _inputs_list() -> list[dict[str, Any]]:
    paths = [
        "docs/ps4/asset_manifest.schema.json",
        "docs/ui/font_atlas.md",
        "tools/assets/build_manifest.py",
        "tools/assets/build_game_bundle.py",
        "tools/assets/dgpack.py",
        "tools/ps4/validate_asset_manifest.py",
        "analysis/bundle/manifest.json",
        "analysis/bundle/bundle_lock.json",
        "analysis/bundle/budget_report.json",
        "analysis/bundle/sha256_index.json",
        "analysis/bundle/SHA256SUMS",
        "analysis/fonts/font_atlas_fragment.json",
        "analysis/fonts/font_atlas_manifest.json",
        "analysis/config/config_fragment.json",
        "analysis/audio/audio_fragment.json",
        "data/gameplay/audio_metadata.json",
    ]
    paths += [rel for _, rel in FRAGMENT_REGISTRY]
    cfg_doc, _ = _read_json(CONFIG_FRAGMENT)
    paths += [entry["source"] for entry in cfg_doc["entries"]]
    unique = sorted(set(paths))
    return [_file_info(p) for p in unique]


def build_plan() -> tuple[dict[str, Any], bytes]:
    baseline = _validate_baseline()
    manifest = baseline["manifest"]
    lock = baseline["lock"]
    config = _validate_config(manifest)
    font_atlas = _validate_font_atlas()
    audio = _validate_audio_loop_patch(manifest)
    drift = _fragment_drift(baseline, config["resolved_sizes"])
    core_data = _project_core_and_data(manifest, config, font_atlas)
    ui_proj = _project_ui_pack(manifest, font_atlas)
    overlay_bytes = audio.pop("_overlay_bytes")

    # Verify anchored x13 values are still documented in the source document.
    x13_doc = (REPO_ROOT / "docs/ui/font_atlas.md").read_text(encoding="utf-8")
    for token in ("18,806,322", X13_ISOLATED_UI_SHA, "1,071,581", X13_ISOLATED_DATA_SHA):
        if token not in x13_doc:
            raise PlanError(f"docs/ui/font_atlas.md lost recorded x13 evidence token: {token}")

    manifest_by_path = {e["path"]: e for e in manifest["entries"]}
    v1_types = Counter(e["type"] for e in manifest["entries"])
    v1_codecs = Counter(e["codec"] for e in manifest["entries"])
    v1_residencies = Counter(e["residency"] for e in manifest["entries"])
    v1_packs = {p["id"]: p for p in manifest["packs"]}

    additions = copy.deepcopy(font_atlas["pages"]) + [copy.deepcopy(font_atlas["data_entry"])]
    additions_by_pack = Counter(a["pack"] for a in additions)
    additions_by_type = Counter(a["type"] for a in additions)
    v2_types = v1_types + additions_by_type
    v2_codecs = v1_codecs + Counter(a["codec"] for a in additions)
    # Config updates keep codecs unchanged; verify no silent codec count drift.
    for upd in config["updates"]:
        if upd["old"]["codec"] != upd["new"]["codec"]:
            v2_codecs[upd["old"]["codec"]] -= 1
            v2_codecs[upd["new"]["codec"]] += 1
    v2_codecs = Counter({k: v for k, v in v2_codecs.items() if v})
    v2_types = Counter({k: v for k, v in v2_types.items() if v})
    v1_total_entries = len(manifest["entries"])
    v2_total_entries = v1_total_entries + len(additions)
    if v2_total_entries != 2681:
        raise PlanError(f"v2 entry count invariant failed: {v2_total_entries}")

    # Pack projection rows.
    pack_projection: list[dict[str, Any]] = []
    new_pack_bytes: dict[str, int] = {}
    for pack in manifest["packs"]:
        pid = pack["id"]
        old_entries = sum(1 for e in manifest["entries"] if e.get("storage") == "pack" and e.get("pack") == pid)
        old_zlib = sum(1 for e in manifest["entries"] if e.get("storage") == "pack" and e.get("pack") == pid and e["codec"] == "zlib")
        old_none = old_entries - old_zlib
        if pid == "core":
            new_b = core_data["pack_bytes"]["core"]
            basis = "exact: recomputed dgpack layout from committed data/config payloads (codec none, sizes/sha256 verified)"
            new_zlib, new_none = old_zlib, old_none
        elif pid == "data":
            new_b = core_data["pack_bytes"]["data"]
            basis = "exact: recomputed dgpack layout from committed config + font_atlas_manifest payloads (zlib level 6 verified)"
            new_zlib, new_none = old_zlib + 1, old_none
        elif pid == "ui":
            new_b = ui_proj["projected_bytes_anchored"]
            basis = "anchored: v1 ui pack + x13 recorded isolated verified builder output (18,806,322 B) and index/padding shift; rule-only bounds also recorded"
            new_zlib, new_none = old_zlib + 47, old_none
        else:
            new_b = pack["bytes"]
            basis = "unchanged from v1 manifest"
            new_zlib, new_none = old_zlib, old_none
        new_entries = old_entries + additions_by_pack.get(pid, 0)
        if new_zlib + new_none != new_entries:
            raise PlanError(f"pack {pid} codec count invariant failed")
        new_pack_bytes[pid] = new_b
        pack_projection.append(
            {
                "id": pid,
                "priority": pack["priority"],
                "kind": pack["kind"],
                "entries_v1": old_entries,
                "entries_v2": new_entries,
                "zlib_entries_v1": old_zlib,
                "zlib_entries_v2": new_zlib,
                "stored_entries_v1": old_none,
                "stored_entries_v2": new_none,
                "bytes_v1": pack["bytes"],
                "bytes_v2": new_b,
                "delta_bytes": new_b - pack["bytes"],
                "sha256_v1": pack["sha256"],
                "sha256_v2": pack["sha256"] if new_b == pack["bytes"] else None,
                "sha256_v2_status": "unchanged_from_v1" if new_b == pack["bytes"] else "determined_by_p30_build_not_guessed",
                "layout_rule": "pack_alignment=max(entry.align); index=16+48*n+sum(len(path)); entries packed in path-ASCII order with align_up(offset,max_align)",
                "basis": basis,
                "within_2gib": new_b < MAX_PACK_BYTES,
                "within_split_threshold_1_5gib": new_b <= SPLIT_THRESHOLD,
            }
        )
    pack_bytes_v1 = sum(p["bytes"] for p in manifest["packs"])
    pack_bytes_v2 = sum(new_pack_bytes.values())
    pack_bytes_delta = pack_bytes_v2 - pack_bytes_v1
    loose_entries = [e for e in manifest["entries"] if e.get("storage") == "loose"]
    loose_bytes_v1 = sum(e["size"] for e in loose_entries)
    loose_bytes_v2 = loose_bytes_v1
    total_bytes_v1 = pack_bytes_v1 + loose_bytes_v1
    total_bytes_v2 = pack_bytes_v2 + loose_bytes_v2
    total_delta = total_bytes_v2 - total_bytes_v1
    headroom_v2 = BUDGET_BYTES - total_bytes_v2
    if total_bytes_v2 > BUDGET_BYTES:
        raise PlanError("anchored v2 projection exceeds budget")
    if total_bytes_v1 != baseline["computed_totals"]["total_bytes"]:
        raise PlanError("v1 total arithmetic mismatch")

    # Rule-only bounds replace only the ui pack contribution.
    ui_min, ui_max = ui_proj["rule_only_bytes_bounds"]
    pack_min = pack_bytes_v2 - ui_proj["projected_bytes_anchored"] + ui_min
    pack_max = pack_bytes_v2 - ui_proj["projected_bytes_anchored"] + ui_max
    total_min = pack_min + loose_bytes_v2
    total_max = pack_max + loose_bytes_v2
    if not (total_min <= total_bytes_v2 <= total_max and total_max <= BUDGET_BYTES):
        raise PlanError("rule-only budget bounds invariant failed")

    # Split policy (build_manifest pack splitting + p66 release parts).
    largest_pack_old = max(manifest["packs"], key=lambda p: p["bytes"])
    largest_pack_new = max(pack_projection, key=lambda p: p["bytes_v2"])
    if largest_pack_new["bytes_v2"] > SPLIT_THRESHOLD:
        raise PlanError("pack requires splitting; plan currently assumes 10 packs")
    split_info = {
        "bundle_pack_split": {
            "policy": "build_manifest.plan_packs splits a pack when estimated stored entry bytes + align + 48 + len(path) + 16 exceed threshold; MAX_PACK_BYTES is the hard schema cap; MAX_PACKS=64.",
            "split_threshold_bytes": SPLIT_THRESHOLD,
            "max_pack_bytes": MAX_PACK_BYTES,
            "max_packs": MAX_PACKS,
            "largest_pack_v1": {"id": largest_pack_old["id"], "bytes": largest_pack_old["bytes"]},
            "largest_pack_v2": {"id": largest_pack_new["id"], "bytes": largest_pack_new["bytes_v2"]},
            "ui_rule_max_bytes": ui_max,
            "pack_splits_required": False,
            "planned_pack_count": len(pack_projection),
        },
        "release_parts": {
            "tool": "scripts/ps4/release_split.py (p66)",
            "tool_commit": "3cef87212ba3789496efa2f8ed0afff81c927991",
            "default_chunk_bytes": RELEASE_CHUNK_BYTES,
            "hard_cap_bytes": RELEASE_HARD_CAP_BYTES,
            "hard_cap_margin_bytes": RELEASE_HARD_CAP_BYTES - RELEASE_CHUNK_BYTES,
            "part_count_formula": "ceil(measured_pkg_bytes / chunk_bytes), with chunk_bytes strictly < 2,147,483,648; earlier parts are chunk_bytes, last is remainder",
            "bundle_total_bytes_anchored": total_bytes_v2,
            "bundle_total_bytes_rule_max": total_max,
            "bundle_exceeds_single_default_chunk": total_bytes_v2 > RELEASE_CHUNK_BYTES,
            "minimum_parts_for_bundle_bytes_alone": (total_bytes_v2 + RELEASE_CHUNK_BYTES - 1) // RELEASE_CHUNK_BYTES,
            "two_part_capacity_bytes": 2 * RELEASE_CHUNK_BYTES,
            "final_part_count": "not_asserted_here; p30 measures final PKG bytes and release_split.py records the actual part_count (>=2 for this bundle)",
            "note": "This plan publishes no release and does not claim a final PKG size or part count.",
        },
    }

    input_docs = [
        {
            "id": "x13_font_atlas_fragment",
            "path": FONT_ATLAS_FRAGMENT,
            "bytes": font_atlas["fragment"]["bytes"],
            "sha256": font_atlas["fragment"]["sha256"],
            "entries": 48,
            "source_root": font_atlas["fragment"]["source_root"],
            "required_cache_payloads": font_atlas["required_cache_payloads"],
        },
        {
            "id": "x13_font_atlas_manifest",
            "path": FONT_ATLAS_MANIFEST,
            "bytes": font_atlas["manifest"]["bytes"],
            "sha256": font_atlas["manifest"]["sha256"],
            "schema": font_atlas["manifest"]["schema"],
        },
        {
            "id": "x11_config_fragment",
            "path": CONFIG_FRAGMENT,
            "bytes": config["fragment"]["bytes"],
            "sha256": config["fragment"]["sha256"],
            "entries": 5,
        },
        {
            "id": "x02_audio_fragment",
            "path": AUDIO_FRAGMENT,
            "bytes": audio["fragment"]["bytes"],
            "sha256": audio["fragment"]["sha256"],
            "entries": 890,
        },
        {
            "id": "audio_metadata",
            "path": AUDIO_METADATA,
            "bytes": audio["metadata"]["bytes"],
            "sha256": audio["metadata"]["sha256"],
            "cues": audio["metadata"]["cues"],
            "looping_true": audio["metadata"]["looping_true"],
        },
    ]

    overlay = audio["overlay"]
    overlay["emit_command"] = "python tools/assets/bundle_v2_plan.py --emit-overlay build/assets/v2_overlay"
    overlay["build_flag"] = "--fragment-overlay build/assets/v2_overlay"
    commands = {
        "verify_plan": "python tools/assets/bundle_v2_plan.py --check",
        "verify_v1_manifest": "python tools/ps4/validate_asset_manifest.py analysis/bundle/manifest.json --no-jsonschema",
        "verify_x13_atlas": "python tools/assets/bake_font_atlas.py --check --json",
        "emit_overlay": "python tools/assets/bundle_v2_plan.py --emit-overlay build/assets/v2_overlay",
        "build_v2": (
            "python tools/assets/build_game_bundle.py "
            "--out build/assets/bundle_uniform720 "
            "--build-id game-bundle-v2 "
            "--generated-utc 2026-01-01T00:00:00Z "
            "--video-variant uniform720 "
            "--fragment-overlay build/assets/v2_overlay "
            "--extra-fragment analysis/fonts/font_atlas_fragment.json "
            "--check-determinism --json"
        ),
        "validate_candidate_payloads": (
            "python tools/ps4/validate_asset_manifest.py "
            "build/assets/bundle_uniform720/manifest.json "
            "--root build/assets/bundle_uniform720 --verify-payloads"
        ),
        "p66_reference_create": (
            "python scripts/ps4/bundle_reference.py create "
            "--bundle-dir build/assets/bundle_uniform720 "
            "--out analysis/bundle_v2 "
            "--label bundle-uniform720-v2 "
            "--generated-utc 2026-01-01T00:00:00Z"
        ),
        "p66_reference_verify": "python scripts/ps4/bundle_reference.py verify --reference-dir analysis/bundle_v2",
        "p66_package_full": (
            "python scripts/ps4/package_full.py --mode full "
            "--bundle-dir build/assets/bundle_uniform720 "
            "--reference-dir analysis/bundle_v2 "
            "--elf out/drunken_goddess.elf --out out "
            "--shader-dir build/assets/shaders "
            "--prepared-movies-manifest build/assets/prepared_movies_manifest.json"
        ),
        "p66_release_split": (
            "python scripts/ps4/release_split.py split "
            "--pkg out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg "
            "--report out/package-report.json --build-info out/build-info.txt "
            "--reproduce out/reproduce.sh --out out/release"
        ),
    }

    plan: dict[str, Any] = {
        "schema": PLAN_SCHEMA,
        "plan_version": PLAN_VERSION,
        "generator": GENERATOR,
        "plan_date": PLAN_DATE,
        "base_main_commit": BASE_MAIN_COMMIT,
        "purpose": "Plan and deterministically verify the wave-5 real-port bundle v2 rebuild without fabricating payloads or publishing a release.",
        "status": "PLAN_ONLY_NO_PAYLOAD_BUILD_ON_THIS_VM",
        "no_release_claim": True,
        "inputs": _inputs_list(),
        "input_documents": input_docs,
        "baseline": {
            "label": "bundle-uniform720-v1",
            "build_id": manifest["build_id"],
            "generated_utc": manifest["generated_utc"],
            "manifest": {
                "path": META_FILES["manifest"],
                **baseline["file_meta"]["manifest"],
                "schema": manifest["schema"],
                "build_id": manifest["build_id"],
                "generated_utc": manifest["generated_utc"],
                "entries": len(manifest["entries"]),
                "packs": len(manifest["packs"]),
                "loose": len(loose_entries),
            },
            "lock": {"path": META_FILES["lock"], **baseline["file_meta"]["lock"]},
            "budget_report": {"path": META_FILES["budget"], **baseline["file_meta"]["budget"]},
            "sha256_index": {"path": META_FILES["sha256_index"], **baseline["file_meta"]["sha256_index"]},
            "sha256sums": {"path": META_FILES["sha256sums"], **baseline["file_meta"]["sha256sums"]},
            "sha256_index_file_count": len(baseline["index"]["files"]),
            "validator": {
                "command": "python tools/ps4/validate_asset_manifest.py analysis/bundle/manifest.json --no-jsonschema",
                "builtin_schema_errors": 0,
                "semantic_errors": 0,
                "jsonschema": baseline["validator_state"],
                "payloads_verified": False,
                "note": "Schema+semantics and metadata/layout consistency are reverified here from committed files; pack payload bytes are not committed on this VM.",
            },
            "canonical_pack_order": True,
            "canonical_entry_order": True,
            "pack_layout_check": {
                "packs_checked": len(baseline["pack_layouts"]),
                "packs_matching_recomputed_layout": sum(1 for p in baseline["pack_layouts"] if p["matches"]),
                "details": baseline["pack_layouts"],
            },
            "lock_consistency": True,
            "budget_report_consistency": True,
            "sha256_index_consistency": True,
            "sha256sums_consistency": True,
            "totals": {
                "entries_total": len(manifest["entries"]),
                "entries_packed": baseline["computed_totals"]["entries_packed"],
                "entries_loose": len(loose_entries),
                "packs": len(manifest["packs"]),
                "pack_bytes": pack_bytes_v1,
                "loose_bytes": loose_bytes_v1,
                "total_bytes": total_bytes_v1,
                "budget_bytes": BUDGET_BYTES,
                "headroom_bytes": BUDGET_BYTES - total_bytes_v1,
                "budget_compliant": total_bytes_v1 <= BUDGET_BYTES,
                "percent_of_budget": round(total_bytes_v1 / BUDGET_BYTES * 100, 4),
            },
            "entry_summary": {
                "by_type": dict(sorted(v1_types.items())),
                "by_codec": dict(sorted(v1_codecs.items())),
                "by_residency": dict(sorted(v1_residencies.items())),
            },
            "packs": baseline["pack_summary"],
            "fragment_drift": drift,
        },
        "policies": {
            "build_id_v2": BUILD_ID_V2,
            "generated_utc_v2": GENERATED_UTC_V2,
            "video_variant": VIDEO_VARIANT,
            "videos": "Keep all 85 uniform720 loose MP4 entries unchanged from v1 (118,386,369 B total); do not switch to the action video policy.",
            "budget_bytes": BUDGET_BYTES,
            "budget_gib": 2.5,
            "max_pack_bytes": MAX_PACK_BYTES,
            "max_packs": MAX_PACKS,
            "split_threshold_bytes": SPLIT_THRESHOLD,
            "zlib_level": ZLIB_LEVEL,
            "zlib_parameters": "zlib.compressobj(6, DEFLATED, wbits=15, memLevel=8, Z_DEFAULT_STRATEGY)",
            "zlib_acceptance_rule": "explicit/auto zlib accepted only for eligible residency/type when compressed_len >= 1, compressed_len < raw_size and compressed_len*10 <= raw_size*9 (>=10% saving)",
            "pack_classification": "resident->core; texture textures/ui|ui->ui else textures; audio audio/bgm->audio_bgm, audio/voice->audio_voice, audio/se->audio_se else audio; data->data; font->fonts; shader->shaders; raw->misc",
            "alignment_policy": {"min_entry_alignment": 16, "gpu_direct_texture": 256, "audio": 256, "video": 4096, "linux_block": 4096, "page_alignment": 4096},
            "dgpack_constants": {"header_size": DG_HEADER_SIZE, "index_header_size": DG_INDEX_HEADER_SIZE, "entry_record_size": DG_ENTRY_SIZE},
            "canonical_pack_order": "(priority, id) ascending",
            "canonical_entry_order": "(priority, residency rank resident/preload/ondemand/stream, type rank texture/audio/video/data/font/shader/raw, path ASCII) ascending",
            "dgpack_entry_order": "path ASCII ascending within each pack",
            "determinism": "Fixed build_id game-bundle-v2 and generated_utc 2026-01-01T00:00:00Z; --check-determinism rebuild required; metadata hashes are byte-identical only after p30 builds packs from identical cache payloads.",
            "loose_video_entry_fields": "path,type,format,storage=loose,size,raw_size,codec=none,align=4096,residency=ondemand,priority=128,sha256,meta",
        },
        "delta": {
            "summary": {
                "additions": len(additions),
                "additions_by_pack": dict(sorted(additions_by_pack.items())),
                "additions_by_type": dict(sorted(additions_by_type.items())),
                "additions_raw_bytes": sum(a["raw_size"] for a in additions),
                "updates": len(config["updates"]),
                "meta_patches": len(audio["patches"]),
                "removals": 0,
                "entries_exactly_unchanged": v1_total_entries - len(config["updates"]) - len(audio["patches"]),
                "v1_entries": v1_total_entries,
                "v2_entries": v2_total_entries,
                "packed_v1": baseline["computed_totals"]["entries_packed"],
                "packed_v2": baseline["computed_totals"]["entries_packed"] + len(additions),
                "loose_v1": len(loose_entries),
                "loose_v2": len(loose_entries),
                "by_type_v1": dict(sorted(v1_types.items())),
                "by_type_v2": dict(sorted(v2_types.items())),
                "by_codec_v1": dict(sorted(v1_codecs.items())),
                "by_codec_v2": dict(sorted(v2_codecs.items())),
            },
            "additions": additions,
            "updates": config["updates"],
            "meta_patches": audio["patches"],
            "config_unchanged": config["unchanged"],
            "config_zlib_audit": config["zlib_audit"],
            "removals": [],
            "exclusions": [
                {
                    "id": "p56_editor_ui_wavs",
                    "source_task": "p56",
                    "status": "excluded_not_game_audio",
                    "count": 8,
                    "names": EDITOR_UI_WAVS,
                    "raw_bytes": 1521924,
                    "reason": "Engine VREditor-only WAVs flagged in_game_audio=false; never add to bundle or cue resolution.",
                    "bundle_action": "excluded",
                },
                {
                    "id": "x10_action_video_policy",
                    "status": "not_selected",
                    "reason": "v1 and v2 use uniform720 (85 MP4, 118,386,369 B). The alternative action policy is 376,766,973 B and would exceed the 2.5 GiB budget.",
                    "bundle_action": "not_used",
                },
            ],
            "blocked": _blockers(),
            "upstream_evidence": _upstream_evidence(),
        },
        "projection": {
            "entries": {
                "v1_total": v1_total_entries,
                "added": len(additions),
                "removed": 0,
                "v2_total": v2_total_entries,
                "v1_packed": baseline["computed_totals"]["entries_packed"],
                "v2_packed": baseline["computed_totals"]["entries_packed"] + len(additions),
                "v1_loose": len(loose_entries),
                "v2_loose": len(loose_entries),
                "v1_by_type": dict(sorted(v1_types.items())),
                "v2_by_type": dict(sorted(v2_types.items())),
                "v1_by_codec": dict(sorted(v1_codecs.items())),
                "v2_by_codec": dict(sorted(v2_codecs.items())),
            },
            "packs": pack_projection,
            "pack_bytes": {"v1": pack_bytes_v1, "v2_anchored": pack_bytes_v2, "delta": pack_bytes_delta},
            "loose_bytes": {"v1": loose_bytes_v1, "v2": loose_bytes_v2, "delta": 0},
            "total_bytes": {"v1": total_bytes_v1, "v2_anchored": total_bytes_v2, "delta": total_delta},
            "budget": {
                "budget_bytes": BUDGET_BYTES,
                "headroom_bytes": headroom_v2,
                "percent_of_budget": round(total_bytes_v2 / BUDGET_BYTES * 100, 4),
                "budget_compliant": total_bytes_v2 <= BUDGET_BYTES,
                "basis": "anchored projection (exact core/data + x13 recorded isolated ui output)",
            },
            "rule_only_bounds": {
                "description": "Independent bounds if ui page compressed payloads differed: each R8 page is 1,048,576 B; explicit zlib requires compressed 1..943,718 B with 256-byte alignment between pages. All other pack bytes are exact/unchanged.",
                "ui_bytes": [ui_min, ui_max],
                "pack_bytes": [pack_min, pack_max],
                "total_bytes": [total_min, total_max],
                "headroom_bytes_min": BUDGET_BYTES - total_max,
                "budget_compliant_at_max": total_max <= BUDGET_BYTES,
            },
            "core_data_layouts": core_data["layouts"],
            "ui_projection": ui_proj,
            "split": split_info,
            "expected_reference_handoff": {
                "label": "bundle-uniform720-v2",
                "reference_dir": "analysis/bundle_v2",
                "build_id": BUILD_ID_V2,
                "generated_utc": GENERATED_UTC_V2,
                "metadata_files": ["manifest.json", "bundle_lock.json", "sha256_index.json", "SHA256SUMS"],
                "counts": {"packs": 10, "entries": 2681, "loose_entries": 85},
                "anchored_totals": {"pack_bytes": pack_bytes_v2, "loose_bytes": loose_bytes_v2, "total_bytes": total_bytes_v2},
                "note": "Reference metadata is created by p66 bundle_reference.py after p30 builds the candidate; no metadata hash is predicted here. package_full.py requires candidate == reference build_id, metadata hashes, counts and totals.",
            },
        },
        "overlay": overlay,
        "commands": commands,
        "prerequisites": {
            "p30": [
                "Original cache restored/available (C:/dgps4-cache) with x01-x11 payload roots declared by their fragments.",
                "x13 cache pages at C:/dgps4-cache/analysis/fonts/atlas/font_atlas_000.r8 .. font_atlas_046.r8 plus atlas/font_atlas_manifest.json byte-identical to the committed metrics manifest; verify with bake_font_atlas.py --check --json.",
                "Run --emit-overlay build/assets/v2_overlay before build_game_bundle.py.",
                "Install optional jsonschema Python package if full Draft 2020-12 validation is desired; validator otherwise reports builtin-only.",
            ],
            "p66": [
                "p66 branch origin/agent-31/p66 (commit 3cef8721...) must be merged to main so scripts/ps4/bundle_reference.py and release_split.py exist.",
                "After p30's validated candidate build, run bundle_reference.py create/verify, then package_full.py; commit only the small analysis/bundle_v2 metadata files.",
                "After package_full.py succeeds, run release_split.py split; default chunk 1,992,294,400 B guarantees every part is strictly < 2,147,483,648 B. Actual part count is recorded by the tool.",
            ],
            "no_release": "No release, PKG, part count or candidate pack hash is claimed by this plan.",
        },
    }
    return plan, overlay_bytes


EXPECTED_OVERLAY_BYTES = 509100
EXPECTED_OVERLAY_SHA256 = "002a1f52d32f5721a4206d771f04b0b3eaff4c8e80314a74d294c9319fc34d2e"


def _fmt_int(n: Any) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


def _md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        out.append("| " + " | ".join(str(c) for c in row) + " |")
    return out


def _markdown_bytes(plan: dict[str, Any]) -> bytes:
    b = plan["baseline"]
    p = plan["projection"]
    d = plan["delta"]
    ui = p["ui_projection"]
    bounds = p["rule_only_bounds"]
    split = p["split"]
    lines: list[str] = []
    a = lines.append
    a("# Bundle v2 rebuild plan (wave 5, uniform720)")
    a("")
    a(f"- Status: `{plan['status']}`")
    a(f"- Schema: `{plan['schema']}` v{plan['plan_version']} — generated by `{plan['generator']}`")
    a(f"- Plan date: {plan['plan_date']}; base `origin/main` commit: `{plan['base_main_commit']}`")
    a("- No release, PKG, candidate pack hash, or final release part count is claimed here. The x13 R8 font-atlas page payloads are cache-only and absent from this VM, so this document is a deterministic plan/simulation over committed evidence; p30 performs the real build on a VM with the cache.")
    a("")
    a("## Purpose and scope")
    a("")
    a(plan["purpose"])
    a("")
    a("The plan validates the committed `bundle-uniform720-v1` metadata against the real builder rules, identifies the exact v2 delta, projects pack/total bytes against the 2.5 GiB budget, and specifies the p30 build + p66 reference/package/split contract. It never fabricates hashes, payload sizes, or release artifacts.")
    a("")
    a("## Inputs")
    a("")
    rows = []
    for item in plan["input_documents"]:
        rows.append([f"`{item['path']}`", _fmt_int(item["bytes"]), f"`{item['sha256']}`"])
    lines += _md_table(["Document", "Bytes", "SHA-256"], rows)
    a("")
    a(f"The committed baseline metadata is listed in `inputs` ({len(plan['inputs'])} files with exact sizes/SHA-256 in the JSON plan), including all 11 registry fragments, all 5 config payload JSON files, the manifest schema, and the builder/validator tools.")
    a("")
    a("## Baseline v1 verification (committed metadata)")
    a("")
    mf = b["manifest"]
    a(f"- Manifest `{mf['path']}`: {_fmt_int(mf['bytes'])} B, SHA-256 `{mf['sha256']}`; build_id `{mf['build_id']}`, generated_utc `{mf['generated_utc']}`; {mf['entries']} entries, {mf['packs']} packs, {mf['loose']} loose.")
    a(f"- Lock `{b['lock']['path']}`: {_fmt_int(b['lock']['bytes'])} B, SHA-256 `{b['lock']['sha256']}`.")
    a(f"- Budget report `{b['budget_report']['path']}`: {_fmt_int(b['budget_report']['bytes'])} B, SHA-256 `{b['budget_report']['sha256']}`.")
    a(f"- SHA-256 index `{b['sha256_index']['path']}`: {_fmt_int(b['sha256_index']['bytes'])} B, SHA-256 `{b['sha256_index']['sha256']}`; {b['sha256_index_file_count']} files (manifest + 10 packs + 85 loose).")
    a(f"- `{b['sha256sums']['path']}`: {_fmt_int(b['sha256sums']['bytes'])} B, SHA-256 `{b['sha256sums']['sha256']}`.")
    a(f"- Validator: builtin schema errors {b['validator']['builtin_schema_errors']}, semantic errors {b['validator']['semantic_errors']}, jsonschema {b['validator']['jsonschema']}. `--verify-payloads` is not run here because pack payloads are not committed on this VM.")
    a(f"- Canonical order: packs (priority, id) = {b['canonical_pack_order']}; entries (priority, residency rank, type rank, path ASCII) = {b['canonical_entry_order']}.")
    a(f"- Recalculated dgpack layouts: {b['pack_layout_check']['packs_matching_recomputed_layout']}/{b['pack_layout_check']['packs_checked']} packs match manifest bytes and every entry offset (header 64 B, index `16 + 48*n + sum(len(path))`, pack alignment `max(entry.align)`, entries sorted by ASCII path, `align_up` per offset).")
    a(f"- Cross-checks: lock consistency = {b['lock_consistency']}; budget report consistency = {b['budget_report_consistency']}; sha256_index consistency = {b['sha256_index_consistency']}; SHA256SUMS consistency = {b['sha256sums_consistency']}.")
    bt = b["totals"]
    a(f"- v1 totals: {bt['entries_total']} entries ({bt['entries_packed']} packed + {bt['entries_loose']} loose), {bt['packs']} packs; pack bytes {_fmt_int(bt['pack_bytes'])} + loose bytes {_fmt_int(bt['loose_bytes'])} = **{_fmt_int(bt['total_bytes'])} B** ({bt['percent_of_budget']}% of {_fmt_int(bt['budget_bytes'])} B budget); headroom {_fmt_int(bt['headroom_bytes'])} B.")
    es = b["entry_summary"]
    a(f"- v1 entries by type: `{es['by_type']}`; by codec: `{es['by_codec']}`; by residency: `{es['by_residency']}`.")
    a("")
    a("| Pack | Priority | Entries v1 | Stored / zlib v1 | Bytes v1 | SHA-256 v1 | Layout match |")
    a("| --- | ---: | ---: | --- | ---: | --- | --- |")
    pl_by_id = {x["id"]: x for x in b["pack_layout_check"]["details"]}
    for pack in b["packs"]:
        pl = pl_by_id[pack["id"]]
        a(f"| `{pack['id']}` | {pack['priority']} | {pack['entries']} | {pack['stored_entries']} / {pack['zlib_entries']} | {_fmt_int(pack['bytes'])} | `{pack['sha256']}` | {pl['matches']} |")
    a("")
    a("### Registry fragment drift vs v1 manifest/lock")
    a("")
    a("Current committed fragments were compared entry-by-entry with the v1 manifest. Fields omitted by a fragment (payload-derived `raw_size`/`sha256`, to be resolved by the builder) are not treated as diffs; config entries are additionally resolved from the actual committed JSON payloads.")
    a("")
    a("| Fragment | File | Bytes | SHA-256 | Matches v1 lock | Entries w/ diffs | Diff fields |")
    a("| --- | --- | ---: | --- | --- | ---: | --- |")
    for fr in b["fragment_drift"]:
        fields = ", ".join(f"{k}={v}" for k, v in fr["diff_field_counts"].items()) or "none"
        a(f"| {fr['id']} | `{fr['fragment']}` | {_fmt_int(fr['bytes'])} | `{fr['sha256']}` | {fr['matches_v1_lock']} | {fr['entries_with_diffs']} | {fields} |")
    a("")
    x10 = next(f for f in b["fragment_drift"] if f["id"] == "x10")
    x11 = next(f for f in b["fragment_drift"] if f["id"] == "x11")
    a(f"- x01–x09: all match the v1 lock and the v1 manifest (0 entry diffs).")
    a(f"- x10: {x10['entries']} entries, 0 entry diffs vs v1 (all 85 uniform720 MP4s match). Metadata-only drift: current fragment is {_fmt_int(x10['bytes'])} B SHA-256 `{x10['sha256']}`, while the v1 lock records {_fmt_int(x10['v1_lock']['bytes'])} B SHA-256 `{x10['v1_lock']['sha256']}`; keep the current committed fragment and keep all 85 loose videos unchanged.")
    a(f"- x11: {x11['entries']} entries, 4 changed vs v1 (expected v2 updates), lock metadata differs only because the fragment was refreshed after v1; resolved values are validated against the real committed config JSON files below.")
    a("")
    a("## Exact v2 delta")
    a("")
    ds = d["summary"]
    a(f"Delta summary: **{ds['additions']} additions** ({ds['additions_by_pack']}) = {_fmt_int(ds['additions_raw_bytes'])} raw bytes; **{ds['updates']} updates** (x11 config); **{ds['meta_patches']} metadata patches** (x02 audio loop flags); **{ds['removals']} removals**; {ds['entries_exactly_unchanged']} of {ds['v1_entries']} v1 entries are byte-for-byte unchanged. Entry count {ds['v1_entries']} → **{ds['v2_entries']}** ({ds['packed_v1']} → {ds['packed_v2']} packed, {ds['loose_v2']} loose).")
    a("")
    a("### x13 font-atlas additions (48 entries: 47 UI texture pages + 1 data metrics payload)")
    a("")
    fa = plan["delta"]["additions"]
    data_e = fa[-1]
    x13_in = next(x for x in plan["input_documents"] if x["id"] == "x13_font_atlas_fragment")
    a(f"Source fragment `analysis/fonts/font_atlas_fragment.json` ({_fmt_int(x13_in['bytes'])} B, SHA-256 `{x13_in['sha256']}`), producer x13; declared source_root `{x13_in['source_root']}` with {x13_in['required_cache_payloads']['count']} cache payloads ({_fmt_int(x13_in['required_cache_payloads']['total_raw_bytes'])} raw B). All 48 entries are `dg.asset-fragment/1` entries with explicit real SHA-256; the 47 pages are R8 1024×1024 (1,048,576 B raw each, 256-byte aligned, `gpu_direct`, preload, priority 32, explicit zlib) in pack `ui`, and the metrics payload is `data/ui/font_atlas` (raw {_fmt_int(data_e['raw_size'])} B, SHA-256 `{data_e['sha256']}`, zlib level 6 → {_fmt_int(data_e['stored_size'])} B, align 16, preload, priority 32, codec auto→zlib) in pack `data`.")
    a("")
    a(f"- Page raw total: {_fmt_int(47 * 1048576)} B. Every page SHA-256 matches `analysis/fonts/font_atlas_manifest.json`; page 000 SHA-256 is `{fa[0]['sha256']}`.")
    a(f"- Metrics raw payload is the committed `analysis/fonts/font_atlas_manifest.json` ({_fmt_int(data_e['raw_size'])} B, SHA-256 `{data_e['sha256']}`), byte-identical; recomputed zlib output {_fmt_int(data_e['stored_size'])} B satisfies the `>=10%` saving rule and equals the recorded isolated x13 `data.dgpack` payload size.")
    a("- Recorded verified isolated x13 builder output (`docs/ui/font_atlas.md`, fixed `generated_utc` 2026-12-29T00:00:00Z): `ui.dgpack` 18,806,322 B SHA-256 `65c47ecaadcb9d5af529b52528598e8c7a4e37f511d968d3f2e8ffdbe0a71ac1`; `data.dgpack` 1,071,581 B SHA-256 `4870e3ea696c104e0015840346ef8cfdbf6e93b1efcacfd482e48094d5566a0b`.")
    a("")
    a("| # | Path | Pack | Raw bytes | SHA-256 | Stored bytes / bounds |")
    a("| ---: | --- | --- | ---: | --- | --- |")
    for idx, item in enumerate(fa):
        bounds_s = (
            f"{_fmt_int(item['stored_size'])} (exact)"
            if item["stored_size"] is not None
            else f"[{_fmt_int(item['stored_size_bounds'][0])}, {_fmt_int(item['stored_size_bounds'][1])}] (45%-zlib bound; fixed by isolated output for pack projection)"
        )
        a(f"| {idx} | `{item['path']}` | `{item['pack']}` | {_fmt_int(item['raw_size'])} | `{item['sha256']}` | {bounds_s} |")
    a("")
    a("### x11 config updates (4 of 5 entries; payload sizes/SHA-256 verified against committed `data/config/*.json`)")
    a("")
    a("| Path | Pack | Old stored / raw / codec | New stored / raw / codec | New SHA-256 | New offset | Changed fields |")
    a("| --- | --- | --- | --- | --- | ---: | --- |")
    for upd in d["updates"]:
        o, n = upd["old"], upd["new"]
        a(f"| `{upd['path']}` (`{upd['source']}`) | `{n['pack']}` | {_fmt_int(o['size'])} / {_fmt_int(o['raw_size'])} / {o['codec']} | {_fmt_int(n['size'])} / {_fmt_int(n['raw_size'])} / {n['codec']} | `{n['sha256']}` | {_fmt_int(n['offset'])} | {', '.join(upd['changed_fields'])} |")
    a("")
    u = d["config_unchanged"][0]
    a(f"- Unchanged: `{u['path']}` raw {_fmt_int(u['raw_size'])} B zlib {_fmt_int(u['size'])} B (recomputed {_fmt_int(u['zlib_bytes'])} B, codec `{u['codec']}`, SHA-256 `{u['sha256']}`).")
    a("- zlib parameters verified: `zlib.compressobj(6, DEFLATED, wbits=15, memLevel=8, Z_DEFAULT_STRATEGY)`. Explicit zlib requires compressed ≥1, `< raw`, and `comp*10 <= raw*9`; resident entries force codec `none`; `replay_version` is ondemand data and compresses by 3,480 vs 13,496 B (74.2% saving).")
    a("")
    a("### x02 audio loop metadata patches (p56 authority, 4 entries; payload bytes and manifest sizes unchanged)")
    a("")
    a(f"Authority: `data/gameplay/audio_metadata.json` ({_fmt_int(_input_bytes(plan, 'audio_metadata'))} B) — 890 cues, 37 with `properties.looping=true`. The committed x02 fragment had 33 `meta.loop=true`; exactly 4 cues disagreed and are patched to `true` in a deterministic overlay fragment without touching v1 source:")
    a("")
    a("| Path | Cue | Pack | Stored / raw | Codec | SHA-256 | Old → new meta.loop |")
    a("| --- | --- | --- | --- | --- | --- | --- |")
    for patch in d["meta_patches"]:
        o, n = patch["old"], patch["new"]
        a(f"| `{patch['path']}` | {patch['cue_id']} (`{patch['cue_name']}`) | `{o['pack']}` | {_fmt_int(o['size'])} / {_fmt_int(o['raw_size'])} | {o['codec']} | `{o['sha256']}` | {o['meta.loop']} → {n['meta.loop']} |")
    a("")
    ov = plan["overlay"]
    a(f"- Original x02 fragment: {_fmt_int(_input_bytes(plan, 'x02_audio_fragment'))} B, SHA-256 `{ov['requested_sha256']}` (unchanged in repo).")
    a(f"- Deterministic overlay (`json.dumps(ensure_ascii=False, indent=2) + newline`): **{_fmt_int(ov['bytes'])} B, SHA-256 `{ov['sha256']}`**, {ov['entry_count']} entries, {ov['loop_true_after_patch']} loops true after patch. `--emit-overlay DIR` writes `DIR/analysis/audio/audio_fragment.json`; `--fragment-overlay DIR` picks up `analysis/audio/audio_fragment.json`.")
    a("")
    a("### Exclusions")
    a("")
    ex = d["exclusions"]
    a(f"- p56 EditorUI WAVs: {ex[0]['count']} engine_vreditor-only WAVs ({_fmt_int(ex[0]['raw_bytes'])} B) excluded: " + ", ".join(f"`{n}`" for n in ex[0]["names"]) + ". They are `in_game_audio=false` and never enter the bundle or cue resolution.")
    a(f"- x10 video policy: {ex[1]['reason']}")
    a("")
    a("## v2 projection (no payloads fabricated)")
    a("")
    a("| Pack | Priority | Entries v1→v2 | Codec none/zlib v1→v2 | Bytes v1 | Bytes v2 | Delta | SHA-256 v2 | Basis |")
    a("| --- | ---: | --- | --- | ---: | ---: | ---: | --- | --- |")
    for pk in p["packs"]:
        sha = f"`{pk['sha256_v2']}`" if pk["sha256_v2"] else f"not guessed ({pk['sha256_v2_status']})"
        a(f"| `{pk['id']}` | {pk['priority']} | {pk['entries_v1']}→{pk['entries_v2']} | {pk['stored_entries_v1']}/{pk['zlib_entries_v1']}→{pk['stored_entries_v2']}/{pk['zlib_entries_v2']} | {_fmt_int(pk['bytes_v1'])} | {_fmt_int(pk['bytes_v2'])} | {_fmt_int(pk['delta_bytes'])} | {sha} | {pk['basis']} |")
    a("")
    a("### Core and data exact layouts")
    a("")
    for pid in ("core", "data"):
        lo = p["core_data_layouts"][pid]
        a(f"- `{pid}`: entries {lo['entries_v1']}→{lo['entries_v2']}, pack alignment {lo['pack_alignment']}, index {_fmt_int(lo['index_size_v1'])}→{_fmt_int(lo['index_size_v2'])} B, first entry offset {_fmt_int(lo['first_entry_offset_v1'])}→{_fmt_int(lo['first_entry_offset_v2'])} B, pack bytes {_fmt_int(lo['bytes_v1'])}→**{_fmt_int(lo['bytes_v2'])} B** (delta {_fmt_int(lo['delta_bytes'])} B)." + (f" `data/ui/font_atlas` lands at offset {_fmt_int(lo['font_atlas_offset'])}." if pid == "data" else ""))
    a("")
    a("Exact new offsets from the per-entry layout: `boot_config` " + f"{_fmt_int(next(u['new']['offset'] for u in d['updates'] if u['path']=='data/config/boot_config'))}, `input_map` {_fmt_int(next(u['new']['offset'] for u in d['updates'] if u['path']=='data/config/input_map'))}, `save_schema` {_fmt_int(next(u['new']['offset'] for u in d['updates'] if u['path']=='data/config/save_schema'))}, `replay_version` {_fmt_int(next(u['new']['offset'] for u in d['updates'] if u['path']=='data/config/replay_version'))}, `data/ui/font_atlas` {_fmt_int(data_e['offset'])}." )
    a("")
    a("### UI pack anchored projection and rule-only bounds")
    a("")
    a(f"The 47 pages are inserted into `ui` immediately after `{ui['inserted_after']}` (v1 index {ui['insertion_index_v1']}, before `{ui['inserted_before']}`), adding 47 entries to the {ui['entries_v1']}-entry pack. Index grows {_fmt_int(ui['index_size_v1'])}→{_fmt_int(ui['index_size_v2'])} B (+{ui['index_size_v2']-ui['index_size_v1']:,} B), moving the first entry from offset {_fmt_int(ui['first_entry_offset_v1'])} to {_fmt_int(ui['first_entry_offset_v2'])} (+{_fmt_int(ui['prefix_first_entry_shift_bytes'])} B); the existing {ui['prefix_entries_checked']} prefix entries shift by exactly that amount.")
    v1_insert_offset = ui["block_start_offset_v2"] - ui["prefix_first_entry_shift_bytes"]
    a(f"The page block starts at offset {_fmt_int(ui['block_start_offset_v2'])} in the merged pack (v1 insertion boundary offset {_fmt_int(v1_insert_offset)} + shift {_fmt_int(ui['prefix_first_entry_shift_bytes'])}). The recorded isolated x13 `ui.dgpack` has index {_fmt_int(ui['isolated_x13_index_size'])} B, first entry {_fmt_int(ui['isolated_x13_first_entry_offset'])} B and total {_fmt_int(ui['isolated_x13_pack_bytes_recorded'])} B, fixing the page block span at {_fmt_int(ui['block_span_from_recorded_isolated_pack'])} B; since both packs are 256-byte aligned at block start, the merged span is identical. Adding it rounded up to 256 B ({_fmt_int(ui['block_span_tail_rounded_to_256'])} B) to v1 {_fmt_int(ui['bytes_v1'])} B + {_fmt_int(ui['prefix_first_entry_shift_bytes'])} B gives **{_fmt_int(ui['projected_bytes_anchored'])} B** (delta +{_fmt_int(ui['projected_delta_bytes_anchored'])} B).")
    a(f"Independent rule-only bounds (no recorded pack size assumed): each R8 page compresses to 1..{_fmt_int(ui['rule_only_pages_zlib_bounds'][1])} B (`9/10 * 1,048,576`), with at most 255 B padding after each of 46 inter-page gaps; block span {_fmt_int(ui['rule_only_block_span_bounds'][0])}..{_fmt_int(ui['rule_only_block_span_bounds'][1])} B, so `ui` bytes lie in **[{_fmt_int(ui['rule_only_bytes_bounds'][0])}, {_fmt_int(ui['rule_only_bytes_bounds'][1])}] B**.")
    a("")
    a("### Totals, 2.5 GiB budget, and rule-only worst case")
    a("")
    tb = p["total_bytes"]
    bg = p["budget"]
    a(f"- Pack bytes: {_fmt_int(p['pack_bytes']['v1'])} → **{_fmt_int(p['pack_bytes']['v2_anchored'])}** (delta +{_fmt_int(p['pack_bytes']['delta'])}); loose bytes unchanged at {_fmt_int(p['loose_bytes']['v2'])} (85 uniform720 MP4s, 0 delta).")
    a(f"- Anchored v2 total: **{_fmt_int(tb['v2_anchored'])} B** (delta +{_fmt_int(tb['delta'])}), {bg['percent_of_budget']}% of the {_fmt_int(bg['budget_bytes'])} B (2.5 GiB) budget, **headroom {_fmt_int(bg['headroom_bytes'])} B**, budget compliant = {bg['budget_compliant']}.")
    a(f"- Rule-only bounds: pack bytes [{_fmt_int(bounds['pack_bytes'][0])}, {_fmt_int(bounds['pack_bytes'][1])}], total bytes [{_fmt_int(bounds['total_bytes'][0])}, {_fmt_int(bounds['total_bytes'][1])}], worst-case headroom {_fmt_int(bounds['headroom_bytes_min'])} B, compliant at maximum = {bounds['budget_compliant_at_max']}.")
    a(f"- Entry mix v2: type {ds['by_type_v2']}; codec {ds['by_codec_v2']}.")
    a("")
    a("## Pack split and release part policy (< 2 GiB)")
    a("")
    bs = split["bundle_pack_split"]
    rp = split["release_parts"]
    a(f"- Builder (`build_manifest.plan_packs`): split target {_fmt_int(bs['split_threshold_bytes'])} B (1.5 GiB) on estimated stored entry bytes + alignment + 48 + path-len + 16; hard schema cap {_fmt_int(bs['max_pack_bytes'])} B (2 GiB); max {bs['max_packs']} packs. Largest v1 pack `{bs['largest_pack_v1']['id']}` = {_fmt_int(bs['largest_pack_v1']['bytes'])} B; largest v2 pack `{bs['largest_pack_v2']['id']}` = {_fmt_int(bs['largest_pack_v2']['bytes'])} B (UI rule-only max {_fmt_int(bs['ui_rule_max_bytes'])} B). Pack splits required = **{bs['pack_splits_required']}**; planned pack count {bs['planned_pack_count']}.")
    a(f"- PS4 release split (`scripts/ps4/release_split.py`, p66 commit `{rp['tool_commit']}`): default chunk {_fmt_int(rp['default_chunk_bytes'])} B (1,900 MiB), strictly below the {_fmt_int(rp['hard_cap_bytes'])} B (2 GiB) per-part ceiling with {_fmt_int(rp['hard_cap_margin_bytes'])} B margin. Formula: {rp['part_count_formula']}.")
    a(f"- The v2 bundle bytes alone ({_fmt_int(rp['bundle_total_bytes_anchored'])} B anchored, {_fmt_int(rp['bundle_total_bytes_rule_max'])} B rule max) exceed one default chunk, so the final release needs **at least 2 parts**; 2-part capacity is {_fmt_int(rp['two_part_capacity_bytes'])} B.")
    a(f"- Final part count is **not asserted here**: {rp['final_part_count']}. {rp['note']}")
    a("")
    a("## p30 build and p66 packaging/split handoff")
    a("")
    a("Build (on a VM with the original cache; p30):")
    a("")
    a("```bash")
    a(plan["commands"]["verify_x13_atlas"])
    a(plan["commands"]["emit_overlay"])
    a(plan["commands"]["build_v2"])
    a(plan["commands"]["validate_candidate_payloads"])
    a("```")
    a("")
    a("Packaging (after merging p66 `origin/agent-31/p66` commit `3cef87212ba3789496efa2f8ed0afff81c927991` into main):")
    a("")
    a("```bash")
    a(plan["commands"]["p66_reference_create"])
    a(plan["commands"]["p66_reference_verify"])
    a(plan["commands"]["p66_package_full"])
    a(plan["commands"]["p66_release_split"])
    a("```")
    a("")
    a("Prerequisites and contract details:")
    a("")
    for item in plan["prerequisites"]["p30"]:
        a(f"- p30: {item}")
    for item in plan["prerequisites"]["p66"]:
        a(f"- p66: {item}")
    a(f"- No release claim: {plan['prerequisites']['no_release']}")
    a("")
    a("Expected p66 reference handoff (`analysis/bundle_v2`, metadata-only): " + f"build_id `{p['expected_reference_handoff']['build_id']}`, generated_utc `{p['expected_reference_handoff']['generated_utc']}`, label `{p['expected_reference_handoff']['label']}`, counts `{p['expected_reference_handoff']['counts']}`, anchored totals pack {_fmt_int(p['expected_reference_handoff']['anchored_totals']['pack_bytes'])} / loose {_fmt_int(p['expected_reference_handoff']['anchored_totals']['loose_bytes'])} / total {_fmt_int(p['expected_reference_handoff']['anchored_totals']['total_bytes'])} B. {p['expected_reference_handoff']['note']}")
    a("")
    a("## Blockers and items deliberately not added")
    a("")
    for blk in d["blocked"]:
        a(f"### `{blk['id']}` ({blk['status']})")
        a("")
        for key, val in blk.items():
            if key in ("id", "status"):
                continue
            if isinstance(val, str):
                a(f"- {key}: {val}")
            elif isinstance(val, list):
                a(f"- {key}: " + ", ".join(f"`{v}`" for v in val))
            elif isinstance(val, dict):
                a(f"- {key}: `{json.dumps(val, ensure_ascii=False, sort_keys=True)}`")
        a("")
    a("## Reproduce and verify")
    a("")
    a("```bash")
    a("python tools/assets/bundle_v2_plan.py            # validate inputs + print summary")
    a("python tools/assets/bundle_v2_plan.py --write    # regenerate JSON plan + this document")
    a("python tools/assets/bundle_v2_plan.py --check    # recompute and byte-compare both artifacts + overlay")
    a("python tools/assets/bundle_v2_plan.py --json     # print plan JSON")
    a("python tools/assets/bundle_v2_plan.py --emit-overlay build/assets/v2_overlay")
    a("```")
    a("")
    a("Deterministic artifacts: plan JSON uses sorted keys/indent=2/newline; this Markdown is a pure function of the committed inputs and constants. `--check` verifies both byte-for-byte. Input file list, exact upstream task branch/commit/artifact hashes, and the full 32-package blocker list are in `analysis/bundle/bundle_v2_plan.json`.")
    a("")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _input_bytes(plan: dict[str, Any], doc_id: str) -> int:
    for item in plan.get("input_documents", []):
        if item.get("id") == doc_id:
            return int(item["bytes"])
    return 0


def _verify_derived(plan: dict[str, Any], overlay_bytes: bytes) -> None:
    failures: list[str] = []
    if len(overlay_bytes) != EXPECTED_OVERLAY_BYTES:
        failures.append(f"overlay bytes {len(overlay_bytes)} != expected {EXPECTED_OVERLAY_BYTES}")
    ov_sha = _sha256_bytes(overlay_bytes)
    if ov_sha != EXPECTED_OVERLAY_SHA256:
        failures.append(f"overlay sha256 {ov_sha} != expected {EXPECTED_OVERLAY_SHA256}")
    ov = plan.get("overlay", {})
    if ov.get("bytes") != len(overlay_bytes) or ov.get("sha256") != ov_sha:
        failures.append("plan overlay metadata does not match emitted overlay bytes")
    if plan["delta"]["summary"]["v2_entries"] != 2681:
        failures.append("v2 entry count invariant failed")
    if plan["projection"]["total_bytes"]["v2_anchored"] != 2563189791:
        failures.append("anchored v2 total invariant failed")
    if plan["projection"]["total_bytes"]["v2_anchored"] != (
        plan["projection"]["pack_bytes"]["v2_anchored"] + plan["projection"]["loose_bytes"]["v2"]
    ):
        failures.append("total != pack + loose")
    # Every delta addition is unique and does not collide with a v1 path.
    v1_paths = {e["path"] for e in _read_json(META_FILES["manifest"])[0]["entries"]}
    add_paths = [a["path"] for a in plan["delta"]["additions"]]
    if len(set(add_paths)) != len(add_paths):
        failures.append("duplicate addition paths")
    if v1_paths & set(add_paths):
        failures.append("addition path collides with v1 entry")
    if failures:
        raise PlanError("plan invariants failed:\n  - " + "\n  - ".join(failures))


def _emit_overlay(plan: dict[str, Any], overlay_bytes: bytes, out_dir: Path) -> Path:
    out_path = out_dir / "analysis" / "audio" / "audio_fragment.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        existing = out_path.read_bytes()
        if existing != overlay_bytes:
            raise PlanError(
                f"refusing to overwrite different overlay at {out_path} "
                f"(existing sha256 {_sha256_bytes(existing)})"
            )
    else:
        out_path.write_bytes(overlay_bytes)
    if out_path.read_bytes() != overlay_bytes:
        raise PlanError(f"overlay write verification failed for {out_path}")
    return out_path


def _summary(plan: dict[str, Any], overlay_bytes: bytes) -> str:
    b = plan["baseline"]
    p = plan["projection"]
    d = plan["delta"]
    return "\n".join(
        [
            "bundle_v2_plan: OK",
            f"  status: {plan['status']}",
            f"  baseline: manifest {b['manifest']['bytes']} B entries={b['totals']['entries_total']} packs={b['totals']['packs']} layouts={b['pack_layout_check']['packs_matching_recomputed_layout']}/{b['pack_layout_check']['packs_checked']} validator=0/0 ({b['validator']['jsonschema']})",
            f"  v1 totals: pack={b['totals']['pack_bytes']} loose={b['totals']['loose_bytes']} total={b['totals']['total_bytes']} headroom={b['totals']['headroom_bytes']}",
            f"  delta: additions={d['summary']['additions']} updates={d['summary']['updates']} meta_patches={d['summary']['meta_patches']} removals=0 entries {d['summary']['v1_entries']}->{d['summary']['v2_entries']}",
            f"  v2 anchored: pack={p['pack_bytes']['v2_anchored']} loose={p['loose_bytes']['v2']} total={p['total_bytes']['v2_anchored']} delta={p['total_bytes']['delta']} headroom={p['budget']['headroom_bytes']} ({p['budget']['percent_of_budget']}%)",
            f"  v2 rule-only total bounds: {p['rule_only_bounds']['total_bytes']} headroom_min={p['rule_only_bounds']['headroom_bytes_min']}",
            f"  overlay: {len(overlay_bytes)} B sha256={_sha256_bytes(overlay_bytes)} loop_true={plan['overlay']['loop_true_after_patch']}",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Plan and verify the wave-5 PS4 asset bundle v2 rebuild.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="regenerate the committed JSON plan and Markdown doc")
    mode.add_argument("--check", action="store_true", help="recompute and byte-compare committed plan artifacts")
    mode.add_argument("--json", action="store_true", help="print the plan JSON to stdout")
    mode.add_argument("--emit-overlay", metavar="DIR", help="write deterministic x02 overlay under DIR/analysis/audio")
    args = ap.parse_args(argv)
    try:
        plan, overlay_bytes = build_plan()
        _verify_derived(plan, overlay_bytes)
        json_bytes = _json_bytes(plan)
        md_bytes = _markdown_bytes(plan)
        if args.emit_overlay:
            out_path = _emit_overlay(plan, overlay_bytes, Path(args.emit_overlay))
            print(
                json.dumps(
                    {
                        "ok": True,
                        "path": str(out_path),
                        "bytes": len(overlay_bytes),
                        "sha256": _sha256_bytes(overlay_bytes),
                        "entries": plan["overlay"]["entry_count"],
                        "loop_true": plan["overlay"]["loop_true_after_patch"],
                    },
                    sort_keys=True,
                )
            )
            return 0
        if args.json:
            sys.stdout.write(json_bytes.decode("utf-8"))
            return 0
        if args.write:
            json_path = REPO_ROOT / PLAN_JSON_REL
            md_path = REPO_ROOT / PLAN_MD_REL
            json_path.parent.mkdir(parents=True, exist_ok=True)
            md_path.parent.mkdir(parents=True, exist_ok=True)
            json_path.write_bytes(json_bytes)
            md_path.write_bytes(md_bytes)
            print(_summary(plan, overlay_bytes))
            print(
                f"  wrote: {PLAN_JSON_REL} ({len(json_bytes)} B sha256={_sha256_bytes(json_bytes)})"
            )
            print(
                f"  wrote: {PLAN_MD_REL} ({len(md_bytes)} B sha256={_sha256_bytes(md_bytes)})"
            )
            return 0
        if args.check:
            failures: list[str] = []
            for rel, expected in ((PLAN_JSON_REL, json_bytes), (PLAN_MD_REL, md_bytes)):
                path = REPO_ROOT / rel
                if not path.is_file():
                    failures.append(f"missing committed artifact {rel}")
                    continue
                actual = path.read_bytes()
                if actual != expected:
                    failures.append(
                        f"{rel} differs from recomputation: committed {len(actual)} B sha256={_sha256_bytes(actual)}, "
                        f"expected {len(expected)} B sha256={_sha256_bytes(expected)}"
                    )
            # Overlay determinism: recompute in a second independent pass and compare.
            plan2, overlay2 = build_plan()
            if overlay2 != overlay_bytes or _json_bytes(plan2) != json_bytes:
                failures.append("plan/overlay recomputation is not deterministic across two passes")
            if failures:
                raise PlanError("--check failed:\n  - " + "\n  - ".join(failures))
            print(_summary(plan, overlay_bytes))
            print(f"  check: {PLAN_JSON_REL} ({len(json_bytes)} B sha256={_sha256_bytes(json_bytes)}) byte-identical")
            print(f"  check: {PLAN_MD_REL} ({len(md_bytes)} B sha256={_sha256_bytes(md_bytes)}) byte-identical")
            return 0
        print(_summary(plan, overlay_bytes))
        return 0
    except (PlanError, OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

