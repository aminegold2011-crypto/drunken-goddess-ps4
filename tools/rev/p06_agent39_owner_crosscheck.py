#!/usr/bin/env python3
"""Independent cross-check of the owner p06 deliverables (agent-1) from an
extracted owner checkout.

What it does:
  1. runs owner oracle --check and owner raw-PE probe --check;
  2. verifies the committed owner vectors hash/size and counts;
  3. replays every owner soul_eligibility vector through agent-39's Unicorn
     emulation of the original 0x144e2f600 code;
  4. probes owner-oracle vs native-code divergences for C02 and final-level mode;
  5. audits the C06 ResultIndex constructor address documented by the owner.

Requires: Python 3.10+, unicorn (for p06_agent39_probe), an owner p06 worktree,
and the original shipping exe.

Example:
  python tools/rev/p06_agent39_owner_crosscheck.py \
      --owner-root C:/path/to/agent-1-p06-worktree \
      --emit analysis/rev/p06_agent39_owner_crosscheck.json --check
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import p06_agent39_probe as probe  # noqa: E402

EXPECTED_OWNER_SHA256 = "e5abadb98f273a4c76db14ff39f97098d4cb7145640f2ec7d02a3bdec40d3ea4"
EXPECTED_OWNER_SIZE = 91870
OWNER_VECTORS_REL = "analysis/gameplay/p06_search_rules_vectors.json"
OWNER_ORACLE_REL = "tools/gameplay/p06_search_rules_oracle.py"
OWNER_PROBE_REL = "tools/rev/p06_search_rules_probe.py"
OWNER_DOC_REL = "docs/gameplay/search_rules_recovered.md"
OWNER_DOC_JSON_REL = "analysis/gameplay/search_rules_recovered.json"
OWNER_REPORT_REL = "reports/tasks/p06.md"


def run_cmd(args: list[str]) -> dict:
    cp = subprocess.run(args, capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    return {
        "returncode": cp.returncode,
        "stdout": [ln for ln in cp.stdout.strip().splitlines()],
        "stderr": [ln for ln in cp.stderr.strip().splitlines()],
    }


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def to_emu_input(owner_soul: dict, owner_ctx: dict,
                 progress_present: bool = True, unlocked_drinks=None) -> dict:
    names = set()
    names.add(owner_soul.get("id", "a"))
    names.update(owner_soul.get("required_souls") or [])
    names.update((owner_ctx.get("acquired") or {}).keys())
    mapping = {name: 1000 + i for i, name in enumerate(sorted(names))}
    our_soul = {
        "enabled": bool(owner_soul.get("enabled", True)),
        "category": 1 if owner_soul.get("unique", False) else 0,
        "soul_id": mapping[owner_soul.get("id", "a")],
        "min_level": int(owner_soul.get("min_level", 0)),
        "allowed_levels": [int(x) for x in (owner_soul.get("allowed_levels") or [])],
        "min_phase": int(owner_soul.get("min_phase", 0)),
        "required_special_drinks": int(owner_soul.get("required_special_drinks", 0)),
        "required_souls": [mapping[x] for x in (owner_soul.get("required_souls") or [])],
        "required_flag_key": 777 if owner_soul.get("required_flag", False) else 0,
        "grant_key_items": int(owner_soul.get("final_level_flag", 0)),
    }
    flags = {"777": bool(owner_ctx.get("final_flag", False))}
    return {
        "soul": our_soul,
        "progress": {
            "present": bool(progress_present),
            "final_level": bool(owner_ctx.get("has_final_level_flag", False))
            if progress_present else False,
            "flags": flags if progress_present else {},
        },
        "level": int(owner_ctx.get("level", 0)),
        "phase": int(owner_ctx.get("phase", 0)),
        "acquired": {str(mapping[k]): int(v)
                     for k, v in (owner_ctx.get("acquired") or {}).items()},
        "unlocked_drinks": unlocked_drinks or [],
    }


def build_document(owner_root: Path, exe_path: Path) -> dict:
    errors: list[str] = []
    raw = exe_path.read_bytes()
    exe_info = {
        "size": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size_ok": len(raw) == probe.EXPECTED_SIZE,
        "sha256_ok": hashlib.sha256(raw).hexdigest() == probe.EXPECTED_SHA256,
    }
    if not exe_info["size_ok"] or not exe_info["sha256_ok"]:
        errors.append("exe size/sha mismatch")
    pe = probe.PEImage(raw)

    # 1) Owner files exist.
    required = {
        "vectors": owner_root / OWNER_VECTORS_REL,
        "oracle": owner_root / OWNER_ORACLE_REL,
        "probe": owner_root / OWNER_PROBE_REL,
        "doc": owner_root / OWNER_DOC_REL,
        "doc_json": owner_root / OWNER_DOC_JSON_REL,
        "report": owner_root / OWNER_REPORT_REL,
    }
    for key, path in required.items():
        if not path.is_file():
            errors.append("missing owner file %s (%s)" % (key, path))

    vectors_path = required["vectors"]
    vectors_bytes = vectors_path.read_bytes() if vectors_path.is_file() else b""
    owner_vectors = json.loads(vectors_bytes.decode("utf-8")) if vectors_bytes else {}
    vectors_sha = hashlib.sha256(vectors_bytes).hexdigest() if vectors_bytes else ""
    vector_count = len(owner_vectors.get("vectors", []))
    rule_counts: dict[str, int] = {}
    for v in owner_vectors.get("vectors", []):
        rule_counts[v["rule"]] = rule_counts.get(v["rule"], 0) + 1
    owner_vectors_info = {
        "path": OWNER_VECTORS_REL,
        "size": len(vectors_bytes),
        "expected_size": EXPECTED_OWNER_SIZE,
        "sha256": vectors_sha,
        "expected_sha256": EXPECTED_OWNER_SHA256,
        "size_ok": len(vectors_bytes) == EXPECTED_OWNER_SIZE,
        "sha256_ok": vectors_sha == EXPECTED_OWNER_SHA256,
        "vector_count": vector_count,
        "by_u": owner_vectors.get("vectors_by_u", {}),
        "soul_eligibility_vector_count": rule_counts.get("soul_eligibility", 0),
        "cond_result_index_vector_count": rule_counts.get("cond_result_index", 0),
        "compare_op_vector_count": rule_counts.get("compare_op", 0),
    }
    if not owner_vectors_info["sha256_ok"] or not owner_vectors_info["size_ok"]:
        errors.append("owner vectors size/sha256 mismatch")

    # 2) Run owner oracle and owner probe checks.
    oracle_check = run_cmd([
        sys.executable, str(required["oracle"]), "--root", str(owner_root), "--check",
    ]) if required["oracle"].is_file() else {"returncode": -1, "stdout": [], "stderr": ["missing"]}
    oracle_check_ok = (
        oracle_check["returncode"] == 0
        and any("CHECK OK" in ln for ln in oracle_check["stdout"])
        and any("RESULT: PASS" in ln for ln in oracle_check["stdout"])
    )
    if not oracle_check_ok:
        errors.append("owner oracle --check failed")

    probe_check = run_cmd([
        sys.executable, str(required["probe"]), "--exe", str(exe_path), "--check",
    ]) if required["probe"].is_file() else {"returncode": -1, "stdout": [], "stderr": ["missing"]}
    probe_checks_match = None
    for ln in probe_check["stdout"]:
        m = re.search(r"checks (\d+)/(\d+) passed; failed=(\d+)", ln)
        if m:
            probe_checks_match = tuple(int(x) for x in m.groups())
    probe_check_ok = (
        probe_check["returncode"] == 0
        and probe_checks_match is not None
        and probe_checks_match[0] == probe_checks_match[1]
        and probe_checks_match[2] == 0
    )
    if not probe_check_ok:
        errors.append("owner probe --check failed")

    # 3) C06 address audit.
    def count_addr(path: Path, needle: str) -> int:
        if not path.is_file():
            return 0
        return path.read_text(encoding="utf-8", errors="ignore").lower().count(needle.lower())

    audit_files = {
        "docs/gameplay/search_rules_recovered.md": required["doc"],
        "analysis/gameplay/search_rules_recovered.json": required["doc_json"],
        "reports/tasks/p06.md": required["report"],
        "tools/gameplay/p06_search_rules_oracle.py": required["oracle"],
        "tools/rev/p06_search_rules_probe.py": required["probe"],
    }
    cited_counts = {k: count_addr(p, "0x144479600") for k, p in audit_files.items()}
    correct_counts = {k: count_addr(p, "0x14448f6f0") for k, p in audit_files.items()}
    ctor_expected = next(x[2] for x in probe.ANCHORS if x[0] == "resultindex_ctor")
    bogus_expected = next(x[2] for x in probe.ANCHORS if x[0] == "bogus_c06_address")
    ctor_bytes = pe.read_va(0x14448F6F0, len(bytes.fromhex(ctor_expected))).hex()
    bogus_bytes = pe.read_va(0x144479600, len(bytes.fromhex(bogus_expected))).hex()
    c06_audit = {
        "correct_ctor_va": "0x14448f6f0",
        "correct_ctor_bytes": ctor_bytes,
        "correct_ctor_bytes_ok": ctor_bytes == ctor_expected,
        "cited_caveat_va": "0x144479600",
        "cited_caveat_bytes": bogus_bytes,
        "cited_caveat_bytes_ok": bogus_bytes == bogus_expected,
        "cited_mentions_by_file": cited_counts,
        "correct_mentions_by_file": correct_counts,
        "probe_uses_correct_ctor_address": correct_counts["tools/rev/p06_search_rules_probe.py"] >= 1,
        "probe_uses_cited_address": cited_counts["tools/rev/p06_search_rules_probe.py"] > 0,
        "docs_still_cite_wrong_address": (
            cited_counts["docs/gameplay/search_rules_recovered.md"] > 0
            and correct_counts["docs/gameplay/search_rules_recovered.md"] == 0
        ),
    }
    if not c06_audit["correct_ctor_bytes_ok"] or not c06_audit["cited_caveat_bytes_ok"]:
        errors.append("C06 audit raw bytes mismatch")
    if not c06_audit["probe_uses_correct_ctor_address"]:
        errors.append("owner probe does not anchor 0x14448f6f0")
    if not c06_audit["docs_still_cite_wrong_address"]:
        errors.append("expected C06 doc caveat address discrepancy not found")

    # 4) Native anchors (raw bytes, independent of owner probe).
    native_anchor_ids = [
        "elig_entry", "elig_c02_branch", "elig_final_level_gate",
        "helper_filter", "resultindex_ctor", "resultindex_ctor_tail",
        "resultindex_eval", "compare_dispatch", "bogus_c06_address",
    ]
    anchor_by_id = {a[0]: a for a in probe.ANCHORS}
    native_anchors = []
    for aid in native_anchor_ids:
        _i, va, expected, note = anchor_by_id[aid]
        actual = pe.read_va(va, len(bytes.fromhex(expected))).hex()
        ok = actual == expected
        if not ok:
            errors.append("native anchor %s mismatch" % aid)
        native_anchors.append({
            "id": aid, "va": "0x%x" % va, "bytes": actual, "ok": ok, "note": note,
        })

    # 5) Replay owner soul_eligibility vectors on native Unicorn emulator.
    emu = probe.Emulator(pe)
    oracle_mod = None
    if required["oracle"].is_file():
        try:
            oracle_mod = load_module(required["oracle"], "p06_owner_oracle_xcheck")
        except Exception as exc:
            errors.append("cannot import owner oracle: %s" % exc)
    owner_elig_vectors = [
        v for v in owner_vectors.get("vectors", []) if v["rule"] == "soul_eligibility"
    ]
    elig_replay = []
    agree = 0
    for vec in owner_elig_vectors:
        emu_inp = to_emu_input(vec["input"]["soul"], vec["input"]["ctx"])
        actual, aux = emu.run_eligibility(emu_inp)
        expected = bool(vec["expected"])
        oracle_val = None
        if oracle_mod is not None:
            try:
                oracle_val = bool(oracle_mod.soul_eligibility(
                    vec["input"]["soul"], vec["input"]["ctx"]))
            except Exception as exc:
                errors.append("owner oracle call failed on %s: %s" % (vec["id"], exc))
        ok = actual == expected
        if ok:
            agree += 1
        else:
            errors.append("owner eligibility vector %s disagrees with native emulator" % vec["id"])
        if oracle_val is not None and oracle_val != expected:
            errors.append("owner oracle differs from its committed vector %s" % vec["id"])
        elig_replay.append({
            "id": vec["id"],
            "owner_expected": expected,
            "owner_oracle_value": oracle_val,
            "native_actual": bool(actual),
            "agree": ok,
            "emu_input": emu_inp,
            "aux": aux,
        })

    # 6) Oracle-model vs native-code probes (C02 + final-level ordering).
    def case(cid, owner_soul, owner_ctx, *, progress_present=True,
             unlocked_drinks=None, expect_owner=None, expect_native=None,
             note=""):
        emu_inp = to_emu_input(owner_soul, owner_ctx,
                               progress_present=progress_present,
                               unlocked_drinks=unlocked_drinks)
        native_val, _aux = emu.run_eligibility(emu_inp)
        owner_val = None
        if oracle_mod is not None:
            owner_val = bool(oracle_mod.soul_eligibility(owner_soul, owner_ctx))
        if expect_owner is not None and owner_val != expect_owner:
            errors.append("probe case %s: owner returned %r, expected %r" % (
                cid, owner_val, expect_owner))
        if expect_native is not None and native_val != expect_native:
            errors.append("probe case %s: native returned %r, expected %r" % (
                cid, native_val, expect_native))
        return {
            "id": cid,
            "owner_soul": owner_soul,
            "owner_ctx": owner_ctx,
            "unlocked_drinks": unlocked_drinks or [],
            "progress_present": progress_present,
            "owner_oracle_value": owner_val,
            "native_value": bool(native_val),
            "disagree": owner_val is not None and owner_val != bool(native_val),
            "note": note,
        }

    cases = [
        case("c02_required_drinks_no_progress",
             {"id": "x", "unique": True, "required_special_drinks": 4},
             {"acquired": {}, "level": 1, "phase": 0},
             progress_present=False, expect_owner=True, expect_native=False,
             note="owner oracle ignores required_special_drinks; native rejects when progress is null"),
        case("c02_required_drinks_progress_empty",
             {"id": "x", "unique": True, "required_special_drinks": 4},
             {"acquired": {}, "level": 1, "phase": 0},
             progress_present=True, unlocked_drinks=[],
             expect_owner=True, expect_native=False,
             note="native counts unique enabled special non-draw-only drinks; zero < 4"),
        case("c02_required_drinks_met_control",
             {"id": "x", "unique": True, "required_special_drinks": 2},
             {"acquired": {}, "level": 1, "phase": 0},
             progress_present=True,
             unlocked_drinks=[{"drink_id": 10 + i, "enabled": 1, "special": 1, "draw_only": 0}
                              for i in range(2)],
             expect_owner=True, expect_native=True,
             note="both true, but owner ignores the requirement"),
        case("c02_required_zero_control",
             {"id": "x", "unique": True, "required_special_drinks": 0},
             {"acquired": {}, "level": 1, "phase": 0},
             progress_present=False, expect_owner=True, expect_native=True,
             note="requirement <= 0 skips C02 entirely; no progress required"),
        case("final_level_skips_min_level",
             {"id": "x", "unique": True, "min_level": 5, "final_level_flag": 0},
             {"acquired": {}, "level": 1, "phase": 0, "has_final_level_flag": True},
             expect_owner=False, expect_native=True,
             note="native enters final-level mode before min-level gate and skips it"),
        case("final_level_skips_phase",
             {"id": "x", "unique": True, "min_phase": 5, "final_level_flag": 0},
             {"acquired": {}, "level": 1, "phase": 0, "has_final_level_flag": True},
             expect_owner=False, expect_native=True,
             note="native final-level mode skips phase gate"),
        case("final_level_skips_allowed_levels",
             {"id": "x", "unique": True, "allowed_levels": [9], "final_level_flag": 0},
             {"acquired": {}, "level": 1, "phase": 0, "has_final_level_flag": True},
             expect_owner=False, expect_native=True,
             note="native final-level mode skips allowed-levels gate"),
        case("final_level_skips_required_flag",
             {"id": "x", "unique": True, "required_flag": True, "final_level_flag": 0},
             {"acquired": {}, "level": 1, "phase": 0,
              "has_final_level_flag": True, "final_flag": False},
             expect_owner=False, expect_native=True,
             note="native final-level mode skips +0x138 flag check (r15b=1)"),
        case("final_level_required_souls_still_checked",
             {"id": "x", "unique": True, "required_souls": ["r1"], "final_level_flag": 0},
             {"acquired": {}, "level": 1, "phase": 0, "has_final_level_flag": True},
             expect_owner=False, expect_native=False,
             note="RequiredSoulIDs loop runs in final-level mode"),
        case("final_level_grant_items_reject_control",
             {"id": "x", "unique": True, "final_level_flag": 1},
             {"acquired": {}, "level": 1, "phase": 0, "has_final_level_flag": True},
             expect_owner=False, expect_native=False,
             note="+0x198 count nonzero rejects in final-level mode"),
        case("ordinary_flag_satisfied_control",
             {"id": "x", "unique": True, "required_flag": True},
             {"acquired": {}, "level": 1, "phase": 0, "final_flag": True},
             expect_owner=True, expect_native=True,
             note="normal (non-final) keyed flag check satisfied"),
        case("ordinary_flag_unsatisfied_control",
             {"id": "x", "unique": True, "required_flag": True},
             {"acquired": {}, "level": 1, "phase": 0, "final_flag": False},
             expect_owner=False, expect_native=False,
             note="normal (non-final) keyed flag check unsatisfied"),
    ]

    # 7) Owner source/documentation claims.
    oracle_src = required["oracle"].read_text(encoding="utf-8", errors="ignore") \
        if required["oracle"].is_file() else ""
    probe_src = required["probe"].read_text(encoding="utf-8", errors="ignore") \
        if required["probe"].is_file() else ""
    doc_src = required["doc"].read_text(encoding="utf-8", errors="ignore") \
        if required["doc"].is_file() else ""
    # Owner oracle condition uses soul.get("final_flag") via ctx; ignore.
    source_audit = {
        "owner_oracle_mentions_required_special_drinks": "required_special" in oracle_src,
        "owner_oracle_mentions_0x124": "0x124" in oracle_src,
        "owner_oracle_soul_eligibility_has_final_level_check": (
            "has_final_level_flag" in oracle_src
        ),
        "owner_probe_mentions_correct_14448f6f0": "14448f6f0" in probe_src.lower(),
        "owner_probe_mentions_c02_helper_144dcdac0": "144dcdac0" in probe_src.lower(),
        "owner_doc_claims_14_emulated_vectors": "14 emulated vectors" in doc_src,
        "owner_committed_soul_eligibility_vectors": owner_vectors_info["soul_eligibility_vector_count"],
    }
    if source_audit["owner_oracle_mentions_required_special_drinks"]:
        errors.append("owner oracle unexpectedly models required_special_drinks")
    if not source_audit["owner_probe_mentions_correct_14448f6f0"]:
        errors.append("owner probe missing correct ResultIndex ctor anchor")

    # Expected disagreements are findings, not failures; but at least one
    # owner-oracle vs native disagreement must be observed.
    disagreement_ids = [c["id"] for c in cases if c["disagree"]]
    if not disagreement_ids:
        errors.append("no owner-oracle vs native divergence observed (emulation issue?)")

    doc = {
        "schema": "p06-agent39-owner-crosscheck-v1",
        "generator": "tools/rev/p06_agent39_owner_crosscheck.py",
        "exe": exe_info,
        "owner_vectors": owner_vectors_info,
        "owner_oracle_check": {
            "returncode": oracle_check["returncode"],
            "ok": oracle_check_ok,
            "stdout": oracle_check["stdout"],
            "stderr": oracle_check["stderr"],
        },
        "owner_probe_check": {
            "returncode": probe_check["returncode"],
            "ok": probe_check_ok,
            "checks_passed": probe_checks_match[0] if probe_checks_match else None,
            "checks_total": probe_checks_match[1] if probe_checks_match else None,
            "checks_failed": probe_checks_match[2] if probe_checks_match else None,
            "stdout": probe_check["stdout"],
            "stderr": probe_check["stderr"],
        },
        "c06_address_audit": c06_audit,
        "source_audit": source_audit,
        "native_anchors": native_anchors,
        "owner_eligibility_replay": {
            "vector_count": len(elig_replay),
            "agree": agree,
            "mismatches": [r["id"] for r in elig_replay if not r["agree"]],
            "vectors": elig_replay,
        },
        "oracle_vs_native_cases": cases,
        "oracle_vs_native_disagreement_ids": disagreement_ids,
        "ok": not errors,
        "errors": sorted(errors),
    }
    return doc


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--owner-root", required=True, help="path to owner p06 checkout")
    ap.add_argument("--exe", default=str(probe.DEFAULT_EXE), help="path to original exe")
    ap.add_argument("--emit", metavar="PATH", help="write deterministic crosscheck JSON")
    ap.add_argument("--check", action="store_true", help="return nonzero if any check fails")
    ap.add_argument("--expect-json", metavar="PATH", help="compare generated JSON with saved file")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    args = ap.parse_args(argv)

    owner_root = Path(args.owner_root).resolve()
    exe = Path(args.exe)
    if not owner_root.is_dir():
        print("MISSING OWNER ROOT: %s" % owner_root, file=sys.stderr)
        return 2
    if not exe.is_file():
        print("MISSING EXE: %s" % exe, file=sys.stderr)
        return 2
    try:
        doc = build_document(owner_root, exe)
    except RuntimeError as exc:
        print("CROSSCHECK ERROR: %s" % exc, file=sys.stderr)
        return 2
    text = dumps(doc)
    data = text.encode("utf-8")
    ok = doc["ok"]

    if args.emit:
        out = Path(args.emit)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        print("wrote %s (%d bytes, sha256 %s)" % (
            out, len(data), hashlib.sha256(data).hexdigest()))
    if args.expect_json:
        saved = Path(args.expect_json)
        if not saved.is_file():
            print("CHECK FAIL: missing " + str(saved))
            return 1
        if saved.read_bytes() != data:
            print("CHECK FAIL: generated JSON differs from " + str(saved))
            ok = False
        else:
            print("CHECK OK: %s sha256=%s" % (saved, hashlib.sha256(data).hexdigest()))

    if args.json:
        print(text, end="")
    else:
        ov = doc["owner_vectors"]
        print("owner vectors: %d bytes sha256=%s ok=%s count=%d" % (
            ov["size"], ov["sha256"], ov["sha256_ok"], ov["vector_count"]))
        print("owner oracle --check: rc=%d ok=%s" % (
            doc["owner_oracle_check"]["returncode"], doc["owner_oracle_check"]["ok"]))
        pc = doc["owner_probe_check"]
        print("owner probe --check: rc=%d ok=%s checks=%s/%s failed=%s" % (
            pc["returncode"], pc["ok"], pc["checks_passed"], pc["checks_total"],
            pc["checks_failed"]))
        er = doc["owner_eligibility_replay"]
        print("owner eligibility replay: %d/%d agree" % (er["agree"], er["vector_count"]))
        print("oracle_vs_native disagreements: %s" % (
            ",".join(doc["oracle_vs_native_disagreement_ids"]) or "none"))
        ca = doc["c06_address_audit"]
        print("C06 audit: correct=0x14448f6f0 in_probe=%s docs_still_cite_0x144479600=%s" % (
            ca["probe_uses_correct_ctor_address"], ca["docs_still_cite_wrong_address"]))
        for err in doc["errors"]:
            print("ERROR: " + err)
        print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    if args.check or args.expect_json:
        return 0 if ok else 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
