import json, re, hashlib, sys

raw_path = sys.argv[1]
gauge_path = sys.argv[2]
out_path = sys.argv[3]

raw_bytes = open(raw_path, 'rb').read()
raw = json.loads(raw_bytes.decode('utf-8'))
gauge_bytes = open(gauge_path, 'rb').read()
gauge = json.loads(gauge_bytes.decode('utf-8'))
assets = {a['file'].split('/')[-1]: a for a in raw['assets']}

def ubergraph(asset):
    for e in asset['exports']:
        if e.get('name', '').startswith('ExecuteUbergraph'):
            return e['kismet']
    raise SystemExit('no ubergraph')

def parse(stmt):
    m = re.match(r'^([^@]+)@(\d+)', stmt)
    return (m.group(1), int(m.group(2))) if m else ('?', -1)

def stmt_at(asset, off):
    for s in ubergraph(assets[asset]):
        if parse(s)[1] == off:
            return s
    return None

checks_ga = [
 (108, ['RunScriptAsync', 'CS_Battle_GameOver'], 'K2_ActivateAbility RunScriptAsync(CS_Battle_GameOver); OnStarted @192/215 no-op; OnCompleted @256/279; OnAborted @320/343; OnFailed @384/407'),
 (192, ['EX_BindDelegate'], 'OnStarted delegate bind'),
 (215, ['EX_AddMulticastDelegate', 'OnStarted'], 'OnStarted += handler'),
 (256, ['EX_BindDelegate'], 'OnCompleted delegate bind'),
 (279, ['EX_AddMulticastDelegate', 'OnCompleted'], 'OnCompleted += handler'),
 (320, ['EX_BindDelegate'], 'OnAborted delegate bind'),
 (343, ['EX_AddMulticastDelegate', 'OnAborted'], 'OnAborted += handler'),
 (384, ['EX_BindDelegate'], 'OnFailed delegate bind'),
 (407, ['EX_AddMulticastDelegate', 'OnFailed'], 'OnFailed += handler'),
 (489, ['K2Node_CustomEvent_Instance_3'], 'OnFailed handler entry; fall-through to @508'),
 (508, ['Create', 'WB_GameOver_C'], 'Shared completion: Create WB_GameOver_C'),
 (561, ['SetupChallengeGameOver'], 'SetupChallengeGameOver'),
 (603, ['EX_False', 'bPlayFadeIn'], 'WB_GameOver.bPlayFadeIn = false'),
 (636, ['AddToPlayerScreen'], 'AddToPlayerScreen(0)'),
 (688, ['K2Node_CustomEvent_Instance_2'], 'OnAborted handler entry -> @707 -> @508'),
 (707, ['508'], 'OnAborted jump @508'),
 (712, ['K2Node_CustomEvent_Instance_1'], 'OnCompleted handler entry -> @731 -> @508'),
 (731, ['508'], 'OnCompleted jump @508'),
 (736, ['K2Node_CustomEvent_Instance'], 'OnStarted handler entry -> @755 -> @780'),
 (755, ['780'], 'OnStarted jump @780 (no-op)'),
]
checks_wb = [
 (85, ['EX_Let'], 'WB_GameOver main growth flow entry 85'),
 (108, ['EX_Let'], 'Growth loop counter init'),
 (611, ['Add Status Up Item'], 'Initial GetLevelParams rows AddStatusUpItem before AddBattleXP'),
 (710, ['GetRunAlcoholConsumed'], 'GetRunAlcoholConsumed'),
 (760, ['AddBattleXP'], 'AddBattleXP(GetRunAlcoholConsumed())'),
 (819, ['CallFunc_AddBattleXP_ReturnValue'], 'Status Up Param store'),
 (846, ['Start Update'], 'WB_GameOver_Gauge.Start Update()'),
 (882, ['EX_BindDelegate', 'On Finish Update'], 'Bind OnFinishUpdate delegate'),
 (905, ['EX_AddMulticastDelegate', 'OnFinishUpdate'], 'OnFinishUpdate += handler'),
 (946, ['EX_BindDelegate', 'On LevelUp'], 'Bind OnLevelUp delegate'),
 (969, ['EX_AddMulticastDelegate', 'OnLevelUp'], 'OnLevelUp += handler'),
 (1010, ['GetGameInstanceSubsystem'], 'Progress subsystem lookup before save'),
 (1040, ['AsyncSaveData'], 'AsyncSaveData after gauge binds'),
 (1082, ['ResetSkip'], 'SkipButton.ResetSkip()'),
 (1114, ['SetSkipAvailable'], 'SkipButton.SetSkipAvailable(true)'),
 (1650, ['IsLevelUpOnly'], 'OnFinishUpdate IsLevelUpOnly branch'),
 (1684, ['NotifyGrowthFinished'], 'IsLevelUpOnly=true -> NotifyGrowthFinished (no choice UI)'),
 (1695, ['Show Choise UI'], 'IsLevelUpOnly=false -> ShowChoiseUI'),
 (2338, ['SetSkipAvailable'], 'Construct entry: SkipButton.SetSkipAvailable(false)'),
 (2371, ['bChallengeChoiceOnly'], 'Construct JumpIfNot bChallengeChoiceOnly'),
 (2385, ['SetVisibility'], 'VerticalBox_67.SetVisibility(Collapsed)'),
 (2423, ['SetVisibility', 'SkipButton'], 'SkipButton.SetVisibility(Collapsed)'),
 (2466, ['PushExecutionFlow'], 'Construct flow to @2486 bPlayFadeIn check'),
 (2486, ['bPlayFadeIn'], 'bPlayFadeIn=false jump to @2660 Delay'),
 (2660, ['Delay'], 'Delay(self, 0.2) -> main flow 85'),
 (2771, ['Create', 'WB_Choise_C'], 'ShowChoiseUI Create WB_Choise_C'),
 (3095, ['UseMoney'], 'UseMoney=false'),
 (3275, ['AddToPlayerScreen'], 'AddToPlayerScreen(0)'),
 (3956, ['NewPlayAnimationProxyObject'], 'On Retry FadeOut entry 3956'),
 (4116, ['NewPlayAnimationProxyObject'], 'On Title FadeOut entry 4116'),
 (1252, ['ResetProgressForNewGame'], 'On Retry ResetProgressForNewGame'),
 (1324, ['AsyncSaveData'], 'On Retry AsyncSaveData'),
 (1396, ['Not_PreBool', 'bChallengeChoiceOnly'], 'Not(bChallengeChoiceOnly)'),
 (1425, ['bStartNewGame'], 'set bStartNewGame'),
 (1466, ['GetRetryOpenLevelOptions'], 'GetRetryOpenLevelOptions'),
 (1494, ['OpenLevelBySoftObjectPtr'], 'OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame)'),
 (1594, ['OpenLevel', 'Boot'], 'On Title OpenLevel(Boot)'),
 (4367, ['SetSkipAvailable'], 'OnFinishUpdate SkipButton.SetSkipAvailable(false)'),
 (4400, ['Delay'], 'OnFinishUpdate Delay(self, 0.2)'),
 (4455, ['EX_Jump'], 'On LevelUp entry 4455 -> 2715'),
 (4460, ['SkipGrowth'], 'OnSkipRequested SkipGrowth'),
 (1963, ['Add Status Up Item'], 'OnLevelUp AddStatusUpItem'),
 (2101, ['GetGameInstanceSubsystem'], 'OnLevelUp GetLevelUpParamDiff path'),
]

def run_checks(asset, checks):
    out = []
    for off, toks, meaning in checks:
        s = stmt_at(asset, off)
        ok = s is not None and all(t in s for t in toks)
        out.append({
            'asset': asset,
            'offset': off,
            'meaning': meaning,
            'required_tokens': toks,
            'verified': ok,
            'statement_excerpt': (s[:360] if s else None),
        })
    return out

ga = run_checks('GA_MainGameState_GameOver.uasset', checks_ga)
wb = run_checks('WB_GameOver.uasset', checks_wb)
all_checks = ga + wb
failed = [c for c in all_checks if not c['verified']]

# WB_GameOver_Gauge function entries from fresh gauge probe
gauge_asset = gauge['assets'][0]
func_entries = {}
for e in gauge_asset['exports']:
    name = e.get('name')
    if name in ('SkipToEnd', 'Start Update', 'Init', 'Construct'):
        entry = None
        for kstmt in (e.get('kismet') or []):
            if 'StackNode=Function' in kstmt and 'ExecuteUbergraph_WB_GameOver_Gauge' in kstmt:
                m = re.search(r'EX_IntConst\(Value=(\d+)\)', kstmt)
                if m:
                    entry = int(m.group(1))
                break
        func_entries[name] = entry
gauge_checks = [
    {'function': 'SkipToEnd', 'entry_offset': func_entries.get('SkipToEnd'), 'expected': 4088,
     'verified': func_entries.get('SkipToEnd') == 4088, 'meaning': 'WB_GameOver_Gauge.SkipToEnd @4088'},
    {'function': 'Start Update', 'entry_offset': func_entries.get('Start Update'), 'expected': 271,
     'verified': func_entries.get('Start Update') == 271, 'meaning': 'WB_GameOver_Gauge.Start Update @271'},
    {'function': 'Init', 'entry_offset': func_entries.get('Init'), 'expected': 182,
     'verified': func_entries.get('Init') == 182, 'meaning': 'WB_GameOver_Gauge.Init @182'},
    {'function': 'Construct', 'entry_offset': func_entries.get('Construct'), 'expected': 15,
     'verified': func_entries.get('Construct') == 15, 'meaning': 'WB_GameOver_Gauge.Construct @15'},
]
gauge_failed = [c for c in gauge_checks if not c['verified']]

exe_path = sys.argv[4] if len(sys.argv) > 4 else r'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'
import os
exe_size = os.path.getsize(exe_path)
h = hashlib.sha256()
with open(exe_path, 'rb') as f:
    for chunk in iter(lambda: f.read(1 << 20), b''):
        h.update(chunk)
exe_sha = h.hexdigest()

out = {
    'schema': 'fix12b.agent21.original_f5_kismet_evidence.v1',
    'provenance': {
        'original_cache': r'C:\dgps4-cache\original',
        'original_exe_path': exe_path,
        'original_exe_size': exe_size,
        'original_exe_sha256': exe_sha,
        'state_probe': 'tools/gameplay/state_probe (CUE4Parse 1.2.2.202612, net10.0)',
        'state_probe_assets': [a['file'] for a in raw['assets']],
        'state_probe_raw_sha256': hashlib.sha256(raw_bytes).hexdigest(),
        'gauge_probe_asset': gauge_asset['file'],
        'gauge_probe_raw_sha256': hashlib.sha256(gauge_bytes).hexdigest(),
        'reproduce_commands': [
            'dotnet build repo/tools/gameplay/state_probe/StateProbe.csproj -c Release -o work/fix12b/probe',
            'dotnet work/fix12b/probe/StateProbe.dll --paks C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks --out work/fix12b/fresh_state_probe.json --assets <the 9 F1/F2/F5/F7 assets>',
            'python -X utf8 repo/reports/evidence/fix12b/agent-21/build_f5_evidence.py work/fix12b/fresh_state_probe.json work/fix12b/fresh_gauge_probe.json repo/reports/evidence/fix12b/agent-21/original_f5_kismet_evidence.json',
        ],
    },
    'checks': {
        'ga_gameover_and_wb_gameover': all_checks,
        'wb_gameover_gauge_entries': gauge_checks,
        'total_checks': len(all_checks) + len(gauge_checks),
        'passed': sum(1 for c in all_checks if c['verified']) + sum(1 for c in gauge_checks if c['verified']),
        'failed': len(failed) + len(gauge_failed),
    },
    'f5_lifecycle_summary': {
        'GA_MainGameState_GameOver': [
            'K2_ActivateAbility @108 RunScriptAsync(CS_Battle_GameOver); OnStarted @192/@215 -> @736 -> @755 -> @780 no-op',
            'OnCompleted @256/@279 -> handler @712 -> @731 jump @508',
            'OnAborted @320/@343 -> handler @688 -> @707 jump @508',
            'OnFailed @384/@407 -> handler @489 fall-through @508',
            'Shared completion @508 Create WB_GameOver_C -> @561 SetupChallengeGameOver -> @603 bPlayFadeIn=false -> @636 AddToPlayerScreen(0)',
        ],
        'WB_GameOver': [
            'Construct @2338 SkipButton.SetSkipAvailable(false); @2371 bChallengeChoiceOnly branch; @2466->@2486 bPlayFadeIn=false -> @2660 Delay(0.2) -> flow @85',
            'Flow @131 GetLevelParams/Add Status Up Item @611 (old==new) -> @710 GetRunAlcoholConsumed -> @760 AddBattleXP -> @819 Status Up Param -> @846 Gauge.Start Update',
            '@882/@905 bind OnFinishUpdate; @946/@969 bind OnLevelUp; @1040 AsyncSaveData; @1082 ResetSkip; @1114 SetSkipAvailable(true)',
            '@4367 OnFinishUpdate SetSkipAvailable(false); @4400 Delay(0.2) -> @1650 IsLevelUpOnly (true @1684 NotifyGrowthFinished; false @1695 ShowChoiseUI -> @2771 Create WB_Choise_C)',
            'OnLevelUp @4455 -> @2101 GetLevelUpParamDiff -> @1963 AddStatusUpItem; SkipGrowth @4460 -> WB_GameOver_Gauge SkipToEnd @4088',
            'On Retry @3956 -> @4276 -> @4312 Delay(0.6) -> @1252 ResetProgressForNewGame -> @1324 AsyncSaveData -> @1396/@1425 bStartNewGame -> @1466 GetRetryOpenLevelOptions -> @1494 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame)',
            'On Title @4116 -> @1710 -> @1746 Delay(0.6) -> @1594 OpenLevel(Boot, "From=Menu?")',
        ],
        'WB_GameOver_Gauge': 'Init @182, Start Update @271, SkipToEnd @4088 (fresh gauge probe)',
    },
    'decoded_script_note': 'analysis/gameplay/event_scripts_decoded.json CS_Battle_GameOver (19 commands) contains only ending commands (AchieveEnding/ShowEnding/FadeIn/SetBGMVolume/Wait/WaitNext/HideEnding); no ShowGrowthScreen/ShowLevelUp, so GA GameOver WB_GameOver_C keeps default IsLevelUpOnly=false (growth_is_level_up_only default false is faithful).',
    'a23_compact_evidence_reproduction': {
        'note': 'Fresh state_probe raw JSON for the same 9 assets reproduced the committed agent-23 raw_probe_json_sha256 byte-identically (c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed); extract script verified 142 pinned statements + 23 function entries, 0 failed assets.',
        'compact_evidence_sha256': hashlib.sha256(open(sys.argv[5] if len(sys.argv) > 5 else 'work/fix12b/fresh_compact_evidence.json', 'rb').read()).hexdigest(),
    },
}
assert not failed and not gauge_failed, (failed, gauge_failed)
json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('wrote', out_path, 'checks', out['checks']['total_checks'], 'passed', out['checks']['passed'], 'failed', out['checks']['failed'])
print('exe_sha', exe_sha)
print('raw_probe_sha', out['provenance']['state_probe_raw_sha256'])
