#!/usr/bin/env python3
"""fix12a helper agent-47: independent original-Kismet probe digest.

Reads a fresh `tools/gameplay/state_probe` dump of the ORIGINAL shipping
assets (BustBoth, BustBartender, CS_EVENT_010_00, CS_Battle_Win,
CS_Battle_Draw) and verifies the F1/F2 script-callback and result-command
facts the fix12a port relies on:

  * GA_MainGameState_BustBoth: OnFailed @508 / OnAborted @532 /
    OnCompleted @556 / OnStarted @580 are store+pop stubs; OnFailed/
    OnAborted/OnCompleted jump to K2_EndAbility @10 (no script command);
    the ubergraph runs CS_Battle_Draw via RunScriptAsync @127/@467.
  * GA_MainGameState_BustBartender: OnFailed @4239 / OnAborted @4259 /
    OnCompleted @4279 / OnStarted @4299 are store+PopExecutionFlow stubs;
    K2_ActivateAbility @6117 JumpIfNot bIsRecoverCoinFlip (true -> @6153
    Start CoinFlip / WB_CoinFlip_C, false -> @6168 Bust -> @6183 Jump
    @4319); MarkFamWon @4349 -> Temp_bool @4391 -> SwitchValue @4546
    (true -> CS_EVENT_010_00 @4410, false -> CS_Battle_Win @4429) ->
    RunScriptAsync @4546/@4631 -> Activate @4926; no WB_CoinFlip_C on the
    Bust path.
  * Decoded result command order (top-level Commands arrays):
      CS_EVENT_010_00 (57): If@7(Then: ShowOverkillBonus), AddCoin@8,
        HideCoinUI@20, HideOverkillBonus@21, HideCoinUI@41,
        ShowLevelUp@44, StartSearchMode@46;
      CS_Battle_Win (64): AddCoin@26, HideCoinUI@53,
        HideOverkillBonus@54, ShowLevelUp@60 (+3 nested StartSearchMode);
      CS_Battle_Draw (48): AddCoin@26, HideCoinUI@30, RestartMainGame@45.

The probe JSON is not committed (it is derived from the original game); only
this deterministic digest is. Usage:

  python tools/parity/fix12a_agent47_original_kismet_probe.py \
      --probe-json work/state_probe_a47.json \
      --out reports/evidence/fix12a/agent-47/original_kismet_probe_digest.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "fix12a-agent47-original-kismet-probe-digest-v1"


def load_probe(path: Path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def statements(export):
    out = []
    for s in export.get("kismet") or []:
        if isinstance(s, dict):
            s = s.get("text", "")
        m = re.search(r"@(\d+)", s)
        off = int(m.group(1)) if m else -1
        out.append((off, s))
    return out


def func(asset, prefix):
    return [e for e in asset["exports"] if e["name"].startswith(prefix)]


def entry_offset(fn):
    for _off, s in statements(fn):
        m = re.search(r"Parameters=\[EX_IntConst\(Value=(\d+)\)\]", s)
        if m:
            return int(m.group(1))
    return None


def stmt_map(exp):
    return {off: s for off, s in statements(exp)}


def cmd_items(asset):
    exp = [e for e in asset["exports"] if e["export_type"] == "CBS_ScriptAsset"][0]
    prop = [p for p in exp["properties"] if p["name"] == "Commands"][0]
    return exp["name"], [c.split("'")[0] for c in prop["value"]["items"]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--probe-json", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    probe_path = Path(args.probe_json)
    data, probe_sha = load_probe(probe_path)
    assets = {Path(a["file"]).name: a for a in data.get("assets", [])}
    checks = []

    def check(cid, ok, detail, actual=None):
        e = {"id": cid, "pass": bool(ok), "detail": detail}
        if actual is not None:
            e["actual"] = actual
        checks.append(e)
        return bool(ok)

    check("probe.assets_loaded",
          data.get("loaded_count") == 5 and data.get("failed_count") == 0,
          "state_probe loaded all 5 original assets, 0 failed",
          {"loaded": data.get("loaded_count"), "failed": data.get("failed_count")})

    # --- BustBoth ---
    both = assets.get("GA_MainGameState_BustBoth.uasset")
    check("bustboth.asset_present", both is not None, "BustBoth asset in probe")
    if both:
        ug = [e for e in both["exports"] if e["name"].startswith("ExecuteUbergraph")][0]
        sm = stmt_map(ug)
        entries = {}
        for cb in ("OnFailed", "OnAborted", "OnCompleted", "OnStarted"):
            fns = func(both, cb + "_")
            entries[cb] = entry_offset(fns[0]) if fns else None
        check("bustboth.callback_entries",
              entries == {"OnFailed": 508, "OnAborted": 532,
                          "OnCompleted": 556, "OnStarted": 580},
              "BustBoth callback exports enter ubergraph at @508/@532/@556/@580",
              entries)
        check("bustboth.ubergraph_end_ability",
              sm.get(10, "").find("K2_EndAbility") >= 0,
              "K2_EndAbility @10")
        check("bustboth.ubergraph_script",
              "CS_Battle_Draw" in sm.get(127, "") and "Activate" in sm.get(467, ""),
              "RunScriptAsync CS_Battle_Draw @127, Activate @467")
        binds = [off for off, s in stmt_map(ug).items()
                 if "EX_AddMulticastDelegate" in s and "On" in s]
        has_all_binds = all(
            any(f"[On{cb}]" in s for _off, s in statements(ug))
            for cb in ("Started", "Completed", "Aborted", "Failed"))
        check("bustboth.callbacks_bound",
              has_all_binds and len(binds) == 4,
              "OnStarted/OnCompleted/OnAborted/OnFailed bound to RunScriptAsync",
              binds)
        cb_ok = True
        cb_detail = {}
        for cb, off in entries.items():
            nxt = sm.get(off + 19, "")
            is_let = sm.get(off, "").startswith("EX_LetObj")
            if cb == "OnStarted":
                ok = is_let and "EX_Jump" in nxt and "CodeOffset=609" in nxt
                target = 609
            else:
                ok = is_let and "EX_Jump" in nxt and "CodeOffset=10" in nxt
                target = 10
            cb_detail[cb] = {"entry": off, "next": off + 19, "target": target, "ok": ok}
            cb_ok = cb_ok and ok
        check("bustboth.callbacks_store_then_jump",
              cb_ok,
              "callbacks store Instance then jump: Failed/Aborted/Completed -> @10 K2_EndAbility, Started -> @609 Return",
              cb_detail)

    # --- BustBartender ---
    bart = assets.get("GA_MainGameState_BustBartender.uasset")
    check("bustbartender.asset_present", bart is not None, "BustBartender asset in probe")
    if bart:
        ug = [e for e in bart["exports"] if e["name"].startswith("ExecuteUbergraph")][0]
        sm = stmt_map(ug)
        entries = {}
        for cb in ("OnFailed", "OnAborted", "OnCompleted", "OnStarted"):
            fns = func(bart, cb + "_9DDB")
            entries[cb] = entry_offset(fns[0]) if fns else None
        check("bustbartender.callback_entries",
              entries == {"OnFailed": 4239, "OnAborted": 4259,
                          "OnCompleted": 4279, "OnStarted": 4299},
              "BustBartender callback exports enter ubergraph at @4239/@4259/@4279/@4299",
              entries)
        cb_ok = True
        cb_detail = {}
        for cb, off in entries.items():
            body = sm.get(off, "")
            pop = sm.get(off + 19, "")
            ok = body.startswith("EX_LetObj") and pop.startswith("EX_PopExecutionFlow")
            cb_detail[cb] = {"entry": off, "next": off + 19,
                             "next_stmt": pop[:40], "ok": ok}
            cb_ok = cb_ok and ok
        check("bustbartender.callbacks_store_then_pop",
              cb_ok,
              "all four RunScriptAsync callbacks are EX_LetObj + EX_PopExecutionFlow no-ops",
              cb_detail)
        check("bustbartender.markfamwon_switch",
              "BCS_PlayerProgressSubsystem" in sm.get(4319, "")
              and "BCS_PlayerProgressSubsystem:MarkFamWon" in sm.get(4349, "")
              and "CallFunc_MarkFamWon_ReturnValue" in sm.get(4391, "")
              and "Temp_bool_Variable" in sm.get(4391, "")
              and "CS_EVENT_010_00" in sm.get(4410, "")
              and "CS_Battle_Win" in sm.get(4429, "")
              and "EX_SwitchValue" in sm.get(4546, "")
              and "CaseIndexValueTerm:EX_False()" in sm.get(4546, "")
              and "Temp_object_Variable_2" in sm.get(4546, "")
              and "CaseIndexValueTerm:EX_True()" in sm.get(4546, "")
              and "Temp_object_Variable_1" in sm.get(4546, "")
              and "RunScriptAsync" in sm.get(4546, "")
              and "Activate" in sm.get(4926, ""),
              "MarkFamWon @4349 -> Temp_bool @4391 -> SwitchValue @4546 true->CS_EVENT_010_00 / false->CS_Battle_Win -> RunScriptAsync -> Activate @4926")
        check("bustbartender.recover_coin_flip_gate",
              "JumpIfNot" in sm.get(6117, "")
              and "bIsRecoverCoinFlip" in sm.get(6117, "")
              and "CodeOffset=6168" in sm.get(6117, "")
              and "Start CoinFlip" in sm.get(6153, "")
              and "Bust" in sm.get(6168, "")
              and "EX_Jump" in sm.get(6183, "")
              and "CodeOffset=4319" in sm.get(6183, ""),
              "K2_ActivateAbility @6117 JumpIfNot bIsRecoverCoinFlip (false->@6168 Bust->@6183 Jump @4319; true->@6153 Start CoinFlip)")
        check("bustbartender.coin_flip_widget_not_on_bust_path",
              "WB_CoinFlip" in sm.get(4963, "")
              and "CodeOffset=4319" in sm.get(6183, "")
              and "CodeOffset=6168" in sm.get(6117, ""),
              "WB_CoinFlip_C @4963 belongs to the Start CoinFlip branch, not @6183 Bust -> @4319")
        ug_text = "\n".join(s for _off, s in statements(ug))
        check("bustbartender.no_other_result_script",
              ug_text.count("CBS_ScriptAsset'/Game/Bacchus/EventScript") == 2
              and "CS_EVENT_010_00" in sm.get(4410, "")
              and "CS_Battle_Win" in sm.get(4429, ""),
              "only CS_EVENT_010_00/CS_Battle_Win script constants in ubergraph")

    # --- Result scripts ---
    def script_check(fname, expected_total, expect_idx, extra=None):
        asset = assets.get(fname)
        if not asset:
            check(f"script.{fname}.present", False, "asset missing")
            return
        exp_name, cmds = cmd_items(asset)
        check(f"script.{exp_name}.count",
              len(cmds) == expected_total,
              f"{exp_name} top-level Commands count {expected_total}",
              len(cmds))
        actual = {str(i): cmds[i] for i in expect_idx}
        ok = all(cmds[i].startswith(expect_idx[i]) for i in expect_idx)
        check(f"script.{exp_name}.indices", ok,
              f"{exp_name} decoded command indices",
              actual)
        if extra:
            extra(asset, cmds)

    script_check("CS_EVENT_010_00.uasset", 57, {
        8: "BP_ChobiCommand_AddCoinBattleWin_C",
        20: "BP_ChobiCommand_HideCoinUI_C",
        21: "BCS_ChobiCommand_HideOverkillBonus",
        41: "BP_ChobiCommand_HideCoinUI_C",
        44: "BCS_ChobiCommand_ShowLevelUp",
        46: "BCS_ChobiCommand_StartSearchMode",
    }, extra=lambda a, cmds: check(
        "script.CS_EVENT_010_00.if_show_overkill",
        cmds[7] == "CBS_Command_If" and any(
            "ShowOverkillBonus" in str(p["value"])
            for e in a["exports"] if e["name"] == "CBS_Command_If_1"
            for p in e["properties"] if p["name"] == "ThenCommands"),
        "If@7 ThenCommands contains ShowOverkillBonus (nested, before AddCoin@8)"))
    script_check("CS_Battle_Win.uasset", 64, {
        26: "BP_ChobiCommand_AddCoinBattleWin_C",
        53: "BP_ChobiCommand_HideCoinUI_C",
        54: "BCS_ChobiCommand_HideOverkillBonus",
        60: "BCS_ChobiCommand_ShowLevelUp",
    }, extra=lambda a, cmds: check(
        "script.CS_Battle_Win.start_search_nested",
        len([e for e in a["exports"]
             if e["export_type"] == "BCS_ChobiCommand_StartSearchMode"]) == 3,
        "CS_Battle_Win has 3 nested StartSearchMode command exports"))
    script_check("CS_Battle_Draw.uasset", 48, {
        26: "BP_ChobiCommand_AddCoinBattleWin_C",
        30: "BP_ChobiCommand_HideCoinUI_C",
        45: "BCS_ChobiCommand_RestartMainGame",
    })

    failed = [c for c in checks if not c["pass"]]
    payload = {
        "schema": SCHEMA,
        "probe": {
            "source": "tools/gameplay/state_probe + original shipping exe usmap",
            "probe_sha256": probe_sha,
            "probe_bytes": probe_path.stat().st_size,
            "state_probe_schema": data.get("schema"),
            "cue4parse_version": data.get("cue4parse_version"),
            "engine": data.get("engine"),
            "mappings": data.get("mappings"),
            "assets": sorted(assets.keys()),
        },
        "checks": checks,
        "summary": {
            "total": len(checks),
            "passed": len(checks) - len(failed),
            "failed": len(failed),
            "result": "PASS" if not failed else "FAIL",
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8", newline="\n")
    for c in checks:
        print(f"[{'PASS' if c['pass'] else 'FAIL'}] {c['id']}: {c['detail']}")
    print(f"fix12a-agent47-original-kismet-probe: {len(checks)-len(failed)}/{len(checks)} "
          f"-> {'PASS' if not failed else 'FAIL'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
