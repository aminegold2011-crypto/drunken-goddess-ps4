import difflib, hashlib, json, os, subprocess, sys

WT = r'C:\dgps4-a6\work\wt_par05'
P05C = r'C:\dgps4-a6\work\par05\p05c'
SRC = os.path.join(WT, 'tools', 'ui', 'build_p18_flow_bindings.py')
orig = open(SRC, 'rb').read()
text = orig.decode('utf-8')

REPS = [
    # 1. Seed default difficulty card (Straight/Normal, 0) on New Game entry.
    (
        '    rules.append(R("flow_03.no_save", "flow_03", ["title.new_game"],\n'
        '                   "top == title and not has_save",\n'
        '                   [push("difficulty_select")], "title.new_game (no save)"))\n',
        '    rules.append(R("flow_03.no_save", "flow_03", ["title.new_game"],\n'
        '                   "top == title and not has_save",\n'
        '                   [set_state("difficulty", 0), set_state("difficulty_selected", True),\n'
        '                    push("difficulty_select")], "title.new_game (no save)"))\n',
    ),
    (
        '    rules.append(R("flow_04.yes", "flow_04", ["settings_confirm.yes"],\n'
        '                   "top == settings_confirm and confirm_context == new_game",\n'
        '                   [pop(), push("difficulty_select")], "title.new_game (has_save)"))\n',
        '    rules.append(R("flow_04.yes", "flow_04", ["settings_confirm.yes"],\n'
        '                   "top == settings_confirm and confirm_context == new_game",\n'
        '                   [pop(), set_state("difficulty", 0), set_state("difficulty_selected", True),\n'
        '                    push("difficulty_select")], "title.new_game (has_save)"))\n',
    ),
    # 2. Continue requires an existing save (original: Continue disabled until autosave).
    (
        '    rules.append(R("flow_05.continue", "flow_05", ["title.continue"],\n'
        '                   "top == title and not has_challenge_save",\n'
        '                   [replace_root("main_hud", entry="continue")], "title.continue"))\n',
        '    rules.append(R("flow_05.continue", "flow_05", ["title.continue"],\n'
        '                   "top == title and has_save and not has_challenge_save",\n'
        '                   [replace_root("main_hud", entry="continue")], "title.continue"))\n',
    ),
    # 3. Trick list Back (Back button / ESC) returns to the pause menu.
    (
        '    rules.append(R("flow_18.setting", "flow_18", ["game_menu.setting"], "top == game_menu",\n'
        '                   [push("settings")], "game_menu.trick_list/setting"))\n',
        '    rules.append(R("flow_18.setting", "flow_18", ["game_menu.setting"], "top == game_menu",\n'
        '                   [push("settings")], "game_menu.trick_list/setting"))\n'
        '    rules.append(R("flow_18.back", "flow_18", ["trick_list.back", "game_menu.back"],\n'
        '                   "top == trick_list", [pop()], "game_menu.trick_list/setting"))\n',
    ),
    # 4. Confirm-dialog scenarios must carry the confirm_context that their
    #    live flow rules set when pushing the dialog.
    (
        '    add("title_exit_confirm",\n'
        '        "Quit-game confirm over title (WB_Setting_Confirm, SYS_05BTN_TTL_090)",\n'
        '        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings_confirm"}],\n',
        '    add("title_exit_confirm",\n'
        '        "Quit-game confirm over title (WB_Setting_Confirm, SYS_05BTN_TTL_090)",\n'
        '        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings_confirm"},\n'
        '         {"op": "set_state", "name": "confirm_context", "value": "exit"}],\n',
    ),
    (
        '    add("title_delete_confirm",\n'
        '        "Delete-save confirm over title (WB_Setting_Confirm, SYS_05BTN_TTL_071)",\n'
        '        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings_confirm"}],\n',
        '    add("title_delete_confirm",\n'
        '        "Delete-save confirm over title (WB_Setting_Confirm, SYS_05BTN_TTL_071)",\n'
        '        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings_confirm"},\n'
        '         {"op": "set_state", "name": "has_save", "value": True},\n'
        '         {"op": "set_state", "name": "confirm_context", "value": "delete_save"}],\n',
    ),
    (
        '    add("settings_confirm", "Apply-settings confirm over settings (WB_Setting_Confirm, SYS_05BTN_SET_060)",\n'
        '        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings"},\n'
        '         {"op": "push", "screen": "settings_confirm"}],\n',
        '    add("settings_confirm", "Apply-settings confirm over settings (WB_Setting_Confirm, SYS_05BTN_SET_060)",\n'
        '        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings"},\n'
        '         {"op": "push", "screen": "settings_confirm"},\n'
        '         {"op": "set_state", "name": "confirm_context", "value": "settings"}],\n',
    ),
    (
        '        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_menu"},\n'
        '         {"op": "push", "screen": "settings_confirm"}],\n',
        '        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_menu"},\n'
        '         {"op": "push", "screen": "settings_confirm"},\n'
        '         {"op": "set_state", "name": "confirm_context", "value": "game_menu_title"}],\n',
    ),
    (
        '        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_menu"},\n'
        '         {"op": "push", "screen": "game_menu_quit"}],\n',
        '        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_menu"},\n'
        '         {"op": "push", "screen": "game_menu_quit"},\n'
        '         {"op": "set_state", "name": "confirm_context", "value": "game_menu_quit"}],\n',
    ),
]

for i, (old, new) in enumerate(REPS):
    n = text.count(old)
    if n != 1:
        print(f'replacement {i} count={n}')
        sys.exit(1)
    text = text.replace(old, new)

patched = text.encode('utf-8')
p_patched = os.path.join(P05C, 'patched_build_p18_flow_bindings.py')
open(p_patched, 'wb').write(patched)

diff = list(difflib.unified_diff(
    orig.decode('utf-8').splitlines(keepends=True),
    text.splitlines(keepends=True),
    fromfile='a/tools/ui/build_p18_flow_bindings.py',
    tofile='b/tools/ui/build_p18_flow_bindings.py',
    n=3,
))
patch_path = os.path.join(P05C, 'p05c_flow_fix.patch')
open(patch_path, 'w', encoding='utf-8', newline='\n').write(''.join(diff))

# Verify generator reproducibility: temporarily install patched generator,
# generate --out to a separate file, restore the original generator byte-for-byte.
backup = orig
out_gen = os.path.join(P05C, 'patched_from_generator.json')
try:
    open(SRC, 'wb').write(patched)
    r = subprocess.run([sys.executable, SRC, '--out', out_gen], cwd=WT, capture_output=True, text=True)
    print('generator rc', r.returncode, r.stdout.strip()[-300:], r.stderr.strip()[-300:])
finally:
    open(SRC, 'wb').write(backup)
    restored = open(SRC, 'rb').read()
    print('generator restored byte-identical:', restored == orig, hashlib.sha256(restored).hexdigest())

gen_bytes = open(out_gen, 'rb').read()
json_bytes = open(os.path.join(P05C, 'patched_bindings.json'), 'rb').read()
print('generator vs json-transform patched bindings identical:', gen_bytes == json_bytes,
      'generator_sha', hashlib.sha256(gen_bytes).hexdigest(),
      'script_sha', hashlib.sha256(json_bytes).hexdigest(),
      'bytes', len(gen_bytes))
print('patch', patch_path, len(open(patch_path, 'rb').read()), hashlib.sha256(open(patch_path, 'rb').read()).hexdigest())
