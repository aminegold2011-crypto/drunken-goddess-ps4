#!/usr/bin/env python3
"""Self-tests for agent-27's p49 independent audit / signature pack tool.

Run against the two extracted owner bundles on branch origin/agent-37/p49:

  python tests/rev/test_p49_agent27_audit.py \
    --boot-bundle C:\\dgps4-a27\\work\\owner_p49\\analysis\\rev\\captures\\p49\\boot_title \
    --late-bundle C:\\dgps4-a27\\work\\owner_p49\\analysis\\rev\\captures\\p49\\late_flow \
    --p02-refs C:\\dgps4-a27\\work\\owner_p49\\tools\\rev\\capture\\refs\\p02_golden_refs.json

No third-party modules; all mutations happen on temporary copies.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "rev" / "capture"))
import p49_agent27_audit as audit  # noqa: E402

DEFAULT_CFG = REPO / "tools" / "rev" / "capture"


def rewrite_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8", newline="\n")


def run_tests(args) -> int:
    boot = Path(args.boot_bundle)
    late = Path(args.late_bundle)
    ledger_path = Path(args.ledger)
    plan_path = Path(args.plan)
    p02_path = Path(args.p02_refs)
    ledger = audit.load_ledger(ledger_path)
    results: list[tuple[str, bool, str]] = []

    def check(name: str, fn) -> None:
        try:
            detail = fn()
            results.append((name, True, str(detail or "")))
        except Exception as exc:  # noqa: BLE001
            results.append((name, False, f"{type(exc).__name__}: {exc}"))

    def t_valid_audit():
        rb = audit.audit_bundle(boot, ledger=ledger)
        rl = audit.audit_bundle(late, ledger=ledger)
        assert rb["ok"] and rl["ok"], (rb["errors"], rl["errors"])
        assert rb["visual_review"]["reviewed_tags"] == 13
        assert rl["visual_review"]["reviewed_tags"] == 21
        assert rb["visual_review"]["corrections_applied"] == 4
        assert rl["visual_review"]["corrections_applied"] == 2
        assert rb["effective_labels"]["11_opening_quote"] == "opening_cutscene_partial"
        assert rl["effective_labels"]["search_talk_menu"] == "talk_dialogue_partial"
        assert rb["checks"]["visual_ledger_reviewed"] and rl["checks"]["visual_ledger_reviewed"]
        assert rb["run_result"]["records"] == 217 and rb["trace"]["records"] == 216
        assert rb["warnings"] == ["run_result.records 217 != trace record count 216"]
        assert all(s["frame_sha256_recomputed"] == s["frame_sha256"] for s in rb["shots"] + rl["shots"])
        return f"boot 13 shots / late 21 shots ok, 4+2 corrections, 34 BGRA frame hashes recomputed"

    def t_tamper_frame_sha():
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "boot_title"
            shutil.copytree(boot, dst)
            mp = dst / "manifest.json"
            m = json.loads(mp.read_text(encoding="utf-8"))
            m["shots"][0]["frame_sha256"] = "0" * 64
            rewrite_json(mp, m)
            rep = audit.audit_bundle(dst, ledger=ledger)
            assert not rep["ok"]
            assert any("reconstructed BGRA" in e for e in rep["errors"]), rep["errors"]
            assert any("trace frame_sha256 mismatch" in e for e in rep["errors"]), rep["errors"]
            return f"rejected with {len(rep['errors'])} errors"

    def t_tamper_b64():
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "boot_title"
            shutil.copytree(boot, dst)
            p = dst / "shots" / "001_01_lang_select.png.b64"
            raw = p.read_bytes()
            i = len(raw) // 2
            p.write_bytes(raw[:i] + bytes([raw[i] ^ 1]) + raw[i + 1:])
            rep = audit.audit_bundle(dst, ledger=ledger)
            assert not rep["ok"]
            assert any("b64_sha256 mismatch" in e for e in rep["errors"]), rep["errors"]
            assert any("png_sha256 mismatch" in e for e in rep["errors"]), rep["errors"]
            return f"rejected with {len(rep['errors'])} errors"

    def t_tamper_total():
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "boot_title"
            shutil.copytree(boot, dst)
            mp = dst / "manifest.json"
            m = json.loads(mp.read_text(encoding="utf-8"))
            m["total_png_bytes"] += 1
            rewrite_json(mp, m)
            rep = audit.audit_bundle(dst, ledger=ledger)
            assert not rep["ok"]
            assert any("total_png_bytes mismatch" in e for e in rep["errors"]), rep["errors"]
            return rep["errors"][0]

    def t_tamper_ledger_claim():
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "boot_title"
            shutil.copytree(boot, dst)
            led = json.loads(ledger_path.read_text(encoding="utf-8"))
            for c in led["corrections"]:
                if c["bundle"] == "boot_title" and c["tag"] == "11_opening_quote":
                    c["fields"]["state"]["claimed"] = "not_in_manifest"
            bad_ledger = audit.load_ledger(ledger_path)
            bad_ledger["corrections"] = led["corrections"]
            rep = audit.audit_bundle(dst, ledger=bad_ledger)
            assert not rep["ok"]
            assert any("claimed value does not match manifest" in e for e in rep["errors"]), rep["errors"]
            return rep["errors"][0]

    def t_pack():
        p1 = audit.build_pack(boot, late, ledger_path, plan_path, p02_path, "test")
        p2 = audit.build_pack(boot, late, ledger_path, plan_path, p02_path, "test")
        assert p1 == p2, "pack build is not deterministic"
        assert len(p1["sigs"]) == 33
        assert "boot_opening_quote" not in p1["sigs"]
        sep = p1["separability"]
        assert sep["pack_size"] == 33 and sep["pair_count"] == 528
        first = sep["closest_pairs"][0]
        assert first == {"a": "late_talk_dialogue_partial", "b": "late_talk_prompt_bottoms_up", "mad": 0.997}, first
        assert len(sep["pairs_below"]["4.0"]) == 10
        return f"33 sigs, 528 pairs, deterministic, closest MAD {first['mad']}"

    def t_provenance():
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sigs.json"
            pack = audit.build_pack(boot, late, ledger_path, plan_path, p02_path, "test")
            p.write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")
            refs = audit.audit_refs(p, {"boot_title": boot, "late_flow": late}, p02_path, 0.0, 4.5)
            assert refs["provenance_checked"] == 33, refs["provenance_checked"]
            assert refs["provenance_mismatches"] == [], refs["provenance_mismatches"]
            assert refs["unmatched_refs"] == [], refs["unmatched_refs"]
            assert refs["ref_count"] == 33 and refs["frame_count"] == 34
            return "33/33 sigs match their own source frame at MAD 0.0"

    check("valid_audit", t_valid_audit)
    check("tamper_frame_sha256", t_tamper_frame_sha)
    check("tamper_b64_byte", t_tamper_b64)
    check("tamper_total_png_bytes", t_tamper_total)
    check("tamper_ledger_claim", t_tamper_ledger_claim)
    check("pack_deterministic_separability", t_pack)
    check("pack_provenance", t_provenance)

    passed = 0
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")
        passed += int(ok)
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--boot-bundle", required=True)
    ap.add_argument("--late-bundle", required=True)
    ap.add_argument("--ledger", default=str(DEFAULT_CFG / "p49_agent27_visual_ledger.json"))
    ap.add_argument("--plan", default=str(DEFAULT_CFG / "p49_agent27_sig_plan.json"))
    ap.add_argument("--p02-refs", required=True)
    return run_tests(ap.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
