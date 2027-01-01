#!/usr/bin/env python3
"""P05-C: deterministic original-vs-port menu/flow state & transition comparison.

Reads the pinned candidate flow bindings (agent-2/p95 @ 2c594d42 tree at
work/wt_par05), replays every bindings scenario and transition sequence with the
real host UI flow demo (dg_ui_real_flow_demo.exe, backend=quad, 960x540), audits
the committed original reference mapping/manifests (66 captures), the p18/p88
evidence pins, and asset/package coverage.  No original game media is copied or
committed; all outputs are JSON/text summaries plus SHA-256/short hash facts.

Run:
  python flow_state_compare.py [--workers 4]
Outputs (same directory as this script by default):
  final/flow_state_compare.json
  final/flow_state_compare_summary.txt
"""
import argparse
import concurrent.futures
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = r'C:\dgps4-a6\work\par05\build\bin\dg_ui_real_flow_demo.exe'
REPO = r'C:\dgps4-a6\work\wt_par05'
BUNDLE = 'C:/dgps4-a6/work/par05/p05c/bundle'
PAGES = 'C:/dgps4-a6/work/delivery_a6_final/extract/uroot/analysis/fonts/atlas'
FRAMES = r'C:\dgps4-a6\work\par05\port_frames_clean'
BASELINE_BINDINGS = os.path.join(REPO, 'analysis', 'ui', 'runtime', 'p18_flow_bindings.json')
PATCHED_BINDINGS = os.path.join(HERE, 'patched_bindings.json')
PATCHED_GEN_BINDINGS = os.path.join(HERE, 'patched_from_generator.json')
PATCH_FILE = os.path.join(HERE, 'p05c_flow_fix.patch')
GEN_SRC = os.path.join(REPO, 'tools', 'ui', 'build_p18_flow_bindings.py')
RUNTIME_SRC = os.path.join(REPO, 'src', 'ui', 'flow', 'ui_flow_runtime.cpp')
OUT_DIR = os.path.join(HERE, 'final')
TMP_DIR = os.path.join(HERE, 'final', 'tmp')
WIDTH = '960'
HEIGHT = '540'

OLD_TITLE_FNV = '0xCBEC7AA0624A2798'
NEW_TITLE_FNV = '0xC3521084E0878B53'
OLD_TITLE_PNG = '2e7a7306e8c348d8'

PINS = {
    'old_title_fnv': 'CBEC7AA0624A2798',
    'new_title_fnv': 'C3521084E0878B53',
    'old_title_png': '2e7a7306e8c348d8',
    'old_language_select_fnv': 'FD49106CA8BAF339',
    'new_language_select_fnv': 'F0ACCA55C75FF84C',
    'old_boot_fnv': '0A3C3402444A4290',
    'new_boot_fnv': 'A8544C3A74BFA44D',
    'old_difficulty_select_fnv': 'E6ACC20C2F520FD7',
    'new_difficulty_select_sidecar_fnv': 'EB1E74E2D3DCF0DA',
    'old_seq_newgame_fnv': 'B3C09E92BB17929C',
    'old_seq_tricklist_fnv': '8DDA125FA4225B49',
    'old_seq_gameover_fnv': 'BF01FBB3AB5BD880',
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def find_lines(text, needle):
    needle = needle.lower()
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        if needle in line.lower():
            out.append(i)
    return out


def run_demo(job):
    js = os.path.join(TMP_DIR, job['name'] + '.json')
    if os.path.exists(js):
        os.remove(js)
    cmd = [DEMO, '--scenario', job['scenario'], '--repo', REPO, '--bindings', job['bindings'],
           '--pack-dir', BUNDLE, '--pages-dir', PAGES, '--width', WIDTH, '--height', HEIGHT,
           '--json', js]
    if job.get('events'):
        cmd += ['--events', job['events']]
    if job.get('out_png'):
        if os.path.exists(job['out_png']):
            os.remove(job['out_png'])
        cmd += ['--out', job['out_png']]
    r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, encoding='utf-8', errors='replace')
    rec = {'job': job, 'rc': r.returncode, 'stderr': (r.stderr or '')[-400:], 'stdout': (r.stdout or '')[-400:]}
    if r.returncode == 0 and os.path.exists(js):
        rec['data'] = load_json(js)
    if job.get('out_png') and os.path.exists(job['out_png']):
        rec['png_bytes'] = os.path.getsize(job['out_png'])
        rec['png_sha256'] = sha256_file(job['out_png'])
    return rec


def event_trail(data):
    trail = []
    for e in data.get('events', []):
        trail.append({
            'event': e.get('event'),
            'accepted': bool(e.get('accepted')),
            'rule_id': e.get('rule_id') if e.get('accepted') else None,
            'flow_id': e.get('flow_id') if e.get('accepted') else None,
            'reason': e.get('reason') or '',
            'stack_after': e.get('stack_after'),
        })
    return trail


def summarize_case(rec, cid):
    out = {'id': cid, 'scenario': rec['job']['scenario'], 'events_arg': rec['job'].get('events', ''), 'rc': rec['rc']}
    if 'data' not in rec:
        out['error'] = rec.get('stderr') or 'no output json'
        return out
    d = rec['data']
    trail = event_trail(d)
    out.update({
        'all_events_accepted': all(e['accepted'] for e in trail) if trail else None,
        'final_stack': d['stack_screens'],
        'final_focus': d['focus_path'],
        'trace': d['trace'],
        'quit_requested': d['quit_requested'],
        'external_urls': d['external_urls'],
        'last_errors': d['last_errors'],
        'fnv1a64': d['fnv1a64'],
        'states_nondefault': {k: v for k, v in sorted(d['states'].items()) if v not in (False, 0, '', None)},
        'event_trail': trail,
        'rule_ids_accepted': [e['rule_id'] for e in trail if e['accepted'] and e['rule_id']],
    })
    return out


def screens_sig(data):
    return [
        {k: s.get(k) for k in ('screen', 'asset', 'nodes', 'drawn', 'animations', 'focused', 'focus_path')}
        for s in data.get('screens', [])
    ]


def diff_keys(a, b, keys):
    return {k: {'fresh': a.get(k), 'sidecar': b.get(k)} for k in keys if a.get(k) != b.get(k)}


# ----------------------------------------------------------------------------
# Transition suites
# ----------------------------------------------------------------------------
BASELINE_CASES = [
    # boot chain
    ('boot_no_events', 'boot', ''),
    ('boot_finished_first', 'boot', 'boot_finished'),
    ('boot_lang_confirm', 'boot', 'language_select_requested,language_select.confirm'),
    ('boot_lang_flow', 'boot', 'language_select_requested,language_select.confirm,boot_finished'),
    ('boot_lang_without_request', 'boot', 'language_select.confirm,boot_finished'),
    # language select
    ('lang_confirm', 'language_select', 'language_select.confirm'),
    ('lang_request_again', 'language_select', 'language_select_requested'),
    ('lang_confirm_wrong_top', 'title_default', 'language_select.confirm'),
    # title / new game / difficulty
    ('title_continue_nosave', 'title_default', 'title.continue'),
    ('title_has_save_continue', 'title_has_save', 'title.continue'),
    ('newgame_then_confirm', 'title_default', 'title.new_game,difficulty.confirm'),
    ('newgame_then_yes_alias', 'title_default', 'title.new_game,difficulty.yes'),
    ('newgame_cardnormal_confirm', 'title_default', 'title.new_game,difficulty.card_normal,difficulty.confirm'),
    ('newgame_cardhard_confirm', 'title_default', 'title.new_game,difficulty.card_hard,difficulty.confirm'),
    ('title_has_save_newgame_yes', 'title_has_save', 'title.new_game,settings_confirm.yes'),
    ('title_has_save_newgame_no', 'title_has_save', 'title.new_game,settings_confirm.no'),
    ('newgame_has_save_yes_confirm', 'title_has_save', 'title.new_game,settings_confirm.yes,difficulty.confirm'),
    ('difficulty_scenario_confirm', 'difficulty_select', 'difficulty.confirm'),
    ('difficulty_scenario_card_hard_confirm', 'difficulty_select', 'difficulty.card_hard,difficulty.confirm'),
    ('difficulty_scenario_back', 'difficulty_select', 'difficulty.back'),
    ('difficulty_scenario_no', 'difficulty_select', 'difficulty.no'),
    # settings
    ('title_setting_only', 'title_default', 'title.setting'),
    ('tabs_focus', 'title_default', 'title.setting,settings.tab_sound,settings.tab_language'),
    ('tabs_basic', 'title_default', 'title.setting,settings.tab_sound,settings.tab_language,settings.tab_basic'),
    ('row_cycle', 'title_default', 'title.setting,settings.row_cycle'),
    ('reset_defaults', 'title_default', 'title.setting,settings.reset_defaults'),
    ('settings_decide_yes', 'title_default', 'title.setting,settings.decide,settings_confirm.yes'),
    ('settings_decide_no', 'title_default', 'title.setting,settings.decide,settings_confirm.no'),
    ('settings_back', 'title_default', 'title.setting,settings.back'),
    ('settings_back_from_pause_only', 'main_hud', 'settings.back'),
    ('settings_scenario_tab_sound', 'settings_sound', 'settings.tab_basic'),
    ('settings_confirm_scenario_yes', 'settings_confirm', 'settings_confirm.yes'),
    ('settings_confirm_scenario_no', 'settings_confirm', 'settings_confirm.no'),
    # confirm-dialog scenarios dispatched directly (expected broken on baseline)
    ('title_exit_confirm_yes', 'title_exit_confirm', 'settings_confirm.yes'),
    ('title_exit_confirm_no', 'title_exit_confirm', 'settings_confirm.no'),
    ('title_delete_confirm_yes', 'title_delete_confirm', 'settings_confirm.yes'),
    ('title_delete_confirm_no', 'title_delete_confirm', 'settings_confirm.no'),
    ('game_menu_title_confirm_yes', 'game_menu_title_confirm', 'settings_confirm.yes'),
    ('game_menu_title_confirm_no', 'game_menu_title_confirm', 'settings_confirm.no'),
    ('game_menu_quit_scenario_yes', 'game_menu_quit', 'game_menu_quit.yes'),
    ('game_menu_quit_scenario_no', 'game_menu_quit', 'game_menu_quit.no'),
    ('game_menu_quit_scenario_scyes', 'game_menu_quit', 'settings_confirm.yes'),
    ('game_menu_quit_scenario_scno', 'game_menu_quit', 'settings_confirm.no'),
    # confirm contexts reached through flow rules (reference working paths)
    ('title_exit_flow_yes', 'title_default', 'title.exit,settings_confirm.yes'),
    ('title_exit_flow_no', 'title_default', 'title.exit,settings_confirm.no'),
    ('title_delete_flow_yes', 'title_has_save', 'title.delete_save,settings_confirm.yes'),
    ('title_delete_flow_no', 'title_has_save', 'title.delete_save,settings_confirm.no'),
    ('title_delete_then_continue', 'title_has_save', 'title.delete_save,settings_confirm.yes,title.continue'),
    # credits / urls
    ('title_credits_back', 'title_default', 'title.credits,credits.back'),
    ('credits_scenario_back', 'credits', 'credits.back'),
    ('title_urls', 'title_default', 'title.discord,title.twitter,title.issue,title.stream_guide'),
    # game menu / trick list
    ('game_menu_open_back', 'main_hud', 'main_hud.open_game_menu,game_menu.back'),
    ('game_menu_scenario_open', 'game_menu', 'game_menu.back'),
    ('trick_list_from_title', 'title_default', 'game_menu.trick_list'),
    ('trick_back', 'main_hud', 'main_hud.open_game_menu,game_menu.trick_list,trick_list.back'),
    ('trick_game_menu_back', 'main_hud', 'main_hud.open_game_menu,game_menu.trick_list,game_menu.back'),
    ('trick_list_scenario_back', 'trick_list', 'trick_list.back'),
    ('trick_list_scenario_menu_back', 'trick_list', 'game_menu.back'),
    ('trick_list_scenario_menu_setting', 'trick_list', 'game_menu.setting'),
    ('trick_list_scenario_menu_title', 'trick_list', 'game_menu.title_button'),
    ('trick_list_scenario_menu_quit', 'trick_list', 'game_menu.quit_button'),
    ('pause_title_yes', 'main_hud', 'main_hud.open_game_menu,game_menu.title_button,settings_confirm.yes'),
    ('pause_title_no', 'main_hud', 'main_hud.open_game_menu,game_menu.title_button,settings_confirm.no'),
    ('pause_quit_yes', 'main_hud', 'main_hud.open_game_menu,game_menu.quit_button,game_menu_quit.yes'),
    ('pause_quit_no', 'main_hud', 'main_hud.open_game_menu,game_menu.quit_button,game_menu_quit.no'),
    ('pause_quit_sc_settings_yes', 'main_hud', 'main_hud.open_game_menu,game_menu.quit_button,settings_confirm.yes'),
    ('pause_quit_sc_settings_no', 'main_hud', 'main_hud.open_game_menu,game_menu.quit_button,settings_confirm.no'),
    ('pause_settings_back', 'main_hud', 'main_hud.open_game_menu,game_menu.setting,settings.tab_sound,settings.decide,settings_confirm.yes,settings.back,game_menu.back'),
    # game over / choice overlay
    ('gameover_triggered_only', 'main_hud', 'game_over_triggered'),
    ('gameover_skip_reveal', 'main_hud', 'game_over_triggered,game_over.skip'),
    ('gameover_skip_left', 'main_hud', 'game_over_triggered,game_over.skip,choice.left'),
    ('gameover_skip_right', 'main_hud', 'game_over_triggered,game_over.skip,choice.right'),
    ('gameover_ready', 'main_hud', 'game_over_triggered,game_over_choice_ready'),
    ('gameover_ready_left', 'main_hud', 'game_over_triggered,game_over_choice_ready,choice.left'),
    ('gameover_ready_twice', 'main_hud', 'game_over_triggered,game_over_choice_ready,game_over_choice_ready'),
    ('gameover_retry', 'main_hud', 'game_over_triggered,game_over.retry'),
    ('gameover_title', 'main_hud', 'game_over_triggered,game_over.title_screen'),
    ('gameover_skip_twice', 'main_hud', 'game_over_triggered,game_over.skip,game_over.skip'),
    ('gameover_skip_retry', 'main_hud', 'game_over_triggered,game_over.skip,game_over.retry'),
    ('gameover_skip_left_retry', 'main_hud', 'game_over_triggered,game_over.skip,choice.left,game_over.retry'),
    ('gameover_skip_left_title', 'main_hud', 'game_over_triggered,game_over.skip,choice.left,game_over.title_screen'),
    ('gameover_scenario_retry', 'game_over', 'game_over.retry'),
    ('gameover_scenario_title', 'game_over', 'game_over.title_screen'),
    ('gameover_scenario_skip', 'game_over', 'game_over.skip'),
    # choice / choice_simple
    ('choice_requested_left', 'main_hud', 'choice_requested,choice.left'),
    ('choice_requested_right', 'main_hud', 'choice_requested,choice.right'),
    ('choice_scenario_left', 'choice', 'choice.left'),
    ('challenge_choice_requested', 'main_hud', 'challenge_choice_requested'),
    ('challenge_choice_option', 'main_hud', 'challenge_choice_requested,choice_simple.option'),
    ('challenge_choice_newgame', 'main_hud', 'challenge_choice_requested,choice_simple.new_game'),
    ('choice_simple_scenario_option', 'choice_simple', 'choice_simple.option'),
    ('choice_simple_scenario_newgame', 'choice_simple', 'choice_simple.new_game'),
    # endings
    ('ending_finished_inplay', 'main_hud', 'ending_requested,ending_finished'),
    ('ending_scenario_finished', 'ending', 'ending_finished'),
    ('ending_kari_finished', 'main_hud', 'ending_kari_requested,ending_kari_finished'),
    ('ending_kari_scenario_finished', 'ending_kari', 'ending_kari_finished'),
    ('ending_scenario_kari_request', 'ending', 'ending_kari_requested,ending_kari_finished'),
    # tips
    ('tips_flow', 'main_hud', 'tip_requested,tips.next_page,tips.prev_page,tips.back'),
    ('tips_scenario_next_prev_back', 'tips', 'tips.next_page,tips.prev_page,tips.back'),
    # comic
    ('comic_flow', 'main_hud', 'comic_requested,comic.skip,comic_finished'),
    ('comic_finished_wrong', 'main_hud', 'comic_finished'),
    ('comic_scenario_skip_finished', 'comic', 'comic.skip,comic_finished'),
    # misc state replay
    ('search_mode_tip_flow', 'search_mode', 'tip_requested,tips.back'),
    ('bar_hud_gameover_retry', 'bar_hud', 'game_over_triggered,game_over.retry'),
    ('drink_result_comic_flow', 'drink_result', 'comic_requested,comic.skip,comic_finished'),
    ('search_banner_comic_flow', 'search_level_round_banner', 'comic_requested,comic_finished'),
    ('search_banner_comic_skip_flow', 'search_level_round_banner', 'comic_requested,comic.skip,comic_finished'),
]

PATCH_CASES = [
    ('confirm_title_exit_yes', 'title_exit_confirm', 'settings_confirm.yes'),
    ('confirm_title_exit_no', 'title_exit_confirm', 'settings_confirm.no'),
    ('confirm_title_delete_yes', 'title_delete_confirm', 'settings_confirm.yes'),
    ('confirm_title_delete_no', 'title_delete_confirm', 'settings_confirm.no'),
    ('confirm_game_menu_title_yes', 'game_menu_title_confirm', 'settings_confirm.yes'),
    ('confirm_game_menu_title_no', 'game_menu_title_confirm', 'settings_confirm.no'),
    ('confirm_game_menu_quit_yes', 'game_menu_quit', 'game_menu_quit.yes'),
    ('confirm_game_menu_quit_no', 'game_menu_quit', 'game_menu_quit.no'),
    ('confirm_game_menu_quit_scyes', 'game_menu_quit', 'settings_confirm.yes'),
    ('confirm_settings_yes', 'settings_confirm', 'settings_confirm.yes'),
    ('confirm_settings_no', 'settings_confirm', 'settings_confirm.no'),
    ('continue_nosave', 'title_default', 'title.continue'),
    ('continue_hassave', 'title_has_save', 'title.continue'),
    ('continue_after_delete', 'title_has_save', 'title.delete_save,settings_confirm.yes,title.continue'),
    ('newgame_confirm_immediate', 'title_default', 'title.new_game,difficulty.confirm'),
    ('newgame_hassave_yes_confirm_immediate', 'title_has_save', 'title.new_game,settings_confirm.yes,difficulty.confirm'),
    ('trick_list_back', 'main_hud', 'main_hud.open_game_menu,game_menu.trick_list,trick_list.back'),
    ('trick_list_menu_back', 'main_hud', 'main_hud.open_game_menu,game_menu.trick_list,game_menu.back'),
    ('trick_list_menu_back_twice', 'main_hud', 'main_hud.open_game_menu,game_menu.trick_list,game_menu.back,game_menu.back'),
    ('trick_list_from_title_unchanged', 'title_default', 'game_menu.trick_list'),
    ('challenge_choice_newgame_from_title', 'title_default', 'challenge_choice_requested,choice_simple.new_game'),
    ('difficulty_confirm_after_card_unchanged', 'title_default', 'title.new_game,difficulty.card_normal,difficulty.confirm'),
    ('diff_scenario_confirm_unchanged', 'difficulty_select', 'difficulty.confirm'),
]


def parse_guard_atoms(guard):
    """Return list of guard atoms (strings) for simple guards emitted by the generator."""
    g = (guard or 'always').strip()
    if g == 'always':
        return []
    return [p.strip() for p in g.split(' and ') if p.strip()]


def analyze_rule_reachability(bindings):
    rules = bindings['dispatch_rules']
    initial = bindings['initial_state']
    # Values ever set per state variable, seeded with initial_state and all scenario
    # initial/steps set_state/clear_state ops (test fixtures / externally modelled saves).
    values = {k: {v if not isinstance(v, (list, dict)) else json.dumps(v, sort_keys=True)} for k, v in initial.items()}
    context_keys = {'settings_confirm': 'confirm_context', 'game_menu_quit': 'confirm_context', 'choice_simple': 'choice_context'}

    def add_value(var, val):
        values.setdefault(var, set()).add(val)

    for sc in bindings['scenarios']:
        for op in sc.get('initial', []) + sc.get('steps', []):
            if op.get('op') == 'set_state':
                add_value(op['name'], op.get('value'))
            elif op.get('op') == 'clear_state':
                add_value(op['name'], False)
                if op['name'] in ('confirm_context', 'choice_context'):
                    add_value(op['name'], '')
    # Also model runtime push actions with an explicit context in any rule/scenario.
    for sc in bindings['scenarios']:
        for op in sc.get('initial', []) + sc.get('steps', []):
            if op.get('op') in ('push', 'push_asset') and op.get('context'):
                tgt = op.get('screen') or op.get('asset') or ''
                add_value(context_keys.get(tgt, 'confirm_context'), op['context'])

    atoms_possible = lambda atom: True

    def atom_satisfiable(atom):
        m = re.match(r"^top == (\w+)$", atom)
        if m:
            return True  # screen presence is modelled by replay; not a state-var bottleneck
        m = re.match(r"^not (\w+)$", atom)
        if m:
            var = m.group(1)
            vals = values.get(var, set())
            # bool default false: satisfiable unless var is always true
            return False in vals
        m = re.match(r"^(\w+) == (.+)$", atom)
        if m:
            var, raw = m.group(1), m.group(2)
            try:
                val = json.loads(raw)
            except Exception:
                val = raw.strip("'\"")
            return val in values.get(var, set())
        m = re.match(r"^(\w+)$", atom)
        if m:
            var = m.group(1)
            return True in values.get(var, set())
        return True

    possible = set()
    changed = True
    while changed:
        changed = False
        for i, r in enumerate(rules):
            if i in possible:
                continue
            if all(atom_satisfiable(a) for a in parse_guard_atoms(r.get('guard', 'always'))):
                # tentatively apply actions to values; if values change, continue fixpoint
                possible.add(i)
                changed = True
                for a in r.get('actions', []):
                    op = a.get('op')
                    if op == 'set_state':
                        add_value(a['target'], a.get('value'))
                    elif op == 'clear_state':
                        add_value(a['target'], False if a['target'] not in ('confirm_context', 'choice_context') else '')
                    elif op == 'push' and a.get('context'):
                        add_value(context_keys.get(a.get('target', ''), 'confirm_context'), a['context'])

    unreachable = []
    for i, r in enumerate(rules):
        if i in possible:
            continue
        reasons = []
        for atom in parse_guard_atoms(r.get('guard', 'always')):
            if not atom_satisfiable(atom):
                m = re.match(r"^not (\w+)$", atom)
                m2 = re.match(r"^(\w+) == (.+)$", atom)
                m3 = re.match(r"^(\w+)$", atom)
                if m2:
                    reasons.append(f"{m2.group(1)} == {m2.group(2)} never set (seen: {sorted(map(str, values.get(m2.group(1), set())))})")
                elif m or m3:
                    var = (m or m3).group(1)
                    reasons.append(f"{var} truthy never set (seen: {sorted(map(str, values.get(var, set())))})")
        unreachable.append({'rule_id': r['id'], 'flow': r['flow'], 'guard': r['guard'], 'events': r['events'], 'reason': '; '.join(reasons) or 'depends on unreachable rule context'})
    return {
        'rules_total': len(rules),
        'statically_reachable': len(possible),
        'statically_unreachable_count': len(unreachable),
        'statically_unreachable': unreachable,
        'state_values_ever_set': {k: sorted(map(str, v)) for k, v in sorted(values.items())},
        'method': 'guard-atom fixpoint over initial_state + scenario set_state/clear_state + push context + rule actions of reachable rules',
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=4)
    args = ap.parse_args()
    os.makedirs(TMP_DIR, exist_ok=True)

    bindings = load_json(BASELINE_BINDINGS)
    patched = load_json(PATCHED_BINDINGS)
    scenarios = {s['id']: s for s in bindings['scenarios']}

    # ---------------- build job list ----------------
    jobs = []
    for sid in sorted(scenarios):
        for run_i in (1, 2):
            jobs.append({'name': f'b{run_i}_{sid}', 'scenario': sid, 'bindings': BASELINE_BINDINGS, 'events': '', 'kind': 'baseline', 'sid': sid, 'run': run_i})
    for cid, sc, ev in BASELINE_CASES:
        jobs.append({'name': f'c_{cid}', 'scenario': sc, 'bindings': BASELINE_BINDINGS, 'events': ev, 'kind': 'case', 'cid': cid})
    for cid, sc, ev in PATCH_CASES:
        jobs.append({'name': f'pb_{cid}', 'scenario': sc, 'bindings': BASELINE_BINDINGS, 'events': ev, 'kind': 'patch_before', 'cid': cid})
        jobs.append({'name': f'pa_{cid}', 'scenario': sc, 'bindings': PATCHED_BINDINGS, 'events': ev, 'kind': 'patch_after', 'cid': cid})

    ce = load_json(os.path.join(REPO, 'analysis', 'ui', 'runtime', 'p18_capture_evidence.json'))
    for seq in ce['flow_sequences']:
        jobs.append({'name': 'seq_' + seq['id'], 'scenario': seq['scenario'], 'bindings': BASELINE_BINDINGS,
                     'events': seq['events_arg'], 'kind': 'seq', 'sid': seq['id'],
                     'out_png': os.path.join(TMP_DIR, 'seq_' + seq['id'] + '.png')})

    print(f'running {len(jobs)} demo invocations with {args.workers} workers...')
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_demo, j): j for j in jobs}
        for k, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            j = futs[fut]
            rec = fut.result()
            results[j['name']] = rec
            if rec['rc'] != 0:
                print('FAILED', j['name'], rec['rc'], rec['stderr'][:200])

    # ---------------- 1. baseline replay vs canonical sidecars ----------------
    sidecar_info = {}
    for sid in sorted(scenarios):
        sp = os.path.join(FRAMES, sid + '.json')
        pp = os.path.join(FRAMES, sid + '.png')
        sd = load_json(sp)
        sidecar_info[sid] = {
            'json_sha256': sha256_file(sp),
            'png_sha256': sha256_file(pp),
            'png_bytes': os.path.getsize(pp),
            'fnv1a64': sd.get('fnv1a64'),
            'data': sd,
        }

    baseline_rows = []
    compare_fields = ['stack_screens', 'stack_assets', 'focus_path', 'states', 'trace', 'quit_requested',
                      'external_urls', 'last_errors', 'events']
    for sid in sorted(scenarios):
        r1, r2 = results[f'b1_{sid}'], results[f'b2_{sid}']
        row = {'scenario': sid}
        if 'data' not in r1 or 'data' not in r2:
            row['error'] = 'demo run failed'
            baseline_rows.append(row)
            continue
        d1, d2 = r1['data'], r2['data']
        det_diffs = [k for k in d1 if d1.get(k) != d2.get(k)]
        row['rc'] = [r1['rc'], r2['rc']]
        row['determinism_fields_equal'] = (len(det_diffs) == 0)
        row['determinism_differing_fields'] = det_diffs
        sd = sidecar_info[sid]['data']
        contracts = {
            'stack_screens': d1['stack_screens'] == sd.get('stack_screens'),
            'stack_assets': d1['stack_assets'] == sd.get('stack_assets'),
            'focus_path': d1['focus_path'] == sd.get('focus_path'),
            'states': d1['states'] == sd.get('states'),
            'trace': d1['trace'] == sd.get('trace'),
            'quit_requested': d1['quit_requested'] == sd.get('quit_requested'),
            'external_urls': d1['external_urls'] == sd.get('external_urls'),
            'last_errors': d1['last_errors'] == sd.get('last_errors'),
            'events': d1['events'] == sd.get('events'),
            'screens_structure': screens_sig(d1) == screens_sig(sd),
        }
        row['state_contract_matches'] = all(contracts.values())
        row['state_contract_field_mismatches'] = [k for k, v in contracts.items() if not v]
        row['fresh_fnv1a64'] = d1['fnv1a64']
        row['sidecar_fnv1a64'] = sd.get('fnv1a64')
        row['fnv_matches_sidecar'] = d1['fnv1a64'] == sd.get('fnv1a64')
        row['fresh_stack_screens'] = d1['stack_screens']
        row['fresh_focus_path'] = d1['focus_path']
        row['fresh_trace'] = d1['trace']
        row['fresh_last_errors'] = d1['last_errors']
        row['states_nondefault'] = {k: v for k, v in sorted(d1['states'].items()) if v not in (False, 0, '', None)}
        if not row['fnv_matches_sidecar']:
            row['stats_diff_fresh_vs_sidecar'] = {k: {'fresh': d1['stats'].get(k), 'sidecar': sd.get('stats', {}).get(k)}
                                                  for k in sorted(set(d1['stats']) | set(sd.get('stats', {})))
                                                  if d1['stats'].get(k) != sd.get('stats', {}).get(k)}
            row['library_diff_fresh_vs_sidecar'] = {k: {'fresh': d1['library'].get(k), 'sidecar': sd.get('library', {}).get(k)}
                                                    for k in sorted(set(d1['library']) | set(sd.get('library', {})))
                                                    if d1['library'].get(k) != sd.get('library', {}).get(k)}
            row['texture_paths_only_fresh'] = sorted(set(d1['texture_paths_used']) - set(sd.get('texture_paths_used', [])))
            row['texture_paths_only_sidecar'] = sorted(set(sd.get('texture_paths_used', [])) - set(d1['texture_paths_used']))
            row['unresolved_fresh'] = d1.get('unresolved_resources')
            row['unresolved_sidecar'] = sd.get('unresolved_resources')
        baseline_rows.append(row)

    baseline_summary = {
        'scenarios': len(baseline_rows),
        'determinism_all': all(r.get('determinism_fields_equal') for r in baseline_rows),
        'determinism_count': sum(1 for r in baseline_rows if r.get('determinism_fields_equal')),
        'state_contract_matches': sum(1 for r in baseline_rows if r.get('state_contract_matches')),
        'state_contract_mismatches': [r['scenario'] for r in baseline_rows if not r.get('state_contract_matches')],
        'fnv_matches_sidecar': sum(1 for r in baseline_rows if r.get('fnv_matches_sidecar')),
        'fnv_mismatch_scenarios': [r['scenario'] for r in baseline_rows if not r.get('fnv_matches_sidecar')],
        'all_rc_zero': all(r.get('rc') == [0, 0] for r in baseline_rows),
        'last_errors_all_empty': all(r.get('fresh_last_errors') == [] for r in baseline_rows),
        'note': 'port_frames_clean sidecars/PNGs are canonical for pixels/stats; this run uses the local fixture bundle '
                '(ui.dgpack/fonts.dgpack from delivery_a6_final, textures.dgpack 512 B fixture) whose missing sprite texture '
                't_glass_a_typea_loop_0001 explains the 5 FNV differences (difficulty_select, game_menu, game_menu_quit, '
                'game_menu_title_confirm, game_over): fresh unresolved_sprite_brushes/upload_failures 1-2 vs sidecar 0, '
                'read_failures 1-2, sprite_quads 0 vs 1-2; all other 23/28 FNV match the canonical sidecars.',
    }

    # ---------------- 2. transition suite + rule coverage ----------------
    case_rows = []
    for cid, sc, ev in BASELINE_CASES:
        case_rows.append(summarize_case(results[f'c_{cid}'], cid))
    accepted_rules = set()
    for r in case_rows:
        for rid in r.get('rule_ids_accepted', []):
            accepted_rules.add(rid)
    all_rule_ids = [r['id'] for r in bindings['dispatch_rules']]
    reach = analyze_rule_reachability(bindings)
    unreachable_ids = [u['rule_id'] for u in reach['statically_unreachable']]
    covered_ids = [rid for rid in all_rule_ids if rid in accepted_rules]
    not_covered = [rid for rid in all_rule_ids if rid not in accepted_rules]
    rule_coverage = {
        'rules_total': len(all_rule_ids),
        'replay_accepted_rules': len(covered_ids),
        'replay_uncovered_rules': not_covered,
        'static_unreachable_ids': unreachable_ids,
        'diff_uncovered_vs_static_unreachable': sorted(set(not_covered) - set(unreachable_ids)),
        'static_unreachable': reach,
        'rule_accept_counts': {rid: sum(1 for r in case_rows if rid in r.get('rule_ids_accepted', [])) for rid in all_rule_ids},
        'flows_with_rule_coverage': sorted(set(r['flow'] for r in bindings['dispatch_rules'] if r['id'] in accepted_rules)),
    }
    transition_suite = {
        'cases_requested': len(BASELINE_CASES),
        'cases_run': len(case_rows),
        'rc_nonzero': [r['id'] for r in case_rows if r.get('rc') != 0],
        'all_scenarios_covered': sorted(set(r['scenario'] for r in case_rows)),
        'rows': case_rows,
        'rule_coverage': rule_coverage,
    }

    # ---------------- 3. patch (fix proposal) before/after ----------------
    patch_rows = []
    for cid, sc, ev in PATCH_CASES:
        b = summarize_case(results[f'pb_{cid}'], cid)
        a = summarize_case(results[f'pa_{cid}'], cid)

        def sig(r):
            return {
                'events': [(e['event'], e['accepted'], e['rule_id'], e['reason']) for e in r.get('event_trail', [])],
                'stack': r.get('final_stack'),
                'trace': r.get('trace'),
                'quit': r.get('quit_requested'),
                'states_nondefault': r.get('states_nondefault'),
            }
        sb, sa = sig(b), sig(a)
        patch_rows.append({
            'id': cid, 'scenario': sc, 'events_arg': ev,
            'before': {'stack': b.get('final_stack'), 'trace': b.get('trace'), 'quit': b.get('quit_requested'),
                       'event_trail': b.get('event_trail'), 'all_events_accepted': b.get('all_events_accepted'),
                       'states_nondefault': b.get('states_nondefault')},
            'after': {'stack': a.get('final_stack'), 'trace': a.get('trace'), 'quit': a.get('quit_requested'),
                      'event_trail': a.get('event_trail'), 'all_events_accepted': a.get('all_events_accepted'),
                      'states_nondefault': a.get('states_nondefault')},
            'changed': sb != sa,
            'events_changed': sb['events'] != sa['events'],
            'stack_changed': sb['stack'] != sa['stack'],
            'states_changed': sb['states_nondefault'] != sa['states_nondefault'],
        })

    gen_bytes = open(PATCHED_GEN_BINDINGS, 'rb').read()
    patched_bytes = open(PATCHED_BINDINGS, 'rb').read()
    patch_suite = {
        'describe': 'Fix-proposal validation: generator/python patch adds confirm_context seeding to 5 confirm-dialog scenarios, '
                    'difficulty_selected/difficulty seed on New Game entry, has_save guard on Continue, and trick_list back rule.',
        'baseline_bindings_sha256': sha256_file(BASELINE_BINDINGS),
        'patched_bindings_sha256': sha256_file(PATCHED_BINDINGS),
        'patched_generated_from_script_sha256': hashlib.sha256(gen_bytes).hexdigest(),
        'patched_generated_equals_patched_bytes': gen_bytes == patched_bytes,
        'patched_rules_total': len(patched['dispatch_rules']),
        'patched_summary_dispatch_rules': patched['summary'].get('dispatch_rules'),
        'patch_file': os.path.basename(PATCH_FILE),
        'patch_sha256': sha256_file(PATCH_FILE),
        'generator_src_sha256': sha256_file(GEN_SRC),
        'runtime_src_sha256': sha256_file(RUNTIME_SRC),
        'cases': patch_rows,
        'changed_case_ids': [r['id'] for r in patch_rows if r['changed']],
        'unchanged_case_ids': [r['id'] for r in patch_rows if not r['changed']],
    }

    # ---------------- 4. p18 flow sequences fresh replay ----------------
    seq_rows = []
    for seq in ce['flow_sequences']:
        rec = results['seq_' + seq['id']]
        row = {'id': seq['id'], 'scenario': seq['scenario'], 'events_arg': seq['events_arg'],
               'description': seq['description'], 'rc': rec['rc']}
        if 'data' in rec:
            d = rec['data']
            trail = event_trail(d)
            row.update({
                'recorded_fnv1a64': seq.get('fnv1a64'),
                'recorded_png_sha256': seq.get('png_sha256'),
                'recorded_png_bytes': seq.get('png_bytes'),
                'fresh_fnv1a64': d['fnv1a64'],
                'fresh_png_sha256': rec.get('png_sha256'),
                'fresh_png_bytes': rec.get('png_bytes'),
                'fresh_stack': d['stack_screens'],
                'recorded_final_stack': seq.get('final_stack'),
                'stack_matches_recorded': d['stack_screens'] == seq.get('final_stack'),
                'fresh_states': {k: v for k, v in sorted(d['states'].items()) if v not in (False, 0, '', None)},
                'states_match_recorded': d['states'] == seq.get('states'),
                'fresh_trace': d['trace'],
                'trace_matches_recorded': d['trace'] == seq.get('trace'),
                'all_events_accepted': all(e['accepted'] for e in trail),
                'recorded_all_events_accepted': seq.get('all_events_accepted'),
                'last_errors': d['last_errors'],
                'events': trail,
                'fnv_matches_recorded': d['fnv1a64'].lower() == str(seq.get('fnv1a64', '')).lower(),
                'png_matches_recorded': rec.get('png_sha256', '').lower() == str(seq.get('png_sha256', '')).lower(),
            })
        seq_rows.append(row)

    # ---------------- 5. stale pin audit ----------------
    runtime_dir = os.path.join(REPO, 'analysis', 'ui', 'runtime')
    pin_files = []
    for p in sorted(glob.glob(os.path.join(runtime_dir, '*.json'))):
        txt = open(p, encoding='utf-8').read()
        hits = {}
        for k, needle in PINS.items():
            n = txt.lower().count(needle.lower())
            if n:
                hits[k] = n
        rec = {'file': os.path.basename(p), 'bytes': os.path.getsize(p), 'hits': hits}
        if 'old_title_fnv' in hits:
            rec['old_title_fnv_lines'] = find_lines(txt, PINS['old_title_fnv'])
        pin_files.append(rec)

    # p18_agent36_flow_golden audit
    fg = load_json(os.path.join(runtime_dir, 'p18_agent36_flow_golden.json'))
    fg_raw = open(os.path.join(runtime_dir, 'p18_agent36_flow_golden.json'), encoding='utf-8').read()
    fg_rows = []
    for s in fg['scenarios']:
        sid = s['id']
        ci = sidecar_info.get(sid)
        if ci is None:
            fg_rows.append({'id': sid, 'error': 'no current sidecar'})
            continue
        sd = ci['data']
        fg_rows.append({
            'id': sid,
            'golden_fnv1a64': s.get('fnv1a64'),
            'current_sidecar_fnv1a64': sd.get('fnv1a64'),
            'fnv_matches_current': str(s.get('fnv1a64', '')).lower() == str(sd.get('fnv1a64', '')).lower(),
            'golden_png_sha256': s.get('png_sha256'),
            'current_sidecar_png_sha256': ci['png_sha256'],
            'png_matches_current': str(s.get('png_sha256', '')).lower() == ci['png_sha256'].lower(),
            'stack_matches_current': s.get('stack_screens') == sd.get('stack_screens'),
            'focus_matches_current': s.get('focus_path') == sd.get('focus_path'),
            'current_stack_screens': sd.get('stack_screens'),
            'current_fnv1a64_label': sd.get('fnv1a64'),
        })
    locale_rows = []
    loc_total = loc_match = 0
    for loc in fg.get('locales', []):
        lr = {'id': loc.get('id'), 'lang_arg': loc.get('lang_arg'), 'table_code': loc.get('table_code'),
              'scenarios_rendered': loc.get('scenarios_rendered'), 'matches_current': 0, 'stale': 0}
        for sid, h in (loc.get('scenario_fnv1a64') or {}).items():
            loc_total += 1
            cur = sidecar_info.get(sid, {}).get('fnv1a64')
            if cur is not None and str(h).lower() == str(cur).lower():
                lr['matches_current'] += 1
                loc_match += 1
            else:
                lr['stale'] += 1
        locale_rows.append(lr)
    cur_unique_fnvs = len(set(v['fnv1a64'].lower() for v in sidecar_info.values()))
    cur_unique_pngs = len(set(v['png_sha256'].lower() for v in sidecar_info.values()))
    fg_match_ids = [r['id'] for r in fg_rows if r.get('fnv_matches_current') and r.get('png_matches_current')]
    fg_stale_ids = [r['id'] for r in fg_rows if not (r.get('fnv_matches_current') and r.get('png_matches_current'))]
    fg_stack_stale = [r['id'] for r in fg_rows if r.get('stack_matches_current') is False]
    fg_focus_stale = [r['id'] for r in fg_rows if r.get('focus_matches_current') is False]
    p18_golden_audit = {
        'file': 'analysis/ui/runtime/p18_agent36_flow_golden.json',
        'scenarios_total': len(fg_rows),
        'fnv_png_both_match': len(fg_match_ids),
        'stale_count': len(fg_stale_ids),
        'matching_ids': fg_match_ids,
        'stale_ids': fg_stale_ids,
        'stack_mismatch_ids': fg_stack_stale,
        'focus_mismatch_ids': fg_focus_stale,
        'rows': fg_rows,
        'summary_recorded': {
            'unique_golden_frames': fg['summary'].get('unique_golden_frames'),
            'locale_count': fg['summary'].get('locale_count'),
            'locale_render_count': fg['summary'].get('locale_render_count'),
            'p02_pair_count': fg['summary'].get('p02_pair_count'),
        },
        'summary_computed_current': {
            'unique_golden_frames': cur_unique_fnvs,
            'unique_png_frames': cur_unique_pngs,
            'title_default_fnv': sidecar_info['title_default']['fnv1a64'],
            'title_has_save_fnv': sidecar_info['title_has_save']['fnv1a64'],
            'title_default_png_sha256': sidecar_info['title_default']['png_sha256'],
            'title_has_save_png_sha256': sidecar_info['title_has_save']['png_sha256'],
            'title_has_save_visual_change': sidecar_info['title_default']['fnv1a64'] != sidecar_info['title_has_save']['fnv1a64'],
        },
        'findings_title_has_save_visual_change_recorded': fg.get('findings', {}).get('title_has_save_visual_change'),
        'findings_identical_golden_frame_groups_recorded': fg.get('findings', {}).get('identical_golden_frame_groups'),
        'locales': {
            'locale_count': len(locale_rows),
            'scenario_locale_hashes_total': loc_total,
            'match_current': loc_match,
            'stale': loc_total - loc_match,
            'per_locale': locale_rows,
        },
        'old_title_fnv_count': fg_raw.lower().count(PINS['old_title_fnv'].lower()),
        'old_title_fnv_lines': find_lines(fg_raw, PINS['old_title_fnv']),
        'new_title_fnv_count': fg_raw.lower().count(PINS['new_title_fnv'].lower()),
        'invariants_count': len(fg.get('invariants', [])),
        'invariants_note': 'invariants list re-checked only for presence in this audit; 29 invariants recorded',
    }

    # p18_capture_evidence audit
    ce_raw = open(os.path.join(runtime_dir, 'p18_capture_evidence.json'), encoding='utf-8').read()
    ce_gf_rows = []
    for fr in ce['golden_frames']:
        sid = fr.get('id')
        ci = sidecar_info.get(sid)
        if ci is None:
            ce_gf_rows.append({'id': sid, 'error': 'no current sidecar'})
            continue
        sd = ci['data']
        ce_gf_rows.append({
            'id': sid,
            'recorded_fnv1a64': fr.get('fnv1a64'),
            'current_fnv1a64': sd.get('fnv1a64'),
            'fnv_matches': str(fr.get('fnv1a64', '')).lower() == str(sd.get('fnv1a64', '')).lower(),
            'recorded_png_sha256': fr.get('png_sha256'),
            'current_png_sha256': ci['png_sha256'],
            'png_matches': str(fr.get('png_sha256', '')).lower() == ci['png_sha256'].lower(),
            'stack_matches': fr.get('stack_screens') == sd.get('stack_screens'),
        })
    ce_gf_match = [r['id'] for r in ce_gf_rows if r.get('fnv_matches') and r.get('png_matches')]
    ce_gf_stale = [r['id'] for r in ce_gf_rows if not (r.get('fnv_matches') and r.get('png_matches'))]
    ce_pair_rows = []
    for pr in ce.get('pairs', []):
        sid = pr.get('scenario')
        ci = sidecar_info.get(sid)
        info = pr.get('candidate_info', {})
        if ci is None:
            ce_pair_rows.append({'id': pr.get('id'), 'scenario': sid, 'error': 'no current sidecar'})
            continue
        sd = ci['data']
        ce_pair_rows.append({
            'id': pr.get('id'), 'scenario': sid,
            'recorded_fnv1a64': info.get('fnv1a64'), 'current_fnv1a64': sd.get('fnv1a64'),
            'fnv_matches': str(info.get('fnv1a64', '')).lower() == str(sd.get('fnv1a64', '')).lower(),
            'recorded_png_sha256': info.get('png_sha256'), 'current_png_sha256': ci['png_sha256'],
            'png_matches': str(info.get('png_sha256', '')).lower() == ci['png_sha256'].lower(),
            'reference': pr.get('reference'),
        })
    ce_pair_stale = [r for r in ce_pair_rows if not (r.get('fnv_matches') and r.get('png_matches'))]
    all_scenario_ids = set(scenarios)
    aligned_pairs = ce['summary'].get('aligned_pairs', [])
    input_check = {}
    for rel, expected in (ce.get('inputs', {}).get('file_sha256') or {}).items():
        p = os.path.join(REPO, rel.replace('/', os.sep))
        actual = sha256_file(p) if os.path.exists(p) else None
        input_check[rel] = {'recorded': expected, 'actual': actual, 'match': actual == expected}
    p18_capture_audit = {
        'file': 'analysis/ui/runtime/p18_capture_evidence.json',
        'generator': ce.get('generator'),
        'golden_frames_total': len(ce_gf_rows),
        'golden_frames_match': len(ce_gf_match),
        'golden_frames_stale': len(ce_gf_stale),
        'golden_frames_matching_ids': ce_gf_match,
        'golden_frames_stale_ids': ce_gf_stale,
        'golden_frames_rows': ce_gf_rows,
        'flow_sequences_total': len(seq_rows),
        'flow_sequences_hash_stale': sum(1 for r in seq_rows if not (r.get('fnv_matches_recorded') and r.get('png_matches_recorded'))),
        'flow_sequences_fresh_rows': seq_rows,
        'pairs_total': len(ce_pair_rows),
        'pairs_stale': len(ce_pair_stale),
        'pairs_stale_ids': [r.get('id') for r in ce_pair_stale],
        'pairs_rows': ce_pair_rows,
        'summary_audit': {
            'aligned_pairs': aligned_pairs,
            'aligned_pairs_invalid_scenario_ids': [a for a in aligned_pairs if a not in all_scenario_ids],
            'full_frame_fail_invalid_scenario_ids': [a for a in ce['summary'].get('full_frame_fail', []) if a not in all_scenario_ids],
            'mapping_counts': ce['summary'].get('mapping_counts'),
            'clean_scenarios_count': len(ce['summary'].get('clean_scenarios', [])),
            'clean_scenarios_invalid': [a for a in ce['summary'].get('clean_scenarios', []) if a not in all_scenario_ids],
            'flow_sequences_ok': ce['summary'].get('flow_sequences_ok'),
        },
        'inputs_sha_check': input_check,
        'renderer_input_recorded': ce.get('renderer'),
        'old_title_fnv_count': ce_raw.lower().count(PINS['old_title_fnv'].lower()),
        'old_title_fnv_lines': find_lines(ce_raw, PINS['old_title_fnv']),
        'new_title_fnv_count': ce_raw.lower().count(PINS['new_title_fnv'].lower()),
    }

    # ---------------- 6. original captures / chains / mapping ----------------
    p88 = load_json(os.path.join(runtime_dir, 'p88_shot_mapping.json'))
    mapping_classes = p88.get('mapping_classes', {})
    class_counts = {}
    for e in p88['entries']:
        class_counts[e['mapping']] = class_counts.get(e['mapping'], 0) + 1
    by_scenario = {}
    for e in p88['entries']:
        by_scenario.setdefault(e.get('port_scenario'), []).append(e['id'])
    collisions = {k: v for k, v in sorted(by_scenario.items(), key=lambda kv: str(kv[0])) if k and len(v) > 1}
    mapped_scenarios = sorted(k for k in by_scenario if k)
    scenarios_without_originals = sorted(sid for sid in scenarios if sid not in mapped_scenarios)
    no_port = [{'id': e['id'], 'state': e.get('reference_state'), 'reference_set': e.get('reference_set'),
                'reference_file': e.get('reference_file'), 'note': e.get('note')}
               for e in p88['entries'] if e['mapping'] == 'no_port_scenario']

    boot_manifest = load_json(os.path.join(REPO, 'analysis', 'rev', 'captures', 'p49', 'boot_title', 'manifest.json'))
    late_manifest = load_json(os.path.join(REPO, 'analysis', 'rev', 'captures', 'p49', 'late_flow', 'manifest.json'))
    golden_manifest = load_json(os.path.join(REPO, 'analysis', 'rev', 'captures', 'golden_manifest.json'))
    p88_by_id = {e['id']: e for e in p88['entries']}
    # Join manifests to the p88 mapping by (reference_set, reference_file basename):
    # p88 p02 IDs use the original p02 capture index (e.g. p02_010_settings_from_title
    # -> reference_file 010_settings_from_title.png) while golden_manifest curated
    # order is a separate 1..32 curation index, and p49 late IDs carry a zero-padded
    # raw shot index prefix (p49_late_03_probe_title2 -> 003_probe_title2.png).
    p88_by_ref = {(e['reference_set'], e['reference_file'].split('/')[-1]): e for e in p88['entries']}
    p02_curated = sorted(golden_manifest['curated_screenshots'], key=lambda s: s.get('order', 0))

    def chain(shots, ref_set, ref_name_fn):
        rows = []
        for i, sh in enumerate(shots, 1):
            ref_name = ref_name_fn(sh)
            e = p88_by_ref.get((ref_set, ref_name))
            rows.append({
                'index': i,
                'shot': sh.get('tag') or sh.get('file', '').split('/')[-1],
                'reference_file': ref_name,
                'state': sh.get('state') or sh.get('tag'),
                'description': (sh.get('note') or sh.get('description') or '')[:180],
                'trace_seq': sh.get('trace_seq'),
                'p88_id': e['id'] if e else None,
                'port_scenario': e.get('port_scenario') if e else None,
                'mapping': e.get('mapping') if e else None,
                'mapped': bool(e and e.get('port_scenario')),
            })
        return rows

    boot_chain = chain(boot_manifest['shots'], 'p49_boot_title', lambda sh: sh.get('raw_name'))
    late_chain = chain(late_manifest['shots'], 'p49_late_flow', lambda sh: sh.get('raw_name'))
    p02_chain = chain(p02_curated, 'p02_golden', lambda sh: sh.get('file', '').split('/')[-1])
    chain_ids_set = set(r['p88_id'] for r in boot_chain + late_chain + p02_chain if r['p88_id'])
    p88_ids_set = set(p88_by_id)
    originals_audit = {
        'p88_schema': p88.get('schema'),
        'p88_entries_total': len(p88['entries']),
        'p88_class_counts': class_counts,
        'p88_class_definitions': mapping_classes,
        'reference_sets': {
            'p49_boot_title': {'shots': len(boot_chain), 'states': sorted(set(r['state'] for r in boot_chain))},
            'p49_late_flow': {'shots': len(late_chain), 'states': sorted(set(r['state'] for r in late_chain))},
            'p02_golden': {'shots': len(p02_chain), 'states': sorted(set(r['state'] for r in p02_chain))},
        },
        'original_captures_total': len(boot_chain) + len(late_chain) + len(p02_chain),
        'p88_ids_missing_from_manifests': sorted(p88_ids_set - chain_ids_set),
        'manifest_shots_missing_from_p88': sorted(chain_ids_set - p88_ids_set),
        'mapped_entries': sum(1 for e in p88['entries'] if e.get('port_scenario')),
        'no_port_scenario_count': len(no_port),
        'no_port_scenarios': no_port,
        'distinct_mapped_scenarios': len(mapped_scenarios),
        'mapped_scenarios': mapped_scenarios,
        'scenarios_without_originals': scenarios_without_originals,
        'scenario_collisions': collisions,
        'chains': {
            'p49_boot_title': boot_chain,
            'p49_late_flow': late_chain,
            'p02_golden': p02_chain,
        },
        'states_distinct_reference_state_names': sorted(set((e.get('reference_state') or '') for e in p88['entries'])),
        'p49_boot_scenario_sequence': [r['port_scenario'] for r in boot_chain],
        'p49_late_scenario_sequence': [r['port_scenario'] for r in late_chain],
        'p02_scenario_sequence': [r['port_scenario'] for r in p02_chain],
        'coverage_limit': 'No fresh original capture was made in this round (fresh RDP has no C:\\dgps4-cache\\original); '
                         'all 66 originals are the committed references + manifests + p88 mapping.',
    }

    # ---------------- 7. asset/package coverage ----------------
    a40 = load_json(os.path.join(runtime_dir, 'agent40_asset_audit.json'))
    orig_assets = sorted(a40.get('static', {}).get('assets', {}).keys())
    orig_set = set(orig_assets)
    screen_pkgs = set()
    screen_by_id = {}
    for s in bindings['screens']:
        screen_by_id[s['id']] = s
        screen_pkgs.update(s.get('packages') or [])
        screen_pkgs.update(s.get('bundled_primary_packages') or [])
    # scenario asset references (push_asset asset, mount_child asset, screen packages for push/replace_root/push_asset screen)
    scen_assets = set()
    scen_screens = set()
    op_kinds = {}
    for s in bindings['scenarios']:
        for op in s.get('initial', []) + s.get('steps', []):
            k = op.get('op')
            op_kinds[k] = op_kinds.get(k, 0) + 1
            if op.get('screen') in screen_by_id:
                scen_screens.add(op['screen'])
                scen_assets.update(screen_by_id[op['screen']].get('packages') or [])
            for key in ('asset',):
                v = op.get(key)
                if isinstance(v, str) and v in orig_set:
                    scen_assets.add(v)
            for key in ('screen', 'asset'):
                v = op.get(key)
                if isinstance(v, str) and v in orig_set:
                    scen_assets.add(v)
    flow_assets = set()
    flow_targets = set()
    for r in bindings['dispatch_rules']:
        for a in r.get('actions', []):
            if a.get('op') in ('push', 'present', 'replace_root', 'push_asset'):
                t = a.get('target')
                if t:
                    flow_targets.add(t)
                    if t in orig_set:
                        flow_assets.add(t)
                    if t in screen_by_id:
                        flow_assets.update(screen_by_id[t].get('packages') or [])
    # scenario "present" assets in scenario steps named replace_root/push with screen ids already handled;
    # also collect any asset names appearing in scenario set_text path? no (paths are widget paths, not packages).
    referenced = set(screen_pkgs) | scen_assets | flow_assets
    unknown_referenced = sorted(referenced - orig_set)
    unreferenced = sorted(orig_set - referenced)
    assets_audit = {
        'original_packages_total': len(orig_assets),
        'screens_count': len(bindings['screens']),
        'screen_packages_union': len(screen_pkgs),
        'screen_packages': sorted(screen_pkgs),
        'scenario_ops_by_kind': op_kinds,
        'scenario_referenced_screens': sorted(scen_screens),
        'scenario_direct_asset_refs': sorted(scen_assets),
        'flow_action_targets': sorted(flow_targets),
        'flow_asset_refs': sorted(flow_assets),
        'true_referenced_packages': sorted(referenced),
        'true_referenced_count': len(referenced),
        'unknown_referenced_not_in_original': unknown_referenced,
        'unreferenced_packages': unreferenced,
        'unreferenced_count': len(unreferenced),
        'screen_packages_only_unreferenced_count': len(orig_set - screen_pkgs),
        'note': 'Referenced set = packages of the 18 screens + scenario push_asset/mount_child asset refs + flow push/present/replace_root screen/asset targets.',
    }

    # ---------------- tool/input hashes ----------------
    tool_versions = {
        'demo_exe': {'path': DEMO, 'bytes': os.path.getsize(DEMO), 'sha256': sha256_file(DEMO)},
        'bindings': {'path': 'analysis/ui/runtime/p18_flow_bindings.json', 'bytes': os.path.getsize(BASELINE_BINDINGS), 'sha256': sha256_file(BASELINE_BINDINGS)},
        'generator_src': {'path': 'tools/ui/build_p18_flow_bindings.py', 'sha256': sha256_file(GEN_SRC), 'bytes': os.path.getsize(GEN_SRC)},
        'runtime_src': {'path': 'src/ui/flow/ui_flow_runtime.cpp', 'sha256': sha256_file(RUNTIME_SRC), 'bytes': os.path.getsize(RUNTIME_SRC)},
        'patched_bindings': {'sha256': sha256_file(PATCHED_BINDINGS), 'bytes': os.path.getsize(PATCHED_BINDINGS)},
        'patched_from_generator': {'sha256': hashlib.sha256(gen_bytes).hexdigest(), 'bytes': len(gen_bytes)},
        'patch': {'file': os.path.basename(PATCH_FILE), 'sha256': sha256_file(PATCH_FILE), 'bytes': os.path.getsize(PATCH_FILE)},
        'widget_layout_packages': len(orig_assets),
        'agent40_static_assets_sha_source': 'analysis/ui/runtime/agent40_asset_audit.json',
        'bundle': {
            'ui.dgpack': sha256_file(os.path.join(HERE, 'bundle', 'ui.dgpack')),
            'fonts.dgpack': sha256_file(os.path.join(HERE, 'bundle', 'fonts.dgpack')),
            'textures.dgpack': sha256_file(os.path.join(HERE, 'bundle', 'textures.dgpack')),
            'textures.dgpack_bytes': os.path.getsize(os.path.join(HERE, 'bundle', 'textures.dgpack')),
        },
        'candidate_pin': {'branch': 'origin/agent-2/p95', 'tree_commit': '2c594d42'},
        'port_frames_clean_sidecars': {sid: {'json_sha256': v['json_sha256'], 'png_sha256': v['png_sha256'], 'png_bytes': v['png_bytes'], 'fnv1a64': v['fnv1a64']} for sid, v in sidecar_info.items()},
    }

    rejected_cases = []
    for r in case_rows:
        rej = [e for e in r.get('event_trail', []) if not e['accepted']]
        if rej:
            rejected_cases.append({'id': r['id'], 'scenario': r['scenario'], 'rejected': [
                {'event': e['event'], 'reason': e['reason']} for e in rej], 'final_stack': r['final_stack']})
    # Test cases that intentionally dispatch a wrong-top/guard-failing event and must be rejected.
    intentional_reject_ids = {'boot_lang_without_request', 'lang_confirm_wrong_top', 'settings_back_from_pause_only',
                              'trick_list_from_title', 'trick_list_scenario_menu_setting', 'trick_list_scenario_menu_title',
                              'trick_list_scenario_menu_quit', 'comic_finished_wrong'}
    findings = [
        {'id': 'F1', 'severity': 'high', 'verdict': 'FIXED_BY_PATCH_PROPOSAL',
         'title': 'title.continue accepted without a save (and after deleting the save)',
         'detail': 'Baseline flow_05.continue guard is `top == title and not has_challenge_save`; replay '
                   'title_continue_nosave and title_delete_then_continue both replace_root main_hud. Original '
                   'p49_boot_05_title shows Continue disabled without save; p49_late_probe_title2 shows Continue red '
                   'with seeded save; docs/architecture/ui_screens.md declares guard has_save. Patch adds `has_save and`.',
         'evidence_cases': ['title_continue_nosave', 'title_delete_then_continue', 'continue_nosave', 'continue_after_delete']},
        {'id': 'F2', 'severity': 'high', 'verdict': 'FIXED_BY_PATCH_PROPOSAL',
         'title': 'difficulty.confirm/yes rejected after entering Difficulty Select via New Game',
         'detail': 'Entering difficulty_select via flow_03.no_save / flow_04.yes does not seed difficulty_selected, so '
                   'flow_12.yes guard `top == difficulty_select and difficulty_selected` rejects difficulty.confirm until '
                   'a card event is sent. Original p49_boot_10_difficulty / p02_014_after_newgame_click show Straight '
                   'preselected; ui_screens.md policy: card_normal preselected. Patch seeds difficulty=0, '
                   'difficulty_selected=true on entry.',
         'evidence_cases': ['newgame_then_confirm', 'newgame_then_yes_alias', 'newgame_has_save_yes_confirm',
                            'newgame_confirm_immediate', 'newgame_hassave_yes_confirm_immediate']},
        {'id': 'F3', 'severity': 'high', 'verdict': 'FIXED_BY_PATCH_PROPOSAL',
         'title': 'Confirm-dialog scenarios cannot be answered (confirm_context never seeded)',
         'detail': 'Scenarios title_exit_confirm, title_delete_confirm, settings_confirm, game_menu_title_confirm and '
                   'game_menu_quit push settings_confirm/game_menu_quit directly without confirm_context, so every '
                   'yes/no event is guard_rejected. Live paths (title.exit/delete_save/settings.decide/game_menu.*) set '
                   'context and work. Patch seeds confirm_context (and has_save for delete) in the 5 scenario definitions.',
         'evidence_cases': ['title_exit_confirm_yes', 'title_exit_confirm_no', 'title_delete_confirm_yes',
                            'title_delete_confirm_no', 'game_menu_title_confirm_yes', 'game_menu_title_confirm_no',
                            'game_menu_quit_scenario_yes', 'game_menu_quit_scenario_no', 'settings_confirm_scenario_yes',
                            'settings_confirm_scenario_no']},
        {'id': 'F4', 'severity': 'high', 'verdict': 'FIXED_BY_PATCH_PROPOSAL',
         'title': 'trick_list.back unknown_event and game_menu.back rejected while trick_list is top',
         'detail': 'WB_TrickList declares a single focusable Back control (ui_screens.md); bindings had no rule handling '
                   'trick_list.back and flow_21.back only matches top == game_menu, so the player cannot leave Trick List. '
                   'Patch adds flow_18.back for events [trick_list.back, game_menu.back] with guard top == trick_list -> pop.',
         'evidence_cases': ['trick_back', 'trick_game_menu_back', 'trick_list_scenario_back',
                            'trick_list_scenario_menu_back', 'trick_list_back', 'trick_list_menu_back',
                            'trick_list_menu_back_twice']},
        {'id': 'F5', 'severity': 'medium', 'verdict': 'OPEN',
         'title': 'Game-over choice overlay on top blocks game_over.retry/title_screen',
         'detail': 'flow_23.choice_ready and flow_24.skip_reveal run the `present` op on choice (ui_flow_runtime.cpp '
                   'pushes the layer when absent), so top becomes choice; flow_25.retry and flow_26.title_screen require '
                   'top == game_over and reject until choice.left/right pops the overlay. Either the aux WB_Choise '
                   'buttons must emit retry/title directly or the guards must accept game_over under choice. Not covered '
                   'by p05c_flow_fix.patch; needs owner decision.',
         'evidence_cases': ['gameover_skip_retry', 'gameover_ready', 'gameover_skip_left_retry', 'gameover_skip_reveal']},
        {'id': 'F6', 'severity': 'medium', 'verdict': 'OPEN',
         'title': '4/72 dispatch rules statically unreachable from declared initial_state + scenarios + rule actions',
         'detail': 'flow_05.challenge (has_challenge_save), flow_06.challenge (challenge_unlocked), flow_17.blocked '
                   '(blocks_game_menu) and flow_30.option_continue (choice_context == challenge_continue) have no '
                   'producer in bindings/scenarios; 68/72 rules are accepted in the 107-case replay and the 4 uncovered '
                   'equal the 4 statically unreachable (diff empty). Challenge flows need a scenario/save-state seed.',
         'evidence_cases': ['challenge_choice_option', 'challenge_choice_newgame', 'trick_list_scenario_menu_setting']},
        {'id': 'F7', 'severity': 'high', 'verdict': 'OPEN',
         'title': 'Committed p18 flow golden / capture evidence hashes are stale vs current candidate render',
         'detail': 'p18_agent36_flow_golden.json: 26/28 scenario FNV+PNG stale (only ending_kari, search_level_round_banner '
                   'match), 390/420 locale hashes stale, recorded unique_golden_frames=27 vs 28 current, '
                   'findings.title_has_save_visual_change=false contradicted (title_default 0xC3521084E0878B53 vs '
                   'title_has_save 0x27E00E9446DA95E8). p18_capture_evidence.json: 26/28 golden frames stale, 5/5 flow '
                   'sequence hashes stale (stacks/states still match 5/5), 14/15 pairs stale, 4 summary ids are not current '
                   'scenario ids. Old title FNV 0xCBEC7AA0624A2798 remains in 6 runtime JSON files.',
         'evidence_cases': ['seq_title_settings_back', 'seq_title_save_newgame_cancel',
                            'seq_title_newgame_difficulty_confirm', 'seq_pause_tricklist', 'seq_game_over_skip_choice']},
        {'id': 'F8', 'severity': 'medium', 'verdict': 'OPEN',
         'title': 'Original capture coverage gaps: 9 no_port_scenario states, 9 scenarios without originals, 14 collisions',
         'detail': '66 committed originals join 66/66 to p88 mapping (0 missing both ways): 57 mapped to 19 scenarios, 9 '
                   'no_port (p49 splash_alliance card, p49 boot_video_card, p49 rule_change cut-in, p02 launch black '
                   'frame, 3 p02 boot-video frames [splash/liver/logo], p02 post-round tutorial, p02 continue-load '
                   'toast), 9 scenarios with no original; 14 scenarios collapse 2-15 original shots onto one frame '
                   '(bar_hud 15, search_mode 5, comic 4, settings_basic 4, ...).',
         'evidence_cases': []},
        {'id': 'F9', 'severity': 'high', 'verdict': 'OPEN',
         'title': 'Launch sequence cannot be expressed by current flow rules (language select / boot movie / splash skipped)',
         'detail': 'flow_01.boot_finished always replace_root title; language_select only on explicit '
                   'language_select_requested. Original p49 boot_title chain is language_select -> language_select hover '
                   '-> legal_notice -> splash_alliance -> boot_video_card -> title -> settings_sound/language -> title -> '
                   'difficulty -> opening_quote -> opening_cutscene; p02_golden starts black frame -> language select -> '
                   '3 boot-video frames (Alliance Arts splash, liver artwork, title logo) -> title. No port scenario '
                   'exists for the 2 p49 boot-video frames or the splash.',
         'evidence_cases': ['boot_no_events', 'boot_finished_first', 'boot_lang_flow']},
        {'id': 'F10', 'severity': 'low', 'verdict': 'OPEN',
         'title': '33/101 original widget packages are not referenced by any screen/scenario/flow target in bindings',
         'detail': 'References: 65 packages across 18 screens + 3 scenario push_asset targets (WB_MainGame_DrinkResult, '
                   'WB_SearchLevelRoundBanner, WB_SearchMode) = 68; unreferenced includes WB_Common_Frame, '
                   'WB_Common_SkipButton, WB_CommonButton, WB_UINavButton_*, WB_TutorialDialog, WB_AutoSaveToast, ...',
         'evidence_cases': []},
        {'id': 'F11', 'severity': 'low', 'verdict': 'OPEN',
         'title': 'Standalone modal/overlay scenarios put the screen at stack root; close/back events accept but pop action fails',
         'detail': 'In 5 replay cases the event is recorded accepted=true with reason action_failed:pop:cannot pop root layer '
                   '(stack size 1) and last_errors is non-empty, leaving the stack unchanged: lang_confirm (scenario '
                   'language_select, flow_02.confirm), difficulty_scenario_back and difficulty_scenario_no (scenario '
                   'difficulty_select, flow_12.no), ending_kari_scenario_finished (flow_33), comic_scenario_skip_finished '
                   '(flow_37). The scenarios define these modals/overlays via replace_root instead of a parent+push stack; '
                   'live pushed paths work (boot_lang_flow, newgame_cardnormal_confirm). A standalone scenario transition '
                   'test therefore cannot exercise exit/close and all_events_accepted hides the failed action.',
         'evidence_cases': ['lang_confirm', 'difficulty_scenario_back', 'difficulty_scenario_no',
                            'ending_kari_scenario_finished', 'comic_scenario_skip_finished']},
    ]
    output = {
        'schema': 'dgps4.par05.p05c.flow_state_compare/1',
        'task': 'P05-C Menu/flow states vs original captures (helper agent-6)',
        'verdict': 'MISMATCH',
        'findings': findings,
        'rejected_cases': rejected_cases,
        'intentional_reject_case_ids': sorted(intentional_reject_ids),
        'commands': {
            'baseline_case': 'dg_ui_real_flow_demo.exe --scenario <id> --repo work/wt_par05 --bindings analysis/ui/runtime/p18_flow_bindings.json '
                             '--pack-dir work/par05/p05c/bundle --pages-dir <atlas> --width 960 --height 540 --json <out.json> [--events e1@dt,...] [--out <out.png>]',
            'generator_check': 'python tools/ui/build_p18_flow_bindings.py --check',
            'patch_gen': 'python make_generator_patch.py (temporarily writes patched generator, runs --out patched_from_generator.json, restores original byte-identically)',
            'script': f'python flow_state_compare.py --workers {args.workers} (default 4; parallel demo invocations only, deterministic)',
        },
        'tool_versions': tool_versions,
        'baseline_replay': {'summary': baseline_summary, 'rows': baseline_rows},
        'transition_suite': transition_suite,
        'patch_validation': patch_suite,
        'p18_stale_pin_audit': {
            'runtime_json_files_scanned': len(pin_files),
            'files': pin_files,
            'pins': PINS,
            'p18_agent36_flow_golden': p18_golden_audit,
            'p18_capture_evidence': p18_capture_audit,
        },
        'originals': originals_audit,
        'assets': assets_audit,
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    out_json = os.path.join(OUT_DIR, 'flow_state_compare.json')
    with open(out_json, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(output, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write('\n')

    # ---------------- concise summary text ----------------
    L = []
    A = L.append
    A('P05-C flow/state comparison summary (helper agent-6)')
    A('verdict: MISMATCH')
    A('')
    A('Inputs/tool:')
    A(f"  bindings sha256={tool_versions['bindings']['sha256']} bytes={tool_versions['bindings']['bytes']}")
    A(f"  demo exe sha256={tool_versions['demo_exe']['sha256']} bytes={tool_versions['demo_exe']['bytes']}")
    A(f"  patched bindings sha256={tool_versions['patched_bindings']['sha256']} bytes={tool_versions['patched_bindings']['bytes']} "
      f"generator-equal={patch_suite['patched_generated_equals_patched_bytes']} patch sha256={tool_versions['patch']['sha256']}")
    A(f"  fixture bundle: ui={tool_versions['bundle']['ui.dgpack'][:12]} fonts={tool_versions['bundle']['fonts.dgpack'][:12]} "
      f"textures={tool_versions['bundle']['textures.dgpack'][:12]} ({tool_versions['bundle']['textures.dgpack_bytes']} B fixture)")
    A('')
    A('1. Baseline replay (28 scenarios x2, no events):')
    A(f"  rc0 all={baseline_summary['all_rc_zero']} determinism={baseline_summary['determinism_count']}/{baseline_summary['scenarios']} "
      f"state_contract_matches={baseline_summary['state_contract_matches']}/{baseline_summary['scenarios']} "
      f"fnv_matches_sidecar={baseline_summary['fnv_matches_sidecar']}/{baseline_summary['scenarios']} last_errors_empty_all={baseline_summary['last_errors_all_empty']}")
    A(f"  FNV mismatches vs canonical sidecar (fixture-pack sprite gaps): {baseline_summary['fnv_mismatch_scenarios']}")
    for r in baseline_rows:
        if not r.get('fnv_matches_sidecar'):
            A(f"    {r['scenario']}: fresh={r['fresh_fnv1a64']} sidecar={r['sidecar_fnv1a64']} only_fresh_tex={r.get('texture_paths_only_fresh')} "
              f"unresolved_fresh={r.get('unresolved_fresh')} upload_failures={r.get('library_diff_fresh_vs_sidecar', {}).get('upload_failures')}")
    A('')
    A('2. Transition suite:')
    A(f"  cases run={transition_suite['cases_run']} rc_nonzero={transition_suite['rc_nonzero']}")
    A(f"  dispatch rules accepted in replay={rule_coverage['replay_accepted_rules']}/{rule_coverage['rules_total']} "
      f"uncovered={rule_coverage['replay_uncovered_rules']} static_unreachable={rule_coverage['static_unreachable_ids']} "
      f"diff={rule_coverage['diff_uncovered_vs_static_unreachable']}")
    for u in reach['statically_unreachable']:
        A(f"    UNREACHABLE {u['rule_id']} ({u['flow']}) guard='{u['guard']}' :: {u['reason']}")
    A('  Key rejected events (baseline):')
    for cid in ('title_continue_nosave', 'newgame_then_confirm', 'title_exit_confirm_yes', 'title_delete_confirm_yes',
                'game_menu_title_confirm_yes', 'game_menu_quit_scenario_yes', 'settings_confirm_scenario_yes',
                'trick_back', 'trick_game_menu_back', 'gameover_skip_retry', 'gameover_retry', 'title_delete_then_continue',
                'boot_lang_flow', 'newgame_cardnormal_confirm'):
        r = next(x for x in case_rows if x['id'] == cid)
        tr = ' ; '.join(f"{e['event']}:{'OK ' + str(e['rule_id']) if e['accepted'] else 'REJ ' + e['reason'][:60]}" for e in r['event_trail'])
        A(f"    {cid}: {tr} -> stack={r['final_stack']} trace={r['trace']} quit={r['quit_requested']}")
    A('')
    A('3. Patch proposal before/after (confirm_context seeds, difficulty seed, Continue has_save guard, trick_list back):')
    for r in patch_rows:
        if r['changed']:
            def brief(side):
                evs = ' '.join(f"{e['event']}:{'OK' if e['accepted'] else 'REJ'}({e['rule_id'] or e['reason'][:24]})" for e in side['event_trail'])
                return f"{evs} stack={side['stack']} trace={side['trace']} quit={side['quit']}"
            A(f"    {r['id']}:")
            A(f"      BEFORE {brief(r['before'])}")
            A(f"      AFTER  {brief(r['after'])}")
    A(f"  changed={len(patch_suite['changed_case_ids'])} unchanged={len(patch_suite['unchanged_case_ids'])} "
      f"unchanged_ids={patch_suite['unchanged_case_ids']}")
    A('')
    A('4. p18 flow sequences fresh replay (5):')
    for r in seq_rows:
        A(f"    {r['id']}: rc={r['rc']} all_events_accepted={r.get('all_events_accepted')} stack={r.get('fresh_stack')} "
          f"stack_matches_recorded={r.get('stack_matches_recorded')} fnv_fresh={r.get('fresh_fnv1a64')} fnv_recorded={r.get('recorded_fnv1a64')} "
          f"fnv_match={r.get('fnv_matches_recorded')} png_fresh={str(r.get('fresh_png_sha256'))[:16]} png_recorded={str(r.get('recorded_png_sha256'))[:16]} "
          f"png_match={r.get('png_matches_recorded')} states_match={r.get('states_match_recorded')} trace={r.get('fresh_trace')}")
    A('')
    A('5. Stale pin audit:')
    for f in pin_files:
        if f['hits']:
            A(f"    {f['file']}: {f['hits']}" + (f" old_title_fnv_lines={f['old_title_fnv_lines']}" if f.get('old_title_fnv_lines') else ''))
    A(f"  p18_agent36_flow_golden: match={p18_golden_audit['fnv_png_both_match']}/{p18_golden_audit['scenarios_total']} "
      f"stale={p18_golden_audit['stale_count']} matching_ids={p18_golden_audit['matching_ids']} "
      f"stack_mismatch={p18_golden_audit['stack_mismatch_ids']} focus_mismatch={p18_golden_audit['focus_mismatch_ids']}")
    A(f"    summary recorded={p18_golden_audit['summary_recorded']} computed_current={p18_golden_audit['summary_computed_current']} "
      f"findings.title_has_save_visual_change={p18_golden_audit['findings_title_has_save_visual_change_recorded']}")
    A(f"    locales: {p18_golden_audit['locales']['locale_count']} x 28={p18_golden_audit['locales']['scenario_locale_hashes_total']} "
      f"match_current={p18_golden_audit['locales']['match_current']} stale={p18_golden_audit['locales']['stale']}")
    A(f"  p18_capture_evidence: golden_frames match={p18_capture_audit['golden_frames_match']}/{p18_capture_audit['golden_frames_total']} "
      f"stale={p18_capture_audit['golden_frames_stale']} matching_ids={p18_capture_audit['golden_frames_matching_ids']}")
    A(f"    flow_sequences stale_hashes={p18_capture_audit['flow_sequences_hash_stale']}/{p18_capture_audit['flow_sequences_total']} "
      f"pairs stale={p18_capture_audit['pairs_stale']}/{p18_capture_audit['pairs_total']} stale_ids={p18_capture_audit['pairs_stale_ids']}")
    A(f"    summary aligned_pairs_invalid={p18_capture_audit['summary_audit']['aligned_pairs_invalid_scenario_ids']} "
      f"full_frame_fail_invalid={p18_capture_audit['summary_audit']['full_frame_fail_invalid_scenario_ids']} "
      f"mapping_counts={p18_capture_audit['summary_audit']['mapping_counts']}")
    A(f"    inputs sha check match={sum(1 for v in input_check.values() if v['match'])}/{len(input_check)} "
      f"renderer_exe_sha_recorded={str((ce.get('renderer') or {}).get('sha256'))[:16]} actual_demo_sha={tool_versions['demo_exe']['sha256'][:16]}")
    A('')
    A('6. Original captures / mapping:')
    A(f"  captures={originals_audit['original_captures_total']} (boot_title={len(boot_chain)}, late_flow={len(late_chain)}, p02={len(p02_chain)}) "
      f"p88_entries={originals_audit['p88_entries_total']} classes={class_counts}")
    A(f"  p88 ids missing from manifests={originals_audit['p88_ids_missing_from_manifests']} manifest shots missing from p88={originals_audit['manifest_shots_missing_from_p88']}")
    A(f"  mapped={originals_audit['mapped_entries']} distinct_scenarios={originals_audit['distinct_mapped_scenarios']} "
      f"no_port={originals_audit['no_port_scenario_count']} scenarios_without_originals={originals_audit['scenarios_without_originals']}")
    A(f"  no_port ids={[x['id'] for x in no_port]}")
    A('  collisions (>1 original shot -> 1 scenario):')
    for k, v in collisions.items():
        A(f"    {k}: {len(v)} shots {v}")
    A(f"  boot_title sequence: {[ (r['shot'], r['port_scenario']) for r in boot_chain ]}")
    A(f"  late_flow sequence: {[ (r['shot'], r['port_scenario']) for r in late_chain ]}")
    A(f"  p02 sequence: {[ (r['shot'], r['port_scenario']) for r in p02_chain ]}")
    A('')
    A('7. Asset/package coverage:')
    A(f"  original packages={assets_audit['original_packages_total']} screens={assets_audit['screens_count']} screen_pkgs={assets_audit['screen_packages_union']} "
      f"scenario_asset_refs={len(assets_audit['scenario_direct_asset_refs'])} flow_asset_refs={len(assets_audit['flow_asset_refs'])} "
      f"true_referenced={assets_audit['true_referenced_count']} unreferenced={assets_audit['unreferenced_count']} "
      f"unknown={assets_audit['unknown_referenced_not_in_original']}")
    A(f"  scenario ops={op_kinds}")
    A(f"  scenario direct assets not in screen pkgs={sorted(set(assets_audit['scenario_direct_asset_refs']) - screen_pkgs)}")
    A(f"  flow assets not in screen pkgs={sorted(set(assets_audit['flow_asset_refs']) - screen_pkgs)}")
    A(f"  unreferenced packages={unreferenced}")
    summary_path = os.path.join(OUT_DIR, 'flow_state_compare_summary.txt')
    with open(summary_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    print('\n'.join(L))
    print()
    print('wrote', out_json, os.path.getsize(out_json), 'bytes sha256', sha256_file(out_json))
    print('wrote', summary_path, os.path.getsize(summary_path), 'bytes sha256', sha256_file(summary_path))


if __name__ == '__main__':
    main()
