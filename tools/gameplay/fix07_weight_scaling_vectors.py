#!/usr/bin/env python3
"""fix07 agent-55: generate WeightScaling regression vectors from original data.

Builds tests/vectors/fix07_weight_scaling_vectors.json from committed,
hash-pinned evidence derived from the original Win64 shipping executable and
the original cooked game_levels export:

  * analysis/parity/fix07_weight_scaling_enum.json
      UEnum EBCS_FamSkillWeightScaling decoded from the original exe at
      VA 0x1478ea2c8: None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2.
  * analysis/gameplay/extracted/data/game_levels.json
      original cooked BCS_GameLevelDataAsset DA_GameLevel_01..05
      (sha256 d832d43a...): every FamSkillItems/FamSkillCombos entry with its
      raw WeightScaling enum string, weight bits, IDs and change cost.
  * data/gameplay/levels.json
      compiled gameplay dataset (sha256 51dc316c...): cross-checked
      field-for-field against the cooked entries for all 81 WeightScaling
      occurrences (51 items + 30 combos).
  * analysis/gameplay/p16_agent32_fam_exe_vectors.json
      Unicorn full-body emulation vectors of native weight scaling
      0x144ded240 (150 weight_scaling vectors, 867 total): every native
      vector must match the bit-exact Float32 formula used here.

For each cooked entry the tool emits effective-weight vectors at fixed
(alcohol, max) contexts under the original enum value. The committed JSON is
consumed by tests/gameplay/fix07_weight_scaling_test.cpp.

Stdlib only, deterministic output:
  python tools/gameplay/fix07_weight_scaling_vectors.py
  python tools/gameplay/fix07_weight_scaling_vectors.py --write
  python tools/gameplay/fix07_weight_scaling_vectors.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

ENUM_EVIDENCE_REL = "analysis/parity/fix07_weight_scaling_enum.json"
RAW_LEVELS_REL = "analysis/gameplay/extracted/data/game_levels.json"
COMPILED_LEVELS_REL = "data/gameplay/levels.json"
NATIVE_VECTORS_REL = "analysis/gameplay/p16_agent32_fam_exe_vectors.json"
OUT_REL = "tests/vectors/fix07_weight_scaling_vectors.json"

EXE_BYTES = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
RAW_LEVELS_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
COMPILED_LEVELS_SHA256 = (
    "51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e"
)
NATIVE_VECTORS_SHA256 = (
    "10c987b2d1961a9d58d17574fe7423117aa5e08c7a45fd93b19cdf4f7231220a"
)
ENUM_EVIDENCE_SHA256 = (
    "9b07afa3c4e73ff807cc9e0ba28e8f796c8f3f332e3dde555dcdc16b829fc84f"
)

EXPECTED_ENUM = [
    ("None", "EBCS_FamSkillWeightScaling::None", 0),
    ("FamAlcoholRatio", "EBCS_FamSkillWeightScaling::FamAlcoholRatio", 1),
    (
        "FamAlcoholHalfDouble",
        "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble",
        2,
    ),
]
EXPECTED_LEVELS = 5
EXPECTED_ITEMS = 51
EXPECTED_COMBOS = 30
EXPECTED_COUNTS = {"None": 72, "FamAlcoholRatio": 0, "FamAlcoholHalfDouble": 9}
EXPECTED_AFFECTED = [
    "DA_GameLevel_03 item 8",
    "DA_GameLevel_03 combo 2",
    "DA_GameLevel_03 combo 3",
    "DA_GameLevel_03 combo 4",
    "DA_GameLevel_04 item 7",
    "DA_GameLevel_04 combo 8",
    "DA_GameLevel_04 combo 9",
    "DA_GameLevel_04 combo 10",
    "DA_GameLevel_05 item 7",
]

# Contexts used for every cooked entry's effective-weight vectors.
ENTRY_CONTEXTS = [(0, 12), (5, 12), (6, 12), (12, 12), (18, 12), (6, 0)]
# Contexts used for the enum/mode formula vectors (includes negative and max=0).
FORMULA_CONTEXTS = [
    (0, 12),
    (5, 12),
    (6, 12),
    (7, 14),
    (12, 12),
    (18, 12),
    (6, 0),
    (5, 0),
    (-4, 12),
    (13, 26),
]

F32 = struct.Struct("<f")
U32 = struct.Struct("<I")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def f32(value: float) -> float:
    return F32.unpack(F32.pack(float(value)))[0]


def f32_bits(value: float) -> str:
    return f"{U32.unpack(F32.pack(float(value)))[0]:08x}"


def bits_f32(bits_hex: str) -> float:
    return F32.unpack(U32.pack(int(bits_hex, 16)))[0]


def native_weight_scaling(mode: int, fam_alcohol: int,
                          fam_alcohol_max: int) -> float:
    """Recovered native 0x144ded240 weight scaling, bit-exact Float32."""
    mode &= 0xFF
    if mode == 0:
        return 1.0
    if mode == 1:
        if fam_alcohol_max <= 0:
            return 0.0
        ratio = f32(f32(float(fam_alcohol)) / f32(float(fam_alcohol_max)))
        return f32(max(0.0, min(ratio, 1.0)))
    if mode == 2:
        if fam_alcohol_max <= 0:
            return 1.0
        return 2.0 if int(fam_alcohol) * 2 >= int(fam_alcohol_max) else 1.0
    return 1.0


def asset_id(ref: object) -> int:
    if not ref:
        return 0
    if isinstance(ref, dict):
        ref = ref.get("asset")
    if not ref:
        return 0
    match = re.search(r"(\d+)$", str(ref).rsplit("/", 1)[-1])
    if not match:
        raise ValueError(f"asset has no trailing numeric id: {ref!r}")
    return int(match.group(1))


def load_pinned(repo: Path, rel: str, expected_sha: str) -> tuple[bytes, dict]:
    path = repo / rel
    if not path.is_file():
        raise ValueError(f"missing source file: {rel}")
    data = path.read_bytes()
    actual = sha256_hex(data)
    if expected_sha and actual != expected_sha:
        raise ValueError(
            f"source hash changed for {rel}: expected {expected_sha}, got {actual}"
        )
    return data, {"path": rel, "bytes": len(data), "sha256": actual}


def build_document(repo: Path) -> dict:
    evidence_bytes, evidence_meta = load_pinned(
        repo, ENUM_EVIDENCE_REL, ENUM_EVIDENCE_SHA256
    )
    evidence = json.loads(evidence_bytes.decode("utf-8"))
    if not evidence.get("ok"):
        raise ValueError(f"{ENUM_EVIDENCE_REL}: ok is not true")
    if (
        evidence["exe"]["sha256"] != EXE_SHA256
        or evidence["exe"]["bytes"] != EXE_BYTES
    ):
        raise ValueError(f"{ENUM_EVIDENCE_REL}: exe provenance mismatch")
    enum_entries = []
    full_to_value: dict[str, int] = {}
    short_to_value: dict[str, int] = {}
    for expected_short, expected_full, expected_value in EXPECTED_ENUM:
        decoded = next(
            (
                e
                for e in evidence["enum"]["entries"]
                if e["full_name"] == expected_full and e["value"] == expected_value
            ),
            None,
        )
        if decoded is None or decoded["name"] != expected_short:
            raise ValueError(
                f"{ENUM_EVIDENCE_REL}: missing expected enum {expected_full}="
                f"{expected_value}"
            )
        enum_entries.append(
            {
                "name": expected_short,
                "full_name": expected_full,
                "value": expected_value,
                "name_ptr_va": decoded["name_ptr_va"],
                "record_va": decoded["record_va"],
            }
        )
        full_to_value[expected_full] = expected_value
        short_to_value[expected_short] = expected_value
    if evidence["enum"].get("type_name") != "EBCS_FamSkillWeightScaling":
        raise ValueError(f"{ENUM_EVIDENCE_REL}: unexpected enum type name")

    raw_bytes, raw_meta = load_pinned(repo, RAW_LEVELS_REL, RAW_LEVELS_SHA256)
    compiled_bytes, compiled_meta = load_pinned(
        repo, COMPILED_LEVELS_REL, COMPILED_LEVELS_SHA256
    )
    native_bytes, native_meta = load_pinned(
        repo, NATIVE_VECTORS_REL, NATIVE_VECTORS_SHA256
    )
    raw = json.loads(raw_bytes.decode("utf-8"))
    compiled = json.loads(compiled_bytes.decode("utf-8"))
    native_doc = json.loads(native_bytes.decode("utf-8"))

    # Verify the bit-exact formula against every native (Unicorn) vector.
    native_ws = native_doc["vectors"]["weight_scaling"]
    native_mismatches = []
    for vector in native_ws:
        expected_bits = native_weight_scaling(
            int(vector["mode"]),
            int(vector["fam_alcohol"]),
            int(vector["fam_alcohol_max"]),
        )
        if f32_bits(expected_bits) != vector["expected_bits"]:
            native_mismatches.append(vector)
    if native_mismatches:
        raise ValueError(
            f"{NATIVE_VECTORS_REL}: {len(native_mismatches)}/"
            f"{len(native_ws)} native weight_scaling vectors mismatch formula"
        )
    if native_doc.get("exe", {}).get("sha256") != EXE_SHA256:
        raise ValueError(f"{NATIVE_VECTORS_REL}: exe provenance mismatch")

    raw_assets = raw.get("assets", [])
    if len(raw_assets) != EXPECTED_LEVELS:
        raise ValueError(f"expected {EXPECTED_LEVELS} raw levels, got {len(raw_assets)}")
    compiled_levels = compiled["data"]["levels"]
    compiled_by_id = {level["id"]: level for level in compiled_levels}
    if [a["name"] for a in raw_assets] != [l["id"] for l in compiled_levels]:
        raise ValueError("compiled levels order differs from raw cooked asset order")

    mismatches: list[str] = []
    entries = []
    affected: list[str] = []
    counts_by_name = {name: 0 for name, _, _ in EXPECTED_ENUM}
    for asset in raw_assets:
        level_name = asset["name"]
        props = asset["properties"]
        comp_level = compiled_by_id.get(level_name)
        if comp_level is None:
            raise ValueError(f"compiled levels.json missing {level_name}")
        if (
            comp_level["asset"] != asset["asset"]
            or comp_level["className"] != asset["className"]
        ):
            mismatches.append(f"{level_name}: compiled identity mismatch")

        raw_items = props.get("FamSkillItems", [])
        comp_items = comp_level.get("famSkillItems", [])
        if len(raw_items) != len(comp_items):
            mismatches.append(
                f"{level_name}: item count raw {len(raw_items)} != compiled "
                f"{len(comp_items)}"
            )
        for index, raw_item in enumerate(raw_items):
            comp_item = comp_items[index] if index < len(comp_items) else None
            full_scaling = raw_item.get("WeightScaling")
            if full_scaling not in full_to_value:
                raise ValueError(
                    f"{level_name} item {index}: unknown enum string {full_scaling!r}"
                )
            mode = full_to_value[full_scaling]
            short_name = next(
                name for name, full, _ in EXPECTED_ENUM if full == full_scaling
            )
            counts_by_name[short_name] += 1
            weight = f32(raw_item["Weight"])
            weight_bits = f32_bits(weight)
            if comp_item is not None:
                if comp_item["skillItem"] != raw_item["SkillItem"]["asset"]:
                    mismatches.append(f"{level_name}: item {index} skillItem mismatch")
                if f32_bits(comp_item["weight"]) != weight_bits:
                    mismatches.append(f"{level_name}: item {index} weight mismatch")
                if comp_item["weightScaling"] != full_scaling:
                    mismatches.append(
                        f"{level_name}: item {index} weightScaling compiled="
                        f"{comp_item['weightScaling']} raw={full_scaling}"
                    )
                if int(comp_item["changeCost"]) != int(raw_item["ChangeCost"]):
                    mismatches.append(f"{level_name}: item {index} changeCost mismatch")
            record = {
                "level": level_name,
                "table": "item",
                "index": index,
                "item_id": asset_id(raw_item["SkillItem"]),
                "partner_id": 0,
                "random_pair": False,
                "weight_bits": weight_bits,
                "weight": weight,
                "raw_weight_scaling": full_scaling,
                "enum_name": short_name,
                "enum_value": mode,
                "compiled_weight_scaling": (
                    None if comp_item is None else comp_item["weightScaling"]
                ),
                "compiled_weight_bits": (
                    None if comp_item is None else f32_bits(comp_item["weight"])
                ),
                "scale_vectors": [],
            }
            if short_name == "FamAlcoholHalfDouble":
                affected.append(f"{level_name} item {index}")
            entries.append(record)

        raw_combos = props.get("FamSkillCombos") or []
        comp_combos = comp_level.get("famSkillCombos") or []
        if len(raw_combos) != len(comp_combos):
            mismatches.append(
                f"{level_name}: combo count raw {len(raw_combos)} != compiled "
                f"{len(comp_combos)}"
            )
        for index, raw_combo in enumerate(raw_combos):
            comp_combo = comp_combos[index] if index < len(comp_combos) else None
            full_scaling = raw_combo.get("WeightScaling")
            if full_scaling not in full_to_value:
                raise ValueError(
                    f"{level_name} combo {index}: unknown enum string {full_scaling!r}"
                )
            mode = full_to_value[full_scaling]
            short_name = next(
                name for name, full, _ in EXPECTED_ENUM if full == full_scaling
            )
            counts_by_name[short_name] += 1
            weight = f32(raw_combo["Weight"])
            weight_bits = f32_bits(weight)
            raw_item_ref = raw_combo.get("SkillItem")
            raw_partner_ref = raw_combo.get("PartnerSkillItem")
            raw_item_asset = None if raw_item_ref is None else raw_item_ref["asset"]
            raw_partner_asset = (
                None if raw_partner_ref is None else raw_partner_ref["asset"]
            )
            random_pair = bool(raw_combo.get("bRandomPair", False))
            if comp_combo is not None:
                if comp_combo["skillItem"] != raw_item_asset:
                    mismatches.append(f"{level_name}: combo {index} skillItem mismatch")
                if comp_combo["partnerSkillItem"] != raw_partner_asset:
                    mismatches.append(
                        f"{level_name}: combo {index} partnerSkillItem mismatch"
                    )
                if bool(comp_combo["randomPair"]) != random_pair:
                    mismatches.append(f"{level_name}: combo {index} randomPair mismatch")
                if f32_bits(comp_combo["weight"]) != weight_bits:
                    mismatches.append(f"{level_name}: combo {index} weight mismatch")
                if comp_combo["weightScaling"] != full_scaling:
                    mismatches.append(
                        f"{level_name}: combo {index} weightScaling compiled="
                        f"{comp_combo['weightScaling']} raw={full_scaling}"
                    )
                if int(comp_combo["changeCost"]) != int(raw_combo["ChangeCost"]):
                    mismatches.append(f"{level_name}: combo {index} changeCost mismatch")
            record = {
                "level": level_name,
                "table": "combo",
                "index": index,
                "item_id": asset_id(raw_item_ref),
                "partner_id": asset_id(raw_partner_ref),
                "random_pair": random_pair,
                "weight_bits": weight_bits,
                "weight": weight,
                "raw_weight_scaling": full_scaling,
                "enum_name": short_name,
                "enum_value": mode,
                "compiled_weight_scaling": (
                    None if comp_combo is None else comp_combo["weightScaling"]
                ),
                "compiled_weight_bits": (
                    None
                    if comp_combo is None
                    else f32_bits(comp_combo["weight"])
                ),
                "scale_vectors": [],
            }
            if short_name == "FamAlcoholHalfDouble":
                affected.append(f"{level_name} combo {index}")
            entries.append(record)

    if mismatches:
        raise ValueError(
            "cooked vs compiled levels.json mismatches: " + "; ".join(mismatches[:20])
        )

    # Populate per-entry native scaling/effective-weight vectors.
    for record in entries:
        mode = int(record["enum_value"])
        weight = bits_f32(record["weight_bits"])
        vectors = []
        for fam_alcohol, fam_alcohol_max in ENTRY_CONTEXTS:
            scale = native_weight_scaling(mode, fam_alcohol, fam_alcohol_max)
            effective = f32(weight * scale)
            vectors.append(
                {
                    "fam_alcohol": fam_alcohol,
                    "fam_alcohol_max": fam_alcohol_max,
                    "scale_bits": f32_bits(scale),
                    "scale": scale,
                    "effective_bits": f32_bits(effective),
                    "effective": effective,
                }
            )
        record["scale_vectors"] = vectors

    formula_vectors = []
    for name, full_name, value in EXPECTED_ENUM:
        for fam_alcohol, fam_alcohol_max in FORMULA_CONTEXTS:
            scale = native_weight_scaling(value, fam_alcohol, fam_alcohol_max)
            formula_vectors.append(
                {
                    "name": name,
                    "full_name": full_name,
                    "value": value,
                    "fam_alcohol": fam_alcohol,
                    "fam_alcohol_max": fam_alcohol_max,
                    "expected_bits": f32_bits(scale),
                    "expected": scale,
                }
            )

    counts_by_table = {
        "item": sum(1 for e in entries if e["table"] == "item"),
        "combo": sum(1 for e in entries if e["table"] == "combo"),
    }
    total = len(entries)
    if (
        counts_by_table["item"] != EXPECTED_ITEMS
        or counts_by_table["combo"] != EXPECTED_COMBOS
        or counts_by_name != EXPECTED_COUNTS
        or affected != EXPECTED_AFFECTED
    ):
        raise ValueError(
            "unexpected cooked WeightScaling distribution: "
            f"items={counts_by_table['item']} combos={counts_by_table['combo']} "
            f"counts={counts_by_name} affected={affected}"
        )

    return {
        "schema": "dgps4.fix07.weight_scaling_vectors.v1",
        "task": "fix07",
        "agent": 55,
        "sources": {
            "exe": {"bytes": EXE_BYTES, "sha256": EXE_SHA256},
            "enum_evidence": evidence_meta,
            "raw_cooked_game_levels": raw_meta,
            "compiled_levels_json": compiled_meta,
            "native_exe_vectors": {
                **native_meta,
                "weight_scaling_vectors": len(native_ws),
                "weight_scaling_matched": len(native_ws),
                "total_vectors": int(native_doc.get("total", 0)),
            },
        },
        "enum": enum_entries,
        "counts": {
            "levels": len(raw_assets),
            "items": counts_by_table["item"],
            "combos": counts_by_table["combo"],
            "total_weight_scaling_occurrences": total,
            "enum_counts": counts_by_name,
            "affected_entries": len(affected),
        },
        "affected_entries": affected,
        "enum_formula_vectors": formula_vectors,
        "entries": entries,
    }


def render(doc: dict) -> bytes:
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo", default=str(REPO_ROOT), help="repository root"
    )
    parser.add_argument(
        "--out", default=OUT_REL, help=f"vector JSON path (default: {OUT_REL})"
    )
    parser.add_argument("--write", action="store_true", help="write vector JSON")
    parser.add_argument(
        "--check", action="store_true",
        help="require existing vector JSON to match byte-for-byte",
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        doc = build_document(repo)
    except (OSError, ValueError, KeyError) as exc:
        print(f"fix07_weight_scaling_vectors: FAIL: {exc}", file=sys.stderr)
        return 1
    payload = render(doc)
    out = Path(args.out)
    if not out.is_absolute():
        out = repo / out
    if args.write:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
        print(
            f"fix07_weight_scaling_vectors: wrote {out} bytes={len(payload)} "
            f"sha256={sha256_hex(payload)}"
        )
    if args.check:
        if not out.is_file():
            print(
                f"fix07_weight_scaling_vectors: missing vector JSON {out}",
                file=sys.stderr,
            )
            return 1
        existing = out.read_bytes()
        if existing != payload:
            print(
                "fix07_weight_scaling_vectors: FAIL: committed vector JSON "
                f"differs from regenerated output (existing sha256="
                f"{sha256_hex(existing)} fresh sha256={sha256_hex(payload)})",
                file=sys.stderr,
            )
            return 1
    counts = doc["counts"]
    print(
        "fix07_weight_scaling_vectors: "
        f"levels={counts['levels']} items={counts['items']} "
        f"combos={counts['combos']} None={counts['enum_counts']['None']} "
        "FamAlcoholRatio="
        f"{counts['enum_counts']['FamAlcoholRatio']} "
        "FamAlcoholHalfDouble="
        f"{counts['enum_counts']['FamAlcoholHalfDouble']} "
        f"affected={counts['affected_entries']} "
        f"native_vectors={doc['sources']['native_exe_vectors']['weight_scaling_matched']}/"
        f"{doc['sources']['native_exe_vectors']['weight_scaling_vectors']} "
        f"formula_vectors={len(doc['enum_formula_vectors'])} "
        f"entries={len(doc['entries'])} sha256={sha256_hex(payload)}"
    )
    if args.check:
        print(
            f"fix07_weight_scaling_vectors: check ok {out} "
            f"sha256={sha256_hex(payload)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
