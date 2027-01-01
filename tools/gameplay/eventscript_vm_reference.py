#!/usr/bin/env python3
"""Host-side reference model for the recovered EventScript VM (task p09).

This is a deterministic structural evaluator used to validate recovered dispatch,
control-flow and condition semantics against test vectors. It models the VM core
(state, generation/sequence guards, frame stack, callback resume, post_exec, Jump,
nested frame pushes, conditions) and the 12 CBS commands / 7 CBS conditions exactly
as recovered in docs/gameplay/eventscript_vm_recovered.md. Native BCS game-effect
handlers are not reimplemented here as game logic; their recovered dispatch binding
and AL return classification are validated against vectors, and a structural run
chooses a documented deterministic outcome policy so every script can be walked.
"""
from __future__ import annotations

import copy
import json
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[2]

# 0x14448e6b0 Random / 0x14448f6a0 CBS_Condition_Random load float32 bits
# 0x38000100 (3.0518509447574615e-05) and multiply with mulss in single
# precision, then minss 1.0f and maxss 0.0f. At r=32767 the float32 product
# rounds to exactly 1.0f.
RAND_SCALE_FLOAT32 = struct.unpack('<f', struct.pack('<I', 0x38000100))[0]


def _f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def rand_roll_unit(raw_int):
    """(rand() & 0x7fff) -> float32 mulss -> minss 1.0f -> maxss 0.0f."""
    roll = _f32(_f32(float(int(raw_int) & 0x7fff)) * RAND_SCALE_FLOAT32)
    roll = min(roll, 1.0)
    roll = max(roll, 0.0)
    return _f32(roll)


def _ref_index(v):
    return v['package_index'] - 1


def props_of(export):
    return {p['name']: p['value'] for p in export.get('properties', [])}


@dataclass
class Frame:
    asset_path: str
    commands: list  # list of export_index ints
    cursor: int = 0
    kind: str = 'root'


@dataclass
class RuntimeCommand:
    asset_path: str
    export_index: int
    class_name: str
    properties: dict
    generation: int = 0
    sequence: int = 0
    frame_index: int = 0
    finished: int = 0
    wait_flag: int = 0
    # CBS_Command_Wait loads float Seconds (+0x80) and passes it as float32 to
    # wait_helper 0x144486710 (cmd+0x4d reset by cmd_init 0x144486310 then set 1;
    # ctx+0x135 aborting forces delay 0; timer callback 0x144486980 scheduled or
    # null-manager fallback allocates 0x28 bytes at 0x1444867f4).
    wait_seconds: float = 0.0
    wait_delay_seconds: float = 0.0
    wait_aborted: bool = False
    wait_timer_allocated: bool = False
    wait_callback_registered: bool = False
    selected_case: list = field(default_factory=list)
    selected_candidate: list = field(default_factory=list)
    sub_commands: list = field(default_factory=list)
    runtime: dict = field(default_factory=dict)


class EventScriptReferenceVM:
    """Recovered VM core + deterministically parameterized handler layer."""

    STATE_IDLE, STATE_ACTIVE, STATE_WAITING, STATE_ABORTING, STATE_STOPPED = 0, 1, 2, 3, 4

    def __init__(self, recovered, decoded, *, condition_policy='all_false',
                 native_yield_policy='classify', rand_source: Callable | None = None,
                 args=None, result_index=0, result_tag='None', max_ticks=20000,
                 auto_resume=True, condition_resolver: Callable | None = None,
                 bcs_condition_resolver: Callable | None = None,
                 nested_script_depth_limit=8,
                 wait_timer_manager_available=True,
                 script_compile_state: Callable | None = None,
                 call_function_env: Callable | None = None):
        self.recovered = recovered
        self.decoded = decoded
        self.assets = {a['asset_path']: a for a in decoded['assets']}
        self.export_cache = {}
        self.condition_policy = condition_policy
        self.native_yield_policy = native_yield_policy
        # rand_source() returns the C rand() result; None behaves like
        # rand()==0 so structural dry runs stay deterministic.
        self.rand_source = rand_source
        self.args = args
        self.result_index = result_index
        self.result_tag = result_tag
        self.max_ticks = max_ticks
        self.auto_resume = auto_resume
        self.condition_resolver = condition_resolver
        self.bcs_condition_resolver = bcs_condition_resolver
        # 0x14448eb60 depth limit clamps negative values to 0 (cmovs) and
        # rejects when depth >= limit. The native limit is
        # [uclass+0x118]->[cdo+0xa8] from /Script/ChobiScript.CBS_Settings,
        # whose cooked DefaultGame.ini value is MaxNestedScriptDepth=8
        # (analysis/metadata/engine.json).
        self.nested_script_depth_limit = nested_script_depth_limit
        self.wait_timer_manager_available = wait_timer_manager_available
        # 0x144487d30 script compile state: 4 compiled, <=0 never compiled,
        # >0 != 4 stale. None = compiled (4) for decoded library scripts.
        self.script_compile_state = script_compile_state
        self.call_function_env = call_function_env

        self.state = self.STATE_IDLE
        self.generation = 0
        self.sequence = 0
        self.frames: list[Frame] = []
        self.callbacks: list[dict] = []
        self.current_cmd: RuntimeCommand | None = None
        self.jump_target: RuntimeCommand | None = None
        self.nested_frame_pushed = False
        self.run_depth = 0
        self.run_stack: list[str] = []  # retained for diagnostics; active call chain is read from frames
        self.last_cmd: RuntimeCommand | None = None
        self.wait_flag = 0
        self.events: list[dict] = []
        self.diagnostics: list[dict] = []
        self.dispatched_commands: list[str] = []
        self.dispatched_conditions: list[str] = []
        self.ticks = 0
        self.error = None
        self.status = 'not_started'
        self.bp_executions: list[dict] = []
        self.last_call_function_result: dict | None = None

    def _rand_roll(self):
        raw = self.rand_source() if self.rand_source is not None else 0
        return rand_roll_unit(raw)

    # ---- helpers ---------------------------------------------------------
    def _export(self, asset_path, idx):
        key = (asset_path, idx)
        if key not in self.export_cache:
            asset = self.assets[asset_path]
            self.export_cache[key] = next(e for e in asset['exports'] if e['export_index'] == idx)
        return self.export_cache[key]

    def _refs(self, asset_path, value):
        if not isinstance(value, list):
            return []
        return [_ref_index(v) for v in value if isinstance(v, dict) and 'package_index' in v]

    def _command_refs(self, asset_path, export, prop):
        return self._refs(asset_path, props_of(export).get(prop) or [])

    def _asset_root(self, asset_path):
        a = self.assets[asset_path]
        root = self._export(asset_path, a['root_export_index'])
        return self._command_refs(asset_path, root, 'Commands')

    def _resolve_run_script_target(self, asset_path, export):
        props = props_of(export)
        sv = props.get('Script')
        path = None
        if isinstance(sv, dict) and isinstance(sv.get('instanced_struct'), dict):
            path = (sv['instanced_struct'].get('properties') or {}).get('Path')
        if not isinstance(path, str):
            return None, None
        target = path.split('.', 1)[0]
        return path, target

    # ---- start / pump / loop --------------------------------------------
    def start(self, asset_path):
        if self.state != self.STATE_IDLE:
            raise RuntimeError('start requires idle state')
        if asset_path not in self.assets:
            raise KeyError(asset_path)
        self.generation += 1
        self.run_depth += 1
        self.run_stack = [asset_path]
        self.state = self.STATE_ACTIVE
        self.frames = [Frame(asset_path, self._asset_root(asset_path), 0, 'root')]
        self.callbacks = []
        self.current_cmd = None
        self.jump_target = None
        self.status = 'running'
        return self.loop()

    def loop(self):
        if getattr(self, '_in_loop', False):
            self._reenter = True
            return self.status
        self._in_loop = True
        self._reenter = False
        try:
            while True:
                while self.state == self.STATE_ACTIVE:
                    if self.ticks >= self.max_ticks:
                        self.status = 'tick_budget_exceeded'
                        self.state = self.STATE_ABORTING
                        self.stop_run(forced=True)
                        return self.status
                    self.pump()
                if self._reenter and self.state == self.STATE_ACTIVE:
                    self._reenter = False
                    continue
                if self.state == self.STATE_WAITING and self.auto_resume and self.callbacks:
                    cb = self.callbacks.pop()
                    if cb['cmd'].finished == 0 and cb['generation'] == self.generation and cb['sequence'] == self.sequence:
                        cb['cmd'].finished = 1
                        self.state = self.STATE_ACTIVE
                        self.post_exec(cb['cmd'])
                        continue
                    continue
                break
        finally:
            self._in_loop = False
        if self.status == 'running':
            self.status = {self.STATE_STOPPED: 'stopped', self.STATE_ACTIVE: 'running'}.get(self.state, 'stopped')
        return self.status

    def stop_run(self, forced=False):
        if getattr(self, '_stopped', False):
            return
        self._stopped = True
        self.state = self.STATE_STOPPED
        self.current_cmd = None
        self.frames.clear()
        self.callbacks.clear()
        self.jump_target = None
        self.status = 'tick_budget_exceeded' if forced else 'stopped'

    def pump(self):
        # (a) pending callback resume in real VM happens before next command; auto_resume loop handles waiting state.
        if not self.frames:
            self.stop_run()
            return
        frame = self.frames[-1]
        if frame.cursor >= len(frame.commands):
            self.frames.pop()
            if not self.frames:
                self.stop_run()
            return
        idx = frame.commands[frame.cursor]
        frame.cursor += 1
        export = self._export(frame.asset_path, idx)
        cmd = RuntimeCommand(frame.asset_path, idx, export['class_name'], props_of(export))
        self.current_cmd = cmd
        self.last_cmd = cmd
        self.sequence += 1
        cmd.generation = self.generation
        cmd.sequence = self.sequence
        cmd.frame_index = frame.cursor - 1
        cmd.finished = 0
        cmd.wait_flag = 0
        self.nested_frame_pushed = False
        self.dispatched_commands.append(cmd.class_name)
        self.ticks += 1
        if cmd.class_name.startswith(('BP_', 'CBS_Command_', 'BCS_ChobiCommand_')):
            self.events.append({'tick': self.ticks, 'kind': 'command_enter', 'class': cmd.class_name,
                                'asset': cmd.asset_path, 'export_index': cmd.export_index})
        result = self.execute_command(cmd)
        if not result:
            self.post_exec(cmd)
        else:
            if self.nested_frame_pushed:
                self.state = self.STATE_ACTIVE
            else:
                self.state = self.STATE_WAITING
                self.callbacks.append({'cmd': cmd, 'generation': cmd.generation, 'sequence': cmd.sequence})

    def post_exec(self, cmd):
        if cmd is not self.current_cmd:
            return False
        if cmd.generation != self.generation or cmd.sequence != self.sequence:
            return False
        cmd.finished = 1
        self.current_cmd = None
        self.state = self.STATE_ACTIVE
        if self.jump_target is not None:
            target = self.jump_target
            self.jump_target = None
            if not self.jump_handler(target):
                return False
        return True

    def jump_register(self, cmd):
        """0x14448aa80(ctx, cmd): write ctx+0xb8 only when the four guards pass."""
        if self.current_cmd is not cmd:
            return False
        if cmd.generation != self.generation:
            return False
        if self.state in (self.STATE_ABORTING, self.STATE_STOPPED):
            return False
        if cmd.sequence != self.sequence:
            return False
        self.jump_target = cmd
        return True

    def jump_handler(self, cmd):
        # Original 0x144488c50 clears ctx+0xb8 before validating; the TargetPath
        # relocation below is a host abstraction of the FName destination lookup.
        self.jump_target = None
        if cmd.generation != self.generation or self.state in (self.STATE_ABORTING, self.STATE_STOPPED):
            return False
        props = cmd.properties
        target_path = props.get('TargetPath') or []
        if not target_path:
            return False
        target_index = target_path[0].get('Index')
        asset = self.assets[cmd.asset_path]
        order = asset.get('execution_order_export_indices') or []
        if target_index is None or target_index < 0 or target_index >= len(order):
            return False
        target_export = order[target_index]
        # Observed TargetPath entries all have Section='None' and select a top-level
        # command in the current source script; jump relocates to that root frame.
        root_cmds = self._asset_root(cmd.asset_path)
        try:
            pos = root_cmds.index(target_export)
        except ValueError:
            return False
        self.frames = [Frame(cmd.asset_path, root_cmds, pos, 'jump_target')]
        self.callbacks.clear()
        self.state = self.STATE_ACTIVE
        return True

    def abort(self):
        if self.state in (self.STATE_IDLE, self.STATE_ABORTING, self.STATE_STOPPED):
            return False
        self.generation += 1
        self.state = self.STATE_ABORTING
        self.jump_target = None
        self.stop_run()
        return True

    # ---- conditions ------------------------------------------------------
    def compare_op(self, op, a, b):
        op = int(op)
        return {0: a == b, 1: a != b, 2: a < b, 3: a <= b, 4: a > b, 5: a >= b}.get(op, False)

    def eval_condition_export(self, asset_path, idx):
        export = self._export(asset_path, idx)
        cls = export['class_name']
        self.dispatched_conditions.append(cls)
        self.ticks += 1
        if self.condition_resolver is not None:
            override = self.condition_resolver(cls, export, self)
            if override is not None:
                raw = bool(override)
                return raw, export
        raw = self.eval_condition_raw(cls, props_of(export))
        bneg = bool(props_of(export).get('bNegate', False))
        return (raw ^ bneg), export

    def eval_condition_raw(self, cls, props):
        if cls == 'CBS_Condition_Bool':
            return bool(props.get('Value', props.get('bValue', False)))
        if cls == 'CBS_Condition_ArgBool':
            key = props.get('Key', '')
            if self.args is None:
                return self.condition_policy == 'all_true'
            return bool((self.args.get(key) if isinstance(self.args, dict) else None) is True)
        if cls == 'CBS_Condition_ArgInt':
            key = props.get('Key', '')
            if self.args is None:
                return self.condition_policy == 'all_true'
            actual = (self.args or {}).get(key, 0)
            return self.compare_op(props.get('Op', 0), actual, props.get('Value', 0))
        if cls == 'CBS_Condition_ResultIndex':
            return self.compare_op(props.get('Op', 0), self.result_index, props.get('Value', 1))
        if cls == 'CBS_Condition_ResultTag':
            actual = self.result_tag
            expected = props.get('Tag', props.get('Value', 'None'))
            eq = str(actual) == str(expected)
            return eq
        if cls == 'CBS_Condition_ArgTag':
            key = props.get('Key', '')
            if self.args is None:
                return self.condition_policy == 'all_true'
            value = (self.args or {}).get(key)
            expected = props.get('Tag', props.get('Value', 'None'))
            if value is None:
                # recovered note: absent tag returns inverted bool (!equal)
                return not (str(expected) == 'None')
            return str(value) == str(expected)
        if cls == 'CBS_Condition_Random':
            prob = _f32(float(props.get('Probability', props.get('Value', 0.5))))
            # 0x14448f6a0: movss xmm1,[rbx+0x38]; minss 1.0f; maxss 0.0f;
            # comiss prob, roll; seta => prob > roll (strict, float32).
            if not (prob < 1.0):
                prob = 1.0
            if not (prob > 0.0):
                prob = 0.0
            prob = _f32(prob)
            roll = self._rand_roll()
            return prob > roll
        if cls == 'BCS_ChobiCondition_DemoBuild':
            return False
        if self.bcs_condition_resolver is not None:
            override = self.bcs_condition_resolver(cls, props, self)
            if override is not None:
                return bool(override)
        if self.condition_policy in ('all_true', 'true'):
            return True
        return False

    def eval_condition_refs(self, asset_path, refs):
        for idx in refs:
            val, _ = self.eval_condition_export(asset_path, idx)
            if not val:
                return False
        return True

    def cond_array(self, asset_path, refs):
        """0x1444afbb0 cond_array: empty array false; evaluates every entry (no early exit)."""
        if not refs:
            return False
        all_true = True
        for idx in refs:
            val, _ = self.eval_condition_export(asset_path, idx)
            if not val:
                all_true = False
        return all_true

    def switch_case_match(self, asset_path, case_export_index):
        """0x14448e290: out=1 init; per slot eval/null-true then single guard; abort returns (0,out untouched=1); false sets out=0 and returns (1,false); empty returns (1,true) no guard."""
        gen = self.generation
        matched = True
        export = self._export(asset_path, case_export_index)
        cond_refs = self._command_refs(asset_path, export, 'Conditions')
        for idx in cond_refs:
            try:
                self._export(asset_path, idx)
                slot_val, _ = self.eval_condition_export(asset_path, idx)
            except StopIteration:
                slot_val = True
            if self.generation != gen or self.state in (self.STATE_ABORTING, self.STATE_STOPPED):
                return 0, matched
            if not slot_val:
                return 1, False
        return 1, matched

    # ---- command execution ----------------------------------------------
    def execute_command(self, cmd):
        cls = cmd.class_name
        if cls.startswith('CBS_Condition_') or cls.startswith('BCS_ChobiCondition_'):
            raise RuntimeError(f'condition used as command: {cls}')
        handler = self.recovered['commands'].get(cls)
        if handler is None:
            self.error = f'unknown class {cls}'
            raise RuntimeError(self.error)
        if cls == 'CBS_Command_If':
            return self._exec_if(cmd)
        if cls == 'CBS_Command_Switch':
            return self._exec_switch(cmd)
        if cls == 'CBS_Command_Case':
            return self._push_property(cmd, 'Commands')
        if cls == 'CBS_Command_Weight':
            return self._push_property(cmd, 'Commands')
        if cls == 'CBS_Command_Random':
            return self._exec_random(cmd)
        if cls == 'CBS_Command_RunScript':
            return self._exec_run_script(cmd)
        if cls == 'CBS_Command_Jump':
            self.jump_register(cmd)
            return False
        if cls in ('CBS_Command_Comment', 'CBS_Command_Label', 'CBS_Command_Log'):
            return False
        if cls == 'CBS_Command_Wait':
            return self._exec_wait(cmd)
        if cls == 'CBS_Command_Dialogue':
            return self._default_native_outcome(cmd)
        if cls == 'CBS_Command_CallFunction':
            return self._exec_call_function(cmd)
        if cls.startswith('BP_'):
            bpr = handler.get('bp_resolved') or {}
            self.bp_executions.append({
                'class': cls, 'asset': cmd.asset_path, 'export_index': cmd.export_index,
                'entry_offset': bpr.get('entry_offset'), 'steps': len(bpr.get('steps') or []),
                'program': bpr.get('summary'),
            })
            return True  # base slot84 thunk 0x144486700 returns 1 after BP event dispatch
        return self._default_native_outcome(cmd)

    def _default_native_outcome(self, cmd):
        cls = cmd.class_name
        sem = self.recovered['commands'][cls]['semantics']
        rc = sem.get('return_contract') or {}
        if self.native_yield_policy == 'yield':
            return True
        if self.native_yield_policy == 'complete':
            return False
        if cls == 'CBS_Command_Dialogue':
            return True
        if cls == 'BCS_ChobiCommand_Dialogue' or cls in ('BCS_ChobiCommand_DialogueNoVoice', 'BCS_ChobiCommand_VoiceSyncDialogue'):
            return True
        if cls in ('BCS_ChobiCommand_AcceptDialogue', 'BCS_ChobiCommand_ChoiceDialogue',
                   'BCS_ChobiCommand_WaitChoice', 'BCS_ChobiCommand_WaitChoiceWithHelp',
                   'BCS_ChobiCommand_WaitNext'):
            return True
        k = rc.get('class')
        if k == 'returns_false':
            return False
        if k == 'returns_true':
            return True
        # dynamic / true-and-false: structural evaluator chooses yield, then auto-resumes via callback.
        return True

    def _exec_wait(self, cmd):
        # 0x14448f1f0 loads float32 Seconds (+0x80) and calls wait_helper
        # 0x144486710; AL=1 after the call.
        seconds = _f32(float(cmd.properties.get('Seconds', 0.0)))
        cmd.wait_flag = 1
        cmd.wait_seconds = seconds
        # wait_helper: cmd_init clears cmd+0x4d, then sets it to 1; ctx+0x135
        # aborting forces delay 0; timer manager present -> callback 0x144486980
        # scheduled, absent -> 0x28B fallback allocation with callback 0x144486cf0.
        cmd.wait_flag = 1
        aborted = self.state in (self.STATE_ABORTING, self.STATE_STOPPED)
        cmd.wait_aborted = aborted
        delay = 0.0 if aborted else seconds
        if not self.wait_timer_manager_available:
            delay = max(delay, 0.0)
            cmd.wait_timer_allocated = True
        else:
            cmd.wait_timer_allocated = False
        cmd.wait_delay_seconds = _f32(delay)
        cmd.wait_callback_registered = True
        return True

    def _exec_call_function(self, cmd):
        # Recovered 0x14448da90: resolves active context (0x144486a90), target
        # object, UFunction by name, converts Args (0x14448d3f0), calls
        # ProcessEvent (vtable +0x250), destroys params (+0x138), returns AL=0.
        fn = cmd.properties.get('FunctionName', '')
        args = cmd.properties.get('Args') or []
        env = None
        if self.call_function_env is not None:
            env = self.call_function_env(fn, args, self) or {}
        result = {
            'execute_return': 0,
            'function_name_nonzero': bool(fn),
            'active_context_resolved': bool(env.get('active_context_resolved', True)) if env else True,
            'target_object_resolved': bool(env.get('target_object_resolved', True)) if env else True,
            'function_found': bool(env.get('function_found', True)) if env else True,
            'arg_count': len(args),
            'process_event_invoked': bool(env.get('function_found', True)) if env else bool(fn),
            'function_name': fn,
        }
        self.last_call_function_result = result
        self.events.append({'tick': self.ticks, 'kind': 'call_function', 'function': fn,
                            'args_count': len(args)})
        return False

    def _push_property(self, cmd, prop, kind='nested'):
        refs = self._command_refs(cmd.asset_path, self._export(cmd.asset_path, cmd.export_index), prop)
        self.frames.append(Frame(cmd.asset_path, refs, 0, kind))
        self.nested_frame_pushed = True
        return True

    def _exec_if(self, cmd):
        export = self._export(cmd.asset_path, cmd.export_index)
        cond_refs = self._command_refs(cmd.asset_path, export, 'Conditions')
        gen = self.generation
        if len(cond_refs) == 0:
            matched = True  # recovered If note: empty conditions evaluate true
        else:
            matched = True
            for idx in cond_refs:
                val, _ = self.eval_condition_export(cmd.asset_path, idx)
                if not val:
                    matched = False
                    break
                if self.generation != gen or self.state in (self.STATE_ABORTING, self.STATE_STOPPED):
                    return True
        if self.generation != gen or self.state in (self.STATE_ABORTING, self.STATE_STOPPED):
            return True
        prop = 'ThenCommands' if matched else 'ElseCommands'
        return self._push_property(cmd, prop, 'if_then' if matched else 'if_else')

    def _exec_switch(self, cmd):
        export = self._export(cmd.asset_path, cmd.export_index)
        case_refs = self._command_refs(cmd.asset_path, export, 'Cases')
        for case_idx in case_refs:
            ret, matched = self.switch_case_match(cmd.asset_path, case_idx)
            if ret == 0:
                return True  # abort -> handler returns 1 without pushing
            if matched:
                cmd.selected_case = [case_idx]
                self.frames.append(Frame(cmd.asset_path, [case_idx], 0, 'selected_case'))
                self.nested_frame_pushed = True
                return True
        return False

    def _exec_random(self, cmd):
        export = self._export(cmd.asset_path, cmd.export_index)
        cand_refs = self._command_refs(cmd.asset_path, export, 'Candidates')
        weights = []
        for cand in cand_refs:
            try:
                ref_export = self._export(cmd.asset_path, cand)
            except StopIteration:
                weights.append(0.0)  # null candidate pointer -> weight 0.0f
                continue
            w = props_of(ref_export).get('Weight', 1.0)
            try:
                w = _f32(float(w))
            except (TypeError, ValueError):
                w = 0.0
            if w != w:  # NaN skipped by comiss/jbe
                w = 0.0
            weights.append(w)
        # 0x14448e7e8: rand() is consumed once after the weight array is
        # built and BEFORE the sum/validation loop; failing Randoms still
        # advance the RNG.
        roll = self._rand_roll()
        total = 0.0
        last_positive = None
        for i, w in enumerate(weights):
            if not (w > 0.0) or w in (float('inf'), float('-inf')):
                continue
            total += float(w)
            last_positive = i
        if not (total > 0.0) or last_positive is None:
            return False
        threshold = roll * total
        pick = None
        cumulative = 0.0
        for i, w in enumerate(weights):
            if not (w > 0.0) or w in (float('inf'), float('-inf')):
                continue
            cumulative += float(w)
            if cumulative > threshold:
                pick = i
                break
        if pick is None:
            pick = last_positive
        chosen = cand_refs[pick]
        try:
            self._export(cmd.asset_path, chosen)
        except StopIteration:
            return False
        cmd.selected_candidate = [chosen]
        self.frames.append(Frame(cmd.asset_path, [chosen], 0, 'selected_candidate'))
        self.nested_frame_pushed = True
        return True

    def _exec_run_script(self, cmd):
        path, target = self._resolve_run_script_target(cmd.asset_path, self._export(cmd.asset_path, cmd.export_index))
        chain = [f.asset_path for f in self.frames]
        if target is None or target not in self.assets:
            self.diagnostics.append({
                'tick': self.ticks, 'command': 'CBS_Command_RunScript', 'source_asset': cmd.asset_path,
                'export_index': cmd.export_index, 'target_path': path, 'target_asset': target,
                'reason': 'the script asset could not be resolved', 'string_va': '0x14756c310',
                'return': 0, 'frame_pushed': False,
            })
            return False
        # 0x144487d30 compiled-cache check runs before the call-chain walk:
        # state 4 = compiled; <=0 never compiled; >0 != 4 stale.
        if self.script_compile_state is not None:
            compile_state = self.script_compile_state(target)
        else:
            compile_state = 4
        if compile_state != 4:
            detail = ('The script has never been compiled' if compile_state <= 0
                      else 'The compiled command cache is stale')
            self.diagnostics.append({
                'tick': self.ticks, 'command': 'CBS_Command_RunScript', 'source_asset': cmd.asset_path,
                'export_index': cmd.export_index, 'target_path': path, 'target_asset': target,
                'reason': 'the target script is not compiled: ' + detail,
                'string_va': '0x14756c360', 'return': 0, 'frame_pushed': False,
            })
            return False
        if target in chain:
            msg = ('the target script is the one that started this run'
                   if chain and target == chain[0]
                   else 'the target script is already running further up the call chain')
            self.diagnostics.append({
                'tick': self.ticks, 'command': 'CBS_Command_RunScript', 'source_asset': cmd.asset_path,
                'export_index': cmd.export_index, 'target_path': path, 'target_asset': target,
                'reason': msg, 'string_va': '0x14756c430' if (chain and target == chain[0]) else '0x14756c3b0',
                'return': 0, 'frame_pushed': False,
            })
            return False
        # Depth limit [settings+0x118]+0xa8 at 0x14448ed83; negative clamped to 0
        # (cmovs r8d,r12d 0x14448ed8d); reject when nested depth >= limit.
        depth_limit = max(0, int(self.nested_script_depth_limit))
        nested_depth = sum(1 for a in chain[1:] if a != chain[0]) if chain else 0
        if nested_depth >= depth_limit:
            self.diagnostics.append({
                'tick': self.ticks, 'command': 'CBS_Command_RunScript', 'source_asset': cmd.asset_path,
                'export_index': cmd.export_index, 'target_path': path, 'target_asset': target,
                'reason': 'the nested script depth limit of %d was reached' % depth_limit,
                'string_va': '0x14756c4a0', 'return': 0, 'frame_pushed': False,
            })
            return False
        # success: copies target root command array into SubCommands, pushes frame; version/timestamp metadata
        sub = self._asset_root(target)
        cmd.sub_commands = list(sub)
        cmd.runtime.update({'version': self._source_version(target), 'ctx_bound': True})
        self.frames.append(Frame(target, list(sub), 0, 'run_script'))
        self.nested_frame_pushed = True
        self.run_stack = chain + [target]
        self.events.append({'tick': self.ticks, 'kind': 'run_script', 'source_asset': cmd.asset_path,
                            'export_index': cmd.export_index, 'target_asset': target, 'frame_pushed': True})
        return True

    def _source_version(self, asset_path):
        asset = self.assets[asset_path]
        root = self._export(asset_path, asset['root_export_index'])
        props = props_of(root)
        f = props.get('Fingerprint')
        return f.get('CompilerVersion') if isinstance(f, dict) else None
