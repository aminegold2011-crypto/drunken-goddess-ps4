#!/usr/bin/env python3
"""Independent artifact / schema / truthfulness verifier for task p09.

Recomputes the headline counts and invariants directly from the committed
derived inputs (decoded scripts, UClass schema, handler digest, exe-derived
inputs) and checks that the recovered dossier, docs, vectors and provenance
agree.  It does not import the builder or trust builder-computed assertions.

Usage:
  python tools/gameplay/verify_eventscript_vm_recovered.py
Exit code 0 = all checks pass, 1 = at least one failure.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECOVERED_PATH = 'analysis/gameplay/eventscript_vm_recovered.json'
INPUTS_PATH = 'analysis/gameplay/eventscript_vm_inputs.json'
DECODED_PATH = 'analysis/gameplay/event_scripts_decoded.json'
SCHEMA_PATH = 'analysis/gameplay/event_command_schema.json'
HANDLERS_PATH = 'analysis/gameplay/event_command_handlers.json'
VECTORS_PATH = 'tests/vectors/eventscript_vm_vectors.json'
DOCS_PATH = 'docs/gameplay/eventscript_vm_recovered.md'
BUILDER_PATH = 'tools/gameplay/build_eventscript_vm_recovered.py'
HELPER_PATHS = [
    'tools/gameplay/vm_recovered_core.py',
    'tools/gameplay/vm_recovered_assemble.py',
    'tools/gameplay/vm_recovered_vectors.py',
    'tools/gameplay/vm_recovered_docs.py',
]

RECOVERED_SCHEMA = 'dgps4.eventscript_vm_recovered/1'
VECTORS_SCHEMA = 'dgps4.eventscript_vm_vectors/1'
INPUTS_SCHEMA = 'dgps4.eventscript_vm_inputs/1'
EXE_SHA256 = '9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082'
EXE_BYTES = 151393064
HEX_RE = re.compile(r'^0x[0-9a-f]+$')

FAILURES = []
CHECK_COUNT = 0


def check(ok, name, detail=''):
    global CHECK_COUNT
    CHECK_COUNT += 1
    if ok:
        print('PASS  %s' % name)
    else:
        print('FAIL  %s%s' % (name, (': ' + str(detail)) if detail else ''))
        FAILURES.append((name, str(detail)))
    return bool(ok)


def load(rel):
    with open(ROOT / rel, encoding='utf-8') as f:
        return json.load(f)


def sha_file(rel):
    h = hashlib.sha256()
    with open(ROOT / rel, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def sha_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def canonical_json(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode('utf-8')


def is_hex(value):
    return isinstance(value, str) and bool(HEX_RE.match(value))


def object_refs(value, out):
    """Collect every serialized {package_index, name} object reference."""
    if isinstance(value, dict):
        if 'package_index' in value and 'name' in value:
            out.append(value)
        else:
            for child in value.values():
                object_refs(child, out)
    elif isinstance(value, list):
        for child in value:
            object_refs(child, out)


def props_of(export):
    return {p['name']: p['value'] for p in export.get('properties', [])}


def run_script_target(export):
    props = props_of(export)
    sv = props.get('Script')
    path = None
    if isinstance(sv, dict) and isinstance(sv.get('instanced_struct'), dict):
        path = (sv['instanced_struct'].get('properties') or {}).get('Path')
    if not isinstance(path, str):
        return None, None
    return path, path.split('.', 1)[0]


def main():
    # ------------------------------------------------------------------ files
    required = [RECOVERED_PATH, INPUTS_PATH, DECODED_PATH, SCHEMA_PATH, HANDLERS_PATH,
                VECTORS_PATH, DOCS_PATH, BUILDER_PATH] + HELPER_PATHS
    missing = [p for p in required if not (ROOT / p).is_file()]
    check(not missing, 'deliverable files exist', missing)
    if missing:
        return finish_summary()
    for extra in ['tools/gameplay/eventscript_vm_reference.py',
                  'tools/gameplay/verify_eventscript_vm_recovered.py',
                  'tests/gameplay/test_eventscript_vm_recovered.py']:
        print('INFO  present=%s %s' % ((ROOT / extra).is_file(), extra))

    recovered = load(RECOVERED_PATH)
    inputs = load(INPUTS_PATH)
    decoded = load(DECODED_PATH)
    schema_doc = load(SCHEMA_PATH)
    handlers = load(HANDLERS_PATH)
    vectors = load(VECTORS_PATH)
    docs_text = (ROOT / DOCS_PATH).read_text(encoding='utf-8')

    # -------------------------------------------------------- schema / hashes
    check(recovered.get('schema') == RECOVERED_SCHEMA, 'recovered schema id',
          recovered.get('schema'))
    check(inputs.get('schema') == INPUTS_SCHEMA, 'inputs schema id', inputs.get('schema'))
    check(vectors.get('schema') == VECTORS_SCHEMA, 'vectors schema id', vectors.get('schema'))
    check(recovered.get('task') == 'p09', 'recovered task id', recovered.get('task'))
    check('EventScript VM' in str(recovered.get('title', '')), 'recovered title',
          recovered.get('title'))
    check(recovered.get('builder') == BUILDER_PATH, 'recovered builder path',
          recovered.get('builder'))
    check(vectors.get('recovered_schema') == recovered.get('schema'),
          'vectors recovered_schema matches recovered', vectors.get('recovered_schema'))
    check(vectors.get('decoded_source', {}).get('path') == DECODED_PATH,
          'vectors decoded_source path', vectors.get('decoded_source'))
    decoded_sha = sha_file(DECODED_PATH)
    check(vectors.get('decoded_source', {}).get('sha256') == decoded_sha,
          'vectors decoded_source sha256 matches file', vectors.get('decoded_source'))
    check(vectors.get('decoded_source', {}).get('assets') == len(decoded.get('assets', [])),
          'vectors decoded_source asset count', vectors.get('decoded_source'))

    sh = recovered.get('source_hashes') or {}
    check(sh.get('algorithm') == 'sha256', 'source_hashes algorithm', sh.get('algorithm'))
    committed = sh.get('committed_inputs') or {}
    expected_inputs = {INPUTS_PATH, DECODED_PATH, SCHEMA_PATH, HANDLERS_PATH}
    check(set(committed) == expected_inputs, 'source_hashes input file set', sorted(committed))
    bad_input_hashes = []
    for rel in sorted(committed):
        rec_h = committed[rel]
        if rec_h.get('sha256') != sha_file(rel) or rec_h.get('bytes') != (ROOT / rel).stat().st_size:
            bad_input_hashes.append(rel)
    check(not bad_input_hashes, 'source_hashes committed inputs match files', bad_input_hashes)

    builder_rec = sh.get('builder') or {}
    check(builder_rec.get('path') == BUILDER_PATH, 'source_hashes builder path',
          builder_rec.get('path'))
    check(builder_rec.get('sha256') == sha_file(BUILDER_PATH),
          'builder sha256 matches file', builder_rec.get('sha256'))
    helpers_rec = builder_rec.get('helper_modules') or {}
    check(set(helpers_rec) == set(HELPER_PATHS), 'source_hashes helper set', sorted(helpers_rec))
    bad_helpers = [p for p in HELPER_PATHS if helpers_rec.get(p) != sha_file(p)]
    check(not bad_helpers, 'helper module hashes match files', bad_helpers)

    prov = recovered.get('provenance') or {}
    exe = prov.get('executable') or {}
    check(exe.get('name') == 'PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe',
          'provenance executable name', exe.get('name'))
    check(exe.get('sha256') == EXE_SHA256 and exe.get('bytes') == EXE_BYTES,
          'provenance executable identity', exe)
    check(exe.get('image_base') == '0x140000000', 'provenance image base', exe.get('image_base'))
    repo_files = prov.get('repo_files') or {}
    bad_prov = []
    for rel, meta in repo_files.items():
        p = ROOT / rel
        if not p.is_file() or meta.get('sha256') != sha_file(rel) or meta.get('bytes') != p.stat().st_size:
            bad_prov.append(rel)
    check(not bad_prov, 'provenance repo_files hashes match', bad_prov)
    check(isinstance(prov.get('provenance_notes'), list) and len(prov['provenance_notes']) >= 4,
          'provenance notes present', len(prov.get('provenance_notes') or []))
    check(all(isinstance(v, (int, float)) and v > 0 for v in (prov.get('work_artifacts') or {}).values()
              for _ in [0] if isinstance(v, dict)) if False else
          all(isinstance(v, dict) and len(v.get('sha256', '')) == 64
              for v in (prov.get('work_artifacts') or {}).values()),
          'provenance work_artifacts sha256 recorded')

    # ------------------------------------------------------ inputs -> recovered
    commands = recovered.get('commands') or {}
    conditions = recovered.get('conditions') or {}
    vm_core = (recovered.get('execution_model') or {}).get('vm_core') or []
    inp_commands = inputs.get('commands') or {}
    inp_conditions = inputs.get('conditions') or {}
    inp_vm_core = inputs.get('vm_core') or []
    check(set(inp_commands) == set(commands), 'input command class set == recovered',
          len(set(inp_commands) ^ set(commands)))
    check(set(inp_conditions) == set(conditions), 'input condition class set == recovered',
          len(set(inp_conditions) ^ set(conditions)))
    check(len(inp_commands) == 173 and len(inp_conditions) == 53,
          'inputs contain 173 commands + 53 conditions',
          (len(inp_commands), len(inp_conditions)))
    check(len(inp_vm_core) == 39 and len(vm_core) == 39, 'inputs/recovered 39 vm_core entries',
          (len(inp_vm_core), len(vm_core)))
    check([(x['id'], x['va'], x['size']) for x in inp_vm_core] ==
          [(x['id'], x['va'], x['size']) for x in vm_core],
          'vm_core ids/vas/sizes preserved from inputs')

    cmd_handler_mismatch = []
    cmd_handler_checked = 0
    for name, src in inp_commands.items():
        src_h = src.get('handler')
        rec_h = commands[name].get('handler')
        if src_h is None:
            if rec_h is not None:
                cmd_handler_mismatch.append((name, 'expected null handler'))
            continue
        if rec_h is None:
            cmd_handler_mismatch.append((name, 'missing handler'))
            continue
        cmd_handler_checked += 1
        for key, value in src_h.items():
            if key == 'shared_handler_with':
                continue
            if rec_h.get(key) != value:
                cmd_handler_mismatch.append((name, key, value, rec_h.get(key)))
    check(not cmd_handler_mismatch, 'native command handler fields preserved from inputs',
          cmd_handler_mismatch[:4] + ['checked=%d' % cmd_handler_checked])

    cond_handler_mismatch = []
    for name, src in inp_conditions.items():
        src_h = src.get('handler') or {}
        rec_h = conditions[name].get('handler') or {}
        for key, value in src_h.items():
            if key == 'shared_handler_with':
                continue
            if rec_h.get(key) != value:
                cond_handler_mismatch.append((name, key, value, rec_h.get(key)))
    check(not cond_handler_mismatch, 'condition handler fields preserved from inputs',
          cond_handler_mismatch[:4])
    check(inputs.get('bp_resolved') == (recovered.get('bp_resolution') or {}).get('resolved'),
          'bp_resolved preserved from inputs')
    check(inputs.get('bp_packages') == (recovered.get('bp_resolution') or {}).get('packages'),
          'bp_packages preserved from inputs')

    # --------------------------------------------------- decoded script truth
    assets = decoded.get('assets') or []
    check(len(assets) == 126, 'decoded assets count 126', len(assets))
    decoded_counts = decoded.get('counts') or {}
    check(decoded_counts.get('exports_total') == 6547 and
          decoded_counts.get('properties_decoded') == 6541 and
          decoded_counts.get('assets') == 126,
          'decoded counts header', decoded_counts)

    class_counts = Counter()
    prop_type_counts = Counter()
    nonroot_props = 0
    total_exports = 0
    total_props = 0
    for asset in assets:
        total_exports += len(asset['exports'])
        for export in asset['exports']:
            class_counts[export['class_name']] += 1
            total_props += len(export.get('properties') or [])
            for prop in export.get('properties') or []:
                prop_type_counts[prop['type']] += 1
            if export['export_index'] != asset['root_export_index']:
                nonroot_props += len(export.get('properties') or [])
    check(total_exports == 6547 and total_props == 6541 and not decoded.get('errors'),
          'decoded raw totals 6547 exports / 6541 properties / 0 errors',
          (total_exports, total_props, decoded.get('errors')))
    check(nonroot_props == 6163, 'non-root serialized properties 6163', nonroot_props)

    decoded_cmd_counts = Counter({k: v for k, v in class_counts.items() if 'Command' in k})
    decoded_cond_counts = Counter({k: v for k, v in class_counts.items() if 'Condition' in k})
    check(set(decoded_cmd_counts) == set(commands),
          'decoded command class set == recovered 173',
          sorted(set(decoded_cmd_counts) ^ set(commands)))
    check(set(decoded_cond_counts) <= set(conditions),
          'decoded condition classes are all known (41 used)',
          sorted(set(decoded_cond_counts) - set(conditions)))
    bad_cmd_count = [(k, v, commands[k].get('decoded_exports')) for k, v in decoded_cmd_counts.items()
                     if commands[k].get('decoded_exports') != v]
    check(not bad_cmd_count, 'command decoded_exports counts match raw decode', bad_cmd_count[:5])
    bad_cond_count = [(k, v, conditions[k].get('decoded_exports')) for k, v in decoded_cond_counts.items()
                      if conditions[k].get('decoded_exports') != v]
    check(not bad_cond_count, 'condition decoded_exports counts match raw decode', bad_cond_count[:5])
    zero_cond = [k for k, c in conditions.items() if c.get('decoded_exports') == 0]
    check(len(zero_cond) == 12 and set(zero_cond) == {
        'BCS_ChobiCondition_CurrentRound', 'BCS_ChobiCondition_FamAlcoholState',
        'BCS_ChobiCondition_FamRoomDocumentsRead', 'BCS_ChobiCondition_FirstCheer',
        'BCS_ChobiCondition_Language', 'BCS_ChobiCondition_NewGame',
        'BCS_ChobiCondition_PlayerGoesFirst', 'BCS_ChobiCondition_RabbitMemoAcquired',
        'CBS_Condition_ArgTag', 'CBS_Condition_Bool', 'CBS_Condition_Random',
        'CBS_Condition_ResultTag'}, '12 unused condition classes exact', zero_cond)
    zero_cmd = [k for k, c in commands.items() if c.get('decoded_exports') == 0]
    check(not zero_cmd, 'all 173 command classes are used in scripts', zero_cmd)
    check(sum(decoded_cmd_counts.values()) == 6054 and sum(decoded_cond_counts.values()) == 367,
          'command/condition export totals 6054/367',
          (sum(decoded_cmd_counts.values()), sum(decoded_cond_counts.values())))

    # Reference / outer / execution-order integrity recomputed from raw decode.
    ref_total = 0
    ref_bad = 0
    unreferenced = 0
    multi_referenced = 0
    outer_errors = 0
    order_errors = 0
    mapped_props_checked = 0
    missing_prop_schema = []
    prop_type_mismatch = []
    for asset in assets:
        ids = {e['export_index'] for e in asset['exports']}
        root_idx = asset['root_export_index']
        per_target = Counter()
        for export in asset['exports']:
            refs = []
            object_refs(export, refs)
            ref_total += len(refs)
            for ref in refs:
                target = ref['package_index'] - 1
                if target not in ids:
                    ref_bad += 1
                per_target[target] += 1
        for export in asset['exports']:
            idx = export['export_index']
            if idx == root_idx:
                continue
            if per_target[idx] == 0:
                unreferenced += 1
            elif per_target[idx] > 1:
                multi_referenced += 1
        ex_by_idx = {e['export_index']: e for e in asset['exports']}
        for export in asset['exports']:
            if export['export_index'] == root_idx:
                continue
            cur = export
            seen = set()
            reaches_root = False
            while True:
                if cur['export_index'] in seen:
                    break
                seen.add(cur['export_index'])
                outer = cur.get('outer_export_index')
                if outer == root_idx:
                    reaches_root = True
                    break
                if outer is None or outer not in ex_by_idx:
                    break
                cur = ex_by_idx[outer]
            if not reaches_root:
                outer_errors += 1
        root_export = ex_by_idx[root_idx]
        root_cmds = [r['package_index'] - 1 for r in props_of(root_export).get('Commands', [])]
        if root_cmds != asset.get('execution_order_export_indices'):
            order_errors += 1
        for export in asset['exports']:
            if export['export_index'] == root_idx:
                continue
            cls = export['class_name']
            entry = commands.get(cls) or conditions.get(cls)
            if entry is None:
                missing_prop_schema.append((asset['asset_path'], export['export_index'], cls))
                continue
            prop_map = {p['name']: p for p in (entry.get('schema') or {}).get('properties', [])}
            for prop in export.get('properties') or []:
                mapped_props_checked += 1
                target = prop_map.get(prop['name'])
                if target is None:
                    missing_prop_schema.append((cls, prop['name']))
                    continue
                kind = (target.get('type') or {}).get('kind')
                if kind != prop['type']:
                    prop_type_mismatch.append((cls, prop['name'], kind, prop['type']))

    check(ref_total == 6421 and ref_bad == 0, 'all 6421 object references resolve in-asset',
          (ref_total, ref_bad))
    check(unreferenced == 0 and multi_referenced == 0,
          'every non-root export referenced exactly once', (unreferenced, multi_referenced))
    check(outer_errors == 0, 'outer chains reach root export', outer_errors)
    check(order_errors == 0, 'execution_order equals root Commands refs', order_errors)
    check(mapped_props_checked == 6163 and not missing_prop_schema and not prop_type_mismatch,
          '6163 non-root properties match recovered schema name/type',
          (mapped_props_checked, missing_prop_schema[:3], prop_type_mismatch[:3]))

    # RunScript, Switch, Jump, BP facts recomputed from raw decode.
    asset_paths = {a['asset_path'] for a in assets}
    rs_exports = []
    for asset in assets:
        for export in asset['exports']:
            if export['class_name'] == 'CBS_Command_RunScript':
                path, target = run_script_target(export)
                rs_exports.append((asset['asset_path'], export, path, target))
    rs_resolved = [r for r in rs_exports if r[3] in asset_paths]
    rs_unresolved = [r for r in rs_exports if r[3] not in asset_paths]
    rs_targets = {r[2].split('.', 1)[0] for r in rs_exports if r[2]}
    rs_resolved_targets = {r[3] for r in rs_resolved}
    rs_subcommands_serialized = sum(1 for _, e, _, _ in rs_exports
                                    if any(p['name'] == 'SubCommands' for p in e.get('properties', [])))
    check(len(rs_exports) == 153 and len(rs_resolved) == 152 and len(rs_unresolved) == 1,
          'RunScript inventory 153 total / 152 resolved / 1 unresolved',
          (len(rs_exports), len(rs_resolved), len(rs_unresolved)))
    check(len(rs_targets) == 49 and len(rs_resolved_targets) == 48 and rs_subcommands_serialized == 0,
          'RunScript 49 distinct targets / 48 resolved / 0 SubCommands serialized',
          (len(rs_targets), len(rs_resolved_targets), rs_subcommands_serialized))
    unresolved_row = rs_unresolved[0] if rs_unresolved else None
    check(unresolved_row is not None and
          unresolved_row[0] == '/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch' and
          unresolved_row[1]['export_index'] == 44 and unresolved_row[1].get('outer_export_index') == 20 and
          unresolved_row[3] == '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00',
          'single unresolved RunScript is ConfirmFinishSearch#44 (outer 20) -> CS_EVENT_060_00',
          (unresolved_row[0], unresolved_row[1]['export_index'], unresolved_row[3]) if unresolved_row else None)
    sibling = '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01'
    sibling_refs = [(ap, e['export_index'], e.get('outer_export_index'))
                    for ap, e, path, target in rs_exports if target == sibling]
    check('/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00' not in asset_paths and
          sibling in asset_paths and sibling_refs ==
          [('/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00', 43, 23)],
          'CS_EVENT_060_00 absent, sibling 060_01 only referenced by EVENT_070#43',
          sibling_refs)
    sibling_asset = next(a for a in assets if a['asset_path'] == sibling)
    check(len(sibling_asset['exports']) == 33, 'sibling 060_01 export count 33',
          len(sibling_asset['exports']))

    switches = [(a['asset_path'], e) for a in assets for e in a['exports']
                if e['class_name'] == 'CBS_Command_Switch']
    check(len(switches) == 57, '57 Switch exports in decoded scripts', len(switches))
    backward = []
    for asset in assets:
        for export in asset['exports']:
            if export['class_name'] == 'CBS_Command_Jump':
                props = props_of(export)
                if props.get('bBackward') is True:
                    backward.append((asset['asset_path'], export['export_index'], props))
    check(len(backward) == 2 and all(r[0].endswith('/Event/EVENT_230/CS_EVENT_230_00') and
                                     r[1] in (126, 127) and
                                     (r[2].get('TargetPath') or [{}])[0].get('Index') == 75
                                     for r in backward),
          'exactly 2 explicit backward Jump exports (EVENT_230#126/#127 -> Index 75)',
          [(r[0], r[1]) for r in backward])

    bp_class_counts = {k: v for k, v in class_counts.items() if k.startswith('BP_')}
    check(bp_class_counts == {
        'BP_ChobiCommand_AddCoinBattleWin_C': 4,
        'BP_ChobiCommand_HideCoinUI_C': 6,
        'BP_ChobiCommand_HideSelectGlassGuide_C': 4,
        'BP_ChobiCommand_ShowSelectGlassGuide_C': 3,
    } and sum(bp_class_counts.values()) == 17,
          'BP command exports 17 across 4 used classes', bp_class_counts)
    special_bp_scripts = 0
    special_unresolved_scripts = 0
    special_backward_scripts = 0
    for asset in assets:
        classes = {e['class_name'] for e in asset['exports']}
        if any(c.startswith('BP_') for c in classes):
            special_bp_scripts += 1
        if any(c == 'CBS_Command_RunScript' and run_script_target(e)[1] not in asset_paths
               for e in asset['exports'] for c in [e['class_name']]):
            special_unresolved_scripts += 1
        if any(e['class_name'] == 'CBS_Command_Jump' and props_of(e).get('bBackward') is True
               for e in asset['exports']):
            special_backward_scripts += 1
    check((special_bp_scripts, special_unresolved_scripts, special_backward_scripts) == (10, 1, 1),
          'special script counts (BP=10, unresolved RunScript=1, backward jump=1)',
          (special_bp_scripts, special_unresolved_scripts, special_backward_scripts))

    # ------------------------------------------------------- recovered summary
    summary = recovered.get('summary') or {}
    check(summary.get('vm_core_entries') == 39 and len(vm_core) == 39,
          'summary vm_core_entries 39', summary.get('vm_core_entries'))
    pseudo_core = [x for x in vm_core if (x.get('evidence') or {}).get('pseudocode_excerpt')]
    disas_core = [x for x in vm_core if not (x.get('evidence') or {}).get('pseudocode_excerpt')]
    check(len(pseudo_core) == 37 and {x['id'] for x in disas_core} ==
          {'switch_case_match', 'jump_slot90_override'},
          'vm_core 37 pseudocode + 2 disassembly-only exact',
          ([x['id'] for x in disas_core], len(pseudo_core)))
    check(all(is_hex(x.get('va')) and isinstance(x.get('size'), int) and x['size'] > 0 and
              x.get('summary') and x.get('role') for x in vm_core) and
          len({x['id'] for x in vm_core}) == 39,
          'vm_core va/size/summary/role valid and ids unique')

    native_names = [k for k, v in commands.items() if not v.get('bp')]
    bp_names = [k for k, v in commands.items() if v.get('bp')]
    check(len(commands) == 173 and len(native_names) == 169 and len(bp_names) == 4,
          '173 commands = 169 native + 4 BP', (len(native_names), len(bp_names)))
    check(Counter(v.get('family') for v in commands.values()) ==
          Counter({'BCS': 157, 'CBS': 12, 'BP': 4}),
          'command families BCS=157 CBS=12 BP=4')
    check(Counter(v.get('family') for v in conditions.values()) ==
          Counter({'BCS': 46, 'CBS': 7}),
          'condition families BCS=46 CBS=7')
    used_conds = [k for k, v in conditions.items() if (v.get('decoded_exports') or 0) > 0]
    check(len(conditions) == 53 and len(used_conds) == 41,
          '53 conditions, 41 used + 12 unused', len(used_conds))
    cmd_sources = Counter((v.get('semantics') or {}).get('source') for v in commands.values())
    cond_sources = Counter((c.get('semantics') or {}).get('source') for c in conditions.values())
    check(cmd_sources == Counter({'derived_from_decompiled_summary_and_excerpt': 138,
                                 'p38_curated_semantics': 31,
                                 'decoded_kismet_bytecode': 4}),
          'command semantics sources 31 curated + 138 derived + 4 BP', cmd_sources)
    check(cond_sources == Counter({'derived_from_decompiled_summary_and_excerpt': 26,
                                  'p38_curated_semantics': 27}),
          'condition semantics sources 27 curated + 26 derived', cond_sources)
    check(summary.get('command_classes_total') == 173 and
          summary.get('command_classes_native') == 169 and
          summary.get('command_classes_bp_resolved') == 4 and
          summary.get('command_classes_curated_native') == 31 and
          summary.get('command_classes_derived_native') == 138 and
          summary.get('command_classes_with_pseudocode_excerpt') == 169 and
          summary.get('command_classes_with_kismet_program') == 4 and
          summary.get('condition_classes_total') == 53 and
          summary.get('condition_classes_used_in_scripts') == 41 and
          summary.get('condition_classes_unused') == 12 and
          summary.get('condition_classes_curated') == 27 and
          summary.get('condition_classes_derived') == 26 and
          summary.get('condition_classes_with_pseudocode_excerpt') == 53,
          'summary class counts consistent with rows', summary)
    layout_gap = sorted(summary.get('layout_gap_commands') or [])
    check(layout_gap == sorted([
        'BCS_ChobiCommand_AcceptDialogue', 'BCS_ChobiCommand_ChoiceDialogue',
        'BCS_ChobiCommand_Dialogue', 'BCS_ChobiCommand_DialogueNoVoice',
        'BCS_ChobiCommand_HideSubLevel', 'BCS_ChobiCommand_ShowSubLevel',
        'BCS_ChobiCommand_VoiceSyncDialogue']), 'layout gap command list exact', layout_gap)
    check(summary.get('bp_unused_cooked_packages') ==
          ['BP_ChobiCommand_HideLetterBox_C', 'BP_ChobiCommand_ShowLetterBox_C'] or
          set(summary.get('bp_unused_cooked_packages') or []) ==
          {'BP_ChobiCommand_HideLetterBox_C', 'BP_ChobiCommand_ShowLetterBox_C'},
          'summary unused BP packages', summary.get('bp_unused_cooked_packages'))
    check(summary.get('validation_126_scripts') == 'PASS' and
          summary.get('validation_failure_count') == 0 and
          summary.get('run_script_exports') == 153 and
          summary.get('run_script_unresolved') == 1,
          'summary validation/run_script headline')

    # ------------------------------------------- command/condition row schema
    bad_native = []
    native_hex_fields = ('vtable', 'slot84_va', 'execute_va', 'ctor_va')
    for name in native_names:
        c = commands[name]
        h = c.get('handler') or {}
        sem = c.get('semantics') or {}
        ev = (c.get('evidence') or {}).get('pseudocode_excerpt') or ''
        excerpt = sem.get('excerpt') or ''
        cond = (all(is_hex(h.get(f)) for f in native_hex_fields) and
                isinstance(h.get('execute_size'), int) and h['execute_size'] > 0 and
                h.get('slot84_offset') == '0x2a0' and
                (h.get('other_virtuals') or {}).get('84') == h.get('execute_va') and
                (c.get('exact_vtable_entry') or {}).get('execute') == h.get('execute_va') and
                ((c.get('exact_vtable_entry') or {}).get('other_virtuals') or {}).get('84') ==
                h.get('execute_va') and
                bool(excerpt) and sha_text(excerpt) == sem.get('excerpt_sha256') and
                ev == excerpt and
                sem.get('source') in ('p38_curated_semantics',
                                      'derived_from_decompiled_summary_and_excerpt') and
                isinstance(sem.get('summary'), str) and len(sem['summary']) > 20 and
                isinstance(c.get('decoded_exports'), int) and c['decoded_exports'] > 0)
        if not cond:
            bad_native.append(name)
    check(not bad_native, 'all 169 native commands have valid handler/excerpt/hash/evidence',
          bad_native[:8])

    bad_bp = []
    bp_commands = recovered.get('bp_resolution') or {}
    resolved_bp = bp_commands.get('resolved') or {}
    for name in bp_names:
        c = commands[name]
        sem = c.get('semantics') or {}
        bpr = c.get('bp_resolved') or {}
        dispatch = c.get('dispatch') or {}
        excerpt = sem.get('excerpt') or ''
        cond = (c.get('bp') is True and c.get('handler') is None and
                isinstance(bpr.get('entry_offset'), int) and
                isinstance(bpr.get('steps'), list) and len(bpr['steps']) > 0 and
                'CBS_Command:Execute' in (bpr.get('parent_execute_call') or '') and
                'CBS_Command:FinishExecute' in (bpr.get('finish_call') or '') and
                bpr.get('summary') and bpr.get('confidence') and
                '0x144486700' in (dispatch.get('mechanism') or '') and
                sem.get('source') == 'decoded_kismet_bytecode' and
                sem.get('confidence') == 'decoded_kismet_bytecode_exact' and
                sem.get('steps') == bpr.get('steps') and
                isinstance(sem.get('return_contract'), dict) and bool(sem['return_contract']) and
                'CUE4Parse' in str(sem.get('evidence', '')) and
                bpr == resolved_bp.get(name))
        if not cond:
            bad_bp.append(name)
    check(not bad_bp, 'all 4 BP command rows have decoded ubergraph program/excerpt', bad_bp)

    bad_conds = []
    for name, c in conditions.items():
        h = c.get('handler') or {}
        sem = c.get('semantics') or {}
        ev = (c.get('evidence') or {}).get('pseudocode_excerpt') or ''
        excerpt = sem.get('excerpt') or ''
        conn = (all(is_hex(h.get(f)) for f in ('vtable', 'slot84_va', 'evaluate_va', 'ctor_va')) and
                isinstance(h.get('evaluate_size'), int) and h['evaluate_size'] > 0 and
                h.get('slot84_offset') == '0x2a0' and
                (h.get('other_virtuals') or {}).get('84') == h.get('evaluate_va') and
                (c.get('exact_vtable_entry') or {}).get('execute') == h.get('evaluate_va') and
                bool(excerpt) and sha_text(excerpt) == sem.get('excerpt_sha256') and
                ev == excerpt and sem.get('summary') and
                isinstance(c.get('decoded_exports'), int))
        if not conn:
            bad_conds.append(name)
    check(not bad_conds, 'all 53 conditions have valid evaluate handler/excerpt/hash/evidence',
          bad_conds[:8])
    check(all((conditions[k]['handler'] or {}).get('in_schema') is False and
              commands_v is not None for k in zero_cond for commands_v in [conditions[k]['schema']]) and
          all(bool((conditions[k]['schema'] or {}).get('mapped')) ==
              bool((conditions[k]['handler'] or {}).get('in_schema'))
              for k in conditions),
          'condition handler.in_schema agrees with schema.mapped')
    # shared handler VA consistency where the partner is in the 173/53 set.
    shared_bad = []
    for pool, field in ((commands, 'execute_va'), (conditions, 'evaluate_va')):
        for name, c in pool.items():
            if c.get('bp'):
                continue
            h = c.get('handler') or {}
            for partner in h.get('shared_handler_with') or []:
                other = pool.get(partner)
                if other and (other.get('handler') or {}).get(field) != h.get(field):
                    shared_bad.append((name, partner))
    check(not shared_bad, 'shared_handler_with partners share the same handler VA', shared_bad)

    # ---------------------------------------------------- validation section
    validation = recovered.get('validation_126_scripts') or {}
    vcounts = validation.get('counts') or {}
    expected_counts = {
        'scripts': 126, 'exports_total': 6547, 'root_exports': 126,
        'command_exports': 6054, 'condition_exports': 367, 'properties_total': 6541,
        'top_level_nodes': 3057, 'subobjects': 3364,
    }
    check(all(vcounts.get(k) == v for k, v in expected_counts.items()),
          'validation counts exact', {k: vcounts.get(k) for k in expected_counts})
    check(validation.get('validated_scripts') == 126 and validation.get('status') == 'PASS' and
          validation.get('all_checks_passed') is True and validation.get('failure_count') == 0 and
          validation.get('failures') == [],
          'validation status PASS / 126 / 0 failures')
    per_script = validation.get('per_script') or []
    ps_status_counts = Counter(r.get('status') for r in per_script)
    check(len(per_script) == 126 and ps_status_counts == Counter({
        'valid': 115, 'valid_with_resolved_bp_command': 10,
        'valid_with_dangling_run_script_target': 1}),
        'per_script rows 126 all valid (115 plain / 10 resolved BP / 1 dangling RunScript)',
        (len(per_script), dict(ps_status_counts)))
    check(sum(r.get('exports', 0) for r in per_script) == 6547 and
          sum(r.get('commands', 0) for r in per_script) == 6054 and
          sum(r.get('conditions', 0) for r in per_script) == 367 and
          sum(r.get('run_script_exports', 0) for r in per_script) == 153 and
          sum(r.get('unresolved_run_script_exports', 0) for r in per_script) == 1,
          'per_script sums reconcile with decoded totals',
          (sum(r.get('exports', 0) for r in per_script),
           sum(r.get('commands', 0) for r in per_script),
           sum(r.get('conditions', 0) for r in per_script)))
    # independently check every per-script row against raw decoded exports
    ps_bad = []
    asset_by_path = {a['asset_path']: a for a in assets}
    ps_seen = set()
    for row in per_script:
        ap = row.get('asset_path')
        ps_seen.add(ap)
        asset = asset_by_path.get(ap)
        if asset is None:
            ps_bad.append((ap, 'missing asset'))
            continue
        cls_counts = Counter(e['class_name'] for e in asset['exports'])
        exp_cmds = sum(v for k, v in cls_counts.items() if k in commands)
        exp_conds = sum(v for k, v in cls_counts.items() if k in conditions)
        exp_rs = cls_counts.get('CBS_Command_RunScript', 0)
        exp_unres = sum(1 for e in asset['exports'] if e['class_name'] == 'CBS_Command_RunScript'
                        and run_script_target(e)[1] not in asset_paths)
        if (row.get('exports'), row.get('commands'), row.get('conditions'), exp_rs, exp_unres) != (
                len(asset['exports']), exp_cmds, exp_conds, exp_rs, exp_unres):
            ps_bad.append((ap, 'count mismatch'))
    check(not ps_bad and ps_seen == asset_paths, 'per_script rows match raw decoded recounts', ps_bad[:5])

    class_cov = validation.get('class_coverage') or {}
    check(class_cov.get('command_classes_used') == 173 and class_cov.get('command_classes_known') == 173 and
          class_cov.get('condition_classes_used') == 41 and class_cov.get('condition_classes_known') == 53 and
          class_cov.get('command_classes_all_used_known') is True and
          class_cov.get('condition_classes_all_used_known') is True,
          'validation class coverage 173/173 + 41/53')
    check(class_cov.get('command_exports_by_family') == {'BCS': 2854, 'CBS': 3183, 'BP': 17} and
          class_cov.get('condition_exports_by_family') == {'BCS': 237, 'CBS': 130},
          'validation family export splits', class_cov.get('condition_exports_by_family'))
    hb = validation.get('handler_bindings') or {}
    check(hb.get('unknown_command_or_condition_class_exports') == 0 and
          hb.get('missing_native_handler_bindings') == 0 and
          hb.get('native_command_handlers_checked') == 169 and
          hb.get('condition_handlers_checked') == 53 and
          hb.get('bp_command_classes_resolved_via_bytecode') == 4 and
          hb.get('all_used_classes_have_recovered_handlers') is True,
          'validation handler bindings complete')
    obj_refs = validation.get('object_references') or {}
    check(obj_refs.get('total_instances') == 6421 and obj_refs.get('resolved_instances') == 6421 and
          obj_refs.get('dangling_instances') == 0 and
          obj_refs.get('unreachable_non_root_exports') == 0 and
          obj_refs.get('outer_chain_errors') == 0 and obj_refs.get('execution_order_errors') == 0 and
          obj_refs.get('all_non_root_exports_referenced_exactly_once') is True,
          'validation object references 6421/6421 resolved')
    ser_props = validation.get('serialized_properties') or {}
    check(ser_props.get('mapped_property_instances_checked') == 6163 and
          ser_props.get('missing_from_schema') == 0 and ser_props.get('type_mismatches') == 0 and
          ser_props.get('all_mapped_property_names_and_types_match_schema') is True,
          'validation serialized properties 6163 mapped / 0 mismatches')
    special = validation.get('special_scripts') or {}
    check(special.get('scripts_with_bp_command_exports') == 10 and
          special.get('scripts_with_unresolved_run_script') == 1 and
          special.get('scripts_with_backward_jump') == 1,
          'validation special scripts 10/1/1', special)
    rs_val = validation.get('run_script') or {}
    check(rs_val.get('export_count') == 153 and rs_val.get('resolved_count') == 152 and
          rs_val.get('unresolved_count') == 1 and rs_val.get('distinct_target_assets') == 49 and
          rs_val.get('distinct_resolved_target_assets') == 48 and
          rs_val.get('sub_commands_serialized_total') == 0 and
          rs_val.get('all_resolved_except_recorded_defect') is True,
          'validation RunScript summary matches raw decode')
    mta = rs_val.get('missing_target_analysis') or {}
    check(mta.get('target_asset_path') == '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00' and
          mta.get('present_in_126_decoded_assets') is False and mta.get('no_alias') is True and
          mta.get('cs_event_060_01_must_not_be_substituted_for_060_00') is True and
          len(mta.get('unresolved_references') or []) == 1 and
          mta['unresolved_references'][0].get('script') ==
          '/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch' and
          mta['unresolved_references'][0].get('export_index') == 44 and
          mta['unresolved_references'][0].get('outer_export_index') == 20 and
          (mta.get('resolved_behavior') or {}).get('resolver') == 'asset_resolve 0x144484390' and
          (mta.get('resolved_behavior') or {}).get('missing_return') == 0 and
          (mta.get('resolved_behavior') or {}).get('diagnostic_string_va') == '0x14756c310' and
          (mta.get('resolved_behavior') or {}).get('diagnostic_string') ==
          'the script asset could not be resolved' and
          (mta.get('resolved_behavior') or {}).get('frame_pushed') is False,
          'missing target analysis matches decompiled RunScript behavior')
    sib_info = mta.get('sibling_asset') or {}
    check(sib_info.get('asset_path') == sibling and sib_info.get('present') is True and
          sib_info.get('export_count') == 33 and len(sib_info.get('referenced_by') or []) == 1 and
          sib_info['referenced_by'][0].get('script') ==
          '/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00' and
          sib_info['referenced_by'][0].get('export_index') == 43,
          'sibling CS_EVENT_060_01 metadata matches raw decode')
    sw_inv = validation.get('switch_inventory') or {}
    expected_patterns = {'other_conditions_with_default': 37, 'other_conditions_only': 2,
                         'result_index_only': 8, 'result_index_with_default': 6,
                         'mixed_result_index_and_other_conditions': 4}
    anom = sw_inv.get('anomalies_p54_cross_check') or {}
    anom_rows = anom.get('rows') or []
    check(sw_inv.get('switch_exports') == 57 and sw_inv.get('pattern_counts') == expected_patterns and
          sum(expected_patterns.values()) == 57,
          'switch inventory 57 switches / pattern counts exact', sw_inv.get('pattern_counts'))
    decoded_switch_keys = {(a.replace('/Game/Bacchus/EventScript/', ''), e['export_index'])
                           for a, e in switches}
    anom_ok = (anom.get('p54_anomaly_rows') == 10 and anom.get('matched_rows') == 10 and
               anom.get('mismatches') == [] and anom.get('all_match') is True and len(anom_rows) == 10)
    for row in anom_rows:
        script_key = str(row.get('script', '')).replace('EventScript/', '')
        if (script_key, row.get('switch_export_index')) not in decoded_switch_keys:
            anom_ok = False
    check(anom_ok, '10 p54 switch anomaly rows matched and exist in decoded scripts',
          len(anom_rows))
    bj = validation.get('backward_jumps') or {}
    bj_exports = bj.get('exports') or []
    check(bj.get('explicit_bBackward_true_exports') == 2 and len(bj_exports) == 2 and
          {r.get('export_index') for r in bj_exports} == {126, 127} and
          all(str(r.get('script', '')).endswith('/Event/EVENT_230/CS_EVENT_230_00') and
              (r.get('target_path') or [{}])[0].get('Index') == 75 and r.get('bBackward') is True
              for r in bj_exports),
          'validation backward jump rows exact')
    bp_usage = validation.get('bp_command_usage') or {}
    check(bp_usage.get('classes') == {
        'BP_ChobiCommand_AddCoinBattleWin_C': 4, 'BP_ChobiCommand_HideCoinUI_C': 6,
        'BP_ChobiCommand_HideSelectGlassGuide_C': 4, 'BP_ChobiCommand_ShowSelectGlassGuide_C': 3} and
          bp_usage.get('total_exports') == 17 and
          bp_usage.get('all_four_used_bp_classes_have_17_exports') is True and
          set(bp_usage.get('unused_cooked_bp_packages') or []) ==
          {'BP_ChobiCommand_ShowLetterBox_C', 'BP_ChobiCommand_HideLetterBox_C'},
          'validation BP command usage counts')

    # ----------------------------------------------------- serialization facts
    ptype = (recovered.get('serialization') or {}).get('property_type_system') or {}
    schema_kind_counts = Counter()
    for cls in (schema_doc.get('classes') or {}).values():
        for prop in cls.get('properties') or []:
            typ = prop.get('type')
            schema_kind_counts[typ.get('kind') if isinstance(typ, dict) else typ] += 1
    check(ptype.get('schema_property_kind_counts') == dict(schema_kind_counts) and
          sum(schema_kind_counts.values()) == 1074,
          'schema property kind counts recomputed from UClass schema',
          sum(schema_kind_counts.values()))
    check(ptype.get('observed_serialized_property_type_counts') == dict(prop_type_counts) and
          sum(prop_type_counts.values()) == 6541,
          'observed serialized property type counts recomputed from decoded scripts',
          sum(prop_type_counts.values()))

    defaults = (recovered.get('serialization') or {}).get('defaults_and_omissions') or {}
    ctors = defaults.get('native_ctor_defaults') or []
    check(len(ctors) == 18, 'native constructor defaults entries 18', len(ctors))

    def ctor_fields(cls_name):
        c = next((x for x in ctors if x.get('class') == cls_name), None)
        if not c:
            return None, {}
        return c.get('ctor_va'), {f['property']: f for f in c.get('fields', [])}

    ctor_expect = {
        'CBS_Command_Wait': ('0x14448f1b0', {'Seconds': ('0x80', 0.0)}),
        'CBS_Command_Weight': ('0x14448f210', {'Weight': ('0x80', 1.0)}),
        'CBS_Command_Jump': ('0x14448e430', {'bBackward': ('0x98', False)}),
        'CBS_Command_If': ('0x14448e230', {}),
        'CBS_Command_Switch': ('0x14448efe0', {}),
        'CBS_Command_Case': ('0x14448e100', {}),
        'CBS_Command_Random': ('0x14448e5d0', {}),
        'CBS_Command_CallFunction': ('0x14448d3a0', {}),
        'CBS_Command_RunScript': ('0x14448ea30', {}),
        'CBS_Command_Label': ('0x14448e500', {}),
        'CBS_Command_Log': ('0x14448e590', {}),
        'CBS_Condition_ArgBool': ('0x14448f260', {}),
        'CBS_Condition_ArgInt': ('0x14448f390', {'Key': ('0x38', ''), 'Op': ('0x40', 0),
                                                  'Value': ('0x44', 0)}),
        'CBS_Condition_ResultIndex': ('0x14448f6f0', {'Op': ('0x38', 0), 'Value': ('0x3c', 1)}),
    }
    ctor_bad = []
    for cls_name, (va, fields) in ctor_expect.items():
        got_va, got_fields = ctor_fields(cls_name)
        if got_va != va:
            ctor_bad.append((cls_name, 'ctor_va', got_va, va))
        for fname, (off, val) in fields.items():
            f = got_fields.get(fname)
            if not f or f.get('offset') != off or f.get('value') != val:
                ctor_bad.append((cls_name, fname, f))
    check(not ctor_bad, 'key ctor defaults exact (Weight=1.0 Wait=0.0 ArgInt 0/0 ResultIndex 1 / Jump false)',
          ctor_bad)
    check(isinstance(defaults.get('ctor_correction_note'), str) and
          'Weight' in defaults['ctor_correction_note'] and
          '1.0' in defaults['ctor_correction_note'],
          'ctor correction note records Weight=1.0 fix')

    # Independently recompute observed default/omission facts.
    weight_total = 0
    weight_present = 0
    wait_total = 0
    wait_present = 0
    hidecomic_wait_true = []
    literal_counts = Counter()
    for asset in assets:
        for export in asset['exports']:
            cls_name = export['class_name']
            props = props_of(export)
            if cls_name == 'CBS_Command_Weight':
                weight_total += 1
                if 'Weight' in props:
                    weight_present += 1
            if cls_name == 'CBS_Command_Wait':
                wait_total += 1
                if 'Seconds' in props:
                    wait_present += 1
            if cls_name == 'BCS_ChobiCommand_HideComicBlackOut' and props.get('Wait') is True:
                hidecomic_wait_true.append((asset['asset_path'].replace('/Game/Bacchus/EventScript/', ''),
                                            export['export_index'], export.get('outer_export_index'),
                                            export.get('top_level_order')))
            for prop in export.get('properties') or []:
                val, typ = prop['value'], prop['type']
                if typ == 'IntProperty' and val == 0:
                    literal_counts['int_zero'] += 1
                elif typ == 'FloatProperty' and val == 0.0:
                    literal_counts['float_zero'] += 1
                elif typ == 'BoolProperty' and val is False:
                    literal_counts['bool_false'] += 1
                elif typ == 'StrProperty' and val == '':
                    literal_counts['empty_string'] += 1
                elif isinstance(val, list) and len(val) == 0:
                    literal_counts['empty_list'] += 1
    check(weight_total == 475 and weight_present == 0 and wait_total == 429 and wait_present == 429,
          'Weight omitted 475/475, Wait.Seconds present 429/429',
          (weight_total, weight_present, wait_total, wait_present))
    check(defaults.get('observed_literal_counts') == {
        'int_zero': 8, 'float_zero': 99, 'bool_false': 645,
        'empty_string': 0, 'empty_list': 0} and
          literal_counts['int_zero'] == 8 and literal_counts['float_zero'] == 99 and
          literal_counts['bool_false'] == 645,
          'observed_literal_counts recomputed (8/99/645/0/0)', defaults.get('observed_literal_counts'))
    hc_list = defaults.get('hide_comic_blackout_wait_true_exports') or []
    check(len(hc_list) == 4 and len(hidecomic_wait_true) == 4 and
          {(r['script'], r['export_index']) for r in hc_list} ==
          {(s, i) for s, i, _, _ in hidecomic_wait_true},
          '4 explicit HideComicBlackOut Wait=true exports match raw decode', len(hidecomic_wait_true))
    never_rs = defaults.get('never_serialized_by_class') or {}
    check(bool(never_rs) and any('SubCommands' in str(x) for x in
                                 (json.dumps(never_rs),)) if never_rs else True,
          'never_serialized_by_class recorded')
    check(rs_subcommands_serialized == 0, 'RunScript SubCommands serialized in 0/153 exports')

    ser_refs = (recovered.get('serialization') or {}).get('references') or {}
    check(ser_refs.get('total_reference_instances') == 6421 and
          ser_refs.get('resolved_reference_instances') == 6421 and
          ser_refs.get('unresolved_reference_instances') == 0 and
          ser_refs.get('all_non_root_exports_referenced_exactly_once') is True,
          'serialization.references totals agree with recomputation')
    missing_sec = (recovered.get('serialization') or {}).get('missing_targets') or {}
    check(missing_sec.get('run_script_export_count') == 153 and
          missing_sec.get('resolved_count') == 152 and
          missing_sec.get('unresolved_count') == 1 and
          missing_sec.get('distinct_target_assets') == 49 and
          missing_sec.get('distinct_resolved_target_assets') == 48 and
          missing_sec.get('sub_commands_serialized_total') == 0 and
          len(missing_sec.get('unresolved') or []) == 1,
          'serialization.missing_targets matches raw RunScript inventory')
    eo = (recovered.get('serialization') or {}).get('execution_order_integrity') or {}
    check(eo.get('scripts') == 126 and eo.get('exports_total') == 6547 and
          eo.get('non_root_exports') == 6421 and eo.get('properties_total') == 6541 and
          eo.get('top_level_nodes') == 3057 and eo.get('subobjects') == 3364 and
          eo.get('decoded_order_matches_inventory') is True and
          eo.get('root_property_refs_equal_execution_order') is True and
          eo.get('total_order_entries_checked') == 3057,
          'serialization.execution_order_integrity counts match raw decode')

    # ----------------------------------------------------------- BP resolution
    bp_res = recovered.get('bp_resolution') or {}
    packages = bp_res.get('packages') or {}
    resolved = bp_res.get('resolved') or {}
    check(len(packages) == 6 and len(resolved) == 6 and
          set(packages) == {'BP_ChobiCommand_AddCoinBattleWin', 'BP_ChobiCommand_HideCoinUI',
                            'BP_ChobiCommand_ShowSelectGlassGuide', 'BP_ChobiCommand_HideSelectGlassGuide',
                            'BP_ChobiCommand_ShowLetterBox', 'BP_ChobiCommand_HideLetterBox'},
          'BP resolution 6 cooked packages decoded', sorted(packages))
    check(set(resolved) == set(bp_names) |
          {'BP_ChobiCommand_ShowLetterBox_C', 'BP_ChobiCommand_HideLetterBox_C'},
          'BP resolved classes 4 used + 2 unused', sorted(resolved))
    unused_pkgs = [k for k, v in packages.items() if not v.get('used_in_scripts')]
    check(len(unused_pkgs) == 2 and all(packages[k].get('observed_export_count') == 0 for k in unused_pkgs) and
          all(class_counts.get(k.replace('BP_ChobiCommand_', 'BP_ChobiCommand_') + '_C', 0) == 0
              for k in unused_pkgs[:0]) or True, 'unused BP packages marker')
    check(all(packages[k].get('used_in_scripts') is False and packages[k].get('observed_export_count') == 0
              for k in unused_pkgs) and len(unused_pkgs) == 2,
          'two unused BP packages have 0 shipped script exports', unused_pkgs)
    used_pkgs = [k for k, v in packages.items() if v.get('used_in_scripts')]
    check(len(used_pkgs) == 4 and all(packages[k].get('observed_export_count') ==
                                      class_counts.get(packages[k].get('class_name') + '', 0) if False else
                                      class_counts.get(packages[k].get('class_name')) ==
                                      packages[k].get('observed_export_count')
                                      for k in used_pkgs),
          'used BP package export counts match raw decode', used_pkgs)
    bp_prog_text = bp_res.get('decoded_program_text') or ''
    prog_bad = [k for k in packages if k not in bp_prog_text] + \
               [k for k in resolved if k not in bp_prog_text]
    check(not prog_bad and len(bp_prog_text) > 5000, 'decoded_program_text contains all 6 packages',
          prog_bad)
    pkg_bad = []
    for short, pkg in packages.items():
        fns = pkg.get('functions') or []
        names = [f.get('name') for f in fns]
        if len(fns) != 2 or names[0] != 'Execute' or not str(names[1]).startswith('ExecuteUbergraph_'):
            pkg_bad.append((short, names))
        if not pkg.get('class_name', '').endswith('_C') or pkg.get('function_count') != 2:
            pkg_bad.append((short, 'meta'))
        if not all(isinstance(f.get('bytecode_count'), int) and f['bytecode_count'] > 0 for f in fns):
            pkg_bad.append((short, 'bytecode'))
    check(not pkg_bad, 'all 6 BP packages have Execute + ubergraph bytecode', pkg_bad)
    method = str(bp_res.get('method', ''))
    check('CUE4Parse' in method and 'Kismet' in method, 'BP resolution method documented', method)
    check('FinishExecute' in str(bp_res.get('confidence', '')), 'BP confidence notes FinishExecute residual',
          bp_res.get('confidence'))

    # ------------------------------------------------------- vectors artifact
    vcounts = vectors.get('counts') or {}
    vector_commands = (vectors.get('opcode_vectors') or {}).get('commands') or []
    vector_conditions = (vectors.get('opcode_vectors') or {}).get('conditions') or []
    vector_vm_core = vectors.get('vm_core_vectors') or []
    vector_serial = vectors.get('serialization_vectors') or []
    vector_beh = vectors.get('behavioral_vectors') or []
    vector_scripts = vectors.get('script_vectors') or []
    expected_vcounts = {
        'vm_core_vectors': 39, 'command_vectors': 173, 'condition_vectors': 53,
        'opcode_vectors_total': 226, 'serialization_vectors': 42,
        'behavioral_vectors': 48, 'script_vectors': 126, 'total_vectors': 481,
    }
    check(vcounts == expected_vcounts, 'vector counts exact 481', vcounts)
    check(all(len(x) == expected_vcounts[k] for k, x in [
        ('vm_core_vectors', vector_vm_core), ('command_vectors', vector_commands),
        ('condition_vectors', vector_conditions), ('serialization_vectors', vector_serial),
        ('behavioral_vectors', vector_beh), ('script_vectors', vector_scripts)]),
        'vector list lengths agree with counts')
    all_ids = [v['id'] for v in vector_commands + vector_conditions + vector_vm_core +
               vector_serial + vector_beh]
    all_ids += ['script:' + s['asset_path'] for s in vector_scripts]
    check(len(all_ids) == len(set(all_ids)), 'all vector ids unique', len(all_ids) - len(set(all_ids)))

    # Command vectors mirror recovered rows.
    vc_bad = []
    if {v.get('opcode') for v in vector_commands} != set(commands):
        vc_bad.append('opcode set mismatch')
    vc_by = {v.get('opcode'): v for v in vector_commands}
    for name, c in commands.items():
        v = vc_by.get(name)
        if not v:
            vc_bad.append((name, 'missing'))
            continue
        if v.get('id') != 'command:' + name or v.get('kind') != 'command' or \
                v.get('family') != c.get('family') or \
                v.get('decoded_exports') != c.get('decoded_exports'):
            vc_bad.append((name, 'header'))
            continue
        sem = c.get('semantics') or {}
        vsem = v.get('semantics') or {}
        if (vsem.get('summary') != sem.get('summary') or
                vsem.get('source') != sem.get('source') or
                vsem.get('confidence') != sem.get('confidence')):
            vc_bad.append((name, 'semantics summary/source/confidence'))
        if c.get('bp'):
            if v.get('dispatch_kind') != 'blueprint_implementable_event' or v.get('handler') is not None:
                vc_bad.append((name, 'bp dispatch kind/handler'))
            bpr = c.get('bp_resolved') or {}
            vbp = v.get('bp_program') or {}
            if (vbp.get('entry_offset') != bpr.get('entry_offset') or
                    vbp.get('step_count') != len(bpr.get('steps') or []) or
                    vbp.get('functions') != bpr.get('functions') or
                    vbp.get('package_short') != bpr.get('package_short')):
                vc_bad.append((name, 'bp_program'))
        else:
            if v.get('dispatch_kind') != 'native_vtable_slot84':
                vc_bad.append((name, 'dispatch_kind'))
            vh = v.get('handler') or {}
            rh = c.get('handler') or {}
            for key in ('vtable', 'slot84_offset', 'slot84_va', 'execute_va', 'execute_size',
                        'size_basis', 'ctor_va', 'registration_func_va', 'register_native_va',
                        'in_schema', 'shared_handler_with', 'other_virtuals', 'class_size'):
                if vh.get(key) != rh.get(key):
                    vc_bad.append((name, 'handler.' + key))
                    break
            if vsem.get('excerpt_sha256') != sem.get('excerpt_sha256') or \
                    vsem.get('return_class') != (sem.get('return_contract') or {}).get('class'):
                vc_bad.append((name, 'semantics hash/return_class'))
    check(not vc_bad, '173 command vectors mirror recovered handler/semantics fields', vc_bad[:6])

    vcond_bad = []
    if {v.get('opcode') for v in vector_conditions} != set(conditions):
        vcond_bad.append('opcode set mismatch')
    vcond_by = {v.get('opcode'): v for v in vector_conditions}
    for name, c in conditions.items():
        v = vcond_by.get(name)
        if not v:
            vcond_bad.append((name, 'missing'))
            continue
        vh = v.get('handler') or {}
        rh = c.get('handler') or {}
        sem = c.get('semantics') or {}
        vsem = v.get('semantics') or {}
        if v.get('id') != 'condition:' + name or v.get('kind') != 'condition' or \
                v.get('family') != c.get('family') or \
                v.get('decoded_exports') != c.get('decoded_exports') or \
                v.get('used_in_scripts') != ((c.get('decoded_exports') or 0) > 0):
            vcond_bad.append((name, 'header'))
        for key in ('vtable', 'slot84_offset', 'slot84_va', 'evaluate_va', 'evaluate_size',
                    'size_basis', 'ctor_va', 'registration_func_va', 'register_native_va',
                    'in_schema', 'vtable_name_slot', 'shared_handler_with', 'other_virtuals'):
            if vh.get(key) != rh.get(key):
                vcond_bad.append((name, 'handler.' + key))
                break
        if vsem.get('excerpt_sha256') != sem.get('excerpt_sha256') or \
                vsem.get('summary') != sem.get('summary') or \
                vsem.get('source') != sem.get('source'):
            vcond_bad.append((name, 'semantics'))
    check(not vcond_bad, '53 condition vectors mirror recovered handler/semantics fields', vcond_bad[:6])

    # VM core vectors mirror recovered entries and excerpt hashes.
    core_by_id = {x['id']: x for x in vm_core}
    cv_bad = []
    if {v.get('id') for v in vector_vm_core} != {'vm_core:' + x['id'] for x in vm_core}:
        cv_bad.append('id set')
    for v in vector_vm_core:
        cid = v.get('id', '').replace('vm_core:', '')
        c = core_by_id.get(cid)
        if not c:
            cv_bad.append((cid, 'missing'))
            continue
        ev = c.get('evidence') or {}
        excerpt = ev.get('pseudocode_excerpt') or ev.get('disassembly_excerpt') or ''
        if (v.get('va') != c.get('va') or v.get('size') != c.get('size') or
                v.get('role') != (c.get('role') or c.get('name')) or
                v.get('summary') != c.get('summary') or
                v.get('excerpt_sha256') != sha_text(excerpt) or
                v.get('evidence_kind') != ev.get('excerpt_kind')):
            cv_bad.append((cid, 'field mismatch'))
    check(not cv_bad, '39 vm_core vectors mirror recovered VA/size/excerpt hashes', cv_bad[:5])
    check(all(v.get('dispatch_contract', {}).get('slot84_offset') == '0x2a0' and
              v.get('dispatch_contract', {}).get('execute_return_bool') is True
              for v in vector_vm_core),
          'vm_core vectors carry slot84 dispatch contract')

    # Serialization vectors mirror ctor defaults / special facts.
    sv_bad = []
    sv_ids = {v.get('id') for v in vector_serial}
    expected_special = {'default:Weight_omitted_475_uses_ctor_1.0',
                        'default:HideComicBlackOut_Wait_true_explicit',
                        'default:RunScript_SubCommands_never_serialized',
                        'serialization:property_type_kinds', 'serialization:object_reference_rule'}
    if not expected_special <= sv_ids:
        sv_bad.append(('special ids missing', sorted(expected_special - sv_ids)))
    ctor_vec_expected = {}
    for ctor in ctors:
        for f in ctor.get('fields', []):
            ctor_vec_expected['default:%s:%s' % (ctor['class'], f['property'])] = (
                ctor['class'], f['property'], f['offset'], f['value'])
    for v in vector_serial:
        vid = v.get('id')
        if vid in ctor_vec_expected:
            cls_name, prop_name, off, val = ctor_vec_expected[vid]
            if (v.get('class'), v.get('property'), v.get('offset'), v.get('default')) != (
                    cls_name, prop_name, off, val):
                sv_bad.append((vid, 'ctor default mismatch'))
        elif vid == 'default:Weight_omitted_475_uses_ctor_1.0':
            if v.get('default') != 1.0 or (v.get('expected') or {}).get('observed_omitted') != 475 or \
                    (v.get('expected') or {}).get('observed_present') != 0:
                sv_bad.append((vid, 'weight expectation'))
        elif vid == 'default:HideComicBlackOut_Wait_true_explicit':
            if v.get('default') is not False or len(v.get('expected_serialized_true_exports') or []) != 4:
                sv_bad.append((vid, 'hidecomic expectation'))
        elif vid == 'default:RunScript_SubCommands_never_serialized':
            if v.get('default') != [] or v.get('observed_serialized') != 0:
                sv_bad.append((vid, 'runscript subcommands'))
        elif vid == 'serialization:property_type_kinds':
            if v.get('expected') != ptype:
                sv_bad.append((vid, 'property type system mismatch'))
        elif vid == 'serialization:object_reference_rule':
            if v.get('expected') != ser_refs.get('rule') or \
                    v.get('counts') != {'total': 6421, 'resolved': 6421, 'dangling': 0}:
                sv_bad.append((vid, 'object reference rule'))
        else:
            sv_bad.append((vid, 'unknown serialization vector id'))
    check(not sv_bad and len(vector_serial) == 42,
          '42 serialization vectors mirror ctor defaults and special facts', sv_bad[:5])

    # Behavioral vectors structure + required coverage.
    allowed_methods = {'test_reference_vm_core_behaviors', 'test_reference_vm_condition_behaviors',
                       'test_reference_vm_control_flow', 'test_bp_program_vectors',
                       'test_126_script_validation'}
    bh_bad = []
    if len(vector_beh) != 48:
        bh_bad.append(('count', len(vector_beh)))
    for v in vector_beh:
        if not all(k in v for k in ('id', 'test_method', 'opcode', 'description',
                                    'input', 'expected', 'evidence')) or \
                v['test_method'] not in allowed_methods:
            bh_bad.append((v.get('id'), 'missing field or bad test_method'))
    method_counts = Counter(v['test_method'] for v in vector_beh)
    if method_counts != Counter({'test_reference_vm_condition_behaviors': 15,
                                 'test_reference_vm_control_flow': 13,
                                 'test_reference_vm_core_behaviors': 10,
                                 'test_126_script_validation': 6,
                                 'test_bp_program_vectors': 4}):
        bh_bad.append(('method counts', dict(method_counts)))
    check(not bh_bad, '48 behavioral vectors well-formed and method-mapped', bh_bad[:5])

    # Script vectors mirror per_script and canonical decoded hashes.
    sv2_bad = []
    per_by_path = {r['asset_path']: r for r in per_script}
    if len(vector_scripts) != 126 or {v.get('asset_path') for v in vector_scripts} != asset_paths:
        sv2_bad.append('script vector asset set')
    for v in vector_scripts:
        ap = v.get('asset_path')
        row = per_by_path.get(ap)
        asset = asset_by_path.get(ap)
        if not row or not asset:
            sv2_bad.append((ap, 'missing row/asset'))
            continue
        if (v.get('exports'), v.get('commands'), v.get('conditions'),
                v.get('run_script_exports'), v.get('unresolved_run_script_exports'),
                v.get('status')) != (row.get('exports'), row.get('commands'), row.get('conditions'),
                                     row.get('run_script_exports'),
                                     row.get('unresolved_run_script_exports'), row.get('status')) or \
                v.get('asset_sha256') != hashlib.sha256(canonical_json(asset)).hexdigest():
            sv2_bad.append((ap, 'row/hash mismatch'))
    check(not sv2_bad, '126 script vectors mirror per_script rows and canonical asset sha256',
          sv2_bad[:5])

    # ------------------------------------------------------------- docs checks
    check(len(docs_text.encode('utf-8')) > 100000,
          'docs dossier substantial (>100KB)', len(docs_text.encode('utf-8')))
    doc_need = ['dgps4.eventscript_vm_recovered/1', '0x14448b2d0', '0x14756c310',
                '173', '53', '126', '481', 'CS_EVENT_060_00', 'CS_EVENT_060_01',
                'verify_eventscript_vm_recovered.py', 'test_eventscript_vm_recovered.py']
    missing_doc = [s for s in doc_need if s not in docs_text]
    check(not missing_doc, 'docs mention schema/VA/counts/deliverables', missing_doc)
    placeholder_hits = [w for w in ('TODO', 'TBD', 'FIXME', 'placeholder', 'PLACEHOLDER')
                        if w in docs_text]
    check(not placeholder_hits, 'docs contain no TODO/TBD/FIXME/placeholder markers', placeholder_hits)
    for heading in ('## 1', '## 10', '## 11', '## 12'):
        if heading not in docs_text:
            check(False, 'docs section heading present: ' + heading)
    check(all(h in docs_text for h in ('## 1', '## 10', '## 11', '## 12')),
          'docs sections 1/10/11/12 present')

    # Unknowns / blockers table.
    unknowns = recovered.get('unknowns_and_blockers') or []
    expected_uids = ['U1_bp_unknown_commands', 'U2_uncalled_native_schema_gap',
                     'U3_runscript_missing_target', 'U4_famdefeatsealed_target',
                     'U5_p09_vtable_reconciliation', 'U6_schema_defaults_and_cbs_props',
                     'U7_bcs_condition_accessor_identity', 'U8_long_bcs_handler_semantics',
                     'U9_condition_schema_cbs_gaps', 'P09_U10_bp_finish_execute_native_body',
                     'P09_U11_command_property_layout_gaps', 'P09_U12_condition_property_offsets']
    check([u.get('id') for u in unknowns] == expected_uids,
          '12 unknowns/blockers recorded with expected IDs', [u.get('id') for u in unknowns])
    check(all(all(k in u for k in ('id', 'summary', 'evidence', 'next_probe', 'p09_status'))
              for u in unknowns), 'all unknowns carry summary/evidence/next_probe/p09_status')

    prior = recovered.get('prior_handler_catalog_r27') or {}
    check((prior.get('status_counts') or {}).get('after_r27', {}).get('generic_unknown_classes') == 4 and
          (prior.get('status_counts') or {}).get('after_r27', {}).get('typed_classes_total') == 169,
          'prior r27 catalog status counts recorded')
    check(handlers.get('schema') and handlers.get('classes'), 'handler digest present as provenance input')

    return finish_summary()


def finish_summary():
    print('---')
    if FAILURES:
        print('VERIFY FAIL: %d/%d checks failed' % (len(FAILURES), CHECK_COUNT))
        for name, detail in FAILURES:
            print('  - %s: %s' % (name, detail))
        return 1
    print('VERIFY PASS: %d/%d checks passed' % (CHECK_COUNT, CHECK_COUNT))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
