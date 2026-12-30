#!/usr/bin/env python3
"""p16 agent-46: normalize committed p41 C02/C09 evidence into test vectors.

Reads the read-only p41 helper evidence from git refs (default) or files and
emits a deterministic JSON corpus consumed by
tests/gameplay/p16_agent46_c02_c09.cpp.  No game binary is required.

Inputs (shipping-exe SHA-256 9c657b78...aa082, size 151393064):
  * origin/agent-12/help-p41:
      analysis/rev/p41_agent12_c02_vectors.json  (44 real-body C02 vectors)
      analysis/rev/p41_agent12_c09_fixedseed.json (C09 truth table / UCRT / LCG)
  * origin/agent-2/help-p41:
      analysis/rev/p41_agent2_eligibility.json   (45 eligibility + 10 dedup)

Normalization notes:
  * agent-12 scenarios use 64-bit `key` values for the native dword
    [elem+0x34] read; low 32 bits are stored in `drink_id`, preserving the
    high-dword-collision vectors.
  * agent-12 `flag_ptr` selects RequiredTipID != 0 (placeholder 0x555).
  * agent-12 `unique_flag` maps to the native category byte.
  * agent-2 `required_tip_id` IDs are emitted as hex strings to avoid JSON
    double precision loss for 64-bit FName values.

Usage:
  python tools/gameplay/p16_agent46_c02_c09_vectors.py
  python tools/gameplay/p16_agent46_c02_c09_vectors.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "analysis" / "gameplay" / "p16_agent46_c02_c09_vectors.json"

AGENT12_REF = "origin/agent-12/help-p41"
AGENT2_REF = "origin/agent-2/help-p41"
AGENT12_C02_PATH = "analysis/rev/p41_agent12_c02_vectors.json"
AGENT12_C09_PATH = "analysis/rev/p41_agent12_c09_fixedseed.json"
AGENT2_ELIG_PATH = "analysis/rev/p41_agent2_eligibility.json"

AGENT2_SOUL_ID_DEFAULT = 0x1111222233334444
AGENT2_CATEGORY_DEFAULT = 2
AGENT2_MIN_LEVEL_DEFAULT = 1


def git_bytes(ref: str, path: str) -> bytes:
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=REPO_ROOT)


def git_commit(ref: str) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", ref], cwd=REPO_ROOT, text=True
    ).strip()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hex64(value: int) -> str:
    return f"0x{int(value) & 0xFFFFFFFFFFFFFFFF:x}"


def clamp_negative(value: int) -> int:
    return 0 if value < 0 else int(value)


def drink_from_agent2(drink) -> dict:
    if drink is None:
        return {
            "present": False,
            "drink_id": 0,
            "enabled": False,
            "is_special": False,
            "draw_only_by_transform": False,
        }
    return {
        "present": True,
        "drink_id": int(drink["DrinkID"]) & 0xFFFFFFFF,
        "enabled": bool(drink["bIsEnabled"]),
        "is_special": bool(drink["bIsSpecial"]),
        "draw_only_by_transform": bool(drink["bDrawOnlyByTransform"]),
    }


def normalize_agent12_c02(doc: dict) -> list[dict]:
    out = []
    for vec in doc["vectors"]:
        sc = vec.get("scenario") or {}
        obj_present = bool(sc.get("obj_present", True))
        if obj_present:
            owned = {int(k): int(v) for k, v in (sc.get("owned") or {}).items()}
            soul_id = int(sc.get("soul_id", 0))
            required_souls = [int(v) for v in (sc.get("required_souls") or [])]
            flag_ptr = bool(sc.get("flag_ptr", False))
            obj = {
                "enabled": bool(sc.get("enabled", True)),
                "category": int(sc.get("unique_flag", 0)),
                "min_level": int(sc.get("min_level", 0)),
                "stage_list": [int(v) for v in (sc.get("stages") or [])],
                "min_phase": int(sc.get("min_phase", 0)),
                "required_soul_ids": [hex64(v) for v in required_souls],
                "required_tip_id": "0x555" if flag_ptr else "0x0",
                "grant_key_items_num": int(sc.get("field_198", 0)),
                "required_unlocked_special_drink_count": int(
                    sc.get("challenge_need", 0)
                ),
            }
            inp = {
                "level": int(sc.get("stage", 0)),
                "phase": int(sc.get("phase", 0)),
                "progress_present": bool(sc.get("progress", False)),
                "is_challenge_mode": bool(sc.get("challenge_mode", False)),
                "acquired_value": clamp_negative(owned.get(soul_id, 0)),
                "flag_satisfied": bool(sc.get("flag_result", True)),
                "required_soul_counts": {
                    hex64(k): owned.get(k, 0) for k in required_souls
                },
            }
            drinks = []
            for ed in sc.get("elements") or []:
                drinks.append(
                    {
                        "present": bool(ed.get("ptr", True)),
                        "drink_id": int(ed.get("key", 0)) & 0xFFFFFFFF,
                        "enabled": bool(ed.get("enabled", True)),
                        "is_special": bool(ed.get("flag48", True)),
                        "draw_only_by_transform": bool(ed.get("flag49", False)),
                    }
                )
        else:
            obj = None
            inp = {
                "level": 0,
                "phase": 0,
                "progress_present": False,
                "is_challenge_mode": False,
                "acquired_value": 0,
                "flag_satisfied": False,
                "required_soul_counts": {},
            }
            drinks = []
        out.append(
            {
                "id": vec["id"],
                "source": "agent12",
                "null_object": not obj_present,
                "object": obj,
                "input": inp,
                "unlocked_drinks": drinks,
                "expected": bool(vec["expected"]),
            }
        )
    return out


def normalize_agent2_eligibility(doc: dict) -> tuple[list[dict], list[dict]]:
    elig = []
    dedup = []
    for vec in doc["vectors"]:
        func = vec.get("function", "")
        if func == "distinct_special_drinks_0x144dcdac0":
            inputs = vec["inputs"]
            dedup.append(
                {
                    "id": vec["id"],
                    "source": "agent2",
                    "drinks": [drink_from_agent2(d) for d in inputs["drinks"]],
                    "expected": int(vec["expected"]),
                }
            )
            continue
        if func != "eligibility_0x144e2f600":
            raise ValueError(f"unexpected function {func!r} in {vec['id']}")
        inputs = vec["inputs"]
        soul = inputs.get("soul")
        null_soul = vec["id"] == "elig_null_soul"
        acquired = {
            int(k, 16): int(v) for k, v in (inputs.get("acquired_counts") or {}).items()
        }
        memo = {int(v, 16) for v in (inputs.get("memo_present") or [])}
        progress_present = inputs.get("progress", "valid") == "valid"
        if null_soul:
            obj = None
            inp = {
                "level": int(inputs.get("level", 1)),
                "phase": int(inputs.get("win_count", 0)),
                "progress_present": progress_present,
                "is_challenge_mode": bool(inputs.get("challenge_mode", 0)),
                "acquired_value": 0,
                "flag_satisfied": False,
                "required_soul_counts": {},
            }
            drinks = []
        else:
            soul = soul or {}
            soul_id = int(soul.get("soul_id", AGENT2_SOUL_ID_DEFAULT))
            required_souls = [int(v) for v in (soul.get("required_soul_ids") or [])]
            tip_id = int(soul.get("tip_id", 0))
            obj = {
                "enabled": bool(soul.get("enabled", 1)),
                "category": int(soul.get("category", AGENT2_CATEGORY_DEFAULT)),
                "min_level": int(soul.get("min_level", AGENT2_MIN_LEVEL_DEFAULT)),
                "stage_list": [int(v) for v in (soul.get("allowed_levels") or [])],
                "min_phase": int(soul.get("req_win_count", 0)),
                "required_soul_ids": [hex64(v) for v in required_souls],
                "required_tip_id": hex64(tip_id),
                "grant_key_items_num": int(soul.get("grant_key_items", 0)),
                "required_unlocked_special_drink_count": int(
                    soul.get("req_special_drinks", 0)
                ),
            }
            inp = {
                "level": int(inputs.get("level", 1)),
                "phase": int(inputs.get("win_count", 0)),
                "progress_present": progress_present,
                "is_challenge_mode": bool(inputs.get("challenge_mode", 0)),
                "acquired_value": clamp_negative(acquired.get(soul_id, 0)),
                "flag_satisfied": tip_id in memo,
                "required_soul_counts": {
                    hex64(k): acquired.get(k, 0) for k in required_souls
                },
            }
            drinks = [
                drink_from_agent2(d)
                for d in (inputs.get("progress_unlocked_drinks") or [])
            ]
        elig.append(
            {
                "id": vec["id"],
                "source": "agent2",
                "null_object": null_soul,
                "object": obj,
                "input": inp,
                "unlocked_drinks": drinks,
                "expected": bool(vec["expected"]),
            }
        )
    return elig, dedup


def normalize_c09(doc: dict) -> dict:
    truth = []
    switch = doc["seed_init"]["switch_semantics"]
    for row in switch["truth_table"]:
        fixed = bool(row["fixed_branch"])
        expected_fixed = bool(row["deterministic"] or row["fixed_seed"])
        if fixed != expected_fixed:
            raise ValueError(f"inconsistent truth table row {row}")
        if fixed:
            if row["crt_srand_seed"] != 0 or row["float_stream_seed"] != 0:
                raise ValueError(f"fixed row must seed zero {row}")
        else:
            if row["crt_srand_seed"] != "low32(QPC1)" or row["float_stream_seed"] != "low32(QPC2)":
                raise ValueError(f"default row must use QPC low dwords {row}")
        truth.append(
            {
                "deterministic": bool(row["deterministic"]),
                "use_fixed_time_step": bool(row["use_fixed_time_step"]),
                "fixed_seed": bool(row["fixed_seed"]),
                "fixed_branch": fixed,
                "fixed_flag_byte": 1 if fixed else 0,
            }
        )
    ucrt = []
    for vec in doc["crt_srand_rand_vectors"]["vectors"]:
        ucrt.append({"seed": int(vec["seed"], 16), "first5": [int(x) for x in vec["first5"]]})
    lcg = doc["lcg_stream"]
    shipped = doc["shipped_config"]
    summary = doc["summary"]
    return {
        "truth_table": truth,
        "crt_srand_rand_vectors": ucrt,
        "lcg_stream": {
            "multiplier": int(lcg["multiplier"], 16),
            "increment": int(lcg["increment"], 16),
            "seed0_first5_states": [int(x, 16) for x in lcg["first5_states_for_seed_0"]],
        },
        "shipped_config": {
            "file_count": int(shipped["file_count"]),
            "total_bytes": int(shipped["total_bytes"]),
            "terms_searched": list(shipped["terms_searched"]),
            "terms_found": list(shipped["terms_found"]),
        },
        "summary": {
            "checks_passed": int(summary["checks_passed"]),
            "checks_total": int(summary["checks_total"]),
            "anchors_total": int(summary["anchors_total"]),
        },
    }


def build_document() -> dict:
    raw_a12_c02 = git_bytes(AGENT12_REF, AGENT12_C02_PATH)
    raw_a12_c09 = git_bytes(AGENT12_REF, AGENT12_C09_PATH)
    raw_a2 = git_bytes(AGENT2_REF, AGENT2_ELIG_PATH)
    doc_a12_c02 = json.loads(raw_a12_c02.decode("utf-8"))
    doc_a12_c09 = json.loads(raw_a12_c09.decode("utf-8"))
    doc_a2 = json.loads(raw_a2.decode("utf-8"))

    a12_elig = normalize_agent12_c02(doc_a12_c02)
    a2_elig, a2_dedup = normalize_agent2_eligibility(doc_a2)
    c09 = normalize_c09(doc_a12_c09)
    return {
        "schema": "dgps4.p16_agent46_c02_c09_vectors/1",
        "generator": "tools/gameplay/p16_agent46_c02_c09_vectors.py",
        "exe": {
            "sha256": doc_a12_c02["exe"]["exe_sha256"],
            "size": int(doc_a12_c02["exe"]["exe_size"]),
            "image_base": doc_a12_c02["exe"]["image_base"],
        },
        "sources": [
            {
                "ref": AGENT12_REF,
                "commit": git_commit(AGENT12_REF),
                "path": AGENT12_C02_PATH,
                "sha256": sha256_bytes(raw_a12_c02),
            },
            {
                "ref": AGENT12_REF,
                "commit": git_commit(AGENT12_REF),
                "path": AGENT12_C09_PATH,
                "sha256": sha256_bytes(raw_a12_c09),
            },
            {
                "ref": AGENT2_REF,
                "commit": git_commit(AGENT2_REF),
                "path": AGENT2_ELIG_PATH,
                "sha256": sha256_bytes(raw_a2),
            },
        ],
        "counts": {
            "agent12_eligibility": len(a12_elig),
            "agent2_eligibility": len(a2_elig),
            "eligibility_total": len(a12_elig) + len(a2_elig),
            "dedup_total": len(a2_dedup),
            "truth_table": len(c09["truth_table"]),
            "ucrt_vectors": len(c09["crt_srand_rand_vectors"]),
        },
        "c02": {
            "agent12_eligibility": a12_elig,
            "agent2_eligibility": a2_elig,
            "agent2_dedup": a2_dedup,
        },
        "c09": c09,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true", help="verify existing output is current")
    args = ap.parse_args()
    doc = build_document()
    payload = (json.dumps(doc, indent=1, ensure_ascii=True) + "\n").encode("utf-8")
    out = Path(args.out)
    if args.check:
        if not out.exists() or out.read_bytes() != payload:
            print(f"{out} is out of date")
            return 1
        print(f"{out} up to date sha256={sha256_bytes(payload)}")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    print(f"wrote {out} bytes={len(payload)} sha256={sha256_bytes(payload)}")
    for key, value in doc["counts"].items():
        print(f"  {key}={value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
