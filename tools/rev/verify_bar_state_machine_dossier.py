#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the p40 bar state machine function dossier against repo data and the shipping exe.

Usage:
  python tools/rev/verify_bar_state_machine_dossier.py \
      [--repo .] [--exe <shipping exe>] [--probe <p40_state_probe.json>]

Checks:
  * analysis/rev/bar_state_machine_functions.json schema, provenance and coverage (T01-T29, G01-G13, Q1-Q8).
  * analysis/gameplay/state_machine.json invariants required by
    tests/gameplay/test_main_game_session_evidence.cpp (22 states, 42 transitions, legacy confidence
    distribution 31/5/6, pinned state/transition keys, clean_room.ios_port_used == false).
  * event_script_digest entries against analysis/gameplay/event_scripts_decoded.json (command counts).
  * native function anchors (VA prefix32 sha256) against the shipping exe when present.
  * no original game binaries/audio/media are committed under analysis/rev, docs/rev, tools/rev.
"""
import argparse
import hashlib
import json
import os
import re
import sys

FORBIDDEN_EXT = {'.exe', '.dll', '.pdb', '.pak', '.ucas', '.utoc', '.wav', '.wem', '.ogg', '.mp3', '.mp4',
                 '.uasset', '.umap', '.usmap', '.bin', '.so', '.prx'}
STATE_PINNED_KEYS = ['id', 'asset', 'class_path', 'index', 'phase', 'terminal', 'blocks_game_menu',
                     'status_check_phase', 'owned_tags', 'cdo_properties']
TRANSITION_PINNED_KEYS = ['id', 'scope', 'from', 'to', 'trigger', 'mechanism', 'condition', 'evidence',
                          'confidence']
T_IDS = ['T%02d' % i for i in range(1, 30)]
G_IDS = ['G%02d' % i for i in range(1, 14)]
Q_IDS = ['Q%d' % i for i in range(1, 9)]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


class Verifier:
    def __init__(self):
        self.failures = []
        self.checks = 0

    def check(self, cond, msg):
        self.checks += 1
        if not cond:
            self.failures.append(msg)
        return bool(cond)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    ap.add_argument('--exe', default=r'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe')
    ap.add_argument('--probe', default=None, help='optional path to p40_state_probe.json to verify kismet citations')
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)
    v = Verifier()

    dossier_path = os.path.join(repo, 'analysis', 'rev', 'bar_state_machine_functions.json')
    sm_path = os.path.join(repo, 'analysis', 'gameplay', 'state_machine.json')
    scripts_path = os.path.join(repo, 'analysis', 'gameplay', 'event_scripts_decoded.json')
    dossier = json.load(open(dossier_path, encoding='utf-8'))
    sm = json.load(open(sm_path, encoding='utf-8'))
    scripts = json.load(open(scripts_path, encoding='utf-8'))

    # ---- dossier header / provenance
    v.check(dossier.get('schema') == 'dgps4.bar_state_machine_functions/1', 'dossier schema mismatch')
    v.check(dossier.get('task') == 'p40', 'dossier task must be p40')
    prov = dossier.get('provenance', {})
    v.check(prov.get('ios_port_used') is False, 'provenance.ios_port_used must be false')
    v.check(prov.get('original_game_files_committed') is False, 'original_game_files_committed must be false')
    exe_path = args.exe
    exe_ok = os.path.isfile(exe_path)
    if exe_ok:
        exe = prov.get('shipping_exe', {})
        v.check(os.path.getsize(exe_path) == exe.get('size'), 'exe size mismatch')
        v.check(sha256_file(exe_path) == exe.get('sha256'), 'exe sha256 mismatch')
    else:
        print('[warn] shipping exe not found at %s; skipping exe anchor checks' % exe_path)

    scripts_sha = sha256_file(scripts_path)
    v.check(prov.get('event_scripts_decoded', {}).get('sha256') == scripts_sha,
            'event_scripts_decoded sha256 mismatch')
    v.check(prov.get('event_scripts_decoded', {}).get('assets') == len(scripts['assets']),
            'event script asset count mismatch')
    total_exports = sum(len(a['exports']) for a in scripts['assets'])
    v.check(prov.get('event_scripts_decoded', {}).get('exports') == total_exports,
            'event script export count mismatch')

    # ---- state_machine.json invariants (pinned by test_main_game_session_evidence.cpp)
    v.check(len(sm['states']) == 22, 'state_machine states != 22')
    v.check(len(sm['transitions']) == 42, 'state_machine transitions != 42')
    v.check(len(sm.get('open_questions', [])) == 8, 'state_machine open_questions != 8')
    v.check(sm.get('clean_room', {}).get('ios_port_used') is False, 'state_machine clean_room.ios_port_used must be false')
    for i, s in enumerate(sm['states']):
        for k in STATE_PINNED_KEYS:
            if not v.check(k in s, 'state[%d] missing pinned key %s' % (i, k)):
                break
    conf_counts = {'confirmed': 0, 'mixed': 0, 'hypothesized': 0}
    other_conf = []
    for i, t in enumerate(sm['transitions']):
        for k in TRANSITION_PINNED_KEYS:
            v.check(k in t, 'transition[%d] missing pinned key %s' % (i, k))
        c = t.get('confidence', '')
        if c == 'confirmed':
            conf_counts['confirmed'] += 1
        elif c == 'hypothesized':
            conf_counts['hypothesized'] += 1
        elif 'confirmed' in c and 'hypothesized' in c:
            conf_counts['mixed'] += 1
        else:
            other_conf.append(t.get('id'))
    v.check(conf_counts == {'confirmed': 31, 'mixed': 5, 'hypothesized': 6},
            'legacy confidence distribution changed: %r' % conf_counts)
    v.check(not other_conf, 'unclassified transition confidence: %r' % other_conf)
    sm_t_ids = [t['id'] for t in sm['transitions']]
    v.check(sm_t_ids == T_IDS + G_IDS, 'state_machine transition id order changed')

    # ---- dossier coverage: transitions
    td = dossier.get('transition_dossiers', [])
    v.check([x['id'] for x in td] == sm_t_ids, 'dossier transition ids/order != state_machine')
    by_id = {x['id']: x for x in td}
    sm_by_id = {x['id']: x for x in sm['transitions']}
    for tid in T_IDS + G_IDS:
        e = by_id.get(tid)
        if not v.check(e is not None, 'missing dossier transition ' + tid):
            continue
        s = sm_by_id[tid]
        v.check(e['from'] == s['from'] and e['to'] == s['to'], '%s from/to differs from state_machine' % tid)
        v.check(e['legacy_confidence'] == s['confidence'], '%s legacy_confidence differs from state_machine' % tid)
        v.check(bool(e.get('kismet_cites')), '%s has no kismet citations' % tid)
        v.check(bool(e.get('native_refs')), '%s has no native refs' % tid)
        v.check(bool(e.get('vectors')), '%s has no deterministic vector' % tid)
        v.check(bool(e.get('p40_status')), '%s has no p40_status' % tid)
        # every vector expected_next must be present in the transition to / admit terminal wording or blocker
        for vec in e.get('vectors', []):
            ok = (e['to'] in vec.get('expected_next', '') or vec.get('expected_next', '').startswith(e['to'].split(' ')[0])
                  or tid == 'T29')
            v.check(ok, '%s vector %s expected_next %r inconsistent with to=%r' % (tid, vec.get('id'), vec.get('expected_next'), e['to']))
    # transition IDs each T has >=1 vector and each G has >=1 vector
    vec_ids = {x['id'] for x in dossier.get('vectors', [])}
    for tid in T_IDS + G_IDS:
        v.check(any(vid == 'V-' + tid or vid.startswith('V-' + tid + 'b') for vid in vec_ids),
                'missing vector for ' + tid)
    # T29 must carry explicit blocker
    v.check(bool(by_id['T29'].get('blocker')), 'T29 must declare explicit blocker')

    # ---- questions
    qs = dossier.get('questions', {})
    v.check(list(qs.keys()) == Q_IDS, 'questions keys/order != Q1..Q8')
    for qid in Q_IDS:
        q = qs.get(qid, {})
        v.check(bool(q.get('answer')), qid + ' missing answer')
        v.check(bool(q.get('evidence')), qid + ' missing evidence')
        v.check(bool(q.get('native_refs')), qid + ' missing native_refs')
        v.check(bool(q.get('status')), qid + ' missing status')
        v.check(len(q.get('answer', '')) > 200, qid + ' answer suspiciously short')

    # ---- confidence summary self-consistency
    cs = dossier.get('confidence_summary', {})
    v.check(cs.get('transitions_total') == 42, 'dossier confidence_summary.transitions_total != 42')
    v.check(cs.get('legacy_state_machine_confidence_preserved') is True,
            'dossier must state legacy confidence preserved')
    v.check(cs.get('vectors') == len(dossier.get('vectors', [])), 'dossier vectors count mismatch')
    v.check(cs.get('native_functions') == len(dossier.get('native_functions', [])),
            'dossier native_functions count mismatch')
    v.check(cs.get('event_scripts_digested') == sum(1 for e in dossier.get('event_script_digest', []) if e.get('found', True)),
            'dossier event_scripts_digested mismatch')

    # ---- p40_status groups must partition every transition exactly once and match its status
    p40_groups = cs.get('p40_status', {})
    group_keys = ['confirmed_or_resolved', 'partial_or_blocker', 'hypothesized_or_unobserved']
    groups = {k: p40_groups.get(k, []) for k in group_keys}
    flat_status_ids = [tid for k in group_keys for tid in groups[k]]
    v.check(sorted(flat_status_ids) == sorted(T_IDS + G_IDS),
            'p40_status groups must partition T01..T29,G01..G13 (got %d ids)' % len(flat_status_ids))
    v.check(len(flat_status_ids) == len(set(flat_status_ids)), 'p40_status groups contain duplicate ids')
    for tid in T_IDS + G_IDS:
        e = by_id.get(tid)
        if e is None:
            continue
        st = e.get('p40_status', '')
        if tid in groups['confirmed_or_resolved']:
            v.check(st == 'confirmed', '%s in confirmed_or_resolved but p40_status=%r' % (tid, st))
        elif tid in groups['partial_or_blocker']:
            v.check(bool(e.get('blocker')), '%s in partial_or_blocker lacks blocker' % tid)
        elif tid in groups['hypothesized_or_unobserved']:
            v.check('unobserved' in st.lower() or 'hypothesized' in st.lower(),
                    '%s in hypothesized_or_unobserved but p40_status=%r' % (tid, st))

    # ---- event script digest vs decoded json
    by_path = {a['event_script_relative_path']: a for a in scripts['assets']}
    for entry in dossier.get('event_script_digest', []):
        v.check(entry.get('found', True) is not False, 'missing event script %r' % entry.get('script'))
        a = by_path.get(entry.get('script'))
        if not v.check(a is not None, 'event script not in decoded json: %r' % entry.get('script')):
            continue
        exp_cmds = 0
        exp_by_idx = {e['export_index']: e for e in a['exports']}
        for idx in a['execution_order_export_indices']:
            e = exp_by_idx.get(idx)
            if e is not None and e['class_name'] != 'CBS_Command_Comment':
                exp_cmds += 1
        v.check(entry.get('command_count') == exp_cmds,
                'event script %s command_count %r != %d' % (entry.get('script'), entry.get('command_count'), exp_cmds))
        v.check(len(entry.get('commands', [])) == exp_cmds,
                'event script %s command list len mismatch' % entry.get('script'))

    # ---- native anchors vs exe
    nf_count = 0
    if exe_ok:
        try:
            import pefile
        except ImportError:
            print('[warn] pefile missing; cannot verify native anchors')
            pefile = None
        if pefile is not None:
            pe = pefile.PE(exe_path, fast_load=True)
            ib = pe.OPTIONAL_HEADER.ImageBase
            for fn in dossier.get('native_functions', []):
                nf_count += 1
                va = int(fn['va'], 16)
                data = pe.get_data(va - ib, 32)
                v.check(hashlib.sha256(data).hexdigest() == fn['prefix32_sha256'],
                        'native anchor sha mismatch at %s (%s)' % (fn['va'], fn['symbol']))
                v.check(data[:16].hex() == fn['first16_hex'],
                        'native anchor first16 mismatch at %s' % fn['va'])
            v.check(nf_count >= 25, 'expected >=25 native function anchors, got %d' % nf_count)

    # ---- optional probe citation verification (delegates same format as extract tool)
    if args.probe:
        probe = json.load(open(args.probe, encoding='utf-8'))
        assets = {}
        for a in probe.get('assets', []):
            if a.get('asset_path'):
                assets[a['asset_path'].split('/')[-1]] = a
        checked_cites = 0
        for x in td:
            for c in x.get('kismet_cites', []):
                parts = [p.strip() for p in c.split('|', 3)]
                v.check(len(parts) == 4, 'bad citation format: ' + c[:80])
                if len(parts) != 4:
                    continue
                asset, fn, off, expr = parts
                a = assets.get(asset)
                if not v.check(a is not None, 'citation asset not in probe: ' + asset):
                    continue
                ex = [e for e in a.get('exports', []) if e['name'] == fn and e.get('kismet')]
                if not v.check(bool(ex), 'citation function not in probe: %s | %s' % (asset, fn)):
                    continue
                lines = ['%s' % re.sub(r'\s+', ' ', re.match(r'([^@]+)@(\d+)\s+(.*)$', l).group(3).strip()) if re.match(r'([^@]+)@(\d+)\s+(.*)$', l) else '' for l in ex[0]['kismet']]
                offs = [re.match(r'([^@]+)@(\d+)\s+(.*)$', l).group(2) if re.match(r'([^@]+)@(\d+)\s+(.*)$', l) else '' for l in ex[0]['kismet']]
                match = any(o == off.lstrip('@') and (ln.startswith(expr) or expr.startswith(ln[:min(len(ln), 40)]))
                            for o, ln in zip(offs, lines))
                v.check(match, 'citation not found in probe: ' + c[:120])
                checked_cites += 1
        print('probe citations checked: %d' % checked_cites)

    # ---- forbidden files under deliverable dirs
    for d in ('analysis/rev', 'docs/rev', 'tools/rev'):
        base = os.path.join(repo, d)
        for root, _, files in os.walk(base):
            for fn in files:
                ext = os.path.splitext(fn)[1].lower()
                v.check(ext not in FORBIDDEN_EXT, 'forbidden binary extension in %s/%s' % (d, fn))

    print('checks: %d, failures: %d, native_functions: %d, vectors: %d, event_scripts: %d' % (
        v.checks, len(v.failures), len(dossier.get('native_functions', [])), len(dossier.get('vectors', [])),
        len(dossier.get('event_script_digest', []))))
    if v.failures:
        for f in v.failures[:40]:
            print('FAIL:', f)
        return 1
    print('PASS: p40 bar state machine dossier verified')
    return 0


if __name__ == '__main__':
    sys.exit(main())
