#!/usr/bin/env python3
"""Unit tests for p17 helper (agent-2) layout closure: U11, U12, U9, U2.

Run from the repository root:
  python -m unittest tests.gameplay.test_p17_agent2_layout_closure -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLOSURE_PATH = ROOT / 'analysis' / 'gameplay' / 'p17_agent2_layout_closure.json'
UMP_DUMP_PATH = ROOT / 'analysis' / 'gameplay' / 'p17_agent2_usmap_schema.json'
RECOVERED_PATH = ROOT / 'analysis' / 'gameplay' / 'eventscript_vm_recovered.json'
INPUTS_PATH = ROOT / 'analysis' / 'gameplay' / 'eventscript_vm_inputs.json'
TOOL_PATH = ROOT / 'tools' / 'gameplay' / 'p17_agent2_layout_closure.py'

USMAP_SHA256 = 'd43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de'
EXE_SHA256 = '9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082'

with open(CLOSURE_PATH, encoding='utf-8') as f:
    CLOSURE = json.load(f)
with open(UMP_DUMP_PATH, encoding='utf-8') as f:
    UMP = json.load(f)
with open(RECOVERED_PATH, encoding='utf-8') as f:
    RECOVERED = json.load(f)
with open(INPUTS_PATH, encoding='utf-8') as f:
    INPUTS = json.load(f)


class TestSourcesAndUsmap(unittest.TestCase):
    def test_usmap_dump_matches_shipping_exe(self):
        self.assertEqual(UMP['schema'], 'dgps4.p17_agent2_usmap_dump/1')
        self.assertEqual(UMP['usmap']['sha256'], USMAP_SHA256)
        self.assertTrue(UMP['usmap']['matches_expected'])
        self.assertEqual(UMP['exe']['sha256'], EXE_SHA256)
        self.assertEqual(UMP['class_count'], 259)
        self.assertEqual(UMP['enum_count'], 15)
        self.assertEqual(UMP['usmap']['format_version'], 5)
        self.assertTrue(UMP['usmap']['has_versioning'])
        self.assertIn('5.8', UMP['usmap']['engine_version'])

    def test_closure_provenance(self):
        self.assertEqual(CLOSURE['schema'], 'dgps4.p17_agent2_layout_closure/1')
        src = CLOSURE['sources']
        self.assertEqual(src['shipping_exe']['sha256'], EXE_SHA256)
        self.assertEqual(src['usmap']['sha256'], USMAP_SHA256)
        self.assertEqual(src['tools']['capstone'], '5.0.7')
        self.assertIn('pefile', src['tools'])

    def test_usmap_class_property_order_is_declaration_order(self):
        # CUE4Parse PropertyInfo.Index is always 0; own_properties carry ordinal indices.
        own = UMP['classes']['BCS_ChobiCommand_Dialogue']['own_properties']
        self.assertEqual(
            [p['name'] for p in own],
            ['WaitTimeAfterFinishTextAnimation', 'Auto', 'MaxWaitSeconds', 'TextSpeed',
             'Style', 'Voice', 'VoiceComponent'],
        )
        self.assertEqual([p['index'] for p in own], list(range(7)))
        self.assertEqual(
            [p['name'] for p in UMP['classes']['BCS_ChobiCommand_SubLevelBase']['own_properties']],
            ['Level', 'Wait', 'MaxWaitSeconds'],
        )
        self.assertEqual(
            [p['name'] for p in UMP['classes']['CBS_Condition_ArgInt']['own_properties']],
            ['Key', 'Op', 'Value'],
        )


class TestU11DialogueSubLevelOffsets(unittest.TestCase):
    DIALOGUE = [
        'BCS_ChobiCommand_AcceptDialogue',
        'BCS_ChobiCommand_ChoiceDialogue',
        'BCS_ChobiCommand_Dialogue',
        'BCS_ChobiCommand_DialogueNoVoice',
        'BCS_ChobiCommand_VoiceSyncDialogue',
    ]
    SUBLEVEL = ['BCS_ChobiCommand_HideSubLevel', 'BCS_ChobiCommand_ShowSubLevel']

    def test_all_16_missing_offset_pairs_resolved(self):
        u11 = CLOSURE['u11']
        pairs = u11['missing_offset_property_pairs']
        self.assertEqual(len(pairs), 16)
        self.assertEqual(u11['missing_offset_pair_count'], 16)
        self.assertEqual(set(u11['missing_offset_distinct_properties']),
                         {'Speaker', 'Text', 'Level', 'Wait', 'MaxWaitSeconds'})
        by = {(p['class'], p['property']): p for p in pairs}
        self.assertEqual(set(by), {(c, p) for c in self.DIALOGUE for p in ('Speaker', 'Text')} |
                         {(c, p) for c in self.SUBLEVEL for p in ('Level', 'Wait', 'MaxWaitSeconds')})
        for c in self.DIALOGUE:
            self.assertEqual(by[(c, 'Speaker')]['offset'], '0x80')
            self.assertEqual(by[(c, 'Speaker')]['declared_on'], 'CBS_Command_Dialogue')
            self.assertEqual(by[(c, 'Text')]['offset'], '0x88')
            self.assertEqual(by[(c, 'Text')]['declared_on'], 'CBS_Command_Dialogue')
            self.assertTrue(by[(c, 'Speaker')]['evidence'])
            self.assertTrue(by[(c, 'Text')]['evidence'])
        for c in self.SUBLEVEL:
            self.assertEqual(by[(c, 'Level')]['offset'], '0x98')
            self.assertEqual(by[(c, 'Level')]['declared_on'], 'BCS_ChobiCommand_SubLevelBase')
            self.assertEqual(by[(c, 'Wait')]['offset'], '0xa8')
            self.assertEqual(by[(c, 'MaxWaitSeconds')]['offset'], '0xac')
            self.assertEqual(by[(c, 'Wait')]['ctor_default']['value'], True)
            self.assertAlmostEqual(by[(c, 'MaxWaitSeconds')]['ctor_default']['value'], 20.0)
            self.assertEqual(by[(c, 'MaxWaitSeconds')]['ctor_default']['raw'], '0x41a00000')

    def test_evidence_instructions(self):
        u11 = CLOSURE['u11']
        dlg = u11['classes']['CBS_Command_Dialogue']['own_properties']
        by = {p['name']: p for p in dlg}
        # Speaker: qword zero store at [rbx+0x80] in CBS_Command_Dialogue ctor 0x14448e1e0
        ev = by['Speaker']['evidence'][0]
        self.assertEqual(ev['kind'], 'ctor_store')
        self.assertEqual(ev['offset'], '0x80')
        self.assertEqual(ev['text'], 'mov qword ptr [rbx + 0x80], rax')
        self.assertTrue(ev['bytes'])
        # Text: FText constructor member init at [rbx+0x88]
        ev = by['Text']['evidence'][0]
        self.assertEqual(ev['kind'], 'ctor_member_init_call')
        self.assertEqual(ev['offset'], '0x88')
        self.assertEqual(ev['target'], '0x1411e5940')

        sub = {p['name']: p for p in u11['classes']['BCS_ChobiCommand_SubLevelBase']['own_properties']}
        ev = sub['Level']['evidence'][0]
        self.assertEqual(ev['kind'], 'ctor_member_init_call')
        self.assertEqual(ev['offset'], '0x98')
        self.assertEqual(ev['target'], '0x14115eda0')
        ev = sub['Wait']['evidence'][0]
        self.assertEqual(ev['text'], 'mov byte ptr [rbx + 0xa8], 1')
        self.assertEqual(sub['Wait']['ctor_default']['value'], True)
        ev = sub['MaxWaitSeconds']['evidence'][0]
        self.assertEqual(ev['offset'], '0xac')
        self.assertEqual(sub['MaxWaitSeconds']['ctor_default']['value'], 20.0)

    def test_class_sizes_and_chains(self):
        classes = CLOSURE['u11']['classes']
        self.assertEqual(len(classes), 9)
        self.assertEqual(classes['CBS_Command_Dialogue']['class_size'], 0x98)
        self.assertEqual(classes['BCS_ChobiCommand_SubLevelBase']['class_size'], 0xc8)
        for c in self.DIALOGUE:
            self.assertEqual(classes[c]['class_size'], 336)
            props = {p['name']: p for p in classes[c]['properties']}
            self.assertEqual(props['Speaker']['offset'], '0x80')
            self.assertEqual(props['Text']['offset'], '0x88')
            self.assertEqual(props['WaitTimeAfterFinishTextAnimation']['offset'], '0x98')
            self.assertEqual(props['Auto']['offset'], '0x9c')
            self.assertEqual(props['Style']['offset'], '0xa8')
            self.assertEqual(props['Voice']['offset'], '0xb0')
            self.assertEqual(props['VoiceComponent']['offset'], '0xd0')
        for c in self.SUBLEVEL:
            self.assertEqual(classes[c]['class_size'], 200)
            props = {p['name']: p for p in classes[c]['properties']}
            self.assertEqual(props['Level']['offset'], '0x98')
            self.assertEqual(props['Wait']['offset'], '0xa8')
            self.assertEqual(props['MaxWaitSeconds']['offset'], '0xac')

    def test_native_flags_and_voicecomponent_correction(self):
        classes = CLOSURE['u11']['classes']
        extra = classes['BCS_ChobiCommand_DialogueNoVoice']['ctor_extra_stores']
        self.assertEqual([(s['offset'], s['value'], s['text']) for s in extra],
                         [('0xc0', 1, 'mov byte ptr [rbx + 0xc0], 1')])
        extra = classes['BCS_ChobiCommand_VoiceSyncDialogue']['ctor_extra_stores']
        self.assertEqual([(s['offset'], s['value'], s['text']) for s in extra],
                         [('0xc1', 1, 'mov byte ptr [rbx + 0xc1], 1')])
        dlg = {p['name']: p for p in classes['BCS_ChobiCommand_Dialogue']['own_properties']}
        vc = dlg['VoiceComponent']
        self.assertEqual(vc['offset'], '0xd0')
        self.assertEqual(vc['reflection_descriptor']['name'], 'VoiceComponent')
        self.assertEqual(vc['reflection_descriptor']['decoded_offset'], '0xd0')
        corrections = CLOSURE['u11']['p09_schema_corrections']
        self.assertEqual(len(corrections), 5)
        for c in corrections:
            self.assertEqual(c['property'], 'VoiceComponent')
            self.assertEqual(c['p09_offset'], '0xc0')
            self.assertEqual(c['confirmed_offset'], '0xd0')


class TestU12ConditionOffsetTable(unittest.TestCase):
    EXPECTED = {
        'CBS_Condition_ArgBool': [('Key', '0x38', 'NameProperty', None)],
        'CBS_Condition_ArgInt': [('Key', '0x38', 'NameProperty', None),
                                 ('Op', '0x40', 'EnumProperty', 0),
                                 ('Value', '0x44', 'IntProperty', 0)],
        'CBS_Condition_ArgTag': [('Key', '0x38', 'NameProperty', None),
                                 ('Tag', '0x40', 'StructProperty', None)],
        'CBS_Condition_Bool': [('Value', '0x38', 'BoolProperty', False)],
        'CBS_Condition_Random': [('Probability', '0x38', 'FloatProperty', 0.5)],
        'CBS_Condition_ResultIndex': [('Op', '0x38', 'EnumProperty', 0),
                                      ('Value', '0x3c', 'IntProperty', 1)],
        'CBS_Condition_ResultTag': [('Tag', '0x38', 'StructProperty', None)],
        'BCS_ChobiCondition_ChallengeBGMLevel': [('Op', '0x38', 'EnumProperty', 0),
                                                  ('Value', '0x3c', 'IntProperty', 1)],
        'BCS_ChobiCondition_CurrentPhase': [('Op', '0x38', 'EnumProperty', 0),
                                            ('Value', '0x3c', 'IntProperty', 1)],
        'BCS_ChobiCondition_CurrentRound': [('Op', '0x38', 'EnumProperty', 0),
                                            ('Value', '0x3c', 'IntProperty', 1)],
        'BCS_ChobiCondition_CurrentTurn': [('Op', '0x38', 'EnumProperty', 0),
                                           ('Value', '0x3c', 'IntProperty', 1)],
        'BCS_ChobiCondition_EndingAchieved': [('EndingID', '0x38', 'IntProperty', 0)],
        'BCS_ChobiCondition_EndingReachedThisRun': [('EndingID', '0x38', 'IntProperty', 0)],
        'BCS_ChobiCondition_EverAcquiredKey': [('KeyItemID', '0x38', 'NameProperty', None)],
        'BCS_ChobiCondition_FamAlcoholPercent': [('Op', '0x38', 'EnumProperty', 5),
                                                  ('Value', '0x3c', 'IntProperty', 50)],
        'BCS_ChobiCondition_FamAlcoholState': [('Op', '0x38', 'EnumProperty', 0),
                                               ('Value', '0x39', 'EnumProperty', 0)],
        'BCS_ChobiCondition_FamTableLevel': [('Op', '0x38', 'EnumProperty', 0),
                                             ('Value', '0x3c', 'IntProperty', 1)],
        'BCS_ChobiCondition_FamTrickCutIn': [('Op', '0x38', 'EnumProperty', 0),
                                             ('Value', '0x39', 'EnumProperty', 0)],
        'BCS_ChobiCondition_GameLevel': [('Op', '0x38', 'EnumProperty', 0),
                                         ('Value', '0x3c', 'IntProperty', 1)],
        'BCS_ChobiCondition_HasKey': [('KeyItemID', '0x38', 'NameProperty', None)],
        'BCS_ChobiCondition_Language': [('Value', '0x38', 'StrProperty', None)],
        'BCS_ChobiCondition_RemainLife': [('Op', '0x38', 'EnumProperty', 0),
                                          ('Value', '0x3c', 'IntProperty', 1)],
        'BCS_ChobiCondition_TipAcquired': [('ID', '0x38', 'NameProperty', None)],
    }

    def test_all_53_conditions_present(self):
        u12 = CLOSURE['u12']
        self.assertEqual(u12['condition_count'], 53)
        self.assertEqual(set(u12['conditions']), set(RECOVERED['conditions']))
        self.assertEqual(u12['own_property_class_count'], 23)
        self.assertEqual(u12['base_only_class_count'], 30)
        self.assertEqual(u12['base_properties'][0]['name'], 'bNegate')
        self.assertEqual(u12['base_properties'][0]['offset'], '0x28')
        self.assertEqual(u12['base_properties'][1]['name'], 'ActiveInstance')
        self.assertEqual(u12['base_properties'][1]['offset'], '0x2c')

    def test_base_only_conditions(self):
        table = CLOSURE['u12']['conditions']
        own = {n for n, c in table.items() if c['own_properties']}
        self.assertEqual(own, set(self.EXPECTED))
        for n, c in table.items():
            self.assertEqual(c['class_size'], int(RECOVERED['conditions'][n]['handler']['class_size']))
            self.assertEqual(c['ctor_va'], RECOVERED['conditions'][n]['handler']['ctor_va'])
            props = {p['name']: p for p in c['properties']}
            self.assertEqual(props['bNegate']['offset'], '0x28')
            self.assertEqual(props['ActiveInstance']['offset'], '0x2c')
            if n not in own:
                self.assertEqual(c['class_size'], 56)
                self.assertEqual(c['mapping_chain'][-3:], ['BCS_ChobiCondition', 'CBS_Condition', 'Object'])
                self.assertEqual(len(c['properties']), 2)

    def test_every_own_property_offset_and_default(self):
        table = CLOSURE['u12']['conditions']
        for n, exp in self.EXPECTED.items():
            c = table[n]
            self.assertEqual(len(c['own_properties']), len(exp), n)
            for got, (name, off, kind, default) in zip(c['own_properties'], exp):
                self.assertEqual(got['name'], name, n)
                self.assertEqual(got['offset'], off, n)
                self.assertEqual(got['type']['kind'], kind, n)
                self.assertEqual(got['declared_on'], n)
                ev = got['evidence']
                self.assertTrue(ev, (n, name))
                for e in ev:
                    if e['kind'] == 'ctor_store':
                        self.assertTrue(e['bytes'])
                        self.assertTrue(e['text'])
                        self.assertTrue(e['va'].startswith('0x'))
                    else:
                        self.assertEqual(e['kind'], 'ctor_member_init_call')
                if default is None:
                    self.assertNotIn('ctor_default', got, (n, name))
                else:
                    self.assertIn('ctor_default', got, (n, name))
                    if isinstance(default, float):
                        self.assertAlmostEqual(got['ctor_default']['value'], default, places=6, msg=(n, name))
                    else:
                        self.assertEqual(got['ctor_default']['value'], default, (n, name))

    def test_special_condition_layouts(self):
        table = CLOSURE['u12']['conditions']
        argbool = table['CBS_Condition_ArgBool']
        self.assertEqual(argbool['class_size'], 64)
        self.assertEqual([p['name'] for p in argbool['own_properties']], ['Key'])
        lang = table['BCS_ChobiCondition_Language']
        self.assertEqual(lang['class_size'], 72)
        self.assertEqual(lang['own_properties'][0]['type']['kind'], 'StrProperty')
        self.assertEqual(lang['own_properties'][0]['offset'], '0x38')
        self.assertEqual(len(lang['own_properties'][0]['evidence']), 2)
        random = table['CBS_Condition_Random']['own_properties'][0]
        self.assertEqual(random['ctor_default']['raw'], '0x3f000000')
        self.assertAlmostEqual(random['ctor_default']['value'], 0.5)
        # byte enum pairs packed at 0x38/0x39
        for n in ('BCS_ChobiCondition_FamAlcoholState', 'BCS_ChobiCondition_FamTrickCutIn'):
            vals = table[n]['own_properties']
            self.assertEqual([(p['name'], p['offset']) for p in vals],
                             [('Op', '0x38'), ('Value', '0x39')])
            self.assertEqual(vals[1]['type']['kind'], 'EnumProperty')

    def test_handler_read_cross_check(self):
        table = CLOSURE['u12']['conditions']
        for n, c in table.items():
            for p in c['own_properties']:
                off = p['offset']
                if off in c['handler_offsets_observed']:
                    self.assertIn(off, c['handler_reads_own_property_offsets'], n)
        # spot checks from p09 handler summaries
        self.assertIn('0x3c', table['BCS_ChobiCondition_ChallengeBGMLevel']['handler_reads_own_property_offsets'])
        self.assertIn('0x38', table['CBS_Condition_Bool']['handler_reads_own_property_offsets'])
        self.assertIn('0x40', table['CBS_Condition_ArgTag']['handler_reads_own_property_offsets'])
        self.assertIn('0x38', table['CBS_Condition_ResultTag']['handler_reads_own_property_offsets'])


class TestU9CbsConditionSchema(unittest.TestCase):
    def test_four_schema_entries(self):
        u9 = CLOSURE['u9']
        self.assertEqual(u9['class_count'], 4)
        self.assertEqual(set(u9['classes']), {
            'CBS_Condition_ArgTag', 'CBS_Condition_Bool',
            'CBS_Condition_Random', 'CBS_Condition_ResultTag',
        })
        for name, c in u9['classes'].items():
            self.assertEqual(c['decoded_exports'], 0)
            self.assertTrue(c['schema']['mapped'])
            self.assertEqual(c['schema']['mapping_chain'], [name, 'CBS_Condition', 'Object'])
            self.assertEqual(c['own_properties'][0]['declared_on'], name)
            self.assertEqual(c['evaluate_va'], RECOVERED['conditions'][name]['handler']['evaluate_va'])
            self.assertEqual(c['evaluate_size'], RECOVERED['conditions'][name]['handler']['evaluate_size'])

    def test_u9_property_types_offsets_defaults(self):
        classes = CLOSURE['u9']['classes']
        expect = {
            'CBS_Condition_ArgTag': [('Key', '0x38', 'NameProperty'),
                                     ('Tag', '0x40', 'StructProperty')],
            'CBS_Condition_Bool': [('Value', '0x38', 'BoolProperty')],
            'CBS_Condition_Random': [('Probability', '0x38', 'FloatProperty')],
            'CBS_Condition_ResultTag': [('Tag', '0x38', 'StructProperty')],
        }
        for name, props in expect.items():
            c = classes[name]
            got = [(p['name'], p['offset'], p['type']['kind']) for p in c['own_properties']]
            self.assertEqual(got, props, name)
            for p in c['schema']['own_properties']:
                if p['type']['kind'] == 'StructProperty':
                    self.assertEqual(p['type']['struct'], 'GameplayTag')
            self.assertEqual(c['class_size'], 64 if name != 'CBS_Condition_ArgTag' else 72)
            for p in c['own_properties']:
                if p['name'] in ('Key', 'Tag'):
                    self.assertTrue(p['evidence'][0]['text'].startswith('mov qword ptr'))


class TestU2MissingClasses(unittest.TestCase):
    def test_45_classes_covered(self):
        u2 = CLOSURE['u2']
        cross = INPUTS['cross_reference']['schema']
        self.assertEqual(u2['missing_class_count'], 45)
        self.assertEqual(u2['command_count'], 33)
        self.assertEqual(u2['condition_count'], 12)
        self.assertEqual(set(u2['commands']), set(cross['commands_missing_from_schema']))
        self.assertEqual(set(u2['conditions']), set(cross['conditions_missing_from_schema']))
        self.assertEqual(len(cross['commands_missing_from_schema']), 33)
        self.assertEqual(len(cross['conditions_missing_from_schema']), 12)

    def test_schema_matches_usmap(self):
        u2 = CLOSURE['u2']
        for section in ('commands', 'conditions'):
            for name, entry in u2[section].items():
                cls = UMP['classes'][name]
                self.assertEqual(entry['mapping_chain'], cls['mapping_chain'], name)
                exp_own = [{'index': p['index'], 'name': p['name'], 'type': p['type']}
                           for p in cls['own_properties']]
                exp_all = [{'index': p['index'], 'name': p['name'], 'type': p['type'],
                            'inherited': p['inherited']} for p in cls['properties']]
                self.assertEqual(entry['own_properties'], exp_own, name)
                self.assertEqual(entry['properties'], exp_all, name)
                self.assertEqual(entry['total_property_count'], cls['total_property_count'], name)
                self.assertTrue(entry['mapped'])
                if section == 'conditions':
                    self.assertEqual(entry['layout_status'], 'schema_plus_ctor_offsets_confirmed')
                    self.assertEqual(entry['class_size'], int(RECOVERED['conditions'][name]['handler']['class_size']))
                    self.assertEqual(len(entry['layout']['own_properties']),
                                     len(UMP['classes'][name]['own_properties']))
                else:
                    self.assertIn(entry['layout_status'],
                                  ('schema_names_types_order_from_usmap_only',
                                   'schema_plus_u11_resolved_offsets'))

    def test_unexpected_own_props_recovered(self):
        # Spot check classes that had 0 own properties in the old schema are now populated.
        u2 = CLOSURE['u2']
        flash = {p['name']: p['type'] for p in u2['commands']['BCS_ChobiCommand_Flash']['own_properties']}
        self.assertEqual(list(flash), ['Color', 'Duration', 'Layer', 'Wait'])
        self.assertEqual(flash['Color']['struct'], 'Color')
        self.assertEqual(flash['Layer']['enum'], 'EBCS_ChobiFlashLayer')
        self.assertEqual(
            [p['name'] for p in u2['commands']['BCS_ChobiCommand_SetActorLocation']['own_properties']],
            ['Name', 'Location', 'Restore'],
        )
        self.assertEqual(
            [p['name'] for p in u2['commands']['CBS_Command_Dialogue']['own_properties']],
            ['Speaker', 'Text'],
        )
        self.assertEqual(
            [p['name'] for p in u2['commands']['BCS_ChobiCommand_SubLevelBase']['own_properties']],
            ['Level', 'Wait', 'MaxWaitSeconds'],
        )


class TestCheckMode(unittest.TestCase):
    def test_cli_check_passes(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL_PATH), '--check'],
            cwd=str(ROOT), capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('[p17-agent2-check] OK', proc.stdout)
        self.assertIn('conditions=53 own_prop_classes=23 base_only=30', proc.stdout)
        self.assertIn('u11_pairs=16 u11_classes=9 u9_classes=4 u2_commands=33 u2_conditions=12', proc.stdout)


if __name__ == '__main__':
    unittest.main()
