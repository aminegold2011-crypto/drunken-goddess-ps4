#!/usr/bin/env python3
"""Assemble the recovered EventScript VM JSON document from the derived inputs."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from vm_recovered_core import (
    BP_FINISH_UNKNOWN,
    COND_BASE_NAMES,
    VM_BASE_NAMES,
    classify_returns,
    derive_command_summary,
    derive_condition_summary,
    validate_scripts,
)

SCHEMA_ID = 'dgps4.eventscript_vm_recovered/1'
VECTORS_SCHEMA_ID = 'dgps4.eventscript_vm_vectors/1'


def _excerpt_sha(text: str) -> str:
    import hashlib
    return hashlib.sha256((text or '').encode('utf-8')).hexdigest()


def _layout_map(entry):
    return {x['name']: x for x in (entry.get('schema') or {}).get('property_layout', [])}


def enrich_command(name, entry):
    out = dict(entry)
    schema = dict(entry.get('schema') or {})
    props = [dict(p) for p in schema.get('properties', [])]
    lay = {x['name']: x for x in schema.get('property_layout', [])}
    for p in props:
        if p['name'] in lay:
            p['offset'] = lay[p['name']]['offset']
            p['layout_type'] = lay[p['name']].get('type')
    is_bp = bool(entry.get('bp'))
    missing = []
    if not is_bp:
        base = VM_BASE_NAMES
        missing = [p['name'] for p in props if p['name'] not in lay and p['name'] not in base]
    schema['properties'] = props
    schema['layout_missing_schema_properties'] = missing
    schema['layout_complete_for_schema_properties'] = (not missing) if not is_bp else True
    out['schema'] = schema
    hs = entry.get('handler_summary') or {}
    ev = entry.get('evidence') or {}
    excerpt = ev.get('pseudocode_excerpt') or ''
    if is_bp:
        bpr = entry.get('bp_resolved') or {}
        sem = {
            'source': 'decoded_kismet_bytecode',
            'confidence': bpr.get('confidence', 'decoded_kismet_bytecode_exact'),
            'summary': entry.get('curated_semantics') or bpr.get('summary'),
            'return_contract': {
                'class': 'blueprint_ubergraph_event',
                'vm_contract': (
                    'Inherited CBS/BCS base slot84 thunk 0x144486700 calls BlueprintImplementableEvent Execute '
                    'through helper 0x1444807a0 (ProcessEvent slot74 0x1414cf160 when [UFunction+0xd8]&0x80==0), '
                    'then returns 1 (yield). The Kismet ubergraph calls parent CBS_Command:FinishExecute on its '
                    'completion paths; its native body remains a residual unknown.'
                ),
                'slot84_thunk': '0x144486700',
                'finish_execute_call_confirmed': bool(bpr.get('finish_call')),
            },
            'ubergraph_entry_offset': bpr.get('entry_offset'),
            'steps': bpr.get('steps') or [],
            'notes': bpr.get('notes') or [],
            'evidence': bpr.get('evidence'),
            'excerpt_kind': 'kismet_bytecode_program',
            'excerpt': '',
            'residual_unknowns': [BP_FINISH_UNKNOWN],
        }
    else:
        curated = entry.get('curated_semantics')
        rc = classify_returns(hs.get('returns_raw'))
        if curated:
            summary = curated
            source = 'p38_curated_semantics'
            confidence = 'confirmed_decompiled_curated'
        else:
            summary = derive_command_summary(entry)
            source = 'derived_from_decompiled_summary_and_excerpt'
            confidence = 'confirmed_handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed'
        rc = dict(rc)
        rc['vm_contract'] = (
            'Execute returns bool in AL: non-zero yields to the VM (pump sets state waiting=2 unless a nested '
            'frame was pushed, ctx+0x133==1, in which case state stays active=1); zero completes synchronously '
            'and pump calls post_exec 0x14448a1d0 (which consumes a registered Jump target ctx+0xb8).'
        )
        sem = {
            'source': source,
            'confidence': confidence,
            'summary': summary,
            'return_contract': rc,
            'handler_summary': hs,
            'excerpt_kind': 'ghidra_pseudocode',
            'excerpt': excerpt,
            'excerpt_sha256': _excerpt_sha(excerpt),
            'evidence_file': ev.get('file'),
            'curated': bool(curated),
        }
    out['semantics'] = sem
    # retain the raw curated field name for downstream compatibility
    out['curated_semantics'] = entry.get('curated_semantics')
    out['exact_vtable_entry'] = entry.get('exact_vtable_entry')
    return out


def enrich_condition(name, entry):
    out = dict(entry)
    schema = dict(entry.get('schema') or {})
    props = [dict(p) for p in schema.get('properties', [])]
    schema['properties'] = props
    missing = [p['name'] for p in props
               if p['name'] not in COND_BASE_NAMES and not p.get('observed', {}).get('present')]
    # We do not fabricate condition property offsets: report which properties were
    # never observed and defer offset identity to the embedded Evaluate excerpts.
    schema['property_offsets_independently_parsed'] = False
    schema['never_observed_usable_properties'] = missing
    out['schema'] = schema
    hs = entry.get('handler_summary') or {}
    ev = entry.get('evidence') or {}
    excerpt = ev.get('pseudocode_excerpt') or ''
    curated = entry.get('curated_semantics')
    if curated:
        summary = curated
        source = 'p38_curated_semantics'
        confidence = 'confirmed_decompiled_curated'
    else:
        summary = derive_condition_summary(entry)
        source = 'derived_from_decompiled_summary_and_excerpt'
        confidence = 'confirmed_handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed'
    out['semantics'] = {
        'source': source,
        'confidence': confidence,
        'summary': summary,
        'return_contract': {
            'class': 'boolean_condition',
            'raw_return_tokens': hs.get('returns_raw') or [],
            'vm_contract': (
                'Evaluate returns bool in AL. Wrapper 0x144486ff0 stores ctx weakptr at cond+0x2c, calls cond_eval '
                '0x144480730 and returns result XOR byte cond+0x28 (bNegate). Array helper 0x1444afbb0 ANDs '
                'conditions and returns false for an empty array. Slot84 is invoked natively when '
                '[UFunction+0xd8]&0x80 != 0, else via ProcessEvent slot74.'
            ),
        },
        'handler_summary': hs,
        'excerpt_kind': 'ghidra_pseudocode',
        'excerpt': excerpt,
        'excerpt_sha256': _excerpt_sha(excerpt),
        'evidence_file': ev.get('file'),
        'curated': bool(curated),
    }
    out['curated_semantics'] = curated
    out['exact_vtable_entry'] = entry.get('exact_vtable_entry')
    return out


def build_unknowns(inputs):
    status = {
        'U1_bp_unknown_commands': 'resolved_in_p09_via_decoded_kismet_bytecode',
        'U2_uncalled_native_schema_gap': 'open_nonblocking_for_shipped_scripts',
        'U3_runscript_missing_target': 'resolved_as_original_missing_target_defect',
        'U4_famdefeatsealed_target': 'partial_capstone_disassembly_target_body_not_decompiled',
        'U5_p09_vtable_reconciliation': 'resolved_255_of_255_match',
        'U6_schema_defaults_and_cbs_props': 'resolved_for_observed_cbs_ctors_cdo_dump_not_performed',
        'U7_bcs_condition_accessor_identity': 'open_nonblocking_offsets_observed_names_unresolved',
        'U8_long_bcs_handler_semantics': 'addressed_with_derived_structured_summaries_and_excerpts_downstream_callees_open',
        'U9_condition_schema_cbs_gaps': 'open_nonblocking_four_zero_export_cbs_conditions',
    }
    rows = []
    for u in inputs.get('unknowns_p38', []):
        r = dict(u)
        r['p09_status'] = status.get(u.get('id'), 'open')
        rows.append(r)
    rows.extend([
        {
            'id': 'P09_U10_bp_finish_execute_native_body',
            'summary': BP_FINISH_UNKNOWN,
            'p09_status': 'open_residual_within_resolved_bp_classes',
            'evidence': 'bp_program_text and commands[*].bp_resolved.steps call Class\'CBS_Command:FinishExecute\'; no separate native decompilation of that shared helper exists in the p09/p38 artifacts.',
            'next_probe': 'Resolve the CBS_Command:FinishExecute UFunction by FName/name-pool xref and decompile its native thunk; determine whether it invokes async callback 0x144486980 or only marks completion.',
        },
        {
            'id': 'P09_U11_command_property_layout_gaps',
            'summary': '7 native command classes have 5 schema property names without independently parsed offsets (BCS_ChobiCommand_Dialogue/DialogueNoVoice/VoiceSyncDialogue/AcceptDialogue/ChoiceDialogue: Speaker, Text; HideSubLevel/ShowSubLevel: Level, Wait, MaxWaitSeconds). 162/169 native command classes have full layout coverage for schema properties outside the 3 BCS base runtime properties.',
            'p09_status': 'open_nonblocking_layout_gap',
            'evidence': 'analysis/gameplay/eventscript_vm_inputs.json commands[*].schema.layout_missing_schema_properties; base CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase were not in the 173 class decompile digest.',
            'next_probe': 'Decompile the base constructors/classes CBS_Command_Dialogue and BCS_ChobiCommand_SubLevelBase from the shipping exe and append their field offsets for Speaker/Text/Level/Wait/MaxWaitSeconds.',
        },
        {
            'id': 'P09_U12_condition_property_offsets',
            'summary': 'Condition schema properties are validated by name/type and observed values, and Evaluate decompilation excerpts expose read offsets, but condition property offsets were not systematically parsed into a per-class offset table (unlike command classes).',
            'p09_status': 'open_nonblocking_table_gap',
            'evidence': 'conditions[*].schema has no property_layout; conditions[*].handler_summary.offsets and excerpts retain observed offsets (e.g. CBS_Condition_ArgInt Key/Op/Value at +0x38/+0x40/+0x44).',
            'next_probe': 'Parse condition constructor field writes for all 53 condition classes and map them to the schema properties using the same approach as command ctors.',
        },
    ])
    return rows


def build_summary(recovered, validation):
    cmds = recovered['commands']
    conds = recovered['conditions']
    curated_cmds = [n for n, c in cmds.items() if not c.get('bp') and c['semantics'].get('curated')]
    derived_cmds = [n for n, c in cmds.items() if not c.get('bp') and not c['semantics'].get('curated')]
    bp_cmds = [n for n, c in cmds.items() if c.get('bp')]
    curated_conds = [n for n, c in conds.items() if c['semantics'].get('curated')]
    derived_conds = [n for n, c in conds.items() if not c['semantics'].get('curated')]
    cond_used = [n for n, c in conds.items() if c.get('decoded_exports', 0) > 0]
    vm_core = recovered['execution_model']['vm_core']
    return {
        'vm_core_entries': len(vm_core),
        'vm_core_with_pseudocode': sum(1 for x in vm_core if 'pseudocode_excerpt' in (x.get('evidence') or {})),
        'vm_core_with_disassembly_only': [x['id'] for x in vm_core if 'disassembly_excerpt' in (x.get('evidence') or {}) and 'pseudocode_excerpt' not in (x.get('evidence') or {})],
        'command_classes_total': len(cmds),
        'command_classes_native': len(cmds) - len(bp_cmds),
        'command_classes_bp_resolved': len(bp_cmds),
        'command_classes_curated_native': len(curated_cmds),
        'command_classes_derived_native': len(derived_cmds),
        'command_classes_with_pseudocode_excerpt': sum(1 for c in cmds.values() if c['semantics'].get('excerpt')),
        'command_classes_with_kismet_program': len(bp_cmds),
        'condition_classes_total': len(conds),
        'condition_classes_used_in_scripts': len(cond_used),
        'condition_classes_unused': len(conds) - len(cond_used),
        'condition_classes_curated': len(curated_conds),
        'condition_classes_derived': len(derived_conds),
        'condition_classes_with_pseudocode_excerpt': sum(1 for c in conds.values() if c['semantics'].get('excerpt')),
        'all_native_command_handlers_have_excerpt': all(c['semantics'].get('excerpt') for c in cmds.values() if not c.get('bp')),
        'all_conditions_have_excerpt': all(c['semantics'].get('excerpt') for c in conds.values()),
        'command_families': dict(Counter(c['family'] for c in cmds.values())),
        'condition_families': dict(Counter(c['family'] for c in conds.values())),
        'bp_unused_cooked_packages': sorted(
            p['class_name'] for p in recovered['bp_resolution']['packages'].values() if not p.get('used_in_scripts')),
        'layout_gap_commands': sorted(n for n, c in cmds.items()
                                      if not c.get('bp') and not c['schema'].get('layout_complete_for_schema_properties')),
        'validation_126_scripts': validation['status'],
        'validation_failure_count': validation['failure_count'],
        'run_script_exports': recovered['validation_126_scripts']['run_script']['export_count'],
        'run_script_unresolved': recovered['validation_126_scripts']['run_script']['unresolved_count'],
    }


def build_bp_resolution(inputs):
    return {
        'method': 'CUE4Parse 1.2.2.202612 dump of cooked Blueprint packages -> decoded Kismet bytecode expressions -> p09 CFG/step recovery (work/p09/bp_cfg.py + bp_cfg.txt)',
        'base_dispatch': {
            'base_vtable_slot84_thunk': '0x144486700',
            'helper': '0x1444807a0',
            'ufunction_fname': '0x148ad2218',
            'process_event_slot74': '0x1414cf160',
            'rule': 'Base thunk calls BlueprintImplementableEvent Execute when [UFunction+0xd8]&0x80==0; BP classes have no native vtable/handler in the exe.',
        },
        'used_classes': {
            'BP_ChobiCommand_AddCoinBattleWin_C': 4,
            'BP_ChobiCommand_HideCoinUI_C': 6,
            'BP_ChobiCommand_ShowSelectGlassGuide_C': 3,
            'BP_ChobiCommand_HideSelectGlassGuide_C': 4,
        },
        'unused_cooked_packages': {
            'BP_ChobiCommand_ShowLetterBox_C': 'cooked package decoded; 0 exports in the 126 shipped scripts',
            'BP_ChobiCommand_HideLetterBox_C': 'cooked package decoded; 0 exports in the 126 shipped scripts',
        },
        'resolved': inputs.get('bp_resolved'),
        'packages': inputs.get('bp_packages'),
        'decoded_program_text': inputs.get('bp_program_text'),
        'confidence': 'decoded_kismet_bytecode_exact_for_programs; native CBS_Command:FinishExecute helper body residual open',
    }


def build_recovered(inputs, decoded, schema, handlers, source_hashes):
    commands = {n: enrich_command(n, c) for n, c in sorted(inputs['commands'].items())}
    conditions = {n: enrich_condition(n, c) for n, c in sorted(inputs['conditions'].items())}
    validation = validate_scripts(decoded, schema, inputs)
    vm_core = []
    for entry in inputs['vm_core']:
        e = dict(entry)
        ev = dict(e.get('evidence') or {})
        ev['excerpt_kind'] = 'disassembly' if 'disassembly_excerpt' in ev and 'pseudocode_excerpt' not in ev else 'ghidra_pseudocode'
        e['evidence'] = ev
        vm_core.append(e)
    bp_resolution = build_bp_resolution(inputs)
    defaults = inputs.get('defaults_and_omissions') or {}
    # explicit p54 ctor correction honored
    recovered = {
        'schema': SCHEMA_ID,
        'task': 'p09',
        'title': 'Recovered EventScript VM, dispatcher and command/condition handler semantics',
        'builder': 'tools/gameplay/build_eventscript_vm_recovered.py',
        'source_hashes': source_hashes,
        'provenance': {
            'executable': inputs['sources']['executable'],
            'work_artifacts': inputs['sources'].get('work_artifacts'),
            'repo_files': inputs['sources'].get('repo_files'),
            'tools': inputs['sources'].get('tools'),
            'provenance_notes': inputs['sources'].get('provenance_notes'),
        },
        'execution_model': {
            'vm_core': vm_core,
            'semantics': inputs['semantics'],
            'vtable_contract': inputs['vtable_contract'],
            'prior_cross_reference': inputs.get('cross_reference'),
        },
        'serialization': {
            'property_type_system': inputs.get('property_type_system'),
            'defaults_and_omissions': defaults,
            'catalog_summary': inputs.get('catalog_summary'),
            'catalog_validation': inputs.get('catalog_validation'),
            'execution_order_integrity': inputs.get('execution_order_integrity'),
            'references': inputs.get('references'),
            'missing_targets': inputs.get('missing_targets'),
            'anomalies': inputs.get('anomalies'),
            'exe_evidence': inputs.get('exe_evidence'),
        },
        'commands': commands,
        'conditions': conditions,
        'bp_resolution': bp_resolution,
        'validation_126_scripts': validation,
        'unknowns_and_blockers': build_unknowns(inputs),
        'prior_handler_catalog_r27': {
            'status_counts': (handlers.get('summary') or {}).get('by_status') or (handlers.get('summary') or {}),
            'superseded_by': 'this recovered dossier resolves generic_unknown via BP Kismet bytecode and documents all 173 command classes',
        },
    }
    recovered['summary'] = build_summary(recovered, validation)
    return recovered
