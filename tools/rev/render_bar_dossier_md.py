#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render docs/rev/bar_state_machine_dossier.md from analysis/rev/bar_state_machine_functions.json."""
import json
import os
import sys


def esc(s):
    return str(s).replace('|', '\\|').replace('\r', ' ').replace('\n', ' ')


def main():
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    src = os.path.join(repo, 'analysis', 'rev', 'bar_state_machine_functions.json')
    dst = os.path.join(repo, 'docs', 'rev', 'bar_state_machine_dossier.md')
    d = json.load(open(src, encoding='utf-8'))
    out = []
    A = out.append
    A('# p40 — Bar state machine function dossier (T01–T29, Q1–Q8)')
    A('')
    A('Generated deterministically from `analysis/rev/bar_state_machine_functions.json` by')
    A('`tools/rev/render_bar_dossier_md.py`. All addresses are shipping-exe VAs; all Kismet')
    A('citations are expression offsets (`@N`) in the named cooked package (fresh 41-package')
    A('probe, loaded 41 / failed 0). No original game files are committed.')
    A('')
    A('## Provenance')
    A('')
    p = d['provenance']
    A('- Task: **%s** — %s' % (d['task'], d['title']))
    A('- Generated: %s' % d['generated_at'])
    A('- Shipping exe: `%s` (%d bytes, sha256 `%s`)' % (p['shipping_exe']['path'], p['shipping_exe']['size'], p['shipping_exe']['sha256']))
    A('- State probe: `%s` schema `%s` tool `%s` cue4parse `%s`, requested/loaded/failed = %s/%s/%s' % (
        p['state_probe']['file'], p['state_probe']['schema'], p['state_probe']['tool'], p['state_probe']['cue4parse_version'],
        p['state_probe']['requested_count'], p['state_probe']['loaded_count'], p['state_probe']['failed_count']))
    A('- Extra UINav probe: requested/loaded/failed = %s/%s/%s (WB_UINavButton_Text, WB_UINavButton_NoImage, WB_Title, WB_GameMenu_OpenButton, WB_GameMenu_SoulButton loaded; WB_SettingMenu not found)' % (
        p['uinav_probe']['requested_count'], p['uinav_probe']['loaded_count'], p['uinav_probe']['failed_count']))
    A('- Event scripts: `%s` sha256 `%s` (%d assets, %d exports)' % (
        p['event_scripts_decoded']['file'], p['event_scripts_decoded']['sha256'], p['event_scripts_decoded']['assets'], p['event_scripts_decoded']['exports']))
    A('- State machine JSON: `%s` (%d states, %d transitions)' % (
        p['state_machine']['file'], p['state_machine']['states'], p['state_machine']['transitions']))
    A('- Tools: Python %s, pefile %s, capstone %s, state_probe %s' % (
        p['tools']['python'], p['tools']['pefile'], p['tools']['capstone'], p['tools']['state_probe_tool']))
    A('- `ios_port_used`: false; original game files committed: false')
    A('')
    A(d['methodology'])
    A('')
    A('## Summary of results')
    A('')
    cs = d['confidence_summary']
    A('- Transitions in dossier: **%d** (main game T01–T29: %d, global G01–G13: %d)' % (cs['transitions_total'], cs['main_game'], cs['global']))
    A('- p40 confirmed/resolved transitions: %s' % ', '.join(cs['p40_status']['confirmed_or_resolved']))
    A('- p40 partial/blocker transitions: %s' % (', '.join(cs['p40_status']['partial_or_blocker']) or '(none)'))
    A('- p40 hypothesized/unobserved: %s' % (', '.join(cs['p40_status']['hypothesized_or_unobserved']) or '(none)'))
    A('- Questions resolved: %s; partial: %s' % (', '.join(cs['questions_resolved']), ', '.join(cs['questions_partial']) or '(none)'))
    A('- Native function anchors (sha256-verified prefixes): **%d**; deterministic vectors: **%d**; event scripts digested: **%d**; blockers: **%d**' % (
        cs['native_functions'], cs['vectors'], cs['event_scripts_digested'], cs['blockers']))
    A('- Legacy `state_machine.json` confidence distribution preserved (31 confirmed / 5 mixed / 6 hypothesized) because `tests/gameplay/test_main_game_session_evidence.cpp` pins those fields; p40 corrections live in `p40_*`/`p40_validation` keys and this dossier.')
    A('')
    A('## Native functions (shipping exe)')
    A('')
    A('| # | Symbol (recovered) | VA | Confidence |')
    A('|---|---|---|---|')
    for i, fn in enumerate(d['native_functions'], 1):
        A('| %d | %s | `%s` | %s |' % (i, esc(fn['symbol']), fn['va'], esc(fn['confidence'])))
    A('')
    A('### Pseudocode and evidence')
    A('')
    for i, fn in enumerate(d['native_functions'], 1):
        A('#### %d. `%s` — `%s`' % (i, fn['va'], esc(fn['symbol'])))
        A('')
        A('- Confidence: %s' % esc(fn['confidence']))
        A('- Anchor: prefix32 sha256 `%s`, first16 `%s`' % (fn['prefix32_sha256'], fn['first16_hex']))
        if fn.get('callers'):
            A('- Callers/trigger: %s' % '; '.join(esc(x) for x in fn['callers']))
        if fn.get('references'):
            A('- References: %s' % '; '.join(esc(x) for x in fn['references']))
        A('')
        A('```text')
        for line in fn['pseudocode']:
            A(line)
        A('```')
        if fn.get('notes'):
            A('')
            A('Note: %s' % fn['notes'])
        A('')
    A('## Transition dossiers (T01–T29, G01–G13)')
    A('')
    A('Every entry carries: legacy trigger/condition/evidence (unchanged in state_machine.json),')
    A('p40 status, deterministic Kismet citations at expression offsets, native VA references, and')
    A('input→next-state vectors. `p40_status` supersedes the legacy confidence label without')
    A('mutating the pinned legacy field.')
    A('')
    A('| ID | From | To | Mechanism | Legacy conf | p40 status | Cites | Native refs | Vectors |')
    A('|---|---|---|---|---|---|---|---|---|')
    for t in d['transition_dossiers']:
        A('| %s | %s | %s | %s | %s | %s | %d | %d | %d |' % (
            t['id'], esc(t['from']), esc(t['to']), esc(t['mechanism']), esc(t['legacy_confidence']),
            esc(t['p40_status']), len(t['kismet_cites']), len(t['native_refs']), len(t['vectors'])))
    A('')
    for t in d['transition_dossiers']:
        A('### %s — %s → %s' % (t['id'], esc(t['from']), esc(t['to'])))
        A('')
        A('- Mechanism: %s' % esc(t['mechanism']))
        A('- Trigger: %s' % esc(t['trigger']))
        A('- Condition: %s' % esc(t['condition']))
        A('- Legacy confidence (pinned): `%s`' % esc(t['legacy_confidence']))
        A('- **p40 status**: %s — %s' % (esc(t['p40_status']), esc(t['p40_status_note'])))
        if t.get('blocker'):
            A('- **Blocker**: %s' % esc(t['blocker']))
        A('- Legacy evidence:')
        for e in t.get('legacy_evidence', []):
            A('  - %s' % esc(e))
        A('- Kismet citations (asset | function | offset | expression):')
        for c in t.get('kismet_cites', []):
            A('  - `%s`' % c.replace('`', "'"))
        A('- Native refs: %s' % '; '.join(esc(x) for x in t.get('native_refs', [])))
        A('- Vectors:')
        for v in t.get('vectors', []):
            A('  - `%s` state=%s inputs=%s → expected=%s (%s)' % (
                v['id'], esc(v['state']), esc(json.dumps(v['inputs'], ensure_ascii=False)), esc(v['expected_next']), esc(v['rule'])))
        A('')
    A('## Deterministic vectors (all)')
    A('')
    A('| Vector | State | Inputs | Expected next | Rule |')
    A('|---|---|---|---|---|')
    for v in d['vectors']:
        A('| %s | %s | `%s` | %s | %s |' % (v['id'], esc(v['state']), esc(json.dumps(v['inputs'], ensure_ascii=False)), esc(v['expected_next']), esc(v['rule'])))
    A('')
    A('## Questions Q1–Q8')
    A('')
    for qid, q in d['questions'].items():
        A('### %s — %s' % (qid, q['status']))
        A('')
        A('**Question:** %s' % q['question'])
        A('')
        A('**Answer:** %s' % q['answer'])
        A('')
        A('**Evidence:**')
        for e in q['evidence']:
            A('- %s' % esc(e))
        A('')
        A('**Native refs:** %s' % ', '.join('`%s`' % x for x in q['native_refs']))
        A('')
        A('**Residual unknown:** %s' % q['residual_unknown'])
        A('')
    A('## Event script command digest (Q8)')
    A('')
    A('Complete per-script command lists are stored in `analysis/rev/bar_state_machine_functions.json#event_script_digest`.')
    A('')
    A('| Script | Commands | Key commands |')
    A('|---|---|---|')
    for e in d['event_script_digest']:
        if e.get('found') is False:
            A('| %s | MISSING | — |' % esc(e['script']))
            continue
        key = []
        for c in e['commands']:
            nm = c['name']
            if any(k in nm for k in ('StartMainGame', 'RestartMainGame', 'StartSearchMode', 'AchieveEnding', 'ShowEnding', 'HideEnding', 'RunScript', 'WaitEvent', 'Switch', 'Random', 'ChangeComicImage', 'WarpPlayer', 'AddCoinBattleWin')):
                if c.get('props'):
                    key.append('%s(%s)' % (nm, '; '.join(c['props'])[:70]))
                else:
                    key.append(nm)
        A('| %s | %d | %s |' % (esc(e['script']), e['command_count'], esc('; '.join(key[:5]) + (' ...' if len(key) > 5 else ''))))
    A('')
    A('## Blockers')
    A('')
    for b in d['blockers']:
        A('### %s (from %s)' % (b['id'], b['question']))
        A('')
        A(b['summary'])
        A('')
        A('- Evidence: %s' % '; '.join(esc(x) for x in b['evidence']))
        A('- Next probe: %s' % b['next_probe'])
        A('')
    A('## Verification')
    A('')
    A('```powershell')
    A('python tools/rev/verify_bar_state_machine_dossier.py --exe "<shipping exe>" --probe <p40_state_probe.json>')
    A('python tools/rev/extract_bar_kismet_cites.py --probe <p40_state_probe.json>')
    A('python tools/rev/disasm_bar_native_anchors.py --exe "<shipping exe>" --insns 0')
    A('python tools/rev/render_bar_dossier_md.py')
    A('```')
    A('')
    A('`verify_bar_state_machine_dossier.py` checks dossier coverage (42 transitions, 8 questions),')
    A('state_machine.json pinned invariants, event-script digest command counts, exe/anchor hashes,')
    A('and optional probe citations; the probe JSON itself is re-generated from originals with')
    A('`tools/gameplay/state_probe` and is not committed.')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print('wrote', dst, os.path.getsize(dst))


if __name__ == '__main__':
    main()
