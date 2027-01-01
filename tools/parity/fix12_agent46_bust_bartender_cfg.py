#!/usr/bin/env python3
"""fix12 / agent-46: control-flow digest of GA_MainGameState_BustBartender (original UE5.8 cooked Blueprint).

Consumes the derived Kismet bytecode listing produced by `tools/gameplay/state_probe`
(CUE4Parse; no raw package bytes) and reconstructs the ExecuteUbergraph control flow:

  * function entries (stub -> ExecuteUbergraph(EntryPoint))
  * jump / jump-if-not edges, latent Delay SkipOffset resume roots
  * local Blueprint function calls as nested ExecuteUbergraph frames (the stub pushes
    its own return sentinel @8573, so PopExecutionFlow returns from the callee, not to
    the instruction following the call)
  * virtual calls on objects (widgets/async actions), native calls, delegate binds,
    script/widget/curve object constants
  * deterministic witness paths (BFS over (pc, flow-stack, call-stack) states) from
    chosen roots, recording key milestones and the shortest witness chain.

Evidence only: it derives no gameplay formulas and writes no game assets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import deque

STMT_RE = re.compile(r'^(EX_\w+)<EX_\w+>@(\d+)\b')
STACK_RE = re.compile(r"StackNode=Class'[^']*:([A-Za-z0-9_]+)'")
SKIP_RE = re.compile(r'EX_SkipOffsetConst\(Value=(\d+)\)')
FLOAT_RE = re.compile(r'EX_FloatConst\(Value=([-0-9.eE+]+)\)')
PATH_RE = re.compile(r'Path:\[([^\]]+)\]')
VFNAME_RE = re.compile(r'VirtualFunctionName=([^)\n]+)')
SYNC_CALLS = {
    "GetWorldSubsystem", "GetGameInstanceSubsystem", "GetAllWidgetsOfClass",
    "Array_Get", "Array_Length", "Array_Add", "Array_Clear", "Array_Random",
    "Add_IntInt", "Less_IntInt", "Add_VectorVector", "K2_GetActorLocation",
    "GetPlayerCameraManager", "IsValid", "Not_PreBool", "EqualEqual_IntInt",
    "Conv_IntToFloat", "MakeVector", "Add_VectorFloat", "GetGameTimeInSeconds",
}


def short_const(v: str) -> str:
    v = v.strip()
    for pre in ("CBS_ScriptAsset'", "WidgetBlueprintGeneratedClass'", "BlueprintGeneratedClass'",
                "CurveFloat'", "Class'", "Object'"):
        if v.startswith(pre):
            body = v[len(pre):].rstrip("'")
            return pre.rstrip("'") + ":" + body.split(".")[-1]
    return v[:80]


def describe(raw: str) -> tuple[list[str], list[str]]:
    """Return (semantic tokens, classification hints) of one Kismet statement."""
    typ = raw.split('<')[0]
    toks: list[str] = []
    local_names: list[str] = []
    vcall_names: list[str] = []

    # object constants (script assets / widget classes / curves / subsystem classes)
    for m in re.finditer(r'EX_ObjectConst\(Value=([^)]+)\)', raw):
        v = m.group(1).strip()
        if any(k in v for k in ("CBS_ScriptAsset", "WidgetBlueprintGeneratedClass", "BlueprintGeneratedClass",
                                "CurveFloat'", "Class'/Script/Bacchus.")):
            toks.append("const " + short_const(v))

    # native / final calls
    for m in STACK_RE.finditer(raw):
        fn = m.group(1)
        if fn in SYNC_CALLS:
            continue
        toks.append("call " + fn + "()")

    if typ == "EX_CallMath" and "KismetSystemLibrary:Delay" in raw:
        sec = FLOAT_RE.search(raw)
        sk = SKIP_RE.search(raw)
        toks.append("Delay(%ss) resume@%s" % (sec.group(1) if sec else "?", sk.group(1) if sk else "?"))

    # local function calls on self vs virtual calls on an object
    if typ == "EX_LocalVirtualFunction":
        m = VFNAME_RE.search(raw)
        if m:
            local_names.append(m.group(1).strip())
            toks.append("localcall " + m.group(1).strip())
    elif typ in ("EX_Context", "EX_VirtualFunction"):
        m = VFNAME_RE.search(raw)
        if m:
            name = m.group(1).strip()
            if "EX_LocalVirtualFunction(" in raw:
                vcall_names.append(name)
                toks.append("objcall " + name)
            else:
                toks.append("vcall " + name)

    if typ == "EX_BindDelegate":
        m = re.search(r'FunctionName=([^ )]+)', raw)
        if m:
            toks.append("bind " + m.group(1))
    if typ == "EX_Jump":
        m = re.search(r'CodeOffset=(\d+)', raw)
        if m:
            toks.append("jump->" + m.group(1))
    if typ == "EX_JumpIfNot":
        m = re.search(r'CodeOffset=(\d+)', raw)
        p = re.search(r'BooleanExpression=(.*?) CodeOffset=', raw)
        cond = p.group(1) if p else raw
        paths = PATH_RE.findall(cond)
        toks.append("ifnot %s -> %s" % (paths[-1] if paths else "?", m.group(1) if m else "?"))
    if typ == "EX_PushExecutionFlow":
        m = re.search(r'PushingAddress=(\d+)', raw)
        if m:
            toks.append("push " + m.group(1))
    if typ == "EX_ComputedJump":
        toks.append("computedjump")
    if typ in ("EX_LetObj", "EX_LetBool", "EX_Let"):
        p = re.search(r'(?:Variable|Property)=EX_(?:LocalVariable|InstanceVariable)\(Variable=\{New:\{Path:\[([^\]]+)\]', raw)
        if p and (typ != "EX_LetObj" or "EX_InstanceVariable" in raw or "Temp_" in p.group(1) or "CoinFlip" in p.group(1)):
            toks.insert(0, "set " + p.group(1))
    if typ == "EX_SetArray":
        p = re.search(r'AssigningProperty=EX_LocalVariable\(Variable=\{New:\{Path:\[([^\]]+)\]', raw)
        if p:
            toks.insert(0, "setarray " + p.group(1))
    # game-event tag constants
    for m in re.finditer(r'EX_NameConst\(Value=(Bacchus\.[A-Za-z0-9_.]+)\)', raw):
        toks.append("event " + m.group(1))
    return toks, local_names, vcall_names


def norm(toks: list[str]) -> list[str]:
    out: list[str] = []
    for t in toks:
        if not out or out[-1] != t:
            out.append(t)
    return out


class Flow:
    def __init__(self, probe_path: str, asset_sub: str):
        raw = open(probe_path, 'rb').read()
        # fix12 agent-2: git stores text blobs with LF, while a Windows checkout
        # may hand us CRLF. Hash canonical LF bytes so probe_sha256 and the
        # regenerated digest are identical on every host/line-ending setting.
        self.raw_bytes = raw.replace(b'\r\n', b'\n')
        self.probe_sha256 = hashlib.sha256(self.raw_bytes).hexdigest()
        d = json.loads(self.raw_bytes.decode('utf-8'))
        assets = [x for x in d['assets'] if asset_sub in x['file']]
        if len(assets) != 1:
            raise SystemExit('asset %r matched %d' % (asset_sub, len(assets)))
        self.asset = assets[0]
        self.exports = self.asset['exports']
        self.all_functions = [
            (e['name'], len(e.get('kismet') or []))
            for e in self.exports if e.get('kind') == 'function'
        ]
        self.ub = None
        for e in self.exports:
            if e.get('kind') == 'function' and e['name'].startswith('ExecuteUbergraph_'):
                self.ub = e
        if self.ub is None:
            raise SystemExit('no ExecuteUbergraph in asset')
        self.fn_entry: dict[str, int] = {}
        for e in self.exports:
            if e.get('kind') != 'function' or e is self.ub:
                continue
            m = re.search(r'EX_IntConst\(Value=(\d+)\)', ' '.join(e.get('kismet', [])))
            if m:
                self.fn_entry[e['name']] = int(m.group(1))
        self.stmts: dict[int, str] = {}
        for l in self.ub['kismet']:
            m = STMT_RE.match(l)
            if m:
                self.stmts[int(m.group(2))] = l
        self.offsets = sorted(self.stmts)
        self.next_off = {o: (self.offsets[i + 1] if i + 1 < len(self.offsets) else None)
                         for i, o in enumerate(self.offsets)}
        self.entry_by_off = {v: k for k, v in self.fn_entry.items()}
        self.sentinel = self.fn_entry.get('ExecuteUbergraph_Return_Sentinel')
        if self.sentinel is None:
            ret = [o for o in self.offsets if self.stmts[o].startswith('EX_Return')]
            self.sentinel = ret[0] if ret else None
        self.desc: dict[int, list[str]] = {}
        self.localcall: dict[int, str] = {}
        for o in self.offsets:
            toks, local_names, vcall_names = describe(self.stmts[o])
            # A top-level EX_LocalVirtualFunction naming a function of THIS Blueprint is a
            # nested local call; anything else is an object virtual call on a widget/async action.
            if self.stmts[o].startswith('EX_LocalVirtualFunction'):
                for i, name in enumerate(local_names):
                    if name in self.fn_entry:
                        self.localcall[o] = name
                    else:
                        toks = [t.replace("localcall " + name, "vcall " + name) for t in toks]
            self.desc[o] = toks

    # -- helpers ----------------------------------------------------------
    def is_latent_resume(self, pc: int) -> int | None:
        raw = self.stmts[pc]
        if raw.startswith('EX_CallMath') and 'KismetSystemLibrary:Delay' in raw:
            m = SKIP_RE.search(raw)
            return int(m.group(1)) if m else None
        return None

    # -- control flow -----------------------------------------------------
    def successors(self, state: tuple) -> list[tuple]:
        pc, fs, cs = state
        raw = self.stmts[pc]
        typ = raw.split('<')[0]
        nxt = self.next_off[pc]
        nxt_state = (nxt, fs, cs) if nxt is not None else None
        out: list[tuple] = []

        def add(s):
            if s is not None and s[0] is not None:
                out.append(s)

        if typ in ('EX_Return', 'EX_EndOfScript'):
            if cs:
                ret_pc, caller_fs = cs[-1]
                add((ret_pc, caller_fs, cs[:-1]))
            return out
        if typ == 'EX_ComputedJump':
            return out
        if typ == 'EX_Jump':
            m = re.search(r'CodeOffset=(\d+)', raw)
            if m:
                add((int(m.group(1)), fs, cs))
            return out
        if typ == 'EX_JumpIfNot':
            m = re.search(r'CodeOffset=(\d+)', raw)
            add(nxt_state)
            if m:
                add((int(m.group(1)), fs, cs))
            return out
        if typ == 'EX_PushExecutionFlow':
            m = re.search(r'PushingAddress=(\d+)', raw)
            if m and nxt_state is not None:
                add((nxt, fs + (int(m.group(1)),), cs))
            return out
        if typ == 'EX_PopExecutionFlow':
            if fs:
                add((fs[-1], fs[:-1], cs))
            return out
        if typ == 'EX_PopExecutionFlowIfNot':
            if 'BooleanExpression=EX_False()' in raw:
                if fs:
                    add((fs[-1], fs[:-1], cs))
                return out
            add(nxt_state)
            if fs:
                add((fs[-1], fs[:-1], cs))
            return out
        if self.is_latent_resume(pc) is not None:
            return out  # suspends; continuation is a fresh ExecuteUbergraph root
        if pc in self.localcall:
            ent = self.fn_entry[self.localcall[pc]]
            ret_pc = nxt
            new_cs = cs + ((ret_pc, fs),) if ret_pc is not None else cs
            add((ent, (self.sentinel,) if self.sentinel is not None else (), new_cs))
            return out
        add(nxt_state)
        return out

    def initial(self, root: int) -> tuple:
        return (root, (self.sentinel,) if self.sentinel is not None else (), ())

    def bfs(self, root: int, max_states: int = 300000) -> dict[int, list[str]]:
        """Shortest witness chain (semantic tokens) for every statement reachable from root."""
        start = self.initial(root)
        seen = {start}
        chain = {start: []}
        q = deque([start])
        reached: dict[int, list[str]] = {}
        while q and len(seen) < max_states:
            pc, fs, cs = q.popleft()
            state = (pc, fs, cs)
            ch = chain[state]
            toks = self.desc.get(pc, [])
            nch = norm(ch + toks)
            if pc not in reached:
                reached[pc] = nch
            for succ in self.successors(state):
                if succ not in seen:
                    seen.add(succ)
                    chain[succ] = ch if not toks else nch
                    q.append(succ)
        return reached

    def latent_resumes(self, reached: dict[int, list[str]]) -> list[dict]:
        out = []
        for pc in sorted(reached):
            sk = self.is_latent_resume(pc)
            if sk is not None:
                out.append({'offset': pc, 'resume': sk, 'tokens': norm(self.desc[pc])})
        return out


MILESTONES = [
    ("MarkFamWon", lambda d, r: any("call MarkFamWon()" in t for t in d)),
    ("RunScriptAsync", lambda d, r: any("call RunScriptAsync()" in t for t in d)),
    ("Select_CS_EVENT_010_00", lambda d, r: any("const CBS_ScriptAsset:CS_EVENT_010_00" in t for t in d)),
    ("Select_CS_Battle_Win", lambda d, r: any("const CBS_ScriptAsset:CS_Battle_Win" in t for t in d)),
    ("bIsRecoverCoinFlip_branch", lambda d, r: any("ifnot bIsRecoverCoinFlip" in t for t in d)),
    ("WB_CoinFlip_create", lambda d, r: any("WidgetBlueprintGeneratedClass:WB_CoinFlip_C" in t for t in d)),
    ("bind_OnPressed_Event", lambda d, r: any(t == "bind OnPressed_Event" for t in d)),
    ("localcall_Result", lambda d, r: "localcall Result" in d),
    ("CoinFlip_Result_RandomBool", lambda d, r: "RandomBool" in r),
    ("WB_CoinFlipResult_create", lambda d, r: "WB_CoinFlipResult_C" in r),
    ("Shuffle_false", lambda d, r: any("call Shuffle()" in t for t in d)),
    ("Glass_Restart_objcall", lambda d, r: "objcall Restart" in d),
    ("Turn_End_event", lambda d, r: any(t == "event Bacchus.Event.Turn.End" for t in d)),
    ("ChoiseSkillItem_GiveAbility", lambda d, r: "GA_MainGameState_ChoiseSkillItem_C" in r),
    ("K2_EndAbility_vcall", lambda d, r: "vcall K2_EndAbility" in d),
    ("localcall_Bust", lambda d, r: "localcall Bust" in d),
    ("localcall_Start_CoinFlip", lambda d, r: "localcall Start CoinFlip" in d),
    ("localcall_Start_Select_Reward_Item", lambda d, r: "localcall Start Select Reward Item" in d),
    ("localcall_PopCoin", lambda d, r: "localcall PopCoin" in d),
    ("localcall_Choise_Get_Special_Item", lambda d, r: "localcall Choise Get Special Item" in d),
    ("localcall_OnPressedAccept", lambda d, r: "localcall OnPressedAccept" in d),
    ("localcall_Add_SpecialItems", lambda d, r: "localcall Add SpecialItems" in d),
    ("pop_DestroyGlasses", lambda d, r: "destroy glasses" in r.lower()),
    ("SkillItem_Hovered_event", lambda d, r: any("event Bacchus.Event.SkillItem.Hovered" in t for t in d)),
    ("SkillItem_UnHovered_event", lambda d, r: any("event Bacchus.Event.SkillItem.UnHovered" in t for t in d)),
    ("SkillItem_Selected_event", lambda d, r: any("event Bacchus.Event.SkillItem.Selected" in t for t in d)),
    ("BP_SkillItem_spawn", lambda d, r: "BP_SkillItem_C" in r),
    ("spawn_IsReady_true", lambda d, r: "EX_NameConst(Value=IsReady)" in r and "SetBoolPropertyByName" in r),
    ("spawn_SkillItemData", lambda d, r: "RewardSkillItemDatas" in r),
    ("FinishSpawningActor", lambda d, r: any("FinishSpawningActor" in t for t in d)),
    ("TimelineFloat_WinItemDrop", lambda d, r: "CurveFloat_WinItemDrop" in r and "TimelineFloat" in r),
    ("WB_MainGame_SelectSkillItem_Hover", lambda d, r: "WB_MainGame_SelectSkillItem_Hover_C" in r),
    ("bIsSpecial_branch", lambda d, r: any("ifnot bIsSpecial" in t for t in d)),
    ("WB_Choise_create", lambda d, r: "WB_Choise_C" in r),
    ("WB_Ending_Kari_create", lambda d, r: "WB_Ending_Kari_C" in r),
    ("WB_MainGame_const", lambda d, r: "WB_MainGame_C" in r),
    ("objcall_Pop_Coin_UI", lambda d, r: "objcall Pop Coin UI" in d),
    ("objcall_Out_Coin_UI", lambda d, r: "objcall Out Coin UI" in d),
    ("CalcVictoryCoinReward", lambda d, r: any("call CalcVictoryCoinReward()" in t for t in d)),
    ("AddCoin_call", lambda d, r: any("call AddCoin()" in t for t in d)),
    ("PopCoin_Delay_0_5", lambda d, r: any("Delay(0.5s)" in t for t in d)),
    ("Delay_3s", lambda d, r: any("Delay(3s)" in t for t in d)),
    ("Delay_2s", lambda d, r: any("Delay(2s)" in t for t in d)),
]


def milestone_report(flow: Flow, root: int) -> dict:
    """BFS from root plus latent-continuation resumes (fresh ubergraph invocations)."""
    queue = [(root, 0, '')]
    done = set()
    milestones: dict[str, dict] = {}
    latent: list[dict] = []
    max_reached = 0
    qi = 0
    while qi < len(queue):
        pc_root, depth, prefix = queue[qi]
        qi += 1
        if (pc_root, depth) in done or depth > 6:
            continue
        done.add((pc_root, depth))
        reached = flow.bfs(pc_root)
        max_reached = max(max_reached, len(reached))
        for lr in flow.latent_resumes(reached):
            latent.append({'after_root': pc_root, 'offset': lr['offset'], 'resume': lr['resume'],
                           'tokens': lr['tokens'], 'via': prefix or ('@%d' % pc_root)})
            queue.append((lr['resume'], depth + 1,
                          (prefix + ' > ' if prefix else '') + 'resume@%d' % lr['resume']))
        for name, pred in MILESTONES:
            if name in milestones:
                continue
            for pc in sorted(reached):
                raw = flow.stmts[pc]
                if pred(flow.desc[pc], raw):
                    milestones[name] = {'offset': pc, 'tokens': norm(flow.desc[pc]),
                                        'via': prefix or ('@%d' % pc_root),
                                        'witness': reached[pc][-16:]}
                    break
    res = {name: milestones.get(name) for name, _ in MILESTONES}
    return {'root': root, 'root_name': flow.entry_by_off.get(root, '?'),
            'reachable_statements': max_reached, 'milestones': res,
            'latent_resumes': latent}


def static_summary(flow: Flow) -> dict:
    """Local callers, externally-invoked entry points, constants, delays, native calls."""
    callers: dict[str, list[dict]] = {}
    consts: dict[str, list[int]] = {}
    native: dict[str, list[int]] = {}
    delays: list[dict] = []
    events: dict[str, list[int]] = {}
    for pc in flow.offsets:
        raw = flow.stmts[pc]
        if pc in flow.localcall:
            callers.setdefault(flow.localcall[pc], []).append(
                {'offset': pc, 'caller': flow.entry_by_off.get(pc, '(shared ubergraph code)')})
        for m in re.finditer(r"EX_ObjectConst\(Value=((?:CBS_ScriptAsset|WidgetBlueprintGeneratedClass|BlueprintGeneratedClass|CurveFloat)'[^)]+)\)", raw):
            consts.setdefault(short_const(m.group(1)), []).append(pc)
        for m in STACK_RE.finditer(raw):
            native.setdefault(m.group(1), []).append(pc)
        sk = flow.is_latent_resume(pc)
        if sk is not None:
            sec = FLOAT_RE.search(raw)
            delays.append({'offset': pc, 'seconds': sec.group(1) if sec else None, 'resume': sk})
        for m in re.finditer(r'EX_NameConst\(Value=(Bacchus\.[A-Za-z0-9_.]+)\)', raw):
            events.setdefault(m.group(1), []).append(pc)
    return {
        'local_callers': {k: v for k, v in sorted(callers.items())},
        'local_functions_never_called_internally': sorted(
            set(flow.fn_entry) - set(callers) - {'K2_ActivateAbility'}),
        'object_constants': {k: v for k, v in sorted(consts.items())},
        'game_events_sent_or_waited': {k: v for k, v in sorted(events.items())},
        'delays': delays,
        'native_calls': {k: v for k, v in sorted(native.items())},
    }


DEFAULT_ROOTS = [
    'K2_ActivateAbility', 'Bust', 'Start CoinFlip', 'OnPressed_Event', 'Result',
    'Start Select Reward Item', 'Wait Item Select', 'Add SpecialItems',
    'EventReceived_344672E54150CD98197E418DAF8970EC', 'Choise Get Special Item',
    'OnPressedLeft_Event', 'OnPressedRight_Event', 'PopCoin', 'OnPressedAccept',
    'EventReceived_334C80334531415DF37D4E8B059837AB', 'After Reject',
    'OnSelectGoOutBar', 'OnSelectDrinkCoutinue', 'EventReceived_D20FDB994A88EB75648139BBB4D9895D',
    'Wait Check Unhover', 'Restart Check Unhover',
    'OnStarted_9DDB310C496DD206FCBDC2B570A3F23B', 'OnCompleted_9DDB310C496DD206FCBDC2B570A3F23B',
    'OnAborted_9DDB310C496DD206FCBDC2B570A3F23B', 'OnFailed_9DDB310C496DD206FCBDC2B570A3F23B',
    'OnTimelineFinished_6DCE9B88444703BF4A4526BED5D1E9C7',
    'OnTimelineUpdate_6DCE9B88444703BF4A4526BED5D1E9C7',
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe', required=True, help='state_probe JSON (CUE4Parse derived Kismet listing)')
    ap.add_argument('--asset', default='GA_MainGameState_BustBartender')
    ap.add_argument('--out', default='', help='JSON digest output path')
    ap.add_argument('--md', default='', help='Markdown digest output path')
    ap.add_argument('--roots', default='', help='comma-separated function names (default: all entry points)')
    args = ap.parse_args()

    flow = Flow(args.probe, args.asset)
    names = [n for n in args.roots.split(',') if n] if args.roots else DEFAULT_ROOTS
    roots = [flow.fn_entry[n] for n in names if n in flow.fn_entry]
    report = {
        'schema': 'dgps4.fix12_agent46.bust_bartender_cfg/2',
        'probe_sha256': flow.probe_sha256,
        'asset': flow.asset.get('asset_path') or flow.asset.get('file'),
        'ubergraph_statements': len(flow.stmts),
        'function_entries': dict(sorted(flow.fn_entry.items(), key=lambda kv: kv[1])),
        'functions_without_ubergraph_entry': {
            n: {'statements': c} for n, c in sorted(flow.all_functions)
            if n not in flow.fn_entry and not n.startswith('ExecuteUbergraph_')
        },
        'static': static_summary(flow),
        'roots': [milestone_report(flow, r) for r in roots],
    }
    key_offsets = sorted({v for r in report['roots'] for m in r['milestones'].values() if m
                          for v in [m['offset']]})
    report['key_statement_raw'] = {str(o): flow.stmts[o][:1100] for o in key_offsets}
    text = json.dumps(report, indent=1, ensure_ascii=False, sort_keys=False)
    if args.out:
        open(args.out, 'w', encoding='utf-8', newline='\n').write(text + '\n')
    if args.md:
        L = ['# GA_MainGameState_BustBartender ubergraph digest (fix12 agent-46)', '',
             '- probe sha256: `%s`' % flow.probe_sha256,
             '- asset: `%s`' % report['asset'],
             '- ubergraph statements: %d' % report['ubergraph_statements'],
             '- return sentinel: @%s' % flow.sentinel, '',
             '## Function entries', '']
        for n, o in sorted(flow.fn_entry.items(), key=lambda kv: kv[1]):
            L.append('- `%s` -> ExecuteUbergraph @%d' % (n, o))
        if report['functions_without_ubergraph_entry']:
            L += ['', '## Functions without an ExecuteUbergraph entry (non-ubergraph bodies)', '']
            for n, info in report['functions_without_ubergraph_entry'].items():
                L.append('- `%s` (%d statements)' % (n, info['statements']))
        L += ['', '## Local call sites (within this class)', '']
        for n, sites in report['static']['local_callers'].items():
            for s in sites:
                L.append('- `%s` <- @%d (%s)' % (n, s['offset'], s['caller']))
        L += ['', '## Functions never called internally', '']
        for n in report['static']['local_functions_never_called_internally']:
            L.append('- `%s`' % n)
        L += ['', '## Object constants', '']
        for k, v in report['static']['object_constants'].items():
            L.append('- `%s` @ %s' % (k, v))
        L += ['', '## Delay latent calls', '']
        for d in report['static']['delays']:
            L.append('- @%d Delay(%ss) resume@%s' % (d['offset'], d['seconds'], d['resume']))
        L += ['', '## Roots / milestones (shortest witness chains)', '']
        for r in report['roots']:
            L.append('### %s @%d' % (r['root_name'], r['root']))
            for mn, hit in r['milestones'].items():
                if hit:
                    L.append('- **%s** @%d [via %s]: `%s`' % (mn, hit['offset'], hit.get('via', ''),
                                                              ' ; '.join(hit['tokens'])))
                    L.append('  - witness: `%s`' % ' > '.join(hit['witness']))
            for lr in r['latent_resumes']:
                L.append('- latent @%d -> resume@%d after `%s` (via %s)' % (
                    lr['offset'], lr['resume'], ' ; '.join(lr['tokens']), lr['via']))
            L.append('')
        open(args.md, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('asset=%s stmts=%d functions=%d roots=%d' % (report['asset'], len(flow.stmts), len(flow.fn_entry), len(roots)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
