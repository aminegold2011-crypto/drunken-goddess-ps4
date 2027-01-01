#!/usr/bin/env python3
"""fix12 / agent-40: original-Kismet evidence for the BustBartender bIsRecoverCoinFlip gate.

Consumes derived `tools/gameplay/state_probe` JSON (CUE4Parse; no raw package bytes) already
committed under `reports/evidence/fix12/agent-40/`:

  * probe_ga_skill_effect_recover_by_coinflip.json  (GA_SkillEffect_RecoverByCoinFlip)
  * probe_bp_skill_effect_recover_by_coinflip.json  (BP_SkillEffect_RecoverByCoinFlip)
  * scan_recover_coinflip.json                      (3,672-package reference scan for bIsRecoverCoinFlip)

What the original UE5.8 cooked Blueprints prove:

  * Only two packages in the 3,672-package Bacchus scan mention `bIsRecoverCoinFlip`:
    GA_MainGameState_BustBartender.uasset (the @6117 gate reader, agent-46 digest) and
    GA_SkillEffect_RecoverByCoinFlip.uasset (the writer).
  * BP_SkillEffect_RecoverByCoinFlip.Activate @29 calls BCS_InstancedObject.Activate @29,
    reads BCS_MainGameSubsystem @39 and grants+activates GA_SkillEffect_RecoverByCoinFlip_C
    once through BCS_MainGameDirector.AbilitySystem (K2_GiveAbilityAndActivateOnce @69),
    then calls virtual OnEnd @10.
  * GA_SkillEffect_RecoverByCoinFlip.K2_ActivateAbility @27 -> PreloadCoinFlipAssets @27,
    GetWorldSubsystem(BCS_MainGameSubsystem) @39, sets bIsRecoverCoinFlip = true @69.
    K2_OnEndAbility @107 sets bIsRecoverCoinFlip = false @137 and jumps to
    ReleaseCoinFlipAssets @10.
  * Therefore `bIsRecoverCoinFlip` is true only while the RecoverByCoinFlip ability is
    active. On the default BustBartender activation (flag false) the original executes
    @6168 localcall Bust -> MarkFamWon @4349 -> single RunScriptAsync @4546 -> pop @4962
    and never reaches Start CoinFlip @6153 / WB_CoinFlip @4963 + @5035.

The tool derives a deterministic digest, asserts invariants and prints a compact summary.
It changes no production code and defines no gameplay formulas. Static cooked-Blueprint
evidence only; the moment the RecoverByCoinFlip skill can be granted at runtime (external
caller of BP_SkillEffect_RecoverByCoinFlip was not found by name scan) remains
B_RUNTIME_CAPTURE / unproven.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

SCHEMA = "dgps4.fix12_agent40.recover_coinflip_probe/1"

DEFAULT_EVIDENCE_DIR = os.path.join("reports", "evidence", "fix12", "agent-40")

FILES = {
    "ga_probe": "probe_ga_skill_effect_recover_by_coinflip.json",
    "bp_probe": "probe_bp_skill_effect_recover_by_coinflip.json",
    "scan": "scan_recover_coinflip.json",
}

PINS = {
    "ga_probe": "5d657060d70efadf9b8d4848710da2c10eb356609154bbc48edeccdff7c29316",
    "bp_probe": "03fb5daae676bf663606eaee9ec950564d89299beeeac093c251c67822a4c31c",
    "scan": "49710105d5bf2d2cc83e0aca6a4049f99db11dbd31f87dc9e0051009623c5ef5",
}

STMT_RE = re.compile(r"^(EX_\w+)<EX_\w+>@(\d+)\b")
ENTRY_RE = re.compile(r"EX_IntConst\(Value=(\d+)\)")
SUB_RE = re.compile(r"^\s*(EX_[A-Za-z]+)\b", re.M)

FLAG_PATH = "Path:[bIsRecoverCoinFlip]"
SUBSYSTEM_OWNER = "ResolvedOwner:Class'/Script/Bacchus.BCS_MainGameSubsystem'"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: str):
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), raw


def parse_function(fn: dict) -> dict:
    stmts = fn.get("kismet") or []
    by_offset: dict[int, str] = {}
    order: list[int] = []
    for raw in stmts:
        m = STMT_RE.match(str(raw))
        if not m:
            continue
        off = int(m.group(2))
        by_offset[off] = str(raw)
        order.append(off)
    return {
        "name": fn.get("name"),
        "export_index": fn.get("export_index"),
        "statement_count": len(stmts),
        "offsets": order,
        "by_offset": by_offset,
    }


def entry_point(parsed: dict) -> int | None:
    for off in parsed["offsets"]:
        raw = parsed["by_offset"][off]
        if "EX_LocalFinalFunction" in raw and ":ExecuteUbergraph_" in raw:
            m = ENTRY_RE.search(raw)
            if m:
                return int(m.group(1))
    return None


def probe_asset(probe: dict, file_substr: str) -> dict:
    matches = [a for a in probe.get("assets", []) if file_substr in a.get("file", "")]
    if len(matches) != 1:
        raise ValueError("asset %r matched %d packages" % (file_substr, len(matches)))
    asset = matches[0]
    functions = {}
    for exp in asset.get("exports", []):
        if exp.get("kind") == "function":
            functions[exp["name"]] = parse_function(exp)
    return {
        "file": asset.get("file"),
        "export_count": len(asset.get("exports", [])),
        "exports": [
            {"index": e.get("export_index"), "name": e.get("name"), "kind": e.get("kind")}
            for e in asset.get("exports", [])
        ],
        "functions": functions,
    }


def has(raw: str, *needles: str) -> bool:
    return all(n in raw for n in needles)


def build_digest(evidence_dir: str) -> dict:
    files: dict[str, dict] = {}
    raw_data: dict[str, bytes] = {}
    for key, name in FILES.items():
        path = os.path.join(evidence_dir, name)
        with open(path, "rb") as fh:
            raw = fh.read()
        raw_data[key] = raw
        files[key] = {
            "name": name,
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "pin_ok": sha256_bytes(raw) == PINS[key],
        }

    ga_probe = json.loads(raw_data["ga_probe"].decode("utf-8"))
    bp_probe = json.loads(raw_data["bp_probe"].decode("utf-8"))
    scan = json.loads(raw_data["scan"].decode("utf-8"))

    ga = probe_asset(ga_probe, "GA_SkillEffect_RecoverByCoinFlip.uasset")
    bp = probe_asset(bp_probe, "BP_SkillEffect_RecoverByCoinFlip.uasset")

    gub = ga["functions"]["ExecuteUbergraph_GA_SkillEffect_RecoverByCoinFlip"]
    bub = bp["functions"]["ExecuteUbergraph_BP_SkillEffect_RecoverByCoinFlip"]
    ga_act = ga["functions"]["K2_ActivateAbility"]
    ga_end = ga["functions"]["K2_OnEndAbility"]
    bp_act = bp["functions"]["Activate"]

    def raw_at(fn: dict, off: int) -> str:
        return fn["by_offset"].get(off, "")

    ga_flag_true = raw_at(gub, 69)
    ga_flag_false = raw_at(gub, 137)
    ga_flag_writes = [
        off
        for off in gub["offsets"]
        if "bIsRecoverCoinFlip" in raw_at(gub, off) and "EX_LetBool" in raw_at(gub, off)
    ]

    bp_grant = raw_at(bub, 69)

    scan_matches = sorted(m.get("file", "") for m in scan.get("matches", []))

    facts = {
        "scan": {
            "packages_scanned": scan.get("packages_scanned"),
            "packages_failed": scan.get("packages_failed"),
            "matching_packages": scan.get("matching_packages"),
            "files": scan_matches,
        },
        "ga": {
            "file": ga["file"],
            "exports": ga["export_count"],
            "functions": {
                name: {
                    "statement_count": fn["statement_count"],
                    "entry_point": entry_point(fn),
                }
                for name, fn in ga["functions"].items()
            },
            "preload_assets_offset": 27,
            "release_assets_offset": 10,
            "get_subsystem_offsets": [39, 107],
            "flag_true": {
                "offset": 69,
                "raw_kind": ga_flag_true.split("<")[0],
                "sets_true": "EX_True()" in ga_flag_true,
                "targets_flag": has(ga_flag_true, FLAG_PATH, SUBSYSTEM_OWNER),
                "object_is_getworldsubsystem_1": "CallFunc_GetWorldSubsystem_ReturnValue_1" in ga_flag_true,
            },
            "flag_false": {
                "offset": 137,
                "raw_kind": ga_flag_false.split("<")[0],
                "sets_false": "EX_False()" in ga_flag_false,
                "targets_flag": has(ga_flag_false, FLAG_PATH, SUBSYSTEM_OWNER),
                "object_is_getworldsubsystem": "CallFunc_GetWorldSubsystem_ReturnValue]" in ga_flag_false,
            },
            "flag_write_offsets": ga_flag_writes,
        },
        "bp": {
            "file": bp["file"],
            "exports": bp["export_count"],
            "functions": {
                name: {
                    "statement_count": fn["statement_count"],
                    "entry_point": entry_point(fn),
                }
                for name, fn in bp["functions"].items()
            },
            "activate_entry": entry_point(bp_act),
            "calls_super_activate_offset": 29,
            "get_subsystem_offset": 39,
            "grant_offset": 69,
            "grant_ability": "GA_SkillEffect_RecoverByCoinFlip_C"
            if "GA_SkillEffect_RecoverByCoinFlip_C" in bp_grant
            else None,
            "grant_function": "K2_GiveAbilityAndActivateOnce"
            if "K2_GiveAbilityAndActivateOnce" in bp_grant
            else None,
            "grant_ability_system_owner": "BCS_MainGameDirector" in bp_grant
            and "Path:[AbilitySystem]" in bp_grant,
            "calls_on_end_offset": 10,
        },
    }

    checks: list[tuple[str, bool, str]] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append((cid, bool(ok), detail))

    for key, info in files.items():
        check("pin_%s" % key, info["pin_ok"], info["sha256"])

    check(
        "scan_3672_packages_zero_failed",
        scan.get("packages_scanned") == 3672 and scan.get("packages_failed") == 0,
        "scanned=%s failed=%s" % (scan.get("packages_scanned"), scan.get("packages_failed")),
    )
    check(
        "scan_exactly_two_packages",
        scan.get("matching_packages") == 2
        and len(scan_matches) == 2
        and any("GA_MainGameState_BustBartender.uasset" in f for f in scan_matches)
        and any("GA_SkillEffect_RecoverByCoinFlip.uasset" in f for f in scan_matches),
        ";".join(scan_matches),
    )
    check(
        "scan_mentions_bustbartender_reader_and_ga_writer_only",
        len(scan_matches) == 2,
        "no other package name/import/export mentions bIsRecoverCoinFlip",
    )

    check("ga_activate_entry_27", entry_point(ga_act) == 27, str(entry_point(ga_act)))
    check("ga_end_entry_107", entry_point(ga_end) == 107, str(entry_point(ga_end)))
    check(
        "ga_preload_coinflip_assets_at_27",
        has(
            raw_at(gub, 27),
            "EX_CallMath",
            "BCS_CoinFlipAssetLibrary:PreloadCoinFlipAssets",
        ),
        raw_at(gub, 27)[:120],
    )
    check(
        "ga_sets_flag_true_at_69",
        facts["ga"]["flag_true"]["raw_kind"] == "EX_LetBool"
        and facts["ga"]["flag_true"]["sets_true"]
        and facts["ga"]["flag_true"]["targets_flag"]
        and facts["ga"]["flag_true"]["object_is_getworldsubsystem_1"],
        "offset=69",
    )
    check(
        "ga_sets_flag_false_at_137",
        facts["ga"]["flag_false"]["raw_kind"] == "EX_LetBool"
        and facts["ga"]["flag_false"]["sets_false"]
        and facts["ga"]["flag_false"]["targets_flag"]
        and facts["ga"]["flag_false"]["object_is_getworldsubsystem"],
        "offset=137",
    )
    check(
        "ga_get_subsystem_offsets_39_107",
        has(raw_at(gub, 39), "BCS_MainGameSubsystem", "GetWorldSubsystem")
        and has(raw_at(gub, 107), "BCS_MainGameSubsystem", "GetWorldSubsystem"),
        "39,107",
    )
    check(
        "ga_only_two_flag_writes_true_then_false",
        ga_flag_writes == [69, 137],
        "writes=%s" % ga_flag_writes,
    )
    check(
        "ga_activate_path_jumps_to_return_175",
        "CodeOffset=175" in raw_at(gub, 102) and "CodeOffset=175" in raw_at(gub, 22),
        "jumps@22,@102 -> 175",
    )
    check(
        "ga_end_path_jumps_to_release_10",
        "CodeOffset=10" in raw_at(gub, 170)
        and has(raw_at(gub, 10), "BCS_CoinFlipAssetLibrary:ReleaseCoinFlipAssets"),
        "jump@170 -> 10 ReleaseCoinFlipAssets",
    )
    check(
        "ga_return_175_endofscript_177",
        "EX_Return" in raw_at(gub, 175) and "EX_EndOfScript" in raw_at(gub, 177),
        "175/177",
    )

    check(
        "bp_activate_entry_29",
        facts["bp"]["activate_entry"] == 29,
        str(facts["bp"]["activate_entry"]),
    )
    check(
        "bp_calls_super_activate_at_29",
        has(raw_at(bub, 29), "EX_FinalFunction", "BCS_InstancedObject:Activate"),
        "offset=29",
    )
    check(
        "bp_reads_main_game_subsystem_at_39",
        has(raw_at(bub, 39), "BCS_MainGameSubsystem", "GetWorldSubsystem"),
        "offset=39",
    )
    check(
        "bp_grants_and_activates_recover_ga_once_at_69",
        has(
            bp_grant,
            "EX_FinalFunction",
            "AbilitySystemComponent:K2_GiveAbilityAndActivateOnce",
            "GA_SkillEffect_RecoverByCoinFlip_C",
            "EX_IntConst(Value=0)",
            "EX_IntConst(Value=-1)",
            "Path:[AbilitySystem]",
            "BCS_MainGameDirector",
        ),
        "offset=69",
    )
    check(
        "bp_calls_on_end_at_10",
        has(raw_at(bub, 10), "EX_VirtualFunction", "VirtualFunctionName=OnEnd")
        and "CodeOffset=10" in raw_at(bub, 182),
        "jump@182 -> 10 OnEnd",
    )
    check(
        "bp_returns_187",
        "CodeOffset=187" in raw_at(bub, 24) and "EX_Return" in raw_at(bub, 187),
        "24/187",
    )

    passed = sum(1 for _, ok, _ in checks if ok)
    return {
        "schema": SCHEMA,
        "tool": "tools/parity/fix12_agent40_recover_coinflip_probe.py",
        "derived_only": True,
        "files": files,
        "facts": facts,
        "checks": [{"id": cid, "ok": ok, "detail": detail} for cid, ok, detail in checks],
        "summary": {"checks": len(checks), "passed": passed, "failed": len(checks) - passed},
        "boundaries": [
            "Static cooked-Blueprint control-flow evidence (CUE4Parse state_probe JSON); not a live runtime trace.",
            "bIsRecoverCoinFlip native CDO default is not read here; it is true only while GA_SkillEffect_RecoverByCoinFlip is active (writer 69/137).",
            "No external package references BP_SkillEffect_RecoverByCoinFlip/GA_SkillEffect_RecoverByCoinFlip by name in the 3,672-package scan; the runtime grant path for the RecoverByCoinFlip skill stays B_RUNTIME_CAPTURE / unproven.",
            "BustBartender @6117 gate / Start CoinFlip @6153 / WB_CoinFlip @4963 witness comes from agent-46 digest of GA_MainGameState_BustBartender (probe+dump in reports/evidence/fix12/agent-46 on agent-46/help-fix12).",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--evidence-dir", default=DEFAULT_EVIDENCE_DIR)
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    digest = build_digest(args.evidence_dir)
    text = json.dumps(digest, indent=2, sort_keys=True) + "\n"
    if args.out:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    s = digest["summary"]
    print(
        "recover_coinflip_probe: checks=%d passed=%d failed=%d"
        % (s["checks"], s["passed"], s["failed"])
    )
    print(
        "ga flag writes=%s activate=%s end=%s bp activate=%s grant=%s"
        % (
            digest["facts"]["ga"]["flag_write_offsets"],
            digest["facts"]["ga"]["functions"]["K2_ActivateAbility"]["entry_point"],
            digest["facts"]["ga"]["functions"]["K2_OnEndAbility"]["entry_point"],
            digest["facts"]["bp"]["activate_entry"],
            digest["facts"]["bp"]["grant_ability"],
        )
    )
    if args.out:
        print("wrote %s" % args.out)
    for c in digest["checks"]:
        if not c["ok"]:
            print("FAIL %s: %s" % (c["id"], c["detail"]))
    return 0 if s["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
