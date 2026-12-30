#!/usr/bin/env python3
"""Finalize the tam05 asset overlay package with canonical TMP SRP graph names.

The owner tam05 overlay (agent-52/tam05 @ b4bf4545) stores the three recovered
TextMeshPro SRP ShaderGraphs under AssetRipper *flattened* filenames:

    overlay/Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph
    overlay/Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph
    overlay/Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shadergraph

Unity's ShaderGraphImporter names a generated shader
``GraphData.m_Path + "/" + graph filename stem`` (Generator.cs
``m_PrimaryShaderFullName = graphData.path + "/" + primaryShaderName``), so those
flattened files generate ``TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*`` instead of
the original stub shader names ``TextMeshPro/SRP/TMP_SDF-*``.  This tool renames
the three overlay graph assets + metas to the canonical upstream filenames and
patches the four package files that encode the old assumption:

  * tam05_manifest.json  (paths + replaced_by/reason references, text-level so
                           formatting and every recorded SHA-256 stay untouched)
  * build_overlay.py      (derive graph filename from the upstream pathname stem)
  * verify_overlay.py     (resolve graph targets via manifest, and compute the
                           generated shader name from the on-disk filename stem,
                           so a misnamed graph fails shader_names_match_stubs)
  * test_tam05.py         (fixture resolves graph targets by shader name and
                           asserts graph filename == upstream graph stem)

The operation is transactional in preflight (validates hashes/bytes and state
before writing) and idempotent (a second run on a finalized tree is a no-op).

Usage:
  python finalize_tam05.py --assets-dir <copy of taming/assets from agent-52/tam05>
  python finalize_tam05.py --assets-dir <dir> --apply --json-out result.json
  python finalize_tam05.py --assets-dir <dir> --apply --require-final
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

# (flattened overlay stem, canonical upstream stem)
MAPPINGS = [
    ('TextMeshPro_SRP_TMP_SDF-HDRP LIT', 'TMP_SDF-HDRP LIT'),
    ('TextMeshPro_SRP_TMP_SDF-HDRP UNLIT', 'TMP_SDF-HDRP UNLIT'),
    ('TextMeshPro_SRP_TMP_SDF-URP Lit', 'TMP_SDF-URP Lit'),
]

BUILD_OLD = "            graph_file = stub['file'][:-len('.shader')] + '.shadergraph'\n"
BUILD_NEW = "            graph_file = Path(src['pathname']).stem + '.shadergraph'\n"

VERIFY_RESOLVE_OLD = """    asset_by_stub_file = {}
    current_guid_by_stub_file = {}
    current_guid_by_shader_name = {}
    base_guid_matches = 0
    for stub in manifest['stubs']:
        fname = stub['file']
        if 'Assets/Shader/' + fname in overlay_targets:
            asset = 'Assets/Shader/' + fname
        else:
            g = fname[:-len('.shader')] + '.shadergraph'
            asset = 'Assets/Shader/' + g
        asset_by_stub_file[fname] = asset
"""
VERIFY_RESOLVE_NEW = """    asset_by_stub_file = {}
    current_guid_by_stub_file = {}
    current_guid_by_shader_name = {}
    base_guid_matches = 0
    graph_asset_by_shader_name = {
        f['provenance']['derived_shader_name']: f['target']
        for f in manifest['files']
        if f.get('category') == 'tmp_shadergraph'
    }
    for stub in manifest['stubs']:
        fname = stub['file']
        if 'Assets/Shader/' + fname in overlay_targets:
            asset = 'Assets/Shader/' + fname
        else:
            asset = graph_asset_by_shader_name.get(stub['shader_name'])
            if not asset:
                raise SystemExit(f"no shadergraph overlay target for stub {fname}")
        asset_by_stub_file[fname] = asset
"""

VERIFY_NAME_OLD = """    asset_to_rec = {f['target']: f for f in manifest['files']}
    for stub in manifest['stubs']:
        asset = asset_by_stub_file[stub['file']]
        apath = project / asset
        if asset.endswith('.shader'):
            if apath.is_file():
                actual_names[asset] = parse_shader_name(apath.read_text(encoding='utf-8-sig', errors='replace'))
        else:
            try:
                objs = parse_graph_objects(apath.read_text(encoding='utf-8'))
                gd = next(o for o in objs if o.get('m_Type') == 'UnityEditor.ShaderGraph.GraphData')
                stem = asset_to_rec[asset]['provenance']['graph_stem']
                actual_names[asset] = f"{gd.get('m_Path')}/{stem}"
"""
VERIFY_NAME_NEW = """    for stub in manifest['stubs']:
        asset = asset_by_stub_file[stub['file']]
        apath = project / asset
        if asset.endswith('.shader'):
            if apath.is_file():
                actual_names[asset] = parse_shader_name(apath.read_text(encoding='utf-8-sig', errors='replace'))
        else:
            try:
                objs = parse_graph_objects(apath.read_text(encoding='utf-8'))
                gd = next(o for o in objs if o.get('m_Type') == 'UnityEditor.ShaderGraph.GraphData')
                # Unity names a ShaderGraph shader m_Path + "/" + graph filename stem.
                # Use the on-disk asset stem (apath.stem), not manifest provenance, so a
                # flattened or misnamed graph fails shader_names_match_stubs.
                stem = apath.stem
                actual_names[asset] = f"{gd.get('m_Path')}/{stem}"
"""

TEST_OLD = """        # every stub has either a .shader overlay target or a .shadergraph replacement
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
"""
TEST_NEW = """        # every stub has either a .shader overlay target or a .shadergraph replacement
        targets = {f['target'] for f in MANIFEST['files']}
        graph_by_shader_name = {
            f['provenance']['derived_shader_name']: f['target']
            for f in MANIFEST['files'] if f['category'] == 'tmp_shadergraph'
        }
        stub_by_shader_name = {s['shader_name']: s for s in stubs}
        for s in stubs:
            direct = 'Assets/Shader/' + s['file']
            graph = graph_by_shader_name.get(s['shader_name'])
            self.assertTrue(direct in targets or (graph and graph + '.meta' in targets), s['file'])
        # shadergraph meta preserves the corresponding stub guid
        for rec in MANIFEST['files']:
            if rec['category'] == 'shadergraph_meta':
                graph_target = rec['target'][:-len('.meta')]
                graph_rec = next(f for f in MANIFEST['files'] if f['target'] == graph_target)
                shader_name = graph_rec['provenance']['derived_shader_name']
                self.assertEqual(Path(graph_target).stem, graph_rec['provenance']['graph_stem'])
                meta = (OVERLAY / rec['target']).read_text(encoding='utf-8')
                self.assertEqual(L.parse_meta_guid(meta), stub_by_shader_name[shader_name]['guid'])
                self.assertIn('ScriptedImporter:', meta)
"""

TEXT_PATCHES = {
    'build_overlay.py': [(BUILD_OLD, BUILD_NEW)],
    'verify_overlay.py': [(VERIFY_RESOLVE_OLD, VERIFY_RESOLVE_NEW), (VERIFY_NAME_OLD, VERIFY_NAME_NEW)],
    'test_tam05.py': [(TEST_OLD, TEST_NEW)],
}

GUID_RE = re.compile(r'^guid: ([0-9a-f]{32})$', re.M)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_meta_guid(text: str):
    m = GUID_RE.search(text.replace('\r\n', '\n'))
    return m.group(1) if m else None


def _graph_records(manifest: dict):
    """Return {canonical_stem: (graph_rec, meta_rec)} independent of current names."""
    out = {}
    file_recs = manifest['files']
    for old_stem, new_stem in MAPPINGS:
        derived = f'TextMeshPro/SRP/{new_stem}'
        graphs = [f for f in file_recs
                  if f.get('category') == 'tmp_shadergraph'
                  and f.get('provenance', {}).get('derived_shader_name') == derived]
        if len(graphs) != 1:
            raise ValueError(f'expected exactly 1 tmp_shadergraph record for {derived}, got {len(graphs)}')
        g = graphs[0]
        metas = [f for f in file_recs
                 if f.get('category') == 'shadergraph_meta'
                 and (f['overlay'].endswith(old_stem + '.shadergraph.meta')
                      or f['overlay'].endswith(new_stem + '.shadergraph.meta'))]
        if len(metas) != 1:
            raise ValueError(f'expected exactly 1 shadergraph_meta record for {new_stem}, got {len(metas)}')
        out[new_stem] = (g, metas[0])
    return out


def _normalize_paths(manifest: dict):
    """Replace flattened graph names everywhere in manifest strings for equality check."""
    out = copy.deepcopy(manifest)

    def walk(v):
        if isinstance(v, str):
            for old_stem, new_stem in MAPPINGS:
                v = v.replace(old_stem + '.shadergraph', new_stem + '.shadergraph')
            return v
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {walk(k): walk(x) for k, x in v.items()}
        return v
    return walk(out)


def plan_finalization(assets_dir: Path):
    conflicts = []
    actions = []
    assets_dir = assets_dir.resolve()
    overlay_dir = assets_dir / 'overlay'
    shader_dir = overlay_dir / 'Assets' / 'Shader'
    manifest_path = assets_dir / 'tam05_manifest.json'
    if not (assets_dir.is_dir() and overlay_dir.is_dir() and shader_dir.is_dir() and manifest_path.is_file()):
        return {'conflicts': [{'kind': 'assets_dir', 'reason': f'not a tam05 assets dir: {assets_dir}'}],
                'actions': [], 'state': 'invalid'}

    manifest_bytes = manifest_path.read_bytes()
    manifest_text = manifest_bytes.decode('utf-8')
    try:
        manifest = json.loads(manifest_text)
    except Exception as e:
        return {'conflicts': [{'kind': 'manifest_parse', 'reason': str(e)}], 'actions': [], 'state': 'invalid'}
    try:
        graph_recs = _graph_records(manifest)
    except ValueError as e:
        return {'conflicts': [{'kind': 'manifest_records', 'reason': str(e)}], 'actions': [], 'state': 'invalid'}

    # ---- 1. graph/meta files and manifest text state ----------------------
    raw_files = 0
    final_files = 0
    for old_stem, new_stem in MAPPINGS:
        g_rec, m_rec = graph_recs[new_stem]
        for kind, ext, rec in (('graph', '', g_rec), ('meta', '.meta', m_rec)):
            old_p = shader_dir / (old_stem + '.shadergraph' + ext)
            new_p = shader_dir / (new_stem + '.shadergraph' + ext)
            old_has, new_has = old_p.is_file(), new_p.is_file()
            if old_has and new_has:
                conflicts.append({'kind': 'both_graph_names_present', 'old': str(old_p), 'new': str(new_p)})
                continue
            if not old_has and not new_has:
                conflicts.append({'kind': 'graph_missing', 'old': str(old_p), 'new': str(new_p)})
                continue
            p = old_p if old_has else new_p
            data = p.read_bytes()
            if sha256_bytes(data) != rec['sha256'] or len(data) != rec['bytes']:
                conflicts.append({'kind': 'overlay_corrupt', 'path': str(p),
                                  'reason': f'sha/bytes {sha256_bytes(data)} {len(data)} != manifest '
                                            f"{rec['sha256']} {rec['bytes']}"})
                continue
            if kind == 'meta':
                guid = parse_meta_guid(data.decode('utf-8', errors='replace'))
                expected_guid = m_rec.get('provenance', {}).get('preserved_project_guid')
                if expected_guid and guid != expected_guid:
                    conflicts.append({'kind': 'graph_meta_guid', 'path': str(p),
                                      'reason': f'guid {guid} != preserved_project_guid {expected_guid}'})
                    continue
            if old_has:
                raw_files += 1
                actions.append({'kind': 'rename', 'from': p.relative_to(assets_dir).as_posix(),
                                'to': 'overlay/Assets/Shader/' + new_stem + '.shadergraph' + ext})
            else:
                final_files += 1

    total_files = raw_files + final_files
    state = 'raw' if raw_files == len(MAPPINGS) * 2 else ('final' if final_files == len(MAPPINGS) * 2 else 'mixed')
    if total_files == len(MAPPINGS) * 2 and state == 'mixed':
        conflicts.append({'kind': 'mixed_graph_names', 'reason': 'some graph files renamed, some not'})

    old_manifest_hits = {old: manifest_text.count(old + '.shadergraph') for old, _ in MAPPINGS}
    # canonical names are suffixes of the flattened names, so count occurrences not
    # preceded by 'TextMeshPro_SRP_' for the final-state test.
    clean_new_hits = {}
    for _, new in MAPPINGS:
        clean_new_hits[new] = len(re.findall(r'(?<!TextMeshPro_SRP_)' + re.escape(new + '.shadergraph'), manifest_text))
    has_old_names = any(v > 0 for v in old_manifest_hits.values())
    has_clean_new = all(v > 0 for v in clean_new_hits.values())
    if state == 'raw':
        if not has_old_names:
            conflicts.append({'kind': 'manifest_state', 'reason': 'graph files are flattened but manifest has no flattened names'})
            manifest_state = 'mixed'
        else:
            manifest_state = 'raw'
            manifest_new = manifest_text
            for old_stem, new_stem in MAPPINGS:
                manifest_new = manifest_new.replace(old_stem + '.shadergraph', new_stem + '.shadergraph')
            try:
                parsed_new = json.loads(manifest_new)
            except Exception as e:
                conflicts.append({'kind': 'manifest_parse_after', 'reason': str(e)})
                parsed_new = None
            if parsed_new is not None:
                if _normalize_paths(manifest) != parsed_new:
                    conflicts.append({'kind': 'manifest_rewrite_mismatch',
                                      'reason': 'text path rewrite changed non-path JSON content'})
                bad_overlay = [f['target'] for f in parsed_new['files']
                               if f.get('overlay') != 'overlay/' + f['target']]
                if bad_overlay:
                    conflicts.append({'kind': 'manifest_overlay_paths', 'targets': bad_overlay[:5]})
                actions.append({'kind': 'patch_manifest', 'reason': 'rename 3 TMP SRP graph paths',
                                'before_sha256': sha256_bytes(manifest_bytes),
                                'after_sha256': sha256_bytes(manifest_new.encode('utf-8')),
                                '_new_text': manifest_new})
    elif state == 'final':
        if has_old_names or not has_clean_new:
            conflicts.append({'kind': 'manifest_state',
                              'reason': f'graph files are canonical but manifest state raw={has_old_names} new={has_clean_new}'})
            manifest_state = 'mixed'
        else:
            manifest_state = 'final'
    else:
        manifest_state = state
    state = manifest_state if state == manifest_state else 'mixed'

    # ---- 2. script patches ------------------------------------------------
    script_states = {}
    for fname, patches in TEXT_PATCHES.items():
        p = assets_dir / fname
        if not p.is_file():
            conflicts.append({'kind': 'script_missing', 'path': str(p)})
            continue
        text = p.read_bytes().decode('utf-8')
        new_text = text
        st = []
        for i, (old, new) in enumerate(patches):
            oc, nc = text.count(old), text.count(new)
            if nc == 1 and oc == 0:
                st.append('final')
            elif oc == 1 and nc == 0:
                st.append('raw')
                if new_text.count(old) != 1:
                    conflicts.append({'kind': 'script_anchor', 'file': fname, 'patch': i,
                                      'reason': f'anchor count {new_text.count(old)} != 1'})
                    continue
                new_text = new_text.replace(old, new, 1)
            else:
                st.append('invalid')
                conflicts.append({'kind': 'script_state', 'file': fname, 'patch': i,
                                  'reason': f'old_count={oc} new_count={nc}'})
        merged_state = 'raw' if all(s == 'raw' for s in st) else ('final' if all(s == 'final' for s in st) else 'mixed')
        script_states[fname] = {'state': merged_state, 'patches': len(patches)}
        if merged_state == 'mixed' or any(s == 'invalid' for s in st):
            conflicts.append({'kind': 'script_mixed_state', 'file': fname, 'patches': st})
        elif merged_state == 'raw' and not conflicts:
            actions.append({'kind': 'patch_script', 'file': fname,
                            'before_sha256': sha256_bytes(text.encode('utf-8')),
                            'after_sha256': sha256_bytes(new_text.encode('utf-8')),
                            '_new_text': new_text})

    final_state = state if state in ('raw', 'final') else 'invalid'
    if final_state == 'final' and any(v['state'] != 'final' for v in script_states.values()):
        final_state = 'mixed'
        conflicts.append({'kind': 'mixed_state', 'reason': 'files finalized but scripts not (or vice versa)'})
    if final_state == 'raw' and any(v['state'] != 'raw' for v in script_states.values()):
        final_state = 'mixed'
        conflicts.append({'kind': 'mixed_state', 'reason': 'files flattened but scripts already finalized (or vice versa)'})

    return {
        'assets_dir': str(assets_dir),
        'state': final_state,
        'conflicts': conflicts,
        'actions': actions,
        'manifest': {'before_sha256': sha256_bytes(manifest_bytes), 'state': manifest_state},
        'scripts': script_states,
    }


def apply_plan(assets_dir: Path, plan: dict):
    assets_dir = assets_dir.resolve()
    if plan['conflicts']:
        raise RuntimeError('refusing to apply a plan with conflicts')
    written = []

    for act in plan['actions']:
        if act['kind'] == 'rename':
            src = assets_dir / act['from']
            dst = assets_dir / act['to']
            if dst.exists():
                raise RuntimeError(f'refusing to overwrite {dst}')
            src.rename(dst)
            written.append({'kind': 'rename', 'from': act['from'], 'to': act['to']})
        elif act['kind'] == 'patch_manifest':
            dst = assets_dir / 'tam05_manifest.json'
            data = act['_new_text'].encode('utf-8')
            if sha256_bytes(data) != act['after_sha256']:
                raise RuntimeError('manifest after-hash mismatch')
            dst.write_bytes(data)
            written.append({'kind': 'patch_manifest', 'sha256': act['after_sha256']})
        elif act['kind'] == 'patch_script':
            dst = assets_dir / act['file']
            data = act['_new_text'].encode('utf-8')
            if sha256_bytes(data) != act['after_sha256']:
                raise RuntimeError(f"{act['file']} after-hash mismatch")
            dst.write_bytes(data)
            written.append({'kind': 'patch_script', 'file': act['file'], 'sha256': act['after_sha256']})
        else:
            raise RuntimeError(f"unknown action {act['kind']}")
    return written


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--assets-dir', required=True, help='copy of tam05 taming/assets directory (owner agent-52 branch)')
    ap.add_argument('--apply', action='store_true', help='write changes (default: dry-run report)')
    ap.add_argument('--require-final', action='store_true', help='exit 1 unless tree is already finalized with no conflicts')
    ap.add_argument('--json-out', default=None)
    args = ap.parse_args(argv)

    assets_dir = Path(args.assets_dir)
    plan = plan_finalization(assets_dir)
    result = {k: v for k, v in plan.items() if k != 'actions'}
    result['planned_actions'] = [{k: v for k, v in a.items() if not k.startswith('_')} for a in plan['actions']]

    rc = 0
    if plan['conflicts']:
        rc = 1
        result['result'] = 'conflict'
    elif args.apply:
        if plan['state'] == 'final':
            result['result'] = 'already_final'
            result['state_after'] = 'final'
            result['written'] = []
        else:
            written = apply_plan(assets_dir, plan)
            post = plan_finalization(assets_dir)
            if post['conflicts'] or post['state'] != 'final' or post['actions']:
                result['result'] = 'apply_failed_postcheck'
                result['state_after'] = post['state']
                result['post'] = {'state': post['state'], 'conflicts': post['conflicts'],
                                  'remaining_actions': len(post['actions'])}
                rc = 1
            else:
                result['result'] = 'applied'
                result['state_after'] = 'final'
                result['written'] = written
                result['post_sha256'] = post['manifest']['before_sha256']
    else:
        result['result'] = 'needs_finalize' if plan['state'] == 'raw' else plan['state']
        if args.require_final and plan['state'] != 'final':
            rc = 1

    result['ok'] = rc == 0
    if args.json_out:
        Path(args.json_out).write_bytes((json.dumps(result, indent=2, sort_keys=True) + '\n').encode('utf-8'))
    print(json.dumps(result, indent=2, sort_keys=True))
    return rc


if __name__ == '__main__':
    sys.exit(main())
