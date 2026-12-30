#!/usr/bin/env python3
"""Unittest suite for the recovered EventScript handler-contract artifact (p17 helper: agent-48).

Exercises:
  * deterministic regeneration (--check and in-process builder) for the JSON + doc,
  * all 173 command and 53 condition class contracts against the p09 dossier,
  * independent export-count/property/occurrence cross-checks against the 126-script decode,
  * Blueprint command resolution for the 4 script-used BP classes,
  * constructor defaults/omissions recomputed from decoded scripts,
  * the single dangling RunScript target (CS_EVENT_060_00) and native missing-target contract,
  * carried unknowns/blockers and 126-script validation summary.

Run from the repository root:
  python -m unittest tests.gameplay.test_eventscript_handler_contract -v
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'gameplay'))

import gen_eventscript_handler_contract as gen  # noqa: E402

CONTRACT_PATH = ROOT / 'analysis' / 'gameplay' / 'eventscript_handler_contract.json'
DOC_PATH = ROOT / 'docs' / 'gameplay' / 'eventscript_handler_contract.md'
RECOVERED_PATH = ROOT / 'analysis' / 'gameplay' / 'eventscript_vm_recovered.json'
DECODED_PATH = ROOT / 'analysis' / 'gameplay' / 'event_scripts_decoded.json'
CLASSES_PATH = ROOT / 'analysis' / 'gameplay' / 'classes.json'
GENERATOR_PATH = ROOT / 'tools' / 'gameplay' / 'gen_eventscript_handler_contract.py'

with open(CONTRACT_PATH, encoding='utf-8') as f:
    CONTRACT = json.load(f)
with open(RECOVERED_PATH, encoding='utf-8') as f:
    RECOVERED = json.load(f)
with open(DECODED_PATH, encoding='utf-8') as f:
    DECODED = json.load(f)
with open(CLASSES_PATH, encoding='utf-8') as f:
    CLASSES = json.load(f)
ALL_DECLARED_CLASSES = {}
for _group in ('native_classes', 'chobiscript_classes'):
    for _cls in CLASSES[_group]['classes']:
        ALL_DECLARED_CLASSES[_cls['name']] = _cls

HEX_RE = re.compile(r'^0x[0-9a-f]+$')
ASSETS_BY_PATH = {a['asset_path']: a for a in DECODED['assets']}
EXPORTS_BY_CLASS = defaultdict(list)
EXPORT_LOOKUP = {}
for _asset in DECODED['assets']:
    for _export in _asset['exports']:
        EXPORTS_BY_CLASS[_export['class_name']].append((_asset, _export))
        EXPORT_LOOKUP[(_asset['event_script_relative_path'], _export['export_index'])] = (_asset, _export)

EXPECTED_COMMAND_RETURN_CLASSES = {
    'returns_false': 91,
    'returns_true_and_false': 54,
    'void_or_unspecified': 13,
    'returns_false_or_dynamic': 6,
    'blueprint_ubergraph_event': 4,
    'returns_true': 3,
    'returns_dynamic_bool': 2,
}
EXPECTED_LAYOUT_GAPS = [
    'BCS_ChobiCommand_AcceptDialogue',
    'BCS_ChobiCommand_ChoiceDialogue',
    'BCS_ChobiCommand_Dialogue',
    'BCS_ChobiCommand_DialogueNoVoice',
    'BCS_ChobiCommand_HideSubLevel',
    'BCS_ChobiCommand_ShowSubLevel',
    'BCS_ChobiCommand_VoiceSyncDialogue',
]
EXPECTED_UNMAPPED_COMMAND_SCHEMAS = [
    'BP_ChobiCommand_AddCoinBattleWin_C',
    'BP_ChobiCommand_HideCoinUI_C',
    'BP_ChobiCommand_HideSelectGlassGuide_C',
    'BP_ChobiCommand_ShowSelectGlassGuide_C',
]
EXPECTED_UNUSED_CONDITIONS = [
    'BCS_ChobiCondition_CurrentRound',
    'BCS_ChobiCondition_FamAlcoholState',
    'BCS_ChobiCondition_FamRoomDocumentsRead',
    'BCS_ChobiCondition_FirstCheer',
    'BCS_ChobiCondition_Language',
    'BCS_ChobiCondition_NewGame',
    'BCS_ChobiCondition_PlayerGoesFirst',
    'BCS_ChobiCondition_RabbitMemoAcquired',
    'CBS_Condition_ArgTag',
    'CBS_Condition_Bool',
    'CBS_Condition_Random',
    'CBS_Condition_ResultTag',
]
EXPECTED_UNMAPPED_CONDITION_SCHEMAS = EXPECTED_UNUSED_CONDITIONS
EXPECTED_EXTERNAL_SHARED_HANDLER = (
    'BCS_ChobiCommand_CountUpFamAlcoholMax',
    'BCS_ChobiCommand_CountUpFamAlcoholMaxToLevel',
)
EXPECTED_UNKNOWNS = [
    'U1_bp_unknown_commands', 'U2_uncalled_native_schema_gap',
    'U3_runscript_missing_target', 'U4_famdefeatsealed_target',
    'U5_p09_vtable_reconciliation', 'U6_schema_defaults_and_cbs_props',
    'U7_bcs_condition_accessor_identity', 'U8_long_bcs_handler_semantics',
    'U9_condition_schema_cbs_gaps', 'P09_U10_bp_finish_execute_native_body',
    'P09_U11_command_property_layout_gaps', 'P09_U12_condition_property_offsets',
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def find_prop(export, name):
    for prop in export.get('properties') or []:
        if prop.get('name') == name:
            return prop
    return None


def runscript_target_path(export):
    prop = find_prop(export, 'Script')
    assert prop is not None, 'RunScript export lacks Script property'
    value = prop.get('value')
    path = value['instanced_struct']['properties']['Path']
    return path


class HandlerContractTests(unittest.TestCase):
    def test_contract_schema_and_source_hashes(self):
        self.assertEqual(CONTRACT['schema'], 'dgps4.eventscript_handler_contract/1')
        self.assertEqual(CONTRACT['task'], 'p17')
        self.assertEqual(CONTRACT['helper'], 'agent-48')
        gen_from = CONTRACT['generated_from']
        self.assertEqual(gen_from['recovered_dossier']['path'], 'analysis/gameplay/eventscript_vm_recovered.json')
        self.assertEqual(gen_from['decoded_scripts']['path'], 'analysis/gameplay/event_scripts_decoded.json')
        self.assertEqual(gen_from['recovered_dossier']['sha256'], sha256_file(RECOVERED_PATH))
        self.assertEqual(gen_from['decoded_scripts']['sha256'], sha256_file(DECODED_PATH))
        self.assertEqual(gen_from['recovered_dossier']['bytes'], RECOVERED_PATH.stat().st_size)
        self.assertEqual(gen_from['decoded_scripts']['bytes'], DECODED_PATH.stat().st_size)
        self.assertEqual(gen_from['recovered_dossier']['schema'], 'dgps4.eventscript_vm_recovered/1')
        self.assertEqual(gen_from['decoded_scripts']['schema'], 'dgps4.event_script_decoded/1')
        self.assertTrue(GENERATOR_PATH.exists())

    def test_deterministic_regeneration_and_check_mode(self):
        contract = gen.build_contract(RECOVERED_PATH, DECODED_PATH)
        self.assertEqual(gen.render_json(contract), CONTRACT_PATH.read_text(encoding='utf-8'))
        self.assertEqual(gen.render_doc(contract), DOC_PATH.read_text(encoding='utf-8'))
        proc = subprocess.run(
            [sys.executable, str(GENERATOR_PATH), '--check'],
            cwd=str(ROOT), capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn('PASS', proc.stdout)

    def test_generator_rejects_mismatched_decoded_counts(self):
        tampered = copy.deepcopy(RECOVERED)
        name = 'CBS_Command_RunScript'
        tampered['commands'][name]['decoded_exports'] += 1
        with self.assertRaises(ValueError):
            gen.build_decoded_crosscheck(DECODED, tampered)

    def test_summary_counts_and_validation(self):
        s = CONTRACT['summary']
        self.assertEqual(s['commands_total'], 173)
        self.assertEqual(s['conditions_total'], 53)
        self.assertEqual(s['command_families'], {'BCS': 157, 'BP': 4, 'CBS': 12})
        self.assertEqual(s['condition_families'], {'BCS': 46, 'CBS': 7})
        self.assertEqual(s['native_commands_with_execute_va'], 169)
        self.assertEqual(s['bp_commands_with_resolution'], 4)
        self.assertEqual(s['conditions_with_evaluate_va'], 53)
        self.assertEqual(s['commands_with_curated_semantics'], 31)
        self.assertEqual(s['commands_with_decoded_kismet_semantics'], 4)
        self.assertEqual(s['conditions_with_curated_semantics'], 27)
        self.assertEqual(s['commands_with_mapped_schema'], 169)
        self.assertEqual(s['commands_with_unmapped_schema'],
                         EXPECTED_UNMAPPED_COMMAND_SCHEMAS)
        self.assertEqual(s['conditions_with_mapped_schema'], 41)
        self.assertEqual(s['conditions_with_unmapped_schema'],
                         EXPECTED_UNMAPPED_CONDITION_SCHEMAS)
        self.assertEqual(s['constructor_default_classes'], 18)
        self.assertEqual(s['constructor_default_fields'], 37)
        self.assertEqual(s['run_script_exports'], 153)
        self.assertEqual(s['run_script_resolved'], 152)
        self.assertEqual(s['missing_run_script_targets'], 1)
        self.assertEqual(s['validation_126_scripts'], 'PASS')
        self.assertEqual(s['unknowns_count'], 12)
        self.assertEqual(s['commands_with_layout_gaps'], EXPECTED_LAYOUT_GAPS)
        self.assertEqual(CONTRACT['validation_126_scripts']['validated_scripts'], 126)
        self.assertEqual(CONTRACT['validation_126_scripts']['failure_count'], 0)
        self.assertTrue(CONTRACT['validation_126_scripts']['all_checks_passed'])
        self.assertTrue(CONTRACT['validation_126_scripts']['all_126_scripts_validated'])

    def test_every_command_class_contract(self):
        self.assertEqual(list(CONTRACT['commands']), sorted(RECOVERED['commands']))
        self.assertEqual(len(CONTRACT['commands']), 173)
        for name, entry in CONTRACT['commands'].items():
            src = RECOVERED['commands'][name]
            self.assertEqual(entry['name'], name)
            self.assertEqual(entry['family'], src['family'])
            self.assertEqual(entry['kind'], 'command')
            self.assertEqual(entry['parent'], src['parent'])
            self.assertEqual(entry['category'], src['category'])
            self.assertEqual(entry['event_kind'], src['event_kind'])
            self.assertEqual(entry['decoded_exports'], src['decoded_exports'])
            self.assertEqual(entry['schema']['mapped'], src['schema']['mapped'])
            self.assertEqual(entry['return_contract']['class'],
                             src['semantics']['return_contract']['class'])
            self.assertEqual(bool(entry['semantics'].get('curated')),
                             bool((src.get('semantics') or {}).get('curated')))
            self.assertEqual(entry['semantics'].get('summary'),
                             (src.get('semantics') or {}).get('summary'))
            if src.get('curated_semantics') is not None:
                self.assertEqual(entry['semantics'].get('summary'),
                                 src['curated_semantics'])
            self.assertNotIn('excerpt', entry['semantics'])
            self.assertNotIn('pseudocode_excerpt', entry)
            if entry['family'] == 'BP':
                self.assertFalse(entry['schema']['mapped'])
                self.assertEqual(entry['schema']['mapping_chain'], [])
                self.assertIsNone(entry['handler'])
                self.assertIsNone(entry['handler_meta'])
                self.assertTrue(entry['bp'])
                self.assertIn('mechanism', entry['dispatch'])
                self.assertTrue(entry['bp_resolution']['steps'])
                self.assertEqual(entry['schema']['properties'], [])
                self.assertEqual(entry['semantics']['source'], 'decoded_kismet_bytecode')
                self.assertEqual(entry['evidence_file'], 'p54_event_bp_command_bytecode.json')
            else:
                self.assertTrue(entry['schema']['mapped'])
                self.assertEqual(entry['schema']['mapping_chain'][0], name)
                handler = entry['handler']
                self.assertIsNotNone(handler)
                self.assertRegex(handler['execute_va'], HEX_RE)
                self.assertRegex(handler['ctor_va'], HEX_RE)
                self.assertRegex(handler['vtable'], HEX_RE)
                self.assertEqual(handler['execute_va'], src['handler']['execute_va'])
                self.assertEqual(handler['ctor_va'], src['handler']['ctor_va'])
                self.assertEqual(handler['vtable'], src['handler']['vtable'])
                self.assertEqual(handler['slot84_va'], src['handler']['slot84_va'])
                self.assertEqual(handler['class_size'], src['handler']['class_size'])
                self.assertEqual(entry['handler_meta']['origin'], src['handler_meta']['origin'])
                self.assertIn(entry['handler_meta']['origin'], ('r02', 'r27'))
            for prop in entry['schema']['properties']:
                self.assertIn('kind', prop['type'])
                self.assertNotIn('top_values', prop['observed'])
            self.assertNotIn('top_values', entry['observed'].get('example', {}))

    def test_every_condition_class_contract(self):
        self.assertEqual(list(CONTRACT['conditions']), sorted(RECOVERED['conditions']))
        self.assertEqual(len(CONTRACT['conditions']), 53)
        for name, entry in CONTRACT['conditions'].items():
            src = RECOVERED['conditions'][name]
            self.assertEqual(entry['name'], name)
            self.assertEqual(entry['kind'], 'condition')
            self.assertEqual(entry['family'], src['family'])
            self.assertEqual(entry['parent'], src['parent'])
            self.assertEqual(entry['decoded_exports'], src['decoded_exports'])
            self.assertEqual(entry['handler']['evaluate_va'], src['handler']['evaluate_va'])
            self.assertRegex(entry['handler']['evaluate_va'], HEX_RE)
            self.assertEqual(entry['return_contract']['class'], 'boolean_condition')
            self.assertEqual(entry['return_contract']['raw_return_tokens'],
                             src['semantics']['return_contract']['raw_return_tokens'])
            self.assertEqual(bool(entry['semantics'].get('curated')),
                             bool((src.get('semantics') or {}).get('curated')))
            self.assertEqual(entry['semantics'].get('summary'),
                             (src.get('semantics') or {}).get('summary'))
            self.assertEqual(entry['schema']['mapped'], src['schema']['mapped'])
            self.assertEqual(entry['schema']['mapping_chain'][0], name)
            if name in EXPECTED_UNMAPPED_CONDITION_SCHEMAS:
                self.assertFalse(entry['schema']['mapped'])
                self.assertEqual(entry['schema']['properties'], [])
                self.assertEqual(entry['schema']['layout_source'], 'none')
            else:
                self.assertTrue(entry['schema']['mapped'])
            self.assertNotIn('excerpt', entry['semantics'])
            for prop in entry['schema']['properties']:
                self.assertIn('kind', prop['type'])
                self.assertNotIn('top_values', prop['observed'])

    def test_return_contract_class_distributions(self):
        cmd_counts = Counter(e['return_contract']['class'] for e in CONTRACT['commands'].values())
        self.assertEqual(dict(cmd_counts), EXPECTED_COMMAND_RETURN_CLASSES)
        cond_counts = Counter(e['return_contract']['class'] for e in CONTRACT['conditions'].values())
        self.assertEqual(dict(cond_counts), {'boolean_condition': 53})
        self.assertEqual(sum(cmd_counts.values()), 173)
        self.assertEqual(CONTRACT['summary']['command_return_classes'],
                         dict(sorted(EXPECTED_COMMAND_RETURN_CLASSES.items())))
        for name, entry in CONTRACT['commands'].items():
            if entry['return_contract']['class'] == 'void_or_unspecified':
                self.assertEqual(entry['return_contract']['raw_tokens'], [''])
            if entry['family'] == 'BP':
                rc = entry['return_contract']
                self.assertEqual(rc['slot84_thunk'], '0x144486700')
                self.assertTrue(rc['finish_execute_call_confirmed'])
                self.assertIn('FinishExecute', rc['vm_contract'])

    def test_shared_handler_relationships(self):
        weight = CONTRACT['commands']['CBS_Command_Weight']
        case = CONTRACT['commands']['CBS_Command_Case']
        self.assertIn('CBS_Command_Case', weight['handler']['shared_handler_with'])
        self.assertEqual(weight['handler']['execute_va'], case['handler']['execute_va'])
        catalog = {**CONTRACT['commands'], **CONTRACT['conditions']}
        known_names = set(catalog) | set(ALL_DECLARED_CLASSES)
        external = []
        for name, entry in catalog.items():
            handler = entry.get('handler')
            if not handler:
                continue
            for other in handler.get('shared_handler_with') or []:
                # A shared native handler may point at a declared native class
                # outside the 173-command/53-condition used-script catalog.
                self.assertIn(other, known_names)
                if other in CONTRACT['commands']:
                    self.assertEqual(handler.get('execute_va'),
                                     CONTRACT['commands'][other]['handler'].get('execute_va'))
                    self.assertIn(name,
                                  CONTRACT['commands'][other]['handler'].get('shared_handler_with') or [])
                elif other in CONTRACT['conditions']:
                    self.assertEqual(handler.get('evaluate_va'),
                                     CONTRACT['conditions'][other]['handler'].get('evaluate_va'))
                    self.assertIn(name,
                                  CONTRACT['conditions'][other]['handler'].get('shared_handler_with') or [])
                else:
                    external.append((name, other))
        self.assertEqual(external, [EXPECTED_EXTERNAL_SHARED_HANDLER])
        cls = ALL_DECLARED_CLASSES[EXPECTED_EXTERNAL_SHARED_HANDLER[1]]
        self.assertEqual(cls['parent'], EXPECTED_EXTERNAL_SHARED_HANDLER[0])
        self.assertNotIn(EXPECTED_EXTERNAL_SHARED_HANDLER[1], CONTRACT['commands'])
        self.assertNotIn(EXPECTED_EXTERNAL_SHARED_HANDLER[1], CONTRACT['conditions'])

    def test_decoded_export_cross_check(self):
        counts = Counter()
        roots = Counter()
        props_total = 0
        for asset in DECODED['assets']:
            for export in asset['exports']:
                counts[export['class_name']] += 1
                props_total += len(export.get('properties') or [])
                if export.get('is_root'):
                    roots[export['class_name']] += 1
        self.assertEqual(len(DECODED['assets']), 126)
        self.assertEqual(sum(counts.values()), 6547)
        self.assertEqual(roots, {'CBS_ScriptAsset': 126})
        self.assertEqual(props_total, 6541)
        self.assertEqual(CONTRACT['decoded_cross_check']['scripts'], 126)
        self.assertEqual(CONTRACT['decoded_cross_check']['exports_total'], 6547)
        self.assertEqual(CONTRACT['decoded_cross_check']['root_exports'], 126)
        self.assertEqual(CONTRACT['decoded_cross_check']['command_exports'], 6054)
        self.assertEqual(CONTRACT['decoded_cross_check']['condition_exports'], 367)
        self.assertEqual(CONTRACT['decoded_cross_check']['properties_total'], 6541)
        self.assertEqual(CONTRACT['decoded_cross_check']['command_classes_used'], 173)
        self.assertEqual(CONTRACT['decoded_cross_check']['condition_classes_used'], 41)
        self.assertEqual(CONTRACT['decoded_cross_check']['condition_classes_unused'],
                         EXPECTED_UNUSED_CONDITIONS)
        self.assertTrue(CONTRACT['decoded_cross_check']['all_class_export_counts_match_p09'])
        self.assertEqual(CONTRACT['decoded_cross_check']['unclassified_classes'], [])
        for name, entry in CONTRACT['commands'].items():
            self.assertEqual(counts.get(name, 0), entry['decoded_exports'], name)
        for name, entry in CONTRACT['conditions'].items():
            self.assertEqual(counts.get(name, 0), entry['decoded_exports'], name)
        self.assertEqual(sum(counts[n] for n in CONTRACT['commands']), 6054)
        self.assertEqual(sum(counts[n] for n in CONTRACT['conditions']), 367)
        self.assertEqual(CONTRACT['decoded_cross_check']['per_class_export_counts'],
                         dict(sorted(counts.items())))

    def test_blueprint_command_resolution(self):
        bp = CONTRACT['bp_command_resolution']
        expected_used = {
            'BP_ChobiCommand_AddCoinBattleWin_C': 4,
            'BP_ChobiCommand_HideCoinUI_C': 6,
            'BP_ChobiCommand_HideSelectGlassGuide_C': 4,
            'BP_ChobiCommand_ShowSelectGlassGuide_C': 3,
        }
        self.assertEqual(bp['used_classes'], expected_used)
        self.assertEqual(bp['base_dispatch']['base_vtable_slot84_thunk'], '0x144486700')
        self.assertEqual(bp['base_dispatch']['helper'], '0x1444807a0')
        self.assertEqual(bp['base_dispatch']['ufunction_fname'], '0x148ad2218')
        self.assertEqual(bp['base_dispatch']['process_event_slot74'], '0x1414cf160')
        self.assertEqual(sorted(bp['unused_cooked_packages']),
                         ['BP_ChobiCommand_HideLetterBox_C', 'BP_ChobiCommand_ShowLetterBox_C'])
        total = 0
        for name, count in expected_used.items():
            res = bp['resolved'][name]
            self.assertEqual(res['parent_execute_call'], "Class'CBS_Command:Execute'")
            self.assertEqual(res['finish_call'], "Class'CBS_Command:FinishExecute'")
            self.assertEqual(res['package_short'], name[:-2])
            self.assertTrue(res['functions'][0] == 'Execute')
            self.assertTrue(res['steps'])
            steps = res['steps']
            ops = [s['op'] for s in steps]
            self.assertIn("call parent Class'CBS_Command:Execute'", ops)
            self.assertTrue(any("call parent Class'CBS_Command:FinishExecute'" in op for op in ops))
            self.assertEqual(steps[0]['pc'], res['entry_offset'])
            occ = CONTRACT['commands'][name]['occurrences']
            self.assertEqual(len(occ), count)
            total += len(occ)
            for item in occ:
                asset, export = EXPORT_LOOKUP[(item['script'], item['export_index'])]
                self.assertEqual(export['class_name'], name)
                self.assertEqual(export['name'], item['name'])
                self.assertEqual(export['outer_export_index'], item['outer_export_index'])
                self.assertEqual(export['top_level_order'], item['top_level_order'])
            self.assertIsNone(CONTRACT['commands'][name]['handler_meta'])
            self.assertEqual(CONTRACT['commands'][name]['evidence_file'],
                             'p54_event_bp_command_bytecode.json')
        self.assertEqual(total, 17)
        addcoin = [s['op'] for s in bp['resolved']['BP_ChobiCommand_AddCoinBattleWin_C']['steps']]
        self.assertTrue(any('Array_Get(FoundWidgets, 0, Item)' in op and 'unguarded' in op for op in addcoin))
        self.assertTrue(any('Delay(self, 0.5' in op for op in addcoin))
        self.assertTrue(any('CalcVictoryCoinReward()' in op for op in addcoin))
        self.assertTrue(any('AddCoin(reward)' in op for op in addcoin))
        hide = [s['op'] for s in bp['resolved']['BP_ChobiCommand_HideCoinUI_C']['steps']]
        self.assertTrue(any('Array_IsNotEmpty(FoundWidgets)' in op for op in hide))
        hide_guide = [s['op'] for s in bp['resolved']['BP_ChobiCommand_HideSelectGlassGuide_C']['steps']]
        self.assertTrue(any('SelectGlassGuide.StartOut()' in op for op in hide_guide))
        show_guide = [s['op'] for s in bp['resolved']['BP_ChobiCommand_ShowSelectGlassGuide_C']['steps']]
        self.assertTrue(any('SelectGlassGuide.StartIn()' in op for op in show_guide))
        for track in ('AddCoinBattleWin', 'HideCoinUI', 'HideSelectGlassGuide', 'ShowSelectGlassGuide'):
            self.assertIn("BP_ChobiCommand_%s_C" % track, bp['resolved'])
        for unused_track in ('ShowLetterBox', 'HideLetterBox'):
            res = bp['resolved']['BP_ChobiCommand_%s_C' % unused_track]
            self.assertTrue(res['steps'])

    def test_constructor_defaults_recomputed_from_decoded(self):
        entries = CONTRACT['constructor_defaults']
        self.assertEqual(len(entries), 18)
        self.assertEqual(sum(len(e['fields']) for e in entries), 37)
        self.assertEqual([e['class'] for e in entries], sorted(e['class'] for e in entries))
        by_class = {e['class']: e for e in entries}
        expected_classes = {
            'BCS_ChobiCommand_FadeIn', 'BCS_ChobiCommand_FadeOut',
            'BCS_ChobiCommand_HideComicBlackOut', 'BCS_ChobiCommand_PlayBGM',
            'CBS_Command_CallFunction', 'CBS_Command_Case', 'CBS_Command_If',
            'CBS_Command_Jump', 'CBS_Command_Label', 'CBS_Command_Log',
            'CBS_Command_Random', 'CBS_Command_RunScript', 'CBS_Command_Switch',
            'CBS_Command_Wait', 'CBS_Command_Weight', 'CBS_Condition_ArgBool',
            'CBS_Condition_ArgInt', 'CBS_Condition_ResultIndex',
        }
        self.assertEqual(set(by_class), expected_classes)
        for entry in entries:
            self.assertRegex(entry['ctor_va'], HEX_RE)
            for field in entry['fields']:
                if (entry['class'], field['property']) == (
                        'BCS_ChobiCommand_FadeOut', 'Color'):
                    # p09 marks this dword-opaque-black default as not
                    # comparable against decoded color values; it is never
                    # serialized in the 126 scripts.
                    self.assertFalse(field['default_comparison_supported'])
                    self.assertIsNone(field['explicit_present_equals_default'])
                    self.assertEqual(field['value'], 4278190080)
                else:
                    self.assertTrue(field['default_comparison_supported'],
                                    (entry['class'], field['property']))
                    self.assertEqual(field['explicit_present_equals_default'], 0,
                                     (entry['class'], field['property']))
                self.assertTrue(field['omission_consistent_with_ctor_default'],
                                (entry['class'], field['property']))
                exports = [e for _a, e in EXPORTS_BY_CLASS[entry['class']]]
                present = sum(1 for e in exports if find_prop(e, field['property']) is not None)
                omitted = len(exports) - present
                self.assertEqual(field['observed']['present'], present,
                                 (entry['class'], field['property']))
                self.assertEqual(field['observed']['omitted'], omitted,
                                 (entry['class'], field['property']))
                self.assertEqual(field['observed']['export_count'], len(exports),
                                 (entry['class'], field['property']))
        weight = by_class['CBS_Command_Weight']['fields'][0]
        self.assertEqual((weight['property'], weight['offset'], weight['value']), ('Weight', '0x80', 1.0))
        self.assertEqual((weight['observed']['present'], weight['observed']['omitted']), (0, 475))
        wait = by_class['CBS_Command_Wait']['fields'][0]
        self.assertEqual((wait['property'], wait['offset'], wait['value']), ('Seconds', '0x80', 0.0))
        self.assertEqual((wait['observed']['present'], wait['observed']['omitted']), (429, 0))
        jump = {f['property']: f for f in by_class['CBS_Command_Jump']['fields']}
        self.assertEqual(jump['Label']['value'], '')
        self.assertEqual(jump['TargetPath']['value'], [])
        self.assertEqual(jump['bBackward']['value'], False)
        self.assertEqual((jump['bBackward']['observed']['present'],
                          jump['bBackward']['observed']['omitted']), (2, 63))
        self.assertEqual(by_class['BCS_ChobiCommand_FadeIn']['fields'][0]['value'], 1.0)
        self.assertEqual(by_class['BCS_ChobiCommand_HideComicBlackOut']['fields'][0]['value'], 0.5)
        self.assertEqual(by_class['BCS_ChobiCommand_HideComicBlackOut']['fields'][1]['value'], False)
        self.assertEqual(by_class['CBS_Condition_ArgInt']['fields'][1]['value'], 0)
        self.assertEqual(by_class['CBS_Condition_ResultIndex']['fields'][1]['value'], 1)

    def test_missing_run_script_target_contract(self):
        mt = CONTRACT['missing_target_contract']
        self.assertEqual((mt['run_script_export_count'], mt['resolved_count'], mt['unresolved_count']),
                         (153, 152, 1))
        self.assertEqual(mt['distinct_target_assets'], 49)
        self.assertEqual(mt['distinct_resolved_target_assets'], 48)
        self.assertEqual(mt['sub_commands_serialized_total'], 0)
        self.assertEqual(len(mt['unresolved']), 1)
        unresolved = mt['unresolved'][0]
        self.assertEqual(unresolved['script'], 'Search/CS_Serach_ConfirmFinishSearch')
        self.assertEqual(unresolved['export_index'], 44)
        self.assertEqual(unresolved['name'], 'CBS_Command_RunScript_0')
        self.assertEqual(unresolved['outer_export_index'], 20)
        self.assertEqual(unresolved['target_asset_path'],
                         '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00')
        self.assertFalse(unresolved['resolved'])
        self.assertEqual(mt['search_target_export'],
                         {k: unresolved[k] for k in ('script', 'export_index', 'name',
                                                     'outer_export_index', 'target_asset_path')}
                         | {'resolved': False})
        self.assertEqual(mt['search_target_export']['resolved'], False)
        # Recompute from the 126 decoded scripts.
        runscripts = [e for _a, e in EXPORTS_BY_CLASS['CBS_Command_RunScript']]
        self.assertEqual(len(runscripts), 153)
        resolved = 0
        unresolved_sites = []
        for asset, export in EXPORTS_BY_CLASS['CBS_Command_RunScript']:
            target_path = runscript_target_path(export)
            asset_target = target_path.rsplit('.', 1)[0]
            if asset_target in ASSETS_BY_PATH:
                resolved += 1
            else:
                unresolved_sites.append((asset['event_script_relative_path'],
                                         export['export_index'], asset_target))
        self.assertEqual(resolved, 152)
        self.assertEqual(unresolved_sites,
                         [('Search/CS_Serach_ConfirmFinishSearch', 44,
                           '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00')])
        asset, export = EXPORT_LOOKUP[('Search/CS_Serach_ConfirmFinishSearch', 44)]
        self.assertEqual(export['class_name'], 'CBS_Command_RunScript')
        self.assertEqual(export['name'], 'CBS_Command_RunScript_0')
        self.assertEqual(export['outer_export_index'], 20)
        self.assertIsNone(export['top_level_order'])
        self.assertEqual(runscript_target_path(export),
                         '/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00')
        self.assertNotIn('/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00', ASSETS_BY_PATH)
        self.assertIn('/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01', ASSETS_BY_PATH)
        self.assertIn('/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01',
                      mt['similar_existing_assets'])
        self.assertEqual(mt['similar_existing_asset_referenced_by'],
                         ['Event/EVENT_070/CS_EVENT_070_00'])
        nb = mt['native_missing_target_behavior']
        self.assertEqual(nb['confidence'], 'confirmed_against_decompiled_handler')
        self.assertIn('0x14448eb60', nb['evidence'])
        self.assertIn('UNK_14756c310', nb['behavior'])
        self.assertIn('0x144484390', nb['behavior'])
        self.assertIn('returns 0', nb['behavior'])
        self.assertIn('no fallback redirect or alias', nb['behavior'])
        self.assertIn('aliasing it would invent behavior', mt['non_aliasing_note'])

    def test_unknowns_and_blockers_carried(self):
        unknowns = CONTRACT['unknowns_and_blockers']
        self.assertEqual(len(unknowns), 12)
        self.assertEqual([u['id'] for u in unknowns], EXPECTED_UNKNOWNS)
        by_id = {u['id']: u for u in unknowns}
        for u in unknowns:
            self.assertTrue(u.get('summary'))
            self.assertTrue(u.get('p09_status'))
            self.assertTrue(u.get('next_probe'))
        self.assertEqual(by_id['U1_bp_unknown_commands']['p09_status'],
                         'resolved_in_p09_via_decoded_kismet_bytecode')
        self.assertEqual(by_id['U3_runscript_missing_target']['p09_status'],
                         'resolved_as_original_missing_target_defect')
        self.assertEqual(by_id['U5_p09_vtable_reconciliation']['p09_status'],
                         'resolved_255_of_255_match')
        self.assertEqual(by_id['U9_condition_schema_cbs_gaps']['p09_status'],
                         'open_nonblocking_four_zero_export_cbs_conditions')
        self.assertIn('open_residual', by_id['P09_U10_bp_finish_execute_native_body']['p09_status'])
        self.assertIn('open_nonblocking', by_id['P09_U11_command_property_layout_gaps']['p09_status'])
        self.assertIn('open_nonblocking', by_id['U2_uncalled_native_schema_gap']['p09_status'])

    def test_schema_compaction_and_property_kind_counts(self):
        kinds = Counter()
        prop_total = 0
        mapped_by_group = {'commands': 0, 'conditions': 0}
        unmapped_by_group = {'commands': [], 'conditions': []}
        for group in ('commands', 'conditions'):
            for name, entry in CONTRACT[group].items():
                schema = entry['schema']
                if not schema['mapped']:
                    unmapped_by_group[group].append(name)
                    self.assertEqual(schema['properties'], [])
                    self.assertEqual(schema['layout_source'], 'none')
                    continue
                mapped_by_group[group] += 1
                self.assertTrue(schema['mapped'])
                self.assertGreaterEqual(len(schema['mapping_chain']), 2)
                self.assertEqual(schema['mapping_chain'][0], name)
                for prop in schema['properties']:
                    kinds[prop['type']['kind']] += 1
                    prop_total += 1
                    self.assertTrue({'present', 'omitted', 'distinct_values'}
                                    <= set(prop['observed']))
        self.assertEqual(mapped_by_group, {'commands': 169, 'conditions': 41})
        self.assertEqual(unmapped_by_group['commands'],
                         EXPECTED_UNMAPPED_COMMAND_SCHEMAS)
        self.assertEqual(unmapped_by_group['conditions'],
                         EXPECTED_UNMAPPED_CONDITION_SCHEMAS)
        self.assertEqual(prop_total, 1071)
        self.assertEqual(CONTRACT['summary']['command_schema_properties_total'], 962)
        self.assertEqual(CONTRACT['summary']['condition_schema_properties_total'], 109)
        self.assertEqual(dict(kinds), {
            'ArrayProperty': 20, 'BoolProperty': 122, 'ClassProperty': 169,
            'EnumProperty': 27, 'FloatProperty': 144, 'IntProperty': 25,
            'NameProperty': 35, 'ObjectProperty': 39, 'StrProperty': 1,
            'StructProperty': 86, 'TextProperty': 24, 'WeakObjectProperty': 379,
        })
        # Layout-gap classes remain mapped but lack complete own-property layout.
        # Hide/ShowSubLevel inherit from the uncalled BCS_ChobiCommand_SubLevelBase
        # and have no property layout source at all.
        no_layout_source = {
            'BCS_ChobiCommand_HideSubLevel',
            'BCS_ChobiCommand_ShowSubLevel',
        }
        for name in EXPECTED_LAYOUT_GAPS:
            schema = CONTRACT['commands'][name]['schema']
            self.assertTrue(schema['mapped'])
            self.assertFalse(schema['layout_complete_for_own_properties'], name)
            self.assertFalse(schema['layout_complete_for_schema_properties'], name)
            if name in no_layout_source:
                self.assertEqual(schema['layout_source'], 'none')
                self.assertEqual(schema['unmapped_own_properties'],
                                 ['Level', 'Wait', 'MaxWaitSeconds'])
            else:
                self.assertEqual(schema['unmapped_own_properties'], ['Speaker', 'Text'])
                expected_source = ('own' if name == 'BCS_ChobiCommand_Dialogue'
                                   else 'chain:BCS_ChobiCommand_Dialogue')
                self.assertEqual(schema['layout_source'], expected_source)
        for name, entry in CONTRACT['commands'].items():
            schema = entry['schema']
            if entry['family'] != 'BP' and name not in EXPECTED_LAYOUT_GAPS:
                self.assertTrue(schema['layout_complete_for_own_properties'], name)
        raw_text = CONTRACT_PATH.read_text(encoding='utf-8')
        self.assertNotIn('"pseudocode_excerpt":', raw_text)
        self.assertNotIn('"excerpt":', raw_text)
        self.assertNotIn('"top_values":', raw_text)
        self.assertIn('"return_contract"', raw_text)

    def test_execution_and_serialization_contract(self):
        ex = CONTRACT['execution_contract']
        self.assertEqual(len(ex['vm_core']), 39)
        for item in ex['vm_core']:
            self.assertTrue(item['id'])
            self.assertRegex(item['va'], HEX_RE)
            self.assertGreater(item['size'], 0)
            self.assertNotIn('evidence', item)
        self.assertEqual(ex['state_enum'], {
            '0': 'idle', '1': 'active', '2': 'waiting/async-suspended',
            '3': 'aborting/stopping', '4': 'stopped'})
        self.assertEqual(ex['vtable_contract']['slot84_vtable_offset'], '0x2a0')
        self.assertIn('Execute returns bool', ex['execution_model'][4])
        ser = CONTRACT['serialization_contract']
        self.assertEqual(ser['execution_order_integrity']['scripts'], 126)
        self.assertEqual(ser['execution_order_integrity']['exports_total'], 6547)
        self.assertEqual(ser['execution_order_integrity']['top_level_nodes'], 3057)
        self.assertTrue(ser['execution_order_integrity']['decoded_order_matches_inventory'])
        self.assertEqual(sum(ser['property_type_system']['observed_serialized_property_type_counts'].values()), 6541)
        self.assertEqual(len(ser['serialization_model']), 4)
        self.assertTrue(all(c['confidence'].startswith('confirmed') for c in ser['serialization_model']))
        self.assertIn('ctor_correction_note', ser)
        self.assertEqual(len(ser['hide_comic_blackout_wait_true_exports']), 4)
        self.assertEqual(len(ser['backward_jump_exports']), 2)
        self.assertEqual(ser['observed_literal_counts'], {
            'int_zero': 8, 'float_zero': 99, 'bool_false': 645,
            'empty_string': 0, 'empty_list': 0,
        })
        self.assertIn('anomaly_counts', ser)
        self.assertEqual(CONTRACT['validation_126_scripts']['counts']['scripts'], 126)
        self.assertEqual(CONTRACT['validation_126_scripts']['counts']['command_exports'], 6054)
        self.assertEqual(CONTRACT['validation_126_scripts']['counts']['condition_exports'], 367)
        self.assertEqual(CONTRACT['validation_126_scripts']['counts']['properties_total'], 6541)
        self.assertEqual(CONTRACT['validation_126_scripts']['validated_script_count'], 126)
        self.assertEqual(CONTRACT['validation_126_scripts']['run_script']['resolved_count'], 152)
        self.assertEqual(CONTRACT['validation_126_scripts']['run_script']['unresolved_count'], 1)

    def test_generated_doc_snapshot(self):
        doc = DOC_PATH.read_text(encoding='utf-8')
        self.assertIn('# EventScript recovered handler contract (p17 helper: agent-48)', doc)
        self.assertIn('## Coverage summary', doc)
        self.assertIn('## Blueprint command resolution', doc)
        self.assertIn('## Constructor defaults and omissions', doc)
        self.assertIn('## Missing RunScript target contract', doc)
        self.assertIn('## Regenerate and verify', doc)
        self.assertIn('| commands_total | 173 |', doc)
        self.assertIn('| conditions_total | 53 |', doc)
        self.assertIn('| commands_with_curated_semantics | 31 |', doc)
        self.assertIn('| commands_with_decoded_kismet_semantics | 4 |', doc)
        self.assertIn('| commands_with_mapped_schema | 169 |', doc)
        self.assertIn('| conditions_with_mapped_schema | 41 |', doc)
        self.assertIn('Unmapped schema command classes (4):', doc)
        self.assertIn('Unmapped schema condition classes (12):', doc)
        self.assertIn('`BCS_ChobiCommand_FadeOut.Color`', doc)
        self.assertIn('`default_comparison_supported=false`', doc)
        self.assertIn('CS_EVENT_060_00', doc)
        for name in EXPECTED_UNKNOWNS:
            self.assertIn('`%s`' % name, doc)
        for name in ('BP_ChobiCommand_AddCoinBattleWin_C', 'BP_ChobiCommand_HideCoinUI_C',
                     'BP_ChobiCommand_HideSelectGlassGuide_C', 'BP_ChobiCommand_ShowSelectGlassGuide_C'):
            self.assertIn(name, doc)
        self.assertNotIn('- [ ]', doc)


if __name__ == '__main__':
    unittest.main()
