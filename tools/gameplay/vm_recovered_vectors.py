#!/usr/bin/env python3
"""Build deterministic handler/opcode/VM test vectors for the recovered EventScript VM."""
from __future__ import annotations

from collections import Counter

from vm_recovered_core import canonical_json, sha256_bytes, sha256_file

VECTORS_SCHEMA_ID = 'dgps4.eventscript_vm_vectors/1'


def _excerpt(entry):
    return (entry.get('semantics') or {}).get('excerpt') or ''


def build_vectors(recovered, decoded, decoded_path):
    commands = recovered['commands']
    conditions = recovered['conditions']
    vm_core = recovered['execution_model']['vm_core']
    validation = recovered['validation_126_scripts']

    # ---- VM core entries -------------------------------------------------
    vm_core_vectors = []
    for x in vm_core:
        ev = x.get('evidence') or {}
        excerpt = ev.get('pseudocode_excerpt') or ev.get('disassembly_excerpt') or ''
        vm_core_vectors.append({
            'id': 'vm_core:' + x['id'],
            'opcode': x['id'],
            'va': x['va'],
            'size': x['size'],
            'size_basis': x.get('size_basis'),
            'role': x.get('role') or x.get('name'),
            'summary': x.get('summary'),
            'evidence_kind': ev.get('excerpt_kind'),
            'evidence_file': ev.get('file'),
            'excerpt_sha256': sha256_bytes(excerpt.encode('utf-8')),
            'dispatch_contract': {
                'slot84_offset': '0x2a0',
                'execute_return_bool': True,
                'return_false_action': 'pump calls post_exec 0x14448a1d0',
                'return_true_action': 'state=waiting(2) unless nested frame pushed (ctx+0x133==1 -> active=1)',
            },
        })

    # ---- command opcode vectors -----------------------------------------
    command_vectors = []
    for name, c in sorted(commands.items()):
        hand = c.get('handler') or {}
        sem = c['semantics']
        schema = c['schema']
        props = []
        for p in schema.get('properties', []):
            props.append({
                'name': p['name'],
                'kind': (p.get('type') or {}).get('kind') if isinstance(p.get('type'), dict) else p.get('type'),
                'inherited': p.get('inherited', False),
                'offset': p.get('offset'),
                'observed_present': (p.get('observed') or {}).get('present'),
                'observed_omitted': (p.get('observed') or {}).get('omitted'),
            })
        if c.get('bp'):
            bpr = c.get('bp_resolved') or {}
            vec = {
                'id': 'command:' + name,
                'opcode': name,
                'family': c.get('family'),
                'kind': 'command',
                'dispatch_kind': 'blueprint_implementable_event',
                'decoded_exports': c.get('decoded_exports'),
                'handler': None,
                'dispatch': c.get('dispatch'),
                'bp_program': {
                    'package_short': bpr.get('package_short'),
                    'entry_offset': bpr.get('entry_offset'),
                    'functions': bpr.get('functions'),
                    'step_count': len(bpr.get('steps') or []),
                    'parent_execute_call': bpr.get('parent_execute_call'),
                    'finish_call': bpr.get('finish_call'),
                    'summary': bpr.get('summary'),
                    'confidence': bpr.get('confidence'),
                },
                'schema': {'mapped': schema.get('mapped'), 'properties': props,
                           'layout_source': schema.get('layout_source'),
                           'layout_complete': schema.get('layout_complete_for_schema_properties')},
                'observed': {'export_count': (c.get('observed') or {}).get('export_count'),
                             'script_count': (c.get('observed') or {}).get('script_count'),
                             'never_serialized_properties': (c.get('observed') or {}).get('never_serialized_properties', [])},
                'semantics': {
                    'source': sem.get('source'),
                    'confidence': sem.get('confidence'),
                    'summary': sem.get('summary'),
                    'return_contract': sem.get('return_contract'),
                    'excerpt_kind': sem.get('excerpt_kind'),
                    'steps': sem.get('steps') or [],
                },
            }
        else:
            rc = sem.get('return_contract') or {}
            vec = {
                'id': 'command:' + name,
                'opcode': name,
                'family': c.get('family'),
                'kind': 'command',
                'dispatch_kind': 'native_vtable_slot84',
                'decoded_exports': c.get('decoded_exports'),
                'handler': {
                    'vtable': hand.get('vtable'),
                    'slot84_offset': hand.get('slot84_offset', '0x2a0'),
                    'slot84_va': hand.get('slot84_va'),
                    'execute_va': hand.get('execute_va'),
                    'execute_size': hand.get('execute_size'),
                    'size_basis': hand.get('size_basis'),
                    'ctor_va': hand.get('ctor_va'),
                    'registration_func_va': hand.get('registration_func_va'),
                    'register_native_va': hand.get('register_native_va'),
                    'in_schema': hand.get('in_schema'),
                    'shared_handler_with': hand.get('shared_handler_with') or [],
                    'other_virtuals': hand.get('other_virtuals') or {},
                    'class_size': hand.get('class_size'),
                },
                'schema': {'mapped': schema.get('mapped'), 'properties': props,
                           'layout_source': schema.get('layout_source'),
                           'layout_complete': schema.get('layout_complete_for_schema_properties'),
                           'layout_missing_schema_properties': schema.get('layout_missing_schema_properties', [])},
                'observed': {'export_count': (c.get('observed') or {}).get('export_count'),
                             'script_count': (c.get('observed') or {}).get('script_count'),
                             'never_serialized_properties': (c.get('observed') or {}).get('never_serialized_properties', [])},
                'semantics': {
                    'source': sem.get('source'),
                    'confidence': sem.get('confidence'),
                    'summary': sem.get('summary'),
                    'return_class': rc.get('class'),
                    'return_raw_tokens': rc.get('raw_tokens'),
                    'return_contract': rc,
                    'excerpt_kind': sem.get('excerpt_kind'),
                    'excerpt_sha256': sem.get('excerpt_sha256'),
                    'evidence_file': sem.get('evidence_file'),
                    'curated': sem.get('curated'),
                },
            }
        command_vectors.append(vec)

    # ---- condition opcode vectors ---------------------------------------
    condition_vectors = []
    for name, c in sorted(conditions.items()):
        hand = c.get('handler') or {}
        sem = c['semantics']
        condition_vectors.append({
            'id': 'condition:' + name,
            'opcode': name,
            'family': c.get('family'),
            'kind': 'condition',
            'decoded_exports': c.get('decoded_exports'),
            'used_in_scripts': (c.get('decoded_exports') or 0) > 0,
            'handler': {
                'vtable': hand.get('vtable'),
                'slot84_offset': hand.get('slot84_offset', '0x2a0'),
                'slot84_va': hand.get('slot84_va'),
                'evaluate_va': hand.get('evaluate_va'),
                'evaluate_size': hand.get('evaluate_size'),
                'size_basis': hand.get('size_basis'),
                'ctor_va': hand.get('ctor_va'),
                'registration_func_va': hand.get('registration_func_va'),
                'register_native_va': hand.get('register_native_va'),
                'in_schema': hand.get('in_schema'),
                'vtable_name_slot': hand.get('vtable_name_slot'),
                'shared_handler_with': hand.get('shared_handler_with') or [],
                'other_virtuals': hand.get('other_virtuals') or {},
            },
            'schema': {
                'mapped': c['schema'].get('mapped'),
                'own_properties': c['schema'].get('own_properties', []),
                'properties': [
                    {'name': p['name'], 'kind': (p.get('type') or {}).get('kind'),
                     'inherited': p.get('inherited', False),
                     'observed_present': (p.get('observed') or {}).get('present')}
                    for p in c['schema'].get('properties', [])
                ],
            },
            'observed': {'export_count': (c.get('observed') or {}).get('export_count'),
                         'script_count': (c.get('observed') or {}).get('script_count'),
                         'never_serialized_properties': (c.get('observed') or {}).get('never_serialized_properties', [])},
            'semantics': {
                'source': sem.get('source'),
                'confidence': sem.get('confidence'),
                'summary': sem.get('summary'),
                'return_contract': sem.get('return_contract'),
                'excerpt_sha256': sem.get('excerpt_sha256'),
                'excerpt_kind': sem.get('excerpt_kind'),
                'evidence_file': sem.get('evidence_file'),
                'curated': sem.get('curated'),
            },
        })

    # ---- serialization / ctor default vectors ---------------------------
    defaults = recovered['serialization']['defaults_and_omissions']
    serialization_vectors = []
    for ctor in defaults.get('native_ctor_defaults', []):
        for f in ctor.get('fields', []):
            serialization_vectors.append({
                'id': 'default:%s:%s' % (ctor['class'], f['property']),
                'test_method': 'test_defaults_and_serialization_vectors',
                'opcode': ctor['class'],
                'class': ctor['class'],
                'ctor_va': ctor['ctor_va'],
                'property': f['property'],
                'offset': f['offset'],
                'default': f['value'],
                'encoding': f['encoding'],
                'observed_present': (f.get('observed') or {}).get('present'),
                'observed_omitted': (f.get('observed') or {}).get('omitted'),
                'evidence': f.get('evidence') if isinstance(f.get('evidence'), str) else 'native constructor default',
            })
    # explicit non-ctor literals / quirks
    serialization_vectors.extend([
        {
            'id': 'default:Weight_omitted_475_uses_ctor_1.0',
            'test_method': 'test_defaults_and_serialization_vectors',
            'class': 'CBS_Command_Weight', 'property': 'Weight', 'default': 1.0,
            'expected': {'observed_omitted': 475, 'observed_present': 0},
            'note': defaults.get('ctor_correction_note'),
        },
        {
            'id': 'default:HideComicBlackOut_Wait_true_explicit',
            'test_method': 'test_defaults_and_serialization_vectors',
            'class': 'BCS_ChobiCommand_HideComicBlackOut', 'property': 'Wait',
            'default': False, 'expected_serialized_true_exports': defaults.get('hide_comic_blackout_wait_true_exports'),
            'note': 'Ctor default Wait=false, but explicit serialized true exports preserved in cooked scripts.',
        },
        {
            'id': 'default:RunScript_SubCommands_never_serialized',
            'test_method': 'test_defaults_and_serialization_vectors',
            'class': 'CBS_Command_RunScript', 'property': 'SubCommands', 'default': [],
            'observed_serialized': 0, 'evidence': 'p54 missing_targets.sub_commands_serialized_total=0 and validation 153/153 exports omit SubCommands',
        },
        {
            'id': 'serialization:property_type_kinds',
            'test_method': 'test_defaults_and_serialization_vectors',
            'expected': recovered['serialization']['property_type_system'],
        },
        {
            'id': 'serialization:object_reference_rule',
            'test_method': 'test_defaults_and_serialization_vectors',
            'expected': recovered['serialization']['references']['rule'],
            'counts': {'total': validation['object_references']['total_instances'],
                       'resolved': validation['object_references']['resolved_instances'],
                       'dangling': validation['object_references']['dangling_instances']},
        },
    ])

    # ---- behavioural vectors --------------------------------------------
    bv = []

    def add(id_, test_method, opcode, description, inp, expected, evidence):
        bv.append({'id': id_, 'test_method': test_method, 'opcode': opcode,
                   'description': description, 'input': inp, 'expected': expected, 'evidence': evidence})

    # VM core dispatch behavior
    add('vm.slot84_false_runs_post_exec', 'test_reference_vm_core_behaviors',
        'vm_core:pump/post_exec', 'Execute returning false triggers post_exec and advances the frame.',
        {'handler_return': False, 'frame_cursor_before': 0, 'frame_count': 1},
        {'post_exec_called': True, 'cursor_after': 1, 'next_dispatch': 'next command in frame'},
        '0x14448b2d0 pump; 0x14448a1d0 post_exec')
    add('vm.slot84_true_yields_waiting', 'test_reference_vm_core_behaviors',
        'vm_core:pump', 'Execute returning true with no nested frame sets state=waiting(2) and queues async callback.',
        {'handler_return': True, 'nested_frame_pushed': False},
        {'state_temporary': 2, 'callback_queued': True, 'resumes_via_async_cb_0x144486980': True},
        '0x14448b2d0 pump; ctx+0x133; 0x144486980 async_cb')
    add('vm.nested_frame_keeps_active', 'test_reference_vm_core_behaviors',
        'vm_core:frame_push', 'Execute returning true after a nested frame push keeps state=active(1).',
        {'handler_return': True, 'nested_frame_pushed': True},
        {'state': 1, 'frame_pushed': True},
        '0x14448b2d0 pump; 0x144486e60 frame_push; ctx+0x133')
    add('vm.wait_helper_sets_wait_flag', 'test_reference_vm_core_behaviors',
        'CBS_Command_Wait', 'Wait loads float32 Seconds (+0x80), tail-calls wait_helper 0x144486710(cmd, delay) and returns 1; wait_helper clears then sets cmd+0x4d=1, resolves ctx+0x135 aborting (forces delay 0), schedules callback 0x144486980 via timer manager (or 0x28B fallback allocation 0x141166460 with callback 0x144486cf0 when manager is null); callback resumes.',
        {'Seconds': 0.0},
        {'execute_return': True, 'cmd_wait_flag': 1, 'wait_delay_seconds': 0.0,
         'wait_aborted': False, 'wait_callback_registered': True,
         'wait_timer_allocated': False, 'async_resume': 'post_exec then next command'},
        '0x14448f1f0 Execute; 0x144486710 wait_helper; 0x144486310 cmd_init; 0x144486980 async_cb')
    add('vm.jump_registers_ctx_target', 'test_reference_vm_core_behaviors',
        'CBS_Command_Jump', 'Jump returns 0 and registers ctx+0xb8; post_exec jump handler relocates frames.',
        {'Label': 'L', 'TargetPath': [{'Section': 'None', 'Index': 1}], 'bBackward': False},
        {'execute_return': False, 'ctx_jump_target_set': True, 'post_exec_consumes_jump': True,
         'new_root_cursor': 'export at execution_order[1]'},
        '0x14448e4d0 Execute; 0x14448aa80 jump_register; 0x144488c50 jump_handler')
    add('vm.leaf_returns_false', 'test_reference_vm_core_behaviors',
        'CBS_Command_Comment', 'Shared no-op leaf 0x144480680 is xor al,al; ret.',
        {'class': 'CBS_Command_Comment'}, {'execute_return': False, 'bytes': '33 c0 c3'},
        '0x144480680 slot87_false/CBS_Comment/Label/Log')
    add('vm.post_exec_guard', 'test_reference_vm_core_behaviors',
        'vm_core:post_exec', 'post_exec rejects stale command generation/sequence and non-current commands.',
        {'generation_match': False, 'sequence_match': True},
        {'post_exec_result': False, 'current_cmd_unchanged': True},
        '0x14448a1d0 post_exec validation')
    add('vm.async_cb_guard', 'test_reference_vm_core_behaviors',
        'vm_core:async_cb', 'async_cb only resumes when cmd+0x4c==0, generation/sequence/current command match and state is 1|2.',
        {'finished': 1, 'generation_match': True, 'sequence_match': True},
        {'resumes': False, 'state_preserved': 'waiting(2)'},
        '0x144486980 async_cb; cmd+0x4c')
    add('vm.abort_entry', 'test_reference_vm_core_behaviors',
        'vm_core:native_abort', 'Abort increments generation, sets state 3 and tears down to stopped(4), clearing frames/callbacks/jump target.',
        {'state_before': 1, 'frames_before': 2, 'callbacks_before': 1, 'jump_target_set': True},
        {'generation_delta': 1, 'frames_after': 0, 'callbacks_after': 0, 'jump_target_after': None,
         'state_after': 4, 'drops_pending_callbacks': True},
        '0x144480ec0 -> 0x1444886f0 abort; 0x14448a2f0 stop_run')
    add('vm.stop_run_idempotent', 'test_reference_vm_core_behaviors',
        'vm_core:stop_run', 'stop_run sets state=4 once and clears frame/callback arrays.',
        {'state_before': 1}, {'state_after': 4, 'frames_after': 0, 'callbacks_after': 0},
        '0x14448a2f0 stop_run')

    # conditions
    add('cond.negate_wrapper_xor', 'test_reference_vm_condition_behaviors',
        'vm_core:cond_wrap', 'cond_wrap XORs raw Evaluate result with bNegate byte at cond+0x28.',
        {'raw': False, 'bNegate': True}, {'wrapped': True}, '0x144486ff0 cond_wrap')
    add('cond.negate_wrapper_xor_true', 'test_reference_vm_condition_behaviors',
        'vm_core:cond_wrap', 'bNegate flips a true raw result to false.',
        {'raw': True, 'bNegate': True}, {'wrapped': False}, '0x144486ff0 cond_wrap')
    add('cond.array_empty_false', 'test_reference_vm_condition_behaviors',
        'vm_core:cond_array', 'cond_array 0x1444afbb0 returns false for an empty condition array (AND identity differs from If).',
        {'refs': []}, {'result': False}, '0x1444afbb0 cond_array')
    add('cond.array_and_short_circuit', 'test_reference_vm_condition_behaviors',
        'vm_core:cond_array', 'cond_array 0x1444afbb0 ANDs conditions by evaluating every entry (no early exit; legacy id name) and takes the minimum AL byte.',
        {'values': [True, False, True]}, {'result': False, 'evaluated_count': 3},
        '0x1444afbb0 cond_array: pre-loop slot84 + i=1..count-1 loop, cmovb')
    add('cond.compare_ops', 'test_reference_vm_condition_behaviors',
        'vm_core:compare_op', 'ECBS_CompareOp mapping: 0 ==, 1 !=, 2 <, 3 <=, 4 >, 5 >=.',
        {'pairs': [{'op': 0, 'a': 2, 'b': 2, 'expected': True}, {'op': 1, 'a': 2, 'b': 2, 'expected': False},
                   {'op': 2, 'a': 1, 'b': 2, 'expected': True}, {'op': 3, 'a': 2, 'b': 2, 'expected': True},
                   {'op': 4, 'a': 3, 'b': 2, 'expected': True}, {'op': 5, 'a': 2, 'b': 2, 'expected': True}]},
        {'all_match': True}, '0x14448d300 compare_op')
    add('cond.cbs_argbool_missing_false', 'test_reference_vm_condition_behaviors',
        'CBS_Condition_ArgBool', 'ArgBool resolves key and returns false when absent.',
        {'Key': 'K', 'args': {}}, {'result': False}, '0x14448f2a0')
    add('cond.cbs_argbool_true', 'test_reference_vm_condition_behaviors',
        'CBS_Condition_ArgBool', 'ArgBool returns stored bool when present.',
        {'Key': 'K', 'args': {'K': True}}, {'result': True}, '0x14448f2a0')
    add('cond.cbs_argint_equal', 'test_reference_vm_condition_behaviors',
        'CBS_Condition_ArgInt', 'ArgInt compares argument int with Op/Value using compare_op.',
        {'Key': 'K', 'Op': 0, 'Value': 7, 'args': {'K': 7}}, {'result': True}, '0x14448f3d0')
    add('cond.cbs_resultindex_default_eq_1', 'test_reference_vm_condition_behaviors',
        'CBS_Condition_ResultIndex', 'ResultIndex ctor default Op=Equal(0), Value=1; true when result_index==1.',
        {'result_index': 1, 'Op': 0, 'Value': 1}, {'result': True}, '0x14448f730; ctor 0x14448f6f0')
    add('cond.cbs_resulttag_equal', 'test_reference_vm_condition_behaviors',
        'CBS_Condition_ResultTag', 'ResultTag compares previous result tag FName.',
        {'result_tag': 'TagA', 'Tag': 'TagA'}, {'result': True}, '0x14448f7d0')
    add('cond.cbs_argtag_absent_inverted', 'test_reference_vm_condition_behaviors',
        'CBS_Condition_ArgTag', 'ArgTag compares tag FName; absent tag path returns inverted bool (!equal).',
        {'Key': 'K', 'Tag': 'TagA', 'args': {}}, {'result': True}, '0x14448f510')
    add('cond.cbs_random_threshold', 'test_reference_vm_condition_behaviors',
        'CBS_Condition_Random', 'Random condition 0x14448f6a0: float32 prob = minss(maxss([rbx+0x38],0.0f),1.0f), float32 roll = (rand()&0x7fff) * float32(0x38000100=3.051851e-05) with mulss; comiss prob,roll; seta => prob > roll STRICT. At r=32767 roll rounds to exactly 1.0f so Probability=1.0 is false; r=16384 roll=0.5000153 so Probability=0.5 is false.',
        {'Probability': 0.5, 'rng_cases': [{'rng': 0, 'expected': True}, {'rng': 16383, 'expected': True},
                                           {'rng': 16384, 'expected': False},
                                           {'Probability': 1.0, 'rng': 32767, 'expected': False}]},
        {'all_match': True}, '0x14448f6a0; mulss 0x38000100 0x146952cb4; minss 1.0f 0x146926338; ctor 0x14448f660 default 0.5f')
    add('cond.switch_match_true', 'test_reference_vm_condition_behaviors',
        'vm_core:switch_case_match', 'Switch case matcher returns ret=1,out=true when all conditions pass.',
        {'condition_values': [True, True]}, {'ret': 1, 'matched': True}, '0x14448e290')
    add('cond.switch_match_false', 'test_reference_vm_condition_behaviors',
        'vm_core:switch_case_match', 'Switch case matcher returns ret=1,out=false on first false condition (0x14448e329 clears out then ret 1).',
        {'condition_values': [True, False, True]}, {'ret': 1, 'matched': False}, '0x14448e290')
    add('cond.switch_match_aborted', 'test_reference_vm_condition_behaviors',
        'vm_core:switch_case_match', 'Switch case matcher returns ret=0 (abort) when generation changes or state is 3/4; out byte was initialized to 1 at 0x14448e2aa and abort leaves it untouched.',
        {'abort_during_eval': True}, {'ret': 0, 'matched': True}, '0x14448e290')

    # CBS control flow
    add('cbs.if_empty_conditions_true', 'test_reference_vm_control_flow',
        'CBS_Command_If', 'If with empty Conditions evaluates true and pushes ThenCommands.',
        {'Conditions': [], 'ThenCommands': ['Comment'], 'ElseCommands': ['Label']},
        {'branch': 'ThenCommands', 'returns': True, 'frame_pushed': True},
        '0x14448e340; FName ThenCommands 0x14755c360')
    add('cbs.if_false_picks_else', 'test_reference_vm_control_flow',
        'CBS_Command_If', 'If with a false condition pushes ElseCommands.',
        {'condition_value': False, 'ThenCommands': ['Comment'], 'ElseCommands': ['Label']},
        {'branch': 'ElseCommands', 'returns': True, 'frame_pushed': True},
        '0x14448e340; FName ElseCommands 0x14755c370')
    add('cbs.if_abort_generation', 'test_reference_vm_control_flow',
        'CBS_Command_If', 'If aborts without pushing when generation changes or state becomes 3/4.',
        {'generation_changes_during_eval': True}, {'returns': 1, 'frame_pushed': False},
        '0x14448e340 abort branch')
    add('cbs.switch_first_match_wins', 'test_reference_vm_control_flow',
        'CBS_Command_Switch', 'Switch evaluates cases in authored order; first matching case is appended to SelectedCase and pushed as frame; selected Case then pushes its Commands.',
        {'cases': [{'conditions': [False], 'commands': ['Comment']},
                   {'conditions': [True], 'commands': ['Label', 'Wait']},
                   {'conditions': [], 'commands': ['Log']}]},
        {'selected_case_ordinal': 1, 'executed_commands': ['Label', 'Wait'], 'returns': 1,
         'default_after_match_skipped': True},
        '0x14448f070 Switch; 0x14448e290 matcher; 0x14448e150 Case handler')
    add('cbs.switch_default_empty_conditions', 'test_reference_vm_control_flow',
        'CBS_Command_Switch', 'A Case with empty Conditions matches (matcher out=true) and acts as default.',
        {'cases': [{'conditions': [False], 'commands': ['Comment']},
                   {'conditions': [], 'commands': ['Label']}]},
        {'selected_case_ordinal': 1, 'executed_commands': ['Label']},
        '0x14448e290 matcher; p54 57-switch inventory')
    add('cbs.switch_no_match_completes', 'test_reference_vm_control_flow',
        'CBS_Command_Switch', 'Switch with no matching case returns 0 and completes without pushing.',
        {'cases': [{'conditions': [False], 'commands': ['Label']}]},
        {'returns': 0, 'frame_pushed': False},
        '0x14448f070')
    add('cbs.case_weight_push_commands', 'test_reference_vm_control_flow',
        'CBS_Command_Case/CBS_Command_Weight', 'Shared Case/Weight handler resolves FName Commands via 0x141303e40, calls frame_push and returns 1; Weight field is not read by Execute.',
        {'Commands': ['Comment', 'Label'], 'Weight': 1.0},
        {'returns': 1, 'frame_pushed': True, 'weight_read_by_execute': False},
        '0x14448e150 shared Execute; FName Commands 0x14755b250')
    add('cbs.random_weighted_selection', 'test_reference_vm_control_flow',
        'CBS_Command_Random', 'Random reads float32 candidate weights (null candidate=0, no error), calls rand() once after building the weight array and before validation (even when all weights are zero), sums positive finite weights in double, computes roll via float32 mulss (rand()&0x7fff)*3.051851e-05f then minss 1.0f/maxss 0.0f, picks first double cumulative > roll*total else last positive, appends selected candidate to SelectedCandidate and pushes it; returns 1 when selected else 0.',
        {'candidates': [{'weight': 1.0, 'commands': ['Comment']},
                        {'weight': 3.0, 'commands': ['Label']}],
         'rng_int': 0},
        {'selected_ordinal': 0, 'returns': 1, 'frame_pushed': True,
         'formula': 'roll=float32((rng&0x7fff)*float32(0x38000100=3.051851e-05)); clamp roll [0,1]; pick first cumulative > roll*total else last positive'},
        '0x14448e6b0 Random; mulss 0x146952cb4; minss 0x146926338; rand IAT 0x1468f2e28')
    add('cbs.random_no_positive_weights', 'test_reference_vm_control_flow',
        'CBS_Command_Random', 'Random with no positive candidate weights consumes one rand() draw and returns 0.',
        {'candidates': [{'weight': 0.0}, {'weight': -1.0}]}, {'returns': 0, 'frame_pushed': False},
        '0x14448e6b0; xor bl,bl at 0x14448e9a3')
    add('cbs.runscript_success_pushes_frame', 'test_reference_vm_control_flow',
        'CBS_Command_RunScript', 'Resolved non-recursive target copies target root commands to cmd+0x90/+0x98, stores version/timestamp/ctx, pushes SubCommands frame and returns 1.',
        {'source': 'Event/EVENT_070/CS_EVENT_070_00', 'source_export_index': 43,
         'target': 'Event/EVENT_060/CS_EVENT_060_01'},
        {'returns': 1, 'frame_pushed': True, 'sub_commands_copied': True, 'target_commands_executed': True},
        '0x14448eb60 RunScript; 0x144484390 asset_resolve; 0x144486e60 frame_push')
    add('cbs.runscript_missing_target_defect', 'test_reference_vm_control_flow',
        'CBS_Command_RunScript', 'Missing target CS_EVENT_060_00 resolves null: logs "the script asset could not be resolved" (0x14756c310), pushes no frame, returns 0 so parent continues; must not alias CS_EVENT_060_01.',
        {'source_asset': '/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch',
         'export_index': 44, 'outer_export_index': 20,
         'target': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01'[:-2] + '00.CS_EVENT_060_00'},
        {'execute_return': 0, 'frame_pushed': False, 'diagnostic': 'the script asset could not be resolved',
         'diagnostic_va': '0x14756c310', 'target_present': False, 'aliased_to_060_01': False,
         'sibling_060_01_present': True},
        '0x14448eb60; target absent; string 0x14756c310')
    add('cbs.runscript_self_recursion_guard', 'test_reference_vm_control_flow',
        'CBS_Command_RunScript', 'Recursive RunScript to the starting or an active caller script is rejected with a diagnostic and returns 0.',
        {'run_stack': ['A', 'B'], 'target': 'A'}, {'returns': 0, 'frame_pushed': False,
         'diagnostic': 'the target script is the one that started this run'},
        '0x14447c740 / 0x14447c820; strings 0x14756c3b0 / 0x14756c430')
    add('cbs.callfunction_void_completes', 'test_reference_vm_control_flow',
        'CBS_Command_CallFunction', 'CallFunction resolves context, finds UFunction, validates Args against parameter metadata, calls ProcessEvent and has void/decompiled return (completes synchronously in model).',
        {'FunctionName': 'F', 'Args': []}, {'returns': 0, 'process_event_invoked': True},
        '0x14448da90 CallFunction; 0x1414ca610; slot74 0x1414cf160')

    # BP programs
    add('bp.addcoinbattlewin_program', 'test_bp_program_vectors', 'BP_ChobiCommand_AddCoinBattleWin_C',
        'BP program calls parent CBS_Command:Execute, gets WB_MainGame_C widgets, takes [0] unguarded, calls local virtual Pop Coin UI, Delay 0.5s latent resume at pc 26, CalcVictoryCoinReward, AddCoin, FinishExecute.',
        {'class': 'BP_ChobiCommand_AddCoinBattleWin_C'},
        {'entry_offset': 182, 'ubergraph_expr_count': 18, 'delay_seconds': 0.5, 'delay_linkage': 26,
         'widget_class': 'WB_MainGame_C', 'call_sequence': ['Execute', 'GetAllWidgetsOfClass', 'Array_Get', 'Pop Coin UI',
                                                             'Delay', 'CalcVictoryCoinReward', 'AddCoin', 'FinishExecute'],
         'array_is_not_empty_guard': False},
        'bp_program_text; p54_event_bp_command_bytecode.json')
    add('bp.hidecoinui_program', 'test_bp_program_vectors', 'BP_ChobiCommand_HideCoinUI_C',
        'BP program guards Array_IsNotEmpty, calls widget local virtual Out Coin UI, then FinishExecute on both paths.',
        {'class': 'BP_ChobiCommand_HideCoinUI_C'},
        {'entry_offset': 279, 'ubergraph_expr_count': 17, 'widget_class': 'WB_MainGame_C',
         'call_sequence': ['Execute', 'GetAllWidgetsOfClass', 'Array_IsNotEmpty', 'Out Coin UI', 'FinishExecute'],
         'array_is_not_empty_guard': True},
        'bp_program_text')
    add('bp.selectglassguide_show_hide', 'test_bp_program_vectors', 'BP_ChobiCommand_ShowSelectGlassGuide_C',
        'Show/HideSelectGlassGuide call StartIn/StartOut on widget instance property SelectGlassGuide after Array_IsNotEmpty guard, then FinishExecute.',
        {'classes': {'BP_ChobiCommand_ShowSelectGlassGuide_C': 'StartIn',
                     'BP_ChobiCommand_HideSelectGlassGuide_C': 'StartOut'}},
        {'entry_offsets': {'BP_ChobiCommand_ShowSelectGlassGuide_C': 301, 'BP_ChobiCommand_HideSelectGlassGuide_C': 301},
         'widget_class': 'WB_MainGame_C', 'property': 'SelectGlassGuide',
         'call_sequence': ['Execute', 'GetAllWidgetsOfClass', 'Array_IsNotEmpty', '{StartIn|StartOut}', 'FinishExecute']},
        'bp_program_text')
    add('bp.unused_letterbox_programs', 'test_bp_program_vectors', 'BP_ChobiCommand_ShowLetterBox_C/HideLetterBox_C',
        'ShowLetterBox/HideLetterBox cooked packages were decoded even though 0 of 126 scripts use them.',
        {'classes': ['BP_ChobiCommand_ShowLetterBox_C', 'BP_ChobiCommand_HideLetterBox_C']},
        {'entry_offsets': 262, 'widget_class': 'WB_SharedDialogue_C',
         'calls': ['ShowLetterBox', 'HideLetterBox'], 'observed_export_count': 0, 'program_recovered': True},
        'bp_program_text; p54 unused_cooked_bp_packages')

    # scripts validation
    add('scripts.all_126_validate', 'test_126_script_validation', 'all',
        'All 126 decoded EventScript assets validate against recovered semantics: counts, handler coverage, property schema, object references, outer chains, execution order.',
        {'scripts': 126},
        {'status': 'PASS', 'scripts': 126, 'exports_total': 6547, 'command_exports': 6054,
         'condition_exports': 367, 'properties_total': 6541, 'failure_count': 0},
        'validation_126_scripts')
    add('scripts.runscript_counts', 'test_126_script_validation', 'CBS_Command_RunScript',
        'RunScript inventory: 153 exports, 152 resolved, 1 dangling CS_EVENT_060_00, 49 distinct targets (48 resolved), 0 serialized SubCommands.',
        {},
        {'export_count': 153, 'resolved_count': 152, 'unresolved_count': 1,
         'distinct_target_assets': 49, 'distinct_resolved_target_assets': 48, 'sub_commands_serialized_total': 0},
        'validation_126_scripts.run_script')
    add('scripts.cs_event_060_00_absent_no_alias', 'test_126_script_validation', 'CS_EVENT_060_00',
        'CS_EVENT_060_00 is absent from all 126 decoded scripts; the single reference is from ConfirmFinishSearch export 44 (outer 20); sibling 060_01 exists and is referenced only by EVENT_070 export 43; no substitution.',
        {},
        {'target': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00',
         'present_in_126_decoded': False,
         'referenced_by': '/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch#44 (outer 20)',
         'resolver_return': 0, 'diagnostic_va': '0x14756c310', 'aliased': False,
         'sibling': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01',
         'sibling_referenced_by': '/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00#43'},
        'validation_126_scripts.run_script.missing_target_analysis')
    add('scripts.object_reference_integrity', 'test_126_script_validation', 'vm_core:references',
        'All 6421 object refs resolve (package_index-1), every non-root export referenced exactly once, outer chains reach root, execution order matches.',
        {},
        {'total_instances': 6421, 'resolved_instances': 6421, 'dangling_instances': 0,
         'unreachable_non_root_exports': 0, 'outer_chain_errors': 0, 'execution_order_errors': 0},
        'validation_126_scripts.object_references')
    add('scripts.switch_inventory_and_anomalies', 'test_126_script_validation', 'CBS_Command_Switch',
        '57 Switch exports inventoried; p54 10 anomaly records independently match; mixed ResultIndex+BCS pattern recorded.',
        {},
        {'switch_exports': 57, 'pattern_counts': {'other_conditions_with_default': 37, 'result_index_only': 8,
                                                  'result_index_with_default': 6,
                                                  'mixed_result_index_and_other_conditions': 4,
                                                  'other_conditions_only': 2},
         'p54_anomalies_matcher': 10},
        'validation_126_scripts.switch_inventory')
    add('scripts.backward_jumps', 'test_126_script_validation', 'CBS_Command_Jump',
        'Exactly 2 explicit bBackward=true Jump exports exist, both in EVENT_230/CS_EVENT_230_00 exports 126 and 127 targeting Index 75.',
        {},
        {'explicit_bBackward_true_exports': 2,
         'script': '/Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00',
         'exports': [126, 127], 'target_index': 75},
        'validation_126_scripts.backward_jumps')

    # script vectors
    script_vectors = []
    for row in validation['per_script']:
        asset = next(a for a in decoded['assets'] if a['asset_path'] == row['asset_path'])
        script_vectors.append({
            'asset_path': row['asset_path'],
            'category': row.get('category'),
            'exports': row['exports'],
            'commands': row['commands'],
            'conditions': row['conditions'],
            'run_script_exports': row['run_script_exports'],
            'unresolved_run_script_exports': row['unresolved_run_script_exports'],
            'unknown_bp_command_exports': row['unknown_bp_command_exports'],
            'status': row['status'],
            'asset_sha256': sha256_bytes(canonical_json(asset)),
            'test_method': 'test_126_script_validation',
        })

    vectors = {
        'schema': VECTORS_SCHEMA_ID,
        'generator': 'tools/gameplay/build_eventscript_vm_recovered.py',
        'description': (
            'Test vectors for the recovered EventScript VM: one binding dispatch vector for every '
            'command (173) and condition (53) opcode class, 39 VM core entries, ctor defaults/serialization '
            'vectors, executable behavioral vectors and all 126 decoded script checksums/expected counts.'
        ),
        'recovered_schema': recovered['schema'],
        'decoded_source': {
            'path': 'analysis/gameplay/event_scripts_decoded.json',
            'sha256': sha256_file(decoded_path),
            'assets': len(decoded['assets']),
        },
        'counts': {
            'vm_core_vectors': len(vm_core_vectors),
            'command_vectors': len(command_vectors),
            'condition_vectors': len(condition_vectors),
            'opcode_vectors_total': len(command_vectors) + len(condition_vectors),
            'serialization_vectors': len(serialization_vectors),
            'behavioral_vectors': len(bv),
            'script_vectors': len(script_vectors),
            'total_vectors': len(vm_core_vectors) + len(command_vectors) + len(condition_vectors) + len(serialization_vectors) + len(bv) + len(script_vectors),
        },
        'contract': {
            'dispatch': 'pump calls vtable slot84 at +0x2a0 Execute(cmd); return false/0 completes synchronously via post_exec 0x14448a1d0; true/1 yields, state=waiting(2) unless nested frame pushed (ctx+0x133==1 -> active=1).',
            'condition': 'cond_wrap 0x144486ff0 writes ctx at cond+0x2c, calls cond_eval 0x144480730, XORs bNegate at cond+0x28.',
            'bp': 'Blueprint ImplementableEvent Execute dispatched by inherited base slot84 thunk 0x144486700 -> 0x1444807a0 -> ProcessEvent slot74 0x1414cf160; Kismet programs decoded from cooked BP packages.',
            'reference_model': 'tools/gameplay/eventscript_vm_reference.py validates executable behavioral vectors; native BCS game-effect handlers are verified by dispatch/return-class vectors and structurally walked with a documented deterministic policy.',
        },
        'opcode_vectors': {
            'commands': command_vectors,
            'conditions': condition_vectors,
        },
        'vm_core_vectors': vm_core_vectors,
        'serialization_vectors': serialization_vectors,
        'behavioral_vectors': bv,
        'script_vectors': script_vectors,
    }
    return vectors
