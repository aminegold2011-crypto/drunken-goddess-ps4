#!/usr/bin/env python3
"""Independent counterexample tests for task fix04 (agent-39).

These tests target the Python recovered reference VM
(tools/gameplay/eventscript_vm_reference.py) of any checked-out tree, selected
with --target-root or FIX04_TARGET_ROOT (default: this repository). Each test
asserts an original-exe behavior established by
tools/gameplay/probe_fix04_agent39.py:

  * P02C-01 cond_array evaluates every entry (no early exit) and handles empty,
  * P02C-02 switch_case_match: out=1 init, per-slot guard AFTER cond_wrap, abort
    keeps out/matched=1 and returns 0, false clears out and returns 1, empty
    returns (1, true) with no guard,
  * P02C-02 switch abort propagates to execute handler (returns 1, no push),
  * P02C-05 Wait loads float32 Seconds, abort state forces delay 0, timer
    manager null fallback allocates and clamps negative delay to 0,
  * P02C-06 Jump registers ctx+0xb8 only after all four guards; jump_handler
    clears the pending target before validating,
  * P02C-07 Random: float32 roll reaches exactly 1.0 at r=32767 (trailing
    sub-ulp weight selects last positive), null candidate weight 0 with no
    error, rand() drawn once BEFORE validation (failing random advances RNG),
  * P02C-07b CBS_Condition_Random strict float32 prob > roll (1.0@32767 false,
    0.5@16384 false),
  * P02C-08 RunScript default MaxNestedScriptDepth=8, boundary allow 7/reject
    8, negative limit clamps to 0, not-compiled reason/VA, recursion VAs,
  * P02C-09 CallFunction returns False, records last_call_function_result and
    honors the call_function_env hook.

Run:
  python tests/gameplay/test_fix04_agent39_counterexamples.py \
      --target-root C:\\path\\to\\tree [-v]

On the pre-fix baseline (a520f1f1) the tests fail; on a correct fix04 tree all
tests pass. No files in the target tree are modified.
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import os
import struct
import sys
import unittest
from pathlib import Path

# --------------------------------------------------------------- arg parsing
def _extract_target_root(argv):
    root = os.environ.get('FIX04_TARGET_ROOT')
    rest = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == '--target-root' and i + 1 < len(argv):
            root = argv[i + 1]
            i += 2
            continue
        if arg.startswith('--target-root='):
            root = arg.split('=', 1)[1]
            i += 1
            continue
        rest.append(arg)
        i += 1
    return root, rest


_TARGET_ARG, _REST_ARGV = _extract_target_root(sys.argv[1:])
TARGET_ROOT = (Path(_TARGET_ARG).resolve() if _TARGET_ARG
               else Path(__file__).resolve().parents[2])


def _load_reference_module():
    path = TARGET_ROOT / 'tools' / 'gameplay' / 'eventscript_vm_reference.py'
    spec = importlib.util.spec_from_file_location(
        'fix04_target_eventscript_vm_reference', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


REF = _load_reference_module()
PARAMS = set(inspect.signature(REF.EventScriptReferenceVM.__init__).parameters)
with open(TARGET_ROOT / 'analysis' / 'gameplay' /
          'eventscript_vm_recovered.json', encoding='utf-8') as _f:
    RECOVERED = json.load(_f)
with open(TARGET_ROOT / 'analysis' / 'gameplay' /
          'event_scripts_decoded.json', encoding='utf-8') as _f:
    DECODED = json.load(_f)


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


# ---------------------------------------------------------------- fixtures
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
    exports = [dict(e) for e in exports]
    root_idx = max([e['export_index'] for e in exports] or [-1]) + 1
    root = synthetic_export(root_idx, 'CBS_ScriptAsset', {
        'Commands': [ref(i) for i in root_cmds],
        'Fingerprint': {'CompilerVersion': 4},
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


def make_vm(assets, *, rng=None, rand_source=None, **kwargs):
    decoded = {'schema': DECODED.get('schema'), 'assets': list(assets)}
    kws = {k: v for k, v in kwargs.items() if k in PARAMS}
    if 'rand_source' in PARAMS:
        if rand_source is not None:
            kws['rand_source'] = rand_source
        elif rng is not None:
            kws['rand_source'] = rng if callable(rng) else (lambda: rng)
    elif 'rng_int' in PARAMS and rng is not None and not callable(rng):
        kws['rng_int'] = rng
    return REF.EventScriptReferenceVM(RECOVERED, decoded, **kws)


def prepare(vm, asset_path):
    vm.generation += 1
    vm.run_depth += 1
    vm.run_stack = [asset_path]
    vm.state = vm.STATE_ACTIVE
    vm.frames = [REF.Frame(asset_path, vm._asset_root(asset_path), 0, 'root')]
    vm.callbacks = []
    vm.current_cmd = None
    vm.jump_target = None
    vm.status = 'running'


def make_cmd(vm, asset_path, export_index):
    export = vm._export(asset_path, export_index)
    return REF.RuntimeCommand(asset_path, export_index, export['class_name'],
                              REF.props_of(export))


def run_script_export(idx, target_path):
    return synthetic_export(idx, 'CBS_Command_RunScript', {
        'Script': {'instanced_struct': {'properties': {'Path': target_path}}},
    })


# ====================================================================== tests
class CondArrayTests(unittest.TestCase):
    def _asset(self, values):
        exports = [synthetic_export(i, 'CBS_Condition_Bool', {'Value': v})
                   for i, v in enumerate(values)]
        return synthetic_asset('SYN/fix04/cond_array', exports, [])

    def test_evaluates_all_entries_false_first(self):
        asset = self._asset([False, True, False])
        vm = make_vm([asset])
        self.assertIs(vm.cond_array('SYN/fix04/cond_array', [0, 1, 2]), False)
        self.assertEqual(len(vm.dispatched_conditions), 3,
                         'cond_array must evaluate every entry; original '
                         '0x1444afbb0 has no early exit')

    def test_evaluates_all_entries_all_true(self):
        asset = self._asset([True, True, True])
        vm = make_vm([asset])
        self.assertIs(vm.cond_array('SYN/fix04/cond_array', [0, 1, 2]), True)
        self.assertEqual(len(vm.dispatched_conditions), 3)

    def test_empty_array_returns_false(self):
        asset = self._asset([True])
        vm = make_vm([asset])
        self.assertIs(vm.cond_array('SYN/fix04/cond_array', []), False)
        self.assertEqual(len(vm.dispatched_conditions), 0)


class SwitchCaseMatchTests(unittest.TestCase):
    def _asset(self, cond_refs, values):
        exports = [synthetic_export(0, 'CBS_Command_Case', {
            'Conditions': [ref(i) for i in cond_refs]})]
        for i, value in enumerate(values, start=1):
            exports.append(synthetic_export(
                i, 'CBS_Condition_Bool', {'Value': value}))
        return synthetic_asset('SYN/fix04/switch', exports, [])

    def test_abort_after_condition_eval_returns_0_matched_true(self):
        asset = self._asset([1], [True])
        calls = []

        def resolver(cls, export, vmo):
            calls.append(cls)
            # Abort during the condition evaluation (generation changes) while
            # the wrapped condition would have returned true.
            vmo.generation += 1
            return True

        vm = make_vm([asset], condition_resolver=resolver)
        prepare(vm, 'SYN/fix04/switch')
        ret, matched = vm.switch_case_match('SYN/fix04/switch', 0)
        self.assertEqual(calls, ['CBS_Condition_Bool'],
                         'cond_wrap must run before the generation/state guard')
        self.assertEqual((ret, matched), (0, True),
                         'abort returns AL=0 and leaves out byte untouched at 1')

    def test_abort_state_after_false_condition_keeps_out(self):
        asset = self._asset([1], [True])

        def resolver(cls, export, vmo):
            vmo.state = vmo.STATE_ABORTING
            return False

        vm = make_vm([asset], condition_resolver=resolver)
        prepare(vm, 'SYN/fix04/switch')
        ret, matched = vm.switch_case_match('SYN/fix04/switch', 0)
        self.assertEqual((ret, matched), (0, True),
                         'guard runs before the false slot clears out')

    def test_false_condition_clears_out_and_returns_1(self):
        asset = self._asset([1, 2], [True, False])
        vm = make_vm([asset])
        prepare(vm, 'SYN/fix04/switch')
        self.assertEqual(vm.switch_case_match('SYN/fix04/switch', 0),
                         (1, False))

    def test_true_condition_returns_match(self):
        asset = self._asset([1, 2], [True, True])
        vm = make_vm([asset])
        prepare(vm, 'SYN/fix04/switch')
        self.assertEqual(vm.switch_case_match('SYN/fix04/switch', 0),
                         (1, True))

    def test_empty_conditions_returns_1_true(self):
        asset = self._asset([], [])
        vm = make_vm([asset])
        prepare(vm, 'SYN/fix04/switch')
        self.assertEqual(vm.switch_case_match('SYN/fix04/switch', 0),
                         (1, True))

    def test_switch_handler_abort_returns_true_without_push(self):
        exports = [
            synthetic_export(0, 'CBS_Command_Switch', {
                'Cases': [ref(1)]}),
            synthetic_export(1, 'CBS_Command_Case', {
                'Conditions': [ref(2)]}),
            synthetic_export(2, 'CBS_Condition_Bool', {'Value': True}),
        ]
        asset = synthetic_asset('SYN/fix04/switch_exec', exports, [0])

        def resolver(cls, export, vmo):
            vmo.generation += 1
            return True

        vm = make_vm([asset], condition_resolver=resolver)
        prepare(vm, 'SYN/fix04/switch_exec')
        cmd = make_cmd(vm, 'SYN/fix04/switch_exec', 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, True)
        self.assertFalse(vm.nested_frame_pushed)
        self.assertEqual(len(vm.frames), 1)
        self.assertEqual(cmd.selected_case, [])


class WaitTests(unittest.TestCase):
    def _asset(self, seconds):
        return synthetic_asset('SYN/fix04/wait', [
            synthetic_export(0, 'CBS_Command_Wait', {'Seconds': seconds}),
        ], [0])

    def test_seconds_is_float32_and_fields_present(self):
        asset = self._asset(0.1)
        vm = make_vm([asset])
        prepare(vm, 'SYN/fix04/wait')
        cmd = make_cmd(vm, 'SYN/fix04/wait', 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, True)
        self.assertEqual(cmd.wait_flag, 1)
        self.assertEqual(cmd.wait_seconds, f32(0.1),
                         'Seconds must be truncated to native float32')
        self.assertNotEqual(cmd.wait_seconds, 0.1)
        self.assertEqual(getattr(cmd, 'wait_delay_seconds', 'MISSING'),
                         f32(0.1))
        self.assertIs(getattr(cmd, 'wait_aborted', 'MISSING'), False)
        self.assertIs(getattr(cmd, 'wait_timer_allocated', 'MISSING'),
                      False)
        self.assertIs(getattr(cmd, 'wait_callback_registered', 'MISSING'),
                      True)

    def test_aborting_state_forces_delay_zero(self):
        asset = self._asset(2.5)
        vm = make_vm([asset])
        prepare(vm, 'SYN/fix04/wait')
        vm.state = vm.STATE_ABORTING
        cmd = make_cmd(vm, 'SYN/fix04/wait', 0)
        vm.execute_command(cmd)
        self.assertEqual(cmd.wait_seconds, f32(2.5))
        self.assertIs(getattr(cmd, 'wait_aborted', 'MISSING'), True)
        self.assertEqual(getattr(cmd, 'wait_delay_seconds', 'MISSING'), 0.0)

    def test_null_timer_manager_fallback_clamps_negative_delay(self):
        asset = self._asset(-3.0)
        vm = make_vm([asset], wait_timer_manager_available=False)
        prepare(vm, 'SYN/fix04/wait')
        cmd = make_cmd(vm, 'SYN/fix04/wait', 0)
        vm.execute_command(cmd)
        self.assertEqual(cmd.wait_seconds, -3.0)
        self.assertIs(getattr(cmd, 'wait_timer_allocated', 'MISSING'), True)
        self.assertEqual(getattr(cmd, 'wait_delay_seconds', 'MISSING'), 0.0)
        self.assertIs(getattr(cmd, 'wait_callback_registered', 'MISSING'),
                      True)

    def test_null_timer_manager_positive_delay(self):
        asset = self._asset(1.25)
        vm = make_vm([asset], wait_timer_manager_available=False)
        prepare(vm, 'SYN/fix04/wait')
        cmd = make_cmd(vm, 'SYN/fix04/wait', 0)
        vm.execute_command(cmd)
        self.assertIs(getattr(cmd, 'wait_timer_allocated', 'MISSING'), True)
        self.assertEqual(getattr(cmd, 'wait_delay_seconds', 'MISSING'),
                         f32(1.25))


class JumpTests(unittest.TestCase):
    def _asset(self):
        exports = [
            synthetic_export(0, 'CBS_Command_Jump', {
                'TargetPath': [{'Section': 'None', 'Index': 1}]}),
            synthetic_export(1, 'CBS_Command_Comment'),
        ]
        return synthetic_asset('SYN/fix04/jump', exports, [0, 1],
                               execution_order=[0, 1])

    def test_jump_register_requires_all_four_guards(self):
        self.assertIn('jump_register', dir(REF.EventScriptReferenceVM),
                      'reference VM must model jump_register 0x14448aa80')
        asset = self._asset()
        path = 'SYN/fix04/jump'

        def fresh():
            vm = make_vm([asset])
            prepare(vm, path)
            vm.sequence = 1
            cmd = make_cmd(vm, path, 0)
            cmd.generation = vm.generation
            cmd.sequence = vm.sequence
            vm.current_cmd = cmd
            return vm, cmd

        vm, cmd = fresh()
        self.assertIs(vm.jump_register(cmd), True)
        self.assertIs(vm.jump_target, cmd)

        # Guard 1: ctx+0xc8 == cmd (current executing command).
        vm, cmd = fresh()
        vm.current_cmd = None
        self.assertIs(vm.jump_register(cmd), False)
        self.assertIsNone(vm.jump_target)

        # Guard 2: generation [ctx+0x114] == [cmd+0x40].
        vm, cmd = fresh()
        cmd.generation += 1
        self.assertIs(vm.jump_register(cmd), False)
        self.assertIsNone(vm.jump_target)

        # Guard 3: state not 3 (aborting) / 4 (stopped).
        for state in (vm.STATE_ABORTING, vm.STATE_STOPPED):
            vm, cmd = fresh()
            vm.state = state
            self.assertIs(vm.jump_register(cmd), False)
            self.assertIsNone(vm.jump_target)

        # Guard 4: ctx+0x118 == cmd+0x44 (per-dispatch sequence).
        vm, cmd = fresh()
        cmd.sequence += 1
        self.assertIs(vm.jump_register(cmd), False)
        self.assertIsNone(vm.jump_target)

    def test_jump_handler_clears_pending_target_before_validation(self):
        asset = self._asset()
        path = 'SYN/fix04/jump'
        vm = make_vm([asset])
        prepare(vm, path)
        cmd = make_cmd(vm, path, 0)
        cmd.generation = vm.generation + 1
        vm.jump_target = cmd
        self.assertIs(vm.jump_handler(cmd), False)
        self.assertIsNone(vm.jump_target,
                          '0x144488c8d clears ctx+0xb8 before validating')

    def test_start_jump_relocates_root_cursor(self):
        asset = self._asset()
        path = 'SYN/fix04/jump'
        vm = make_vm([asset])
        status = vm.start(path)
        self.assertEqual(status, 'stopped')
        self.assertEqual(vm.dispatched_commands,
                         ['CBS_Command_Jump', 'CBS_Command_Comment'])
        self.assertEqual(vm.ticks, 2)


class RandomTests(unittest.TestCase):
    def _random_asset(self, path, specs):
        """specs: list of None (null candidate) or (weight, extra_props)."""
        exports = [synthetic_export(0, 'CBS_Command_Random', {})]
        cand_refs = []
        for spec in specs:
            if spec is None:
                # Keep package_index slot pointing at an export that does not
                # exist (null candidate pointer after resolution).
                cand_refs.append({'package_index': 900, 'name': 'Null'})
                continue
            weight, extra = spec
            ci = len(exports)
            cand = synthetic_export(ci, 'CBS_Command_Weight', {
                'Weight': weight, 'Commands': []})
            for k, v in (extra or {}).items():
                cand['properties'].append(prop(k, v))
            exports.append(cand)
            cand_refs.append(ref(ci))
        exports[0]['properties'] = [prop('Candidates', cand_refs)]
        return synthetic_asset(path, exports, [0]), cand_refs

    def test_roll_32767_float32_is_one_selects_trailing_tiny_weight(self):
        # weights 1.0 and 1e-10: double roll 0.9999999990686774 picks the first
        # candidate; float32 roll == 1.0 makes threshold == total so the strict
        # `cumulative > threshold` loop finishes and falls back to last
        # positive candidate (index 1).
        path = 'SYN/fix04/random_roll'
        asset, cand_refs = self._random_asset(path, [
            (1.0, None), (1e-10, None)])
        # Export 0 = Random, export 1 = first weight, export 2 = second.
        vm = make_vm([asset], rng=32767)
        prepare(vm, path)
        cmd = make_cmd(vm, path, 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, True)
        self.assertEqual(cmd.selected_candidate, [2])
        # Also require exact float32 roll helper when the module exposes it.
        if hasattr(REF, 'rand_roll_unit'):
            self.assertEqual(REF.rand_roll_unit(32767), 1.0)

    def test_null_candidate_weight_zero_no_error(self):
        path = 'SYN/fix04/random_null'
        asset, cand_refs = self._random_asset(path, [
            None, (0.5, None), (1.5, None)])
        # Export 0 = Random, export 1 = weight 0.5 (null slot has no export).
        vm = make_vm([asset], rng=0)
        prepare(vm, path)
        cmd = make_cmd(vm, path, 0)
        try:
            ret = vm.execute_command(cmd)
        except StopIteration:
            self.fail('null candidate must have weight 0.0f, not raise')
        self.assertIs(ret, True)
        self.assertEqual(cmd.selected_candidate, [1])

    def test_rand_drawn_once_before_validation_on_failure(self):
        self.assertIn('rand_source', PARAMS,
                      'reference VM must accept a rand_source callable to '
                      'prove rand() ordering')
        path = 'SYN/fix04/random_fail'
        asset, _ = self._random_asset(path, [(0.0, None), (-1.0, None)])
        draws = []

        def rand_source():
            draws.append(1)
            return 0

        vm = make_vm([asset], rand_source=rand_source)
        prepare(vm, path)
        cmd = make_cmd(vm, path, 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, False)
        self.assertEqual(len(draws), 1,
                         'rand() 0x14448e7e8 runs before the sum/validation '
                         'loop; failing Randoms still consume one draw')

    def test_nonfinite_weights_skipped(self):
        path = 'SYN/fix04/random_nonfinite'
        asset, cand_refs = self._random_asset(path, [
            (float('inf'), None), (2.0, None), (float('nan'), None)])
        # Export 0 = Random, 1 = inf (skipped), 2 = 2.0 (only positive), 3 = NaN.
        draws = []
        vm = make_vm([asset], rand_source=lambda: (draws.append(1), 0)[1])
        prepare(vm, path)
        cmd = make_cmd(vm, path, 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, True)
        self.assertEqual(cmd.selected_candidate, [2])
        self.assertEqual(len(draws), 1)


class ConditionRandomTests(unittest.TestCase):
    def _asset(self, probability):
        return synthetic_asset('SYN/fix04/cond_random', [
            synthetic_export(0, 'CBS_Condition_Random',
                             {'Probability': probability}),
        ], [])

    def test_probability_one_at_32767_is_false(self):
        asset = self._asset(1.0)
        vm = make_vm([asset], rng=32767)
        val, _ = vm.eval_condition_export('SYN/fix04/cond_random', 0)
        self.assertIs(val, False,
                      'float32 roll at 32767 == 1.0, strict prob > roll is '
                      'false even at Probability=1.0')

    def test_probability_half_at_16384_is_false(self):
        asset = self._asset(0.5)
        vm = make_vm([asset], rng=16384)
        val, _ = vm.eval_condition_export('SYN/fix04/cond_random', 0)
        self.assertIs(val, False,
                      'roll(16384)=0.5000152587890625 > 0.5')

    def test_probability_half_at_zero_is_true(self):
        asset = self._asset(0.5)
        vm = make_vm([asset], rng=0)
        val, _ = vm.eval_condition_export('SYN/fix04/cond_random', 0)
        self.assertIs(val, True)


class RunScriptTests(unittest.TestCase):
    SRC = '/Game/Bacchus/EventScript/SYN/FIX04_RS_SRC'
    TGT = '/Game/Bacchus/EventScript/SYN/FIX04_RS_TGT'

    def _assets(self):
        src = synthetic_asset(self.SRC, [
            run_script_export(0, self.TGT + '.FIX04_RS_TGT')], [0])
        tgt = synthetic_asset(self.TGT, [
            synthetic_export(0, 'CBS_Command_Comment')], [0])
        return src, tgt

    def _vm_with_chain(self, nested, **kwargs):
        src, tgt = self._assets()
        vm = make_vm([src, tgt], **kwargs)
        prepare(vm, self.SRC)
        vm.frames = [REF.Frame(self.SRC, [0], 0, 'root')]
        for i in range(nested):
            vm.frames.append(REF.Frame(
                '/Game/Bacchus/EventScript/SYN/CHAIN_%d' % i, [], 0,
                'run_script'))
        cmd = make_cmd(vm, self.SRC, 0)
        return vm, cmd

    def test_default_depth_limit_is_recovered_8(self):
        vm = make_vm([])
        self.assertEqual(getattr(vm, 'nested_script_depth_limit', None), 8,
                         'cooked CBS_Settings MaxNestedScriptDepth=8')

    def test_depth_7_allowed(self):
        vm, cmd = self._vm_with_chain(7)
        ret = vm._exec_run_script(cmd)
        self.assertIs(ret, True)
        self.assertEqual(vm.diagnostics, [])
        self.assertTrue(vm.nested_frame_pushed)
        self.assertEqual(vm.frames[-1].asset_path, self.TGT)

    def test_depth_8_rejected_with_exact_message_and_va(self):
        vm, cmd = self._vm_with_chain(8)
        ret = vm._exec_run_script(cmd)
        self.assertIs(ret, False)
        self.assertFalse(vm.nested_frame_pushed)
        self.assertEqual(len(vm.diagnostics), 1)
        diag = vm.diagnostics[0]
        self.assertEqual(diag.get('reason'),
                         'the nested script depth limit of 8 was reached')
        self.assertEqual(diag.get('string_va'), '0x14756c4a0')

    def test_negative_depth_clamped_to_zero(self):
        vm, cmd = self._vm_with_chain(0, nested_script_depth_limit=-5)
        ret = vm._exec_run_script(cmd)
        self.assertIs(ret, False)
        diag = vm.diagnostics[0]
        self.assertEqual(diag.get('reason'),
                         'the nested script depth limit of 0 was reached')
        self.assertEqual(diag.get('string_va'), '0x14756c4a0')

    def test_not_compiled_states_rejected_with_message(self):
        for state, detail in ((0, 'The script has never been compiled'),
                              (-1, 'The script has never been compiled'),
                              (2, 'The compiled command cache is stale')):
            with self.subTest(state=state):
                vm, cmd = self._vm_with_chain(
                    0, script_compile_state=lambda target, s=state: s)
                ret = vm._exec_run_script(cmd)
                self.assertIs(ret, False)
                self.assertFalse(vm.nested_frame_pushed)
                diag = vm.diagnostics[0]
                self.assertEqual(
                    diag.get('reason'),
                    'the target script is not compiled: ' + detail)
                self.assertEqual(diag.get('string_va'), '0x14756c360')

    def test_recursion_messages_and_string_vas(self):
        # Origin-self case: target is the first frame of the run (chain[0]).
        # Add a non-root export on SRC whose Script.Path points back at SRC
        # (index 2: root asset is index 1, command export is index 0).
        src, tgt = self._assets()
        src['exports'].append(run_script_export(
            2, self.SRC + '.FIX04_RS_SRC'))
        vm = make_vm([src, tgt])
        prepare(vm, self.SRC)
        vm.frames = [REF.Frame(self.SRC, [0], 0, 'root'),
                     REF.Frame(self.TGT, [], 0, 'run_script')]
        cmd = REF.RuntimeCommand(self.SRC, 2, 'CBS_Command_RunScript', {})
        ret = vm._exec_run_script(cmd)
        self.assertIs(ret, False)
        diag = vm.diagnostics[0]
        self.assertEqual(diag.get('reason'),
                         'the target script is the one that started this run')
        self.assertEqual(diag.get('string_va'), '0x14756c430')

        # Further-up case: target is an intermediate frame, not chain[0].
        vm2, _ = self._vm_with_chain(0)
        vm2.frames = [REF.Frame(self.SRC, [0], 0, 'root'),
                      REF.Frame(self.TGT, [], 0, 'run_script')]
        cmd2 = REF.RuntimeCommand(self.SRC, 0, 'CBS_Command_RunScript', {})
        ret2 = vm2._exec_run_script(cmd2)
        self.assertIs(ret2, False)
        diag2 = vm2.diagnostics[0]
        self.assertEqual(
            diag2.get('reason'),
            'the target script is already running further up the call chain')
        self.assertEqual(diag2.get('string_va'), '0x14756c3b0')


class CallFunctionTests(unittest.TestCase):
    def _asset(self, function_name='TestFunc', args=None):
        return synthetic_asset('SYN/fix04/callfn', [
            synthetic_export(0, 'CBS_Command_CallFunction', {
                'FunctionName': function_name, 'Args': args or []}),
        ], [0])

    def test_default_env_records_result_and_returns_false(self):
        asset = self._asset('DoThing', [1, 2, 3])
        vm = make_vm([asset])
        prepare(vm, 'SYN/fix04/callfn')
        cmd = make_cmd(vm, 'SYN/fix04/callfn', 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, False)
        self.assertEqual(len(vm.events), 1)
        self.assertEqual(vm.events[0]['kind'], 'call_function')
        result = getattr(vm, 'last_call_function_result', None)
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('execute_return'), 0)
        self.assertEqual(result.get('function_name'), 'DoThing')
        self.assertEqual(result.get('arg_count'), 3)
        self.assertEqual(result.get('function_name_nonzero'), True)
        self.assertEqual(result.get('process_event_invoked'), True)

    def test_env_hook_function_not_found(self):
        self.assertIn('call_function_env', PARAMS)
        asset = self._asset('MissingFunc', [])
        seen = []

        def env_hook(name, args, vmo):
            seen.append((name, list(args)))
            return {'active_context_resolved': True,
                    'target_object_resolved': True,
                    'function_found': False}

        vm = make_vm([asset], call_function_env=env_hook)
        prepare(vm, 'SYN/fix04/callfn')
        cmd = make_cmd(vm, 'SYN/fix04/callfn', 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, False)
        self.assertEqual(seen, [('MissingFunc', [])])
        result = getattr(vm, 'last_call_function_result', None)
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('function_found'), False)
        self.assertEqual(result.get('process_event_invoked'), False)
        self.assertEqual(result.get('execute_return'), 0)

    def test_empty_function_name_nonzero_false(self):
        asset = self._asset('', [])
        vm = make_vm([asset])
        prepare(vm, 'SYN/fix04/callfn')
        cmd = make_cmd(vm, 'SYN/fix04/callfn', 0)
        ret = vm.execute_command(cmd)
        self.assertIs(ret, False)
        result = getattr(vm, 'last_call_function_result', None)
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('function_name_nonzero'), False)


if __name__ == '__main__':
    print(f'# fix04 agent-39 counterexamples target_root={TARGET_ROOT}')
    unittest.main(argv=[sys.argv[0]] + _REST_ARGV, verbosity=2)
