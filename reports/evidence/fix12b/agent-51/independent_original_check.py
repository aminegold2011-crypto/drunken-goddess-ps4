"""fix12b helper agent-51: independent original-game evidence check for F3/F4/F5.

Written independently of agent-21/agent-23 builders. Reads the fresh raw
state_probe JSON (original UE5.8 shipping assets read from C:/dgps4-cache/original),
the fresh state_probe of WB_GameOver_Gauge, the regenerated agent-23 Kismet
lifecycle evidence and the decoded story bundle, then asserts the exact
original offsets/tokens that back F3/F4/F5.

Usage:
  python -X utf8 a51_independent_check.py <raw_state_probe.json> <raw_gauge_probe.json> \
      <fresh_kismet.json> <story_bundle.json> <out.json>
"""
import hashlib
import json
import os
import re
import sys

raw_path, gauge_path, kismet_path, bundle_path, out_path = sys.argv[1:6]
EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"

raw_bytes = open(raw_path, "rb").read()
raw = json.loads(raw_bytes.decode("utf-8"))
gauge_bytes = open(gauge_path, "rb").read()
gauge = json.loads(gauge_bytes.decode("utf-8"))
kismet = json.load(open(kismet_path, encoding="utf-8"))
bundle = json.load(open(bundle_path, encoding="utf-8"))

assets = {a["file"].split("/")[-1]: a for a in raw["assets"]}


def ubergraph(asset):
    for e in asset["exports"]:
        if e.get("name", "").startswith("ExecuteUbergraph"):
            return e.get("kismet", [])
    return []


def stmts_at(asset, off):
    out = []
    for s in ubergraph(assets[asset]):
        m = re.match(r"^([^@]+)@(\d+)", s)
        if m and int(m.group(2)) == off:
            out.append(s)
    return out


checks = []


def check(name, ok, detail):
    checks.append({"name": name, "verified": bool(ok), "detail": detail})


def offset_check(asset, off, tokens, meaning):
    hits = stmts_at(asset, off)
    ok = any(all(t in s for t in tokens) for s in hits) if hits else False
    excerpt = None
    for s in hits:
        if all(t in s for t in tokens):
            excerpt = s[:260]
            break
    if excerpt is None and hits:
        excerpt = hits[0][:260]
    check(
        f"{asset.replace('.uasset', '')}@{off}",
        ok,
        {"meaning": meaning, "tokens": tokens, "excerpt": excerpt},
    )


# --- provenance -----------------------------------------------------------
h = hashlib.sha256()
size = os.path.getsize(EXE)
with open(EXE, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
exe_sha = h.hexdigest()
check(
    "original_exe",
    size == 151393064
    and exe_sha == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
    {"size": size, "sha256": exe_sha},
)
check(
    "raw_state_probe_9_assets",
    len(raw["assets"]) == 9
    and hashlib.sha256(raw_bytes).hexdigest()
    == "c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed",
    {"assets": len(raw["assets"]), "sha256": hashlib.sha256(raw_bytes).hexdigest()},
)
check(
    "raw_gauge_probe",
    len(gauge["assets"]) == 1
    and hashlib.sha256(gauge_bytes).hexdigest()
    == "d696a9418054827ff7844ea1a79e3f49df556eaca726d8600661dcc5bb719550",
    {"sha256": hashlib.sha256(gauge_bytes).hexdigest()},
)
v = kismet["verification"]
check(
    "a23_extractor_reproduction",
    v["all_tokens_verified"] is True
    and v["pinned_statement_rules_checked"] == 142
    and v["functions_entries_checked"] == 23
    and v["loaded_assets"] == 9
    and v["failed_assets"] == 0,
    v,
)

# --- F5: GA_MainGameState_GameOver ---------------------------------------
GA = "GA_MainGameState_GameOver.uasset"
offset_check(GA, 108, ["RunScriptAsync", "CS_Battle_GameOver"], "K2_ActivateAbility RunScriptAsync(CS_Battle_GameOver)")
offset_check(GA, 192, ["EX_BindDelegate"], "OnStarted bind")
offset_check(GA, 215, ["EX_AddMulticastDelegate", "OnStarted"], "OnStarted += handler")
offset_check(GA, 256, ["EX_BindDelegate"], "OnCompleted bind")
offset_check(GA, 279, ["EX_AddMulticastDelegate", "OnCompleted"], "OnCompleted += handler")
offset_check(GA, 320, ["EX_BindDelegate"], "OnAborted bind")
offset_check(GA, 343, ["EX_AddMulticastDelegate", "OnAborted"], "OnAborted += handler")
offset_check(GA, 384, ["EX_BindDelegate"], "OnFailed bind")
offset_check(GA, 407, ["EX_AddMulticastDelegate", "OnFailed"], "OnFailed += handler")
offset_check(GA, 489, ["K2Node_CustomEvent_Instance_3"], "OnFailed handler entry -> fall-through @508")
offset_check(GA, 508, ["Create", "WB_GameOver_C"], "shared completion creates WB_GameOver_C")
offset_check(GA, 561, ["SetupChallengeGameOver"], "SetupChallengeGameOver")
offset_check(GA, 603, ["EX_False", "bPlayFadeIn"], "bPlayFadeIn=false")
offset_check(GA, 636, ["AddToPlayerScreen"], "AddToPlayerScreen(0)")

# --- F5: WB_GameOver ------------------------------------------------------
WB = "WB_GameOver.uasset"
for off, toks, meaning in [
    (2338, ["SetSkipAvailable"], "Construct entry SetSkipAvailable(false)"),
    (2371, ["bChallengeChoiceOnly"], "Construct JumpIfNot bChallengeChoiceOnly"),
    (2385, ["SetVisibility"], "VerticalBox_67 collapse"),
    (2423, ["SetVisibility", "SkipButton"], "SkipButton collapse"),
    (2466, ["PushExecutionFlow"], "Construct flow entry"),
    (2660, ["Delay"], "Delay(self,0.2) before main flow"),
    (611, ["Add Status Up Item"], "initial GetLevelParams rows AddStatusUpItem before AddBattleXP"),
    (710, ["GetRunAlcoholConsumed"], "GetRunAlcoholConsumed"),
    (760, ["AddBattleXP"], "AddBattleXP"),
    (819, ["CallFunc_AddBattleXP_ReturnValue"], "Status Up Param store"),
    (846, ["Start Update"], "WB_GameOver_Gauge.Start Update()"),
    (882, ["EX_BindDelegate", "On Finish Update"], "bind OnFinishUpdate"),
    (905, ["EX_AddMulticastDelegate", "OnFinishUpdate"], "OnFinishUpdate += handler"),
    (946, ["EX_BindDelegate", "On LevelUp"], "bind OnLevelUp"),
    (969, ["EX_AddMulticastDelegate", "OnLevelUp"], "OnLevelUp += handler"),
    (1040, ["AsyncSaveData"], "AsyncSaveData after gauge binds"),
    (1082, ["ResetSkip"], "SkipButton.ResetSkip()"),
    (1114, ["SetSkipAvailable"], "SkipButton.SetSkipAvailable(true)"),
    (1650, ["IsLevelUpOnly"], "OnFinishUpdate IsLevelUpOnly branch"),
    (1684, ["NotifyGrowthFinished"], "IsLevelUpOnly=true -> NotifyGrowthFinished"),
    (1695, ["Show Choise UI"], "IsLevelUpOnly=false -> ShowChoiseUI"),
    (2771, ["Create", "WB_Choise_C"], "ShowChoiseUI creates WB_Choise_C"),
    (3095, ["UseMoney"], "UseMoney=false"),
    (3275, ["AddToPlayerScreen"], "WB_Choise AddToPlayerScreen(0)"),
    (4367, ["SetSkipAvailable"], "OnFinishUpdate SetSkipAvailable(false)"),
    (4400, ["Delay"], "OnFinishUpdate Delay(0.2)"),
    (4455, ["EX_Jump"], "OnLevelUp entry"),
    (4460, ["SkipGrowth"], "OnSkipRequested SkipGrowth"),
    (1963, ["Add Status Up Item"], "OnLevelUp AddStatusUpItem"),
    (2101, ["GetGameInstanceSubsystem"], "OnLevelUp GetLevelUpParamDiff path"),
    (3956, ["NewPlayAnimationProxyObject"], "On Retry FadeOut"),
    (4116, ["NewPlayAnimationProxyObject"], "On Title FadeOut"),
    (1252, ["ResetProgressForNewGame"], "On Retry ResetProgressForNewGame"),
    (1324, ["AsyncSaveData"], "On Retry AsyncSaveData"),
    (1396, ["Not_PreBool", "bChallengeChoiceOnly"], "Not(bChallengeChoiceOnly)"),
    (1425, ["bStartNewGame"], "set bStartNewGame"),
    (1466, ["GetRetryOpenLevelOptions"], "GetRetryOpenLevelOptions"),
    (1494, ["OpenLevelBySoftObjectPtr"], "OpenLevelBySoftObjectPtr"),
    (1594, ["OpenLevel", "Boot"], "On Title OpenLevel(Boot)"),
]:
    offset_check(WB, off, toks, meaning)

# --- F5: WB_GameOver_Gauge function entries -------------------------------
gauge_asset = gauge["assets"][0]
gauge_entries = {}
for e in gauge_asset["exports"]:
    name = e.get("name")
    if name in ("SkipToEnd", "Start Update", "Init", "Construct"):
        for kstmt in (e.get("kismet") or []):
            if "StackNode=Function" in kstmt and "ExecuteUbergraph_WB_GameOver_Gauge" in kstmt:
                m = re.search(r"EX_IntConst\(Value=(\d+)\)", kstmt)
                if m:
                    gauge_entries[name] = int(m.group(1))
                break
expected_entries = {"SkipToEnd": 4088, "Start Update": 271, "Init": 182, "Construct": 15}
for name, want in expected_entries.items():
    check(
        f"WB_GameOver_Gauge.{name}",
        gauge_entries.get(name) == want,
        {"entry": gauge_entries.get(name), "expected": want, "exports": len(gauge_asset["exports"])},
    )

# --- F3/F4: GA_MainGameState_BustPlayer -----------------------------------
BP = "GA_MainGameState_BustPlayer.uasset"
for off, toks, meaning in [
    (863, ["GetGameInstanceSubsystem"], "K2_ActivateAbility body entry (GetGameInstanceSubsystem)"),
    (893, ["GetLP"], "GetLP read"),
    (943, ["EqualEqual_IntInt", "Value=0"], "EqualEqual_IntInt(GetLP,0)"),
    (977, ["JumpIfNot", "CodeOffset=1462"], "LP==0 JumpIfNot else @1462"),
    (1089, ["RunScriptAsync", "CS_EVENT_020_00"], "LP==0 RunScriptAsync(CS_EVENT_020_00)"),
    (1169, ["EX_BindDelegate", "OnStarted_8DE477744C469914F1D5CBAECEB8B11F"], "bind OnStarted_8DE"),
    (1233, ["EX_BindDelegate", "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F"], "bind OnCompleted_8DE"),
    (1297, ["EX_BindDelegate", "OnAborted_8DE477744C469914F1D5CBAECEB8B11F"], "bind OnAborted_8DE"),
    (1361, ["EX_BindDelegate", "OnFailed_8DE477744C469914F1D5CBAECEB8B11F"], "bind OnFailed_8DE"),
    (1425, ["Activate"], "RunScriptAsync Activate"),
    (305, ["K2Node_CustomEvent_Instance_5"], "OnCompleted_8DE entry"),
    (324, ["EX_Jump", "CodeOffset=80"], "OnCompleted_8DE jump @80"),
    (61, ["K2Node_CustomEvent_Instance_6"], "OnAborted_8DE entry"),
    (80, ["GetAbilitySystemComponentFromActorInfo"], "shared GameOver grant block"),
    (100, ["GiveAbilityAndActivateOnce", "GA_MainGameState_GameOver"], "GiveAbilityAndActivateOnce(GameOver)"),
    (290, ["K2_EndAbility"], "K2_EndAbility@290"),
    (329, ["K2Node_CustomEvent_10" if False else "K2Node_CustomEvent_Instance_4"], "OnStarted_8DE entry"),
    (348, ["PopExecutionFlow"], "OnStarted_8DE no-op pop"),
    (41, ["K2Node_CustomEvent_Instance_7"], "OnFailed_8DE entry"),
    (60, ["PopExecutionFlow"], "OnFailed_8DE no-op pop"),
    (1462, ["GetGameInstanceSubsystem"], "LP!=0 branch"),
    (1492, ["GetLP"], "LP!=0 GetLP"),
    (1542, ["RemainLife", "GetLP"], "Map RemainLife=GetLP"),
    (1615, ["RunScriptAsync", "CS_Battle_Lose"], "LP!=0 RunScriptAsync(CS_Battle_Lose, args)"),
    (1695, ["EX_BindDelegate", "OnStarted_6F6C47534C391EF16726079CE92C9E31"], "bind OnStarted_6F6C"),
    (1759, ["EX_BindDelegate", "OnCompleted_6F6C47534C391EF16726079CE92C9E31"], "bind OnCompleted_6F6C"),
    (1823, ["EX_BindDelegate", "OnAborted_6F6C47534C391EF16726079CE92C9E31"], "bind OnAborted_6F6C"),
    (1887, ["EX_BindDelegate", "OnFailed_6F6C47534C391EF16726079CE92C9E31"], "bind OnFailed_6F6C"),
    (1951, ["Activate"], "LP!=0 RunScriptAsync Activate"),
    (403, ["K2Node_CustomEvent_Instance_1"], "OnCompleted_6F6C entry"),
    (422, ["EX_Jump", "CodeOffset=368"], "OnCompleted_6F6C jump @368"),
    (349, ["K2Node_CustomEvent_Instance_3"], "OnFailed_6F6C entry"),
    (368, ["K2_EndAbility"], "K2_EndAbility@368"),
    (383, ["K2Node_CustomEvent_Instance_2"], "OnAborted_6F6C entry"),
    (402, ["PopExecutionFlow"], "OnAborted_6F6C no-op"),
    (427, ["K2Node_CustomEvent_Instance_0" if False else "K2Node_CustomEvent_Instance"], "OnStarted_6F6C entry"),
    (446, ["PopExecutionFlow"], "OnStarted_6F6C no-op"),
    (3285, ["RandomBool"], "RandomBool"),
    (3325, ["Create", "WB_CoinFlipResult"], "Create WB_CoinFlipResult_C"),
    (3419, ["AddToPlayerScreen"], "AddToPlayerScreen(0)"),
    (3466, ["WaitDelay", "EX_FloatConst(Value=2)"], "WaitDelay 2.0"),
    (3531, ["EX_BindDelegate", "OnFinish"], "bind OnFinish"),
    (3554, ["EX_AddMulticastDelegate", "OnFinish"], "OnFinish += handler"),
    (2078, ["RemoveFromParent"], "OnPressed_Event removes WB_CoinFlip"),
]:
    offset_check(BP, off, toks, meaning)

# --- decoded scripts ------------------------------------------------------
by_id = {a["script_id"]: a for a in bundle["assets"]}


def exports_of(script_id):
    a = by_id[script_id]
    out = []
    for idx in a.get("execution_order_export_indices", []):
        for e in a["exports"]:
            if e.get("export_index") == idx:
                out.append(e)
                break
    return out


def class_names(script_id):
    return [e.get("class_name", "") for e in exports_of(script_id)]


go = by_id["cs_battle_gameover"]
go_cmds = class_names("cs_battle_gameover")
check(
    "decoded_cs_battle_gameover",
    go["counts"]["commands"] == 19
    and any("AchieveEnding" in c for c in go_cmds)
    and any("WaitNext" in c for c in go_cmds)
    and not any("Growth" in c or "LevelUp" in c for c in go_cmds),
    {"commands": go["counts"]["commands"], "classes": go_cmds},
)
lose = by_id["cs_battle_lose"]
lose_cmds = class_names("cs_battle_lose")
remain = []
for e in lose["exports"]:
    if e.get("class_name") == "BCS_ChobiCondition_RemainLife":
        vals = [p.get("value") for p in (e.get("properties") or []) if p.get("name") == "Value"]
        remain.append(vals[0] if vals else None)
check(
    "decoded_cs_battle_lose",
    len(lose["execution_order_export_indices"]) == 19
    and lose["counts"]["commands"] == 38
    and lose["counts"]["conditions"] == 3
    and any("StartSearchMode" in c for c in lose_cmds)
    and any("Switch" in c for c in lose_cmds)
    and sorted(v for v in remain if v is not None) == [2, 3]
    and None in remain,
    {
        "top_level_commands": len(lose["execution_order_export_indices"]),
        "counts": lose["counts"],
        "classes": lose_cmds,
        "remain_life_values": remain,
    },
)
ev = by_id["cs_event_020_00"]
ev_cmds = class_names("cs_event_020_00")
check(
    "decoded_cs_event_020_00",
    ev["counts"]["commands"] == 63
    and any("Wait" == c or "BCS_ChobiCommand_Wait" in c for c in ev_cmds)
    and any("WaitNext" in c for c in ev_cmds),
    {"commands": ev["counts"]["commands"], "wait_like": sorted({c for c in ev_cmds if "Wait" in c or "Dialogue" in c})[:8]},
)

failed = [c for c in checks if not c["verified"]]
out = {
    "schema": "fix12b.agent51.independent_original_checks.v1",
    "generated_by": "agent-51 helper fix12b (independent checker, separate from agent-21/agent-23 builders)",
    "provenance": {
        "original_exe_sha256": exe_sha,
        "original_exe_size": size,
        "raw_state_probe_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "raw_gauge_probe_sha256": hashlib.sha256(gauge_bytes).hexdigest(),
        "fresh_kismet_sha256": hashlib.sha256(open(kismet_path, "rb").read()).hexdigest(),
        "story_bundle_sha256": hashlib.sha256(open(bundle_path, "rb").read()).hexdigest(),
    },
    "summary": {"checks": len(checks), "passed": len(checks) - len(failed), "failed": len(failed)},
    "checks": checks,
}
json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("independent checks:", out["summary"])
if failed:
    for c in failed:
        print("FAIL", c["name"], json.dumps(c["detail"])[:300])
    raise SystemExit(1)
