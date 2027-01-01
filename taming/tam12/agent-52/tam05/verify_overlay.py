#!/usr/bin/env python3
"""Static verification of a tam05-patched Taming Unity project.

Usage:
  python verify_overlay.py --project C:\\taming\\UnityProject
  python verify_overlay.py --project DIR --baseline-project C:\\taming\\pristine --json-out verify.json

This does NOT run Unity (no Unity 6000.0.85f1 editor/license is available on
this host); it verifies deterministic file/byte/GUID/include/reference facts
that Unity import depends on.  See reports/taming/tam05.md for the Unity
batchmode blocker.

Portable across AssetRipper exports whose GUIDs were randomised: material
patches are checked semantically, the 3 TMP .shadergraph.meta files must carry
the target project's stub GUID (or the base GUID if unchanged), and the scene
is accepted either with the exact base-export post-prune SHA-256 or with the
GUID-normalised post-prune SHA-256 on a re-export.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path

import tam05_lib as L

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE / 'tam05_manifest.json'
DEFAULT_OVERLAY = HERE / 'overlay'
DEFAULT_PROJECT = Path(r'C:\taming\UnityProject')
SHADERGRAPH_MAIN_FILEID = '-6465566751694194690'
TMP_SDF_FUNCTIONS_GUID = '96de908384869cd409c75efa351d5edf'
SHADERGRAPH_IMPORTER_SCRIPT_GUID = '625f186215c104763be7675aa2d941aa'
SRP_GRAPH_SHADER_NAMES = {
    'TextMeshPro/SRP/TMP_SDF-HDRP LIT',
    'TextMeshPro/SRP/TMP_SDF-HDRP UNLIT',
    'TextMeshPro/SRP/TMP_SDF-URP Lit',
}
UPSTREAM_GRAPH_DEFAULT_GUIDS = {
    '8f586378b4e144a9851e7b34d9b748ee': 'upstream TMP LiberationSans SDF.asset default Texture2D reference (project font asset has a different GUID; radial SRP materials override _MainTex)',
    'dda5bcb0d1e9515498f6e4e038bbefe6': 'upstream TMP SRP graph SampleTexture2D default texture slot (not shipped in TMP Essential Resources; unconnected/default graph slot)',
}


def parse_shader_name(text: str):
    m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
    return m.group(1) if m else None


def parse_graph_objects(text: str):
    dec = json.JSONDecoder()
    idx, objs = 0, []
    while True:
        while idx < len(text) and text[idx].isspace():
            idx += 1
        if idx >= len(text):
            break
        obj, idx = dec.raw_decode(text, idx)
        objs.append(obj)
    return objs


def parse_material_keywords(text: str):
    text = text.replace('\r\n', '\n')

    def grab(key):
        m = re.search(r'^  ' + key + r':(.*)$', text, re.M)
        if not m:
            return None
        tail = m.group(1).strip()
        if tail and tail != '[]':
            return [tail]
        lines = text[m.end():].splitlines()
        vals = []
        for ln in lines[1:]:
            if ln.startswith('  - '):
                vals.append(ln[4:].strip())
            elif ln.strip() == '':
                continue
            else:
                break
        return vals
    return grab('m_ValidKeywords'), grab('m_InvalidKeywords')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default=str(DEFAULT_PROJECT))
    ap.add_argument('--manifest', default=str(DEFAULT_MANIFEST))
    ap.add_argument('--overlay-dir', default=str(DEFAULT_OVERLAY))
    ap.add_argument('--baseline-project', default=None,
                    help='optional pristine pre-overlay project for tree-integrity diff')
    ap.add_argument('--json-out', default=None)
    args = ap.parse_args(argv)

    project = Path(args.project)
    manifest = json.loads(Path(args.manifest).read_text(encoding='utf-8'))
    overlay_dir = Path(args.overlay_dir)
    checks = []

    def add(name, ok, **details):
        checks.append({'name': name, 'ok': bool(ok), 'details': details})

    if not project.is_dir():
        print(f'error: project not found: {project}', file=sys.stderr)
        return 2

    guids = L.scan_project_guids(project)

    # ---- 1. overlay integrity -------------------------------------------
    bad_overlay = []
    for rec in manifest['files']:
        p = overlay_dir / rec['target']
        if not p.is_file():
            bad_overlay.append((rec['target'], 'missing'))
        else:
            b = p.read_bytes()
            if L.sha256_bytes(b) != rec['sha256'] or len(b) != rec['bytes']:
                bad_overlay.append((rec['target'], 'hash/bytes mismatch'))
    add('overlay_integrity', not bad_overlay,
        overlay_files=len(manifest['files']), mismatches=bad_overlay[:10])

    # ---- 2. no DummyShaderTextExporter stubs -----------------------------
    all_shaders, shader_dir_shaders, shader_dir_graphs, dummy = [], [], [], []
    for dp, _dn, fn in os.walk(project / 'Assets'):
        for f in fn:
            p = Path(dp) / f
            if f.endswith('.shader'):
                all_shaders.append(p)
                if p.parent.name == 'Shader':
                    shader_dir_shaders.append(p)
                try:
                    if '//DummyShaderTextExporter' in p.read_text(encoding='utf-8', errors='replace'):
                        dummy.append(p.relative_to(project).as_posix())
                except OSError:
                    pass
            elif f.endswith('.shadergraph') and p.parent.name == 'Shader':
                shader_dir_graphs.append(p)
    removed_present = [r['target'] for r in manifest['removed_files'] if (project / r['target']).exists()]
    add('dummy_shaders_replaced',
        len(dummy) == 0 and len(shader_dir_shaders) == 56 and len(shader_dir_graphs) == 3
        and not removed_present,
        dummy_markers=len(dummy), dummy_files=dummy[:10],
        shader_files_in_Assets_Shader=len(shader_dir_shaders),
        shadergraph_files_in_Assets_Shader=len(shader_dir_graphs),
        total_shader_assets_in_Assets_Shader=len(shader_dir_shaders) + len(shader_dir_graphs),
        total_dot_shader_under_Assets=len(all_shaders),
        removed_stub_files_still_present=removed_present)

    # ---- 3. GUID resolution / uniqueness / preservation -------------------
    dup_guids = {g: v for g, v in guids.items() if len(v) > 1}
    overlay_targets = {f['target'] for f in manifest['files']}
    stub_resolution = []
    asset_by_stub_file = {}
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
        meta_rel = asset + '.meta'
        meta_p = project / meta_rel
        cur_guid = None
        if meta_p.is_file():
            cur_guid = L.parse_meta_guid(meta_p.read_text(encoding='utf-8', errors='replace'))
        resolved_ok = (bool(cur_guid)
                       and guids.get(cur_guid) == [meta_rel]
                       and (project / asset).is_file())
        if cur_guid == stub['guid']:
            base_guid_matches += 1
        current_guid_by_stub_file[fname] = cur_guid
        current_guid_by_shader_name[stub['shader_name']] = cur_guid
        stub_resolution.append((fname, stub['guid'], cur_guid, asset, resolved_ok))
    bad_stub = [x for x in stub_resolution if not x[4]]
    distinct_current = {x[2] for x in stub_resolution if x[2]}
    if base_guid_matches == len(manifest['stubs']):
        guid_mode = 'base_guid_preserved'
    elif len(distinct_current) == len(manifest['stubs']) and not bad_stub:
        guid_mode = 'reexport_project_guids_preserved'
    else:
        guid_mode = 'invalid'
    add('stub_guid_preservation',
        not bad_stub and len(stub_resolution) == 59 and not dup_guids and guid_mode != 'invalid',
        guid_mode=guid_mode, base_guid_matches=base_guid_matches,
        stubs_resolved=sum(1 for x in stub_resolution if x[4]), stubs_total=59,
        duplicate_guid_count=len(dup_guids),
        duplicate_guid_samples=[(g, v) for g, v in list(dup_guids.items())[:5]],
        unresolved_samples=bad_stub[:5])

    # ---- 4. shader names match the 59 original stub shader names ----------
    actual_names = {}
    asset_to_rec = {f['target']: f for f in manifest['files']}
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
            except Exception as e:
                actual_names[asset] = f'<parse error {e}>'
    expected_names = {s['shader_name'] for s in manifest['stubs']}
    mismatched_names = [(s['file'], s['shader_name'], actual_names.get(asset_by_stub_file[s['file']]))
                        for s in manifest['stubs']
                        if actual_names.get(asset_by_stub_file[s['file']]) != s['shader_name']]
    add('shader_names_match_stubs',
        not mismatched_names and len(actual_names) == 59,
        shader_names_found=len(actual_names), unique_expected=len(expected_names),
        mismatches=mismatched_names[:10])

    # ---- 5. TMP shadergraph JSON, metas and SDFFunctions GUID --------------
    graph_checks = []
    graph_internal = collections.Counter()
    function_refs = collections.Counter()
    graph_guid_by_asset = {}
    for stub in manifest['stubs']:
        asset = asset_by_stub_file[stub['file']]
        if not asset.endswith('.shadergraph'):
            continue
        p = project / asset
        meta_p = project / (asset + '.meta')
        if not p.is_file() or not meta_p.is_file():
            graph_checks.append({'asset': asset, 'meta_ok': False, 'missing': True})
            continue
        t = p.read_text(encoding='utf-8')
        objs = parse_graph_objects(t)
        gd = next(o for o in objs if o.get('m_Type') == 'UnityEditor.ShaderGraph.GraphData')
        frefs = re.findall(r'"m_FunctionSource":\s*"([0-9a-f]{32})"', t)
        for r in frefs:
            function_refs[r] += 1
        meta_t = meta_p.read_text(encoding='utf-8', errors='replace')
        meta_guid = L.parse_meta_guid(meta_t)
        current_stub_guid = current_guid_by_stub_file[stub['file']]
        graph_guid_by_asset[asset] = current_stub_guid
        meta_ok = (meta_guid == current_stub_guid
                   and 'ScriptedImporter:' in meta_t
                   and f'script: {{fileID: 11500000, guid: {SHADERGRAPH_IMPORTER_SCRIPT_GUID}, type: 3}}' in meta_t)
        graph_checks.append({'asset': asset, 'objects': len(objs), 'path': gd.get('m_Path'),
                             'function_refs': len(frefs), 'meta_ok': meta_ok,
                             'project_guid': meta_guid,
                             'base_guid_preserved': meta_guid == stub['guid']})
        for g in set(re.findall(r'guid\\?"\s*:\s*\\?"([0-9a-f]{32})', t)) | set(frefs):
            if g.startswith('0000000000000000'):
                continue
            graph_internal[g] += t.count(g)
    sdf_meta = project / 'Assets/Shader/SDFFunctions.hlsl.meta'
    sdf_ok = (sdf_meta.is_file()
              and L.parse_meta_guid(sdf_meta.read_text(encoding='utf-8', errors='replace')) == TMP_SDF_FUNCTIONS_GUID
              and guids.get(TMP_SDF_FUNCTIONS_GUID) == ['Assets/Shader/SDFFunctions.hlsl.meta'])
    graph_ok = (len(graph_checks) == 3
                and all(g.get('objects', 0) > 2 and g.get('path') == 'TextMeshPro/SRP'
                        and g.get('function_refs') == 10 and g.get('meta_ok') for g in graph_checks)
                and sdf_ok
                and set(function_refs) == {TMP_SDF_FUNCTIONS_GUID})
    add('tmp_shadergraphs_and_half', graph_ok,
        graphs=graph_checks, sdf_functions_guid_resolved=sdf_ok,
        function_source_refs=dict(function_refs))

    unexpected_internal = {g: c for g, c in graph_internal.items()
                           if g not in guids and g not in UPSTREAM_GRAPH_DEFAULT_GUIDS}
    add('graph_internal_guid_refs', not unexpected_internal,
        resolved={g: c for g, c in graph_internal.items() if g in guids},
        upstream_unresolved_defaults={g: {'occurrences': graph_internal[g], 'note': UPSTREAM_GRAPH_DEFAULT_GUIDS[g]}
                                      for g in UPSTREAM_GRAPH_DEFAULT_GUIDS if g in graph_internal},
        unexpected_unresolved=unexpected_internal)

    # ---- 6. relative include closure -------------------------------------
    builtin_includes = {'UnityCG.cginc', 'UnityUI.cginc', 'HLSLSupport.cginc'}
    package_includes = collections.Counter()
    builtin_count = 0
    rel_includes = []
    unresolved_includes = []
    for base_name in ('Shader', 'CGIncludes'):
        base_dir = project / 'Assets' / base_name
        if not base_dir.is_dir():
            continue
        for dp, _dn, fn in os.walk(base_dir):
            for f in fn:
                if not f.endswith(('.shader', '.cginc', '.hlsl')):
                    continue
                p = Path(dp) / f
                t = p.read_text(encoding='utf-8-sig', errors='replace')
                for m in re.finditer(r'^\s*#include\s+"([^"]+)"', t, re.M):
                    inc = m.group(1)
                    if inc.startswith('Packages/'):
                        parts = inc.split('/')
                        package_includes['/'.join(parts[:2])] += 1
                    elif inc in builtin_includes:
                        builtin_count += 1
                    else:
                        target = (p.parent / inc).resolve()
                        try:
                            rel_target = target.relative_to(project.resolve()).as_posix()
                        except ValueError:
                            rel_target = str(target)
                        exists = target.is_file()
                        rel_includes.append({'from': p.relative_to(project).as_posix(), 'include': inc,
                                             'resolved': rel_target, 'exists': exists})
                        if not exists:
                            unresolved_includes.append(rel_includes[-1])
    add('relative_include_closure',
        not unresolved_includes and len(rel_includes) > 0,
        relative_includes=len(rel_includes),
        relative_include_files=sorted({r['resolved'] for r in rel_includes}),
        unresolved=unresolved_includes[:10],
        builtin_includes=builtin_count,
        external_package_includes=dict(sorted(package_includes.items())))

    # ---- 7. materials: shader refs, semantic patches, fileIDs, keywords ---
    mats = sorted((project / 'Assets').rglob('*.mat'))
    shader_ref_re = re.compile(r'^  m_Shader: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: 3\}\s*$', re.M)
    fileid_hist = collections.Counter()
    unresolved_mat_shaders = []
    srp_bad = []
    srp_graph_guids = {g for g in graph_guid_by_asset.values() if g}
    for p in mats:
        t = p.read_text(encoding='utf-8', errors='replace')
        m = shader_ref_re.search(t)
        rel = p.relative_to(project).as_posix()
        if not m:
            unresolved_mat_shaders.append((rel, 'no m_Shader'))
            continue
        fid, g = m.group(1), m.group(2)
        fileid_hist[fid] += 1
        if g not in guids:
            unresolved_mat_shaders.append((rel, g))
        if g in srp_graph_guids and fid != SHADERGRAPH_MAIN_FILEID:
            srp_bad.append((rel, fid))
    add('material_shader_refs',
        len(mats) == 54 and not unresolved_mat_shaders and not srp_bad
        and fileid_hist.get(SHADERGRAPH_MAIN_FILEID) == 6,
        materials=len(mats), fileID_histogram=dict(fileid_hist),
        unresolved=unresolved_mat_shaders, srp_fileid_mismatches=srp_bad)

    # material patch semantic state (portable)
    sem_rows = []
    sem_bad = []
    base_bytes_exact = True
    for mp in manifest['material_patches']:
        rel = mp['target']
        p = project / rel
        if not p.is_file():
            sem_bad.append((rel, 'missing'))
            continue
        raw = p.read_bytes()
        text = raw.decode('utf-8', errors='replace')
        try:
            _, changed = L.patch_material_text(mp['issue'], text)
        except ValueError as e:
            sem_bad.append((rel, str(e)))
            continue
        matches_base_after = L.sha256_bytes(raw) == mp['after_sha256']
        if not matches_base_after:
            base_bytes_exact = False
        sem_rows.append({'path': rel, 'issue': mp['issue'],
                         'patch_already_applied': not changed,
                         'matches_base_after_sha256': matches_base_after})
        if changed:
            sem_bad.append((rel, 'patch still pending'))
    exact_required = guid_mode == 'base_guid_preserved'
    add('material_semantic_patches',
        not sem_bad and len(sem_rows) == 7 and (not exact_required or base_bytes_exact),
        patches=sem_rows, problems=sem_bad, base_bytes_exact=base_bytes_exact,
        base_bytes_exact_required=exact_required)

    metalic_rel = 'Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat'
    mt = (project / metalic_rel).read_text(encoding='utf-8', errors='replace')
    valid, invalid = parse_material_keywords(mt)
    add('metalic_green_keywords',
        set(valid or []) == {'BEVEL_ON', 'GLOW_ON', 'UNDERLAY_ON'}
        and set(invalid or []) == {'OUTLINE_ON'}
        and (invalid or []).count('OUTLINE_ON') == 1,
        path=metalic_rel, valid_keywords=valid, invalid_keywords=invalid)

    # material texture refs
    tex_refs = []
    unresolved_tex = []
    missing_tex = []
    tex_re = re.compile(r'm_Texture: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}')
    for p in mats:
        t = p.read_text(encoding='utf-8', errors='replace')
        rel = p.relative_to(project).as_posix()
        for m in tex_re.finditer(t):
            fid, g, ty = m.groups()
            if fid == '0':
                continue
            tex_refs.append((rel, fid, g))
            if g not in guids:
                if not g.startswith('0000000000000000'):
                    unresolved_tex.append((rel, fid, g))
            else:
                meta_rel = guids[g][0]
                asset_rel = meta_rel[:-len('.meta')]
                if not (project / asset_rel).exists():
                    missing_tex.append((rel, g, asset_rel))
    add('material_texture_refs',
        len(tex_refs) > 0 and not unresolved_tex and not missing_tex,
        nonnull_texture_refs=len(tex_refs), resolved=len(tex_refs) - len(unresolved_tex),
        unresolved=unresolved_tex[:10], missing_asset_files=missing_tex[:10])

    # UI material contracts
    heart_rel = 'Assets/Material/HeartObedience_Mat.mat'
    mult_rel = 'Assets/Material/MultiplyMaterial.mat'
    heart_t = (project / heart_rel).read_text(encoding='utf-8', errors='replace')
    mult_t = (project / mult_rel).read_text(encoding='utf-8', errors='replace')

    def mat_shader_guid(text):
        m = shader_ref_re.search(text)
        return m.group(2) if m else None

    heart_expected = current_guid_by_shader_name['UI/HeartSaturation']
    mult_expected = current_guid_by_shader_name['UI/Multiply']
    add('ui_material_contracts',
        mat_shader_guid(heart_t) == heart_expected
        and mat_shader_guid(mult_t) == mult_expected
        and re.search(r'^      _Saturation: ', heart_t, re.M) is not None,
        heart_shader_guid=mat_shader_guid(heart_t),
        heart_expected_guid=heart_expected,
        multiply_shader_guid=mat_shader_guid(mult_t),
        multiply_expected_guid=mult_expected,
        heart_material_has_saturation=re.search(r'^      _Saturation: ', heart_t, re.M) is not None)

    # ---- 8. scene prune + full YAML GUID reference scan -------------------
    scene_meta = manifest['scene_patch']
    scene_p = project / scene_meta['target']
    scene_bytes = scene_p.read_bytes()
    scene_sha = L.sha256_bytes(scene_bytes)
    scene_text = scene_bytes.decode('utf-8')
    scene_analysis = L.analyze_unresolved_scene_components(scene_text, guids)
    exact_scene = scene_sha == scene_meta['expected_after_sha256']
    norm_after = L.normalized_scene_sha256(scene_text)
    expected_norm = scene_meta.get('expected_after_normalized_sha256')
    normalized_match = bool(expected_norm) and norm_after == expected_norm
    docs_gone = (L.find_doc(scene_text, '1108') is None and L.find_doc(scene_text, '1388') is None
                 and 'component: {fileID: 1108}' not in scene_text
                 and 'component: {fileID: 1388}' not in scene_text)
    original_script_guids = sorted({u['script_guid'] for u in scene_meta.get('unresolved_components', [])})
    scripts_resolved_now = {g: guids.get(g, []) for g in original_script_guids}
    reexport_pruned = normalized_match and len(scene_analysis) == 0 and docs_gone
    recovered_scripts_kept = (not exact_scene and len(scene_analysis) == 0
                              and all(scripts_resolved_now.values()))
    add('massage_room_scene_patch',
        (exact_scene and len(scene_analysis) == 0 and docs_gone)
        or reexport_pruned or recovered_scripts_kept,
        path=scene_meta['target'], sha256=scene_sha, bytes=len(scene_bytes),
        matches_expected_after_sha256=exact_scene,
        normalized_after_sha256=norm_after,
        matches_expected_after_normalized_sha256=normalized_match,
        baseline_sha256=scene_meta['baseline_sha256'],
        unresolved_monobehaviours=len(scene_analysis),
        removed_component_docs_gone=docs_gone,
        original_unresolved_script_guids=original_script_guids,
        scripts_resolved_now=scripts_resolved_now,
        reexport_pruned=reexport_pruned,
        recovered_scripts_kept=recovered_scripts_kept)

    total_refs, unresolved_refs = L.scan_yaml_guid_refs(project, guids)
    add('yaml_guid_refs',
        len(unresolved_refs) == 0,
        total_project_guid_refs=total_refs, unresolved_count=len(unresolved_refs),
        unresolved_samples=unresolved_refs[:10])

    # ---- 9. UI reconstruction contract (body reconstructed, not recovered) --
    heart_shader = (project / 'Assets/Shader/UI_HeartSaturation.shader').read_text(encoding='utf-8', errors='replace')
    mult_shader = (project / 'Assets/Shader/UI_Multiply.shader').read_text(encoding='utf-8', errors='replace')

    def has_props(t, props):
        m = re.search(r'Properties\s*\{(.*?)\n\s*\}', t, re.S)
        body = m.group(1) if m else ''
        return all(re.search(r'(?m)^\s*(\[[^\]]+\]\s*)?' + re.escape(p) + r'\s*\(', body) for p in props)
    stencil_props = ['_StencilComp', '_Stencil', '_StencilOp', '_StencilWriteMask', '_StencilReadMask', '_ColorMask']
    heart_props_ok = has_props(heart_shader, ['_MainTex', '_Color', '_Saturation'] + stencil_props)
    mult_props_ok = has_props(mult_shader, ['_MainTex', '_Color'] + stencil_props) and '_Saturation' not in mult_shader
    heart_code_ok = ('float _Saturation;' in heart_shader and 'dot(color.rgb' in heart_shader
                     and 'Blend SrcAlpha OneMinusSrcAlpha' in heart_shader)
    mult_code_ok = 'Blend DstColor Zero' in mult_shader and '_Saturation' not in mult_shader
    add('ui_reconstructed_shader_contract',
        heart_props_ok and mult_props_ok and heart_code_ok and mult_code_ok,
        heart_props_ok=heart_props_ok, multiply_props_ok=mult_props_ok,
        heart_code_ok=heart_code_ok, multiply_code_ok=mult_code_ok,
        heart_has_saturation_uniform='float _Saturation;' in heart_shader,
        heart_uses_luma_weights=('dot(color.rgb' in heart_shader),
        multiply_blend=next((ln.strip() for ln in mult_shader.splitlines() if ln.strip().startswith('Blend ')), None),
        bodies_original_recovered=False,
        note='Property blocks preserved from stubs; bodies reconstructed from material/scene/script evidence. No original shader bytecode recovered.')

    # ---- 10. optional baseline diff (tree integrity) -----------------------
    if args.baseline_project:
        base = Path(args.baseline_project)

        def snap(root):
            d = {}
            for dp, _dn, fn in os.walk(root):
                for f in fn:
                    p = Path(dp) / f
                    d[p.relative_to(root).as_posix()] = L.sha256_file(p)
            return d
        before = snap(base)
        after = snap(project)
        added = sorted(set(after) - set(before))
        removed = sorted(set(before) - set(after))
        changed = sorted(k for k in set(before) & set(after) if before[k] != after[k])
        allowed_added = {f['target'] for f in manifest['files'] if f['target'] not in before}
        allowed_removed = {r['target'] for r in manifest['removed_files'] if r['target'] in before}
        allowed_changed = ({f['target'] for f in manifest['files'] if f['target'] in before}
                           | {scene_meta['target']})
        unexpected_added = sorted(set(added) - allowed_added)
        unexpected_removed = sorted(set(removed) - allowed_removed)
        unexpected_changed = sorted(set(changed) - allowed_changed)
        missing_planned_added = sorted(allowed_added - set(added))
        missing_planned_removed = sorted(allowed_removed - set(removed))
        missing_planned_changed = sorted(allowed_changed - set(changed))
        add('baseline_tree_diff',
            not unexpected_added and not unexpected_removed and not unexpected_changed
            and not missing_planned_added and not missing_planned_removed and not missing_planned_changed,
            added=len(added), removed=len(removed), changed=len(changed),
            unexpected_added=unexpected_added[:20],
            unexpected_removed=unexpected_removed[:20],
            unexpected_changed=unexpected_changed[:20],
            missing_planned_added=missing_planned_added[:20],
            missing_planned_removed=missing_planned_removed[:20],
            missing_planned_changed=missing_planned_changed[:20])

    ok = all(c['ok'] for c in checks)
    report = {
        'schema': 'tam05-verify/2',
        'project': str(project),
        'guid_mode': guid_mode,
        'ok': ok,
        'checks': checks,
        'counts': {
            'materials': len(mats),
            'shader_assets_Assets_Shader': len(shader_dir_shaders) + len(shader_dir_graphs),
            'overlay_files': len(manifest['files']),
        },
    }
    for c in checks:
        print(('[PASS] ' if c['ok'] else '[FAIL] ') + c['name'] + ' ' + json.dumps(c['details'], sort_keys=True))
    print('VERIFY', 'PASS' if ok else 'FAIL', f'({sum(c["ok"] for c in checks)}/{len(checks)} checks)', 'guid_mode=' + guid_mode)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2, sort_keys=False) + '\n', encoding='utf-8')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
