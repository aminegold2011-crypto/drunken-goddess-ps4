#!/usr/bin/env python3
"""Unit tests for tam05 overlay metadata, scene prune logic and apply/idempotency."""
from __future__ import annotations

import collections
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import apply_tam05 as apply_mod
import build_overlay as build_mod
import tam05_lib as L
import verify_overlay as verify_mod

MANIFEST_PATH = HERE / 'tam05_manifest.json'
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
OVERLAY = HERE / 'overlay'


class TestOverlayArtifacts(unittest.TestCase):
    def test_manifest_counts(self):
        s = MANIFEST['summary']
        self.assertEqual(s['stubs_before'], 59)
        self.assertEqual(s['shader_files_after'], 56)
        self.assertEqual(s['shadergraph_files_after'], 3)
        self.assertEqual(s['shader_assets_after'], 59)
        self.assertEqual(s['categories'], {
            'urp_shader': 40, 'spine_shader': 6, 'tmp_classic_shader': 8,
            'tmp_shadergraph': 3, 'ui_reconstructed': 2})
        self.assertEqual(s['overlay_files'], 91)
        self.assertEqual(s['removed_files'], 6)
        self.assertEqual(s['patched_materials'], 7)
        self.assertEqual(len(MANIFEST['files']), 91)
        self.assertEqual(len(MANIFEST['removed_files']), 6)
        self.assertEqual(len(MANIFEST['material_patches']), 7)
        modes = collections.Counter(f['apply_mode'] for f in MANIFEST['files'])
        self.assertEqual(modes['guid_preserving_meta'], 3)
        self.assertEqual(modes['semantic_material_patch'], 7)
        self.assertEqual(modes['file'], 81)
        self.assertIn('expected_after_normalized_sha256', MANIFEST['scene_patch'])

    def test_overlay_files_match_manifest_hashes_and_counts(self):
        cats = collections.Counter()
        targets = set()
        for rec in MANIFEST['files']:
            p = OVERLAY / rec['target']
            self.assertTrue(p.is_file(), rec['target'])
            b = p.read_bytes()
            self.assertEqual(L.sha256_bytes(b), rec['sha256'], rec['target'])
            self.assertEqual(len(b), rec['bytes'], rec['target'])
            self.assertNotIn(b'\r\n', b, f"CRLF left in overlay file {rec['target']}")
            self.assertNotIn(rec['target'], targets)
            targets.add(rec['target'])
            cats[rec['category']] += 1
        self.assertEqual(cats['urp_shader'], 40)
        self.assertEqual(cats['spine_shader'], 6)
        self.assertEqual(cats['tmp_classic_shader'], 8)
        self.assertEqual(cats['tmp_shadergraph'], 3)
        self.assertEqual(cats['shadergraph_meta'], 3)
        self.assertEqual(cats['ui_reconstructed'], 2)
        self.assertEqual(cats['patched_material'], 7)
        self.assertEqual(len(targets), 91)

    def test_no_dummy_markers_in_overlay_shaders(self):
        for rec in MANIFEST['files']:
            if rec['category'].endswith('_shader') or rec['category'] in ('tmp_classic_shader', 'tmp_shadergraph'):
                b = (OVERLAY / rec['target']).read_bytes()
                self.assertNotIn(b'//DummyShaderTextExporter', b, rec['target'])

    def test_stub_guid_set_preserved(self):
        stubs = MANIFEST['stubs']
        self.assertEqual(len(stubs), 59)
        self.assertEqual(len({s['guid'] for s in stubs}), 59)
        self.assertEqual(len({s['shader_name'] for s in stubs}), 59)
        # every stub has either a .shader overlay target or a .shadergraph replacement
        targets = {f['target'] for f in MANIFEST['files']}
        for s in stubs:
            direct = 'Assets/Shader/' + s['file']
            graph = 'Assets/Shader/' + s['file'][:-len('.shader')] + '.shadergraph.meta'
            self.assertTrue(direct in targets or graph in targets, s['file'])
        # shadergraph meta preserves the corresponding stub guid
        stub_by_stem = {s['file'][:-len('.shader')]: s for s in stubs}
        for rec in MANIFEST['files']:
            if rec['category'] == 'shadergraph_meta':
                stem = Path(rec['target']).name[:-len('.shadergraph.meta')]
                meta = (OVERLAY / rec['target']).read_text(encoding='utf-8')
                self.assertEqual(L.parse_meta_guid(meta), stub_by_stem[stem]['guid'])
                self.assertIn('ScriptedImporter:', meta)

    def test_material_patch_preimages_and_agent41_match(self):
        mp = MANIFEST['material_patches']
        self.assertEqual(len(mp), 7)
        for m in mp:
            b = (OVERLAY / m['target']).read_bytes()
            self.assertEqual(L.sha256_bytes(b), m['after_sha256'])
            self.assertEqual(len(b), m['after_bytes'])
        metalic = next(m for m in mp if 'Metalic Green' in m['target'])
        self.assertEqual(metalic['after_sha256'],
                         '37b70fce02c8f3f27ff05b5426ef0a20a74ba6ee7731aea75743462ba36e7e55')
        self.assertTrue(MANIFEST['helper_agent41_material_check']['matches_our_transform'])

    def test_patch_material_mat_errors_on_unexpected_text(self):
        with self.assertRaises(SystemExit):
            build_mod.patch_material_mat('  m_Shader: {fileID: 4800000, guid: 305e453143d270a4b92b5d6d4ce611bc, type: 3}',
                                         'Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat')
        out = build_mod.patch_material_mat(
            '  m_Shader: {fileID: 4800000, guid: 305e453143d270a4b92b5d6d4ce611bc, type: 3}\n',
            'x.mat')
        self.assertIn('-6465566751694194690', out[0])
        self.assertEqual(out[1], 'MATERIAL_SHADERGRAPH_MAIN_FILEID')


def make_doc(class_id, doc_id, body):
    return f'--- !u!{class_id} &{doc_id}\n{body}'


class TestScenePrune(unittest.TestCase):
    def _scene(self, with_fields=False):
        go1 = make_doc(1, '71', (
            'GameObject:\n'
            '  m_ObjectHideFlags: 0\n'
            '  m_Component:\n'
            '  - component: {fileID: 1108}\n'
            '  - component: {fileID: 1109}\n'
            '  m_Name: ActionOrder\n'))
        comp = make_doc(114, '1108', (
            'MonoBehaviour:\n'
            '  m_ObjectHideFlags: 0\n'
            '  m_CorrespondingSourceObject: {fileID: 0}\n'
            '  m_PrefabInstance: {fileID: 0}\n'
            '  m_PrefabAsset: {fileID: 0}\n'
            '  m_GameObject: {fileID: 71}\n'
            '  m_Enabled: 1\n'
            '  m_EditorHideFlags: 0\n'
            '  m_Script: {fileID: 11500000, guid: dbbf95a7d8276e45c738f588a71798c2, type: 3}\n'
            '  m_Name:\n'
            '  m_EditorClassIdentifier:\n'
            + ('  debugValue: 3\n' if with_fields else '')))
        other = make_doc(114, '1109', (
            'MonoBehaviour:\n'
            '  m_ObjectHideFlags: 0\n'
            '  m_Script: {fileID: 11500000, guid: 00000000000000000000000000000001, type: 3}\n'))
        return go1 + comp + other

    def test_safe_prune(self):
        text = self._scene()
        guids = {'00000000000000000000000000000001': ['Assets/x.cs.meta']}
        a = L.analyze_unresolved_scene_components(text, guids)
        self.assertEqual(len(a), 1)
        self.assertTrue(a[0]['removal_safe'])
        res = L.prune_unresolved_scene_components(text, guids)
        self.assertFalse(res['unchanged'])
        self.assertEqual(len(res['removed']), 1)
        self.assertNotIn('&1108', res['new_text'])
        self.assertNotIn('component: {fileID: 1108}', res['new_text'])
        self.assertIn('component: {fileID: 1109}', res['new_text'])
        # second prune is a no-op
        res2 = L.prune_unresolved_scene_components(res['new_text'], guids)
        self.assertTrue(res2['unchanged'])
        self.assertEqual(res2['new_text'], res['new_text'])

    def test_resolved_script_is_kept(self):
        text = self._scene()
        guids = {'dbbf95a7d8276e45c738f588a71798c2': ['Assets/Recovered.cs.meta'],
                 '00000000000000000000000000000001': ['Assets/x.cs.meta']}
        a = L.analyze_unresolved_scene_components(text, guids)
        self.assertEqual(a, [])
        res = L.prune_unresolved_scene_components(text, guids)
        self.assertTrue(res['unchanged'])
        self.assertEqual(res['new_text'], text)

    def test_component_with_serialized_field_conflicts(self):
        text = self._scene(with_fields=True)
        guids = {'00000000000000000000000000000001': ['Assets/x.cs.meta']}
        a = L.analyze_unresolved_scene_components(text, guids)
        self.assertEqual(len(a), 1)
        self.assertFalse(a[0]['removal_safe'])
        self.assertIn('debugValue', a[0]['serialized_fields'])
        res = L.prune_unresolved_scene_components(text, guids)
        self.assertTrue(res['unchanged'])
        self.assertEqual(len(res['conflicts']), 1)

    def test_extra_reference_makes_unsafe(self):
        text = self._scene() + make_doc(114, '2000', (
            'MonoBehaviour:\n'
            '  m_Script: {fileID: 11500000, guid: 00000000000000000000000000000002, type: 3}\n'
            '  m_Ref: {fileID: 1108}\n'))
        guids = {'00000000000000000000000000000001': ['Assets/x.cs.meta']}
        a = {x['doc_fileID']: x for x in L.analyze_unresolved_scene_components(text, guids)}
        self.assertFalse(a['1108']['removal_safe'])
        self.assertEqual(a['1108']['other_ref_count'], 1)


class TestApplyWithMiniFixture(unittest.TestCase):
    """End-to-end apply/verify against a synthetic minimal project."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='tam05_test_'))
        self.manifest = {
            'schema': 1, 'stubs': [],
            'files': [],
            'removed_files': [],
            'material_patches': [],
            'scene_patch': {
                'target': 'Assets/Scenes/Test.unity',
                'baseline_sha256': '',
                'expected_after_sha256': '',
            },
        }
        self.project = self.tmp / 'proj'
        self.overlay = self.tmp / 'overlay'
        (self.project / 'Assets/Scenes').mkdir(parents=True)
        (self.project / 'Assets/Shaders').mkdir(parents=True)
        (self.project / 'Assets/Scripts').mkdir(parents=True)
        (self.overlay / 'Assets/Shaders').mkdir(parents=True)
        (self.project / 'Assets/Scripts/Keep.cs.meta').write_text(
            'fileFormatVersion: 2\nguid: 00000000000000000000000000000001\n', encoding='utf-8')
        scene = make_doc(1, '10', 'GameObject:\n  m_Component:\n  - component: {fileID: 20}\n  m_Name: G\n') + \
            make_doc(114, '20', 'MonoBehaviour:\n  m_ObjectHideFlags: 0\n  m_GameObject: {fileID: 10}\n'
                                 '  m_Script: {fileID: 11500000, guid: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa, type: 3}\n')
        self.scene_rel = 'Assets/Scenes/Test.unity'
        (self.project / self.scene_rel).write_bytes(scene.encode('utf-8'))
        self.scene_baseline = L.sha256_bytes(scene.encode('utf-8'))
        self.project_guids = L.scan_project_guids(self.project)
        prune = L.prune_unresolved_scene_components(scene, self.project_guids)
        self.manifest['scene_patch'] = {
            'target': self.scene_rel,
            'baseline_sha256': self.scene_baseline,
            'expected_after_sha256': L.sha256_bytes(prune['new_text'].encode()),
        }
        # one replacement shader (stub -> overlay) and one removed file
        stub_b = b'Shader "X" { //DummyShaderTextExporter\n}\n'
        over_b = b'Shader "X" { real }\n'
        (self.project / 'Assets/Shaders/X.shader').write_bytes(stub_b)
        (self.overlay / 'Assets/Shaders/X.shader').write_bytes(over_b)
        self.manifest['files'].append({
            'target': 'Assets/Shaders/X.shader', 'sha256': L.sha256_bytes(over_b),
            'bytes': len(over_b), 'preimage_sha256': L.sha256_bytes(stub_b),
        })
        rem_b = b'old\n'
        (self.project / 'Assets/Shaders/Old.shader').write_bytes(rem_b)
        self.manifest['removed_files'].append({
            'target': 'Assets/Shaders/Old.shader', 'sha256': L.sha256_bytes(rem_b),
        })

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_apply_idempotent_and_conflict_safe(self):
        plan = apply_mod.build_plan(self.project, self.manifest, self.overlay)
        self.assertEqual(plan['conflicts'], [])
        kinds = collections.Counter(a['kind'] for a in plan['actions'])
        self.assertEqual(kinds['replace'], 1)
        self.assertEqual(kinds['remove'], 1)
        self.assertEqual(plan['scene_action']['kind'], 'scene_prune')
        done = apply_mod.execute_plan(self.project, self.manifest, self.overlay, plan)
        self.assertEqual(done, {'removed': 1, 'written': 1, 'created': 0,
                                'semantic_materials': 0, 'scene_written': True})
        self.assertFalse((self.project / 'Assets/Shaders/Old.shader').exists())
        self.assertEqual((self.project / 'Assets/Shaders/X.shader').read_bytes(), b'Shader "X" { real }\n')
        self.assertEqual(L.sha256_file(self.project / self.scene_rel),
                         self.manifest['scene_patch']['expected_after_sha256'])
        # second plan is a no-op
        plan2 = apply_mod.build_plan(self.project, self.manifest, self.overlay)
        self.assertEqual(plan2['conflicts'], [])
        self.assertEqual(plan2['scene_action']['kind'], 'scene_unchanged')
        self.assertEqual({a['kind'] for a in plan2['actions']}, {'unchanged', 'already_removed'})

    def test_unexpected_preimage_conflict_blocks_all_writes(self):
        (self.project / 'Assets/Shaders/X.shader').write_bytes(b'changed by someone else\n')
        plan = apply_mod.build_plan(self.project, self.manifest, self.overlay)
        self.assertEqual(len(plan['conflicts']), 1)
        self.assertEqual(plan['conflicts'][0]['kind'], 'conflict_write')


class TestPortableGuidRandomized(unittest.TestCase):
    """Re-export with randomised GUIDs: graph meta inherits project GUID,
    material patch is semantic and preserves unrelated GUIDs, stub is removed."""

    BASE_GUID = '1' * 32
    NEW_GUID = '2' * 32
    TEX_GUID = '3' * 32

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='tam05_portable_'))
        self.project = self.tmp / 'proj'
        self.overlay = self.tmp / 'overlay'
        proj, over = self.project, self.overlay
        for d in ('Assets/Shader', 'Assets/Material', 'Assets/Scenes'):
            (proj / d).mkdir(parents=True)
        (over / 'Assets/Shader').mkdir(parents=True)
        (over / 'Assets/Material').mkdir(parents=True)

        self.stub_bytes = b'Shader "TextMeshPro/SRP/TMP_SDF-URP Lit" {\n}\n'
        stub_meta = f'fileFormatVersion: 2\nguid: {self.NEW_GUID}\nShaderImporter:\n  userData:\n'.encode()
        (proj / 'Assets/Shader/X.shader').write_bytes(self.stub_bytes)
        (proj / 'Assets/Shader/X.shader.meta').write_bytes(stub_meta)
        self.stub_meta = stub_meta

        self.graph_bytes = b'{"m_Type":"UnityEditor.ShaderGraph.GraphData"}\n'
        graph_meta = (f'fileFormatVersion: 2\nguid: {self.BASE_GUID}\nScriptedImporter:\n'
                      f'  script: {{fileID: 11500000, guid: 625f186215c104763be7675aa2d941aa, type: 3}}\n').encode()
        (over / 'Assets/Shader/X.shadergraph').write_bytes(self.graph_bytes)
        (over / 'Assets/Shader/X.shadergraph.meta').write_bytes(graph_meta)

        self.mat_before = (f'  m_Shader: {{fileID: 4800000, guid: {self.BASE_GUID}, type: 3}}\n'
                           f'  m_Tex: {{guid: {self.TEX_GUID}}}\n').encode()
        mat_base_after = (f'  m_Shader: {{fileID: -6465566751694194690, guid: {self.BASE_GUID}, type: 3}}\n'
                          f'  m_Tex: {{guid: {self.TEX_GUID}}}\n').encode()
        (over / 'Assets/Material/M.mat').write_bytes(mat_base_after)
        self.mat_target = 'Assets/Material/M.mat'
        # randomised target: shader GUID is the rerandomised stub GUID
        proj_mat = (f'  m_Shader: {{fileID: 4800000, guid: {self.NEW_GUID}, type: 3}}\n'
                    f'  m_Tex: {{guid: {self.TEX_GUID}}}\n').encode()
        (proj / self.mat_target).write_bytes(proj_mat)

        self.scene_rel = 'Assets/Scenes/Test.unity'
        scene = '--- !u!1 &1\nGameObject:\n  m_Name: G\n'
        (proj / self.scene_rel).write_bytes(scene.encode())
        self.manifest = {
            'schema': 1, 'stubs': [],
            'files': [
                {'target': 'Assets/Shader/X.shadergraph', 'overlay': 'overlay/Assets/Shader/X.shadergraph',
                 'category': 'tmp_shadergraph', 'issue': 'X', 'apply_mode': 'file',
                 'sha256': L.sha256_bytes(self.graph_bytes), 'bytes': len(self.graph_bytes),
                 'preimage_sha256': None, 'provenance': {}},
                {'target': 'Assets/Shader/X.shadergraph.meta', 'overlay': 'overlay/Assets/Shader/X.shadergraph.meta',
                 'category': 'shadergraph_meta', 'issue': 'X', 'apply_mode': 'guid_preserving_meta',
                 'sha256': L.sha256_bytes(graph_meta), 'bytes': len(graph_meta),
                 'preimage_sha256': None, 'provenance': {'preserved_project_guid': self.BASE_GUID}},
                {'target': self.mat_target, 'overlay': 'overlay/' + self.mat_target,
                 'category': 'patched_material', 'issue': 'MATERIAL_SHADERGRAPH_MAIN_FILEID',
                 'apply_mode': 'semantic_material_patch',
                 'sha256': L.sha256_bytes(mat_base_after), 'bytes': len(mat_base_after),
                 'preimage_sha256': L.sha256_bytes(self.mat_before),
                 'provenance': {'details': {'graph_guid': self.BASE_GUID}}},
            ],
            'removed_files': [
                {'target': 'Assets/Shader/X.shader', 'sha256': L.sha256_bytes(self.stub_bytes),
                 'replaced_by': 'Assets/Shader/X.shadergraph'},
                # base-export meta hash differs from the randomised-GUID project
                # meta; portable removal accepts it via the graph-meta GUID match.
                {'target': 'Assets/Shader/X.shader.meta',
                 'sha256': L.sha256_bytes(
                     f'fileFormatVersion: 2\nguid: {self.BASE_GUID}\nShaderImporter:\n'.encode()),
                 'replaced_by': 'Assets/Shader/X.shadergraph'},
            ],
            'material_patches': [],
            'scene_patch': {
                'target': self.scene_rel,
                'baseline_sha256': L.sha256_bytes(scene.encode()),
                'expected_after_sha256': '0' * 64,
                'expected_after_normalized_sha256': L.normalized_scene_sha256(scene),
            },
        }

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_portable_apply_preserves_project_guid_and_is_idempotent(self):
        plan = apply_mod.build_plan(self.project, self.manifest, self.overlay)
        self.assertEqual(plan['conflicts'], [])
        actions = {a['target']: a['kind'] for a in plan['actions']}
        self.assertEqual(actions['Assets/Shader/X.shader'], 'remove')
        self.assertEqual(actions['Assets/Shader/X.shader.meta'], 'remove')
        self.assertEqual(actions['Assets/Shader/X.shadergraph'], 'create')
        self.assertEqual(actions['Assets/Shader/X.shadergraph.meta'], 'create')
        self.assertEqual(actions[self.mat_target], 'replace')
        self.assertEqual(plan['scene_action']['kind'], 'scene_unchanged')
        done = apply_mod.execute_plan(self.project, self.manifest, self.overlay, plan)
        self.assertEqual(done['removed'], 2)
        self.assertEqual(done['created'], 2)
        self.assertEqual(done['semantic_materials'], 1)
        meta_t = (self.project / 'Assets/Shader/X.shadergraph.meta').read_text(encoding='utf-8')
        self.assertEqual(L.parse_meta_guid(meta_t), self.NEW_GUID)
        self.assertNotIn(self.BASE_GUID, meta_t)
        mat_t = (self.project / self.mat_target).read_text(encoding='utf-8')
        self.assertIn(f'fileID: -6465566751694194690, guid: {self.NEW_GUID}', mat_t)
        self.assertIn(f'm_Tex: {{guid: {self.TEX_GUID}}}', mat_t)
        self.assertFalse((self.project / 'Assets/Shader/X.shader').exists())
        self.assertFalse((self.project / 'Assets/Shader/X.shader.meta').exists())
        # second apply is a no-op
        plan2 = apply_mod.build_plan(self.project, self.manifest, self.overlay)
        self.assertEqual(plan2['conflicts'], [])
        self.assertEqual({a['kind'] for a in plan2['actions']}, {'unchanged', 'already_removed'})
        done2 = apply_mod.execute_plan(self.project, self.manifest, self.overlay, plan2)
        self.assertEqual((done2['removed'], done2['written'], done2['scene_written']), (0, 0, False))

    def test_material_wrong_shader_guid_conflicts_without_writes(self):
        (self.project / self.mat_target).write_bytes(
            f'  m_Shader: {{fileID: 4800000, guid: {"4" * 32}, type: 3}}\n'.encode())
        plan = apply_mod.build_plan(self.project, self.manifest, self.overlay)
        kinds = {c['kind'] for c in plan['conflicts']}
        self.assertIn('material_shader_guid', kinds)
        # apply main returns 1 and leaves all target files untouched
        mpath = self.tmp / 'manifest.json'
        mpath.write_text(json.dumps(self.manifest), encoding='utf-8')
        before_stub = (self.project / 'Assets/Shader/X.shader').read_bytes()
        before_mat = (self.project / self.mat_target).read_bytes()
        rc = apply_mod.main(['--project', str(self.project), '--manifest', str(mpath),
                             '--overlay-dir', str(self.overlay), '--apply'])
        self.assertEqual(rc, 1)
        self.assertEqual((self.project / 'Assets/Shader/X.shader').read_bytes(), before_stub)
        self.assertEqual((self.project / self.mat_target).read_bytes(), before_mat)
        self.assertFalse((self.project / 'Assets/Shader/X.shadergraph').exists())
        self.assertFalse((self.project / 'Assets/Shader/X.shadergraph.meta').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
