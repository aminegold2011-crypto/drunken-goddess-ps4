#!/usr/bin/env python3
"""Unittest suite for task p09 recovered EventScript VM artifacts.

Exercises:
  * the 481 committed vectors (opcode, VM core, serialization, behavioral, scripts),
  * the host reference VM model in tools/gameplay/eventscript_vm_reference.py,
  * all 48 behavioral vectors with exact expected-output assertions,
  * recomputation of serialization defaults/omissions from event_scripts_decoded.json,
  * 126-script validation and deterministic all_false/all_true dry runs,
  * deterministic output stability of the builder (--check) and independent verifier.

Run from the repository root:
  python -m unittest tests.gameplay.test_eventscript_vm_recovered -v
"""
from __future__ import annotations

import collections
import copy
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'gameplay'))

from eventscript_vm_reference import (  # noqa: E402
    EventScriptReferenceVM,
    Frame,
    RuntimeCommand,
    props_of,
)

RECOVERED_PATH = ROOT / 'analysis' / 'gameplay' / 'eventscript_vm_recovered.json'
DECODED_PATH = ROOT / 'analysis' / 'gameplay' / 'event_scripts_decoded.json'
SCHEMA_PATH = ROOT / 'analysis' / 'gameplay' / 'event_command_schema.json'
VECTORS_PATH = ROOT / 'tests' / 'vectors' / 'eventscript_vm_vectors.json'
BUILDER_PATH = ROOT / 'tools' / 'gameplay' / 'build_eventscript_vm_recovered.py'
VERIFIER_PATH = ROOT / 'tools' / 'gameplay' / 'verify_eventscript_vm_recovered.py'

with open(RECOVERED_PATH, encoding='utf-8') as f:
    RECOVERED = json.load(f)
with open(DECODED_PATH, encoding='utf-8') as f:
    DECODED = json.load(f)
with open(SCHEMA_PATH, encoding='utf-8') as f:
    SCHEMA_DOC = json.load(f)
with open(VECTORS_PATH, encoding='utf-8') as f:
    VECTORS = json.load(f)

ASSETS_BY_PATH = {a['asset_path']: a for a in DECODED['assets']}
RANDOM_FORMULA = (
    'roll=float32((rng&0x7fff)*float32(0x38000100=3.051851e-05)); '
    'clamp roll [0,1]; '
    'pick first cumulative > roll*total else last positive'
)
CMD_NAMES = {
    'Comment': 'CBS_Command_Comment',
    'Label': 'CBS_Command_Label',
    'Log': 'CBS_Command_Log',
    'Wait': 'CBS_Command_Wait',
}


# ---------------------------------------------------------------- utilities
def prop(name, value):
    return {'name': name, 'value': value}


def ref(idx):
    return {'package_index': idx + 1, 'name': 'Export_%d' % idx}


def synthetic_export(idx, class_name, props=None):
    return {
        'export_index': idx,
        'name': '%s_%d' % (class_name, idx),
        'class_name': class_name,
        'outer_export_index': 0,
        'top_level_order': None,
        'is_root': False,
        'properties': [prop(k, v) for k, v in (props or {}).items()],
    }


def synthetic_asset(path, exports, root_cmds, execution_order=None):
    exports = [copy.deepcopy(e) for e in exports]
    root_idx = max([e['export_index'] for e in exports] or [-1]) + 1
    root = synthetic_export(root_idx, 'CBS_ScriptAsset', {
        'Commands': [ref(i) for i in root_cmds],
    })
    root['outer_export_index'] = None
    root['is_root'] = True
    exports.append(root)
    order = list(execution_order) if execution_order is not None else list(root_cmds)
    return {
        'asset_path': path,
        'root_export_index': root_idx,
        'execution_order_export_indices': order,
        'exports': exports,
    }


def make_vm(assets, **kwargs):
    decoded = {'schema': DECODED.get('schema'), 'assets': list(assets)}
    return EventScriptReferenceVM(RECOVERED, decoded, **kwargs)


def prepare(vm, asset_path):
    """Initialise a VM directly into the running state without executing."""
    vm.generation += 1
    vm.run_depth += 1
    vm.run_stack = [asset_path]
    vm.state = vm.STATE_ACTIVE
    vm.frames = [Frame(asset_path, vm._asset_root(asset_path), 0, 'root')]
    vm.callbacks = []
    vm.current_cmd = None
    vm.jump_target = None
    vm.status = 'running'


def make_cmd(vm, asset_path, export_index):
    export = vm._export(asset_path, export_index)
    return RuntimeCommand(asset_path, export_index, export['class_name'], props_of(export))


def class_for(name):
    return CMD_NAMES.get(name, name)


def canonical_json(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode('utf-8')


def object_refs(value, out):
    if isinstance(value, dict):
        if 'package_index' in value and 'name' in value:
            out.append(value)
        else:
            for child in value.values():
                object_refs(child, out)
    elif isinstance(value, list):
        for child in value:
            object_refs(child, out)


def recompute_object_refs():
    total = 0
    resolved = 0
    dangling = 0
    unreferenced = 0
    multi = 0
    outer_errors = 0
    order_errors = 0
    for asset in DECODED['assets']:
        ids = {e['export_index'] for e in asset['exports']}
        root_idx = asset['root_export_index']
        per_target = collections.Counter()
        for export in asset['exports']:
            refs = []
            object_refs(export, refs)
            total += len(refs)
            for r in refs:
                target = r['package_index'] - 1
                if target in ids:
                    resolved += 1
                else:
                    dangling += 1
                per_target[target] += 1
        for export in asset['exports']:
            if export['export_index'] == root_idx:
                continue
            if per_target[export['export_index']] == 0:
                unreferenced += 1
            elif per_target[export['export_index']] > 1:
                multi += 1
        by_idx = {e['export_index']: e for e in asset['exports']}
        for export in asset['exports']:
            if export['export_index'] == root_idx:
                continue
            cur = export
            seen = set()
            reaches = False
            while cur['export_index'] not in seen:
                seen.add(cur['export_index'])
                outer = cur.get('outer_export_index')
                if outer == root_idx:
                    reaches = True
                    break
                if outer is None or outer not in by_idx:
                    break
                cur = by_idx[outer]
            if not reaches:
                outer_errors += 1
        root_cmds = [r['package_index'] - 1 for r in props_of(by_idx[root_idx]).get('Commands', [])]
        if root_cmds != asset.get('execution_order_export_indices'):
            order_errors += 1
    return {
        'total': total, 'resolved': resolved, 'dangling': dangling,
        'unreferenced': unreferenced, 'multi': multi,
        'outer_errors': outer_errors, 'order_errors': order_errors,
    }


def run_script_target(export):
    props = props_of(export)
    sv = props.get('Script')
    path = None
    if isinstance(sv, dict) and isinstance(sv.get('instanced_struct'), dict):
        path = (sv['instanced_struct'].get('properties') or {}).get('Path')
    if not isinstance(path, str):
        return None, None
    return path, path.split('.', 1)[0]


# ------------------------------------------------- synthetic fixture builders
def build_switch_asset(path, cases):
    exports = [synthetic_export(0, 'CBS_Command_Switch', {})]
    case_refs = []
    for case in cases:
        case_idx = len(exports)
        case_export = synthetic_export(case_idx, 'CBS_Command_Case', {})
        exports.append(case_export)
        case_refs.append(case_idx)
        cond_refs = []
        for val in case.get('conditions', []):
            ci = len(exports)
            exports.append(synthetic_export(ci, 'CBS_Condition_Bool', {'Value': bool(val)}))
            cond_refs.append(ci)
        cmd_refs = []
        for name in case.get('commands', []):
            mi = len(exports)
            cls = class_for(name)
            props = {'Seconds': 0.0} if cls == 'CBS_Command_Wait' else {}
            exports.append(synthetic_export(mi, cls, props))
            cmd_refs.append(mi)
        case_export['properties'] = [
            prop('Conditions', [ref(i) for i in cond_refs]),
            prop('Commands', [ref(i) for i in cmd_refs]),
        ]
    exports[0]['properties'] = [prop('Cases', [ref(i) for i in case_refs])]
    return synthetic_asset(path, exports, [0])


def build_if_asset(path, cond_values, then_cmds, else_cmds):
    exports = [synthetic_export(0, 'CBS_Command_If', {})]
    cond_refs = []
    for val in cond_values:
        ci = len(exports)
        exports.append(synthetic_export(ci, 'CBS_Condition_Bool', {'Value': bool(val)}))
        cond_refs.append(ci)

    def add_commands(names):
        refs_out = []
        for name in names:
            mi = len(exports)
            cls = class_for(name)
            props = {'Seconds': 0.0} if cls == 'CBS_Command_Wait' else {}
            exports.append(synthetic_export(mi, cls, props))
            refs_out.append(mi)
        return refs_out

    then_refs = add_commands(then_cmds)
    else_refs = add_commands(else_cmds)
    exports[0]['properties'] = [
        prop('Conditions', [ref(i) for i in cond_refs]),
        prop('ThenCommands', [ref(i) for i in then_refs]),
        prop('ElseCommands', [ref(i) for i in else_refs]),
    ]
    return synthetic_asset(path, exports, [0]), then_refs, else_refs


# ----------------------------------------------------- core behavior vectors
def _scenario_slot84_false(v):
    asset = synthetic_asset('SYN/core/slot84_false', [
        synthetic_export(0, 'CBS_Command_Comment'),
        synthetic_export(1, 'CBS_Command_Label'),
    ], [0, 1])
    vm = make_vm([asset])
    prepare(vm, asset['asset_path'])
    vm.pump()
    post_exec_called = (
        vm.last_cmd is not None and vm.last_cmd.finished == 1
        and vm.current_cmd is None and vm.state == vm.STATE_ACTIVE
        and vm.last_cmd.class_name == 'CBS_Command_Comment'
        and vm.frames[0].cursor == 1
    )
    cursor_after = vm.frames[0].cursor
    vm.loop()
    next_ok = (
        vm.status == 'stopped' and len(vm.dispatched_commands) == 2
        and vm.dispatched_commands[1] == 'CBS_Command_Label'
    )
    return {
        'post_exec_called': post_exec_called,
        'cursor_after': cursor_after,
        'next_dispatch': 'next command in frame' if next_ok else 'unexpected',
    }


def _scenario_slot84_true(v):
    asset = synthetic_asset('SYN/core/slot84_true', [
        synthetic_export(0, 'CBS_Command_Wait', {'Seconds': 0.0}),
        synthetic_export(1, 'CBS_Command_Comment'),
    ], [0, 1])
    vm = make_vm([asset])
    prepare(vm, asset['asset_path'])
    vm.pump()
    state_temporary = vm.state
    cb = vm.callbacks[0] if vm.callbacks else None
    callback_queued = bool(
        cb and cb['cmd'] is vm.last_cmd
        and cb['generation'] == vm.generation and cb['sequence'] == vm.sequence
    )
    async_core = next(x for x in RECOVERED['execution_model']['vm_core'] if x['id'] == 'async_cb')
    resumes = bool(cb and async_core['va'] == '0x144486980' and async_core['size'] == 107)
    if cb:
        cmd = cb['cmd']
        vm.callbacks.pop()
        cmd.finished = 1
        vm.state = vm.STATE_ACTIVE
        post = vm.post_exec(cmd)
        vm.pump()
        resumes = resumes and bool(post) and vm.dispatched_commands[-1] == 'CBS_Command_Comment'
    return {
        'state_temporary': state_temporary,
        'callback_queued': callback_queued,
        'resumes_via_async_cb_0x144486980': resumes,
    }


def _scenario_nested_frame(v):
    asset, then_refs, _ = build_if_asset('SYN/core/nested_frame', [], ['Comment'], [])
    vm = make_vm([asset])
    prepare(vm, asset['asset_path'])
    vm.pump()
    return {
        'state': vm.state,
        'frame_pushed': bool(vm.nested_frame_pushed and len(vm.frames) == 2
                             and vm.frames[-1].commands == then_refs),
    }


def _scenario_wait_helper(v):
    seconds = float(v['input']['Seconds'])
    asset = synthetic_asset('SYN/core/wait_helper', [
        synthetic_export(0, 'CBS_Command_Wait', {'Seconds': seconds}),
        synthetic_export(1, 'CBS_Command_Comment'),
    ], [0, 1])
    path = asset['asset_path']
    # Direct Execute call confirms the wait-helper return value and wait flag.
    vm_direct = make_vm([asset])
    prepare(vm_direct, path)
    direct_cmd = make_cmd(vm_direct, path, 0)
    execute_return = bool(vm_direct.execute_command(direct_cmd))
    direct_wait_flag = direct_cmd.wait_flag
    # Pump path exposes the async callback; resume manually then run to completion.
    vm = make_vm([asset])
    prepare(vm, path)
    vm.pump()
    cmd = vm.last_cmd
    cb = vm.callbacks.pop()
    assert cb['cmd'] is cmd
    cmd.finished = 1
    vm.state = vm.STATE_ACTIVE
    post = vm.post_exec(cmd)
    vm.loop()
    async_ok = (
        bool(post) and vm.status == 'stopped'
        and vm.dispatched_commands == ['CBS_Command_Wait', 'CBS_Command_Comment']
    )
    return {
        'execute_return': execute_return,
        'cmd_wait_flag': direct_wait_flag,
        'wait_delay_seconds': direct_cmd.wait_delay_seconds,
        'wait_aborted': direct_cmd.wait_aborted,
        'wait_callback_registered': direct_cmd.wait_callback_registered,
        'wait_timer_allocated': direct_cmd.wait_timer_allocated,
        'async_resume': 'post_exec then next command' if async_ok else 'unexpected',
    }


def _scenario_jump(v):
    inp = v['input']
    asset = synthetic_asset('SYN/core/jump', [
        synthetic_export(0, 'CBS_Command_Jump', {
            'Label': inp['Label'], 'TargetPath': inp['TargetPath'],
            'bBackward': inp['bBackward'],
        }),
        synthetic_export(1, 'CBS_Command_Comment'),
        synthetic_export(2, 'CBS_Command_Label'),
    ], [1, 2, 0], execution_order=[1, 2, 0])
    path = asset['asset_path']
    vm = make_vm([asset])
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    vm.sequence += 1
    cmd.generation = vm.generation
    cmd.sequence = vm.sequence
    vm.current_cmd = cmd
    vm.last_cmd = cmd
    ret = vm.execute_command(cmd)
    target_set = vm.jump_target is cmd
    consumed = vm.post_exec(cmd)
    order = asset['execution_order_export_indices']
    frame = vm.frames[0] if vm.frames else None
    cursor_ok = bool(
        frame is not None and frame.kind == 'jump_target'
        and frame.commands and 0 <= frame.cursor < len(frame.commands)
        and frame.commands[frame.cursor] == order[1]
    )
    return {
        'execute_return': bool(ret),
        'ctx_jump_target_set': bool(target_set),
        'post_exec_consumes_jump': bool(consumed and vm.jump_target is None),
        'new_root_cursor': 'export at execution_order[1]' if cursor_ok else 'unexpected',
    }


def _scenario_leaf(v):
    class_name = v['input']['class']
    rec = RECOVERED['commands'][class_name]
    asset = synthetic_asset('SYN/core/leaf', [synthetic_export(0, class_name)], [0])
    vm = make_vm([asset])
    prepare(vm, asset['asset_path'])
    cmd = make_cmd(vm, asset['asset_path'], 0)
    ret = vm.execute_command(cmd)
    handler = rec['handler']
    sem = rec['semantics']
    bytes_ok = (
        handler['execute_va'] == '0x144480680'
        and handler['execute_size'] == 3
        and 'xor al,al; ret' in sem['summary']
        and (sem.get('return_contract') or {}).get('class') == 'returns_false'
    )
    # Label and Log are documented as sharing this exact leaf handler.
    for shared_name in ('CBS_Command_Comment', 'CBS_Command_Label', 'CBS_Command_Log'):
        shared = RECOVERED['commands'][shared_name]['handler']
        assert shared['execute_va'] == '0x144480680' and shared['execute_size'] == 3
    return {
        'execute_return': bool(ret),
        'bytes': '33 c0 c3' if bytes_ok else 'mismatch',
    }


def _scenario_post_exec_guard(v):
    asset = synthetic_asset('SYN/core/post_exec_guard', [
        synthetic_export(0, 'CBS_Command_Comment'),
        synthetic_export(1, 'CBS_Command_Label'),
    ], [0, 1])
    path = asset['asset_path']
    vm = make_vm([asset])
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    vm.sequence += 1
    cmd.sequence = vm.sequence
    # input generation_match=false, sequence_match=true
    cmd.generation = vm.generation if v['input']['generation_match'] else vm.generation + 1
    vm.current_cmd = cmd
    vm.state = vm.STATE_ACTIVE
    result = vm.post_exec(cmd)
    unchanged = vm.current_cmd is cmd and cmd.finished == 0
    # Sequence mismatch must also be rejected.
    cmd2 = make_cmd(vm, path, 0)
    cmd2.generation = vm.generation
    cmd2.sequence = vm.sequence + 1
    vm.current_cmd = cmd2
    seq_result = vm.post_exec(cmd2)
    # A non-current command must be rejected even with matching generation/sequence.
    cmd3 = make_cmd(vm, path, 0)
    cmd3.generation = vm.generation
    cmd3.sequence = vm.sequence
    vm.current_cmd = cmd2
    other_result = vm.post_exec(cmd3)
    unchanged = unchanged and not seq_result and not other_result and cmd3.finished == 0
    return {
        'post_exec_result': bool(result),
        'current_cmd_unchanged': bool(unchanged),
    }


def _scenario_async_cb_guard(v):
    asset = synthetic_asset('SYN/core/async_cb_guard', [
        synthetic_export(0, 'CBS_Command_Wait', {'Seconds': 0.0}),
        synthetic_export(1, 'CBS_Command_Comment'),
    ], [0, 1])
    vm = make_vm([asset])
    prepare(vm, asset['asset_path'])
    vm.pump()
    assert vm.state == vm.STATE_WAITING and len(vm.callbacks) == 1
    cmd = vm.last_cmd
    cmd.finished = int(v['input']['finished'])
    vm.loop()
    resumed = len(vm.dispatched_commands) > 1
    state_preserved = 'waiting(2)' if vm.state == vm.STATE_WAITING else 'state_%d' % vm.state
    return {'resumes': bool(resumed), 'state_preserved': state_preserved}


def _scenario_abort(v):
    asset = synthetic_asset('SYN/core/abort', [synthetic_export(0, 'CBS_Command_Comment')], [0])
    path = asset['asset_path']
    vm = make_vm([asset])
    prepare(vm, path)
    vm.frames.append(Frame(path, [0], 0, 'nested'))
    vm.callbacks.append({'cmd': object(), 'generation': vm.generation, 'sequence': 0})
    vm.jump_target = object()
    gen_before = vm.generation
    ret = vm.abort()
    return {
        'generation_delta': vm.generation - gen_before,
        'frames_after': len(vm.frames),
        'callbacks_after': len(vm.callbacks),
        'jump_target_after': vm.jump_target,
        'state_after': vm.state,
        'drops_pending_callbacks': bool(ret and not vm.callbacks),
    }


def _scenario_stop_run(v):
    asset = synthetic_asset('SYN/core/stop_run', [synthetic_export(0, 'CBS_Command_Comment')], [0])
    vm = make_vm([asset])
    prepare(vm, asset['asset_path'])
    vm.callbacks.append({'cmd': object(), 'generation': vm.generation, 'sequence': 0})
    vm.stop_run()
    first = (vm.state, len(vm.frames), len(vm.callbacks))
    vm.stop_run()
    second = (vm.state, len(vm.frames), len(vm.callbacks))
    assert first == second
    return {'state_after': vm.state, 'frames_after': len(vm.frames),
            'callbacks_after': len(vm.callbacks)}


CORE_SCENARIOS = {
    'vm.slot84_false_runs_post_exec': _scenario_slot84_false,
    'vm.slot84_true_yields_waiting': _scenario_slot84_true,
    'vm.nested_frame_keeps_active': _scenario_nested_frame,
    'vm.wait_helper_sets_wait_flag': _scenario_wait_helper,
    'vm.jump_registers_ctx_target': _scenario_jump,
    'vm.leaf_returns_false': _scenario_leaf,
    'vm.post_exec_guard': _scenario_post_exec_guard,
    'vm.async_cb_guard': _scenario_async_cb_guard,
    'vm.abort_entry': _scenario_abort,
    'vm.stop_run_idempotent': _scenario_stop_run,
}


# ------------------------------------------------ condition behavior vectors
def _single_condition_asset(path, class_name, props):
    return synthetic_asset(path, [synthetic_export(0, class_name, props)], [0])


def _scenario_cond_wrap(v):
    raw = v['input']['raw']
    asset = _single_condition_asset('SYN/cond/wrap', 'CBS_Condition_Bool', {
        'Value': raw, 'bNegate': v['input']['bNegate'],
    })
    vm = make_vm([asset])
    wrapped, _ = vm.eval_condition_export(asset['asset_path'], 0)
    # Also verify raw value without negation, and parity against XOR.
    asset_raw = _single_condition_asset('SYN/cond/wrap_raw', 'CBS_Condition_Bool', {
        'Value': raw, 'bNegate': False,
    })
    vm2 = make_vm([asset_raw])
    raw_val, _ = vm2.eval_condition_export(asset_raw['asset_path'], 0)
    assert wrapped == (raw_val ^ bool(v['input']['bNegate']))
    return {'wrapped': bool(wrapped)}


def _scenario_cond_array_empty(v):
    asset = _single_condition_asset('SYN/cond/arr_empty', 'CBS_Condition_Bool', {'Value': True})
    vm = make_vm([asset])
    assert v['input']['refs'] == []
    result = vm.cond_array(asset['asset_path'], [])
    return {'result': bool(result)}


def _scenario_cond_array_and(v):
    vals = v['input']['values']
    exports = []
    refs_list = []
    for i, val in enumerate(vals):
        exports.append(synthetic_export(i, 'CBS_Condition_Bool', {'Value': bool(val)}))
        refs_list.append(i)
    asset = synthetic_asset('SYN/cond/arr_and', exports, [0])
    vm = make_vm([asset])
    result = vm.cond_array(asset['asset_path'], refs_list)
    return {'result': bool(result), 'evaluated_count': len(vm.dispatched_conditions)}


def _scenario_compare_ops(v):
    vm = make_vm([])
    actual = [vm.compare_op(p['op'], p['a'], p['b']) == p['expected']
              for p in v['input']['pairs']]
    return {'all_match': all(actual)}


def _scenario_argbool(v):
    inp = v['input']
    asset = _single_condition_asset('SYN/cond/argbool', 'CBS_Condition_ArgBool', {'Key': inp['Key']})
    vm = make_vm([asset], args=inp['args'])
    result, _ = vm.eval_condition_export(asset['asset_path'], 0)
    return {'result': bool(result)}


def _scenario_argint(v):
    inp = v['input']
    asset = _single_condition_asset('SYN/cond/argint', 'CBS_Condition_ArgInt', {
        'Key': inp['Key'], 'Op': inp['Op'], 'Value': inp['Value'],
    })
    vm = make_vm([asset], args=inp['args'])
    result, _ = vm.eval_condition_export(asset['asset_path'], 0)
    return {'result': bool(result)}


def _scenario_resultindex(v):
    inp = v['input']
    asset = _single_condition_asset('SYN/cond/resultindex', 'CBS_Condition_ResultIndex', {
        'Op': inp['Op'], 'Value': inp['Value'],
    })
    vm = make_vm([asset], result_index=inp['result_index'])
    result, _ = vm.eval_condition_export(asset['asset_path'], 0)
    # Omitted properties exercise the ctor defaults Op=Equal(0), Value=1.
    asset_default = _single_condition_asset('SYN/cond/resultindex_default',
                                            'CBS_Condition_ResultIndex', {})
    vm_default = make_vm([asset_default], result_index=1)
    default_val, _ = vm_default.eval_condition_export(asset_default['asset_path'], 0)
    assert default_val is True
    return {'result': bool(result)}


def _scenario_resulttag(v):
    inp = v['input']
    asset = _single_condition_asset('SYN/cond/resulttag', 'CBS_Condition_ResultTag', {
        'Tag': inp['Tag'],
    })
    vm = make_vm([asset], result_tag=inp['result_tag'])
    result, _ = vm.eval_condition_export(asset['asset_path'], 0)
    return {'result': bool(result)}


def _scenario_argtag(v):
    inp = v['input']
    asset = _single_condition_asset('SYN/cond/argtag', 'CBS_Condition_ArgTag', {
        'Key': inp['Key'], 'Tag': inp['Tag'],
    })
    vm = make_vm([asset], args=inp['args'])
    result, _ = vm.eval_condition_export(asset['asset_path'], 0)
    return {'result': bool(result)}


def _scenario_random_condition(v):
    common_prob = v['input'].get('Probability', 0.5)
    all_match = True
    for case in v['input']['rng_cases']:
        prob = case.get('Probability', common_prob)
        rng_value = int(case['rng'])
        vm = make_vm([], rand_source=lambda r=rng_value: r)
        got = vm.eval_condition_raw('CBS_Condition_Random', {'Probability': prob})
        all_match = all_match and (bool(got) == bool(case['expected']))
    return {'all_match': all_match}


def _scenario_switch_case_match(v):
    inp = v['input']
    if inp.get('abort_during_eval'):
        def resolver(cls, export, vm):
            vm.generation += 1
            return True
        exports = [
            synthetic_export(0, 'CBS_Command_Case', {}),
            synthetic_export(1, 'CBS_Condition_Bool', {'Value': True}),
            synthetic_export(2, 'CBS_Condition_Bool', {'Value': True}),
        ]
        exports[0]['properties'] = [prop('Conditions', [ref(1), ref(2)])]
        asset = synthetic_asset('SYN/cond/switch_abort', exports, [0])
        vm = make_vm([asset], condition_resolver=resolver)
        ret, matched = vm.switch_case_match(asset['asset_path'], 0)
        return {'ret': int(ret), 'matched': bool(matched)}
    values = inp['condition_values']
    exports = [synthetic_export(0, 'CBS_Command_Case', {})]
    cond_refs = []
    for val in values:
        ci = len(exports)
        exports.append(synthetic_export(ci, 'CBS_Condition_Bool', {'Value': bool(val)}))
        cond_refs.append(ci)
    exports[0]['properties'] = [prop('Conditions', [ref(i) for i in cond_refs])]
    asset = synthetic_asset('SYN/cond/switch_case_match', exports, [0])
    vm = make_vm([asset])
    ret, matched = vm.switch_case_match(asset['asset_path'], 0)
    return {'ret': int(ret), 'matched': bool(matched)}


CONDITION_SCENARIOS = {
    'cond.negate_wrapper_xor': _scenario_cond_wrap,
    'cond.negate_wrapper_xor_true': _scenario_cond_wrap,
    'cond.array_empty_false': _scenario_cond_array_empty,
    'cond.array_and_short_circuit': _scenario_cond_array_and,
    'cond.compare_ops': _scenario_compare_ops,
    'cond.cbs_argbool_missing_false': _scenario_argbool,
    'cond.cbs_argbool_true': _scenario_argbool,
    'cond.cbs_argint_equal': _scenario_argint,
    'cond.cbs_resultindex_default_eq_1': _scenario_resultindex,
    'cond.cbs_resulttag_equal': _scenario_resulttag,
    'cond.cbs_argtag_absent_inverted': _scenario_argtag,
    'cond.cbs_random_threshold': _scenario_random_condition,
    'cond.switch_match_true': _scenario_switch_case_match,
    'cond.switch_match_false': _scenario_switch_case_match,
    'cond.switch_match_aborted': _scenario_switch_case_match,
}


# ------------------------------------------------- control-flow vectors
def _direct_if(v, cond_values):
    path = 'SYN/cf/if'
    asset, then_refs, else_refs = build_if_asset(
        path, cond_values, v['input'].get('ThenCommands', []), v['input'].get('ElseCommands', []))
    vm = make_vm([asset])
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    ret = vm.execute_command(cmd)
    top = vm.frames[-1] if vm.frames else None
    branch = 'unexpected'
    if top is not None and top.kind == 'if_then' and top.commands == then_refs:
        branch = 'ThenCommands'
    elif top is not None and top.kind == 'if_else' and top.commands == else_refs:
        branch = 'ElseCommands'
    return bool(ret), branch, bool(vm.nested_frame_pushed and len(vm.frames) == 2)


def _scenario_if_empty(v):
    assert v['input']['Conditions'] == []
    ret, branch, pushed = _direct_if(v, [])
    # Full run must execute the ThenCommands branch.
    path = 'SYN/cf/if_empty_full'
    asset, _, _ = build_if_asset(path, [], v['input']['ThenCommands'], v['input']['ElseCommands'])
    vm = make_vm([asset])
    status = vm.start(path)
    assert status == 'stopped' and vm.dispatched_commands == ['CBS_Command_If', 'CBS_Command_Comment']
    return {'branch': branch, 'returns': bool(ret), 'frame_pushed': pushed}


def _scenario_if_false(v):
    inp = v['input']
    ret, branch, pushed = _direct_if(v, [inp['condition_value']])
    path = 'SYN/cf/if_false_full'
    asset, _, _ = build_if_asset(path, [inp['condition_value']],
                                 inp['ThenCommands'], inp['ElseCommands'])
    vm = make_vm([asset])
    status = vm.start(path)
    assert status == 'stopped' and vm.dispatched_commands == ['CBS_Command_If', 'CBS_Command_Label']
    return {'branch': branch, 'returns': bool(ret), 'frame_pushed': pushed}


def _scenario_if_abort(v):
    assert v['input'].get('generation_changes_during_eval') is True
    path = 'SYN/cf/if_abort'

    def resolver(cls, export, vm):
        vm.generation += 1
        return True

    asset, _, _ = build_if_asset(path, [True], ['Comment'], [])
    vm = make_vm([asset], condition_resolver=resolver)
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    ret = vm.execute_command(cmd)
    pushed = bool(vm.nested_frame_pushed or len(vm.frames) > 1)
    return {'returns': int(bool(ret)), 'frame_pushed': pushed}


def _switch_direct_and_run(path, cases):
    asset = build_switch_asset(path, cases)
    vm = make_vm([asset])
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    ret = vm.execute_command(cmd)
    case_refs = vm._command_refs(path, vm._export(path, 0), 'Cases')
    ordinal = case_refs.index(cmd.selected_case[0]) if cmd.selected_case else None
    vm_full = make_vm([asset])
    status = vm_full.start(path)
    assert status == 'stopped'
    dispatched = vm_full.dispatched_commands
    assert dispatched[:2] == ['CBS_Command_Switch', 'CBS_Command_Case']
    executed = [c.replace('CBS_Command_', '') for c in dispatched[2:]]
    return {
        'asset': asset, 'vm': vm, 'case_refs': case_refs, 'cmd': cmd,
        'ret': bool(ret), 'ordinal': ordinal, 'dispatched': dispatched,
        'executed': executed,
    }


def _scenario_switch_first_match(v):
    result = _switch_direct_and_run('SYN/cf/switch_first', v['input']['cases'])
    return {
        'selected_case_ordinal': result['ordinal'],
        'executed_commands': result['executed'],
        'returns': int(result['ret']),
        'default_after_match_skipped': 'CBS_Command_Log' not in result['dispatched'],
    }


def _scenario_switch_default(v):
    result = _switch_direct_and_run('SYN/cf/switch_default', v['input']['cases'])
    return {
        'selected_case_ordinal': result['ordinal'],
        'executed_commands': result['executed'],
    }


def _scenario_switch_no_match(v):
    asset = build_switch_asset('SYN/cf/switch_no_match', v['input']['cases'])
    path = asset['asset_path']
    vm = make_vm([asset])
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    ret = vm.execute_command(cmd)
    pushed = bool(vm.nested_frame_pushed or len(vm.frames) > 1)
    vm_full = make_vm([asset])
    status = vm_full.start(path)
    assert status == 'stopped' and vm_full.dispatched_commands == ['CBS_Command_Switch']
    return {'returns': int(bool(ret)), 'frame_pushed': pushed}


def _scenario_case_weight(v):
    inp = v['input']
    path = 'SYN/cf/weight'
    exports = [synthetic_export(0, 'CBS_Command_Weight', {})]
    cmd_refs = []
    for name in inp['Commands']:
        mi = len(exports)
        exports.append(synthetic_export(mi, class_for(name), {}))
        cmd_refs.append(mi)
    exports[0]['properties'] = [
        prop('Weight', inp['Weight']),
        prop('Commands', [ref(i) for i in cmd_refs]),
    ]
    asset = synthetic_asset(path, exports, [0])
    vm = make_vm([asset])
    prepare(vm, path)
    wcmd = make_cmd(vm, path, 0)
    wret = vm.execute_command(wcmd)
    wpushed = bool(vm.nested_frame_pushed and vm.frames[-1].commands == cmd_refs)
    # Changing the Weight property must not change Execute behaviour.
    alt = copy.deepcopy(asset)
    alt_exp = next(e for e in alt['exports'] if e['export_index'] == 0)
    for p in alt_exp['properties']:
        if p['name'] == 'Weight':
            p['value'] = 999.0
    vm_alt = make_vm([alt])
    prepare(vm_alt, path)
    acmd = make_cmd(vm_alt, path, 0)
    aret = vm_alt.execute_command(acmd)
    apushed = bool(vm_alt.nested_frame_pushed and vm_alt.frames[-1].commands == cmd_refs)
    # Case shares the exact same Execute handler and also pushes its Commands.
    case_exports = [synthetic_export(0, 'CBS_Command_Case', {})]
    case_refs = []
    for name in inp['Commands']:
        mi = len(case_exports)
        case_exports.append(synthetic_export(mi, class_for(name), {}))
        case_refs.append(mi)
    case_exports[0]['properties'] = [prop('Commands', [ref(i) for i in case_refs])]
    case_asset = synthetic_asset('SYN/cf/case', case_exports, [0])
    vm_case = make_vm([case_asset])
    prepare(vm_case, case_asset['asset_path'])
    ccmd = make_cmd(vm_case, case_asset['asset_path'], 0)
    cret = vm_case.execute_command(ccmd)
    cpushed = bool(vm_case.nested_frame_pushed and vm_case.frames[-1].commands == case_refs)
    assert cret and cpushed
    shared = (
        RECOVERED['commands']['CBS_Command_Case']['handler']['execute_va']
        == RECOVERED['commands']['CBS_Command_Weight']['handler']['execute_va']
    )
    weight_read = not (shared and bool(wret) and wpushed and bool(aret) and apushed)
    return {
        'returns': int(bool(wret)),
        'frame_pushed': wpushed,
        'weight_read_by_execute': bool(weight_read),
    }


def _build_random_candidates_asset(path, candidates, with_commands=True):
    exports = [synthetic_export(0, 'CBS_Command_Random', {})]
    cand_refs = []
    for cand in candidates:
        ci = len(exports)
        cexp = synthetic_export(ci, 'CBS_Command_Weight', {})
        cmd_refs = []
        for name in cand.get('commands', []) if with_commands else []:
            mi = len(exports)
            exports.append(synthetic_export(mi, class_for(name), {}))
            cmd_refs.append(mi)
        cexp['properties'] = [
            prop('Weight', cand['weight']),
            prop('Commands', [ref(i) for i in cmd_refs]),
        ]
        exports.append(cexp)
        cand_refs.append(ci)
    exports[0]['properties'] = [prop('Candidates', [ref(i) for i in cand_refs])]
    return synthetic_asset(path, exports, [0]), cand_refs


def _scenario_random_weighted(v):
    inp = v['input']
    path = 'SYN/cf/random_weighted'
    asset, cand_refs = _build_random_candidates_asset(path, inp['candidates'])
    rng_value = int(inp['rng_int'])
    vm = make_vm([asset], rand_source=lambda r=rng_value: r)
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    ret = vm.execute_command(cmd)
    selected = cmd.selected_candidate[0] if cmd.selected_candidate else None
    ordinal = cand_refs.index(selected) if selected in cand_refs else None
    candidates_exp = vm._command_refs(path, vm._export(path, 0), 'Candidates')
    pushed = bool(vm.nested_frame_pushed and selected is not None
                  and vm.frames[-1].commands == [selected])
    # High RNG value must select the final positive-weight candidate.
    vm_hi = make_vm([asset], rand_source=lambda: 32767)
    prepare(vm_hi, path)
    cmd_hi = make_cmd(vm_hi, path, 0)
    vm_hi.execute_command(cmd_hi)
    assert cmd_hi.selected_candidate == [candidates_exp[1]]
    formula = RANDOM_FORMULA if (selected == candidates_exp[ordinal] and pushed) else 'mismatch'
    return {
        'selected_ordinal': ordinal,
        'returns': int(bool(ret)),
        'frame_pushed': pushed,
        'formula': formula,
    }


def _scenario_random_none(v):
    path = 'SYN/cf/random_none'
    asset, _ = _build_random_candidates_asset(path, v['input']['candidates'],
                                              with_commands=False)
    vm = make_vm([asset])
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    ret = vm.execute_command(cmd)
    pushed = bool(vm.nested_frame_pushed or len(vm.frames) > 1)
    return {'returns': int(bool(ret)), 'frame_pushed': pushed}


def _scenario_runscript_success(v):
    # The vector's source/target identifies the actual resolved reference
    # EVENT_070/CS_EVENT_070_00 export 43 -> EVENT_060/CS_EVENT_060_01.
    assert v['input']['source'] == 'Event/EVENT_070/CS_EVENT_070_00'
    assert v['input']['source_export_index'] == 43
    assert v['input']['target'] == 'Event/EVENT_060/CS_EVENT_060_01'
    source = '/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00'
    target = '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01'
    assert source in ASSETS_BY_PATH and target in ASSETS_BY_PATH
    source_export = next(e for e in ASSETS_BY_PATH[source]['exports']
                         if e['export_index'] == 43)
    assert source_export['class_name'] == 'CBS_Command_RunScript'
    assert source_export.get('outer_export_index') == 23
    assert run_script_target(source_export)[1] == target
    vm = EventScriptReferenceVM(RECOVERED, DECODED, condition_policy='all_true',
                                native_yield_policy='classify')
    cmd = RuntimeCommand(source, 43, source_export['class_name'], props_of(source_export))
    ret = vm.execute_command(cmd)
    frame_pushed = bool(
        vm.nested_frame_pushed and len(vm.frames) == 1
        and vm.frames[-1].asset_path == target and vm.frames[-1].kind == 'run_script'
    )
    target_root = vm._asset_root(target)
    sub_copied = bool(
        cmd.sub_commands == target_root and len(cmd.sub_commands) == 32
        and cmd.runtime.get('ctx_bound') is True and cmd.runtime.get('version') is not None
    )
    vm.state = vm.STATE_ACTIVE
    status = vm.loop()
    target_classes = [vm._export(target, idx)['class_name'] for idx in target_root]
    executed = bool(status == 'stopped' and vm.ticks == 32
                    and vm.dispatched_commands == target_classes)
    return {
        'returns': int(bool(ret)),
        'frame_pushed': frame_pushed,
        'sub_commands_copied': sub_copied,
        'target_commands_executed': executed,
    }


def _scenario_runscript_missing(v):
    inp = v['input']
    source = inp['source_asset']
    export_index = inp['export_index']
    target_path = inp['target']
    target_asset = target_path.split('.', 1)[0]
    vm = EventScriptReferenceVM(RECOVERED, DECODED)
    export = vm._export(source, export_index)
    assert export.get('outer_export_index') == inp['outer_export_index'] == 20
    assert export['class_name'] == 'CBS_Command_RunScript'
    cmd = RuntimeCommand(source, export_index, export['class_name'], props_of(export))
    ret = vm.execute_command(cmd)
    diag = vm.diagnostics[0] if vm.diagnostics else None
    assert len(vm.frames) == 0
    sibling = '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01'
    actual = {
        'execute_return': int(bool(ret)),
        'frame_pushed': bool(diag and diag['frame_pushed']),
        'diagnostic': diag['reason'] if diag else '',
        'diagnostic_va': diag['string_va'] if diag else '',
        'target_present': target_asset in vm.assets,
        'aliased_to_060_01': bool(diag and diag.get('target_asset') != target_asset),
        'sibling_060_01_present': sibling in vm.assets,
    }
    # Natural walk reaching export 44 through the Else branch reproduces the exact defect.
    def resolver(cls, export, vmo):
        return False if cls == 'BCS_ChobiCondition_FamInRoom' else True
    walk_vm = EventScriptReferenceVM(RECOVERED, DECODED, condition_policy='all_true',
                                     condition_resolver=resolver)
    status = walk_vm.start(source)
    assert status == 'stopped' and walk_vm.ticks == 29 and len(walk_vm.diagnostics) == 1
    d = walk_vm.diagnostics[0]
    assert d['tick'] == 28 and d['export_index'] == 44
    assert d['target_asset'] == target_asset
    assert d['reason'] == 'the script asset could not be resolved'
    assert d['string_va'] == '0x14756c310' and d['return'] == 0 and d['frame_pushed'] is False
    return actual


def _run_script_export(idx, target_path):
    return synthetic_export(idx, 'CBS_Command_RunScript', {
        'Script': {'instanced_struct': {'properties': {'Path': target_path}}},
    })


def _scenario_runscript_recursion(v):
    assert v['input'] == {'run_stack': ['A', 'B'], 'target': 'A'}
    path_a = '/Game/Bacchus/EventScript/SYN/RS_A'
    path_b = '/Game/Bacchus/EventScript/SYN/RS_B'
    asset_a = synthetic_asset(path_a, [_run_script_export(0, path_b + '.RS_B')], [0])
    asset_b = synthetic_asset(path_b, [_run_script_export(0, path_a + '.RS_A')], [0])
    vm = make_vm([asset_a, asset_b])
    status = vm.start(path_a)
    assert status == 'stopped' and len(vm.diagnostics) == 1
    assert vm.dispatched_commands == ['CBS_Command_RunScript', 'CBS_Command_RunScript']
    diag = vm.diagnostics[0]
    assert diag['source_asset'] == path_b and diag['target_asset'] == path_a
    return {
        'returns': int(diag['return']),
        'frame_pushed': bool(diag['frame_pushed']),
        'diagnostic': diag['reason'],
    }


def _scenario_callfunction(v):
    inp = v['input']
    path = 'SYN/cf/callfunction'
    asset = synthetic_asset(path, [
        synthetic_export(0, 'CBS_Command_CallFunction', {
            'FunctionName': inp['FunctionName'], 'Args': inp['Args'],
        }),
        synthetic_export(1, 'CBS_Command_Comment'),
    ], [0, 1])
    vm = make_vm([asset])
    prepare(vm, path)
    cmd = make_cmd(vm, path, 0)
    ret = vm.execute_command(cmd)
    events = [e for e in vm.events if e.get('kind') == 'call_function']
    sem = RECOVERED['commands']['CBS_Command_CallFunction']['semantics']
    invoked = bool(
        len(events) == 1 and events[0]['function'] == inp['FunctionName']
        and events[0]['args_count'] == len(inp['Args'])
        and 'ProcessEvent' in (sem.get('summary', '') + sem.get('excerpt', ''))
    )
    vm_full = make_vm([asset])
    status = vm_full.start(path)
    assert status == 'stopped'
    assert vm_full.dispatched_commands == ['CBS_Command_CallFunction', 'CBS_Command_Comment']
    return {'returns': int(bool(ret)), 'process_event_invoked': invoked}


CONTROL_FLOW_SCENARIOS = {
    'cbs.if_empty_conditions_true': _scenario_if_empty,
    'cbs.if_false_picks_else': _scenario_if_false,
    'cbs.if_abort_generation': _scenario_if_abort,
    'cbs.switch_first_match_wins': _scenario_switch_first_match,
    'cbs.switch_default_empty_conditions': _scenario_switch_default,
    'cbs.switch_no_match_completes': _scenario_switch_no_match,
    'cbs.case_weight_push_commands': _scenario_case_weight,
    'cbs.random_weighted_selection': _scenario_random_weighted,
    'cbs.random_no_positive_weights': _scenario_random_none,
    'cbs.runscript_success_pushes_frame': _scenario_runscript_success,
    'cbs.runscript_missing_target_defect': _scenario_runscript_missing,
    'cbs.runscript_self_recursion_guard': _scenario_runscript_recursion,
    'cbs.callfunction_void_completes': _scenario_callfunction,
}


# ------------------------------------------------------ BP program vectors
def bp_package(short):
    return RECOVERED['bp_resolution']['packages'][short]


def bp_resolved(class_name):
    return RECOVERED['bp_resolution']['resolved'][class_name]


def bp_ubergraph(pkg):
    return next(f for f in pkg['functions'] if f['name'].startswith('ExecuteUbergraph_'))


def bp_widget_class(pkg):
    for obj in bp_ubergraph(pkg)['object_constants']:
        m = re.match(r"WidgetBlueprintGeneratedClass'([^']+)'", obj)
        if m:
            return m.group(1)
    return None


def bp_call_sequence(steps):
    """Normalize the Kismet step listing into the vector's call sequence.

    For guarded widget access (Array_IsNotEmpty) the access is represented by
    the guard + widget call; for the unguarded AddCoinBattleWin path Array_Get
    is included explicitly, matching the behavioral vectors.
    """
    seq = []

    def is_call(op, name):
        return op.startswith(name + '(') or op.startswith('KismetArrayLibrary:' + name + '(')

    guarded = any(is_call(s.get('op', ''), 'Array_IsNotEmpty') for s in steps)

    def add(name):
        if name not in seq:
            seq.append(name)

    for step in steps:
        op = step.get('op', '')
        if op.startswith("call parent Class'CBS_Command:"):
            add(op.split('CBS_Command:', 1)[1].split("'", 1)[0])
        elif 'GetAllWidgetsOfClass' in op:
            add('GetAllWidgetsOfClass')
        elif is_call(op, 'Array_IsNotEmpty'):
            add('Array_IsNotEmpty')
        elif is_call(op, 'Array_Get'):
            if not guarded:
                add('Array_Get')
        elif 'local virtual' in op:
            m = re.search(r'Item\.([^()]+?)\(\)', op)
            if m:
                add(m.group(1).split('.')[-1])
        elif 'KismetSystemLibrary:Delay' in op:
            add('Delay')
        elif 'CalcVictoryCoinReward' in op:
            add('CalcVictoryCoinReward')
        elif 'BCS_PlayerProgressSubsystem:AddCoin(' in op:
            add('AddCoin')
        elif "Class'CBS_Command:FinishExecute'" in op:
            add('FinishExecute')
    return seq


def _scenario_bp_addcoin(v):
    class_name = v['input']['class']
    resolved = bp_resolved(class_name)
    pkg = bp_package(resolved['package_short'])
    ug = bp_ubergraph(pkg)
    steps = resolved['steps']
    op_text = '\n'.join(s['op'] for s in steps)
    m = re.search(r'Linkage=SkipOffsetConst\((\d+)\)', op_text)
    return {
        'entry_offset': resolved['entry_offset'],
        'ubergraph_expr_count': ug['bytecode_count'],
        'delay_seconds': ug['float_constants'][0],
        'delay_linkage': int(m.group(1)),
        'widget_class': bp_widget_class(pkg),
        'call_sequence': bp_call_sequence(steps),
        'array_is_not_empty_guard': any(
            s.get('op', '').startswith(('Array_IsNotEmpty(', 'KismetArrayLibrary:Array_IsNotEmpty('))
            for s in steps),
    }


def _scenario_bp_hidecoin(v):
    class_name = v['input']['class']
    resolved = bp_resolved(class_name)
    pkg = bp_package(resolved['package_short'])
    ug = bp_ubergraph(pkg)
    steps = resolved['steps']
    return {
        'entry_offset': resolved['entry_offset'],
        'ubergraph_expr_count': ug['bytecode_count'],
        'widget_class': bp_widget_class(pkg),
        'call_sequence': bp_call_sequence(steps),
        'array_is_not_empty_guard': any(
            s.get('op', '').startswith(('Array_IsNotEmpty(', 'KismetArrayLibrary:Array_IsNotEmpty('))
            for s in steps),
    }


def _scenario_bp_selectglass(v):
    mapping = v['input']['classes']
    entries = {}
    widgets = set()
    properties = set()
    templates = []
    for class_name, local_name in mapping.items():
        resolved = bp_resolved(class_name)
        pkg = bp_package(resolved['package_short'])
        entries[class_name] = resolved['entry_offset']
        widgets.add(bp_widget_class(pkg))
        seq = bp_call_sequence(resolved['steps'])
        assert local_name in seq
        assert any('SelectGlassGuide' in s['op'] for s in resolved['steps'])
        properties.add('SelectGlassGuide')
        templates.append([
            '{StartIn|StartOut}' if c in ('StartIn', 'StartOut') else c for c in seq
        ])
    assert all(t == templates[0] for t in templates)
    return {
        'entry_offsets': entries,
        'widget_class': next(iter(widgets)) if len(widgets) == 1 else 'mixed',
        'property': next(iter(properties)),
        'call_sequence': templates[0],
    }


def _scenario_bp_letterbox(v):
    entries = {}
    calls = []
    widgets = set()
    observed = 0
    recovered = True
    for class_name in v['input']['classes']:
        resolved = bp_resolved(class_name)
        pkg = bp_package(resolved['package_short'])
        entries[class_name] = resolved['entry_offset']
        widgets.add(bp_widget_class(pkg))
        calls.extend(bp_ubergraph(pkg)['local_virtual_calls'])
        observed += pkg['observed_export_count']
        recovered = recovered and bool(resolved.get('steps')) and pkg['function_count'] == 2
    entry_values = set(entries.values())
    return {
        'entry_offsets': next(iter(entry_values)) if len(entry_values) == 1 else entries,
        'widget_class': next(iter(widgets)) if len(widgets) == 1 else 'mixed',
        'calls': calls,
        'observed_export_count': observed,
        'program_recovered': recovered,
    }


BP_SCENARIOS = {
    'bp.addcoinbattlewin_program': _scenario_bp_addcoin,
    'bp.hidecoinui_program': _scenario_bp_hidecoin,
    'bp.selectglassguide_show_hide': _scenario_bp_selectglass,
    'bp.unused_letterbox_programs': _scenario_bp_letterbox,
}


# ------------------------------------------------- 126-script validation
def _scenario_scripts_all_validate(v):
    validation = RECOVERED['validation_126_scripts']
    counts = validation['counts']
    # Independent recount from the raw decoded scripts.
    exports_total = sum(len(a['exports']) for a in DECODED['assets'])
    properties_total = sum(len(e.get('properties') or [])
                           for a in DECODED['assets'] for e in a['exports'])
    cmd_exports = 0
    cond_exports = 0
    for asset in DECODED['assets']:
        for export in asset['exports']:
            cls = export['class_name']
            if cls in RECOVERED['commands']:
                cmd_exports += 1
            elif cls in RECOVERED['conditions']:
                cond_exports += 1
    assert exports_total == 6547 and properties_total == 6541
    assert cmd_exports == 6054 and cond_exports == 367
    assert v['input']['scripts'] == 126 and len(DECODED['assets']) == 126
    return {
        'status': validation['status'],
        'scripts': validation['validated_scripts'],
        'exports_total': counts['exports_total'],
        'command_exports': counts['command_exports'],
        'condition_exports': counts['condition_exports'],
        'properties_total': counts['properties_total'],
        'failure_count': validation['failure_count'],
    }


def _run_script_inventory():
    paths = set(ASSETS_BY_PATH)
    rows = []
    for asset in DECODED['assets']:
        for export in asset['exports']:
            if export['class_name'] == 'CBS_Command_RunScript':
                path, target = run_script_target(export)
                has_sub = any(p['name'] == 'SubCommands' for p in export.get('properties', []))
                rows.append((asset['asset_path'], export, path, target, has_sub))
    resolved = [r for r in rows if r[3] in paths]
    unresolved = [r for r in rows if r[3] not in paths]
    distinct_targets = {r[2].split('.', 1)[0] for r in rows if r[2]}
    distinct_resolved = {r[3] for r in resolved}
    return {
        'rows': rows, 'resolved': resolved, 'unresolved': unresolved,
        'distinct_targets': distinct_targets, 'distinct_resolved': distinct_resolved,
        'sub_serialized': sum(1 for r in rows if r[4]),
    }


def _scenario_scripts_runscript_counts(v):
    inv = _run_script_inventory()
    result = {
        'export_count': len(inv['rows']),
        'resolved_count': len(inv['resolved']),
        'unresolved_count': len(inv['unresolved']),
        'distinct_target_assets': len(inv['distinct_targets']),
        'distinct_resolved_target_assets': len(inv['distinct_resolved']),
        'sub_commands_serialized_total': inv['sub_serialized'],
    }
    rec = RECOVERED['validation_126_scripts']['run_script']
    assert result['export_count'] == rec['export_count']
    assert result['resolved_count'] == rec['resolved_count']
    assert result['unresolved_count'] == rec['unresolved_count']
    assert result['distinct_target_assets'] == rec['distinct_target_assets']
    assert result['distinct_resolved_target_assets'] == rec['distinct_resolved_target_assets']
    assert result['sub_commands_serialized_total'] == rec['sub_commands_serialized_total']
    return result


def _scenario_scripts_060_00(v):
    inv = _run_script_inventory()
    target_asset = '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00'
    sibling = '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01'
    target_rows = [r for r in inv['rows'] if r[3] == target_asset]
    assert len(target_rows) == 1
    ap, export, path, target, _ = target_rows[0]
    assert ap == '/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch'
    assert export['export_index'] == 44 and export.get('outer_export_index') == 20
    sibling_rows = [r for r in inv['rows'] if r[3] == sibling]
    assert len(sibling_rows) == 1
    sap, sexport, spath, starget, _ = sibling_rows[0]
    assert sap == '/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00'
    assert sexport['export_index'] == 43
    mta = RECOVERED['validation_126_scripts']['run_script']['missing_target_analysis']
    resolved_behavior = mta['resolved_behavior']
    return {
        'target': target_asset,
        'present_in_126_decoded': target_asset in ASSETS_BY_PATH,
        'referenced_by': '%s#%d (outer %d)' % (ap, export['export_index'],
                                              export['outer_export_index']),
        'resolver_return': resolved_behavior['missing_return'],
        'diagnostic_va': resolved_behavior['diagnostic_string_va'],
        'aliased': target_asset in ASSETS_BY_PATH,
        'sibling': sibling,
        'sibling_referenced_by': '%s#%d' % (sap, sexport['export_index']),
    }


def _scenario_scripts_object_refs(v):
    stats = recompute_object_refs()
    obj_refs = RECOVERED['validation_126_scripts']['object_references']
    assert obj_refs['total_instances'] == stats['total'] == 6421
    assert obj_refs['resolved_instances'] == stats['resolved'] == 6421
    assert obj_refs['dangling_instances'] == stats['dangling'] == 0
    assert obj_refs['unreachable_non_root_exports'] == stats['unreferenced'] == 0
    assert stats['multi'] == 0 and obj_refs['outer_chain_errors'] == stats['outer_errors'] == 0
    assert obj_refs['execution_order_errors'] == stats['order_errors'] == 0
    return {
        'total_instances': stats['total'],
        'resolved_instances': stats['resolved'],
        'dangling_instances': stats['dangling'],
        'unreachable_non_root_exports': stats['unreferenced'],
        'outer_chain_errors': stats['outer_errors'],
        'execution_order_errors': stats['order_errors'],
    }


def _scenario_scripts_switch_inventory(v):
    sw_inv = RECOVERED['validation_126_scripts']['switch_inventory']
    anomaly = sw_inv['anomalies_p54_cross_check']
    switches = [(a, e) for a in DECODED['assets'] for e in a['exports']
                if e['class_name'] == 'CBS_Command_Switch']
    assert len(switches) == 57 == sw_inv['switch_exports']
    assert sum(sw_inv['pattern_counts'].values()) == 57
    decoded_switch_keys = {
        (a['asset_path'].replace('/Game/Bacchus/EventScript/', ''), e['export_index'])
        for a, e in switches
    }
    for row in anomaly['rows']:
        key = (row['script'].replace('EventScript/', ''), row['switch_export_index'])
        assert key in decoded_switch_keys
    assert anomaly['p54_anomaly_rows'] == 10 and anomaly['matched_rows'] == 10
    assert anomaly['mismatches'] == [] and anomaly['all_match'] is True
    return {
        'switch_exports': sw_inv['switch_exports'],
        'pattern_counts': sw_inv['pattern_counts'],
        'p54_anomalies_matcher': anomaly['matched_rows'],
    }


def _scenario_scripts_backward_jumps(v):
    found = []
    for asset in DECODED['assets']:
        for export in asset['exports']:
            if export['class_name'] != 'CBS_Command_Jump':
                continue
            props = props_of(export)
            if props.get('bBackward') is True:
                target_path = props.get('TargetPath') or []
                target_index = target_path[0].get('Index') if target_path else None
                found.append({
                    'script': asset['asset_path'],
                    'export_index': export['export_index'],
                    'target_index': target_index,
                })
    scripts = {row['script'] for row in found}
    assert len(scripts) == 1
    script = next(iter(scripts))
    exports = sorted(row['export_index'] for row in found)
    target_indices = {row['target_index'] for row in found}
    assert len(target_indices) == 1
    bj = RECOVERED['validation_126_scripts']['backward_jumps']
    assert bj['explicit_bBackward_true_exports'] == len(found)
    return {
        'explicit_bBackward_true_exports': len(found),
        'script': script,
        'exports': exports,
        'target_index': next(iter(target_indices)),
    }


VALIDATION_SCENARIOS = {
    'scripts.all_126_validate': _scenario_scripts_all_validate,
    'scripts.runscript_counts': _scenario_scripts_runscript_counts,
    'scripts.cs_event_060_00_absent_no_alias': _scenario_scripts_060_00,
    'scripts.object_reference_integrity': _scenario_scripts_object_refs,
    'scripts.switch_inventory_and_anomalies': _scenario_scripts_switch_inventory,
    'scripts.backward_jumps': _scenario_scripts_backward_jumps,
}


# ================================================================== tests
class TestReferenceVMCore(unittest.TestCase):
    def test_reference_vm_core_behaviors(self):
        vectors = [v for v in VECTORS['behavioral_vectors']
                   if v['test_method'] == self._testMethodName]
        self.assertEqual(len(vectors), 10)
        seen = set()
        for vector in vectors:
            with self.subTest(vector=vector['id']):
                self.assertIn(vector['id'], CORE_SCENARIOS)
                actual = CORE_SCENARIOS[vector['id']](vector)
                self.assertEqual(actual, vector['expected'])
                seen.add(vector['id'])
        self.assertEqual(seen, set(CORE_SCENARIOS))


class TestReferenceVMConditions(unittest.TestCase):
    def test_reference_vm_condition_behaviors(self):
        vectors = [v for v in VECTORS['behavioral_vectors']
                   if v['test_method'] == self._testMethodName]
        self.assertEqual(len(vectors), 15)
        seen = set()
        for vector in vectors:
            with self.subTest(vector=vector['id']):
                self.assertIn(vector['id'], CONDITION_SCENARIOS)
                actual = CONDITION_SCENARIOS[vector['id']](vector)
                self.assertEqual(actual, vector['expected'])
                seen.add(vector['id'])
        self.assertEqual(seen, set(CONDITION_SCENARIOS))


class TestReferenceVMControlFlow(unittest.TestCase):
    def test_reference_vm_control_flow(self):
        vectors = [v for v in VECTORS['behavioral_vectors']
                   if v['test_method'] == self._testMethodName]
        self.assertEqual(len(vectors), 13)
        seen = set()
        for vector in vectors:
            with self.subTest(vector=vector['id']):
                self.assertIn(vector['id'], CONTROL_FLOW_SCENARIOS)
                actual = CONTROL_FLOW_SCENARIOS[vector['id']](vector)
                self.assertEqual(actual, vector['expected'])
                seen.add(vector['id'])
        self.assertEqual(seen, set(CONTROL_FLOW_SCENARIOS))


class TestReferenceVMFix04Regressions(unittest.TestCase):
    def test_random_rand_consumed_before_validation(self):
        # 0x14448e7e8: rand() is drawn after building the weight array and
        # before the sum/validation loop; an all-zero Random still consumes
        # one draw, so a following Condition_Random sees the second value.
        path = 'SYN/fix04/random_zero_order'
        asset, _ = _build_random_candidates_asset(
            path, [{'weight': 0.0}], with_commands=False)
        draws = [0x7fff, 0x0000]
        next_draw = 0

        def rand_source():
            nonlocal next_draw
            value = draws[next_draw % len(draws)]
            next_draw += 1
            return value

        vm = make_vm([asset], rand_source=rand_source)
        prepare(vm, path)
        cmd = make_cmd(vm, path, 0)
        self.assertFalse(vm.execute_command(cmd))
        self.assertEqual(cmd.selected_candidate, [])
        self.assertEqual(next_draw, 1)
        vm2 = make_vm([], rand_source=rand_source)
        got = vm2.eval_condition_raw('CBS_Condition_Random', {'Probability': 0.5})
        # If Random had skipped rand(), this would draw 0x7fff (roll 1.0f,
        # strict 0.5 > 1.0 false); after consuming 0x7fff it draws 0x0000.
        self.assertTrue(got)
        self.assertEqual(next_draw, 2)

    def test_runscript_default_depth_limit_is_8(self):
        # Cooked [/Script/ChobiScript.CBS_Settings] MaxNestedScriptDepth=8
        # (DefaultGame.ini, analysis/metadata/engine.json): 9 active frames
        # (root + 8 nested) are allowed; the next RunScript is rejected.
        self.assertEqual(make_vm([]).nested_script_depth_limit, 8)
        paths = [f'/Game/Bacchus/EventScript/SYN/DEEP_{i}' for i in range(11)]
        assets = []
        for i, path in enumerate(paths):
            if i == 10:
                assets.append(synthetic_asset(
                    path, [synthetic_export(0, 'CBS_Command_Comment', {})], [0]))
            else:
                assets.append(synthetic_asset(
                    path,
                    [_run_script_export(0, paths[i + 1] + f'.DEEP_{i + 1}'),
                     synthetic_export(1, 'CBS_Command_Comment', {})],
                    [0, 1]))
        vm = make_vm(assets)
        self.assertEqual(vm.start(paths[0]), 'stopped')
        self.assertEqual(vm.ticks, 18)
        self.assertEqual(len(vm.dispatched_commands), 18)
        self.assertEqual(vm.dispatched_commands[:9],
                         ['CBS_Command_RunScript'] * 9)
        self.assertEqual(len(vm.diagnostics), 1)
        diag = vm.diagnostics[0]
        self.assertEqual(diag['tick'], 9)
        self.assertEqual(diag['source_asset'], paths[8])
        self.assertEqual(diag['target_asset'], paths[9])
        self.assertEqual(diag['reason'],
                         'the nested script depth limit of 8 was reached')
        self.assertEqual(diag['string_va'], '0x14756c4a0')
        self.assertEqual(vm.run_stack, paths[:9])


class TestBPProgramVectors(unittest.TestCase):
    def test_bp_program_vectors(self):
        vectors = [v for v in VECTORS['behavioral_vectors']
                   if v['test_method'] == self._testMethodName]
        self.assertEqual(len(vectors), 4)
        seen = set()
        for vector in vectors:
            with self.subTest(vector=vector['id']):
                self.assertIn(vector['id'], BP_SCENARIOS)
                actual = BP_SCENARIOS[vector['id']](vector)
                self.assertEqual(actual, vector['expected'])
                seen.add(vector['id'])
        self.assertEqual(seen, set(BP_SCENARIOS))


class Test126ScriptValidation(unittest.TestCase):
    def test_126_script_validation(self):
        vectors = [v for v in VECTORS['behavioral_vectors']
                   if v['test_method'] == self._testMethodName]
        self.assertEqual(len(vectors), 6)
        seen = set()
        for vector in vectors:
            with self.subTest(vector=vector['id']):
                self.assertIn(vector['id'], VALIDATION_SCENARIOS)
                actual = VALIDATION_SCENARIOS[vector['id']](vector)
                self.assertEqual(actual, vector['expected'])
                seen.add(vector['id'])
        self.assertEqual(seen, set(VALIDATION_SCENARIOS))

    def test_126_script_dry_run_all_false_and_all_true(self):
        expected = {
            'all_false': {'ticks': 4864, 'distinct_commands': 163,
                          'distinct_conditions': 34, 'bp_executions': 18},
            'all_true': {'ticks': 5074, 'distinct_commands': 165,
                         'distinct_conditions': 36, 'bp_executions': 21},
        }
        for policy in ('all_false', 'all_true'):
            with self.subTest(policy=policy):
                statuses = collections.Counter()
                ticks = 0
                cmds = collections.Counter()
                conds = collections.Counter()
                bp_runs = 0
                diagnostics = 0
                for asset in DECODED['assets']:
                    vm = EventScriptReferenceVM(RECOVERED, DECODED, condition_policy=policy)
                    status = vm.start(asset['asset_path'])
                    statuses[status] += 1
                    ticks += vm.ticks
                    cmds.update(vm.dispatched_commands)
                    conds.update(vm.dispatched_conditions)
                    bp_runs += len(vm.bp_executions)
                    diagnostics += len(vm.diagnostics)
                self.assertEqual(statuses, collections.Counter({'stopped': 126}))
                self.assertEqual(ticks, expected[policy]['ticks'])
                self.assertEqual(len(cmds), expected[policy]['distinct_commands'])
                self.assertEqual(len(conds), expected[policy]['distinct_conditions'])
                self.assertEqual(bp_runs, expected[policy]['bp_executions'])
                self.assertEqual(diagnostics, 0)

    def test_script_vectors_mirror_validation_per_script(self):
        scripts = VECTORS['script_vectors']
        self.assertEqual(len(scripts), 126)
        self.assertEqual({s['asset_path'] for s in scripts}, set(ASSETS_BY_PATH))
        per_script = {r['asset_path']: r for r in RECOVERED['validation_126_scripts']['per_script']}
        self.assertEqual(set(per_script), set(ASSETS_BY_PATH))
        for v in scripts:
            with self.subTest(asset=v['asset_path']):
                row = per_script[v['asset_path']]
                asset = ASSETS_BY_PATH[v['asset_path']]
                for key in ('category', 'exports', 'commands', 'conditions',
                            'run_script_exports', 'unresolved_run_script_exports',
                            'unknown_bp_command_exports', 'status'):
                    self.assertEqual(v[key], row[key], key)
                expected_hash = hashlib.sha256(canonical_json(asset)).hexdigest()
                self.assertEqual(v['asset_sha256'], expected_hash)
                self.assertEqual(v['test_method'], 'test_126_script_validation')


class TestDefaultsAndSerializationVectors(unittest.TestCase):
    def test_defaults_and_serialization_vectors(self):
        vectors = [v for v in VECTORS['serialization_vectors']
                   if v['test_method'] == self._testMethodName]
        self.assertEqual(len(vectors), 42)
        defaults = RECOVERED['serialization']['defaults_and_omissions']
        ctor_by_class = {c['class']: c for c in defaults['native_ctor_defaults']}

        class_exports = collections.Counter()
        prop_present = collections.Counter()
        prop_kinds = collections.Counter()
        for asset in DECODED['assets']:
            for export in asset['exports']:
                cls = export['class_name']
                class_exports[cls] += 1
                for p in export.get('properties') or []:
                    prop_present[(cls, p['name'])] += 1
                    prop_kinds[p['type']] += 1

        schema_kinds = collections.Counter()
        for cls in (SCHEMA_DOC.get('classes') or {}).values():
            for p in cls.get('properties') or []:
                typ = p.get('type')
                schema_kinds[typ.get('kind') if isinstance(typ, dict) else typ] += 1

        ref_stats = recompute_object_refs()

        for vector in vectors:
            vid = vector['id']
            with self.subTest(vector=vid):
                if vid.startswith('default:') and 'class' in vector and 'property' in vector \
                        and vid not in ('default:Weight_omitted_475_uses_ctor_1.0',
                                        'default:HideComicBlackOut_Wait_true_explicit',
                                        'default:RunScript_SubCommands_never_serialized'):
                    cls = vector['class']
                    prop_name = vector['property']
                    ctor = ctor_by_class[cls]
                    field = next(f for f in ctor['fields'] if f['property'] == prop_name)
                    self.assertEqual(vector['opcode'], cls)
                    self.assertEqual(vector['ctor_va'], ctor['ctor_va'])
                    self.assertEqual(vector['offset'], field['offset'])
                    self.assertEqual(vector['default'], field['value'])
                    self.assertEqual(vector['encoding'], field['encoding'])
                    obs = field['observed']
                    present = prop_present[(cls, prop_name)]
                    omitted = class_exports[cls] - present
                    self.assertEqual(obs['present'], present)
                    self.assertEqual(obs['omitted'], omitted)
                    self.assertEqual(vector['observed_present'], present)
                    self.assertEqual(vector['observed_omitted'], omitted)
                elif vid == 'default:Weight_omitted_475_uses_ctor_1.0':
                    self.assertEqual(vector['default'], 1.0)
                    self.assertEqual(vector['expected'], {'observed_omitted': 475, 'observed_present': 0})
                    self.assertEqual(class_exports['CBS_Command_Weight'], 475)
                    self.assertEqual(prop_present[('CBS_Command_Weight', 'Weight')], 0)
                    weight_field = next(f for f in ctor_by_class['CBS_Command_Weight']['fields']
                                        if f['property'] == 'Weight')
                    self.assertEqual(weight_field['value'], 1.0)
                    self.assertEqual(ctor_by_class['CBS_Command_Weight']['ctor_va'], '0x14448f210')
                elif vid == 'default:HideComicBlackOut_Wait_true_explicit':
                    self.assertIs(vector['default'], False)
                    wait_field = next(f for f in ctor_by_class['BCS_ChobiCommand_HideComicBlackOut']['fields']
                                      if f['property'] == 'Wait')
                    self.assertIs(wait_field['value'], False)
                    found = []
                    for asset in DECODED['assets']:
                        for export in asset['exports']:
                            if export['class_name'] == 'BCS_ChobiCommand_HideComicBlackOut' \
                                    and props_of(export).get('Wait') is True:
                                found.append({
                                    'script': asset['asset_path'].replace('/Game/Bacchus/EventScript/', ''),
                                    'export_index': export['export_index'],
                                    'outer_export_index': export.get('outer_export_index'),
                                    'top_level_order': export.get('top_level_order'),
                                })
                    self.assertEqual(found, vector['expected_serialized_true_exports'])
                    self.assertEqual(len(found), 4)
                    self.assertEqual(defaults['hide_comic_blackout_wait_true_exports'], found)
                elif vid == 'default:RunScript_SubCommands_never_serialized':
                    self.assertEqual(vector['default'], [])
                    self.assertEqual(vector['observed_serialized'], 0)
                    inv = _run_script_inventory()
                    self.assertEqual(len(inv['rows']), 153)
                    self.assertEqual(inv['sub_serialized'], 0)
                    self.assertEqual(RECOVERED['serialization']['missing_targets']
                                     ['sub_commands_serialized_total'], 0)
                elif vid == 'serialization:property_type_kinds':
                    pts = RECOVERED['serialization']['property_type_system']
                    self.assertEqual(vector['expected'], pts)
                    self.assertEqual(pts['schema_property_kind_counts'], dict(schema_kinds))
                    self.assertEqual(pts['observed_serialized_property_type_counts'], dict(prop_kinds))
                    self.assertEqual(sum(schema_kinds.values()), 1074)
                    self.assertEqual(sum(prop_kinds.values()), 6541)
                elif vid == 'serialization:object_reference_rule':
                    refs_doc = RECOVERED['serialization']['references']
                    self.assertEqual(vector['expected'], refs_doc['rule'])
                    self.assertEqual(vector['counts'], {
                        'total': ref_stats['total'],
                        'resolved': ref_stats['resolved'],
                        'dangling': ref_stats['dangling'],
                    })
                    self.assertEqual(refs_doc['total_reference_instances'], ref_stats['total'])
                    self.assertEqual(refs_doc['resolved_reference_instances'], ref_stats['resolved'])
                    self.assertEqual(refs_doc['unresolved_reference_instances'], ref_stats['dangling'])
                    self.assertEqual(ref_stats['total'], 6421)
                else:
                    self.fail('unexpected serialization vector id: %s' % vid)


class TestArtifactOpcodeVectors(unittest.TestCase):
    def test_schema_ids_and_counts(self):
        self.assertEqual(RECOVERED['schema'], 'dgps4.eventscript_vm_recovered/1')
        self.assertEqual(VECTORS['schema'], 'dgps4.eventscript_vm_vectors/1')
        self.assertEqual(VECTORS['recovered_schema'], RECOVERED['schema'])
        self.assertEqual(VECTORS['counts'], {
            'vm_core_vectors': 39, 'command_vectors': 173, 'condition_vectors': 53,
            'opcode_vectors_total': 226, 'serialization_vectors': 42,
            'behavioral_vectors': 48, 'script_vectors': 126, 'total_vectors': 481,
        })
        self.assertEqual(len(RECOVERED['commands']), 173)
        self.assertEqual(len(RECOVERED['conditions']), 53)
        self.assertEqual(len(RECOVERED['execution_model']['vm_core']), 39)

    def test_vm_core_opcode_vectors(self):
        vectors = VECTORS['vm_core_vectors']
        self.assertEqual(len(vectors), 39)
        core_by_id = {x['id']: x for x in RECOVERED['execution_model']['vm_core']}
        seen = set()
        for vector in vectors:
            with self.subTest(id=vector['id']):
                cid = vector['id'].split(':', 1)[1]
                self.assertEqual(vector['id'], 'vm_core:' + cid)
                core = core_by_id[cid]
                evidence = core['evidence']
                excerpt = evidence.get('pseudocode_excerpt') or evidence.get('disassembly_excerpt') or ''
                self.assertEqual(vector['va'], core['va'])
                self.assertEqual(vector['size'], core['size'])
                self.assertEqual(vector['role'], core.get('role') or core.get('name'))
                self.assertEqual(vector['summary'], core['summary'])
                self.assertEqual(vector['excerpt_sha256'],
                                 hashlib.sha256(excerpt.encode('utf-8')).hexdigest())
                self.assertEqual(vector['evidence_kind'], evidence.get('excerpt_kind'))
                contract = vector['dispatch_contract']
                self.assertEqual(contract['slot84_offset'], '0x2a0')
                self.assertIs(contract['execute_return_bool'], True)
                seen.add(cid)
        self.assertEqual(seen, set(core_by_id))
        self.assertTrue(all(re.match(r'^0x[0-9a-f]+$', x['va']) for x in core_by_id.values()))
        self.assertEqual(sum(1 for x in core_by_id.values()
                             if (x.get('evidence') or {}).get('pseudocode_excerpt')), 37)

    def test_command_opcode_vectors(self):
        vectors = VECTORS['opcode_vectors']['commands']
        self.assertEqual(len(vectors), 173)
        commands = RECOVERED['commands']
        self.assertEqual({v['opcode'] for v in vectors}, set(commands))
        self.assertEqual(len({v['id'] for v in vectors}), 173)
        by_name = {v['opcode']: v for v in vectors}
        handler_keys = ('vtable', 'slot84_offset', 'slot84_va', 'execute_va', 'execute_size',
                        'size_basis', 'ctor_va', 'registration_func_va', 'register_native_va',
                        'in_schema', 'shared_handler_with', 'other_virtuals', 'class_size')
        for name, rec in commands.items():
            with self.subTest(opcode=name):
                vector = by_name[name]
                self.assertEqual(vector['id'], 'command:' + name)
                self.assertEqual(vector['kind'], 'command')
                self.assertEqual(vector['family'], rec['family'])
                self.assertEqual(vector['decoded_exports'], rec['decoded_exports'])
                self.assertGreater(vector['decoded_exports'], 0)
                sem = rec['semantics']
                vsem = vector['semantics']
                self.assertEqual(vsem['summary'], sem['summary'])
                self.assertEqual(vsem['source'], sem['source'])
                self.assertEqual(vsem['confidence'], sem['confidence'])
                if rec.get('bp'):
                    self.assertEqual(vector['dispatch_kind'], 'blueprint_implementable_event')
                    self.assertIsNone(vector['handler'])
                    bpr = rec['bp_resolved']
                    vbp = vector['bp_program']
                    self.assertEqual(vbp['package_short'], bpr['package_short'])
                    self.assertEqual(vbp['entry_offset'], bpr['entry_offset'])
                    self.assertEqual(vbp['functions'], bpr['functions'])
                    self.assertEqual(vbp['step_count'], len(bpr['steps']))
                    self.assertEqual(vbp['parent_execute_call'], bpr['parent_execute_call'])
                    self.assertEqual(vbp['finish_call'], bpr['finish_call'])
                    self.assertEqual(sem['source'], 'decoded_kismet_bytecode')
                    self.assertEqual(sem['steps'], bpr['steps'])
                    self.assertEqual(sem.get('excerpt', ''), '')
                    self.assertNotIn('excerpt_sha256', sem)
                    self.assertNotIn('excerpt_sha256', vsem)
                else:
                    self.assertEqual(vector['dispatch_kind'], 'native_vtable_slot84')
                    handler = rec['handler']
                    for key in handler_keys:
                        self.assertEqual(vector['handler'][key], handler[key], key)
                    self.assertTrue(all(re.match(r'^0x[0-9a-f]+$', handler[k])
                                        for k in ('vtable', 'slot84_va', 'execute_va', 'ctor_va')))
                    self.assertEqual(handler['slot84_offset'], '0x2a0')
                    self.assertGreater(handler['execute_size'], 0)
                    self.assertEqual(handler['other_virtuals']['84'], handler['execute_va'])
                    exact = rec['exact_vtable_entry']
                    self.assertEqual(exact['execute'], handler['execute_va'])
                    self.assertEqual(exact['other_virtuals']['84'], handler['execute_va'])
                    excerpt = sem.get('excerpt') or ''
                    self.assertTrue(excerpt)
                    self.assertEqual(hashlib.sha256(excerpt.encode('utf-8')).hexdigest(),
                                     sem['excerpt_sha256'])
                    self.assertEqual(rec['evidence']['pseudocode_excerpt'], excerpt)
                    self.assertEqual(vsem['excerpt_sha256'], sem['excerpt_sha256'])
                    self.assertEqual(vsem['return_class'],
                                     (sem.get('return_contract') or {}).get('class'))

    def test_condition_opcode_vectors(self):
        vectors = VECTORS['opcode_vectors']['conditions']
        self.assertEqual(len(vectors), 53)
        conditions = RECOVERED['conditions']
        self.assertEqual({v['opcode'] for v in vectors}, set(conditions))
        self.assertEqual(len({v['id'] for v in vectors}), 53)
        by_name = {v['opcode']: v for v in vectors}
        handler_keys = ('vtable', 'slot84_offset', 'slot84_va', 'evaluate_va', 'evaluate_size',
                        'size_basis', 'ctor_va', 'registration_func_va', 'register_native_va',
                        'in_schema', 'vtable_name_slot', 'shared_handler_with', 'other_virtuals')
        for name, rec in conditions.items():
            with self.subTest(opcode=name):
                vector = by_name[name]
                self.assertEqual(vector['id'], 'condition:' + name)
                self.assertEqual(vector['kind'], 'condition')
                self.assertEqual(vector['family'], rec['family'])
                self.assertEqual(vector['decoded_exports'], rec['decoded_exports'])
                self.assertEqual(vector['used_in_scripts'], rec['decoded_exports'] > 0)
                handler = rec['handler']
                for key in handler_keys:
                    self.assertEqual(vector['handler'][key], handler[key], key)
                self.assertTrue(all(re.match(r'^0x[0-9a-f]+$', handler[k])
                                    for k in ('vtable', 'slot84_va', 'evaluate_va', 'ctor_va')))
                self.assertEqual(handler['slot84_offset'], '0x2a0')
                self.assertGreater(handler['evaluate_size'], 0)
                self.assertEqual(handler['other_virtuals']['84'], handler['evaluate_va'])
                exact = rec['exact_vtable_entry']
                self.assertEqual(exact['execute'], handler['evaluate_va'])
                sem = rec['semantics']
                excerpt = sem.get('excerpt') or ''
                self.assertTrue(excerpt)
                self.assertEqual(hashlib.sha256(excerpt.encode('utf-8')).hexdigest(),
                                 sem['excerpt_sha256'])
                self.assertEqual(rec['evidence']['pseudocode_excerpt'], excerpt)
                vsem = vector['semantics']
                self.assertEqual(vsem['excerpt_sha256'], sem['excerpt_sha256'])
                self.assertEqual(vsem['summary'], sem['summary'])
                self.assertEqual(vsem['source'], sem['source'])
                self.assertEqual(vsem['confidence'], sem['confidence'])
                self.assertEqual(vector['schema']['mapped'], handler['in_schema'])
        unused = {n for n, c in conditions.items() if c['decoded_exports'] == 0}
        self.assertEqual(len(unused), 12)
        self.assertTrue(all((conditions[n]['handler'] or {}).get('in_schema') is False
                            for n in unused))


class TestArtifactConsistency(unittest.TestCase):
    def test_builder_check_reports_identical_outputs(self):
        proc = subprocess.run(
            [sys.executable, str(BUILDER_PATH), '--check'],
            cwd=str(ROOT), capture_output=True, text=True, encoding='utf-8',
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        output = proc.stdout
        self.assertNotIn('DIFF', output)
        ok_lines = [line for line in output.splitlines() if line.startswith('OK   ')]
        self.assertEqual(len(ok_lines), 3, output)
        self.assertIn(
            'summary: scripts=126 valid=PASS commands=173 conditions=53 vm_core=39 '
            'opcode_vectors=226 behavioral=48 vectors_total=481', output)

    def test_independent_verifier_passes(self):
        proc = subprocess.run(
            [sys.executable, str(VERIFIER_PATH)],
            cwd=str(ROOT), capture_output=True, text=True, encoding='utf-8',
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('VERIFY PASS:', proc.stdout.splitlines()[-1])
        self.assertNotIn('FAIL ', proc.stdout)

    def test_recovered_source_hashes_match_committed_files(self):
        committed = RECOVERED['source_hashes']['committed_inputs']
        for rel, meta in committed.items():
            with self.subTest(file=rel):
                p = ROOT / rel
                data = p.read_bytes()
                self.assertEqual(meta['bytes'], len(data))
                self.assertEqual(meta['sha256'], hashlib.sha256(data).hexdigest())
        builder = RECOVERED['source_hashes']['builder']
        self.assertEqual(builder['sha256'], hashlib.sha256(BUILDER_PATH.read_bytes()).hexdigest())
        for rel, sha in builder['helper_modules'].items():
            with self.subTest(helper=rel):
                self.assertEqual(sha, hashlib.sha256((ROOT / rel).read_bytes()).hexdigest())


if __name__ == '__main__':
    unittest.main()
