import json, re, hashlib, sys

raw_path = sys.argv[1]
out_path = sys.argv[2]
raw_bytes = open(raw_path, 'rb').read()
raw = json.loads(raw_bytes.decode('utf-8'))
a = [x for x in raw['assets'] if x['file'].endswith('GA_MainGameState_BustPlayer.uasset')][0]
ub = [e for e in a['exports'] if e.get('name', '').startswith('ExecuteUbergraph')][0]['kismet']
by_off = {}
for s in ub:
    m = re.match(r'^([^@]+)@(\d+)', s)
    if m:
        by_off.setdefault(int(m.group(2)), []).append(s)

def find_func_entry(name):
    for e in a['exports']:
        if e.get('name') == name:
            for s in (e.get('kismet') or []):
                if 'StackNode=Function' in s and 'ExecuteUbergraph_GA_MainGameState_BustPlayer' in s:
                    m = re.search(r'EX_IntConst\(Value=(\d+)\)', s)
                    if m:
                        return int(m.group(1))
    return None

checks_spec = [
 (1089, ['RunScriptAsync', 'CS_EVENT_020_00'], 'LP==0: RunScriptAsync(CS_EVENT_020_00) with empty script args'),
 (1169, ['EX_BindDelegate', 'OnStarted_8DE477744C469914F1D5CBAECEB8B11F'], 'LP==0 bind OnStarted_8DE'),
 (1233, ['EX_BindDelegate', 'OnCompleted_8DE477744C469914F1D5CBAECEB8B11F'], 'LP==0 bind OnCompleted_8DE'),
 (1297, ['EX_BindDelegate', 'OnAborted_8DE477744C469914F1D5CBAECEB8B11F'], 'LP==0 bind OnAborted_8DE'),
 (1361, ['EX_BindDelegate', 'OnFailed_8DE477744C469914F1D5CBAECEB8B11F'], 'LP==0 bind OnFailed_8DE'),
 (1425, ['Activate'], 'LP==0 RunScriptAsync Activate'),
 (61, ['K2Node_CustomEvent_Instance_6'], 'OnAborted_8DE handler entry'),
 (305, ['K2Node_CustomEvent_Instance_5'], 'OnCompleted_8DE handler entry'),
 (324, ['EX_Jump', 'CodeOffset=80'], 'OnCompleted_8DE jump to @80'),
 (100, ['GiveAbilityAndActivateOnce', 'GA_MainGameState_GameOver'], 'GiveAbilityAndActivateOnce(GA_MainGameState_GameOver_C)'),
 (290, ['K2_EndAbility'], 'K2_EndAbility@290'),
 (329, ['K2Node_CustomEvent_Instance_4'], 'OnStarted_8DE handler entry'),
 (348, ['PopExecutionFlow'], 'OnStarted_8DE no-op pop'),
 (41, ['K2Node_CustomEvent_Instance_7'], 'OnFailed_8DE handler entry'),
 (60, ['PopExecutionFlow'], 'OnFailed_8DE no-op pop'),
 (943, ['EqualEqual_IntInt', 'Value=0'], 'EqualEqual_IntInt(GetLP, 0)'),
 (977, ['JumpIfNot', 'CodeOffset=1462'], 'LP==0 JumpIfNot else branch @1462'),
 (1462, ['GetGameInstanceSubsystem'], 'LP!=0 branch entry'),
 (1492, ['GetLP'], 'LP!=0 read GetLP'),
 (1542, ['RemainLife', 'GetLP'], 'ScriptArgs Map RemainLife = GetLP'),
 (1615, ['RunScriptAsync', 'CS_Battle_Lose'], 'LP!=0: RunScriptAsync(CS_Battle_Lose) with RemainLife args'),
 (1695, ['EX_BindDelegate', 'OnStarted_6F6C47534C391EF16726079CE92C9E31'], 'LP!=0 bind OnStarted_6F6C'),
 (1759, ['EX_BindDelegate', 'OnCompleted_6F6C47534C391EF16726079CE92C9E31'], 'LP!=0 bind OnCompleted_6F6C'),
 (1823, ['EX_BindDelegate', 'OnAborted_6F6C47534C391EF16726079CE92C9E31'], 'LP!=0 bind OnAborted_6F6C'),
 (1887, ['EX_BindDelegate', 'OnFailed_6F6C47534C391EF16726079CE92C9E31'], 'LP!=0 bind OnFailed_6F6C'),
 (1951, ['Activate'], 'LP!=0 RunScriptAsync Activate'),
 (349, ['K2Node_CustomEvent_Instance_3'], 'OnFailed_6F6C handler entry'),
 (368, ['K2_EndAbility'], 'K2_EndAbility@368'),
 (383, ['K2Node_CustomEvent_Instance_2'], 'OnAborted_6F6C handler entry'),
 (402, ['PopExecutionFlow'], 'OnAborted_6F6C no-op pop'),
 (403, ['K2Node_CustomEvent_Instance_1'], 'OnCompleted_6F6C handler entry'),
 (422, ['EX_Jump', 'CodeOffset=368'], 'OnCompleted_6F6C jump to @368'),
 (427, ['K2Node_CustomEvent_Instance'], 'OnStarted_6F6C handler entry'),
 (446, ['PopExecutionFlow'], 'OnStarted_6F6C no-op pop'),
 (3285, ['RandomBool'], 'Start CoinFlip RandomBool (RNG)'),
 (3325, ['Create', 'WB_CoinFlipResult'], 'Create WB_CoinFlipResult_C'),
 (3419, ['AddToPlayerScreen'], 'AddToPlayerScreen(0)'),
 (3466, ['WaitDelay', 'EX_FloatConst(Value=2)'], 'WaitDelay 2.0 s'),
 (3531, ['EX_BindDelegate', 'OnFinish'], 'Bind OnFinish'),
 (3554, ['EX_AddMulticastDelegate', 'OnFinish'], 'OnFinish += handler'),
]

checks = []
for off, toks, meaning in checks_spec:
    hits = by_off.get(off, [])
    ok = any(all(t in s for t in toks) for s in hits)
    excerpt = None
    for s in hits:
        if all(t in s for t in toks):
            excerpt = s[:360]
            break
    if excerpt is None and hits:
        excerpt = hits[0][:360]
    checks.append({
        'offset': off, 'meaning': meaning, 'required_tokens': toks,
        'verified': ok, 'statement_excerpt': excerpt,
    })

entries = {
    'K2_ActivateAbility': find_func_entry('K2_ActivateAbility'),
    'Bust': find_func_entry('Bust'),
    'OnStarted_8DE': find_func_entry('OnStarted_8DE477744C469914F1D5CBAECEB8B11F'),
    'OnCompleted_8DE': find_func_entry('OnCompleted_8DE477744C469914F1D5CBAECEB8B11F'),
    'OnAborted_8DE': find_func_entry('OnAborted_8DE477744C469914F1D5CBAECEB8B11F'),
    'OnFailed_8DE': find_func_entry('OnFailed_8DE477744C469914F1D5CBAECEB8B11F'),
    'OnStarted_6F6C': find_func_entry('OnStarted_6F6C47534C391EF16726079CE92C9E31'),
    'OnCompleted_6F6C': find_func_entry('OnCompleted_6F6C47534C391EF16726079CE92C9E31'),
    'OnAborted_6F6C': find_func_entry('OnAborted_6F6C47534C391EF16726079CE92C9E31'),
    'OnFailed_6F6C': find_func_entry('OnFailed_6F6C47534C391EF16726079CE92C9E31'),
    'Start CoinFlip': find_func_entry('Start CoinFlip'),
    'OnFinish_37D1': find_func_entry('OnFinish_37D1A22146FBFCF2625FB7B1BE50022B'),
    'OnPressed_Event': find_func_entry('OnPressed_Event'),
    'Result': find_func_entry('Result'),
}
checks.append({
    'offset': None, 'meaning': 'Function -> ubergraph entry offsets', 'required_tokens': [],
    'verified': (entries['OnCompleted_8DE'] == 305 and entries['OnAborted_8DE'] == 61 and
                 entries['OnFailed_8DE'] == 41 and entries['OnStarted_8DE'] == 329 and
                 entries['OnFailed_6F6C'] == 349 and entries['OnCompleted_6F6C'] == 403 and
                 entries['OnAborted_6F6C'] == 383 and entries['OnStarted_6F6C'] == 427 and
                 entries['OnAborted_6F6C'] == 383 and entries['Result'] == 3628 and
                 entries['Start CoinFlip'] == 3275 and entries['OnPressed_Event'] == 2078),
    'function_entries': entries,
})
failed = [c for c in checks if not c['verified']]

exe_path = r'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'
import os
exe_size = os.path.getsize(exe_path)
h = hashlib.sha256()
with open(exe_path, 'rb') as f:
    for chunk in iter(lambda: f.read(1 << 20), b''):
        h.update(chunk)
exe_sha = h.hexdigest()

out = {
    'schema': 'fix12b.agent21.original_f3_f4_bustplayer_kismet_evidence.v1',
    'provenance': {
        'original_cache': r'C:\dgps4-cache\original',
        'original_exe_path': exe_path,
        'original_exe_size': exe_size,
        'original_exe_sha256': exe_sha,
        'state_probe': 'tools/gameplay/state_probe (CUE4Parse 1.2.2.202612, net10.0)',
        'asset': a['file'],
        'state_probe_raw_sha256': hashlib.sha256(raw_bytes).hexdigest(),
        'ubergraph_statement_count': len(ub),
        'export_count': len(a['exports']),
        'reproduce_commands': [
            'dotnet build repo/tools/gameplay/state_probe/StateProbe.csproj -c Release -o work/fix12b/probe',
            'dotnet work/fix12b/probe/StateProbe.dll --paks C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks --out work/fix12b/fresh_state_probe.json --assets <9 assets>',
            'python -X utf8 repo/reports/evidence/fix12b/agent-21/build_f3_f4_evidence.py work/fix12b/fresh_state_probe.json repo/reports/evidence/fix12b/agent-21/original_f3_f4_bustplayer_kismet_evidence.json',
        ],
    },
    'checks': {
        'bustplayer': checks,
        'total': len(checks),
        'passed': sum(1 for c in checks if c['verified']),
        'failed': len(failed),
    },
    'f3_f4_summary': {
        'LP_eq_0_path': [
            'K2_ActivateAbility @863 GetLP @893 -> EqualEqual_IntInt(GetLP,0) @943 -> JumpIfNot @977',
            'RunScriptAsync(CS_EVENT_020_00, empty args) @1089; bind 8DE OnStarted@1169 OnCompleted@1233 OnAborted@1297 OnFailed@1361; Activate @1425',
            'OnCompleted_8DE entry @305 -> Jump @324 to @80 -> GiveAbilityAndActivateOnce(GameOver_C) @100 -> K2_EndAbility@290',
            'OnAborted_8DE entry @61 -> fallthrough @80 -> GiveAbilityAndActivateOnce(GameOver_C) @100 -> K2_EndAbility@290',
            'OnStarted_8DE @329 -> pop @348 (no-op); OnFailed_8DE @41 -> pop @60 (no-op)',
        ],
        'LP_ne_0_path': [
            'GetLP @1492 -> Map RemainLife=GetLP @1542/@1579 -> RunScriptAsync(CS_Battle_Lose, args) @1615; bind 6F6C OnStarted@1695 OnCompleted@1759 OnAborted@1823 OnFailed@1887; Activate @1951',
            'OnCompleted_6F6C @403 -> Jump @422 to @368 K2_EndAbility@368',
            'OnFailed_6F6C @349 -> K2_EndAbility@368',
            'OnAborted_6F6C @383 -> pop @402 (no-op); OnStarted_6F6C @427 -> pop @446 (no-op)',
        ],
        'coin_flip': [
            'Start CoinFlip entry @3275 -> RandomBool @3285 -> Create WB_CoinFlipResult_C @3325 -> AddToPlayerScreen @3419 -> WaitDelay(2.0) @3466 -> Bind OnFinish @3531/@3554',
            'OnPressed_Event entry @2078 removes WB_CoinFlip -> Result entry @3628 (DoOnce)',
        ],
    },
}
assert not failed, failed
json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('wrote', out_path, 'checks', len(checks), 'passed', out['checks']['passed'], 'failed', out['checks']['failed'])
print('entries', entries)
