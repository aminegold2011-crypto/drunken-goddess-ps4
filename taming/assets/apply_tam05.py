#!/usr/bin/env python3
"""Apply the tam05 text overlay to a prepared Taming Unity project.

Usage:
  python apply_tam05.py --project C:\\taming\\UnityProject            # dry-run plan
  python apply_tam05.py --project C:\\taming\\UnityProject --apply    # write changes
  python apply_tam05.py --project DIR --apply --json-out applied.json

Safety / portability:
  * Preflights every path before writing.  Any unexpected pre-image is a
    conflict and aborts with exit code 1 without touching the project.
  * File-mode overlay entries: replace a shader stub only when its bytes still
    equal the recorded stub sha256; create support files only when absent.
  * Material patches (6 SRP script material fileIDs, 1 TMP keyword move) are
    applied semantically in place so re-exported projects whose GUIDs were
    randomised keep their own GUIDs.  On the base export the resulting bytes
    equal the overlay files byte-for-byte.
  * The 3 TMP .shadergraph.meta files inherit the target project's stub
    .shader.meta GUID (materials reference that GUID), instead of forcing the
    base export's GUID.
  * New support .meta files carry fixed fresh GUIDs; the applier refuses if one
    collides with a different existing project asset.
  * MassageRoom.unity is pruned conditionally: a header-only unresolved
    MonoBehaviour is removed only when its script GUID resolves to no .meta in
    the project and its only reference is its GameObject's component list.  If
    a future export resolves the script, the component is kept.  If any
    serialized field or extra reference exists, abort without writing.
  * Running --apply a second time is a no-op (all actions unchanged/already
    removed/scene already patched).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import tam05_lib as L

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE / 'tam05_manifest.json'
DEFAULT_PROJECT = Path(r'C:\taming\UnityProject')
SRP_GRAPH_MAIN_FILEID = L.SRP_GRAPH_MAIN_FILEID
SHADER_REF_RE = re.compile(
    r'^  m_Shader: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: 3\}$', re.M)
GUID_LINE_RE = re.compile(r'^guid: ([0-9a-f]{32})$', re.M)


def load_manifest(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def parse_guid_from_meta_bytes(data: bytes):
    m = GUID_LINE_RE.search(data.decode('utf-8', errors='replace').replace('\r\n', '\n'))
    return m.group(1) if m else None


def build_plan(project: Path, manifest: dict, overlay_dir: Path):
    conflicts = []
    actions = []
    overlay_recs = manifest['files']

    # ---- 0. overlay integrity --------------------------------------------
    for rec in overlay_recs:
        tgt = rec['target']
        if tgt.startswith('/') or '..' in Path(tgt).parts:
            conflicts.append({'kind': 'manifest_path', 'target': tgt,
                              'reason': 'unsafe relative/absolute target path'})
            continue
        op = overlay_dir / tgt
        if not op.is_file():
            conflicts.append({'kind': 'overlay_missing', 'target': tgt,
                              'reason': 'missing overlay file'})
            continue
        data = op.read_bytes()
        if L.sha256_bytes(data) != rec['sha256'] or len(data) != rec['bytes']:
            conflicts.append({'kind': 'overlay_corrupt', 'target': tgt,
                              'reason': f"overlay sha/bytes mismatch (got {L.sha256_bytes(data)} "
                                        f"{len(data)}B, manifest {rec['sha256']} {rec['bytes']}B)"})

    guids_before = L.scan_project_guids(project)

    # ---- 1. resolve target GUIDs for the 3 SRP shadergraphs --------------
    # base stub guid -> actual target project guid; graph target -> metadata
    graph_guid_map = {}          # base_graph_guid -> project_graph_guid
    graph_meta_info = {}         # graph meta target path -> {desired_guid, ...}
    for rec in overlay_recs:
        if rec.get('apply_mode') != 'guid_preserving_meta':
            continue
        meta_rel = rec['target']
        graph_rel = meta_rel[:-len('.meta')]
        base_guid = rec.get('provenance', {}).get('preserved_project_guid')
        old_meta_rel = None
        for rem in manifest['removed_files']:
            if rem.get('replaced_by') == graph_rel and rem['target'].endswith('.shader.meta'):
                old_meta_rel = rem['target']
                break
        meta_p = project / meta_rel
        old_meta_p = project / old_meta_rel if old_meta_rel else None
        desired_guid = None
        guid_source = None
        if meta_p.is_file():
            desired_guid = parse_guid_from_meta_bytes(meta_p.read_bytes())
            guid_source = 'existing .shadergraph.meta'
        elif old_meta_p is not None and old_meta_p.is_file():
            desired_guid = parse_guid_from_meta_bytes(old_meta_p.read_bytes())
            guid_source = 'stub .shader.meta'
        elif base_guid:
            desired_guid = base_guid
            guid_source = 'manifest base guid'
        if not desired_guid:
            conflicts.append({'kind': 'graph_meta_guid', 'target': meta_rel,
                              'reason': 'cannot determine project stub GUID for shadergraph meta'})
            continue
        # collision check: desired GUID may belong to the old stub meta we are
        # replacing, or to the existing graph meta; any other owner is a conflict.
        owners = guids_before.get(desired_guid, [])
        allowed_owners = {meta_rel} | ({old_meta_rel} if old_meta_rel else set())
        other_owners = [o for o in owners if o not in allowed_owners]
        if other_owners:
            conflicts.append({'kind': 'graph_meta_guid_collision', 'target': meta_rel,
                              'reason': f'guid {desired_guid} already used by {other_owners}'})
            continue
        overlay_meta = (overlay_dir / meta_rel).read_text(encoding='utf-8')
        overlay_guid = parse_guid_from_meta_bytes(overlay_meta.encode('utf-8'))
        desired_meta = GUID_LINE_RE.sub('guid: ' + desired_guid, overlay_meta, count=1)
        if not GUID_LINE_RE.search(desired_meta) or desired_meta == overlay_meta and desired_guid != overlay_guid:
            conflicts.append({'kind': 'graph_meta_rewrite', 'target': meta_rel,
                              'reason': 'failed to rewrite guid line in overlay graph meta'})
            continue
        graph_meta_info[meta_rel] = {
            'desired_bytes': desired_meta.encode('utf-8'),
            'desired_guid': desired_guid,
            'overlay_guid': overlay_guid,
            'guid_source': guid_source,
            'graph_rel': graph_rel,
        }
        if base_guid:
            graph_guid_map[base_guid] = desired_guid

    # ---- 2. removals (3 stub .shader + 3 .shader.meta) -------------------
    for rem in manifest['removed_files']:
        tgt = rem['target']
        if tgt.startswith('/') or '..' in Path(tgt).parts:
            conflicts.append({'kind': 'manifest_path', 'target': tgt, 'reason': 'unsafe path'})
            continue
        p = project / tgt
        if not p.exists():
            actions.append({'kind': 'already_removed', 'target': tgt})
            continue
        cur = L.sha256_file(p)
        if cur == rem['sha256']:
            actions.append({'kind': 'remove', 'target': tgt, 'before_sha256': cur})
            continue
        # Portable removal for the 3 stub .shader.meta files replaced by
        # .shadergraph: a re-export randomises the GUID (and timeCreated) so
        # bytes differ.  Accept removal only if this is still a ShaderImporter
        # meta whose GUID is exactly the one being carried into the replacement
        # .shadergraph.meta.
        portable_ok = False
        if tgt.endswith('.shader.meta') and rem.get('replaced_by'):
            gm = graph_meta_info.get(rem['replaced_by'] + '.meta')
            if gm:
                raw_meta = p.read_bytes()
                cur_guid = parse_guid_from_meta_bytes(raw_meta)
                txt = raw_meta.decode('utf-8', errors='replace')
                if (cur_guid and cur_guid == gm['desired_guid']
                        and 'fileFormatVersion: 2' in txt and 'ShaderImporter:' in txt):
                    portable_ok = True
        if portable_ok:
            actions.append({'kind': 'remove', 'target': tgt, 'before_sha256': cur,
                            'portable_guid_meta': True})
        else:
            conflicts.append({'kind': 'conflict_remove', 'target': tgt,
                              'reason': f'expected removed file {rem["sha256"]}, found {cur}'})

    # ---- 3. graph metas (GUID-preserving) --------------------------------
    handled_targets = set()
    for meta_rel, info in graph_meta_info.items():
        handled_targets.add(meta_rel)
        p = project / meta_rel
        desired = info['desired_bytes']
        if p.exists():
            cur = p.read_bytes()
            if cur == desired:
                actions.append({'kind': 'unchanged', 'target': meta_rel,
                                'sha256': L.sha256_bytes(cur), 'apply_mode': 'guid_preserving_meta'})
            else:
                conflicts.append({'kind': 'conflict_write', 'target': meta_rel,
                                  'reason': f'unexpected existing graph meta sha {L.sha256_bytes(cur)}; '
                                            f'desired {L.sha256_bytes(desired)}'})
        else:
            actions.append({
                'kind': 'create', 'target': meta_rel,
                'after_sha256': L.sha256_bytes(desired),
                'apply_mode': 'guid_preserving_meta',
                'project_guid': info['desired_guid'],
                'guid_source': info['guid_source'],
                '_new_bytes': desired,
            })

    # ---- 4. file-mode overlay entries ------------------------------------
    for rec in overlay_recs:
        tgt = rec['target']
        mode = rec.get('apply_mode', 'file')
        if mode == 'guid_preserving_meta':
            if tgt not in handled_targets and tgt not in {m for m in graph_meta_info}:
                # conflict already recorded during graph meta resolution
                pass
            continue
        if mode == 'semantic_material_patch':
            continue
        if tgt.startswith('/') or '..' in Path(tgt).parts:
            continue  # already reported
        overlay_p = overlay_dir / tgt
        if not overlay_p.is_file():
            continue  # already reported
        desired = overlay_p.read_bytes()
        p = project / tgt
        if p.exists():
            cur = L.sha256_file(p)
            if cur == rec['sha256']:
                actions.append({'kind': 'unchanged', 'target': tgt, 'sha256': cur})
            elif rec.get('preimage_sha256') and cur == rec['preimage_sha256']:
                actions.append({'kind': 'replace', 'target': tgt, 'before_sha256': cur,
                                'after_sha256': rec['sha256']})
            else:
                conflicts.append({'kind': 'conflict_write', 'target': tgt,
                                  'reason': f'unexpected pre-image {cur}; expected '
                                            f'{rec.get("preimage_sha256")} or already {rec["sha256"]}'})
        else:
            # new support meta: ensure its fixed fresh GUID does not collide
            if tgt.endswith('.meta'):
                new_guid = parse_guid_from_meta_bytes(desired)
                owners = guids_before.get(new_guid, []) if new_guid else []
                if new_guid and owners:
                    conflicts.append({'kind': 'new_meta_guid_collision', 'target': tgt,
                                      'reason': f'support meta guid {new_guid} already used by {owners}'})
                    continue
            actions.append({'kind': 'create', 'target': tgt,
                            'after_sha256': rec['sha256'],
                            '_new_bytes': desired})

    # ---- 5. semantic material patches ------------------------------------
    material_actions = []
    for rec in overlay_recs:
        if rec.get('apply_mode') != 'semantic_material_patch':
            continue
        tgt = rec['target']
        p = project / tgt
        if not p.is_file():
            conflicts.append({'kind': 'material_missing', 'target': tgt,
                              'reason': 'patch target material not found'})
            continue
        raw = p.read_bytes()
        if L.sha256_bytes(raw) == rec['sha256']:
            # base export already-patched bytes; semantic check below confirms
            pass
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError as e:
            conflicts.append({'kind': 'material_decode', 'target': tgt, 'reason': str(e)})
            continue
        issue = rec['issue']
        if issue == 'MATERIAL_SHADERGRAPH_MAIN_FILEID':
            details = rec.get('provenance', {}).get('details', {})
            base_graph_guid = details.get('graph_guid')
            expected_guid = graph_guid_map.get(base_graph_guid, base_graph_guid)
            m = SHADER_REF_RE.search(text.replace('\r\n', '\n'))
            if not m:
                conflicts.append({'kind': 'material_shape', 'target': tgt,
                                  'reason': 'no parseable m_Shader line'})
                continue
            fid, guid = m.groups()
            if guid != expected_guid:
                conflicts.append({'kind': 'material_shader_guid', 'target': tgt,
                                  'reason': f'm_Shader guid {guid} != expected graph guid {expected_guid}'})
                continue
            if fid not in ('4800000', SRP_GRAPH_MAIN_FILEID):
                conflicts.append({'kind': 'material_shader_fileid', 'target': tgt,
                                  'reason': f'unexpected m_Shader fileID {fid}'})
                continue
        try:
            new_text, changed = L.patch_material_text(issue, text)
        except ValueError as e:
            conflicts.append({'kind': 'material_shape', 'target': tgt, 'reason': str(e)})
            continue
        if changed:
            new_bytes = new_text.encode('utf-8')
            # base-export invariant: semantic patch equals shipped overlay bytes
            if L.sha256_bytes(raw) == rec.get('preimage_sha256') and L.sha256_bytes(new_bytes) != rec['sha256']:
                conflicts.append({'kind': 'builder_mismatch', 'target': tgt,
                                  'reason': 'semantic patch differs from base overlay after bytes'})
                continue
            act = {'kind': 'replace', 'target': tgt, 'before_sha256': L.sha256_bytes(raw),
                   'after_sha256': L.sha256_bytes(new_bytes), 'apply_mode': 'semantic_material_patch',
                   'issue': issue, '_new_bytes': new_bytes}
            actions.append(act)
            material_actions.append(act)
        else:
            actions.append({'kind': 'unchanged', 'target': tgt, 'sha256': L.sha256_bytes(raw),
                            'apply_mode': 'semantic_material_patch', 'issue': issue})

    # ---- 6. scene patch (conditional prune) ------------------------------
    scene_meta = manifest['scene_patch']
    scene_rel = scene_meta['target']
    sp = project / scene_rel
    scene_action = {'kind': 'scene_unchanged', 'target': scene_rel}
    if not sp.is_file():
        conflicts.append({'kind': 'scene_missing', 'target': scene_rel, 'reason': 'scene file missing'})
    else:
        raw = sp.read_bytes()
        scene_sha = L.sha256_bytes(raw)
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError as e:
            conflicts.append({'kind': 'scene_decode', 'target': scene_rel, 'reason': str(e)})
            text = None
        if text is not None:
            guids = L.scan_project_guids(project)
            analysis = L.analyze_unresolved_scene_components(text, guids)
            norm_after = L.normalized_scene_sha256(text)
            expected_norm = scene_meta.get('expected_after_normalized_sha256')
            if (scene_sha == scene_meta['expected_after_sha256']
                    or (expected_norm and norm_after == expected_norm)) and not analysis:
                scene_action = {'kind': 'scene_unchanged', 'target': scene_rel,
                                'sha256': scene_sha, 'already_patched': True}
            elif not analysis:
                scene_action = {'kind': 'scene_unchanged', 'target': scene_rel,
                                'sha256': scene_sha, 'unresolved_components': 0,
                                'note': 'no unresolved MonoBehaviour docs (scripts resolved or already pruned); '
                                        'scene left unchanged'}
            else:
                prune = L.prune_unresolved_scene_components(text, guids)
                if prune['conflicts']:
                    conflicts.append({'kind': 'conflict_scene', 'target': scene_rel,
                                      'reason': 'unresolved MonoBehaviour has serialized fields or extra references',
                                      'components': prune['conflicts']})
                    scene_action = {'kind': 'scene_conflict', 'target': scene_rel}
                else:
                    new_text = prune['new_text']
                    scene_action = {
                        'kind': 'scene_prune',
                        'target': scene_rel,
                        'before_sha256': scene_sha,
                        'after_sha256': L.sha256_bytes(new_text.encode('utf-8')),
                        'after_normalized_sha256': L.normalized_scene_sha256(new_text),
                        'removed_components': [
                            {k: v for k, v in c.items() if k in (
                                'doc_fileID', 'script_guid', 'game_object_fileID',
                                'game_object_name', 'class_hint', 'removal_safe')}
                            for c in prune['removed']
                        ],
                        '_new_text': new_text,
                    }

    return {'actions': actions, 'conflicts': conflicts, 'scene_action': scene_action,
            'material_actions': len(material_actions), 'project_guids': len(guids_before)}


def summarize_plan(plan):
    from collections import Counter
    c = Counter(a['kind'] for a in plan['actions'])
    if plan['scene_action']['kind'] != 'scene_unchanged':
        c[plan['scene_action']['kind']] += 1
    return dict(sorted(c.items()))


def execute_plan(project: Path, manifest: dict, overlay_dir: Path, plan: dict):
    removed = 0
    written = 0
    created = 0
    semantic = 0
    for act in plan['actions']:
        if act['kind'] == 'remove':
            (project / act['target']).unlink()
            removed += 1
        elif act['kind'] in ('replace', 'create'):
            dst = project / act['target']
            data = act.get('_new_bytes')
            if data is None:
                data = (overlay_dir / act['target']).read_bytes()
            if L.sha256_bytes(data) != act['after_sha256']:
                raise RuntimeError(f'planned bytes hash mismatch for {act["target"]}')
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            written += 1
            if act['kind'] == 'create':
                created += 1
            if act.get('apply_mode') == 'semantic_material_patch':
                semantic += 1
    scene_written = False
    if plan['scene_action']['kind'] == 'scene_prune':
        act = plan['scene_action']
        dst = project / act['target']
        new_bytes = act['_new_text'].encode('utf-8')
        if L.sha256_bytes(new_bytes) != act['after_sha256']:
            raise RuntimeError('scene prune output hash mismatch')
        dst.write_bytes(new_bytes)
        scene_written = True
    return {'removed': removed, 'written': written, 'created': created,
            'semantic_materials': semantic, 'scene_written': scene_written}


def strip_private(obj):
    if isinstance(obj, dict):
        return {k: strip_private(v) for k, v in obj.items() if not k.startswith('_')}
    if isinstance(obj, list):
        return [strip_private(v) for v in obj]
    return obj


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default=str(DEFAULT_PROJECT))
    ap.add_argument('--manifest', default=str(DEFAULT_MANIFEST))
    ap.add_argument('--overlay-dir', default=str(HERE / 'overlay'))
    ap.add_argument('--apply', action='store_true', help='write planned changes (default: dry-run)')
    ap.add_argument('--json-out', default=None)
    args = ap.parse_args(argv)

    project = Path(args.project)
    manifest = load_manifest(Path(args.manifest))
    overlay_dir = Path(args.overlay_dir)
    if not project.is_dir():
        print(f'error: project directory not found: {project}', file=sys.stderr)
        return 2
    plan = build_plan(project, manifest, overlay_dir)
    summary = summarize_plan(plan)
    result = {
        'project': str(project),
        'mode': 'apply' if args.apply else 'dry-run',
        'conflicts': strip_private(plan['conflicts']),
        'planned': summary,
        'scene_action': strip_private(plan['scene_action']),
    }
    if plan['conflicts']:
        result['applied'] = False
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(f'CONFLICTS: {len(plan["conflicts"])} (no files written)', file=sys.stderr)
        for c in plan['conflicts']:
            print(f"  {c.get('kind')}: {c.get('target')}: {c.get('reason')}", file=sys.stderr)
        return 1
    print('planned/current state:', json.dumps(summary, sort_keys=True))
    print('scene:', json.dumps(result['scene_action'], sort_keys=True))
    if args.apply:
        done = execute_plan(project, manifest, overlay_dir, plan)
        result['applied'] = True
        result['result'] = done
        print('applied:', json.dumps(done, sort_keys=True))
    else:
        result['applied'] = False
        print('dry-run only (pass --apply to write changes)')
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
