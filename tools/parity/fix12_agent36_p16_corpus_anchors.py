#!/usr/bin/env python3
"""fix12 agent-36: original-exe anchors for the refreshed p16_agent38 corpus.

The p16_agent38 parity corpus is synthetic (model-derived) and therefore must
never be mistaken for an original runtime capture.  Its two refreshed outcomes
are nevertheless anchored in the original shipping executable:

  * search.advance_challenge second N=5 skip fails with
    ``exceeds_required_wins`` and leaves coins/win_count unchanged
    (0x144e13649..0x144e13652 jg 0x144e136a7; fail path is ``xor al,al; ret``
    before any store; first mutation is 0x144e13654+).
  * fam.reroll_cost on an epoch-match cache hit (count >= cached_max) keeps
    ``cached_max`` unchanged (0x144df0c67..0x144df0c77 jge 0x144df0c87 skips the
    two stores at 0x144df0c79..0x144df0c86).

This tool verifies raw PE bytes at those anchors (no disassembler dependency),
re-runs the recovered Python models, and checks the refreshed golden hashes and
event rows.  It is evidence for static anchors + model/golden consistency, NOT
a runtime capture or console pass.

Usage::

    python tools/parity/fix12_agent36_p16_corpus_anchors.py \
        [--exe PATH] [--out evidence.json] [--skip-exe]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.gameplay import fam_runtime_model as fam_model  # noqa: E402
from tools.gameplay import p06_search_rules_oracle as search_model  # noqa: E402

EXE_REL = (
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_EXE = Path("C:/dgps4-cache/original") / EXE_REL
IMAGE_BASE = 0x140000000
EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)

PARITY_DIR = REPO_ROOT / "tools" / "parity"
MANIFEST = PARITY_DIR / "p16_agent38_manifest.json"
EXPECTED_MANIFEST_SHA256 = (
    "15fc96119375f5d5e25481e8096702153a78d0ed97e0d711e4fe9e5ca2810d5d"
)

# (name, absolute VA, exact bytes, meaning)
ANCHORS = [
    (
        "challenge.required_wins_load",
        0x144E1363E,
        "486396a8000000",
        "movsxd rdx, dword [rsi+0xa8] loads required_wins (record+0xa8)",
    ),
    (
        "challenge.gate_cmp_jg_fail",
        0x144E13649,
        "4963c94803cd483bca7f53",
        "movsxd rcx,r9d (win+1); add rcx,rbp (N); cmp rcx,rdx; jg 0x144e136a7",
    ),
    (
        "challenge.fail_path_returns_false",
        0x144E136A7,
        "32c0",
        "fail path: xor al,al then epilogue ret; no mutation before this",
    ),
    (
        "challenge.first_mutation_after_gate",
        0x144E13654,
        "418bc02bc7418d3c29898338020000",
        "coin subtraction (sub eax,edi; mov [rbx+0x238],eax) only after gate",
    ),
    (
        "reroll.cache_hit_skips_stores",
        0x144DF0C67,
        "39976c060000750a8b87700600003bd87d0e",
        "cmp [rdi+0x66c],edx; jne store; mov eax,[rdi+0x670]; cmp ebx,eax; jge 0x144df0c87",
    ),
    (
        "reroll.cache_store_path",
        0x144DF0C79,
        "89976c0600008bc3899f70060000",
        "stores cached_epoch=current_epoch and cached_max=count only on miss/count<max",
    ),
    (
        "reroll.delta_sub",
        0x144DF0C87,
        "488bcf2bd8",
        "after merge: sub ebx,eax (delta = count - cached_max on hit; 0 on miss)",
    ),
]


class AnchorError(RuntimeError):
    """Raised when PE parsing or fixed anchoring fails."""


def parse_pe_sections(data: bytes) -> list[dict]:
    """Return [{'name','va','vsize','raw_ptr','raw_size'}] for a PE image."""
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise AnchorError("not an MZ image")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if pe + 24 > len(data) or data[pe : pe + 4] != b"PE\0\0":
        raise AnchorError("missing PE signature")
    n_sections = struct.unpack_from("<H", data, pe + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe + 20)[0]
    table = pe + 24 + opt_size
    sections = []
    for index in range(n_sections):
        off = table + index * 40
        if off + 40 > len(data):
            raise AnchorError("truncated section table")
        raw_name = data[off : off + 8].split(b"\0", 1)[0]
        name = raw_name.decode("latin1")
        vsize, vaddr, rsize, rptr = struct.unpack_from(
            "<IIII", data, off + 8
        )
        sections.append(
            {
                "name": name,
                "va": IMAGE_BASE + vaddr,
                "vsize": vsize,
                "raw_ptr": rptr,
                "raw_size": rsize,
            }
        )
    if not sections:
        raise AnchorError("PE has no sections")
    return sections


def va_to_offset(sections: list[dict], va: int) -> tuple[int, dict]:
    rva = va - IMAGE_BASE
    for section in sections:
        vaddr = section["va"] - IMAGE_BASE
        span = max(section["vsize"], section["raw_size"])
        if vaddr <= rva < vaddr + span:
            delta = rva - vaddr
            if delta >= section["raw_size"]:
                raise AnchorError(f"VA {va:#x} has no raw file bytes")
            return section["raw_ptr"] + delta, section
    raise AnchorError(f"VA {va:#x} is not mapped")


def read_va(data: bytes, sections: list[dict], va: int, size: int) -> bytes:
    offset, section = va_to_offset(sections, va)
    if offset + size > section["raw_ptr"] + section["raw_size"]:
        raise AnchorError(f"VA {va:#x}+{size:#x} crosses raw section end")
    return data[offset : offset + size]


def check_exe(exe_path: Path) -> dict:
    data = exe_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    if len(data) != EXPECTED_EXE_SIZE:
        raise AnchorError(
            f"exe size {len(data)} != expected {EXPECTED_EXE_SIZE}"
        )
    if sha256 != EXPECTED_EXE_SHA256:
        raise AnchorError(f"exe sha256 {sha256} != expected {EXPECTED_EXE_SHA256}")
    sections = parse_pe_sections(data)
    anchors = []
    for name, va, expected_hex, meaning in ANCHORS:
        expected = bytes.fromhex(expected_hex)
        actual = read_va(data, sections, va, len(expected))
        record = {
            "name": name,
            "va": f"{va:#x}",
            "expected_hex": expected_hex,
            "actual_hex": actual.hex(),
            "match": actual == expected,
            "meaning": meaning,
        }
        anchors.append(record)
        if not record["match"]:
            raise AnchorError(
                f"anchor {name} at {va:#x}: {actual.hex()} != {expected_hex}"
            )
    return {
        "path": str(exe_path),
        "size": len(data),
        "sha256": sha256,
        "sections": [s["name"] for s in sections],
        "anchors": anchors,
    }


def check_models() -> dict:
    challenge_data = {
        "max_level": 3,
        "cur_level": 3,
        "records": {
            "3": {
                "enabled": True,
                "required_wins": 10,
                "skip_options": {"5": 400, "10": 800},
            }
        },
    }
    player = {"level": 3, "win_count": 0, "coins": 1000}
    can5 = search_model.can_advance_challenge(player, challenge_data, 5)
    can10 = search_model.can_advance_challenge(player, challenge_data, 10)
    first = search_model.advance_challenge_rounds(player, challenge_data, 5, 400)
    after_first = dict(player)
    second = search_model.advance_challenge_rounds(player, challenge_data, 5, 400)
    after_second = dict(player)
    challenge_ok = (
        can5 is True
        and can10 is False
        and first.get("ok") is True
        and first.get("coins") == 600
        and first.get("win_count") == 5
        and second.get("ok") is False
        and second.get("reason") == "exceeds_required_wins"
        and after_second["coins"] == 600
        and after_second["win_count"] == 5
        and after_second.get("touched_41a") == 1
        and after_first == after_second
    )
    if not challenge_ok:
        raise AnchorError(
            "challenge model mismatch: "
            f"can5={can5} can10={can10} first={first} second={second} "
            f"state={after_second}"
        )

    reroll_cases = [
        {
            "case": "match_count1_free1",
            "base_cost": 50,
            "change_count": 1,
            "cache_epoch": 3,
            "current_epoch": 3,
            "cached_max": 0,
            "free_count": 1,
            "price_scale": 1.0,
            "reroll_mult": 0.9,
        },
        {
            "case": "match_count2_free1",
            "base_cost": 50,
            "change_count": 2,
            "cache_epoch": 3,
            "current_epoch": 3,
            "cached_max": 0,
            "free_count": 1,
            "price_scale": 1.0,
            "reroll_mult": 0.9,
        },
        {
            "case": "mismatch_count5_free1",
            "base_cost": 50,
            "change_count": 5,
            "cache_epoch": 2,
            "current_epoch": 3,
            "cached_max": 0,
            "free_count": 1,
            "price_scale": 1.0,
            "reroll_mult": 0.9,
        },
    ]
    reroll = {}
    for case in reroll_cases:
        kwargs = {k: v for k, v in case.items() if k != "case"}
        cost, new_epoch, new_max = fam_model.reroll_cost(**kwargs)
        reroll[case["case"]] = {
            "cost": cost,
            "new_cached_epoch": new_epoch,
            "new_cached_max": new_max,
        }
    expected_reroll = {
        "match_count1_free1": {"cost": 0, "new_cached_epoch": 3, "new_cached_max": 0},
        "match_count2_free1": {"cost": 44, "new_cached_epoch": 3, "new_cached_max": 0},
        "mismatch_count5_free1": {"cost": 0, "new_cached_epoch": 3, "new_cached_max": 5},
    }
    if reroll != expected_reroll:
        raise AnchorError(f"reroll model mismatch: {reroll} != {expected_reroll}")
    return {
        "challenge": {
            "can_advance_n5": can5,
            "can_advance_n10": can10,
            "first_skip": first,
            "second_skip": second,
            "state_after_second": after_second,
        },
        "reroll": reroll,
        "pass": True,
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def check_corpus() -> dict:
    manifest_sha = _sha256(MANIFEST)
    if manifest_sha != EXPECTED_MANIFEST_SHA256:
        raise AnchorError(
            f"manifest sha256 {manifest_sha} != expected {EXPECTED_MANIFEST_SHA256}"
        )
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = {entry["scenario"]: entry for entry in manifest["entries"]}
    expected = {
        "p16_agent38_search_flow": {
            "records": 75,
            "sha256": "71312167b44dfd45a33416897b4fa473622d4196afb14cae76272be414a8f892",
            "bytes": 10755,
        },
        "p16_agent38_scoring_flow": {
            "records": 169,
            "sha256": "2db2e45eeb224c1a56d0d40fcacfb6cd28d0d735d8ed1e1eec2df98d337c1652",
            "bytes": 19664,
        },
        "p16_agent38_fam_flow": {
            "records": 77,
            "sha256": "159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d",
            "bytes": 11299,
        },
    }
    for scenario, want in expected.items():
        entry = entries[scenario]
        golden = PARITY_DIR / entry["path"]
        actual_sha = _sha256(golden)
        actual_bytes = golden.stat().st_size
        if (
            entry["records"] != want["records"]
            or actual_sha != want["sha256"]
            or entry["sha256"] != want["sha256"]
            or actual_bytes != want["bytes"]
            or entry["bytes"] != want["bytes"]
        ):
            raise AnchorError(
                f"{scenario} golden drift: entry={entry} actual_sha={actual_sha} "
                f"actual_bytes={actual_bytes}"
            )

    search_rows = _load_jsonl(
        PARITY_DIR / entries["p16_agent38_search_flow"]["path"]
    )
    challenge = [
        row["data"]
        for row in search_rows
        if row.get("type") == "event" and row.get("name") == "search.advance_challenge"
    ]
    expected_challenge = [
        {"case": "cost_mismatch", "ok": False, "reason": "cost_mismatch",
         "coins": 1000, "win_count": 0},
        {"case": "skip_5", "ok": True, "reason": "",
         "coins": 600, "win_count": 5, "touched_41a": 1},
        {"case": "skip_5_second", "ok": False, "reason": "exceeds_required_wins",
         "coins": 600, "win_count": 5, "touched_41a": 1},
    ]
    if challenge != expected_challenge:
        raise AnchorError(f"search challenge rows mismatch: {challenge}")
    challenge_scores = [
        row
        for row in search_rows
        if row.get("type") == "score" and row.get("reason") == "challenge_skip_5"
    ]
    if len(challenge_scores) != 2:
        raise AnchorError(
            f"expected exactly 2 challenge_skip_5 score rows, got {challenge_scores}"
        )
    summary = search_rows[-1]
    if summary["counters"]["challenge_advances"] != 1:
        raise AnchorError(f"challenge_advances != 1: {summary['counters']}")

    fam_rows = _load_jsonl(PARITY_DIR / entries["p16_agent38_fam_flow"]["path"])
    reroll_events = [
        row["data"]
        for row in fam_rows
        if row.get("type") == "event" and row.get("name") == "fam.reroll_cost"
    ]
    reroll_max = {e["case"]: e["new_cached_max"] for e in reroll_events}
    expected_reroll_max = {
        "epoch_match_count0_free1": 0,
        "epoch_match_count1_free1": 0,
        "epoch_match_count2_free1": 0,
        "epoch_mismatch_count5_free1": 5,
    }
    if reroll_max != expected_reroll_max:
        raise AnchorError(f"fam reroll new_cached_max mismatch: {reroll_max}")
    return {
        "manifest_sha256": manifest_sha,
        "entries": expected,
        "search_challenge_rows": challenge,
        "search_challenge_score_rows": len(challenge_scores),
        "search_challenge_advances_counter": summary["counters"]["challenge_advances"],
        "fam_reroll_new_cached_max": reroll_max,
        "pass": True,
    }


def run(exe_path: Path | None, skip_exe: bool) -> dict:
    result = {
        "tool": "fix12_agent36_p16_corpus_anchors",
        "schema": "fix12-agent36-p16-anchors-v1",
        "note": (
            "static original-exe byte anchors + recovered-model/golden checks; "
            "synthetic corpus is not an original runtime capture, no console run"
        ),
        "model_checks": check_models(),
        "corpus_checks": check_corpus(),
    }
    if skip_exe:
        result["exe"] = {"skipped": True}
    else:
        if exe_path is None or not exe_path.is_file():
            raise AnchorError(
                f"original exe not found: {exe_path} "
                "(use --skip-exe for model/corpus-only checks)"
            )
        result["exe"] = check_exe(exe_path)
    result["status"] = "pass"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Verify original-exe byte anchors and refreshed p16_agent38 parity "
            "corpus pins for fix12 agent-36."
        )
    )
    parser.add_argument(
        "--exe",
        default=os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE)),
        help="path to the original shipping executable",
    )
    parser.add_argument(
        "--out",
        default="",
        help="optional path to write the JSON evidence report",
    )
    parser.add_argument(
        "--skip-exe",
        action="store_true",
        help="run only recovered-model + committed-corpus checks",
    )
    args = parser.parse_args(argv)
    try:
        payload = run(Path(args.exe), args.skip_exe)
    except AnchorError as exc:
        print(json.dumps({"status": "fail", "error": str(exc)}, sort_keys=True))
        return 1
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
