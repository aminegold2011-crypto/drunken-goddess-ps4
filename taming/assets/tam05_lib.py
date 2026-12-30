#!/usr/bin/env python3
"""Shared helpers for the tam05 overlay builder, applier and verifier.

Pure standard library, no Unity dependency.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

GUID_META_RE = re.compile(r'^guid: ([0-9a-f]{32})\s*$', re.M)
DOC_HEADER_RE = re.compile(rb'(?m)^--- !u!(\d+) &(-?\d+)\r?\n')
YAML_GUID_REF_RE = re.compile(r'\{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}')

MONOBEHAVIOUR_HEADER_KEYS = {
    'm_ObjectHideFlags',
    'm_CorrespondingSourceObject',
    'm_PrefabInstance',
    'm_PrefabAsset',
    'm_GameObject',
    'm_Enabled',
    'm_EditorHideFlags',
    'm_Script',
    'm_Name',
    'm_EditorClassIdentifier',
}

SRP_GRAPH_MAIN_FILEID = '-6465566751694194690'


def normalized_scene_sha256(text: str) -> str:
    """Hash scene text ignoring random GUID values and CRLF/LF differences.

    AssetRipper re-exports randomise every project GUID; tam05 overlay must be
    GUID-randomisation safe.  This digest lets a re-export scene be recognised
    as the same expected post-prune content.
    """
    import re as _re
    t = _re.sub(r'\b[0-9a-f]{32}\b', '<GUID>', text)
    t = t.replace('\r\n', '\n')
    return sha256_bytes(t.encode('utf-8'))


def patch_material_text(issue: str, text: str):
    """Semantic, GUID-randomisation-safe material patch.

    Returns (new_text, changed).  Raises ValueError on an unexpected shape.
    Preserves the file's own CRLF/LF style and all unrelated GUIDs.
    """
    eol = '\r\n' if '\r\n' in text else '\n'
    if issue == 'MATERIAL_KEYWORD_OUTLINE_ON':
        old_block = ('  m_ValidKeywords:' + eol +
                     '  - BEVEL_ON' + eol +
                     '  - GLOW_ON' + eol +
                     '  - OUTLINE_ON' + eol +
                     '  - UNDERLAY_ON' + eol +
                     '  m_InvalidKeywords: []' + eol)
        new_block = ('  m_ValidKeywords:' + eol +
                     '  - BEVEL_ON' + eol +
                     '  - GLOW_ON' + eol +
                     '  - UNDERLAY_ON' + eol +
                     '  m_InvalidKeywords:' + eol +
                     '  - OUTLINE_ON' + eol)
        if new_block in text:
            return text, False
        if old_block not in text:
            raise ValueError('unexpected TMP keyword block for MATERIAL_KEYWORD_OUTLINE_ON')
        return text.replace(old_block, new_block, 1), True
    if issue == 'MATERIAL_SHADERGRAPH_MAIN_FILEID':
        if re.search(r'^  m_Shader: \{fileID: ' + re.escape(SRP_GRAPH_MAIN_FILEID) +
                     r', guid: [0-9a-f]{32}, type: 3\}\r?$', text, re.M):
            return text, False
        pat = re.compile(r'^(  m_Shader: \{fileID: )4800000(, guid: [0-9a-f]{32}, type: 3\}\r?)$', re.M)
        matches = list(pat.finditer(text))
        if len(matches) != 1:
            raise ValueError('unexpected m_Shader line for MATERIAL_SHADERGRAPH_MAIN_FILEID')
        new_text = pat.sub(lambda m: m.group(1) + SRP_GRAPH_MAIN_FILEID + m.group(2), text, count=1)
        return new_text, True
    raise ValueError(f'unknown material issue {issue!r}')


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path | str) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def normalize_lf(b: bytes) -> bytes:
    return b.replace(b'\r\n', b'\n')


def parse_meta_guid(text: str):
    m = GUID_META_RE.search(text)
    return m.group(1) if m else None


def scan_project_guids(root: Path | str) -> dict[str, list[str]]:
    """Map every guid declared by a .meta under Assets/ (and Packages/ if present)."""
    root = Path(root)
    guids: dict[str, list[str]] = {}
    for base_name in ('Assets', 'Packages'):
        base = root / base_name
        if not base.is_dir():
            continue
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                if not f.endswith('.meta'):
                    continue
                p = Path(dp) / f
                try:
                    t = p.read_text(encoding='utf-8', errors='replace')[:4096]
                except OSError:
                    continue
                g = parse_meta_guid(t)
                if g:
                    rel = p.relative_to(root).as_posix()
                    guids.setdefault(g, []).append(rel)
    return guids


def iter_scene_docs(text: str):
    """Yield (start, end, class_id, doc_id, segment_text) for Unity YAML docs."""
    markers = list(DOC_HEADER_RE.finditer(text.encode('utf-8')))
    # Work on bytes offsets; decode segment back to text for parsing.
    raw = text.encode('utf-8')
    for i, m in enumerate(markers):
        start = m.start()
        end = markers[i + 1].start() if i + 1 < len(markers) else len(raw)
        seg = raw[start:end].decode('utf-8')
        yield start, end, m.group(1).decode(), m.group(2).decode(), seg


def find_doc(text: str, doc_id: str) -> str | None:
    for _s, _e, _cid, did, seg in iter_scene_docs(text):
        if did == doc_id:
            return seg
    return None


def analyze_unresolved_scene_components(scene_text: str, project_guids: dict[str, list[str]]):
    """Find MonoBehaviour docs whose m_Script GUID has no project .meta.

    Returns a list of dicts with safety analysis.  Only header-only components
    referenced exactly once by their own GameObject's m_Component list are
    ``removal_safe``.
    """
    out = []
    docs = list(iter_scene_docs(scene_text))
    refs_all = list(re.finditer(r'\{fileID: (-?\d+)\}', scene_text))
    for _start, _end, class_id, doc_id, seg in docs:
        if class_id != '114':
            continue
        sm = re.search(r'^  m_Script: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: 3\}\s*$', seg, re.M)
        if not sm:
            continue
        script_guid = sm.group(2)
        if script_guid in project_guids:
            continue
        # Parse component fields after the MonoBehaviour: header line.
        body_lines = seg.splitlines()
        keys = {}
        bad_lines = []
        for line in body_lines[2:]:
            if line == '':
                continue
            km = re.match(r'^  ([A-Za-z0-9_]+):(.*)$', line)
            if not km:
                bad_lines.append(line)
                continue
            key, val = km.group(1), km.group(2)
            # Header fields have a single-space value or are known reference keys.
            keys.setdefault(key, []).append(val.strip())
        extra_keys = sorted(k for k in keys if k not in MONOBEHAVIOUR_HEADER_KEYS)
        # Duplicate keys or non-empty m_Name/m_EditorClassIdentifier are serialized data.
        nonempty_meta = [
            k for k in ('m_Name', 'm_EditorClassIdentifier')
            if any(v != '' for v in keys.get(k, []))
        ]
        gm = re.search(r'^  m_GameObject: \{fileID: (-?\d+)\}\s*$', seg, re.M)
        go_id = gm.group(1) if gm else None
        go_name = None
        if go_id:
            go_seg = find_doc(scene_text, go_id)
            if go_seg and go_seg.startswith('--- !u!1 &' + go_id):
                nm = re.search(r'^  m_Name: (.*)$', go_seg, re.M)
                go_name = nm.group(1).strip() if nm else None
        refs_this = [m for m in refs_all if m.group(1) == doc_id]
        component_refs = [m for m in refs_this
                          if scene_text[max(0, m.start() - len('component: {')):m.start()] == 'component: {'
                          and scene_text[m.end():m.end() + 1] == '}']
        # count only references inside "- component: {fileID: id}" lines
        component_ref_lines = re.findall(
            r'^  - component: \{fileID: ' + re.escape(doc_id) + r'\}\r?$', scene_text, re.M)
        other_refs = len(refs_this) - len(component_ref_lines)
        removal_safe = (
            bool(go_id)
            and go_name is not None
            and go_seg is not None
            and go_seg.startswith('--- !u!1 &' + go_id)
            and not extra_keys
            and not nonempty_meta
            and not bad_lines
            and len(component_ref_lines) == 1
            and other_refs == 0
        )
        out.append({
            'doc_fileID': doc_id,
            'doc_type': 'MonoBehaviour',
            'script_guid': script_guid,
            'script_resolved_in_project': False,
            'game_object_fileID': go_id,
            'game_object_name': go_name,
            'serialized_fields': extra_keys,
            'nonempty_meta_fields': nonempty_meta,
            'bad_lines': bad_lines[:5],
            'component_ref_count': len(component_ref_lines),
            'other_ref_count': other_refs,
            'removal_safe': removal_safe,
        })
    return out


def prune_unresolved_scene_components(scene_text: str, project_guids: dict[str, list[str]]):
    """Remove only safe, unresolved, header-only MonoBehaviour docs + GO component links.

    Returns dict:
      new_text, removed (list of analysis dicts), skipped_resolved (0),
      conflicts (list of analysis dicts), unchanged.
    """
    analysis = analyze_unresolved_scene_components(scene_text, project_guids)
    if not analysis:
        return {'new_text': scene_text, 'removed': [], 'conflicts': [], 'unchanged': True}
    unsafe = [a for a in analysis if not a['removal_safe']]
    if unsafe:
        # Check whether any project script resolves? analyze only includes unresolved.
        return {'new_text': scene_text, 'removed': [], 'conflicts': unsafe, 'unchanged': True}
    new_text = scene_text
    for info in analysis:
        doc_id = info['doc_fileID']
        # Remove the document segment (from its '--- !u!' line to next doc/EOF).
        seg = find_doc(new_text, doc_id)
        if seg is None:
            raise RuntimeError(f'doc {doc_id} vanished during prune')
        if not re.match(r'^--- !u!114 &' + re.escape(doc_id) + r'\r?\n', seg):
            raise RuntimeError(f'doc {doc_id} is not a MonoBehaviour doc')
        new_text = new_text.replace(seg, '', 1)
        # Remove the "- component: {fileID: doc_id}" line from its GO.
        pat = re.compile(r'^  - component: \{fileID: ' + re.escape(doc_id) + r'\}\r?\n', re.M)
        matches = list(pat.finditer(new_text))
        if len(matches) != 1:
            raise RuntimeError(f'expected one component link for {doc_id}, found {len(matches)}')
        new_text = pat.sub('', new_text, count=1)
    return {'new_text': new_text, 'removed': analysis, 'conflicts': [], 'unchanged': False}


def scan_yaml_guid_refs(root: Path | str, guids: dict[str, list[str]] | None = None):
    """Scan YAML-ish text assets for {fileID: ..., guid: ..., type: ...} refs.

    Excludes .meta files and built-in guids (all-zero).  Returns (total, unresolved list).
    """
    root = Path(root)
    if guids is None:
        guids = scan_project_guids(root)
    exts = ('.unity', '.prefab', '.asset', '.mat', '.controller', '.anim', '.overrideController',
            '.spriteatlas', '.playable', '.physicsMaterial2D', '.physicMaterial', '.mixer')
    total = 0
    unresolved = []
    for dp, _dn, fn in os.walk(root / 'Assets'):
        for f in fn:
            if not f.endswith(exts):
                continue
            p = Path(dp) / f
            try:
                t = p.read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            for m in YAML_GUID_REF_RE.finditer(t):
                g = m.group(2)
                if g == '0000000000000000e000000000000000' or g == '0000000000000000f000000000000000':
                    continue
                total += 1
                if g not in guids:
                    ln = t.count('\n', 0, m.start()) + 1
                    unresolved.append({
                        'file': p.relative_to(root).as_posix(),
                        'line': ln,
                        'guid': g,
                        'fileID': m.group(1),
                        'type': m.group(3),
                        'text': t.splitlines()[ln - 1].strip()[:160],
                    })
    return total, unresolved
