#!/usr/bin/env python3
"""fix12 / agent-46: original-Kismet flow digest for GA_MainGameState_BustBoth (T27 / F1).

Consumes two derived, committed JSON artifacts (no raw game bytes):

  * a `tools/gameplay/state_probe` listing of the original UE 5.8 cooked
    Blueprint `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth`
    (CUE4Parse 1.2.2.202612, mappings generated from the shipping executable),
  * `analysis/gameplay/event_scripts_decoded.json` (decoded top-level command
    sequence of `/Game/Bacchus/EventScript/Battle/CS_Battle_Draw`).

It reconstructs the small ExecuteUbergraph control flow directly from the
Kismet statement listing and checks the concrete invariants that define the
original BustBoth / T27 behaviour (the fix12 F1 mismatch):

  * K2_ActivateAbility @604 jumps to @29, builds an empty CBS_ScriptArgs
    record, calls RunScriptAsync(self, CS_Battle_Draw, args) @127, guards the
    result with IsValid @168 / JumpIfNot @197 (invalid -> return @609),
    binds+adds OnStarted/OnCompleted/OnAborted/OnFailed @211/@234/@275/@298/
    @339/@362/@403/@426, calls Activate @467 and returns @503 -> @609.
  * OnStarted @580 only stores the callback Instance and returns @609
    (no K2_EndAbility).
  * OnCompleted @556, OnAborted @532 and OnFailed @508 store the callback
    Instance and jump to @10 `K2_EndAbility` (then @24 -> @609).
  * The only script asset referenced by the state is CS_Battle_Draw; there is
    no MarkFamWon, no WB_Ending_Kari/WB_GameOver, no other CS_* script and no
    Delay/TransitionToNextState in the state ubergraph.
  * CS_Battle_Draw's decoded top-level command list is sequential and
    unconditional for the three result commands:
    BP_ChobiCommand_AddCoinBattleWin_C @26 -> BP_ChobiCommand_HideCoinUI_C @30
    -> BCS_ChobiCommand_RestartMainGame @45; the only branches are cosmetic
    (a FamTableLevel>=2 firefly SpawnEffect switch @24 and a 5-way dialogue
    Random @37). No HideOverkillBonus / ShowOverkillBonus / ShowLevelUp /
    StartSearchMode / ending command is present.

Usage:
  python tools/parity/fix12_agent46_bust_both_flow.py \
      --probe reports/evidence/fix12/agent-46/state_probe_bust_both.json \
      --out reports/evidence/fix12/agent-46/bust_both_cfg_digest.json \
      --md reports/evidence/fix12/agent-46/bust_both_cfg_digest.md

Exit status is 1 if any invariant fails. Output is deterministic (LF newlines).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = 'dgps4.fix12_agent46.bust_both_flow/1'

CALLBACKS = ('OnStarted', 'OnCompleted', 'OnAborted', 'OnFailed')

# Classes that must never appear in the CS_Battle_Draw top-level command
# sequence (they belong to CS_Battle_Win / CS_EVENT_010_00 / CS_Battle_Lose /
# CS_Battle_GameOver / endings or to other states).
FORBIDDEN_DRAW_CLASSES = (
    'BP_ChobiCommand_HideOverkillBonus_C',
    'BCS_ChobiCommand_ShowOverkillBonus',
    'BCS_ChobiCommand_HideOverkillBonus',
    'BCS_ChobiCommand_ShowLevelUp',
    'BCS_ChobiCommand_StartSearchMode',
    'BCS_ChobiCommand_AddBattleXP',
    'BCS_ChobiCommand_AchieveEnding',
    'BCS_ChobiCommand_ShowEnding',
    'BCS_ChobiCommand_HideEnding',
)


def lf_bytes(raw: bytes) -> bytes:
    return raw.replace(b'\r\n', b'\n')


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


STMT_RE = re.compile(r'^EX_(\w+)<EX_\w+>@(\d+)(?:\s+(.*))?$', re.S)


def parse_statements(kismet: list[str]) -> list[dict]:
    out = []
    for raw in kismet:
        m = STMT_RE.match(raw)
        if not m:
            out.append({'kind': '?', 'offset': -1, 'body': raw, 'raw': raw})
            continue
        out.append({'kind': m.group(1), 'offset': int(m.group(2)),
                    'body': m.group(3) or '', 'raw': raw})
    return out


class ProbeFlow:
    def __init__(self, probe_path: Path):
        raw = probe_path.read_bytes()
        self.raw_bytes = raw
        self.probe_sha256 = sha256_hex(lf_bytes(raw))
        self.probe_raw_sha256 = sha256_hex(raw)
        self.probe_bytes = len(raw)
        d = json.loads(raw.decode('utf-8'))
        self.document = d
        assets = [a for a in d.get('assets', [])
                  if 'GA_MainGameState_BustBoth' in a.get('file', '')]
        if len(assets) != 1:
            raise SystemExit('expected exactly one GA_MainGameState_BustBoth '
                             'asset, matched %d' % len(assets))
        self.asset = assets[0]
        self.exports = self.asset.get('exports', [])
        self.ubergraph = None
        for e in self.exports:
            if e.get('kind') == 'function' and \
                    e.get('name', '').startswith('ExecuteUbergraph_'):
                self.ubergraph = e
        if self.ubergraph is None:
            raise SystemExit('no ExecuteUbergraph export')
        self.stmts = parse_statements(self.ubergraph.get('kismet') or [])
        self.by_offset = {s['offset']: s for s in self.stmts}
        self.function_exports = [
            e for e in self.exports
            if e.get('kind') == 'function' and e is not self.ubergraph]
        self.function_entries = self._function_entries()
        self.entry_names = {v: k for k, v in self.function_entries.items()}
        self.return_offset = self._find_return_sentinel()
        self.end_ability_offset = self._find_end_ability()

    def _function_entries(self) -> dict:
        """Stub export -> ExecuteUbergraph entry offset (EX_IntConst)."""
        entries = {}
        for e in self.function_exports:
            for raw in e.get('kismet') or []:
                if 'EX_LocalFinalFunction' not in raw:
                    continue
                if 'ExecuteUbergraph_' not in raw:
                    continue
                m = re.search(r'EX_IntConst\(Value=(\d+)\)', raw)
                if m:
                    entries[e['name']] = int(m.group(1))
                    break
        return entries

    def _find_return_sentinel(self) -> int:
        for s in self.stmts:
            if s['kind'] == 'Return' and 'EX_Nothing' in s['body']:
                return s['offset']
        raise SystemExit('no EX_Return sentinel')

    def _find_end_ability(self) -> int:
        found = []
        for s in self.stmts:
            if s['kind'] == 'VirtualFunction' and \
                    'VirtualFunctionName=K2_EndAbility' in s['body']:
                found.append(s['offset'])
        if len(found) != 1:
            raise SystemExit('expected one K2_EndAbility statement, got %r' % found)
        return found[0]

    def statement(self, offset: int) -> dict:
        if offset not in self.by_offset:
            raise SystemExit('no ubergraph statement @%d' % offset)
        return self.by_offset[offset]

    def jump_target(self, body: str):
        m = re.search(r'CodeOffset=(\d+)', body)
        return int(m.group(1)) if m else None

    def callback_flows(self) -> list[dict]:
        rows = []
        for name in CALLBACKS:
            full = next((k for k in self.function_entries
                         if k.startswith(name + '_')), None)
            if full is None:
                raise SystemExit('missing callback function %s' % name)
            entry = self.function_entries[full]
            body = []
            offset = entry
            jump = None
            # The callback body is tiny (2 statements: LetObj + Jump); walk it
            # in listing order starting at the entry offset.
            ordered = sorted(self.stmts, key=lambda s: s['offset'])
            start = next(i for i, s in enumerate(ordered) if s['offset'] == entry)
            for s in ordered[start:]:
                if s['offset'] != offset:
                    if body:
                        break
                    continue
                body.append(s)
                if s['kind'] == 'Jump':
                    jump = self.jump_target(s['body'])
                    break
                nxt = [o for o in ordered if o['offset'] > s['offset']]
                if not nxt:
                    break
                offset = nxt[0]['offset']
            target_stmt = self.statement(jump) if jump is not None else None
            rows.append({
                'callback': name,
                'function': full,
                'entry_offset': entry,
                'body_offsets': [s['offset'] for s in body],
                'body_kinds': [s['kind'] for s in body],
                'jump_target': jump,
                'jump_target_statement': target_stmt['raw'] if target_stmt else None,
                'reaches_k2_end_ability': jump == self.end_ability_offset,
                'reaches_return_sentinel': jump == self.return_offset,
            })
        return rows

    def activate_flow(self) -> dict:
        k2 = self.function_entries.get('K2_ActivateAbility')
        if k2 is None:
            raise SystemExit('no K2_ActivateAbility entry')
        first = self.statement(k2)
        first_jump = self.jump_target(first['body'])
        ordered = sorted(self.stmts, key=lambda s: s['offset'])
        path = []
        if first_jump is not None:
            # Function body statements live between the jump target and the
            # next entry/sentinel offset (> target). Order is the listing order.
            next_boundary = min([o for o in self.entry_names
                                 if o > first_jump] + [self.return_offset] +
                                [self.end_ability_offset
                                 if self.end_ability_offset > first_jump else 10 ** 9])
            for s in ordered:
                if first_jump <= s['offset'] < next_boundary:
                    path.append(s)
        return {
            'entry_offset': k2,
            'first_statement': first['raw'],
            'first_jump_target': first_jump,
            'path_offsets': [s['offset'] for s in path],
            'path': path,
        }

    def bindings(self) -> list[dict]:
        binds = []
        for s in self.stmts:
            if s['kind'] != 'BindDelegate':
                continue
            fn = re.search(r'FunctionName=(\w+)', s['body'])
            var = re.search(r'Delegate=EX_LocalVariable\(Variable=\{New:\{Path:\[([^\]]+)\]', s['body'])
            binds.append({
                'bind_offset': s['offset'],
                'function_name': fn.group(1) if fn else None,
                'delegate_var': var.group(1) if var else None,
                'object_term_self': 'ObjectTerm=EX_Self()' in s['body'],
            })
        adds = []
        for s in self.stmts:
            if s['kind'] != 'AddMulticastDelegate':
                continue
            prop = re.search(r'ContextExpression=EX_InstanceVariable\(Variable=\{New:\{Path:\[(\w+)\]', s['body'])
            to_var = re.search(r'DelegateToAdd=EX_LocalVariable\(Variable=\{New:\{Path:\[([^\]]+)\]', s['body'])
            obj_ok = 'CallFunc_RunScriptAsync_ReturnValue' in s['body']
            adds.append({
                'add_offset': s['offset'],
                'delegate_property': prop.group(1) if prop else None,
                'delegate_var': to_var.group(1) if to_var else None,
                'on_run_script_async_return': obj_ok,
            })
        rows = []
        for b in binds:
            add = next((a for a in adds if a['delegate_var'] == b['delegate_var']), None)
            rows.append({
                **b,
                'add_offset': add['add_offset'] if add else None,
                'delegate_property': add['delegate_property'] if add else None,
                'on_run_script_async_return': add['on_run_script_async_return'] if add else False,
                'callback_prefix': (b['function_name'] or '').split('_')[0],
            })
        return rows


def parse_activate(flow: ProbeFlow) -> dict:
    act = flow.activate_flow()
    path = act['path']
    by_offset = {s['offset']: s for s in path}
    out = {
        'entry_offset': act['entry_offset'],
        'first_jump_target': act['first_jump_target'],
        'path_offsets': act['path_offsets'],
        'empty_script_args': False,
        'empty_script_args_offset': None,
        'run_script_async_offset': None,
        'script_assets': [],
        'args_local_read': False,
        'is_valid_offset': None,
        'jump_if_not_offset': None,
        'jump_if_not_target': None,
        'is_valid_guarded': False,
        'activate_offset': None,
        'activate_on_run_script_async_return': False,
        'final_jump_offset': None,
        'final_jump_target': None,
        'bindings': flow.bindings(),
        'native_calls': {},
        'virtual_calls': [],
        'all_object_consts': [],
    }

    # All object constants anywhere in the ubergraph.
    consts = []
    for s in flow.stmts:
        for m in re.finditer(r"EX_ObjectConst\(Value=([^)]+)\)", s['raw']):
            consts.append({'offset': s['offset'], 'value': m.group(1)})
    out['all_object_consts'] = consts

    for s in path:
        off = s['offset']
        body = s['body']
        if s['kind'] == 'Let' and 'EX_StructConst' in body and \
                "Struct=Class'/Script/ChobiScript.CBS_ScriptArgs'" in body:
            empty_maps = len(re.findall(r'EX_MapConst\(Elements=\[\]', body))
            if empty_maps == 3 and 'Temp_struct_Variable' in body:
                out['empty_script_args'] = True
                out['empty_script_args_offset'] = off
        if s['kind'] == 'LetObj' and \
                "CBS_AsyncAction_RunScript:RunScriptAsync" in body:
            out['run_script_async_offset'] = off
            for m in re.finditer(r"EX_ObjectConst\(Value=([^)]+)\)", body):
                out['script_assets'].append(m.group(1))
            out['args_local_read'] = 'Temp_struct_Variable' in body
        if s['kind'] == 'LetBool' and 'KismetSystemLibrary:IsValid' in body:
            if 'CallFunc_RunScriptAsync_ReturnValue' in body:
                out['is_valid_offset'] = off
        if s['kind'] == 'JumpIfNot' and \
                'CallFunc_IsValid_ReturnValue' in body:
            out['jump_if_not_offset'] = off
            out['jump_if_not_target'] = flow.jump_target(body)
        if s['kind'] == 'Context' and 'EX_VirtualFunction' in body and \
                'VirtualFunctionName=Activate' in body:
            out['activate_offset'] = off
            out['activate_on_run_script_async_return'] = \
                'CallFunc_RunScriptAsync_ReturnValue' in body
        if s['kind'] == 'Jump':
            out['final_jump_offset'] = off
            out['final_jump_target'] = flow.jump_target(body)

    out['is_valid_guarded'] = (
        out['is_valid_offset'] is not None and
        out['jump_if_not_offset'] is not None and
        out['jump_if_not_target'] == flow.return_offset)

    natives: dict[str, list[int]] = {}
    for s in flow.stmts:
        for m in re.finditer(r"StackNode=(?:Class'[^']*:)?([A-Za-z_]\w*)'", s['raw']):
            natives.setdefault(m.group(1), []).append(s['offset'])
    out['native_calls'] = {k: sorted(set(v)) for k, v in sorted(natives.items())}

    vcalls = []
    for s in flow.stmts:
        m = re.search(r'VirtualFunctionName=([A-Za-z_]\w*)', s['raw'])
        if m:
            vcalls.append({'offset': s['offset'], 'virtual_function': m.group(1)})
    out['virtual_calls'] = vcalls
    return out


def parse_draw(events_path: Path) -> dict:
    d = json.loads(events_path.read_text(encoding='utf-8'))
    asset = None
    for a in d.get('assets', []):
        if str(a.get('asset_path', '')).endswith('/CS_Battle_Draw'):
            asset = a
            break
    if asset is None:
        raise SystemExit('CS_Battle_Draw not found in %s' % events_path)
    exports = asset.get('exports', [])
    by_index = {e['export_index']: e for e in exports}
    top = sorted([e for e in exports if e.get('top_level_order') is not None],
                 key=lambda e: e['top_level_order'])
    sub = [e for e in exports if e.get('top_level_order') is None]
    sub_by_name = {e.get('name'): e for e in sub}

    sequence = [{'order': e['top_level_order'], 'export_index': e['export_index'],
                 'name': e.get('name'), 'class': e.get('class_name'),
                 'properties': e.get('properties', [])}
                for e in top]

    def find_pos(class_name: str) -> int:
        for i, e in enumerate(top):
            if e.get('class_name') == class_name:
                return e['top_level_order']
        return -1

    def entry_for(class_name: str):
        for e in top:
            if e.get('class_name') == class_name:
                return e
        return None

    key_classes = {
        'AddCoinBattleWin': 'BP_ChobiCommand_AddCoinBattleWin_C',
        'HideCoinUI': 'BP_ChobiCommand_HideCoinUI_C',
        'RestartMainGame': 'BCS_ChobiCommand_RestartMainGame',
    }
    key_commands = {}
    for label, cls in key_classes.items():
        e = entry_for(cls)
        key_commands[label] = {
            'class': cls,
            'present': e is not None,
            'order': e['top_level_order'] if e else -1,
            'export_index': e['export_index'] if e else -1,
            'name': e.get('name') if e else None,
            'properties': e.get('properties', []) if e else None,
        }

    forbidden = []
    for e in top:
        cls = e.get('class_name') or ''
        if cls in FORBIDDEN_DRAW_CLASSES or 'GameOver' in cls or 'Ending' in cls:
            forbidden.append({'order': e['top_level_order'], 'class': cls,
                              'name': e.get('name')})

    # Switch branches: only SpawnEffect (firefly) commands.
    switch_node = entry_for('CBS_Command_Switch')
    switch_info = None
    if switch_node is not None:
        cases_prop = next((p for p in switch_node.get('properties', [])
                           if p.get('name') == 'Cases'), None)
        cases = []
        for ref in (cases_prop or {}).get('value', []):
            case = sub_by_name.get(ref.get('name'))
            conds = []
            cmds = []
            if case:
                for p in case.get('properties', []):
                    if p.get('name') == 'Conditions':
                        conds = [c.get('name') for c in p.get('value', [])]
                    elif p.get('name') == 'Commands':
                        cmds = [c.get('name') for c in p.get('value', [])]
            cond_props = {}
            for c in conds:
                ce = sub_by_name.get(c)
                if ce:
                    cond_props[c] = ce.get('properties', [])
            cmd_classes = []
            for c in cmds:
                ce = sub_by_name.get(c)
                cmd_classes.append({
                    'name': c,
                    'class': ce.get('class_name') if ce else None,
                })
            cases.append({
                'case': ref.get('name'),
                'conditions': conds,
                'condition_properties': cond_props,
                'commands': cmd_classes,
            })
        switch_info = {
            'node': switch_node.get('name'),
            'order': switch_node['top_level_order'],
            'cases': cases,
        }

    # Random branches: only Dialogue commands.
    random_node = entry_for('CBS_Command_Random')
    random_info = None
    if random_node is not None:
        cand_prop = next((p for p in random_node.get('properties', [])
                          if p.get('name') == 'Candidates'), None)
        weights = []
        for ref in (cand_prop or {}).get('value', []):
            w = sub_by_name.get(ref.get('name'))
            cmds = []
            if w:
                for p in w.get('properties', []):
                    if p.get('name') == 'Commands':
                        cmds = [{'name': c.get('name'),
                                 'class': (sub_by_name.get(c.get('name')) or {}).get('class_name')}
                                for c in p.get('value', [])]
            weights.append({'weight': ref.get('name'), 'commands': cmds})
        random_info = {
            'node': random_node.get('name'),
            'order': random_node['top_level_order'],
            'candidate_count': len(weights),
            'candidates': weights,
        }

    waits = []
    for e in top:
        if e.get('class_name') == 'CBS_Command_Wait':
            sec = next((p.get('value') for p in e.get('properties', [])
                        if p.get('name') == 'Seconds'), None)
            waits.append({'order': e['top_level_order'],
                          'name': e.get('name'), 'seconds': sec})

    return {
        'asset_path': asset.get('asset_path'),
        'root_export_index': asset.get('root_export_index'),
        'top_level_count': len(top),
        'sequence': sequence,
        'key_commands': key_commands,
        'forbidden_classes_present': forbidden,
        'switch': switch_info,
        'random': random_info,
        'waits': waits,
    }


def build_digest(probe_path: Path, events_path: Path) -> dict:
    flow = ProbeFlow(probe_path)
    activate = parse_activate(flow)
    callbacks = flow.callback_flows()
    draw = parse_draw(events_path)

    ub_raw = '\n'.join(s['raw'] for s in flow.stmts)
    forbidden_tokens = {
        'MarkFamWon': 'MarkFamWon' in ub_raw,
        'WB_Ending_Kari': 'WB_Ending_Kari' in ub_raw,
        'WB_GameOver': 'WB_GameOver' in ub_raw,
        'CS_Battle_GameOver': 'CS_Battle_GameOver' in ub_raw,
        'CS_Battle_Win': 'CS_Battle_Win' in ub_raw,
        'CS_EVENT_prefix': 'CS_EVENT_' in ub_raw,
        'TransitionToNextState': 'TransitionToNextState' in ub_raw,
        'Delay': 'KismetSystemLibrary:Delay' in ub_raw,
    }

    by_cb = {c['callback']: c for c in callbacks}
    key = draw['key_commands']
    non_cosmetic_branch = []
    if draw['switch']:
        for case in draw['switch']['cases']:
            for c in case['commands']:
                if not (c['class'] or '').endswith('SpawnEffect'):
                    non_cosmetic_branch.append({'branch': 'switch',
                                                'case': case['case'], **c})
    if draw['random']:
        for cand in draw['random']['candidates']:
            for c in cand['commands']:
                if c['class'] != 'BCS_ChobiCommand_Dialogue':
                    non_cosmetic_branch.append({'branch': 'random',
                                                'weight': cand['weight'], **c})

    invariants = []

    def check(cid: str, expected, actual) -> None:
        invariants.append({'id': cid, 'expected': expected, 'actual': actual,
                           'ok': expected == actual})

    check('probe.asset', '/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset',
          flow.asset.get('asset_path'))
    check('probe.loaded_failed', [1, 1, 0],
          [flow.document.get('requested_count'), flow.document.get('loaded_count'),
           flow.document.get('failed_count')])
    check('ubergraph.statement_count', 28, len(flow.stmts))
    check('ubergraph.return_sentinel', 609, flow.return_offset)
    check('ubergraph.k2_end_ability', 10, flow.end_ability_offset)
    check('entries.map', {
        'K2_ActivateAbility': 604,
        'OnAborted_01403D9A4A349D33227A68B66A3057ED': 532,
        'OnCompleted_01403D9A4A349D33227A68B66A3057ED': 556,
        'OnFailed_01403D9A4A349D33227A68B66A3057ED': 508,
        'OnStarted_01403D9A4A349D33227A68B66A3057ED': 580,
    }, dict(flow.function_entries))

    check('activate.entry', 604, activate['entry_offset'])
    check('activate.first_jump_target', 29, activate['first_jump_target'])
    check('activate.empty_script_args_offset', 29, activate['empty_script_args_offset'])
    check('activate.run_script_async_offset', 127, activate['run_script_async_offset'])
    check('activate.script_assets',
          ["CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'"],
          activate['script_assets'])
    check('activate.script_args_passed', True, activate['args_local_read'])
    check('activate.is_valid_offset', 168, activate['is_valid_offset'])
    check('activate.jump_if_not_offset', 197, activate['jump_if_not_offset'])
    check('activate.jump_if_not_target', 609, activate['jump_if_not_target'])
    check('activate.is_valid_guarded', True, activate['is_valid_guarded'])
    check('activate.activate_offset', 467, activate['activate_offset'])
    check('activate.activate_on_run_script_async_return', True,
          activate['activate_on_run_script_async_return'])
    check('activate.final_jump_offset', 503, activate['final_jump_offset'])
    check('activate.final_jump_target', 609, activate['final_jump_target'])
    check('activate.native_calls', {'IsValid': [168], 'RunScriptAsync': [127]},
          activate['native_calls'])
    check('activate.virtual_calls', [
        {'offset': 10, 'virtual_function': 'K2_EndAbility'},
        {'offset': 467, 'virtual_function': 'Activate'},
    ], activate['virtual_calls'])
    check('activate.all_object_consts', [
        {'offset': 127,
         'value': "CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'"}
    ], activate['all_object_consts'])
    check('activate.bindings', [
        {'bind_offset': 211, 'function_name': 'OnStarted_01403D9A4A349D33227A68B66A3057ED',
         'delegate_var': 'K2Node_CreateDelegate_OutputDelegate_3', 'object_term_self': True,
         'add_offset': 234, 'delegate_property': 'OnStarted',
         'on_run_script_async_return': True, 'callback_prefix': 'OnStarted'},
        {'bind_offset': 275, 'function_name': 'OnCompleted_01403D9A4A349D33227A68B66A3057ED',
         'delegate_var': 'K2Node_CreateDelegate_OutputDelegate_2', 'object_term_self': True,
         'add_offset': 298, 'delegate_property': 'OnCompleted',
         'on_run_script_async_return': True, 'callback_prefix': 'OnCompleted'},
        {'bind_offset': 339, 'function_name': 'OnAborted_01403D9A4A349D33227A68B66A3057ED',
         'delegate_var': 'K2Node_CreateDelegate_OutputDelegate_1', 'object_term_self': True,
         'add_offset': 362, 'delegate_property': 'OnAborted',
         'on_run_script_async_return': True, 'callback_prefix': 'OnAborted'},
        {'bind_offset': 403, 'function_name': 'OnFailed_01403D9A4A349D33227A68B66A3057ED',
         'delegate_var': 'K2Node_CreateDelegate_OutputDelegate', 'object_term_self': True,
         'add_offset': 426, 'delegate_property': 'OnFailed',
         'on_run_script_async_return': True, 'callback_prefix': 'OnFailed'},
    ], activate['bindings'])

    check('callback.on_started', {
        'entry': 580, 'body': [580, 599], 'jump_target': 609,
        'reaches_k2_end_ability': False, 'reaches_return_sentinel': True,
    }, {
        'entry': by_cb['OnStarted']['entry_offset'],
        'body': by_cb['OnStarted']['body_offsets'],
        'jump_target': by_cb['OnStarted']['jump_target'],
        'reaches_k2_end_ability': by_cb['OnStarted']['reaches_k2_end_ability'],
        'reaches_return_sentinel': by_cb['OnStarted']['reaches_return_sentinel'],
    })
    for cb, entry, body, target in (
        ('OnCompleted', 556, [556, 575], 10),
        ('OnAborted', 532, [532, 551], 10),
        ('OnFailed', 508, [508, 527], 10),
    ):
        c = by_cb[cb]
        check('callback.%s' % cb.lower(), {
            'entry': entry, 'body': body, 'jump_target': target,
            'reaches_k2_end_ability': True, 'reaches_return_sentinel': False,
        }, {
            'entry': c['entry_offset'],
            'body': c['body_offsets'],
            'jump_target': c['jump_target'],
            'reaches_k2_end_ability': c['reaches_k2_end_ability'],
            'reaches_return_sentinel': c['reaches_return_sentinel'],
        })

    check('ubergraph.forbidden_tokens', {k: False for k in forbidden_tokens},
          forbidden_tokens)
    check('ubergraph.functions_without_ubergraph_entry', [],
          sorted(set(e['name'] for e in flow.exports
                     if e.get('kind') == 'function' and
                     not e['name'].startswith('ExecuteUbergraph_') and
                     e['name'] not in flow.function_entries)))
    check('ubergraph.local_function_calls', [], [
        m.group(1) for s in flow.stmts
        for m in re.finditer(r'EX_LocalFinalFunction\([^)]*StackNode=Function\'[^\']*:(\w+)\'', s['raw'])
    ])

    check('draw.asset', '/Game/Bacchus/EventScript/Battle/CS_Battle_Draw',
          draw['asset_path'])
    check('draw.top_level_count', 48, draw['top_level_count'])
    check('draw.key_order', {'AddCoinBattleWin': 26, 'HideCoinUI': 30, 'RestartMainGame': 45},
          {k: v['order'] for k, v in key.items()})
    check('draw.key_present', {k: True for k in key}, {k: v['present'] for k, v in key.items()})
    check('draw.key_command_properties', {k: [] for k in key},
          {k: v['properties'] for k, v in key.items()})
    check('draw.addcoin_before_hide_before_restart', True,
          key['AddCoinBattleWin']['order'] < key['HideCoinUI']['order'] <
          key['RestartMainGame']['order'])
    check('draw.forbidden_classes_present', [], draw['forbidden_classes_present'])
    check('draw.branch_commands_non_cosmetic', [], non_cosmetic_branch)
    check('draw.switch_case_count', 2,
          len(draw['switch']['cases']) if draw['switch'] else 0)
    check('draw.switch_condition', 'BCS_ChobiCondition_FamTableLevel_0',
          draw['switch']['cases'][0]['conditions'][0]
          if draw['switch'] and draw['switch']['cases'] and
          draw['switch']['cases'][0]['conditions'] else None)
    check('draw.random_candidate_count', 5,
          draw['random']['candidate_count'] if draw['random'] else 0)

    return {
        'schema': SCHEMA,
        'probe_file': probe_path.name,
        'probe_sha256': flow.probe_sha256,
        'probe_sha256_raw': flow.probe_raw_sha256,
        'probe_bytes': flow.probe_bytes,
        'events_file': events_path.name,
        'asset': flow.asset.get('asset_path'),
        'ubergraph_statements': len(flow.stmts),
        'function_entries': dict(sorted(flow.function_entries.items(), key=lambda kv: kv[1])),
        'return_sentinel': flow.return_offset,
        'k2_end_ability_offset': flow.end_ability_offset,
        'k2_activate_ability': activate,
        'callbacks': callbacks,
        'forbidden_tokens': forbidden_tokens,
        'cs_battle_draw': draw,
        'invariants': invariants,
        'invariants_failed': [i['id'] for i in invariants if not i['ok']],
        'invariants_passed': sum(1 for i in invariants if i['ok']),
        'invariants_total': len(invariants),
    }


def render_md(digest: dict) -> str:
    ev = digest['events_file']
    L = []
    L.append('# GA_MainGameState_BustBoth (T27 / fix12 F1) original-Kismet flow digest (agent-46)')
    L.append('')
    L.append('- schema: `%s`' % digest['schema'])
    L.append('- original probe: `%s` (%d B, LF-normalized sha256 `%s`)' %
             (digest['probe_file'], digest['probe_bytes'], digest['probe_sha256']))
    L.append('- decoded event scripts: `%s`' % ev)
    L.append('- asset: `%s`' % digest['asset'])
    L.append('- ubergraph statements: %d; return sentinel @%d; K2_EndAbility @%d' %
             (digest['ubergraph_statements'], digest['return_sentinel'],
              digest['k2_end_ability_offset']))
    L.append('')
    L.append('## Function entries (stub -> ExecuteUbergraph offset)')
    L.append('')
    for name, off in digest['function_entries'].items():
        L.append('- `%s` -> @%d' % (name, off))
    L.append('')
    a = digest['k2_activate_ability']
    L.append('## K2_ActivateAbility @%d (jump -> @%s)' % (a['entry_offset'], a['first_jump_target']))
    L.append('')
    L.append('- path offsets: %s' % ', '.join('@%d' % o for o in a['path_offsets']))
    L.append('- empty CBS_ScriptArgs @%s (3 empty MapConst, Struct=CBS_ScriptArgs)' %
             a['empty_script_args_offset'])
    L.append('- RunScriptAsync(self, CS_Battle_Draw, Temp_struct_Variable) @%s' %
             a['run_script_async_offset'])
    L.append('- IsValid(RunScriptAsync return) @%s; JumpIfNot -> @%s; guarded=%s' %
             (a['is_valid_offset'], a['jump_if_not_target'], a['is_valid_guarded']))
    L.append('- bind/add delegate pairs:')
    for b in a['bindings']:
        L.append('  - bind @%d `%s` -> `%s` (%s), added @%s to `%s` on RunScriptAsync return' %
                 (b['bind_offset'], b['delegate_var'], b['function_name'],
                  'self' if b['object_term_self'] else '?', b['add_offset'],
                  b['delegate_property']))
    L.append('- Activate @%s on RunScriptAsync return; final Jump @%s -> @%s' %
             (a['activate_offset'], a['final_jump_offset'], a['final_jump_target']))
    L.append('- native calls: %s' % json.dumps(a['native_calls'], sort_keys=True))
    L.append('- virtual calls: %s' % json.dumps(a['virtual_calls']))
    L.append('- object constants: %s' % ', '.join(
        '%s @%d' % (c['value'], c['offset']) for c in a['all_object_consts']))
    L.append('')
    L.append('## Callback bodies')
    L.append('')
    L.append('| callback | entry | body offsets | jump | target statement | K2_EndAbility | return @609 |')
    L.append('|---|---|---|---|---|---|---|')
    for c in digest['callbacks']:
        tgt = 'K2_EndAbility' if c['reaches_k2_end_ability'] else (
            'EX_Return' if c['reaches_return_sentinel'] else (c['jump_target_statement'] or '?'))
        L.append('| %s | @%d | %s | @%s | %s | %s | %s |' % (
            c['callback'], c['entry_offset'],
            ', '.join('@%d' % o for o in c['body_offsets']),
            c['jump_target'], tgt.replace('|', '\\|'),
            'yes' if c['reaches_k2_end_ability'] else 'no',
            'yes' if c['reaches_return_sentinel'] else 'no'))
    L.append('')
    L.append('## Forbidden tokens in the state ubergraph')
    L.append('')
    for k, v in digest['forbidden_tokens'].items():
        L.append('- `%s`: %s' % (k, 'PRESENT' if v else 'absent'))
    L.append('')
    d = digest['cs_battle_draw']
    L.append('## CS_Battle_Draw decoded top-level command sequence (%d commands)' %
             d['top_level_count'])
    L.append('')
    L.append('| order | export | class | name |')
    L.append('|---:|---:|---|---|')
    for e in d['sequence']:
        mark = ''
        if e['class'] in ('BP_ChobiCommand_AddCoinBattleWin_C',
                          'BP_ChobiCommand_HideCoinUI_C',
                          'BCS_ChobiCommand_RestartMainGame'):
            mark = ' **KEY**'
        L.append('| %d | %d | %s%s | %s |' % (e['order'], e['export_index'],
                                               e['class'], mark, e['name']))
    L.append('')
    L.append('### Key result commands (unconditional top-level sequence)')
    L.append('')
    for k, v in d['key_commands'].items():
        L.append('- `%s`: order %d, export %d, `%s`, properties=%s' %
                 (k, v['order'], v['export_index'], v['class'],
                  json.dumps(v['properties'], ensure_ascii=False)))
    L.append('')
    if d['switch']:
        L.append('### Branch 1: %s @%d' % (d['switch']['node'], d['switch']['order']))
        for c in d['switch']['cases']:
            L.append('- `%s`: conditions=%s commands=%s' % (
                c['case'], c['conditions'] or ['(default)'],
                [x['class'] for x in c['commands']]))
    if d['random']:
        L.append('### Branch 2: %s @%d (%d dialogue weights)' % (
            d['random']['node'], d['random']['order'],
            d['random']['candidate_count']))
        for c in d['random']['candidates']:
            L.append('- `%s`: %s' % (c['weight'], [x['class'] for x in c['commands']]))
    L.append('')
    L.append('## Invariants (%d/%d pass)' % (digest['invariants_passed'],
                                             digest['invariants_total']))
    L.append('')
    L.append('| invariant | expected | actual | result |')
    L.append('|---|---|---|---|')
    for i in digest['invariants']:
        L.append('| `%s` | `%s` | `%s` | %s |' % (
            i['id'],
            json.dumps(i['expected'], ensure_ascii=False)[:160].replace('|', '\\|'),
            json.dumps(i['actual'], ensure_ascii=False)[:160].replace('|', '\\|'),
            'PASS' if i['ok'] else '**FAIL**'))
    L.append('')
    return '\n'.join(L) + '\n'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--probe', required=True, help='state_probe JSON for GA_MainGameState_BustBoth')
    ap.add_argument('--events', default=None,
                    help='event_scripts_decoded.json (default: repo analysis/gameplay/event_scripts_decoded.json)')
    ap.add_argument('--out', default=None, help='digest JSON output path')
    ap.add_argument('--md', default=None, help='digest Markdown output path')
    args = ap.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[2]
    events = Path(args.events) if args.events else \
        repo_root / 'analysis' / 'gameplay' / 'event_scripts_decoded.json'
    digest = build_digest(Path(args.probe), events)
    if args.out:
        Path(args.out).write_text(
            json.dumps(digest, indent=2, ensure_ascii=False) + '\n',
            encoding='utf-8', newline='\n')
    if args.md:
        Path(args.md).write_text(render_md(digest), encoding='utf-8', newline='\n')
    status = '%d/%d invariants pass' % (digest['invariants_passed'],
                                        digest['invariants_total'])
    if digest['invariants_failed']:
        print('FAIL: ' + status + ' failed=' + ','.join(digest['invariants_failed']))
        return 1
    print('ok: ' + status)
    return 0


if __name__ == '__main__':
    sys.exit(main())
