#!/usr/bin/env python3
"""Core data builder for the recovered EventScript VM dossier (task p09).

Reads only committed derived inputs and produces the recovered JSON object.
No original game binaries or media are read or written here.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

VM_BASE_NAMES = {'RequiredContextClass', 'ActiveInstance', 'TimerWorld'}
COND_BASE_NAMES = {'bNegate', 'ActiveInstance'}
BP_FINISH_UNKNOWN = (
    'BP programs call parent CBS_Command:FinishExecute, but its native body was '
    'not separately decompiled in p09; the call target is confirmed in Kismet '
    'bytecode, runtime completion timing of the shared helper remains a next probe.'
)


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode('utf-8')


def classify_returns(raw_tokens) -> dict:
    """Classify decompiler return expressions without inventing path behavior."""
    tokens = list(raw_tokens or [])
    if not tokens or tokens == ['']:
        return {
            'class': 'void_or_unspecified',
            'raw_tokens': tokens,
            'note': 'Ghidra inferred no scalar return; AL at exit is not constrained by the excerpt.',
        }
    false_tokens, true_tokens, dynamic_tokens = [], [], []
    for tok in tokens:
        t = str(tok)
        if t in ('0', 'false', '0x0') or '0xffffffffffffff00' in t or '0xffffff00' in t:
            false_tokens.append(t)
        elif t in ('1', 'true', '0x1'):
            true_tokens.append(t)
        else:
            dynamic_tokens.append(t)
    if true_tokens and false_tokens:
        cls = 'returns_true_and_false'
    elif false_tokens and not dynamic_tokens:
        cls = 'returns_false'
    elif true_tokens and not dynamic_tokens:
        cls = 'returns_true'
    elif false_tokens and dynamic_tokens:
        cls = 'returns_false_or_dynamic'
    elif true_tokens and dynamic_tokens:
        cls = 'returns_true_or_dynamic'
    else:
        cls = 'returns_dynamic_bool'
    return {
        'class': cls,
        'raw_tokens': tokens,
        'literal_true_tokens': true_tokens,
        'literal_false_tokens': false_tokens,
        'dynamic_tokens': dynamic_tokens,
        'note': 'AL is the command Execute boolean: non-zero yields to the VM, zero completes and runs post_exec.',
    }


def derive_command_summary(entry: dict) -> str:
    hand = entry.get('handler') or {}
    hs = entry.get('handler_summary') or {}
    va = hand.get('execute_va') or 'unknown'
    if va == '0x144480680':
        return (
            'Shared no-op leaf handler 0x144480680 (3 bytes: `xor al,al; ret`): returns false, '
            'so the VM pump calls post_exec 0x14448a1d0 and immediately advances.'
        )
    bits = []
    size = hand.get('execute_size')
    insns = hs.get('reachable_insns')
    if size is not None and insns is not None:
        bits.append(f'decompiled Execute at {va} ({size} bytes; {insns} reachable instructions)')
    else:
        bits.append(f'decompiled Execute at {va}')
    callees = hs.get('callees') or []
    if callees:
        bits.append('direct callees ' + ', '.join(callees))
    offsets = hs.get('offsets') or []
    if offsets:
        bits.append('command/runtime field offsets read or written: ' + ', '.join(offsets))
    strings = hs.get('strings') or []
    if strings:
        clean = [s.replace('\n', ' ')[:120] for s in strings]
        bits.append('diagnostic strings: ' + '; '.join(clean))
    rc = classify_returns(hs.get('returns_raw'))
    bits.append('return-expression class ' + rc['class'] + ' (' + ', '.join(map(str, rc['raw_tokens'])) + ')')
    summary = '; '.join(bits) + '. Full registered pseudocode excerpt is embedded; downstream callee semantics are not individually reversed in this pass.'
    if entry.get('handler_meta', {}).get('evidence'):
        summary += ' Prior r27 catalog note: ' + str(entry['handler_meta']['evidence'])
    return summary


def derive_condition_summary(entry: dict) -> str:
    hand = entry.get('handler') or {}
    hs = entry.get('handler_summary') or {}
    va = hand.get('evaluate_va') or 'unknown'
    size = hand.get('evaluate_size')
    sig = hs.get('signature')
    bits = [f'decompiled Evaluate at {va} ({size} bytes' + (f'; {sig}' if sig else '') + ')']
    if hs.get('reachable_insns') is not None:
        bits[0] += f'; {hs["reachable_insns"]} reachable instructions'
    bits[0] += ''
    callees = hs.get('callees') or []
    if callees:
        bits.append('direct callees ' + ', '.join(callees))
    offsets = hs.get('offsets') or []
    if offsets:
        bits.append('condition/runtime offsets: ' + ', '.join(offsets))
    tokens = hs.get('returns_raw') or []
    bits.append('return expressions: ' + ', '.join(map(str, tokens)))
    return '; '.join(bits) + '. Full pseudocode excerpt is embedded; condition result is XORed with bNegate (cond+0x28) by wrapper 0x144486ff0.'


# ---------------------------------------------------------------------------
# Independent validation over the 126 decoded scripts
# ---------------------------------------------------------------------------

def _walk_refs(value, out):
    if isinstance(value, dict):
        if 'package_index' in value and 'name' in value:
            out.append(value)
        else:
            for v in value.values():
                _walk_refs(v, out)
    elif isinstance(value, list):
        for v in value:
            _walk_refs(v, out)


def _prop_map(export):
    return {p['name']: p['value'] for p in export.get('properties', [])}


def validate_scripts(decoded, schema, inputs) -> dict:
    """Independently derive all script/count/coverage checks from decoded JSON."""
    assets = decoded['assets']
    assets_by_path = {a['asset_path']: a for a in assets}
    failures = []
    checks = {}
    command_used = Counter()
    condition_used = Counter()
    root_count = command_count = condition_count = property_count = 0
    top_level_nodes = subobjects = 0
    ref_total = ref_resolved = ref_dangling = 0
    ref_target_count = Counter()
    non_root_exports = 0
    outer_errors = 0
    unreachable_non_root = 0
    order_errors = 0
    exec_order_entries = 0
    mapped_prop_count = mismatch_prop_count = missing_prop_count = 0
    unknown_class_exports = 0
    missing_handler_bindings = 0
    per_script = []

    for asset in assets:
        exports = asset['exports']
        ex_by_idx = {e['export_index']: e for e in exports}
        root = asset['root_export_index']
        root_count += 1
        property_count += sum(len(e.get('properties', [])) for e in exports)
        top_level_nodes += sum(1 for e in exports if e.get('top_level_order') is not None)
        subobjects += sum(1 for e in exports if e.get('top_level_order') is None and e['export_index'] != root)

        # root / execution order checks
        if root not in ex_by_idx:
            failures.append(f"{asset['asset_path']}: root export {root} missing")
        else:
            r = ex_by_idx[root]
            if r.get('class_name') != 'CBS_ScriptAsset' or not r.get('is_root'):
                failures.append(f"{asset['asset_path']}: root export is not CBS_ScriptAsset root")
        for idx, name in zip(asset.get('execution_order_export_indices', []),
                             asset.get('execution_order_names', [])):
            exec_order_entries += 1
            e = ex_by_idx.get(idx)
            if e is None or e.get('name') != name or e.get('top_level_order') is None:
                order_errors += 1
                failures.append(f"{asset['asset_path']}: execution_order entry {idx}/{name} invalid")

        # outer chains reach root
        for e in exports:
            if e['export_index'] == root:
                continue
            non_root_exports += 1
            cur = e
            seen = set()
            ok = False
            while cur is not None and cur['export_index'] not in seen:
                seen.add(cur['export_index'])
                oi = cur.get('outer_export_index')
                if oi is None or oi not in ex_by_idx:
                    break
                if oi == root:
                    ok = True
                    break
                cur = ex_by_idx[oi]
            if not ok:
                outer_errors += 1
                failures.append(f"{asset['asset_path']}: export {e['export_index']} outer chain does not reach root")

        # references / reachability
        referenced_targets = Counter()
        reachable = {root}
        stack = [root]
        while stack:
            i = stack.pop()
            out = []
            _walk_refs(ex_by_idx[i].get('properties', []), out)
            for r in out:
                j = r['package_index'] - 1
                if j in ex_by_idx and j not in reachable:
                    reachable.add(j)
                    stack.append(j)
        unreachable_non_root += sum(1 for e in exports if e['export_index'] != root and e['export_index'] not in reachable)
        for e in exports:
            out = []
            _walk_refs(e.get('properties', []), out)
            for r in out:
                ref_total += 1
                j = r['package_index'] - 1
                target = ex_by_idx.get(j)
                if target is None or target['name'] != r['name']:
                    ref_dangling += 1
                    failures.append(f"{asset['asset_path']}: dangling ref {r}")
                else:
                    ref_resolved += 1
                    referenced_targets[j] += 1
                    ref_target_count[target['class_name']] += 1
        if any(v != 1 for v in referenced_targets.values()):
            failures.append(f"{asset['asset_path']}: some non-root export referenced multiple times")
        if len(referenced_targets) != len(exports) - 1:
            failures.append(f"{asset['asset_path']}: referenced non-root count {len(referenced_targets)} != {len(exports)-1}")

        # per-export class / handler / property checks
        script_commands = script_conditions = 0
        script_runscripts = script_unresolved_runscripts = 0
        script_unknown_bp = 0
        for e in exports:
            cls = e['class_name']
            if e['export_index'] == root:
                continue
            if cls.startswith(('BCS_ChobiCommand_', 'CBS_Command_', 'BP_ChobiCommand_')):
                command_count += 1
                script_commands += 1
                command_used[cls] += 1
                rec = inputs['commands'].get(cls)
                if rec is None:
                    unknown_class_exports += 1
                    failures.append(f"{asset['asset_path']}: unknown command class {cls} export {e['export_index']}")
                elif not rec.get('bp'):
                    hand = rec.get('handler') or {}
                    if not (hand.get('execute_va') and hand.get('vtable') and hand.get('slot84_va')):
                        missing_handler_bindings += 1
                        failures.append(f"{asset['asset_path']}: command {cls} missing native binding")
                else:
                    script_unknown_bp += 1
                    if not rec.get('bp_resolved'):
                        failures.append(f"{asset['asset_path']}: BP class {cls} unresolved")
            elif cls.startswith(('BCS_ChobiCondition_', 'CBS_Condition_')):
                condition_count += 1
                script_conditions += 1
                condition_used[cls] += 1
                rec = inputs['conditions'].get(cls)
                if rec is None:
                    unknown_class_exports += 1
                    failures.append(f"{asset['asset_path']}: unknown condition class {cls} export {e['export_index']}")
                else:
                    hand = rec.get('handler') or {}
                    if not (hand.get('evaluate_va') and hand.get('vtable') and hand.get('slot84_va')):
                        missing_handler_bindings += 1
                        failures.append(f"{asset['asset_path']}: condition {cls} missing evaluate binding")
            else:
                failures.append(f"{asset['asset_path']}: unexpected export class {cls} export {e['export_index']}")

            # mapped property name/type checks
            sc = schema['classes'].get(cls)
            if sc and sc.get('mapped'):
                sm = {p['name']: p['type'].get('kind') for p in sc.get('properties', [])}
                for p in e.get('properties', []):
                    mapped_prop_count += 1
                    if p['name'] not in sm:
                        missing_prop_count += 1
                        failures.append(f"{asset['asset_path']}: export {e['export_index']} {cls} property {p['name']} not in schema")
                    elif sm[p['name']] != p['type']:
                        mismatch_prop_count += 1
                        failures.append(f"{asset['asset_path']}: export {e['export_index']} {cls} property {p['name']} type {p['type']} != {sm[p['name']]}")

        # RunScript resolution for this asset
        for e in exports:
            if e['class_name'] != 'CBS_Command_RunScript':
                continue
            script_runscripts += 1
            props = _prop_map(e)
            target = None
            sv = props.get('Script')
            if isinstance(sv, dict):
                st = sv.get('instanced_struct')
                if isinstance(st, dict):
                    target = (st.get('properties') or {}).get('Path')
            resolved_asset = None
            if isinstance(target, str):
                stem = target.split('.', 1)[0]
                resolved_asset = assets_by_path.get(stem)
            if resolved_asset is None:
                script_unresolved_runscripts += 1
            if 'SubCommands' in props:
                failures.append(f"{asset['asset_path']}: RunScript export {e['export_index']} serializes SubCommands")
        per_script.append({
            'asset_path': asset['asset_path'],
            'category': asset.get('event_script_category'),
            'exports': len(exports),
            'commands': script_commands,
            'conditions': script_conditions,
            'run_script_exports': script_runscripts,
            'unresolved_run_script_exports': script_unresolved_runscripts,
            'unknown_bp_command_exports': script_unknown_bp,
            'status': 'valid',
        })

    # ---- counts and coverage ----
    checks['counts'] = {
        'scripts': len(assets),
        'exports_total': sum(len(a['exports']) for a in assets),
        'root_exports': root_count,
        'command_exports': command_count,
        'condition_exports': condition_count,
        'properties_total': property_count,
        'top_level_nodes': top_level_nodes,
        'subobjects': subobjects,
        'expected_from_p54': {
            'scripts': 126, 'exports_total': 6547, 'root_exports': 126,
            'command_exports': 6054, 'condition_exports': 367,
            'properties_total': 6541, 'top_level_nodes': 3057, 'subobjects': 3364,
        },
    }
    exp = checks['counts']['expected_from_p54']
    for k in ('scripts', 'exports_total', 'root_exports', 'command_exports', 'condition_exports',
              'properties_total', 'top_level_nodes', 'subobjects'):
        if checks['counts'][k] != exp[k]:
            failures.append(f'count mismatch {k}: {checks["counts"][k]} != {exp[k]}')

    checks['class_coverage'] = {
        'command_classes_used': len(command_used),
        'command_classes_known': len(inputs['commands']),
        'command_classes_all_used_known': set(command_used) <= set(inputs['commands']),
        'condition_classes_used': len(condition_used),
        'condition_classes_known': len(inputs['conditions']),
        'condition_classes_all_used_known': set(condition_used) <= set(inputs['conditions']),
        'native_command_classes_known': sum(1 for c in inputs['commands'].values() if not c.get('bp')),
        'bp_command_classes_known': sum(1 for c in inputs['commands'].values() if c.get('bp')),
        'unused_condition_classes_known': sorted(set(inputs['conditions']) - set(condition_used)),
        'command_exports_by_family': dict(Counter(
            'BP' if c.startswith('BP_') else c.split('_', 1)[0] for c in command_used.elements())),
        'condition_exports_by_family': dict(Counter(
            c.split('_', 1)[0] for c in condition_used.elements())),
    }
    checks['handler_bindings'] = {
        'unknown_command_or_condition_class_exports': unknown_class_exports,
        'missing_native_handler_bindings': missing_handler_bindings,
        'all_used_classes_have_recovered_handlers': unknown_class_exports == 0 and missing_handler_bindings == 0,
        'native_command_handlers_checked': len(inputs['commands']) - sum(1 for c in inputs['commands'].values() if c.get('bp')),
        'bp_command_classes_resolved_via_bytecode': sum(1 for c in inputs['commands'].values() if c.get('bp') and c.get('bp_resolved')),
        'condition_handlers_checked': len(inputs['conditions']),
    }
    checks['object_references'] = {
        'total_instances': ref_total,
        'resolved_instances': ref_resolved,
        'dangling_instances': ref_dangling,
        'rule': 'Object references are {package_index, name}; target export_index = package_index - 1 in the same script.',
        'all_non_root_exports_referenced_exactly_once': (ref_resolved == ref_total and ref_dangling == 0 and unreachable_non_root == 0),
        'unreachable_non_root_exports': unreachable_non_root,
        'outer_chain_errors': outer_errors,
        'execution_order_entries': exec_order_entries,
        'execution_order_errors': order_errors,
    }
    checks['serialized_properties'] = {
        'mapped_property_instances_checked': mapped_prop_count,
        'missing_from_schema': missing_prop_count,
        'type_mismatches': mismatch_prop_count,
        'all_mapped_property_names_and_types_match_schema': missing_prop_count == 0 and mismatch_prop_count == 0,
    }

    # ---- RunScript / missing target analysis ----
    run_rows, unresolved, distinct_targets, distinct_resolved = [], [], set(), set()
    for asset in assets:
        for e in asset['exports']:
            if e['class_name'] != 'CBS_Command_RunScript':
                continue
            props = _prop_map(e)
            sv = props.get('Script')
            target_path = None
            if isinstance(sv, dict) and isinstance(sv.get('instanced_struct'), dict):
                target_path = (sv['instanced_struct'].get('properties') or {}).get('Path')
            target_asset_path = target_path.split('.', 1)[0] if isinstance(target_path, str) else None
            resolved = target_asset_path in assets_by_path
            distinct_targets.add(target_asset_path)
            if resolved:
                distinct_resolved.add(target_asset_path)
            row = {
                'script': asset['asset_path'],
                'export_index': e['export_index'],
                'name': e['name'],
                'outer_export_index': e.get('outer_export_index'),
                'top_level_order': e.get('top_level_order'),
                'target_path': target_path,
                'target_asset_path': target_asset_path,
                'resolved': resolved,
                'sub_commands_serialized': 1 if 'SubCommands' in props else 0,
            }
            if not resolved:
                unresolved.append(row)
        # RunScript rows are already expanded per asset

    # when did that happen? redo collection properly
    run_rows = []
    unresolved = []
    distinct_targets = set()
    distinct_resolved = set()
    sub_total = 0
    run_export_count = 0
    for asset in assets:
        for e in asset['exports']:
            if e['class_name'] != 'CBS_Command_RunScript':
                continue
            run_export_count += 1
            props = _prop_map(e)
            sv = props.get('Script')
            target_path = None
            if isinstance(sv, dict) and isinstance(sv.get('instanced_struct'), dict):
                target_path = (sv['instanced_struct'].get('properties') or {}).get('Path')
            target_asset_path = target_path.split('.', 1)[0] if isinstance(target_path, str) else None
            resolved = target_asset_path in assets_by_path
            distinct_targets.add(target_asset_path)
            if resolved:
                distinct_resolved.add(target_asset_path)
            sub_serialized = 1 if 'SubCommands' in props else 0
            sub_total += sub_serialized
            row = {
                'script': asset['asset_path'],
                'export_index': e['export_index'],
                'name': e['name'],
                'outer_export_index': e.get('outer_export_index'),
                'top_level_order': e.get('top_level_order'),
                'target_path': target_path,
                'target_asset_path': target_asset_path,
                'target_export_name': target_path.rsplit('.', 1)[-1] if isinstance(target_path, str) else None,
                'resolved': resolved,
                'sub_commands_serialized': sub_serialized,
            }
            run_rows.append(row)
            if not resolved:
                unresolved.append(row)

    # locate the sibling CS_EVENT_060_01 and its referencing export
    sibling_path = '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01'
    sibling = assets_by_path.get(sibling_path)
    sibling_refs = []
    for asset in assets:
        for e in asset['exports']:
            if e['class_name'] != 'CBS_Command_RunScript':
                continue
            props = _prop_map(e)
            sv = props.get('Script')
            tp = None
            if isinstance(sv, dict) and isinstance(sv.get('instanced_struct'), dict):
                tp = (sv['instanced_struct'].get('properties') or {}).get('Path')
            if isinstance(tp, str) and tp.split('.', 1)[0] == sibling_path:
                sibling_refs.append({'script': asset['asset_path'], 'export_index': e['export_index'],
                                     'outer_export_index': e.get('outer_export_index'), 'target_path': tp})
    missing_target_060 = {
        'target_asset_path': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00',
        'present_in_126_decoded_assets': '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00' in assets_by_path,
        'unresolved_references': unresolved,
        'resolved_behavior': {
            'resolver': 'asset_resolve 0x144484390',
            'missing_return': 0,
            'diagnostic_string_va': '0x14756c310',
            'diagnostic_string': 'the script asset could not be resolved',
            'frame_pushed': False,
            'dispatch_effect': 'CBS_Command_RunScript Execute returns 0; pump calls post_exec 0x14448a1d0 and continues with the next command in the containing frame.',
            'confidence': 'confirmed_against_decompiled_handler',
        },
        'no_alias': True,
        'sibling_asset': {
            'asset_path': sibling_path,
            'present': sibling is not None,
            'export_count': len(sibling['exports']) if sibling else 0,
            'referenced_by': sibling_refs,
        },
        'cs_event_060_01_must_not_be_substituted_for_060_00': True,
    }
    checks['run_script'] = {
        'export_count': run_export_count,
        'resolved_count': run_export_count - len(unresolved),
        'unresolved_count': len(unresolved),
        'distinct_target_assets': len(distinct_targets),
        'distinct_resolved_target_assets': len(distinct_resolved),
        'sub_commands_serialized_total': sub_total,
        'all_resolved_except_recorded_defect': len(unresolved) == 1,
        'missing_target_analysis': missing_target_060,
    }
    if run_export_count != 153 or len(unresolved) != 1 or len(distinct_targets) != 49 or sub_total != 0:
        failures.append(f'RunScript counts differ from expected: exports={run_export_count} unresolved={len(unresolved)} targets={len(distinct_targets)} sub={sub_total}')
    if len(unresolved) == 1:
        uref = unresolved[0]
        if (uref['script'] != '/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch'
                or uref['export_index'] != 44 or uref['outer_export_index'] != 20
                or uref['target_asset_path'] != '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00'):
            failures.append(f'unexpected unresolved RunScript reference: {uref}')
    if sibling is None or len(sibling_refs) != 1 or sibling_refs[0]['script'] != '/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00' or sibling_refs[0]['export_index'] != 43:
        failures.append(f'unexpected CS_EVENT_060_01 sibling evidence: present={sibling is not None} refs={sibling_refs}')

    # ---- switch inventory and p54 anomaly cross-check ----
    switch_inventory = []
    switch_patterns = Counter()
    for asset in assets:
        ex_by_idx = {e['export_index']: e for e in asset['exports']}
        for e in asset['exports']:
            if e['class_name'] != 'CBS_Command_Switch':
                continue
            props = _prop_map(e)
            cases = []
            has_r = has_o = has_d = False
            for cr in props.get('Cases') or []:
                ce = ex_by_idx.get(cr['package_index'] - 1)
                if ce is None:
                    failures.append(f"{asset['asset_path']}: switch {e['export_index']} dangling case ref {cr}")
                    continue
                cp = _prop_map(ce)
                cond_classes = []
                for ref in cp.get('Conditions') or []:
                    c = ex_by_idx.get(ref['package_index'] - 1)
                    if c is not None:
                        cond_classes.append(c['class_name'])
                r = 'CBS_Condition_ResultIndex' in cond_classes
                o = any(x != 'CBS_Condition_ResultIndex' for x in cond_classes)
                d = len(cond_classes) == 0
                has_r |= r
                has_o |= o
                has_d |= d
                cases.append({'case_export_index': ce['export_index'], 'conditions': cond_classes})
            if has_r and has_o:
                pat = 'mixed_result_index_and_other_conditions'
            elif has_r and has_d:
                pat = 'result_index_with_default'
            elif has_o and has_d:
                pat = 'other_conditions_with_default'
            elif has_r:
                pat = 'result_index_only'
            elif has_d and not has_r and not has_o:
                pat = 'default_only'
            else:
                pat = 'other_conditions_only'
            switch_patterns[pat] += 1
            switch_inventory.append({
                'script': asset['asset_path'],
                'switch_export_index': e['export_index'],
                'top_level_order': e.get('top_level_order'),
                'outer_export_index': e.get('outer_export_index'),
                'case_count': len(cases),
                'has_result_index_condition': has_r,
                'has_other_condition': has_o,
                'has_default_case_without_conditions': has_d,
                'pattern': pat,
                'cases': cases,
            })
    checks['switch_inventory'] = {
        'switch_exports': len(switch_inventory),
        'pattern_counts': dict(switch_patterns),
        'anomalies_p54_cross_check': _check_switch_anomalies(inputs.get('anomalies', {}), switch_inventory, assets_by_path),
        'preserved_patterns': sorted(switch_inventory, key=lambda x: (x['script'], x['switch_export_index'])),
    }

    # ---- backward jump independent check ----
    backward_jumps = []
    explicit_bwd = 0
    for asset in assets:
        for e in asset['exports']:
            if e['class_name'] != 'CBS_Command_Jump':
                continue
            props = _prop_map(e)
            if props.get('bBackward') is True:
                explicit_bwd += 1
                backward_jumps.append({
                    'script': asset['asset_path'],
                    'export_index': e['export_index'],
                    'label': props.get('Label'),
                    'target_path': props.get('TargetPath'),
                    'bBackward': True,
                })
    checks['backward_jumps'] = {
        'explicit_bBackward_true_exports': explicit_bwd,
        'exports': backward_jumps,
    }
    if explicit_bwd != 2 or len(backward_jumps) != 2 or any(j['script'] != '/Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00' for j in backward_jumps):
        failures.append(f'unexpected backward jump inventory: {backward_jumps}')

    # ---- BP class usage counts ----
    bp_counts = {cls: command_used.get(cls, 0) for cls in inputs['commands'] if inputs['commands'][cls].get('bp')}
    checks['bp_command_usage'] = {
        'classes': bp_counts,
        'total_exports': sum(bp_counts.values()),
        'all_four_used_bp_classes_have_17_exports': sum(bp_counts.values()) == 17 and all(v > 0 for v in bp_counts.values()),
        'unused_cooked_bp_packages': ['BP_ChobiCommand_ShowLetterBox_C', 'BP_ChobiCommand_HideLetterBox_C'],
    }
    if not checks['bp_command_usage']['all_four_used_bp_classes_have_17_exports']:
        failures.append(f'unexpected BP command usage: {bp_counts}')

    # ---- unknown BP scripts count ----
    scripts_with_bp = sum(1 for a in assets if any(e['class_name'].startswith('BP_') for e in a['exports']))
    scripts_with_unresolved = sum(1 for a in assets if any(
        e['class_name'] == 'CBS_Command_RunScript' and
        ((_prop_map(e).get('Script') or {}).get('instanced_struct', {}).get('properties', {}).get('Path', '').split('.', 1)[0]
         not in assets_by_path)
        for e in a['exports']))
    scripts_with_backward = sum(1 for a in assets if any(
        e['class_name'] == 'CBS_Command_Jump' and _prop_map(e).get('bBackward') is True for e in a['exports']))
    checks['special_scripts'] = {
        'scripts_with_bp_command_exports': scripts_with_bp,
        'scripts_with_unresolved_run_script': scripts_with_unresolved,
        'scripts_with_backward_jump': scripts_with_backward,
    }
    if (scripts_with_bp, scripts_with_unresolved, scripts_with_backward) != (10, 1, 1):
        failures.append(f'unexpected special script counts: {(scripts_with_bp, scripts_with_unresolved, scripts_with_backward)}')

    # ---- final status ----
    checks['all_checks_passed'] = not failures
    checks['failure_count'] = len(failures)
    checks['failures'] = failures
    checks['per_script'] = per_script
    checks['validated_scripts'] = len(per_script)
    checks['status'] = 'PASS' if not failures else 'FAIL'

    # enrich per-script status
    for row in per_script:
        if row['unresolved_run_script_exports']:
            row['status'] = 'valid_with_dangling_run_script_target'
        elif row['unknown_bp_command_exports']:
            row['status'] = 'valid_with_resolved_bp_command'
    return checks


def _short_script_path(path: str) -> str:
    prefix = '/Game/Bacchus/EventScript/'
    return path[len(prefix):] if isinstance(path, str) and path.startswith(prefix) else path


def _check_switch_anomalies(anomalies, switch_inventory, assets_by_path):
    """Cross-check the 10 p54 anomaly rows against our independently built inventory."""
    idx = {}
    for x in switch_inventory:
        idx[(x['script'], x['switch_export_index'])] = x
        idx[(_short_script_path(x['script']), x['switch_export_index'])] = x
    rows = anomalies.get('switch_case_anomalies') or []
    mismatches = []
    matched = []
    for a in rows:
        key = (a['script'], a['switch_export_index'])
        inv = idx.get(key) or idx.get((_short_script_path(a['script']), a['switch_export_index']))
        if inv is None:
            mismatches.append({'key': key, 'reason': 'switch export missing from inventory'})
            continue
        if inv['pattern'] != a.get('pattern'):
            mismatches.append({'key': key, 'reason': f"pattern {inv['pattern']} != {a.get('pattern')}"})
        if inv['case_count'] != a.get('case_count'):
            mismatches.append({'key': key, 'reason': f"case_count {inv['case_count']} != {a.get('case_count')}"})
        if inv['has_result_index_condition'] != a.get('has_result_index_condition'):
            mismatches.append({'key': key, 'reason': 'has_result_index mismatch'})
        if inv['has_other_condition'] != a.get('has_other_condition'):
            mismatches.append({'key': key, 'reason': 'has_other_condition mismatch'})
        if inv['has_default_case_without_conditions'] != a.get('has_default_case_without_conditions'):
            mismatches.append({'key': key, 'reason': 'has_default mismatch'})
        matched.append({'script': a['script'], 'switch_export_index': a['switch_export_index'],
                        'pattern': inv['pattern'], 'case_count': inv['case_count']})
    return {
        'p54_anomaly_rows': len(rows),
        'matched_rows': len(matched),
        'mismatches': mismatches,
        'all_match': not mismatches and len(rows) == 10,
        'rows': matched,
    }
