#!/usr/bin/env python3
"""Build the p18 real UI flow-runtime bindings.

Output: analysis/ui/runtime/p18_flow_bindings.json (schema dgps4.ui_flow_bindings/1)

Inputs (all committed, deterministic):
  * analysis/ui/recovered_ui_flow.json        (task p10: 18 screens, 37 flows, nav, text)
  * analysis/ui/inputs/p44/ui_nav_rules.json  (task p44: 14 navigation owners, edges, overrides)
  * analysis/ui/inputs/p53/blueprint_evidence.json (task p53: timers, handle ops, anim calls)
  * analysis/ui/layouts/widgets/**/*.json     (cooked widget trees + animations)
  * analysis/rev/captures/golden_manifest.json (p02 curated screenshots: scenario provenance)

The scenarios section is an explicit, reviewable list of widget-state overrides
used to render real screens with the flow runtime for evidence captures. Every
override path is validated against a Python re-implementation of the C++
embedded-widget expansion (ui_extracted.cpp expand_embedded_widgets); overrides
that reference a missing widget make generation fail.

Usage:
  python tools/ui/build_p18_flow_bindings.py            # write JSON
  python tools/ui/build_p18_flow_bindings.py --check    # exit 1 if stale
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.ui_flow_bindings/1"
GENERATOR = "tools/ui/build_p18_flow_bindings.py"
ROOT = Path(__file__).resolve().parents[2]

SCREEN_ASSET = {
    "boot": "WB_Boot",
    "language_select": "WB_LanguageSelect",
    "title": "WB_Title",
    "credits": "WB_Credits",
    "difficulty_select": "WB_DifficultySelect",
    "settings": "WB_Setting",
    "settings_confirm": "WB_Setting_Confirm",
    "main_hud": "WB_MainGame",
    "game_menu": "WB_GameMenu",
    "game_menu_quit": "WB_GameMenu_QuitDialogue",
    "trick_list": "WB_TrickList",
    "game_over": "WB_GameOver",
    "ending": "WB_Ending",
    "ending_kari": "WB_Ending_Kari",
    "choice": "WB_Choise",
    "choice_simple": "WB_ChoiseSimple",
    "tips": "WB_TipsList",
    "comic": "WB_ComicEvent",
}

SCREEN_LAYER = {
    "boot": "root",
    "language_select": "modal",
    "title": "root",
    "credits": "modal",
    "difficulty_select": "modal",
    "settings": "modal",
    "settings_confirm": "modal",
    "main_hud": "root",
    "game_menu": "overlay",
    "game_menu_quit": "overlay",
    "trick_list": "overlay",
    "game_over": "overlay",
    "ending": "overlay",
    "ending_kari": "overlay",
    "choice": "modal",
    "choice_simple": "modal",
    "tips": "modal",
    "comic": "overlay",
}

# Executable dispatch rules projected from the p10 `result` strings (kept
# verbatim in each flow record as `result`). Guards use a small expression
# language evaluated by src/ui/flow/ui_flow_runtime.cpp:
#   identifier, "not"/"!", "&&"/"||", "==", "!=", parentheses.
# Left-hand identifiers read runtime state; right-hand identifiers are literal
# strings. Built-ins: top (top screen id), stack_depth, always, never.
# See docs/ui/p18_real_flow_runtime.md.

SCREEN_EXTRA = {
    "settings_confirm": {
        "message_widget": "CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
    },
    "game_menu_quit": {
        "message_widget": "Root/WB_MainGame_DialogueText/HorizontalBox_0/WidgetSwitcher_0/Overlay_54/TextBlock_1Line",
        "message_switcher": "Root/WB_MainGame_DialogueText/HorizontalBox_0/WidgetSwitcher_0",
        "message_switcher_index": 0,
    },
}

SETTINGS_SWITCHER = "Root/PanelOverlay/Content/UINavSwitcher"


def push(target, **kw):
    d = {"op": "push", "target": target}
    d.update(kw)
    return d


def replace_root(target, **kw):
    d = {"op": "replace_root", "target": target}
    d.update(kw)
    return d


def pop():
    return {"op": "pop"}


def set_state(name, value):
    return {"op": "set_state", "target": name, "value": value}


def clear_state(name):
    return {"op": "clear_state", "target": name}


def trace(name, detail=None):
    d = {"op": "trace", "target": name}
    if detail is not None:
        d["detail"] = detail
    return d


def reject(reason):
    return {"op": "reject", "target": reason}


def dispatch(event):
    return {"op": "dispatch", "target": event}


def launch(url):
    return {"op": "launch_url", "target": url}


def focus(alias):
    return {"op": "focus", "target": alias}


def present(target):
    """Ensure `target` is mounted: push it when no layer with that id exists."""
    return {"op": "present", "target": target}


def switcher(path, index):
    return {"op": "set_switcher_index", "path": path, "index": index}


def R(rule_id, flow, events, guard, actions, trigger):
    return {
        "id": rule_id,
        "flow": flow,
        "trigger": trigger,
        "events": list(events),
        "guard": guard,
        "actions": actions,
    }


def build_rules(flow_doc: dict) -> list[dict]:
    """Ordered dispatch rules. First rule whose event matches and guard passes wins."""
    urls = {u.get("url", ""): u for u in flow_doc.get("urls", [])}

    def url_ref(pred, label):
        for url, rec in urls.items():
            if pred(url):
                refs = rec.get("references") or []
                return url, (refs[0] if refs else None)
        raise SystemExit(f"p10 urls table has no entry matching {label}")

    url_discord, ref_discord = url_ref(lambda u: "discord" in u, "discord")
    url_twitter, ref_twitter = url_ref(lambda u: "x.com" in u or "twitter" in u, "twitter")
    url_issue, ref_issue = url_ref(lambda u: "steamcommunity" in u or "issues" in u, "issue")
    url_guide, ref_guide = url_ref(
        lambda u: "news-detail" in u or "guide" in u or "steamcommunity.com/sharedfiles" in u,
        "stream_guide")

    def launch_rule(rule_id, event, url, ref, label):
        del label, ref
        act = launch(url)
        return R(rule_id, "flow_10", [event], "top == title", [act],
                 "title.discord/twitter/issue/stream_guide")

    rules: list[dict] = []
    rules.append(R("flow_01.boot_finished", "flow_01", ["boot_finished"], "always",
                   [replace_root("title")], "boot_finished"))

    rules.append(R("flow_02.request", "flow_02", ["language_select_requested"], "always",
                   [push("language_select")], "language_select_requested"))
    rules.append(R("flow_02.confirm", "flow_02", ["language_select.confirm"],
                   "top == language_select",
                   [set_state("language_confirmed", True), pop()], "language_select_requested"))

    rules.append(R("flow_03.no_save", "flow_03", ["title.new_game"],
                   "top == title and not has_save",
                   [push("difficulty_select")], "title.new_game (no save)"))
    rules.append(R("flow_04.has_save", "flow_04", ["title.new_game"],
                   "top == title and has_save",
                   [push("settings_confirm", context="new_game",
                         message_key="SYS_05BTN_TTL_080")], "title.new_game (has_save)"))
    rules.append(R("flow_04.yes", "flow_04", ["settings_confirm.yes"],
                   "top == settings_confirm and confirm_context == new_game",
                   [pop(), push("difficulty_select")], "title.new_game (has_save)"))
    rules.append(R("flow_04.no", "flow_04", ["settings_confirm.no"],
                   "top == settings_confirm and confirm_context == new_game",
                   [pop(), trace("new_game_overwrite_cancelled")], "title.new_game (has_save)"))

    rules.append(R("flow_05.challenge", "flow_05", ["title.continue"],
                   "top == title and has_challenge_save",
                   [push("choice_simple", context="challenge_continue")], "title.continue"))
    rules.append(R("flow_05.continue", "flow_05", ["title.continue"],
                   "top == title and not has_challenge_save",
                   [replace_root("main_hud", entry="continue")], "title.continue"))
    rules.append(R("flow_06.challenge", "flow_06", ["title.challenge"],
                   "top == title and challenge_unlocked",
                   [replace_root("main_hud", entry="challenge")], "title.challenge"))
    rules.append(R("flow_07.settings", "flow_07", ["title.setting"], "top == title",
                   [push("settings")], "title.setting"))

    rules.append(R("flow_08.exit", "flow_08", ["title.exit"], "top == title",
                   [push("settings_confirm", context="exit",
                         message_key="SYS_05BTN_TTL_090")], "title.exit"))
    rules.append(R("flow_08.yes", "flow_08", ["settings_confirm.yes"],
                   "top == settings_confirm and confirm_context == exit",
                   [set_state("quit_requested", True), trace("quit", "QuitGame"), pop()],
                   "title.exit"))
    rules.append(R("flow_08.no", "flow_08", ["settings_confirm.no"],
                   "top == settings_confirm and confirm_context == exit",
                   [pop()], "title.exit"))

    rules.append(R("flow_09.delete_save", "flow_09", ["title.delete_save"],
                   "top == title and has_save",
                   [push("settings_confirm", context="delete_save",
                         message_key="SYS_05BTN_TTL_071")], "title.delete_save"))
    rules.append(R("flow_09.yes", "flow_09", ["settings_confirm.yes"],
                   "top == settings_confirm and confirm_context == delete_save",
                   [clear_state("has_save"), clear_state("has_challenge_save"), pop()],
                   "title.delete_save"))
    rules.append(R("flow_09.no", "flow_09", ["settings_confirm.no"],
                   "top == settings_confirm and confirm_context == delete_save", [pop()],
                   "title.delete_save"))

    rules.append(launch_rule("flow_10.discord", "title.discord", url_discord, ref_discord,
                             "discord"))
    rules.append(launch_rule("flow_10.twitter", "title.twitter", url_twitter, ref_twitter,
                             "twitter"))
    rules.append(launch_rule("flow_10.issue", "title.issue", url_issue, ref_issue, "issue"))
    rules.append(launch_rule("flow_10.stream_guide", "title.stream_guide", url_guide,
                             ref_guide, "stream_guide"))

    rules.append(R("flow_11.credits", "flow_11", ["title.credits"], "top == title",
                   [push("credits")], "title.credits"))
    rules.append(R("flow_11.back", "flow_11", ["credits.back"], "top == credits", [pop()],
                   "title.credits"))

    rules.append(R("flow_12.card_normal", "flow_12", ["difficulty.card_normal"],
                   "top == difficulty_select",
                   [set_state("difficulty", 0), set_state("difficulty_selected", True)],
                   "difficulty.card_normal/card_hard"))
    rules.append(R("flow_12.card_hard", "flow_12", ["difficulty.card_hard"],
                   "top == difficulty_select",
                   [set_state("difficulty", 1), set_state("difficulty_selected", True)],
                   "difficulty.card_normal/card_hard"))
    rules.append(R("flow_12.yes", "flow_12", ["difficulty.confirm", "difficulty.yes"],
                   "top == difficulty_select and difficulty_selected",
                   [replace_root("main_hud", entry="new_game"), trace("level_start")],
                   "difficulty.card_normal/card_hard"))
    rules.append(R("flow_12.no", "flow_12", ["difficulty.back", "difficulty.no"],
                   "top == difficulty_select", [pop()], "difficulty.card_normal/card_hard"))

    rules.append(R("flow_13.tab_basic", "flow_13", ["settings.tab_basic"], "top == settings",
                   [set_state("settings_page", 0), switcher(SETTINGS_SWITCHER, 0)],
                   "settings.tabs"))
    rules.append(R("flow_13.tab_sound", "flow_13", ["settings.tab_sound"], "top == settings",
                   [set_state("settings_page", 1), switcher(SETTINGS_SWITCHER, 1)],
                   "settings.tabs"))
    rules.append(R("flow_13.tab_language", "flow_13", ["settings.tab_language"],
                   "top == settings",
                   [set_state("settings_page", 2), switcher(SETTINGS_SWITCHER, 2)],
                   "settings.tabs"))

    rules.append(R("flow_14.row_cycle", "flow_14", ["settings.row_cycle"], "top == settings",
                   [trace("settings_row_cycle")], "settings.rows"))
    rules.append(R("flow_15.reset_defaults", "flow_15", ["settings.reset_defaults"],
                   "top == settings", [trace("settings_reset_tab")], "settings.reset_defaults"))

    rules.append(R("flow_16.decide", "flow_16", ["settings.decide"], "top == settings",
                   [push("settings_confirm", context="settings",
                         message_key="SYS_05BTN_SET_060")], "settings.decide"))
    rules.append(R("flow_16.yes", "flow_16", ["settings_confirm.yes"],
                   "top == settings_confirm and confirm_context == settings",
                   [trace("settings_commit"), pop()], "settings.decide"))
    rules.append(R("flow_16.no", "flow_16", ["settings_confirm.no"],
                   "top == settings_confirm and confirm_context == settings",
                   [trace("settings_discard"), pop()], "settings.decide"))
    rules.append(R("flow_16.back", "flow_16", ["settings.back"], "top == settings", [pop()],
                   "settings.decide"))

    rules.append(R("flow_17.blocked", "flow_17", ["main_hud.open_game_menu"],
                   "blocks_game_menu", [reject("game_menu_blocked")],
                   "main_hud.open_game_menu"))
    rules.append(R("flow_17.open", "flow_17", ["main_hud.open_game_menu"],
                   "not blocks_game_menu", [push("game_menu")], "main_hud.open_game_menu"))

    rules.append(R("flow_18.trick_list", "flow_18", ["game_menu.trick_list"],
                   "top == game_menu", [push("trick_list")], "game_menu.trick_list/setting"))
    rules.append(R("flow_18.setting", "flow_18", ["game_menu.setting"], "top == game_menu",
                   [push("settings")], "game_menu.trick_list/setting"))

    rules.append(R("flow_19.title_button", "flow_19", ["game_menu.title_button"],
                   "top == game_menu",
                   [push("settings_confirm", context="game_menu_title",
                         message_key="SYS_05BTN_MNU_040")], "game_menu.title_button"))
    rules.append(R("flow_19.yes", "flow_19", ["settings_confirm.yes"],
                   "top == settings_confirm and confirm_context == game_menu_title",
                   [replace_root("title")], "game_menu.title_button"))
    rules.append(R("flow_19.no", "flow_19", ["settings_confirm.no"],
                   "top == settings_confirm and confirm_context == game_menu_title", [pop()],
                   "game_menu.title_button"))

    rules.append(R("flow_20.quit_button", "flow_20", ["game_menu.quit_button"],
                   "top == game_menu",
                   [push("game_menu_quit", context="game_menu_quit",
                         message_key="SYS_05BTN_MNU_041")], "game_menu.quit_button"))
    rules.append(R("flow_20.yes", "flow_20", ["game_menu_quit.yes", "settings_confirm.yes"],
                   "top == game_menu_quit and confirm_context == game_menu_quit",
                   [set_state("quit_requested", True), pop()], "game_menu.quit_button"))
    rules.append(R("flow_20.no", "flow_20", ["game_menu_quit.no", "settings_confirm.no"],
                   "top == game_menu_quit and confirm_context == game_menu_quit", [pop()],
                   "game_menu.quit_button"))

    rules.append(R("flow_21.back", "flow_21", ["game_menu.back"], "top == game_menu", [pop()],
                   "game_menu.back"))

    rules.append(R("flow_22.game_over", "flow_22", ["game_over_triggered"], "always",
                   [push("game_over"), clear_state("game_over_choice")], "game_over_triggered"))
    rules.append(R("flow_23.choice_ready", "flow_23", ["game_over_choice_ready"], "always",
                   [set_state("game_over_choice", True), present("choice"),
                    focus("game_over.title_screen")], "game_over_choice_ready"))
    rules.append(R("flow_24.skip_reveal", "flow_24", ["game_over.skip"],
                   "not game_over_choice",
                   [set_state("game_over_choice", True), present("choice"),
                    focus("game_over.title_screen")], "game_over.skip"))
    rules.append(R("flow_24.skip_already", "flow_24", ["game_over.skip"], "game_over_choice",
                   [trace("choice_already_revealed")], "game_over.skip"))
    rules.append(R("flow_25.retry", "flow_25", ["game_over.retry"], "top == game_over",
                   [trace("retry"), set_state("reset_progress", True),
                    replace_root("main_hud", entry="retry")], "game_over.retry"))
    rules.append(R("flow_26.title_screen", "flow_26", ["game_over.title_screen"],
                   "top == game_over",
                   [trace("OpenLevel", "Boot"), replace_root("title")], "game_over.title_screen"))

    rules.append(R("flow_27.choice", "flow_27", ["choice_requested"], "always",
                   [push("choice"), clear_state("choice_outcome")], "choice_requested"))
    rules.append(R("flow_28.left", "flow_28", ["choice.left"], "top == choice",
                   [set_state("choice_outcome", "left"), pop()], "choice.left/right"))
    rules.append(R("flow_28.right", "flow_28", ["choice.right"], "top == choice",
                   [set_state("choice_outcome", "right"), pop()], "choice.left/right"))

    rules.append(R("flow_29.challenge_choice", "flow_29", ["challenge_choice_requested"],
                   "always",
                   [push("choice_simple", context="challenge_choice"),
                    clear_state("choice_outcome")],
                   "challenge_choice_requested / title.continue challenge"))

    rules.append(R("flow_30.option_continue", "flow_30", ["choice_simple.option"],
                   "top == choice_simple and choice_context == challenge_continue",
                   [set_state("choice_outcome", "option"), pop(),
                    replace_root("main_hud", entry="continue"), trace("level_start")],
                   "choice_simple.option"))
    rules.append(R("flow_30.option_challenge", "flow_30", ["choice_simple.option"],
                   "top == choice_simple and choice_context == challenge_choice",
                   [set_state("choice_outcome", "option"), pop(),
                    replace_root("main_hud", entry="challenge"), trace("level_start")],
                   "choice_simple.option"))
    rules.append(R("flow_30.option", "flow_30", ["choice_simple.option"],
                   "top == choice_simple",
                   [set_state("choice_outcome", "option"), pop()], "choice_simple.option"))

    rules.append(R("flow_31.new_game", "flow_31", ["choice_simple.new_game"],
                   "top == choice_simple",
                   [set_state("choice_outcome", "new_game"), pop(),
                    dispatch("title.new_game")], "choice_simple.new_game"))

    rules.append(R("flow_32.ending", "flow_32", ["ending_requested"], "always",
                   [push("ending")], "ending_requested / ending_kari_requested"))
    rules.append(R("flow_32.ending_kari", "flow_32", ["ending_kari_requested"], "always",
                   [push("ending_kari")], "ending_requested / ending_kari_requested"))
    rules.append(R("flow_33.ending_kari_finished", "flow_33", ["ending_kari_finished"],
                   "top == ending_kari", [pop(), push("game_over")],
                   "ending_kari_finished"))
    rules.append(R("flow_34.ending_finished", "flow_34", ["ending_finished"],
                   "top == ending",
                   [replace_root("title"), clear_state("blocks_game_menu"),
                    clear_state("game_over_choice"), clear_state("reset_progress"),
                    trace("ending_policy", "return_to_title")], "ending_finished"))

    rules.append(R("flow_35.tips", "flow_35", ["tip_requested"], "always",
                   [push("tips"), set_state("tips_page", 0)], "tip_requested"))
    rules.append(R("flow_35.back", "flow_35", ["tips.back"], "top == tips", [pop()],
                   "tip_requested"))
    rules.append(R("flow_35.next_page", "flow_35", ["tips.next_page"], "top == tips",
                   [trace("tips_next_wrap")], "tip_requested"))
    rules.append(R("flow_35.prev_page", "flow_35", ["tips.prev_page"], "top == tips",
                   [trace("tips_prev_wrap")], "tip_requested"))

    rules.append(R("flow_36.comic", "flow_36", ["comic_requested"], "always",
                   [push("comic"), set_state("comic_skip_armed", False)], "comic_requested"))
    rules.append(R("flow_36.skip", "flow_36", ["comic.skip"], "top == comic",
                   [set_state("comic_skip_armed", True), trace("comic_skip_subsystem")],
                   "comic_requested"))
    rules.append(R("flow_37.comic_finished", "flow_37", ["comic_finished"], "top == comic",
                   [pop()], "comic_finished"))

    # Evidence references for the URL table are attached to the flow_10 rules.
    refs = {"flow_10.discord": ref_discord, "flow_10.twitter": ref_twitter,
            "flow_10.issue": ref_issue, "flow_10.stream_guide": ref_guide}
    for rule in rules:
        ref = refs.get(rule["id"])
        if ref:
            rule["url_reference"] = ref
    return rules


INITIAL_STATE = {
    "has_save": False,
    "has_challenge_save": False,
    "challenge_unlocked": False,
    "blocks_game_menu": False,
    "language_confirmed": False,
    "difficulty": 0,
    "difficulty_selected": False,
    "quit_requested": False,
    "settings_page": 0,
    "reset_progress": False,
    "game_over_choice": False,
    "choice_context": "",
    "choice_outcome": "",
    "confirm_context": "",
    "comic_skip_armed": False,
    "tips_page": 0,
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Layouts:
    """Cooked widget layouts + embedded-expansion path simulation."""

    def __init__(self, repo: Path):
        self.repo = repo
        self.docs = {}
        for path in sorted((repo / "analysis/ui/layouts/widgets").glob("**/*.json")):
            doc = load_json(path)
            asset = doc.get("asset_name")
            if asset and asset not in self.docs:
                self.docs[asset] = doc
        self._expanded = {}

    def doc(self, asset: str):
        return self.docs.get(asset)

    def expanded_paths(self, asset: str) -> dict[str, dict]:
        if asset in self._expanded:
            return self._expanded[asset]
        doc = self.docs.get(asset)
        out: dict[str, dict] = {}
        if not doc:
            self._expanded[asset] = out
            return out

        def add_template(outer_path: str, outer_class: str, base: str, depth: int):
            child = self.docs.get(base)
            if not child or depth > 8:
                return
            root = child.get("root_widget")
            prefix = root + "/"
            for w in child.get("widgets", []):
                p = w["path"]
                if p == root:
                    continue
                if not p.startswith(prefix):
                    continue
                rel = p[len(prefix):]
                new_path = outer_path + "/" + rel
                if new_path in out:
                    continue
                entry = dict(w)
                entry["path"] = new_path
                out[new_path] = entry
                cls = w.get("class", "")
                if cls.endswith("_C"):
                    nested = cls[:-2]
                    # avoid cycles
                    if nested != outer_class and depth < 8:
                        add_template(new_path, cls, nested, depth + 1)

        for w in doc.get("widgets", []):
            out[w["path"]] = w
        # expand embedded widget classes (visit until no new expansions)
        changed = True
        guard = 0
        while changed and guard < 12:
            changed = False
            guard += 1
            for p, w in list(out.items()):
                cls = w.get("class", "")
                if cls.endswith("_C") and not w.get("_expanded"):
                    base = cls[:-2]
                    if base in self.docs and base != doc.get("asset_name"):
                        before = len(out)
                        add_template(p, cls, base, 1)
                        w["_expanded"] = True
                        if len(out) != before:
                            changed = True
        self._expanded[asset] = out
        return out

    def get(self, asset: str, path: str) -> dict:
        paths = self.expanded_paths(asset)
        if path not in paths:
            raise SystemExit(f"scenario path not found in {asset}: {path}")
        return paths[path]


def parse_trigger_tokens(trigger: str, screen_ids: list[str]) -> list[dict]:
    """Same tokenization as p18_agent49_audit.py (atomic trigger tokens)."""
    base = re.sub(r"\([^)]*\)", "", str(trigger))
    tokens = []
    last_screen = None
    for piece in re.split(r"\s*/\s*|,\s*", base):
        piece = piece.strip()
        if not piece:
            continue
        head = piece.split(".", 1)[0]
        if "." in piece and head in screen_ids:
            last_screen = head
        elif last_screen is not None and "." not in piece and " " not in piece and re.fullmatch(r"[a-z_]+", piece):
            piece = f"{last_screen}.{piece}"
        else:
            last_screen = None
        tokens.append(piece)
    return tokens


def build() -> dict:
    flow_doc = load_json(ROOT / "analysis/ui/recovered_ui_flow.json")
    nav_raw = load_json(ROOT / "analysis/ui/inputs/p44/ui_nav_rules.json")
    p53 = load_json(ROOT / "analysis/ui/inputs/p53/blueprint_evidence.json")
    golden = load_json(ROOT / "analysis/rev/captures/golden_manifest.json")
    layouts = Layouts(ROOT)

    # ---------------- screens ----------------
    screens = []
    screen_ids = [s["id"] for s in flow_doc["screens"]]
    for s in sorted(flow_doc["screens"], key=lambda x: x["id"]):
        sid = s["id"]
        asset = SCREEN_ASSET.get(sid)
        doc = layouts.doc(asset) if asset else None
        anims = []
        if doc:
            for a in doc.get("animations", []):
                anims.append(a.get("display_label") or a.get("name"))
        rec = {
            "id": sid,
            "kind": s.get("kind"),
            "layer": SCREEN_LAYER.get(sid, s.get("kind")),
            "description": s.get("description"),
            "mount_asset": asset,
            "root_widget": doc.get("root_widget") if doc else None,
            "widget_count": len(doc.get("widgets", [])) if doc else 0,
            "controls": s.get("controls", []),
            "bundle_screens": s.get("bundle_screens", []),
            "bundled_primary_packages": s.get("bundled_primary_packages", []),
            "packages": s.get("packages", []),
            "totals": s.get("totals", {}),
            "animations": sorted(a for a in anims if a),
        }
        rec.update(SCREEN_EXTRA.get(sid, {}))
        screens.append(rec)

    # ---------------- flows + dispatch rules ----------------
    dispatch_rules = build_rules(flow_doc)
    rules_by_flow: dict[str, list[dict]] = {}
    for rule in dispatch_rules:
        rules_by_flow.setdefault(rule["flow"], []).append(rule)
    flow_ids = {f["id"] for f in flow_doc["flows"]}
    missing_rules = sorted(flow_ids - set(rules_by_flow))
    extra_rules = sorted(set(rules_by_flow) - flow_ids)
    if missing_rules or extra_rules:
        raise SystemExit(f"dispatch rule/flow mismatch: missing={missing_rules} extra={extra_rules}")
    flows = []
    for f in sorted(flow_doc["flows"], key=lambda x: x.get("index", 0)):
        fid = f["id"]
        tokens = parse_trigger_tokens(f["trigger"], screen_ids)
        evidence = f.get("evidence") or ""
        refs = sorted(set(re.findall(r"\bG\d{2,}\b", " ".join(
            [str(f.get("trigger", "")), str(f.get("result", "")), evidence]))))
        flow_rules = rules_by_flow.get(fid, [])
        events = []
        for r in flow_rules:
            for ev in r["events"]:
                if ev not in events:
                    events.append(ev)
        actions = []
        for r in flow_rules:
            for act in r["actions"]:
                if act not in actions:
                    actions.append(act)
        flows.append({
            "id": fid,
            "index": f.get("index"),
            "status": f.get("status"),
            "trigger": f.get("trigger"),
            "trigger_tokens": tokens,
            "trigger_screens": f.get("trigger_screens", []),
            "result": f.get("result"),
            "evidence": evidence,
            "state_machine_refs": refs,
            "events": events,
            "guards": [r["guard"] for r in flow_rules],
            "rules": flow_rules,
            "actions": actions,
        })

    # ---------------- navigation ----------------
    rules = []
    unified = []
    for r in nav_raw["rules"]:
        pkg = r.get("package")
        owner = r.get("navigation_export_widget_path") or r.get("owner_widget") or r.get("navigation_export_name")
        configured = {}
        for direction in sorted(r.get("directions_configured", {})):
            d = r["directions_configured"][direction]
            configured[direction] = {"rule": d.get("rule"), "target_widget": d.get("target_widget")}
            unified.append({
                "source": "serialized_rule", "package": pkg, "owner": owner,
                "direction": direction, "rule": d.get("rule"),
                "target_widget": d.get("target_widget"),
            })
        rules.append({
            "package": pkg,
            "owner_widget": owner,
            "navigation_export_name": r.get("navigation_export_name"),
            "blueprint_class": r.get("blueprint_class"),
            "directions_configured": configured,
            "directions_unset": sorted(r.get("directions_unset", [])),
        })
    rules.sort(key=lambda r: (r["package"] or "", r["owner_widget"] or ""))

    edges = []
    for e in nav_raw["explicit_edges"]:
        src = e.get("source", "")
        edges.append({
            "package": e.get("package"),
            "owner": e.get("owner_widget"),
            "direction": e.get("direction"),
            "target_widget": e.get("target_widget"),
            "target_expr": e.get("target_expr"),
            "kind": "runtime" if "runtime" in src else "serialized",
            "source": src,
            "function": e.get("function"),
            "bytecode_offset": e.get("bytecode_offset"),
        })
    edges.sort(key=lambda e: (e["package"] or "", e["direction"] or "", e["owner"] or "",
                              e["kind"], e["target_widget"] or "", e["target_expr"] or ""))

    overrides = []
    for o in nav_raw.get("runtime_overrides", []):
        rec = {
            "package": o.get("package"),
            "function": o.get("function"),
            "bytecode_offset": o.get("bytecode_offset"),
            "direction": o.get("direction"),
            "direction_enum_value": o.get("direction_enum_value"),
            "owner_expr": o.get("owner_expr"),
            "target_expr": o.get("target_expr"),
            "target_widget": o.get("target_widget"),
        }
        overrides.append(rec)
        unified.append({
            "source": "runtime_override", "package": rec["package"],
            "owner": rec["owner_expr"], "direction": rec["direction"],
            "rule": "Explicit", "target_widget": rec["target_widget"],
            "target_expr": rec["target_expr"], "function": rec["function"],
            "bytecode_offset": rec["bytecode_offset"],
        })
    overrides.sort(key=lambda o: (o["package"] or "",
                                  o["bytecode_offset"] if isinstance(o["bytecode_offset"], int) else -1,
                                  o["direction"] or ""))
    unified.sort(key=lambda u: (u["package"] or "", u["direction"] or "", u["owner"] or "", u["source"]))
    unique_keys = {(u["package"], u["owner"], u["direction"]) for u in unified}
    rules_by_kind: dict[str, int] = {}
    for r in rules:
        for d in r["directions_configured"].values():
            rules_by_kind[d["rule"]] = rules_by_kind.get(d["rule"], 0) + 1

    navigation = {
        "rules": rules,
        "explicit_edges": edges,
        "runtime_overrides": overrides,
        "unified_bindings": unified,
        "summary": {
            "rules": len(rules),
            "packages_with_navigation": len({r["package"] for r in rules}),
            "directions_configured": sum(len(r["directions_configured"]) for r in rules),
            "directions_unset": sum(len(r["directions_unset"]) for r in rules),
            "rules_by_kind": dict(sorted(rules_by_kind.items())),
            "explicit_edges": len(edges),
            "explicit_edges_serialized": sum(1 for e in edges if e["kind"] == "serialized"),
            "explicit_edges_runtime": sum(1 for e in edges if e["kind"] == "runtime"),
            "runtime_overrides": len(overrides),
            "unified_binding_calls": len(unified),
            "unified_unique_keys": len(unique_keys),
        },
    }

    # ---------------- timers ----------------
    timer_sites = []
    timer_ops = []
    for p in p53["packages"]:
        name = p.get("asset_name") or p.get("package", "").rsplit("/", 1)[-1]
        by_delegate = {}
        for d in p.get("delegate_binds") or []:
            dv = (d.get("delegate") or {}).get("name")
            if dv and d.get("function_name"):
                by_delegate.setdefault(dv, d["function_name"])
        for t in p.get("timers") or []:
            args = t.get("args", [])

            def arg_val(idx, default=None):
                if idx >= len(args):
                    return default
                a = args[idx]
                if a.get("kind") == "const":
                    return a.get("value")
                return a.get("name", default)

            delegate_var = arg_val(0)
            timer_sites.append({
                "package": name,
                "function": t.get("function"),
                "line_index": t.get("line_index"),
                "call": t.get("call"),
                "delegate_var": delegate_var,
                "delegate_function": by_delegate.get(delegate_var),
                "time": arg_val(1),
                "looping": arg_val(2),
                "max_once_per_frame": arg_val(3),
                "initial_start_delay": arg_val(4),
                "initial_start_delay_variance": arg_val(5),
            })
        for op in p.get("timer_handle_ops") or []:
            h = op.get("handle") or {}
            timer_ops.append({
                "package": name,
                "function": op.get("function"),
                "line_index": op.get("line_index"),
                "offset": op.get("offset"),
                "call": (op.get("call") or "").split(":")[-1],
                "call_full": op.get("call"),
                "handle_var": h.get("name"),
                "handle_kind": h.get("kind"),
            })
    timer_sites.sort(key=lambda t: (t["package"], t["line_index"] if isinstance(t["line_index"], int) else -1))
    timer_ops.sort(key=lambda t: (t["package"], t["line_index"] if isinstance(t["line_index"], int) else -1, t["call"] or ""))
    by_call: dict[str, int] = {}
    for op in timer_ops:
        by_call[op["call"]] = by_call.get(op["call"], 0) + 1
    timers = {
        "sites": timer_sites,
        "handle_ops": timer_ops,
        "counts": {
            "packages": len({t["package"] for t in timer_sites}),
            "sites": len(timer_sites),
            "handle_ops": len(timer_ops),
            "handle_ops_by_call": dict(sorted(by_call.items())),
            "sites_plus_handle_ops": len(timer_sites) + len(timer_ops),
        },
    }

    # ---------------- animations ----------------
    named_animations = []
    anim_packages = set()
    for asset in sorted(layouts.docs):
        doc = layouts.docs[asset]
        for a in doc.get("animations") or []:
            bindings = [b.get("widget_name") for b in (a.get("animation_bindings") or []) if b.get("widget_name")]
            pr = a.get("playback_range") or {}
            dr = a.get("display_rate") or {}
            start = pr.get("start_frame", 0)
            end = pr.get("end_frame", 0)
            tick_res = 60000.0
            # playback range ticks are at tick_resolution 60000 in these assets
            num = dr.get("numerator") or 20
            den = dr.get("denominator") or 1
            rate = num / den if den else 20.0
            named_animations.append({
                "package": asset,
                "name": a.get("name"),
                "display_label": a.get("display_label"),
                "bindings": bindings,
                "binding_count": len(bindings),
                "playback_range": pr,
                "display_rate": {"numerator": num, "denominator": den},
                "duration_seconds": round((end - start) / tick_res, 6),
                "frames_at_display_rate": round((end - start) / tick_res * rate, 3),
                "track_counts": {
                    "float": sum(1 for b in a.get("bindings", []) for t in b.get("tracks", []) if t.get("class") == "MovieSceneFloatTrack"),
                    "transform": sum(1 for b in a.get("bindings", []) for t in b.get("tracks", []) if t.get("class") == "MovieScene2DTransformTrack"),
                    "visibility": sum(1 for b in a.get("bindings", []) for t in b.get("tracks", []) if t.get("class") == "MovieSceneByteTrack"),
                },
            })
            anim_packages.add(asset)
    named_animations.sort(key=lambda a: (a["package"], a["name"] or ""))
    anim_calls = []
    for p in p53["packages"]:
        name = p.get("asset_name") or p.get("package", "").rsplit("/", 1)[-1]
        for a in p.get("animation_calls") or []:
            anim_name = None
            for arg in a.get("args", []):
                if arg.get("kind") == "instance_variable":
                    anim_name = arg.get("name")
                    break
            anim_calls.append({
                "package": name, "function": a.get("function"),
                "call": (a.get("call") or "").split(":")[-1],
                "animation": anim_name, "line_index": a.get("line_index"),
            })
    anim_calls.sort(key=lambda c: (c["package"], c["function"] or "",
                                   c["line_index"] if isinstance(c["line_index"], int) else -1))
    animations = {
        "named_animations": named_animations,
        "bytecode_animation_calls": anim_calls,
        "counts": {
            "layout_packages": len(layouts.docs),
            "packages_with_animations": len(anim_packages),
            "named_animations": len(named_animations),
            "bytecode_animation_calls": len(anim_calls),
            "distinct_package_animation_pairs_in_bytecode": len({
                (c["package"], c["animation"]) for c in anim_calls if c["animation"]}),
        },
    }

    # ---------------- runtime text keys (p10) ----------------
    text_keys = []
    for t in (flow_doc.get("text_resolution") or {}).get("runtime_text_keys", []):
        text_keys.append({
            "key": t.get("key"), "kind": t.get("kind"), "namespace": t.get("namespace"),
            "source_string": t.get("source_string"), "localized": t.get("localized"),
            "resolved": t.get("resolved"), "resolved_by": t.get("resolved_by"),
        })
    text_keys.sort(key=lambda t: (t["key"] or ""))

    # ---------------- scenarios ----------------
    scenarios = build_scenarios(layouts, golden)

    # ---------------- inputs / summary ----------------
    input_paths = [
        "analysis/ui/recovered_ui_flow.json",
        "analysis/ui/inputs/p44/ui_nav_rules.json",
        "analysis/ui/inputs/p53/blueprint_evidence.json",
        "analysis/rev/captures/golden_manifest.json",
        "data/localization/localization.json",
    ]
    inputs = []
    for rel in input_paths:
        p = ROOT / rel
        inputs.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    layout_dir = ROOT / "analysis/ui/layouts/widgets"
    layout_files = sorted(layout_dir.glob("**/*.json"))
    h = hashlib.sha256()
    for p in layout_files:
        h.update(p.relative_to(ROOT).as_posix().encode())
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    inputs.append({"path": "analysis/ui/layouts/widgets/**/*.json",
                   "files": len(layout_files), "sha256": h.hexdigest()})

    summary = {
        "screens": len(screens),
        "flows": len(flows),
        "flows_by_status": {k: sum(1 for f in flows if f["status"] == k)
                            for k in sorted({f["status"] for f in flows})},
        "navigation_rules": navigation["summary"]["rules"],
        "navigation_directions_configured": navigation["summary"]["directions_configured"],
        "navigation_explicit_edges": navigation["summary"]["explicit_edges"],
        "navigation_runtime_overrides": navigation["summary"]["runtime_overrides"],
        "navigation_unified_bindings": navigation["summary"]["unified_binding_calls"],
        "navigation_unique_keys": navigation["summary"]["unified_unique_keys"],
        "timer_sites": timers["counts"]["sites"],
        "timer_handle_ops": timers["counts"]["handle_ops"],
        "named_animations": animations["counts"]["named_animations"],
        "animation_packages": animations["counts"]["packages_with_animations"],
        "runtime_text_keys": len(text_keys),
        "scenarios": len(scenarios),
        "urls": len(flow_doc.get("urls", [])),
        "dispatch_rules": len(dispatch_rules),
        "flows_with_rules": sum(1 for f in flows if f["rules"]),
    }

    doc = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "inputs": inputs,
        "urls": sorted(u.get("url", "") for u in flow_doc.get("urls", [])),
        "initial_state": INITIAL_STATE,
        "screens": screens,
        "flows": flows,
        "dispatch_rules": dispatch_rules,
        "navigation": navigation,
        "timers": timers,
        "animations": animations,
        "runtime_text_keys": text_keys,
        "scenarios": scenarios,
        "summary": summary,
    }
    return doc


# ---------------------------------------------------------------------------
# Scenario definitions
# ---------------------------------------------------------------------------

def T(path, key=None, table="DA_LocalizeTextData_UI", text=None):
    """Text override: localization key (resolved at runtime) or literal."""
    d = {"op": "set_text", "path": path}
    if key:
        d["key"] = key
        d["table"] = table
    else:
        d["text"] = text or ""
    return d


def VIS(path, value="Visible"):
    return {"path": path, "value": value}


def build_scenarios(layouts: Layouts, golden: dict) -> list[dict]:
    shots = {s["file"].split("/")[-1]: s for s in golden.get("curated_screenshots", [])}

    def shot_info(name):
        s = shots.get(name)
        if not s:
            raise SystemExit(f"golden manifest lacks {name}")
        return {"file": "analysis/rev/captures/shots/" + name, "description": s.get("description", ""),
                "segment": s.get("segment", "")}

    SET = "DA_LocalizeTextData_UI"
    SWITCH = "Root/PanelOverlay/Content/UINavSwitcher"
    BASIC_L = SWITCH + "/PageBasic/ColBasicLeft"
    BASIC_R = SWITCH + "/PageBasic/ColBasicRight"
    SOUND_L = SWITCH + "/PageSound/ColSoundLeft"
    SOUND_R = SWITCH + "/PageSound/ColSoundRight"

    def option_row(base, label_key, value_key=None, value_text=None):
        t = [
            T(base + "/NavButton/HBox/NavText", key=label_key, table=SET),
        ]
        if value_key:
            t.append(T(base + "/NavButton/HBox/ValueText", key=value_key, table=SET))
        elif value_text is not None:
            t.append(T(base + "/NavButton/HBox/ValueText", text=value_text))
        return t

    def volume_row(base, label_key, value_text):
        return [
            T(base + "/Overlay_Root/HBox/Label", key=label_key, table=SET),
            T(base + "/Overlay_Root/HBox/NavText", text=value_text),
        ]

    def settings_tabs_texts():
        return [
            T("Root/PanelOverlay/Content/UINavSectionsPanel/TabBasic/Overlay_Root/Label",
              key="SYS_05BTN_SET_010", table=SET),
            T("Root/PanelOverlay/Content/UINavSectionsPanel/TabSound/Overlay_Root/Label",
              key="SYS_05BTN_SET_011", table=SET),
            T("Root/PanelOverlay/Content/UINavSectionsPanel/TabLanguage/Overlay_Root/Label",
              key="SYS_05BTN_SET_012", table=SET),
        ]

    def language_buttons(parent):
        """Mount the 15 WB_Setting_ChoiceButtonLang entries (index from settings_options.cpp)."""
        keys = [
            "SYS_05BTN_LNG_000", "SYS_05BTN_LNG_010", "SYS_05BTN_LNG_020", "SYS_05BTN_LNG_030",
            "SYS_05BTN_LNG_040", "SYS_05BTN_LNG_050", "SYS_05BTN_LNG_060", "SYS_05BTN_LNG_070",
            "SYS_05BTN_LNG_080", "SYS_05BTN_LNG_090", "SYS_05BTN_LNG_100", "SYS_05BTN_LNG_110",
            "SYS_05BTN_LNG_120", "SYS_05BTN_LNG_130", "SYS_05BTN_LNG_140",
        ]
        steps = []
        for i, key in enumerate(keys):
            name = f"Lang_{i:02d}"
            steps.append({"op": "mount_child", "parent": parent, "asset": "WB_Setting_ChoiceButtonLang",
                          "name": name})
            steps.append({"op": "set_text", "path": f"{parent}/{name}/Overlay_Root/NavButton/NavText",
                          "key": key, "table": SET})
            if i == 0:
                steps.append({"op": "set_visibility",
                              "path": f"{parent}/{name}/Overlay_Root/SelectedImage", "value": "Visible"})
        return steps

    scenarios = []

    def add(sid, desc, initial, steps, shot=None, p02_expected=False):
        sc = {"id": sid, "description": desc, "initial": initial, "steps": steps}
        if shot:
            info = shot_info(shot)
            sc["p02_shot"] = info["file"]
            sc["p02_description"] = info["description"]
            sc["p02_segment"] = info["segment"]
            sc["p02_parity_expected"] = p02_expected
        scenarios.append(sc)

    # 1. boot
    add("boot", "Boot logo/attention overlay (WB_Boot) with Start animation mid-flight",
        [{"op": "replace_root", "screen": "boot"}],
        [{"op": "sample_animation", "name": "Start", "time": 0.75}])

    # 2. language_select
    add("language_select",
        "First-run language select (WB_LanguageSelect) with 15 mounted language buttons (English selected)",
        [{"op": "replace_root", "screen": "language_select"}],
        language_buttons("Root/Content/LanguageSizeBox/LanguageButtonBox")
        + [{"op": "focus", "path": "Root/Content/DecideButton"}],
        "002_probe_02.png", p02_expected=False)

    # 3/4. title
    for sid, has_save, shot in (("title_default", False, "006_video_05.png"),
                                ("title_has_save", True, "139_title_after_save_b.png")):
        add(sid,
            f"Title menu (WB_Title), has_save={str(has_save).lower()}, focus New Game",
            [{"op": "replace_root", "screen": "title"}],
            [{"op": "set_state", "name": "has_save", "value": has_save},
             {"op": "set_state", "name": "challenge_unlocked", "value": False},
             {"op": "focus", "path": "Root/VerticalBox_0/Button_NewGame"}],
            shot, p02_expected=False)

    # 5/6. confirm dialogs over title
    add("title_exit_confirm",
        "Quit-game confirm over title (WB_Setting_Confirm, SYS_05BTN_TTL_090)",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings_confirm"}],
        [T("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
           key="SYS_05BTN_TTL_090", table=SET),
         {"op": "set_visibility", "path": "CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
          "value": "Visible"},
         {"op": "focus", "path": "CanvasPanel_12/DialogBox/YesButton"}])
    add("title_delete_confirm",
        "Delete-save confirm over title (WB_Setting_Confirm, SYS_05BTN_TTL_071)",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings_confirm"}],
        [T("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
           key="SYS_05BTN_TTL_071", table=SET),
         {"op": "set_visibility", "path": "CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
          "value": "Visible"},
         {"op": "focus", "path": "CanvasPanel_12/DialogBox/NoButton"}])

    # 7. credits
    add("credits", "Credits panel (WB_Credits)",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "credits"}],
        [{"op": "focus", "path": "Root/PanelOverlay/Content/FooterOverlay/BackButton"}])

    # 8. difficulty_select
    diff_steps = [
        {"op": "focus", "path": "Root/PanelOverlay/Content/Body/RightPanel/Card_Normal"},
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Label_AlcoholMax",
          key="SYS_05BTN_MNU_020", table=SET),
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_LP/Row_LP_Size/Row_LP_Box/Label_LP",
          key="SYS_05BTN_MNU_021", table=SET),
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_InitialHandCount/Row_InitialHandCount_Size/Row_InitialHandCount_Box/Label_InitialHandCount",
          key="SYS_05BTN_MNU_022", table=SET),
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Label_HandLimit",
          key="SYS_05BTN_MNU_023", table=SET),
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Text_AlcoholMax", text="15"),
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_LP/Row_LP_Size/Row_LP_Box/Text_LP", text="3"),
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_InitialHandCount/Row_InitialHandCount_Size/Row_InitialHandCount_Box/Text_InitialHandCount", text="4"),
        T("Root/PanelOverlay/Content/Body/LeftPanel/Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Text_HandLimit", text="6"),
    ]
    add("difficulty_select", "Difficulty select (WB_DifficultySelect): card_normal focused, confirm enabled",
        [{"op": "replace_root", "screen": "difficulty_select"}],
        [{"op": "set_state", "name": "difficulty_selected", "value": True}] + diff_steps,
        "014_after_newgame_click.png", p02_expected=False)

    # 9. settings basic
    basic_rows = []
    basic_rows += option_row(BASIC_L + "/Row_Quality", "SYS_05BTN_SET_030", "SYS_05BTN_SET_075")
    basic_rows += option_row(BASIC_L + "/Row_WindowMode", "SYS_05BTN_SET_031", "SYS_05BTN_SET_080")
    basic_rows += option_row(BASIC_L + "/Row_Resolution", "SYS_05BTN_SET_032", value_text="960x720")
    basic_rows += option_row(BASIC_L + "/Row_FrameRate", "SYS_05BTN_SET_033", "SYS_05BTN_SET_081")
    basic_rows += option_row(BASIC_L + "/Row_SpecialScreenEffect", "SYS_05BTN_SET_ADD_000", "SYS_05BTN_SET_037")
    basic_rows += option_row(BASIC_L + "/Row_TextSpeed", "SYS_05BTN_SET_034", "SYS_05BTN_SET_085")
    basic_rows += volume_row(BASIC_R + "/Row_LookSensitivity", "SYS_05BTN_SET_035", "1.0")
    basic_rows += option_row(BASIC_R + "/Row_LookInvert", "SYS_05BTN_SET_036", "SYS_05BTN_SET_038")
    basic_rows += volume_row(BASIC_R + "/Row_SearchFieldOfView", "SYS_05BTN_SET_ADD_010", "90")
    basic_rows += volume_row(BASIC_R + "/Row_SearchMoveSpeed", "SYS_05BTN_SET_ADD_020", "100")
    basic_rows += option_row(BASIC_R + "/Row_KeyboardLayout", "SYS_05BTN_SET_070", "SYS_05BTN_SET_071")
    for p in [BASIC_L + "/Row_Quality/NavButton/HBox/ArrowText",
              BASIC_L + "/Row_WindowMode/NavButton/HBox/ArrowText",
              BASIC_L + "/Row_Resolution/NavButton/HBox/ArrowText",
              BASIC_L + "/Row_FrameRate/NavButton/HBox/ArrowText",
              BASIC_L + "/Row_SpecialScreenEffect/NavButton/HBox/ArrowText",
              BASIC_L + "/Row_TextSpeed/NavButton/HBox/ArrowText",
              BASIC_R + "/Row_LookInvert/NavButton/HBox/ArrowText",
              BASIC_R + "/Row_KeyboardLayout/NavButton/HBox/ArrowText"]:
        pass  # ArrowText glyphs come from the real font atlas glyphs in the widget default
    basic_steps = (
        [{"op": "set_switcher_index", "path": SWITCH, "index": 0},
         {"op": "set_visibility", "path": "Root/PanelOverlay/Content/UINavSectionsPanel/TabBasic/Overlay_Root/SelectedImage", "value": "Visible"},
         {"op": "set_visibility", "path": "Root/PanelOverlay/Content/UINavSectionsPanel/TabSound/Overlay_Root/SelectedImage", "value": "Collapsed"},
         {"op": "set_visibility", "path": "Root/PanelOverlay/Content/UINavSectionsPanel/TabLanguage/Overlay_Root/SelectedImage", "value": "Collapsed"},
         T("Root/PanelOverlay/Content/HeaderOverlay/DescriptionText", key="SYS_05BTN_SET_020", table=SET),
         {"op": "focus", "path": "Root/PanelOverlay/Content/HeaderOverlay/DefaultButton"}]
        + settings_tabs_texts() + basic_rows)
    add("settings_basic", "Settings modal, General Settings tab with all 11 rows populated from settings_ui defaults / p02 labels",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings"}],
        basic_steps, "010_settings_from_title.png", p02_expected=False)

    # 10. settings sound
    sound_rows = []
    sound_rows += volume_row(SOUND_L + "/Row_VolumeMaster", "SYS_05BTN_SET_040", "100")
    sound_rows += volume_row(SOUND_L + "/Row_VolumeBGM", "SYS_05BTN_SET_041", "80")
    sound_rows += volume_row(SOUND_R + "/Row_VolumeSE", "SYS_05BTN_SET_042", "80")
    sound_rows += volume_row(SOUND_R + "/Row_VolumeVoice", "SYS_05BTN_SET_043", "100")
    add("settings_sound", "Settings modal, Sound Settings tab (4 volume rows)",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings"}],
        [{"op": "set_switcher_index", "path": SWITCH, "index": 1},
         {"op": "set_visibility", "path": "Root/PanelOverlay/Content/UINavSectionsPanel/TabSound/Overlay_Root/SelectedImage", "value": "Visible"},
         T("Root/PanelOverlay/Content/HeaderOverlay/DescriptionText", key="SYS_05BTN_SET_021", table=SET),
         {"op": "focus", "path": "Root/PanelOverlay/Content/HeaderOverlay/DefaultButton"}]
        + settings_tabs_texts() + sound_rows)

    # 11. settings language
    lang_steps = [
        {"op": "set_switcher_index", "path": SWITCH, "index": 2},
        {"op": "set_visibility", "path": "Root/PanelOverlay/Content/UINavSectionsPanel/TabLanguage/Overlay_Root/SelectedImage", "value": "Visible"},
        T("Root/PanelOverlay/Content/HeaderOverlay/DescriptionText", key="SYS_05BTN_SET_022", table=SET),
        {"op": "focus", "path": "Root/PanelOverlay/Content/HeaderOverlay/DefaultButton"},
    ] + settings_tabs_texts() + language_buttons(SWITCH + "/PageLanguage/SizeBox_0/LanguageButtonPanel")
    add("settings_language", "Settings modal, Language Settings tab with 15 mounted language buttons (English selected)",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings"}],
        lang_steps, "012_settings_language.png", p02_expected=False)

    # 12. settings confirm
    add("settings_confirm", "Apply-settings confirm over settings (WB_Setting_Confirm, SYS_05BTN_SET_060)",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "settings"},
         {"op": "push", "screen": "settings_confirm"}],
        [T("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
           key="SYS_05BTN_SET_060", table=SET),
         {"op": "focus", "path": "CanvasPanel_12/DialogBox/YesButton"}])

    # 13. main_hud
    hud_steps = [
        {"op": "set_visibility", "path": "CanvasPanel_0/WB_Coin", "value": "Visible"},
        T("CanvasPanel_0/WB_Coin/Money_text", text="84"),
        T("CanvasPanel_0/RoundTurnCount/Overlay_Round/HorizontalBox_LevelRound/TextBlock_Level", text="Level 1"),
        T("CanvasPanel_0/RoundTurnCount/Overlay_Round/HorizontalBox_LevelRound/TextBlock_Round", text="Round 1"),
        T("CanvasPanel_0/RoundTurnCount/Overlay_Turn/TextBlock_Turn", text="TURN"),
        T("CanvasPanel_0/RoundTurnCount/Overlay_Turn/TextBlock_Turn_Count", text="1"),
    ]
    add("main_hud", "In-game HUD (WB_MainGame) with coin, round/turn and rule widgets populated",
        [{"op": "replace_root", "screen": "main_hud"}], hud_steps)

    # 14. bar hud
    board_steps = []
    for st in hud_steps:
        st2 = dict(st)
        st2["layer"] = 0
        board_steps.append(st2)
    board_steps += [
        {"op": "set_visibility", "layer": 1,
         "path": "CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/SizeBox_0/Score_Fam",
         "value": "Visible"},
        T("CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/SizeBox_0/Score_Fam/VerticalBox/TextBlock_Name", text="FAM"),
        T("CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/SizeBox_0/Score_Fam/VerticalBox/TextBlock_Score", text="0"),
        T("CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/SizeBox_1/Score_Player/VerticalBox/TextBlock_Name", text="YOU"),
        T("CanvasPanel_24/WidgetSwitcher_117/Overlay_Score/HorizontalBox_65/SizeBox_1/Score_Player/VerticalBox/TextBlock_Score", text="0"),
    ]
    for st in board_steps:
        if "layer" not in st:
            st["layer"] = 1
    add("bar_hud", "Bar round HUD stack: WB_MainGame + WB_MainGame_Board score strip",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push_asset", "asset": "WB_MainGame_Board"}],
        board_steps)

    # 15. game_menu
    add("game_menu", "Pause menu overlay (WB_MainGame + WB_GameMenu) with In animation at end and p02 stats",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_menu"}],
        [{"op": "sample_animation", "name": "In", "time": 0.5},
         T("Root/PanelOverlay/Content/CoinBox/CoinText", text="84"),
         T("Root/PanelOverlay/Content/Overlay_0/RoundBox/GameLevelRoundText", text="Level 1 Round 1"),
         T("Root/PanelOverlay/Content/Overlay_0/TurnText", text="TURN 1"),
         T("Root/PanelOverlay/Content/LevelRow/PlayerLevelText", text="1"),
         T("Root/PanelOverlay/Content/LevelRow/PlayerLevelMaxText", text="/20"),
         {"op": "focus", "path": "Root/PanelOverlay/Content/MenuButtons/TrickListButton"}],
        "127_ingame_pause4.png", p02_expected=False)

    # 16. game_menu title confirm
    add("game_menu_title_confirm",
        "Return-to-title confirm over pause menu (WB_Setting_Confirm, SYS_05BTN_MNU_040)",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_menu"},
         {"op": "push", "screen": "settings_confirm"}],
        [T("CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
           key="SYS_05BTN_MNU_040", table=SET),
         {"op": "focus", "path": "CanvasPanel_12/DialogBox/YesButton"}],
        "137_to_title_dlg_b.png", p02_expected=False)

    # 17. game_menu_quit (dialogue wrapper)
    dlg = "Root/WB_MainGame_DialogueText"
    add("game_menu_quit",
        "Quit-game dialogue overlay (WB_GameMenu_QuitDialogue) with SYS_05BTN_MNU_041 text",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_menu"},
         {"op": "push", "screen": "game_menu_quit"}],
        [T(dlg + "/HorizontalBox_0/WidgetSwitcher_0/Overlay_54/TextBlock_1Line",
           key="SYS_05BTN_MNU_041", table=SET),
         {"op": "set_switcher_index", "path": dlg + "/HorizontalBox_0/WidgetSwitcher_0", "index": 0}])

    # 18. trick_list
    add("trick_list", "Trick list overlay (WB_TrickList) over main HUD",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "trick_list"}],
        [{"op": "focus", "path": "Root/PanelOverlay/Content/BackButton"}])

    # 19. game_over
    add("game_over", "Game over overlay (WB_GameOver) with FadeIn animation at end",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "game_over"}],
        [{"op": "sample_animation", "name": "FadeIn", "time": 0.5},
         T("CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_CurrentLevel", text="1"),
         T("CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_MaxLevel", text="20")])
    # WB_GameOver's authored HelpButton (WB_Guide_Button) and SkipButton both
    # carry IsFocusable=false, so no widget on this screen is focusable at
    # mount; the choice overlay receives focus through flow_23/flow_24.

    # 20. choice
    add("choice", "In-game choice dialog (WB_Choise) with FadeIn animation at end",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "choice"}],
        [{"op": "sample_animation", "name": "FadeIn", "time": 0.6}])

    # 21. choice_simple
    cs_steps = []
    for i, label in enumerate(("Option", "New Game")):
        name = f"Choice_{i}"
        cs_steps.append({"op": "mount_child", "parent": "CanvasPanel_25/ChoicePanel",
                         "asset": "WB_ChoiseSimpleButton", "name": name})
        cs_steps.append({"op": "set_text", "path": f"CanvasPanel_25/ChoicePanel/{name}/NavButton/NavText",
                         "text": label})
    add("choice_simple", "Challenge choice dialog (WB_ChoiseSimple) with 2 mounted WB_ChoiseSimpleButton entries",
        [{"op": "replace_root", "screen": "title"}, {"op": "push", "screen": "choice_simple"}],
        cs_steps)

    # 22/23. endings
    add("ending", "Bad-end overlay (WB_Ending)", [{"op": "replace_root", "screen": "ending"}], [])
    add("ending_kari", "Ending_01 overlay (WB_Ending_Kari)",
        [{"op": "replace_root", "screen": "ending_kari"}],
        [T("CanvasPanel_0/VerticalBox_92/TextBlock_EndingID", text="Ending 01"),
         T("CanvasPanel_0/VerticalBox_92/TextBlock_EndingMessage", text="")])

    # 24. tips
    add("tips", "Tips modal (WB_TipsList) over main HUD",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push", "screen": "tips"}],
        [{"op": "focus", "path": "Root/PanelOverlay/Content/BackButton"}])

    # 25. comic
    add("comic", "Comic viewer overlay (WB_ComicEvent) with FadeIn animation sampled",
        [{"op": "replace_root", "screen": "comic"}],
        [{"op": "sample_animation", "name": "FadeIn", "time": 0.5}])

    # 26. search_mode
    sm_dlg = "CanvasPanel_21/WB_MainGame_DialogueText"
    add("search_mode",
        "Search mode HUD (WB_SearchMode): coin visible, dialogue widget visible with bar talk line",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push_asset", "asset": "WB_SearchMode"}],
        [{"op": "set_visibility", "path": "CanvasPanel_21/WB_Coin", "value": "Visible"},
         T("CanvasPanel_21/WB_Coin/Money_text", text="84"),
         {"op": "set_visibility", "path": sm_dlg, "value": "Visible"},
         {"op": "set_switcher_index", "path": sm_dlg + "/HorizontalBox_0/WidgetSwitcher_0", "index": 0},
         T(sm_dlg + "/HorizontalBox_0/WidgetSwitcher_0/Overlay_54/TextBlock_1Line",
           key="BAR_F_NEXTBATTLE_PHASE000_080", table="BAR_F_NEXTBATTLE")],
        "152_search_talk_d1.png", p02_expected=False)

    # 27. search_level_round_banner
    add("search_level_round_banner",
        "Search level/round banner (WB_SearchLevelRoundBanner) with In animation",
        [{"op": "push_asset", "asset": "WB_SearchLevelRoundBanner"}],
        [T("Root/Overlay_Round/HorizontalBox_LevelRound/TextBlock_Level", text="Level 1"),
         T("Root/Overlay_Round/HorizontalBox_LevelRound/TextBlock_Round", text="Round 2"),
         {"op": "sample_animation", "name": "In", "time": 0.2}],
        "142_continue_load3.png", p02_expected=False)

    # 28. drink result
    add("drink_result",
        "Drink result panel (WB_MainGame_DrinkResult) with one revealed player drink slot over bar HUD",
        [{"op": "replace_root", "screen": "main_hud"}, {"op": "push_asset", "asset": "WB_MainGame_DrinkResult"}],
        [{"op": "set_visibility",
          "path": "CanvasPanel_25/HorizontalBox_Player/Overlay_1/SizeBox_1/Image_Drink_Player_00",
          "value": "Visible"},
         {"op": "set_visibility",
          "path": "CanvasPanel_25/HorizontalBox_Player/Overlay_1/NumberPlayer00",
          "value": "Visible"},
         {"op": "sample_animation", "name": "FadeIn", "time": 0.3}])

    # Validate every override path against the expanded layout model, including
    # widgets mounted dynamically with mount_child (path = parent/name/...).
    screen_asset_by_id = dict(SCREEN_ASSET)
    errors = []
    for sc in scenarios:
        stack = []
        for op in sc["initial"]:
            if op["op"] == "replace_root":
                stack = [screen_asset_by_id[op["screen"]]]
            elif op["op"] == "push":
                stack.append(screen_asset_by_id[op["screen"]])
            elif op["op"] == "push_asset":
                stack.append(op["asset"])
        if not stack:
            raise SystemExit(f"scenario {sc['id']} has empty stack")
        dmaps = [dict(layouts.expanded_paths(asset)) for asset in stack]

        def layer_index(op) -> int:
            layer = op.get("layer")
            if layer is None:
                return len(stack) - 1
            return layer if layer >= 0 else len(stack) + layer

        def add_mounted(dmap: dict, parent: str, name: str, template: str, sid: str):
            tdoc = layouts.doc(template)
            if not tdoc:
                errors.append(f"{sid}: missing mount template {template}")
                return
            troot = tdoc["root_widget"]
            prefix = troot + "/"
            for p, w in layouts.expanded_paths(template).items():
                if p == troot:
                    dmap[parent + "/" + name] = w
                elif p.startswith(prefix):
                    dmap[parent + "/" + name + "/" + p[len(prefix):]] = w

        for op in sc["steps"]:
            kind = op["op"]
            li = layer_index(op)
            if li < 0 or li >= len(stack):
                errors.append(f"{sc['id']}: bad layer {op.get('layer')} for {kind}")
                continue
            asset = stack[li]
            dmap = dmaps[li]
            if kind == "mount_child":
                if op["parent"] not in dmap:
                    errors.append(f"{sc['id']}: mount parent not found in {asset}: {op['parent']}")
                add_mounted(dmap, op["parent"], op["name"], op["asset"], sc["id"])
            elif kind == "set_state":
                pass
            elif kind in ("set_text", "set_visibility", "set_switcher_index", "set_percent", "focus"):
                if op["path"] not in dmap:
                    errors.append(f"{sc['id']}: path not found in {asset}: {op['path']}")
            elif kind == "sample_animation":
                doc = layouts.doc(asset) or {}
                names = {a.get("display_label") or a.get("name") for a in doc.get("animations", [])}
                if op["name"] not in names:
                    errors.append(f"{sc['id']}: animation {op['name']} not in {asset} ({sorted(n for n in names if n)})")
            else:
                errors.append(f"{sc['id']}: unknown step op {kind}")
    if errors:
        for e in errors:
            print("SCENARIO ERROR:", e, file=sys.stderr)
        raise SystemExit(1)

    return scenarios


def dumps(doc: dict) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path,
                    default=ROOT / "analysis/ui/runtime/p18_flow_bindings.json")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = dumps(build())
    data = text.encode("utf-8")
    if args.check:
        if not args.out.exists():
            print(f"MISSING {args.out}")
            return 1
        if args.out.read_bytes() != data:
            print(f"STALE {args.out} (regenerate with tools/ui/build_p18_flow_bindings.py)")
            return 1
        print(f"OK {args.out} {len(data)} bytes sha256={hashlib.sha256(data).hexdigest()}")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    doc = json.loads(text)
    print(f"wrote {args.out} {len(data)} bytes sha256={hashlib.sha256(data).hexdigest()}")
    print("summary:", json.dumps(doc["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
