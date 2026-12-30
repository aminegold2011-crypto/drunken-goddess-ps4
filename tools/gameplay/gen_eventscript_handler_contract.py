#!/usr/bin/env python3
"""Generate the recovered EventScript handler-contract tables (task p17).

Reads the committed p09 dossier `analysis/gameplay/eventscript_vm_recovered.json`
and independently cross-checks every class export count against the committed
126-script decode `analysis/gameplay/event_scripts_decoded.json`.  Emits:

  * analysis/gameplay/eventscript_handler_contract.json
  * docs/gameplay/eventscript_handler_contract.md

The contract flattens, for all 173 command classes and 53 condition classes:
dispatch/execute/evaluate addresses, return-contract classification, compact
schema properties/types/layout, observed usage/default omissions, curated
semantics summaries, the 4 Blueprint Kismet resolutions, constructor defaults,
and the RunScript missing-target contract.  Full pseudocode excerpts and
per-value observed histograms stay in the p09 dossier and are referenced by
hash instead of duplicated here.  No original game binaries or media are read.

Usage:
  python tools/gameplay/gen_eventscript_handler_contract.py          # write
  python tools/gameplay/gen_eventscript_handler_contract.py --check  # verify
Exit code 0 = success / files match, 1 = drift or mismatch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECOVERED_REL = 'analysis/gameplay/eventscript_vm_recovered.json'
DECODED_REL = 'analysis/gameplay/event_scripts_decoded.json'
OUT_JSON_REL = 'analysis/gameplay/eventscript_handler_contract.json'
OUT_DOC_REL = 'docs/gameplay/eventscript_handler_contract.md'

CONTRACT_SCHEMA = 'dgps4.eventscript_handler_contract/1'

HANDLER_KEYS = (
    'vtable', 'slot84_va', 'slot84_offset', 'execute_va', 'execute_size',
    'evaluate_va', 'evaluate_size', 'size_basis', 'ctor_va',
    'registration_func_va', 'register_native_va', 'in_schema',
    'vtable_name_slot', 'shared_handler_with', 'other_virtuals', 'slots_count',
    'class_size', 'module',
)
VTABLE_ENTRY_KEYS = ('source', 'slot74', 'slot83', 'slots')

SCHEMA_KEYS = (
    'mapped', 'mapping_chain', 'properties', 'own_properties',
    'property_layout', 'layout_source', 'layout_complete_for_own_properties',
    'unmapped_own_properties', 'layout_missing_schema_properties',
    'layout_complete_for_schema_properties', 'property_offsets_independently_parsed',
    'never_observed_usable_properties',
)
PROP_KEYS = ('index', 'name', 'type', 'inherited', 'observed', 'offset', 'layout_type')
OBSERVED_PROP_KEYS = ('present', 'omitted', 'distinct_values', 'shapes')

OBSERVED_KEYS = (
    'export_count', 'script_count', 'top_level_export_count',
    'nested_export_count', 'never_serialized_properties', 'example',
)
EXAMPLE_KEYS = ('script', 'export_index', 'name', 'outer_export_index', 'top_level_order')

SEMANTICS_KEYS = ('source', 'confidence', 'summary', 'curated', 'evidence_file',
                  'excerpt_kind', 'excerpt_sha256')

RETURN_CONTRACT_KEYS = (
    'class', 'raw_tokens', 'literal_true_tokens', 'literal_false_tokens',
    'dynamic_tokens', 'raw_return_tokens', 'note', 'vm_contract', 'slot84_thunk',
    'finish_execute_call_confirmed',
)

SERIALIZATION_SMALL_KEYS = (
    'serialization_model', 'ctor_correction_note', 'observed_literal_counts',
    'never_serialized_property_frequency', 'hide_comic_blackout_wait_true_exports',
    'backward_jump_exports',
)

VALIDATION_KEYS = (
    'counts', 'class_coverage', 'handler_bindings', 'object_references',
    'serialized_properties', 'run_script', 'backward_jumps', 'bp_command_usage',
    'special_scripts', 'all_checks_passed', 'failure_count', 'failures',
    'validated_scripts', 'status',
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def render_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1) + '\n'


def pick(src: dict, keys) -> dict:
    return {k: src[k] for k in keys if k in src and src[k] is not None}


def compact_handler(handler, exact_vtable):
    if not handler:
        return None
    out = pick(handler, HANDLER_KEYS)
    if exact_vtable:
        out['vtable_entry'] = pick(exact_vtable, VTABLE_ENTRY_KEYS)
    return out


def compact_property(prop: dict) -> dict:
    out = pick(prop, PROP_KEYS)
    obs = prop.get('observed')
    if isinstance(obs, dict):
        out['observed'] = pick(obs, OBSERVED_PROP_KEYS)
    return out


def compact_schema(schema: dict) -> dict:
    out = {}
    for key in SCHEMA_KEYS:
        if key not in schema:
            continue
        val = schema[key]
        if key == 'properties':
            out[key] = [compact_property(p) for p in val]
        else:
            out[key] = val
    return out


def compact_observed(observed: dict) -> dict:
    out = pick(observed, OBSERVED_KEYS)
    if isinstance(out.get('example'), dict):
        out['example'] = pick(out['example'], EXAMPLE_KEYS)
    return out


def compact_return_contract(rc) -> dict:
    if not isinstance(rc, dict):
        return {}
    out = {}
    for key in RETURN_CONTRACT_KEYS:
        if key in rc and rc[key] not in (None, [], ''):
            out[key] = rc[key]
    # Preserve explicit empty token lists for implementation checks.
    for key in ('raw_tokens', 'literal_true_tokens', 'literal_false_tokens',
                'dynamic_tokens', 'raw_return_tokens'):
        if key in rc and key not in out:
            out[key] = rc[key]
    return out


def compact_semantics(sem: dict) -> dict:
    if not isinstance(sem, dict):
        return {}
    out = {}
    for key in SEMANTICS_KEYS:
        if key in sem and sem[key] is not None:
            out[key] = sem[key]
    if 'return_contract' in sem:
        out['return_contract'] = compact_return_contract(sem['return_contract'])
    summary = sem.get('handler_summary')
    if isinstance(summary, dict):
        out['handler_summary'] = summary
    return out


def build_decoded_crosscheck(decoded: dict, recovered: dict):
    """Recount classes and properties directly from the 126-script decode."""
    counts = Counter()
    roots = Counter()
    props_total = 0
    script_count = len(decoded['assets'])
    exports_total = 0
    for asset in decoded['assets']:
        for export in asset['exports']:
            cnt_class = export.get('class_name')
            counts[cnt_class] += 1
            exports_total += 1
            props_total += len(export.get('properties') or [])
            if export.get('is_root'):
                roots[cnt_class] += 1

    mismatches = []
    for name, entry in sorted(recovered['commands'].items()):
        actual = counts.get(name, 0)
        if actual != entry.get('decoded_exports'):
            mismatches.append(['command', name, entry.get('decoded_exports'), actual])
    for name, entry in sorted(recovered['conditions'].items()):
        actual = counts.get(name, 0)
        if actual != entry.get('decoded_exports'):
            mismatches.append(['condition', name, entry.get('decoded_exports'), actual])
    if mismatches:
        raise ValueError('p09 decoded_exports disagrees with decoded scripts: %r' % (mismatches[:10],))

    known = set(recovered['commands']) | set(recovered['conditions'])
    extra = {k: v for k, v in counts.items() if k not in known}
    command_exports = sum(counts.get(k, 0) for k in recovered['commands'])
    condition_exports = sum(counts.get(k, 0) for k in recovered['conditions'])
    root_exports = sum(roots.values())
    if extra != {'CBS_ScriptAsset': root_exports}:
        raise ValueError('unexpected extra export classes: %r' % (extra,))
    result = {
        'scripts': script_count,
        'exports_total': exports_total,
        'root_exports': root_exports,
        'root_class': 'CBS_ScriptAsset' if roots.get('CBS_ScriptAsset') == root_exports else None,
        'command_exports': command_exports,
        'condition_exports': condition_exports,
        'properties_total': props_total,
        'command_classes_used': sum(1 for k in recovered['commands'] if counts.get(k, 0) > 0),
        'condition_classes_used': sum(1 for k in recovered['conditions'] if counts.get(k, 0) > 0),
        'condition_classes_unused': sorted(k for k in recovered['conditions'] if counts.get(k, 0) == 0),
        'all_class_export_counts_match_p09': True,
        'unclassified_classes': [],
        'per_class_export_counts': {k: v for k, v in sorted(counts.items())},
    }
    if result['root_class'] is None:
        raise ValueError('unexpected root export classes: %r' % (dict(roots),))
    return result


def compact_ctor_defaults(defaults: list) -> list:
    out = []
    for item in defaults:
        fields = []
        for field in item.get('fields', []):
            obs = field.get('observed') or {}
            fields.append({
                'property': field.get('property'),
                'offset': field.get('offset'),
                'value': field.get('value'),
                'encoding': field.get('encoding'),
                'observed': {
                    'present': obs.get('present'),
                    'omitted': obs.get('omitted'),
                    'export_count': obs.get('export_count'),
                    'distinct': obs.get('distinct'),
                },
                'default_comparison_supported': field.get('default_comparison_supported'),
                'explicit_present_equals_default': field.get('explicit_present_equals_default'),
                'omission_consistent_with_ctor_default': field.get('omission_consistent_with_ctor_default'),
            })
        out.append({
            'class': item.get('class'),
            'ctor_va': item.get('ctor_va'),
            'evidence': item.get('evidence'),
            'fields': fields,
        })
    return sorted(out, key=lambda x: x['class'])


def compact_bp_resolution(recovered: dict) -> dict:
    bp = recovered['bp_resolution']
    resolved = {}
    for name, res in sorted(bp['resolved'].items()):
        entry = dict(res)
        entry['class'] = name
        resolved[name] = entry
    return {
        'method': bp.get('method'),
        'base_dispatch': bp.get('base_dispatch'),
        'used_classes': bp.get('used_classes'),
        'unused_cooked_packages': bp.get('unused_cooked_packages'),
        'resolved': resolved,
        'confidence': bp.get('confidence'),
    }


def build_contract(recovered_path: Path, decoded_path: Path) -> dict:
    recovered = load_json(recovered_path)
    decoded = load_json(decoded_path)
    decoded_check = build_decoded_crosscheck(decoded, recovered)

    execution = recovered['execution_model']
    commands = {}
    for name, c in sorted(recovered['commands'].items()):
        sem = c.get('semantics') or {}
        rc = compact_return_contract(sem.get('return_contract'))
        entry = {
            'name': name,
            'family': c.get('family'),
            'kind': c.get('kind'),
            'parent': c.get('parent'),
            'category': c.get('category'),
            'event_kind': c.get('event_kind'),
            'decoded_exports': c.get('decoded_exports'),
            'handler': compact_handler(c.get('handler'), c.get('exact_vtable_entry')),
            'return_contract': rc,
            'semantics': compact_semantics(sem),
            'schema': compact_schema(c.get('schema') or {}),
            'observed': compact_observed(c.get('observed') or {}),
        }
        if c.get('bp'):
            entry['bp'] = True
            entry['dispatch'] = c.get('dispatch')
            bp_res = dict(c.get('bp_resolved') or {})
            entry['bp_resolution'] = bp_res
            entry['occurrences'] = c.get('occurrences') or []
        if 'handler_meta' in c:
            entry['handler_meta'] = c.get('handler_meta')
        if c.get('evidence', {}).get('file'):
            entry['evidence_file'] = c['evidence']['file']
        commands[name] = entry

    conditions = {}
    for name, c in sorted(recovered['conditions'].items()):
        sem = c.get('semantics') or {}
        entry = {
            'name': name,
            'family': c.get('family'),
            'kind': c.get('kind'),
            'parent': c.get('parent'),
            'decoded_exports': c.get('decoded_exports'),
            'handler': compact_handler(c.get('handler'), c.get('exact_vtable_entry')),
            'return_contract': compact_return_contract(sem.get('return_contract')),
            'semantics': compact_semantics(sem),
            'schema': compact_schema(c.get('schema') or {}),
            'observed': compact_observed(c.get('observed') or {}),
        }
        if c.get('evidence', {}).get('file'):
            entry['evidence_file'] = c['evidence']['file']
        conditions[name] = entry

    cmd_return_classes = Counter(e['return_contract'].get('class') for e in commands.values())
    cond_return_classes = Counter(e['return_contract'].get('class') for e in conditions.values())
    cmd_families = Counter(e['family'] for e in commands.values())
    cond_families = Counter(e['family'] for e in conditions.values())
    cmd_categories = Counter(e['category'] for e in commands.values())

    native_cmds = [e for e in commands.values() if e['family'] != 'BP']
    bp_cmds = [e for e in commands.values() if e['family'] == 'BP']
    summary = {
        'commands_total': len(commands),
        'conditions_total': len(conditions),
        'command_families': dict(sorted(cmd_families.items())),
        'condition_families': dict(sorted(cond_families.items())),
        'command_categories': dict(sorted(cmd_categories.items())),
        'command_return_classes': dict(sorted(cmd_return_classes.items())),
        'condition_return_classes': dict(sorted(cond_return_classes.items())),
        'native_commands_with_execute_va': sum(
            1 for e in native_cmds
            if isinstance(e['handler'], dict) and e['handler'].get('execute_va')),
        'bp_commands_with_resolution': sum(
            1 for e in bp_cmds
            if isinstance(e.get('bp_resolution'), dict) and e['bp_resolution'].get('steps')),
        'conditions_with_evaluate_va': sum(
            1 for e in conditions.values()
            if isinstance(e['handler'], dict) and e['handler'].get('evaluate_va')),
        'commands_with_curated_semantics': sum(
            1 for e in commands.values() if (e['semantics'] or {}).get('curated')),
        'conditions_with_curated_semantics': sum(
            1 for e in conditions.values() if (e['semantics'] or {}).get('curated')),
        'commands_with_decoded_kismet_semantics': sum(
            1 for e in commands.values()
            if (e['semantics'] or {}).get('source') == 'decoded_kismet_bytecode'),
        'commands_with_mapped_schema': sum(
            1 for e in commands.values() if e['schema'].get('mapped')),
        'commands_with_unmapped_schema': sorted(
            name for name, e in commands.items() if not e['schema'].get('mapped')),
        'conditions_with_mapped_schema': sum(
            1 for e in conditions.values() if e['schema'].get('mapped')),
        'conditions_with_unmapped_schema': sorted(
            name for name, e in conditions.items() if not e['schema'].get('mapped')),
        'command_schema_properties_total': sum(
            len(e['schema'].get('properties') or []) for e in commands.values()),
        'condition_schema_properties_total': sum(
            len(e['schema'].get('properties') or []) for e in conditions.values()),
        'commands_with_layout_gaps': sorted(
            name for name, e in commands.items()
            if not e['schema'].get('layout_complete_for_own_properties', True)
            or not e['schema'].get('layout_complete_for_schema_properties', True)
        ),
        'constructor_default_classes': len(recovered['serialization']['defaults_and_omissions']['native_ctor_defaults']),
        'constructor_default_fields': sum(
            len(x.get('fields', [])) for x in recovered['serialization']['defaults_and_omissions']['native_ctor_defaults']),
        'missing_run_script_targets': recovered['serialization']['missing_targets']['unresolved_count'],
        'run_script_exports': recovered['serialization']['missing_targets']['run_script_export_count'],
        'run_script_resolved': recovered['serialization']['missing_targets']['resolved_count'],
        'validation_126_scripts': recovered['validation_126_scripts']['status'],
        'unknowns_count': len(recovered['unknowns_and_blockers']),
    }

    execution_contract = {
        'execution_model': execution['semantics']['execution_model'],
        'condition_evaluation': execution['semantics']['condition_evaluation'],
        'state_enum': execution['semantics']['state_enum'],
        'command_runtime_fields': execution['semantics']['command_runtime_fields'],
        'context_layout': execution['semantics']['context_layout'],
        'cbs_builtins': execution['semantics']['cbs_builtins'],
        'cbs_command_notes': execution['semantics']['cbs_command_notes'],
        'cbs_condition_notes': execution['semantics']['cbs_condition_notes'],
        'bcs_command_notes': execution['semantics']['bcs_command_notes'],
        'bcs_condition_notes': execution['semantics']['bcs_condition_notes'],
        'vm_core': [
            {k: v for k, v in item.items() if k != 'evidence'}
            for item in execution['vm_core']
        ],
        'vtable_contract': execution['vtable_contract'],
    }

    serialization = recovered['serialization']
    defaults = serialization.get('defaults_and_omissions') or {}
    anomalies = serialization.get('anomalies') or {}
    unknown_anomaly_counts = {
        k: len(v) for k, v in anomalies.items() if isinstance(v, list)
    }
    serialization_contract = pick(defaults, SERIALIZATION_SMALL_KEYS)
    serialization_contract['execution_order_integrity'] = serialization.get('execution_order_integrity')
    serialization_contract['property_type_system'] = serialization.get('property_type_system')
    serialization_contract['catalog_summary'] = serialization.get('catalog_summary')
    serialization_contract['catalog_validation'] = serialization.get('catalog_validation')
    serialization_contract['anomaly_counts'] = unknown_anomaly_counts
    serialization_contract['references_summary'] = {
        k: v for k, v in (serialization.get('references') or {}).items()
        if k not in ('by_source_class', 'by_target_class', 'by_source_property', 'top_targets')
    }

    validation = recovered['validation_126_scripts']
    validation_summary = {k: validation[k] for k in VALIDATION_KEYS if k in validation}
    validation_summary['validated_script_count'] = len(validation.get('per_script') or [])
    validation_summary['all_126_scripts_validated'] = (
        len(validation.get('per_script') or []) == 126
        and validation.get('validated_scripts') == 126
    )

    contract = {
        'schema': CONTRACT_SCHEMA,
        'task': 'p17',
        'helper': 'agent-48',
        'purpose': 'Recovered per-handler dispatch/return/schema contract tables for the EventScript VM (derived from p09; no invented semantics).',
        'generated_from': {
            'recovered_dossier': {
                'path': RECOVERED_REL,
                'bytes': recovered_path.stat().st_size,
                'sha256': sha256_file(recovered_path),
                'schema': recovered.get('schema'),
                'task': recovered.get('task'),
            },
            'decoded_scripts': {
                'path': DECODED_REL,
                'bytes': decoded_path.stat().st_size,
                'sha256': sha256_file(decoded_path),
                'schema': decoded.get('schema'),
            },
            'generator': 'tools/gameplay/gen_eventscript_handler_contract.py',
            'note': 'Pseudocode excerpts and per-value observed histograms remain in p09 dossier; this file carries the implementation contract and evidence references only.',
        },
        'summary': summary,
        'decoded_cross_check': decoded_check,
        'execution_contract': execution_contract,
        'commands': commands,
        'conditions': conditions,
        'bp_command_resolution': compact_bp_resolution(recovered),
        'constructor_defaults': compact_ctor_defaults(
            serialization['defaults_and_omissions']['native_ctor_defaults']),
        'missing_target_contract': {
            **serialization['missing_targets'],
            'search_target_export': {
                'script': 'Search/CS_Serach_ConfirmFinishSearch',
                'export_index': 44,
                'name': 'CBS_Command_RunScript_0',
                'outer_export_index': 20,
                'target_asset_path': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00',
                'resolved': False,
            },
        },
        'serialization_contract': serialization_contract,
        'validation_126_scripts': validation_summary,
        'unknowns_and_blockers': recovered['unknowns_and_blockers'],
    }
    return contract


def render_doc(contract: dict) -> str:
    s = contract['summary']
    lines = []
    lines.append('# EventScript recovered handler contract (p17 helper: agent-48)')
    lines.append('')
    lines.append('Generated by `tools/gameplay/gen_eventscript_handler_contract.py` from the')
    lines.append('committed p09 dossier and the 126-script decode. Do not edit by hand;')
    lines.append('regenerate and run `--check` after p09 updates.')
    lines.append('')
    lines.append('Artifacts:')
    lines.append('')
    lines.append('- `analysis/gameplay/eventscript_handler_contract.json` (machine contract)')
    lines.append('- `analysis/gameplay/eventscript_vm_recovered.json` (p09 source dossier, sha256 `%s`)' % contract['generated_from']['recovered_dossier']['sha256'])
    lines.append('- `analysis/gameplay/event_scripts_decoded.json` (126 scripts, sha256 `%s`)' % contract['generated_from']['decoded_scripts']['sha256'])
    lines.append('')
    lines.append('## Coverage summary')
    lines.append('')
    lines.append('| Item | Count |')
    lines.append('| --- | ---: |')
    for key in ('commands_total', 'conditions_total', 'native_commands_with_execute_va',
                'bp_commands_with_resolution', 'conditions_with_evaluate_va',
                'commands_with_curated_semantics', 'conditions_with_curated_semantics',
                'commands_with_decoded_kismet_semantics',
                'commands_with_mapped_schema', 'conditions_with_mapped_schema',
                'command_schema_properties_total', 'condition_schema_properties_total',
                'constructor_default_classes', 'constructor_default_fields',
                'run_script_exports', 'run_script_resolved', 'missing_run_script_targets',
                'unknowns_count'):
        lines.append('| %s | %s |' % (key, s.get(key)))
    lines.append('')
    lines.append('Command families: `%s`. Condition families: `%s`.' % (
        json.dumps(s['command_families'], sort_keys=True),
        json.dumps(s['condition_families'], sort_keys=True)))
    lines.append('')
    lines.append('Command return-contract classes:')
    lines.append('')
    lines.append('| Return class | Commands |')
    lines.append('| --- | ---: |')
    for cls, count in sorted(s['command_return_classes'].items()):
        lines.append('| `%s` | %d |' % (cls, count))
    lines.append('')
    lines.append('Condition return-contract classes: `%s`.' % json.dumps(
        s['condition_return_classes'], sort_keys=True))
    lines.append('')
    lines.append('Decoded export cross-check: %d scripts, %d exports (%d roots, %d commands, %d conditions), %d properties; all %d command and %d condition class counts match p09 byte-for-byte.' % (
        contract['decoded_cross_check']['scripts'],
        contract['decoded_cross_check']['exports_total'],
        contract['decoded_cross_check']['root_exports'],
        contract['decoded_cross_check']['command_exports'],
        contract['decoded_cross_check']['condition_exports'],
        contract['decoded_cross_check']['properties_total'],
        s['commands_total'], s['conditions_total']))
    lines.append('')
    lines.append('Layout-gap command classes (%d): %s.' % (
        len(s['commands_with_layout_gaps']),
        ', '.join('`%s`' % x for x in s['commands_with_layout_gaps'])))
    lines.append('')
    lines.append('Unmapped schema command classes (%d): %s.' % (
        len(s['commands_with_unmapped_schema']),
        ', '.join('`%s`' % x for x in s['commands_with_unmapped_schema'])))
    lines.append('')
    lines.append('Unmapped schema condition classes (%d): %s.' % (
        len(s['conditions_with_unmapped_schema']),
        ', '.join('`%s`' % x for x in s['conditions_with_unmapped_schema'])))
    lines.append('')
    lines.append('Semantics provenance: %d native command classes carry p38 `curated` semantics, %d BP command classes carry `decoded_kismet_bytecode` semantics, and %d condition classes carry `curated` semantics. The %d native derived command summaries come from decompiled handler summaries/excerpts.' % (
        s['commands_with_curated_semantics'], s['commands_with_decoded_kismet_semantics'],
        s['conditions_with_curated_semantics'],
        s['commands_total'] - s['commands_with_curated_semantics'] - s['commands_with_decoded_kismet_semantics']))
    lines.append('')
    lines.append('## Blueprint command resolution')
    lines.append('')
    lines.append('| Class | Exports | Entry offset | Steps | Finish call |')
    lines.append('| --- | ---: | ---: | ---: | --- |')
    bp_resolved = contract['bp_command_resolution']['resolved']
    for name in sorted(contract['bp_command_resolution']['used_classes']):
        res = bp_resolved.get(name) or {}
        lines.append('| `%s` | %d | %s | %s | `%s` |' % (
            name, contract['commands'][name]['decoded_exports'],
            res.get('entry_offset'), len(res.get('steps') or []),
            res.get('finish_call')))
    lines.append('')
    lines.append('Unused cooked packages (decoded, 0 exports in the 126 scripts): %s.' % ', '.join(
        '`%s`' % x for x in sorted(contract['bp_command_resolution']['unused_cooked_packages'])))
    lines.append('')
    lines.append('## Constructor defaults and omissions')
    lines.append('')
    lines.append('| Class | Property | Offset | Default | Present | Omitted | Consistent |')
    lines.append('| --- | --- | --- | --- | ---: | ---: | --- |')
    for item in contract['constructor_defaults']:
        for field in item['fields']:
            obs = field.get('observed') or {}
            lines.append('| `%s` | `%s` | %s | `%s` | %s | %s | %s |' % (
                item['class'], field['property'], field['offset'],
                json.dumps(field['value'], ensure_ascii=False), obs.get('present'),
                obs.get('omitted'), field.get('omission_consistent_with_ctor_default')))
    unsupported_default_cmp = [
        (item['class'], field['property'])
        for item in contract['constructor_defaults']
        for field in item['fields']
        if not field.get('default_comparison_supported')
    ]
    if unsupported_default_cmp:
        lines.append('')
        lines.append('Defaults not directly comparable against decoded values (`default_comparison_supported=false` in JSON): %s. Omission consistency is still verified from the observed exports.' % ', '.join(
            '`%s.%s`' % pair for pair in unsupported_default_cmp))
    lines.append('')
    lines.append('## Missing RunScript target contract')
    lines.append('')
    mt = contract['missing_target_contract']
    lines.append('- RunScript exports: %d; resolved: %d; unresolved: %d (distinct target assets: %d).' % (
        mt['run_script_export_count'], mt['resolved_count'], mt['unresolved_count'],
        mt['distinct_target_assets']))
    for u in mt['unresolved']:
        lines.append('- Unresolved: script `%s`, export %s `%s`, outer export %s, top_level_order %s, target `%s`.' % (
            u['script'], u['export_index'], u['name'], u['outer_export_index'],
            u['top_level_order'], u['target_path']))
    nb = mt['native_missing_target_behavior']
    lines.append('- Native behavior (%s): %s' % (nb['confidence'], nb['behavior']))
    lines.append('- Non-aliasing: %s' % mt['non_aliasing_note'])
    lines.append('')
    lines.append('## Validation and blockers')
    lines.append('')
    lines.append('126-script validation status: **%s** (validated scripts: %s, failures: %s).' % (
        s['validation_126_scripts'], contract['validation_126_scripts'].get('validated_scripts'),
        contract['validation_126_scripts'].get('failure_count')))
    lines.append('')
    lines.append('Open unknowns/blockers carried from p09:')
    lines.append('')
    for u in contract['unknowns_and_blockers']:
        lines.append('- `%s` (%s): %s' % (u.get('id'), u.get('p09_status'), u.get('summary')))
    lines.append('')
    lines.append('## Regenerate and verify')
    lines.append('')
    lines.append('```')
    lines.append('python tools/gameplay/gen_eventscript_handler_contract.py')
    lines.append('python tools/gameplay/gen_eventscript_handler_contract.py --check')
    lines.append('python -m unittest tests.gameplay.test_eventscript_handler_contract -v')
    lines.append('```')
    lines.append('')
    return '\n'.join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true',
                        help='regenerate in memory and compare with committed outputs')
    parser.add_argument('--recovered', default=str(ROOT / RECOVERED_REL))
    parser.add_argument('--decoded', default=str(ROOT / DECODED_REL))
    args = parser.parse_args(argv)

    contract = build_contract(Path(args.recovered), Path(args.decoded))
    json_text = render_json(contract)
    doc_text = render_doc(contract)

    outputs = {
        ROOT / OUT_JSON_REL: json_text,
        ROOT / OUT_DOC_REL: doc_text,
    }
    if args.check:
        drift = []
        for path, expected in outputs.items():
            try:
                actual = path.read_text(encoding='utf-8')
            except FileNotFoundError:
                drift.append('%s missing' % path)
                continue
            if actual != expected:
                drift.append('%s differs from regenerated output' % path)
        if drift:
            for item in drift:
                print('FAIL  %s' % item, file=sys.stderr)
            return 1
        print('PASS  handler contract matches regenerated output (%s, %s)' % (
            OUT_JSON_REL, OUT_DOC_REL))
        return 0
    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='\n')
        print('wrote %s (%d bytes, sha256 %s)' % (
            path.relative_to(ROOT).as_posix(),
            len(text.encode('utf-8')),
            hashlib.sha256(text.encode('utf-8')).hexdigest()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
