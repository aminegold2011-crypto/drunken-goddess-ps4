#!/usr/bin/env python3
"""Markdown renderer for the recovered EventScript VM dossier (task p09)."""
from __future__ import annotations

from collections import Counter


def _e(value):
    return str(value).replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')


def _short(value, limit=360):
    s = str(value or '').replace('\n', ' ').replace('\r', ' ')
    if len(s) <= limit:
        return s
    return s[:limit - 1].rstrip() + '…'


def _code(value):
    s = str(value if value is not None else '')
    if '`' in s:
        return s.replace('`', "'")
    return '`' + s + '`'


def _table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |',
           '| ' + ' | '.join('---' for _ in headers) + ' |']
    for row in rows:
        out.append('| ' + ' | '.join(_e(x) for x in row) + ' |')
    return '\n'.join(out)


def _binding(command):
    if command.get('bp'):
        bpr = command.get('bp_resolved') or {}
        dispatch = command.get('dispatch') or {}
        return 'BP (Kismet)'
    hand = command.get('handler') or {}
    return '%s / %s' % (hand.get('vtable', '?'), hand.get('execute_va', '?'))


def _handler_va(command):
    if command.get('bp'):
        bpr = command.get('bp_resolved') or {}
        return 'entry_off=%s' % bpr.get('entry_offset')
    hand = command.get('handler') or {}
    return hand.get('execute_va', '?')


def _return_class(command):
    sem = command['semantics']
    if command.get('bp'):
        return 'blueprint_ubergraph (slot84 thunk returns 1)'
    rc = sem.get('return_contract') or {}
    return rc.get('class', '?')


def render_markdown(recovered, vectors):
    out = []
    a = out.append
    s = recovered['summary']
    val = recovered['validation_126_scripts']
    sem = recovered['execution_model']['semantics']
    vm_core = recovered['execution_model']['vm_core']
    vtable = recovered['execution_model']['vtable_contract']
    cmds = recovered['commands']
    conds = recovered['conditions']
    defaults = recovered['serialization']['defaults_and_omissions']

    a('# EventScript VM and command handler recovery (task p09)')
    a('')
    a('**Status:** recovered from the shipping UE 5.8 executable and cooked packages; '
      'all **%d/126** decoded EventScript assets validate (**%s**, %d failures). '
      'This document is the human-readable dossier for `analysis/gameplay/eventscript_vm_recovered.json` '
      '(schema `%s`) and `tests/vectors/eventscript_vm_vectors.json` (schema `%s`).'
      % (val['validated_scripts'], val['status'], val['failure_count'],
         recovered['schema'], vectors['schema']))
    a('')
    a('**Scope:** EventScript VM core, runtime context/command layout, serialization/default model, '
      'all **%d** command classes used by the 126 scripts (12 CBS native, 157 BCS native, 4 Blueprint classes '
      'resolved from decoded Kismet bytecode), all **%d** native condition classes (41 used in scripts, 12 unused), '
      'and independent structural validation of every decoded script export/reference/RunScript/Switch/Jump.'
      % (len(cmds), len(conds)))
    a('')
    a('No original game files are included. Every semantic row is backed by an executable address, '
      'decompiled excerpt hash, constructor write, decoded bytecode program, or explicitly marked residual unknown.')
    a('')

    # ---------------------------------------------------------------- summary
    a('## 1. Summary')
    a('')
    a(_table(['Metric', 'Value'], [
        ['Decoded scripts validated', '%d (%s, %d failures)' % (val['validated_scripts'], val['status'], val['failure_count'])],
        ['Total exports / properties', '%d / %d' % (val['counts']['exports_total'], val['counts']['properties_total'])],
        ['Root / command / condition exports', '%d / %d / %d' % (val['counts']['root_exports'], val['counts']['command_exports'], val['counts']['condition_exports'])],
        ['Command classes', '%d (CBS %d, BCS %d, BP %d)' % (len(cmds), sum(1 for c in cmds.values() if c['family'] == 'CBS'),
                                                            sum(1 for c in cmds.values() if c['family'] == 'BCS'),
                                                            sum(1 for c in cmds.values() if c['family'] == 'BP'))],
        ['Native commands: curated / derived', '%d / %d' % (s['command_classes_curated_native'], s['command_classes_derived_native'])],
        ['Conditions total / used / unused', '%d / %d / %d' % (len(conds), s['condition_classes_used_in_scripts'], s['condition_classes_unused'])],
        ['Conditions: curated / derived', '%d / %d' % (s['condition_classes_curated'], s['condition_classes_derived'])],
        ['VM core entries', '%d (%d with pseudocode, %d disassembly-only)' % (len(vm_core), s['vm_core_with_pseudocode'], len(s['vm_core_with_disassembly_only']))],
        ['Native commands with embedded pseudocode', '%d/%d' % (s['command_classes_with_pseudocode_excerpt'], s['command_classes_native'])],
        ['Conditions with embedded pseudocode', '%d/%d' % (s['condition_classes_with_pseudocode_excerpt'], len(conds))],
        ['RunScript exports resolved / dangling', '%d / %d (%d distinct target assets)' % (s['run_script_exports'], s['run_script_unresolved'], val['run_script']['distinct_target_assets'])],
        ['BP classes resolved via bytecode', '%d shipped + 2 decoded-unused packages' % sum(1 for c in cmds.values() if c.get('bp'))],
        ['Layout gaps (native command classes)', '%d (%s)' % (len(s['layout_gap_commands']), ', '.join(s['layout_gap_commands']))],
        ['Object references resolved', '%d/%d' % (val['object_references']['resolved_instances'], val['object_references']['total_instances'])],
    ]))
    a('')
    a('Key headline semantics:')
    a('')
    a('- **Dispatch contract (`0x14448b2d0` pump):** Execute is vtable slot 84 at `+0x2a0`. '
      'Return `0` means synchronous completion; the pump calls `post_exec 0x14448a1d0` and advances. '
      'Return `1` means yielded; state becomes `waiting(2)` unless a nested frame was pushed '
      '(`ctx+0x133==1`), where state stays `active(1)`.')
    a('- **Jump (`CBS_Command_Jump`):** Execute returns `0` and registers a target at `ctx+0xb8`; '
      '`post_exec` invokes `jump_handler 0x144488c50` to relocate the execution frame to the target export; '
      'slot90 is overridden at `0x14448e480`.')
    a('- **Conditions:** `cond_wrap 0x144486ff0` stores context at `cond+0x2c`, calls `cond_eval 0x144480730`, '
      'and XORs raw result with `bNegate` at `cond+0x28`. `cond_array 0x1444afbb0` ANDs conditions and returns '
      '*false* for an empty array; in contrast `CBS_Command_If` treats an empty Conditions list as true.')
    a('- **Switch:** `CBS_Command_Switch 0x14448f070` walks `Cases` in authored order via matcher `0x14448e290`; '
      'first match is appended to `SelectedCase` and pushed as a frame (`Case` then executes its `Commands`); '
      'an empty `Conditions` case matches as a default; no match returns `0`.')
    a('- **BP command classes:** all 4 script-used classes and both unused cooked letterbox packages were decoded '
      'from cooked Blueprint Kismet bytecode. They inherit base slot84 thunk `0x144486700` which dispatches '
      '`BlueprintImplementableEvent Execute`; the ubergraph programs call parent `CBS_Command:FinishExecute` '
      '(see residual unknown U10).')
    a('- **Missing RunScript target:** `CS_EVENT_060_00` does not exist in the cooked build. The single '
      'reference from `Search/CS_Serach_ConfirmFinishSearch` export 44 (outer 20) resolves to null, logs '
      '`the script asset could not be resolved` (`0x14756c310`), pushes no frame and returns `0` so the '
      'containing script continues. It must **not** be aliased to sibling `CS_EVENT_060_01`.')
    a('')

    # --------------------------------------------------------- provenance
    a('## 2. Provenance and reproducibility')
    a('')
    sh = recovered.get('source_hashes') or {}
    rows = []
    for path, info in (sh.get('committed_inputs') or {}).items():
        rows.append([path, info.get('bytes'), info.get('sha256')])
    for path, digest in (sh.get('builder', {}).get('helper_modules') or {}).items():
        rows.append([path, 'builder module', digest])
    a(_table(['Artifact', 'Bytes', 'SHA-256'], rows))
    a('')
    prov = recovered.get('provenance') or {}
    a('- Shipping executable: `%s`' % (prov.get('executable') or 'see inputs provenance'))
    a('- Work artifacts: `%s`' % _short(prov.get('work_artifacts'), 900))
    a('- Rebuild: `python tools/gameplay/build_eventscript_vm_recovered.py`; '
      'byte-stability check: `python tools/gameplay/build_eventscript_vm_recovered.py --check`.')
    a('- Verification: `python tools/gameplay/verify_eventscript_vm_recovered.py` and '
      '`python tests/gameplay/test_eventscript_vm_recovered.py -v`.')
    a('')

    # --------------------------------------------------------- execution model
    a('## 3. Execution model')
    a('')
    a('### 3.1 State machine')
    a('')
    a(_table(['Value', 'Meaning'], [[k, v] for k, v in sorted(sem['state_enum'].items())]))
    a('')
    a('Execution-model claims (each sourced from decompiled VM core entries embedded in JSON):')
    a('')
    for item in sem['execution_model']:
        a('- ' + item)
    a('')

    a('### 3.2 Runtime context layout (`ctx`)')
    a('')
    a(_table(['Offset', 'Field', 'Meaning'], [
        [x.get('offset'), x.get('field'), x.get('meaning') or x.get('notes') or '']
        for x in sem.get('context_layout', [])
    ]))
    a('')
    a('### 3.3 Command runtime fields (`cmd`)')
    a('')
    a(_table(['Offset', 'Field', 'Meaning'], [
        [x.get('offset'), x.get('field'), x.get('meaning') or ''] for x in sem.get('command_runtime_fields', [])
    ]))
    a('')

    a('### 3.4 VM core entry points (%d)' % len(vm_core))
    a('')
    rows = []
    for x in vm_core:
        ev = x.get('evidence') or {}
        kind = ev.get('excerpt_kind', '')
        rows.append([_code(x['id']), x['va'], x['size'], kind, 'decompiled' if ev.get('decompiled') else 'disassembly',
                     _short(x.get('summary') or x.get('role'), 420)])
    a(_table(['ID', 'VA', 'Bytes', 'Evidence', 'Kind', 'Summary'], rows))
    a('')

    a('### 3.5 Vtable contract')
    a('')
    for k in ('bcs_base_vtable', 'cbs_base_vtable', 'slot84_vtable_offset', 'slot85_vtable_offset',
              'slot86_vtable_offset', 'slot87_vtable_offset', 'slot88_vtable_offset', 'slot89_vtable_offset',
              'slot90_vtable_offset', 'slot91_vtable_offset', 'slot92_vtable_offset'):
        if k in vtable:
            a('- `%s` = `%s`' % (k, vtable[k]))
    a('')
    a('**BCS slots (base `0x14785dfa8`):**')
    a('')
    a(_table(['Slot', 'Offset', 'Contract'], [[x['slot'], x['offset'], x['contract']] for x in vtable.get('bcs_slots', [])]))
    a('')
    a('**CBS slots (base `0x147562518`):**')
    a('')
    a(_table(['Slot', 'Offset', 'Contract'], [[x['slot'], x['offset'], x['contract']] for x in vtable.get('cbs_slots', [])]))
    a('')
    for k in ('cbs_after_slots', 'bcs_command_vtable_layout', 'condition_vtable_layout'):
        if vtable.get(k):
            a('- ' + vtable[k])
    a('')
    cross = recovered['execution_model'].get('prior_cross_reference') or {}
    xcheck = cross.get('p09_exact_cross_check') or {}
    if xcheck:
        a('Cross-check with p38 machine diff: %d/%d native classes match on vtable, slot84 VA, and Execute/Evaluate VA (%d mismatches). '
          'Peer-only classes: %s.' % (xcheck.get('vtable_matches', 0), xcheck.get('p38_native_classes_checked', 0),
                                      len(xcheck.get('mismatch_detail') or []),
                                      ', '.join(xcheck.get('peer_only_execute_classes') or [])))
        a('')
    if cross.get('p09_vtable_discrepancies'):
        a('Reconciled earlier vtable discrepancies:')
        a('')
        for d in cross['p09_vtable_discrepancies']:
            a('- `%s`: %s' % (d['class'], d['note']))
        a('')

    a('### 3.6 Condition evaluation contract')
    a('')
    for k, v in sem['condition_evaluation'].items():
        a('- `%s`: %s' % (k, v))
    a('')

    a('### 3.7 CBS builtins and handler address map')
    a('')
    builtins = sem.get('cbs_builtins') or {}
    rows = []
    for k, v in builtins.items():
        if k == 'conditions':
            continue
        rows.append([k, v, 'command/handler'])
    for k, v in (builtins.get('conditions') or {}).items():
        rows.append([k, v, 'condition handler'])
    a(_table(['Builtin', 'VA', 'Kind'], rows))
    a('')
    a('Note: the 173 command classes used in shipped scripts contain 12 `CBS_Command_*` classes. '
      '`cbs_command_notes` additionally records the shared base/base-class note for `CBS_Command_Dialogue` / '
      '`BCS_ChobiCommand_SubLevelBase` (handler `0x144486700`, 16-byte leaf calling dialogue helper `0x1444807a0` '
      'and returning 1); those base classes are not instantiated in the 126 cooked scripts and are retained in '
      '`execution_model.semantics`.')
    a('')

    a('### 3.8 Curated CBS command semantics')
    a('')
    for name in sorted(sem.get('cbs_command_notes') or {}):
        a('#### %s' % name)
        a('')
        a(sem['cbs_command_notes'][name])
        a('')
    a('### 3.9 Curated BCS command notes')
    a('')
    for name in sorted(sem.get('bcs_command_notes') or {}):
        a('#### %s' % name)
        a('')
        a(sem['bcs_command_notes'][name])
        a('')
    a('### 3.10 Curated condition notes (CBS and BCS)')
    a('')
    for group in ('cbs_condition_notes', 'bcs_condition_notes'):
        a('#### %s' % group)
        a('')
        for name in sorted(sem.get(group) or {}):
            a('- **%s:** %s' % (name, sem[group][name]))
        a('')

    # --------------------------------------------------------- serialization
    a('## 4. Serialization, property layouts and constructor defaults')
    a('')
    pt = recovered['serialization'].get('property_type_system') or {}
    a('### 4.1 Unversioned tagged-property model')
    a('')
    for item in defaults.get('serialization_model', []):
        a('- **%s** (%s): %s' % (item.get('claim'), item.get('confidence'), item.get('evidence')))
    a('')
    if pt:
        a('Property type system summary:')
        a('')
        for k in ('kind_counts', 'schema_property_kinds', 'value_type_counts'):
            if k in pt:
                a('- `%s`: %s' % (k, _short(pt[k], 900)))
        a('')
    a('### 4.2 Native constructor defaults (18 verified constructors)')
    a('')
    rows = []
    for ctor in defaults.get('native_ctor_defaults', []):
        fields = []
        for f in ctor.get('fields', []):
            obs = f.get('observed') or {}
            fields.append('%s @ %s = %s [present=%s omitted=%s]' % (
                f['property'], f.get('offset'), f.get('value'), obs.get('present'), obs.get('omitted')))
        rows.append([ctor['class'], ctor.get('ctor_va'), '; '.join(fields), ctor.get('evidence')])
    a(_table(['Class', 'Ctor VA', 'Fields / defaults / observed', 'Evidence'], rows))
    a('')
    if defaults.get('ctor_correction_note'):
        a('**Correction note:** ' + str(defaults['ctor_correction_note']))
        a('')
    a('### 4.3 Observed literal serialization and omissions')
    a('')
    lit = defaults.get('observed_literal_counts') or {}
    a(_table(['Literal kind', 'Count'], [[k, v] for k, v in lit.items()]))
    a('')
    nv = defaults.get('never_serialized_property_frequency') or {}
    a('Never-serialized property frequency (top 30 by class count):')
    a('')
    items = sorted(nv.items(), key=lambda kv: (-(kv[1] if isinstance(kv[1], int) else (kv[1].get('class_count', 0) if isinstance(kv[1], dict) else 0)), str(kv[0])))
    if items:
        rows = []
        for name, info in items[:30]:
            rows.append([name, _short(info, 220)])
        a(_table(['Property', 'Frequency / classes'], rows))
    else:
        a('See `serialization.defaults_and_omissions.never_serialized_property_frequency` in JSON.')
    a('')
    a('**Case studies:**')
    a('')
    for cs in defaults.get('case_studies', []):
        a('- **%s — %s:** %s (confidence `%s`; evidence `%s`)' % (
            cs.get('class'), cs.get('title'), cs.get('behavior'), cs.get('confidence'), cs.get('evidence')))
    a('')
    hc = defaults.get('hide_comic_blackout_wait_true_exports')
    if hc:
        a('`HideComicBlackOut.Wait` explicit-true exports despite ctor default `false`: %d recorded in `defaults_and_omissions.hide_comic_blackout_wait_true_exports`.' % len(hc))
        a('')
    a('### 4.4 Command property layout coverage')
    a('')
    a('162 of 169 native command classes have parsed offsets for every schema property outside the three BCS base runtime '
      'properties (`RequiredContextClass`, `ActiveInstance`, `TimerWorld`). The remaining 7 classes have honest layout '
      'gaps because their base-class constructors (`CBS_Command_Dialogue`, `BCS_ChobiCommand_SubLevelBase`) are not in '
      'the decompiled class digest:')
    a('')
    rows = []
    for name in s.get('layout_gap_commands', []):
        c = cmds[name]
        rows.append([name, ', '.join(c['schema'].get('layout_missing_schema_properties') or []),
                     c['schema'].get('layout_source'), _handler_va(c)])
    a(_table(['Class', 'Missing offsets', 'Layout source', 'Execute VA'], rows))
    a('')

    # --------------------------------------------------------- command catalog
    a('## 5. Command catalog (%d classes)' % len(cmds))
    a('')
    a('Every command class in the 126 scripts has a dispatch binding, recovered semantic row, confidence level and '
      'test vector. Three evidence tiers are used and labelled explicitly:')
    a('')
    a('- `confirmed_decompiled_curated` (%d native commands): hand-curated from the decompiled Execute body.'
      % s['command_classes_curated_native'])
    a('- `confirmed_handler_binding_and_decompiled_control_flow_downstream_callees_not_individually_reversed` '
      '(%d native commands): binding and top-level decompiled control flow/return expressions are confirmed; '
      'downstream callee game effects are not individually reversed in this pass. The embedded Ghidra pseudocode '
      'excerpt is retained with SHA-256 in JSON.' % s['command_classes_derived_native'])
    a('- `decoded_kismet_bytecode_exact` (%d Blueprint classes): Kismet ubergraph decoded from cooked packages; '
      'residual unknown is the native body of shared `CBS_Command:FinishExecute`.' % s['command_classes_bp_resolved'])
    a('')
    for family, title in (('CBS', '5.1 CBS commands'), ('BCS', '5.2 BCS commands'), ('BP', '5.3 Blueprint command classes')):
        subset = [(n, c) for n, c in sorted(cmds.items()) if c['family'] == family]
        a('### %s (%d)' % (title, len(subset)))
        a('')
        rows = []
        for name, c in subset:
            hand = c.get('handler') or {}
            bpr = c.get('bp_resolved') or {}
            if family == 'BP':
                bind = 'thunk 0x144486700; entry off %s; %d steps' % (bpr.get('entry_offset'), len(bpr.get('steps') or []))
                size = 'BP'
            else:
                bind = 'vt `%s` slot84 `%s` -> `%s`' % (hand.get('vtable'), hand.get('slot84_va'), hand.get('execute_va'))
                size = hand.get('execute_size', '')
            rows.append([_code(name), c.get('decoded_exports'), bind, size,
                         _return_class(c), c['semantics'].get('confidence', '').replace('confirmed_', ''),
                         _short(c['semantics'].get('summary'), 260)])
        a(_table(['Class', 'Exports', 'Binding', 'Size (B)', 'Return class / contract', 'Confidence', 'Recovered semantics summary'], rows))
        a('')

    # --------------------------------------------------------- condition catalog
    a('## 6. Condition catalog (%d native classes)' % len(conds))
    a('')
    a('Condition dispatch: all 53 vtables have slot84 (`+0x2a0`) = native Evaluate and slot85 (`+0x2a8`) = '
      'helper `0x1444870e0`. The wrapper XORs raw result with `bNegate` at `cond+0x28`. 41 classes appear in the '
      '126 shipped scripts; 12 are recovered but unused.')
    a('')
    rows = []
    for name, c in sorted(conds.items()):
        hand = c.get('handler') or {}
        rows.append([_code(name), c.get('decoded_exports') or 0, hand.get('vtable'), hand.get('slot84_va'),
                     hand.get('evaluate_va'), hand.get('evaluate_size'), hand.get('vtable_name_slot'),
                     c['semantics'].get('confidence', '').replace('confirmed_', ''),
                     _short(c['semantics'].get('summary'), 280)])
    a(_table(['Class', 'Exports', 'Vtable', 'Slot84', 'Evaluate VA', 'Size (B)', 'Name slot', 'Confidence', 'Summary'], rows))
    a('')
    a('Condition property offsets were not systematically parsed into per-class offset tables; each row retains '
      'observed schema values and Evaluate excerpts expose read offsets (residual gap P09_U12). Four CBS conditions '
      'with zero exports have schema gaps (U9). BCS condition accessor identity remains U7.')
    a('')

    # --------------------------------------------------------- BP resolution
    a('## 7. Blueprint command resolution from Kismet bytecode')
    a('')
    bp = recovered['bp_resolution']
    a('- Method: ' + bp.get('method', ''))
    a('- Confidence: ' + bp.get('confidence', ''))
    bd = bp.get('base_dispatch') or {}
    a('- Base dispatch: slot84 thunk `%s` -> helper `%s` -> UFunction FName `%s` -> ProcessEvent slot74 `%s`. %s'
      % (bd.get('base_vtable_slot84_thunk'), bd.get('helper'), bd.get('ufunction_fname'),
         bd.get('process_event_slot74'), bd.get('rule')))
    a('')
    a('Usage:')
    a('')
    a(_table(['BP class', 'Script exports'], [[k, v] for k, v in (bp.get('used_classes') or {}).items()]))
    a('')
    for name, note in (bp.get('unused_cooked_packages') or {}).items():
        a('- `%s`: %s' % (name, note))
    a('')
    rows = []
    resolved = bp.get('resolved') or {}
    for name in sorted(resolved):
        b = resolved[name]
        rows.append([_code(name), b.get('entry_offset'), len(b.get('steps') or []),
                     b.get('parent_execute_call'), b.get('finish_call'),
                     b.get('summary'), b.get('confidence')])
    a(_table(['Class', 'Entry bytecode offset', 'CFG steps', 'Parent call', 'Finish call', 'Program summary', 'Confidence'], rows))
    a('')
    a('### 7.1 Decoded Kismet program steps (all 6 packages)')
    a('')
    for name in sorted(resolved):
        b = resolved[name]
        a('#### %s' % name)
        a('')
        a('- Package: `%s`; entry offset `%s`; functions: %s' % (
            b.get('package_short'), b.get('entry_offset'), ', '.join(b.get('functions') or [])))
        a('- CFG summary: %s' % b.get('summary'))
        if b.get('notes'):
            a('- Notes: %s' % '; '.join(b.get('notes') or []))
        a('')
        rows = []
        for st in b.get('steps') or []:
            rows.append([st.get('pc'), 'latent_resume' if st.get('latent_resume') else '',
                         st.get('op')])
        a(_table(['Bytecode pc', 'Latent resume', 'Operation'], rows))
        a('')
    a('### 7.2 Raw decoded program text')
    a('')
    a('```text')
    a(str(bp.get('decoded_program_text') or '').rstrip())
    a('```')
    a('')

    # --------------------------------------------------------- validation
    a('## 8. Validation of all 126 decoded EventScript assets')
    a('')
    a('Independent validator over `analysis/gameplay/event_scripts_decoded.json`:')
    a('')
    a('### 8.1 Counts')
    a('')
    cnt = val['counts']
    rows = []
    for k in ('scripts', 'exports_total', 'root_exports', 'command_exports', 'condition_exports',
              'properties_total', 'top_level_nodes', 'subobjects'):
        exp = cnt.get('expected_from_p54', {}).get(k)
        rows.append([k, cnt.get(k), exp, 'MATCH' if exp == cnt.get(k) else 'DIFF'])
    a(_table(['Count', 'Observed', 'Expected (p54)', 'Result'], rows))
    a('')
    a('### 8.2 Class coverage and handler bindings')
    a('')
    cc = val['class_coverage']
    hb = val['handler_bindings']
    a(_table(['Check', 'Value'], [
        ['Command classes used / known', '%d / %d (all known: %s)' % (cc['command_classes_used'], cc['command_classes_known'], cc['command_classes_all_used_known'])],
        ['Condition classes used / known', '%d / %d (all known: %s)' % (cc['condition_classes_used'], cc['condition_classes_known'], cc['condition_classes_all_used_known'])],
        ['Unused condition classes', ', '.join(cc['unused_condition_classes_known']) or '(none)'],
        ['Command exports by family', cc['command_exports_by_family']],
        ['Condition exports by family', cc['condition_exports_by_family']],
        ['Native commands with recovered binding', hb['native_command_handlers_checked']],
        ['BP commands resolved via bytecode', hb['bp_command_classes_resolved_via_bytecode']],
        ['Conditions with recovered binding', hb['condition_handlers_checked']],
        ['Unknown class exports / missing bindings', '%d / %d' % (hb['unknown_command_or_condition_class_exports'], hb['missing_native_handler_bindings'])],
        ['All used classes have recovered handlers', hb['all_used_classes_have_recovered_handlers']],
    ]))
    a('')
    a('### 8.3 Object reference, outer-chain, execution-order and schema integrity')
    a('')
    refs = val['object_references']
    sp = val['serialized_properties']
    a(_table(['Check', 'Result'], [
        ['Reference rule', refs['rule']],
        ['Reference instances resolved / total / dangling', '%d / %d / %d' % (refs['resolved_instances'], refs['total_instances'], refs['dangling_instances'])],
        ['All non-root exports referenced exactly once', refs['all_non_root_exports_referenced_exactly_once']],
        ['Unreachable non-root exports / outer-chain errors', '%d / %d' % (refs['unreachable_non_root_exports'], refs['outer_chain_errors'])],
        ['Execution-order entries / errors', '%d / %d' % (refs['execution_order_entries'], refs['execution_order_errors'])],
        ['Mapped serialized property instances checked', sp['mapped_property_instances_checked']],
        ['Schema missing / type mismatches', '%d / %d' % (sp['missing_from_schema'], sp['type_mismatches'])],
        ['All property names and kinds match schema', sp['all_mapped_property_names_and_types_match_schema']],
    ]))
    a('')
    a('### 8.4 RunScript resolution and missing target')
    a('')
    rs = val['run_script']
    mt = rs['missing_target_analysis']
    a(_table(['RunScript metric', 'Value'], [
        ['Exports', rs['export_count']],
        ['Resolved / unresolved', '%d / %d' % (rs['resolved_count'], rs['unresolved_count'])],
        ['Distinct target assets / distinct resolved', '%d / %d' % (rs['distinct_target_assets'], rs['distinct_resolved_target_assets'])],
        ['Serialized SubCommands count', rs['sub_commands_serialized_total']],
        ['Missing target present in decoded scripts', mt['present_in_126_decoded_assets']],
        ['Sibling CS_EVENT_060_01 present / exports', '%s / %d' % (mt['sibling_asset']['present'], mt['sibling_asset']['export_count'])],
    ]))
    a('')
    if mt.get('unresolved_references'):
        row = mt['unresolved_references'][0]
        a('The single dangling reference:')
        a('')
        a('- Source script: `%s`' % row['script'])
        a('- RunScript export index: `%s`; outer export index: `%s`; script-local name: `%s`'
          % (row['export_index'], row['outer_export_index'], row['name']))
        a('- Requested target path: `%s` (asset `%s`, absent)' % (row['target_path'], row['target_asset_path']))
        a('- Native behavior: resolver `%s` returns null; logs `%s` at `%s`; no frame is pushed; Execute returns `%s` '
          '(synchronous completion, pump continues with next command).'
          % (mt['resolved_behavior']['resolver'], mt['resolved_behavior']['diagnostic_string'],
             mt['resolved_behavior']['diagnostic_string_va'], mt['resolved_behavior']['missing_return']))
        a('- No alias: the sibling `CS_EVENT_060_01` exists and is referenced only by `%s` export `%s`; substituting it '
          'for the missing `CS_EVENT_060_00` is forbidden.'
          % (mt['sibling_asset']['referenced_by'][0]['script'], mt['sibling_asset']['referenced_by'][0]['export_index']))
        a('')
    a('### 8.5 Switch inventory and p54 anomaly cross-check')
    a('')
    sw = val['switch_inventory']
    a('All %d Switch exports in the 126 scripts:' % sw['switch_exports'])
    a('')
    a(_table(['Pattern', 'Switch exports'], [[k, v] for k, v in sorted(sw['pattern_counts'].items())]))
    a('')
    an = sw['anomalies_p54_cross_check']
    a('p54 `anomalies.switch_case_anomalies`: %d rows, %d matched, all_match=%s, mismatches=%d.'
      % (an['p54_anomaly_rows'], an['matched_rows'], an['all_match'], len(an['mismatches'])))
    a('')
    if an['mismatches']:
        for m in an['mismatches']:
            a('- MISMATCH: %s' % m)
        a('')
    rows = []
    for r in an['rows']:
        rows.append([r['script'], r['switch_export_index'], r['pattern'], r['case_count']])
    a(_table(['Script', 'Switch export', 'Pattern', 'Cases'], rows))
    a('')
    a('### 8.6 Backward jumps')
    a('')
    bj = val['backward_jumps']
    a('Explicit `bBackward=true` Jump exports: %d.' % bj['explicit_bBackward_true_exports'])
    a('')
    a(_table(['Script', 'Export index', 'Label', 'TargetPath'], [
        [x['script'], x['export_index'], x.get('label'), x.get('target_path')] for x in bj['exports']
    ]))
    a('')
    a('All 65 Jump exports have a single TargetPath entry with `Section="None"`; the backward flag is serialized only '
      'on the two exports above. Both target `execution_order` index 75 (Label `運命の選択`, export 128).')
    a('')

    a('### 8.7 Special script counts')
    a('')
    sp2 = val['special_scripts']
    a('- Scripts with BP command exports: %d' % sp2['scripts_with_bp_command_exports'])
    a('- Scripts with an unresolved RunScript target: %d' % sp2['scripts_with_unresolved_run_script'])
    a('- Scripts with an explicit backward Jump: %d' % sp2['scripts_with_backward_jump'])
    a('')

    a('### 8.8 Per-script validation results')
    a('')
    rows = []
    for row in val['per_script']:
        rows.append([row['asset_path'], row.get('category'), row['exports'], row['commands'],
                     row['conditions'], row['run_script_exports'], row['unresolved_run_script_exports'],
                     row['unknown_bp_command_exports'], row['status']])
    a(_table(['Asset', 'Category', 'Exports', 'Commands', 'Conditions', 'RunScript', 'Unresolved RunScript',
              'BP exports', 'Status'], rows))
    a('')

    # --------------------------------------------------------- anomalies/missing
    a('## 9. Anomalies, missing targets and BP usage')
    a('')
    serial = recovered['serialization']
    anomalies = serial.get('anomalies') or {}
    a('### 9.1 p54 anomaly summary')
    a('')
    for k, v in anomalies.items():
        if k == 'switch_case_anomalies':
            a('- `%s`: %d recorded switch anomaly rows (independently matched above).' % (k, len(v)))
        else:
            a('- `%s`: %s' % (k, _short(v, 700)))
    a('')
    a('### 9.2 BP command export usage')
    a('')
    bpu = val['bp_command_usage']
    a(_table(['BP class', 'Shipped script exports'], [[k, v] for k, v in sorted(bpu['classes'].items())]))
    a('')
    a('Unused cooked BP packages: %s.' % ', '.join(bpu['unused_cooked_bp_packages']))
    a('')
    a('### 9.3 Execution-order and reference provenance details')
    a('')
    a('Execution-order integrity summary: %s' % _short(serial.get('execution_order_integrity'), 900))
    a('')
    a('References summary: total=%s, resolved=%s, unresolved=%s, exactly-once=%s, unreferenced=%s, multiply-referenced=%s.'
      % ((serial.get('references') or {}).get('total_reference_instances'),
         (serial.get('references') or {}).get('resolved_reference_instances'),
         (serial.get('references') or {}).get('unresolved_reference_instances'),
         (serial.get('references') or {}).get('all_non_root_exports_referenced_exactly_once'),
         (serial.get('references') or {}).get('unreferenced_non_root_exports'),
         (serial.get('references') or {}).get('multiply_referenced_non_root_exports')))
    a('')

    # --------------------------------------------------------- unknowns
    a('## 10. Unknowns, blockers and next probes')
    a('')
    rows = []
    for u in recovered.get('unknowns_and_blockers', []):
        rows.append([_code(u.get('id')), u.get('p09_status', 'open'), u.get('summary'),
                     u.get('evidence'), u.get('next_probe')])
    a(_table(['ID', 'Status in p09', 'Summary', 'Evidence', 'Next probe'], rows))
    a('')

    # --------------------------------------------------------- vectors
    a('## 11. Test vectors and verification')
    a('')
    vc = vectors['counts']
    a(_table(['Vector group', 'Count'], [[k, v] for k, v in vc.items()]))
    a('')
    a('Verification commands:')
    a('')
    a('```powershell')
    a('python tools/gameplay/build_eventscript_vm_recovered.py --check')
    a('python tools/gameplay/verify_eventscript_vm_recovered.py')
    a('python tests/gameplay/test_eventscript_vm_recovered.py -v')
    a('```')
    a('')
    a('The reference host model (`tools/gameplay/eventscript_vm_reference.py`) executes the recovered VM core and '
      'CBS control-flow/condition semantics against the behavioral vectors and walks all 126 decoded scripts as a '
      'structural dry run. Native BCS game-effect handlers are verified by dispatch binding and AL return-class '
      'vectors; when walking scripts they follow a documented deterministic yield/resume policy rather than '
      'claiming game-state side effects that are not modeled.')
    a('')
    a('## 12. Deliverable map')
    a('')
    a(_table(['Deliverable', 'Contents'], [
        ['`analysis/gameplay/eventscript_vm_inputs.json`', 'Committed derived input snapshot (exe-address bindings, decompiled summaries/excerpts, property layouts, observed values, vtable map, BP decoded packages, p54 catalog cross-references). No original binaries.'],
        ['`analysis/gameplay/eventscript_vm_recovered.json`', 'Machine-readable dossier, schema `dgps4.eventscript_vm_recovered/1`; all 173 command and 53 condition rows with excerpts, hashes, semantics, confidence and validation results.'],
        ['`docs/gameplay/eventscript_vm_recovered.md`', 'This document.'],
        ['`tests/vectors/eventscript_vm_vectors.json`', 'Schema `dgps4.eventscript_vm_vectors/1`: 39 VM core, 173 command, 53 condition, ctor/serialization, behavioral and 126 per-script vectors.'],
        ['`tools/gameplay/build_eventscript_vm_recovered.py` + helper modules', 'Deterministic offline builder with `--check` byte-stability.'],
        ['`tools/gameplay/eventscript_vm_reference.py`', 'Host reference VM/structural evaluator for behavioral vectors and 126-script dry run.'],
        ['`tools/gameplay/verify_eventscript_vm_recovered.py`', 'Independent artifact/schema/truthfulness verifier.'],
        ['`tests/gameplay/test_eventscript_vm_recovered.py`', 'Unittest suite exercising opcode vectors, behavioral vectors, serialization, BP programs, 126-script validation and dry-run.'],
    ]))
    a('')
    return '\n'.join(out).rstrip() + '\n'
