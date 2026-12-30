#!/usr/bin/env python3
"""Unit tests for finalize_tam05.py on synthetic owner-overlay trees (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent / 'finalize_tam05.py'
sys.path.insert(0, str(HERE.parent))

import finalize_tam05 as F  # noqa: E402


def sha(bs: bytes) -> str:
    return hashlib.sha256(bs).hexdigest()


def make_owner_fixture(root: Path):
    """Create a minimal synthetic copy of the flattened owner tam05 assets tree."""
    adir = root / 'assets'
    sdir = adir / 'overlay' / 'Assets' / 'Shader'
    sdir.mkdir(parents=True)
    files = []
    removed = []
    for i, (old, new) in enumerate(F.MAPPINGS):
        graph = (f'{{"m_Type":"UnityEditor.ShaderGraph.GraphData","m_Path":"TextMeshPro/SRP","i":{i}}}\n').encode()
        guid = f'{i + 1:032x}'
        meta = (f'fileFormatVersion: 2\nguid: {guid}\nScriptedImporter:\n'
                f'  script: {{fileID: 11500000, guid: 625f186215c104763be7675aa2d941aa, type: 3}}\n').encode()
        (sdir / (old + '.shadergraph')).write_bytes(graph)
        (sdir / (old + '.shadergraph.meta')).write_bytes(meta)
        files.append({'target': f'Assets/Shader/{old}.shadergraph',
                      'overlay': f'overlay/Assets/Shader/{old}.shadergraph',
                      'category': 'tmp_shadergraph', 'apply_mode': 'file',
                      'sha256': sha(graph), 'bytes': len(graph),
                      'provenance': {'derived_shader_name': f'TextMeshPro/SRP/{new}',
                                     'graph_stem': new}})
        files.append({'target': f'Assets/Shader/{old}.shadergraph.meta',
                      'overlay': f'overlay/Assets/Shader/{old}.shadergraph.meta',
                      'category': 'shadergraph_meta', 'apply_mode': 'guid_preserving_meta',
                      'sha256': sha(meta), 'bytes': len(meta),
                      'provenance': {'preserved_project_guid': guid}})
        stub_shader = f'Shader "TextMeshPro/SRP/{new}" {{}}\n'.encode()
        (sdir / (old + '.shader')).write_bytes(stub_shader)  # unused by finalizer but realistic
        for suf in ('', '.meta'):
            removed.append({'target': f'Assets/Shader/{old}.shader{suf}',
                            'sha256': sha(stub_shader), 'bytes': len(stub_shader),
                            'reason': f'replaced by {old}.shadergraph (same GUID {guid})',
                            'replaced_by': f'Assets/Shader/{old}.shadergraph'})
    manifest = {'schema': 1, 'task': 'tam05', 'files': files, 'removed_files': removed}
    (adir / 'tam05_manifest.json').write_bytes((json.dumps(manifest, indent=2) + '\n').encode('utf-8'))
    for fname, patches in F.TEXT_PATCHES.items():
        body = '# synthetic fixture\n' + '\n'.join(old for old, _ in patches)
        (adir / fname).write_bytes(body.encode('utf-8'))
    return adir


class TestFinalizeSynthetic(unittest.TestCase):
    def run_tool(self, adir, *extra):
        p = subprocess.run([sys.executable, str(TOOL), '--assets-dir', str(adir), *extra],
                           capture_output=True, text=True)
        return p

    def test_dry_run_plans_without_writing(self):
        with tempfile.TemporaryDirectory() as td:
            adir = make_owner_fixture(Path(td))
            before = {p.relative_to(adir).as_posix(): sha(p.read_bytes())
                      for p in adir.rglob('*') if p.is_file()}
            p = self.run_tool(adir)
            self.assertEqual(p.returncode, 0, p.stderr)
            res = json.loads(p.stdout)
            self.assertEqual(res['state'], 'raw')
            kinds = [a['kind'] for a in res['planned_actions']]
            self.assertEqual(kinds.count('rename'), 6)
            self.assertEqual(kinds.count('patch_manifest'), 1)
            self.assertEqual(kinds.count('patch_script'), 3)
            after = {q.relative_to(adir).as_posix(): sha(q.read_bytes())
                     for q in adir.rglob('*') if q.is_file()}
            self.assertEqual(before, after)

    def test_apply_and_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            adir = make_owner_fixture(Path(td))
            p = self.run_tool(adir, '--apply')
            self.assertEqual(p.returncode, 0, p.stderr)
            res = json.loads(p.stdout)
            self.assertEqual(res['result'], 'applied')
            self.assertEqual(res['state'], 'raw')
            self.assertEqual(res['state_after'], 'final')
            shader_dir = adir / 'overlay' / 'Assets' / 'Shader'
            for old, new in F.MAPPINGS:
                self.assertFalse((shader_dir / (old + '.shadergraph')).exists())
                self.assertFalse((shader_dir / (old + '.shadergraph.meta')).exists())
                self.assertTrue((shader_dir / (new + '.shadergraph')).is_file())
                self.assertTrue((shader_dir / (new + '.shadergraph.meta')).is_file())
            text = (adir / 'tam05_manifest.json').read_text(encoding='utf-8')
            for old, new in F.MAPPINGS:
                self.assertNotIn(old + '.shadergraph', text)
                self.assertIn('overlay/Assets/Shader/' + new + '.shadergraph', text)
            m = json.loads(text)
            self.assertTrue(all(f['overlay'] == 'overlay/' + f['target'] for f in m['files']))
            for fname in F.TEXT_PATCHES:
                t = (adir / fname).read_text(encoding='utf-8')
                for old, new in F.TEXT_PATCHES[fname]:
                    self.assertIn(new, t)
                    self.assertNotIn(old, t)
            # second apply is a strict no-op
            p2 = self.run_tool(adir, '--apply', '--require-final')
            self.assertEqual(p2.returncode, 0, p2.stderr)
            res2 = json.loads(p2.stdout)
            self.assertEqual(res2['result'], 'already_final')
            self.assertEqual(res2['written'], [])
            # check mode reports final
            p3 = self.run_tool(adir, '--require-final')
            self.assertEqual(p3.returncode, 0)

    def test_corrupt_overlay_refused_without_writes(self):
        with tempfile.TemporaryDirectory() as td:
            adir = make_owner_fixture(Path(td))
            g = adir / 'overlay' / 'Assets' / 'Shader' / (F.MAPPINGS[0][0] + '.shadergraph')
            g.write_bytes(b'tampered\n')
            p = self.run_tool(adir, '--apply')
            self.assertEqual(p.returncode, 1)
            res = json.loads(p.stdout)
            self.assertEqual(res['result'], 'conflict')
            self.assertTrue(any(c['kind'] == 'overlay_corrupt' for c in res['conflicts']))
            # nothing renamed/patched
            self.assertTrue(g.exists())
            self.assertFalse((g.parent / (F.MAPPINGS[0][1] + '.shadergraph')).exists())

    def test_both_names_present_refused(self):
        with tempfile.TemporaryDirectory() as td:
            adir = make_owner_fixture(Path(td))
            sdir = adir / 'overlay' / 'Assets' / 'Shader'
            (sdir / (F.MAPPINGS[1][1] + '.shadergraph')).write_bytes(b'dup\n')
            p = self.run_tool(adir, '--apply')
            self.assertEqual(p.returncode, 1)
            res = json.loads(p.stdout)
            self.assertTrue(any(c['kind'] == 'both_graph_names_present' for c in res['conflicts']))

    def test_meta_guid_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as td:
            adir = make_owner_fixture(Path(td))
            mp = adir / 'overlay' / 'Assets' / 'Shader' / (F.MAPPINGS[2][0] + '.shadergraph.meta')
            txt = mp.read_bytes().decode('utf-8').replace('00000000000000000000000000000003',
                                                          '000000000000000000000000000000ff')
            mp.write_bytes(txt.encode('utf-8'))
            # update hash so only the GUID check can catch it
            man_p = adir / 'tam05_manifest.json'
            man = json.loads(man_p.read_text(encoding='utf-8'))
            rec = next(f for f in man['files'] if f['category'] == 'shadergraph_meta'
                       and f['target'].endswith(F.MAPPINGS[2][0] + '.shadergraph.meta'))
            rec['sha256'] = sha(txt.encode())
            rec['bytes'] = len(txt.encode())
            man_p.write_bytes((json.dumps(man, indent=2) + '\n').encode('utf-8'))
            p = self.run_tool(adir, '--apply')
            self.assertEqual(p.returncode, 1)
            res = json.loads(p.stdout)
            self.assertTrue(any(c['kind'] == 'graph_meta_guid' for c in res['conflicts']))

    def test_script_mixed_state_refused(self):
        with tempfile.TemporaryDirectory() as td:
            adir = make_owner_fixture(Path(td))
            # pre-patch one script so files raw but script final -> mixed state conflict
            p = adir / 'build_overlay.py'
            p.write_bytes(p.read_bytes().replace(F.BUILD_OLD.encode(), F.BUILD_NEW.encode()))
            r = self.run_tool(adir, '--apply')
            self.assertEqual(r.returncode, 1)
            res = json.loads(r.stdout)
            self.assertTrue(any(c['kind'] == 'mixed_state' for c in res['conflicts']))


if __name__ == '__main__':
    unittest.main()
