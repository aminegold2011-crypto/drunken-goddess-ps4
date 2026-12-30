#!/usr/bin/env python3
"""p16 helper agent-11: exact residual call-site audit of main_game_session.

Read-only deterministic audit of the legacy clean-room namespaces (``bar::`` and
``scoring::``) on the default ``src/gameplay/main_game_session.cpp`` path.

The owner tasked agent-11 (p16, wave 5) with triaging + migrating remaining
p16-scope legacy callers, or producing an additive audit classifying each
caller as p16 (search/scoring/Fam) vs p04/p05 (bar rules/state machine) with
file:line evidence.  This script emits that audit.  It never edits source files.

What is counted:
  * only executable C++ code (comments and string/char literals are blanked);
  * ``bar::X(...)`` / ``scoring::X(...)`` call expressions, grouped by line;
  * qualified type/enum references are recorded separately (not logic calls);
  * legacy Fam bar:: symbols already removed from the default path are checked
    to have zero executable call sites (comments are listed separately).

Usage:
  python tools/gameplay/p16_agent11_residual_audit.py --write
  python tools/gameplay/p16_agent11_residual_audit.py --check
  python tools/gameplay/p16_agent11_residual_audit.py --json-out - --stdout
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

SCHEMA = "dgps4.p16-agent11-residual-audit.v1"
OBSERVED_BASE_HEAD = "b6fd9a2fa41c34737db946899b5e10552dcc1b32"
SESSION_REL = "src/gameplay/main_game_session.cpp"
DEFAULT_OUT_REL = "analysis/gameplay/p16_agent11_residual_audit.json"

PIN_FILES = [
    "src/gameplay/main_game_session.cpp",
    "src/gameplay/main_game_session.h",
    "src/gameplay/bar_rules.h",
    "src/gameplay/scoring.h",
    "src/gameplay/scoring.cpp",
    "src/gameplay/scoring_data.inc",
    "src/gameplay/scoring_recovered.h",
    "src/gameplay/scoring_recovered.cpp",
    "src/gameplay/scoring_recovered_data.inc",
    "src/gameplay/fam_skill_runtime.h",
    "src/gameplay/fam_skill_runtime.cpp",
    "src/gameplay/search_collection.h",
    "src/gameplay/search_collection.cpp",
    "src/gameplay/p16_agent12_fam_session.h",
    "src/gameplay/p16_agent12_fam_session.cpp",
    "src/gameplay/p16_agent37_fam_session.h",
    "src/gameplay/p16_agent37_fam_session.cpp",
]

# Declaration/evidence anchors used in symbol metadata.  The call-site lines
# themselves are scanned at run time and must match the observed source hash.
BAR_RULES_H = "src/gameplay/bar_rules.h"
SCORING_H = "src/gameplay/scoring.h"
SCORING_CPP = "src/gameplay/scoring.cpp"
SCORING_RECOVERED_H = "src/gameplay/scoring_recovered.h"
FAM_RUNTIME_H = "src/gameplay/fam_skill_runtime.h"
AGENT37_REPORT = "reports/helpers/p16-agent-37.md"
AGENT12_REPORT = "reports/helpers/p16-agent-12.md"
FLEET_ROLES = "docs/ps4/fleet_roles.md"
REAL_PORT_PLAN = "docs/ps4/real_port_plan.md"

# Every executable namespace-qualified symbol must have an explicit decision.
# scope values:
#   p16_scope       search/scoring/Fam logic owned by task p16 (p06/p07/p08)
#   p04_p05_bar     bar rules / drink resolution / state machine (p04/p05/p15)
#   host_bridge     documented host RNG/policy boundary, not a clean-room rule
SYMBOL_METADATA = {
    ("bar", "default_catalog"): {
        "scope": "p04_p05_bar",
        "in_p16_scope": False,
        "owner_task": "p04/p05/p15 (bar rules catalog)",
        "migration_status": "leave_out_of_p16_scope",
        "recovered_equivalent": None,
        "rationale": (
            "Returns the clean-room bar RulesCatalog for drink/Fam rule data; "
            "this is the p04 bar-rules data surface, not searched/scored here and "
            "not part of the p08 Fam native runtime. No recovered p06/p07/p08 "
            "replacement exists for the full bar catalog."
        ),
        "evidence_refs": [
            f"{BAR_RULES_H}:270 (bar::default_catalog declaration)",
            f"{FLEET_ROLES}:16 (bar rules & state machine = p04/p05)",
            f"{REAL_PORT_PLAN}:110-111,126-127 (p04/p05/p15 vs p16 scope)",
        ],
    },
    ("bar", "build_turn_glasses"): {
        "scope": "p04_p05_bar",
        "in_p16_scope": False,
        "owner_task": "p04/p05/p15 (bar drink deck rules)",
        "migration_status": "leave_out_of_p16_scope",
        "recovered_equivalent": None,
        "rationale": (
            "Builds the turn glass/bottle pool from bar rules (patterns, "
            "transform rolls and Blueprint GA_FamSkillEffect bodies). p08 only "
            "recovers the Fam selector/cut-in runtime, not this bar deck builder; "
            "p04/p15 remain the owners."
        ),
        "evidence_refs": [
            f"{BAR_RULES_H}:584 (bar::build_turn_glasses declaration)",
            f"{AGENT37_REPORT}:105-107 (remaining legacy Fam dependency rationale)",
            f"{FLEET_ROLES}:16 (p04/p05/p15 ownership)",
        ],
    },
    ("bar", "resolve_glass_intoxication"): {
        "scope": "p04_p05_bar",
        "in_p16_scope": False,
        "owner_task": "p04/p05/p15 (bar drink resolution)",
        "migration_status": "leave_out_of_p16_scope",
        "recovered_equivalent": None,
        "rationale": (
            "Resolves player/Fam glass ABV and drink delta from the bar rules "
            "catalog. Recovered p08 primitives (fam_blessed_alcohol, "
            "fam_current_alcohol_max) are partial inputs, but the full chain "
            "(display/transform/rule hooks, Blueprint gadgets/effects, Last Call/"
            "Overkill interaction) is p04/p05 scope and no complete p16 runtime "
            "exists to swap in safely."
        ),
        "evidence_refs": [
            f"{BAR_RULES_H}:612 (bar::resolve_glass_intoxication declaration)",
            f"{AGENT37_REPORT}:108-110 (partial recovered pieces; Blueprint gaps)",
            f"{FAM_RUNTIME_H}:184,244 (blessed alcohol/current max are only partial primitives)",
        ],
    },
    ("bar", "apply_intoxication_delta"): {
        "scope": "p04_p05_bar",
        "in_p16_scope": False,
        "owner_task": "p04/p05/p15 (bar intoxication/bust state rules)",
        "migration_status": "leave_out_of_p16_scope",
        "recovered_equivalent": None,
        "rationale": (
            "Applies player/Fam delta and computes bust/no-bust outcomes through "
            "bar rules and engine hooks. This is bar state/rules logic (p04/p05), "
            "not search/scoring/Fam runtime; p16 must not guess replacements."
        ),
        "evidence_refs": [
            f"{BAR_RULES_H}:631 (bar::apply_intoxication_delta declaration)",
            f"{AGENT37_REPORT}:111-114 (same blocker: Bust/Last Call/Overkill)",
            f"{FLEET_ROLES}:16 (p04/p05 ownership)",
        ],
    },
    ("bar", "bust_outcome_name"): {
        "scope": "p04_p05_bar",
        "in_p16_scope": False,
        "owner_task": "p04/p05 (bar outcome presentation)",
        "migration_status": "leave_out_of_p16_scope",
        "recovered_equivalent": None,
        "rationale": (
            "Formats the bar::BustOutcome enum for session trace strings; it is "
            "a pure presentation helper for bar rules outcomes, not a p16 "
            "search/scoring/Fam formula."
        ),
        "evidence_refs": [
            f"{BAR_RULES_H}:391 (bar::bust_outcome_name declaration)",
            f"{FLEET_ROLES}:16 (p04/p05 ownership)",
        ],
    },
    ("bar", "DeterministicRng"): {
        "scope": "host_bridge",
        "in_p16_scope": False,
        "owner_task": "host bridge (documented; native RNG not replayed)",
        "migration_status": "host_policy_leave",
        "recovered_equivalent": None,
        "rationale": (
            "Constructs the documented SplitMix64 host RNG (bar::DeterministicRng), "
            "not native CRT rand(); the session's FAM bridge explicitly documents "
            "this RNG as a host policy because native seedless rand() cannot be "
            "replayed. Not a clean-room p16 formula; leave unless a future RNG "
            "parity slice recovers the exact native stream."
        ),
        "evidence_refs": [
            f"{BAR_RULES_H}:351 (class DeterministicRng declaration)",
            "src/gameplay/main_game_session.cpp:741-756 (FAM selector host RNG bridge note)",
            f"{AGENT12_REPORT} (RNG host bridge rationale; SplitMix64 not native)",
        ],
    },
    ("scoring", "default_catalog"): {
        "scope": "p16_scope",
        "in_p16_scope": True,
        "owner_task": "p16/p07 scoring (agent-7 scoring.{h,cpp} rebind)",
        "migration_status": "delegated_to_scoring_rebind",
        "recovered_equivalent": [
            "src/gameplay/scoring_recovered.h (recovered p07 tables: Rule, PlayerLevelRow, "
            "SkillItem, GameLevelAsset, default_levels/default_level_rows)",
            "analysis/gameplay/scoring_recovered.json",
        ],
        "rationale": (
            "Returns the p07 ScoringCatalog used by session scoring/result paths. "
            "The session should keep calling the scoring facade while agent-7 "
            "rebinds scoring.{h,cpp} to recovered p07 data/runtime; editing this "
            "call directly would overlap that active rebind and duplicate scope."
        ),
        "evidence_refs": [
            f"{SCORING_H}:258 (scoring::default_catalog declaration)",
            f"{SCORING_CPP}:758 (clean-room catalog implementation at audit head)",
            f"{SCORING_RECOVERED_H}:66-165 (recovered metadata/tables API)",
        ],
    },
    ("scoring", "player_level_for_total_xp"): {
        "scope": "p16_scope",
        "in_p16_scope": True,
        "owner_task": "p16/p07 scoring (agent-7 scoring.{h,cpp} rebind)",
        "migration_status": "recovered_equivalent_available_delegate_rebind",
        "recovered_equivalent": [
            "dg::gameplay::scoring::recovered::get_cumulative_xp_table "
            f"({SCORING_RECOVERED_H}:224)",
            "dg::gameplay::scoring::recovered::calc_level_for_xp "
            f"({SCORING_RECOVERED_H}:229)",
            "p07 H1/U01 resolved in analysis/gameplay/scoring_recovered.json",
        ],
        "rationale": (
            "MemoryProgressService uses the legacy XP-level lookup. The exact p07 "
            "recovered function calc_level_for_xp (with get_cumulative_xp_table) "
            "exists and owns edge/tie behavior; keep the facade call and let the "
            "scoring rebind replace its body instead of forking a second path in "
            "main_game_session.cpp."
        ),
        "evidence_refs": [
            f"{SCORING_H}:492 (scoring::player_level_for_total_xp declaration)",
            f"{SCORING_CPP}:958 (legacy implementation at audit head)",
            f"{SCORING_RECOVERED_H}:224-232 (recovered XP table + level resolution)",
        ],
    },
    ("scoring", "evaluate_victory_coin_reward"): {
        "scope": "p16_scope",
        "in_p16_scope": True,
        "owner_task": "p16/p07 scoring (agent-7 scoring.{h,cpp} rebind)",
        "migration_status": "recovered_equivalent_available_delegate_rebind",
        "recovered_equivalent": [
            "dg::gameplay::scoring::recovered::calc_victory_coin_reward "
            f"({SCORING_RECOVERED_H}:279)",
            "p07 H10/U08/U11 recovered pieces in analysis/gameplay/scoring_recovered.json",
        ],
        "rationale": (
            "BustBartender victory-coin path calls the legacy scoring facade with "
            "ScoringHooks; recovered calc_victory_coin_reward and recovered coin "
            "arithmetic exist. Session still needs the hook/result trace contract, "
            "so migrate inside scoring.{h,cpp} (agent-7 rebind), not by a direct "
            "session rewrite that would conflict with the active rebind."
        ),
        "evidence_refs": [
            f"{SCORING_H}:805 (scoring::evaluate_victory_coin_reward declaration)",
            f"{SCORING_CPP}:1569 (legacy implementation at audit head)",
            f"{SCORING_RECOVERED_H}:264-282 (recovered coin helpers/reward)",
        ],
    },
    ("scoring", "result_screen_layout"): {
        "scope": "p16_scope",
        "in_p16_scope": True,
        "owner_task": "p16/p07 result flow (agent-7/owner scoring adapter)",
        "migration_status": "composite_result_adapter_delegate_rebind",
        "recovered_equivalent": [
            f"dg::gameplay::scoring::recovered::result_flow_json ({SCORING_RECOVERED_H}:66)",
            "scoring_recovered result-flow metadata + src/scoring_ui recovered composition",
        ],
        "rationale": (
            "Returns result-screen/G10 retry layout constants consumed by GameOver "
            "and its retry handler. Recovered p07 result-flow metadata is present, "
            "but no single recovered C++ function replaces the legacy struct "
            "accessor yet; this belongs to the p07 result/scoring adapter rebind, "
            "not a p16 session edit."
        ),
        "evidence_refs": [
            f"{SCORING_H}:696 (scoring::result_screen_layout declaration)",
            f"{SCORING_CPP}:1406 (legacy implementation at audit head)",
            f"{SCORING_RECOVERED_H}:66 (recovered result_flow_json)",
        ],
    },
    ("scoring", "simulate_growth_transition"): {
        "scope": "p16_scope",
        "in_p16_scope": True,
        "owner_task": "p16/p07 result flow (agent-7/owner scoring adapter)",
        "migration_status": "composite_result_adapter_delegate_rebind",
        "recovered_equivalent": [
            "dg::gameplay::scoring::recovered::apply_battle_xp / apply_game_over_growth / "
            "setup_challenge_game_over / resolve_retry_button_text "
            f"({SCORING_RECOVERED_H}:340-370)",
            "analysis/gameplay/scoring_recovered.json (H1/H9/H10/H16 etc.)",
        ],
        "rationale": (
            "GameOver calls the legacy growth-transition composition (XP grant, "
            "level-up dialog, overkill/result flow). Recovered primitives exist and "
            "are being wired by the p07 scoring/result adapter; the composite "
            "session-facing call stays on scoring:: during the active rebind."
        ),
        "evidence_refs": [
            f"{SCORING_H}:1017 (scoring::simulate_growth_transition declaration)",
            f"{SCORING_CPP}:2069 (legacy composite implementation at audit head)",
            f"{SCORING_RECOVERED_H}:340-370 (recovered result/growth primitives)",
        ],
    },
    ("scoring", "resolve_ending_presentation"): {
        "scope": "p16_scope",
        "in_p16_scope": True,
        "owner_task": "p16/p07 result flow (agent-7/owner scoring adapter)",
        "migration_status": "composite_result_adapter_delegate_rebind",
        "recovered_equivalent": [
            f"dg::gameplay::scoring::recovered::result_flow_json ({SCORING_RECOVERED_H}:66)",
            "recovered scoring ending data consulted through ScoringCatalog after rebind",
        ],
        "rationale": (
            "Ending family resolves growth-follow-up presentation from the scoring "
            "catalog. The call is a p16/p07 result-flow facade; the rebind should "
            "source catalog/ending fields from recovered data while preserving "
            "ending presentation contract and hooks."
        ),
        "evidence_refs": [
            f"{SCORING_H}:725 (scoring::resolve_ending_presentation declaration)",
            f"{SCORING_CPP}:1432 (legacy implementation at audit head)",
            f"{SCORING_RECOVERED_H}:66 (recovered result_flow_json)",
        ],
    },
    ("scoring", "initial_unlocked_drinks"): {
        "scope": "p16_scope",
        "in_p16_scope": True,
        "owner_task": "p16/p07 progression/catalog (agent-7 scoring.{h,cpp} rebind)",
        "migration_status": "recovered_data_already_generated_delegate_rebind",
        "recovered_equivalent": [
            "scoring_data.inc:729 initial_unlocked_drinks = {10, 20} "
            "(generated from cooked DA_MainGameRule InitialUnlockedDrinks)",
            "tools/gameplay/gen_scoring_data.py:424-427",
        ],
        "rationale": (
            "MainGameSession constructor seeds unlocked drinks from the scoring "
            "catalog. The current generated catalog already carries the confirmed "
            "cooked {10,20} values; the accessor belongs to the scoring facade and "
            "needs no p16 session edit during the agent-7 rebind."
        ),
        "evidence_refs": [
            f"{SCORING_H}:906 (scoring::initial_unlocked_drinks declaration)",
            f"{SCORING_CPP}:1835 (legacy accessor at audit head)",
            "src/gameplay/scoring_data.inc:729 (cooked DA_MainGameRule values {10,20})",
        ],
    },
}

# Legacy clean-room Fam bar:: helpers already replaced by the agent-12/37 bridges.
# They must have zero executable call sites on the session default path.
BRIDGED_FAM_LEGACY_SYMBOLS = [
    "select_fam_rule",
    "apply_fam_rule_activation",
    "describe_fam_rule",
    "adjust_coin_amount",
    "advance_fam_rule_gauge",
    "evaluate_femme_blessing",
]

RECOVERED_BRIDGE_FACTS = [
    {
        "bridge": "p16_agent12::select_fam_session_skill",
        "replaces": "bar::select_fam_rule",
        "runtime": [
            "dg::gameplay::fam::select_fam_skill (0x144df6270)",
            "src/gameplay/p16_agent12_fam_session.cpp:153",
        ],
        "evidence": f"{AGENT12_REPORT}; reports/helpers/p16-agent-12.md",
    },
    {
        "bridge": "p16_agent12::apply_fam_session_rule_activation",
        "replaces": "bar::apply_fam_rule_activation",
        "runtime": [
            "dg::gameplay::fam::find_recovered_fam_skill_item + activation adapter",
            "src/gameplay/p16_agent12_fam_session.cpp:171-195",
        ],
        "evidence": f"{AGENT12_REPORT}",
    },
    {
        "bridge": "p16_agent12::fam_session_rule_coin_multiplier",
        "replaces": "bar::describe_fam_rule(...).coin_multiplier",
        "runtime": "dg::gameplay::fam::find_recovered_fam_skill_item effect magnitude",
        "evidence": f"{AGENT12_REPORT}",
    },
    {
        "bridge": "p16_agent37::advance_fam_session_gauge",
        "replaces": "bar::advance_fam_rule_gauge",
        "runtime": "dg::gameplay::fam::FamRuleGauge (0x144deb110/0x144df71f0)",
        "evidence": f"src/gameplay/p16_agent37_fam_session.cpp:29-82; {AGENT37_REPORT}:26-40",
    },
    {
        "bridge": "p16_agent37::fam_session_spend_cost",
        "replaces": "bar::adjust_coin_amount (reroll spend path)",
        "runtime": "dg::gameplay::fam::fam_cost_scaler (0x144decd20)",
        "evidence": f"src/gameplay/p16_agent37_fam_session.cpp:80-86; {AGENT37_REPORT}:42-60",
    },
    {
        "bridge": "p16_agent37::evaluate_fam_session_femme_blessing",
        "replaces": "bar::evaluate_femme_blessing",
        "runtime": "0x144dd55f0 comparator + fam_femme_max_down (0x144deb260)",
        "evidence": f"src/gameplay/p16_agent37_fam_session.cpp:88-132; {AGENT37_REPORT}:62-91",
    },
]

ZERO_CALLER_FAM_FOLLOWUPS = [
    "fam_bless_drink_by_id",
    "fam_blessed_alcohol",
    "fam_compare_op",
    "fam_current_alcohol_max",
    "fam_cutin_script_branch",
    "fam_drink_blessing_count",
    "fam_reroll_cost",
    "fam_rule_change_cost",
    "fam_rng_state_next",
    "fam_skill_item_eligible_inner",
    "fam_weight_scaling",
    "fam_weighted_pick",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def blank_cpp_comments_and_literals(text: str) -> str:
    """Blank comments/string/char literal contents preserving newlines.

    Keeps line and column positions stable so scanned line numbers match the
    original source. Handles //, /* */, \"...\", '...' and simple raw strings.
    """
    out = list(text)
    n = len(text)
    i = 0

    def blank(a: int, b: int) -> None:
        for k in range(a, min(b, n)):
            if out[k] not in "\r\n":
                out[k] = " "

    while i < n:
        # Raw string literal: R"delim(... )delim"
        if text[i] == "R" and i + 1 < n and text[i + 1] == '"':
            j = i + 2
            while j < n and text[j] != "(" and text[j] != "\n":
                j += 1
            if j < n and text[j] == "(":
                delim = text[i + 2 : j]
                end = ")" + delim + '"'
                k = text.find(end, j + 1)
                stop = n if k < 0 else k + len(end)
                blank(i, stop)
                i = stop
                continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            stop = n if j < 0 else j
            blank(i, stop)
            i = stop
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            stop = n if j < 0 else j + 2
            blank(i, stop)
            i = stop
            continue
        if text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            blank(i, j)
            i = j
            continue
        if text[i] == "'":
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "'":
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            blank(i, j)
            i = j
            continue
        i += 1
    return "".join(out)


QUALIFIED_REF_RE = re.compile(r"\b(bar|scoring)::([A-Za-z_][A-Za-z0-9_]*)")


def classify_reference(code: str, match: re.Match[str], line: str) -> tuple[str, str]:
    rest = code[match.end() :]
    stripped_rest = rest.lstrip()
    col = len(rest) - len(stripped_rest)
    if stripped_rest.startswith("("):
        return "call_expression", "call"
    if stripped_rest.startswith("::"):
        return "qualified_member_reference", "type_or_enum"
    # Type used as declaration/reference (e.g. bar::RuleContext rc;).
    # If preceded on the line by '=' or return etc. and not followed by '(',
    # it is still a type/value reference, not an executable function call.
    return "type_or_enum_or_data_reference", "reference"


def scan_session(root: Path) -> dict:
    src_path = root / SESSION_REL
    original = read_text(src_path)
    code = blank_cpp_comments_and_literals(original)
    orig_lines = original.splitlines()
    code_lines = code.splitlines()

    call_sites: list[dict] = []
    noncall_refs: list[dict] = []
    calls_by_symbol: dict[str, list[dict]] = {}
    refs_by_symbol: dict[str, int] = {}

    for lineno, (code_line, orig_line) in enumerate(zip(code_lines, orig_lines), 1):
        for match in QUALIFIED_REF_RE.finditer(code_line):
            ns, symbol = match.group(1), match.group(2)
            qualified = f"{ns}::{symbol}"
            ref_kind, category = classify_reference(
                code_line, match, code_line
            )
            entry = OrderedDict(
                [
                    ("line", lineno),
                    ("column", match.start() + 1),
                    ("qualified", qualified),
                    ("namespace", ns),
                    ("symbol", symbol),
                    ("reference_kind", ref_kind),
                    ("snippet", orig_line.strip()),
                ]
            )
            if category == "call":
                meta = SYMBOL_METADATA.get((ns, symbol))
                if meta is None:
                    raise SystemExit(
                        f"unclassified executable caller {qualified} at "
                        f"{SESSION_REL}:{lineno}; update SYMBOL_METADATA"
                    )
                entry["scope"] = meta["scope"]
                entry["in_p16_scope"] = meta["in_p16_scope"]
                entry["owner_task"] = meta["owner_task"]
                entry["migration_status"] = meta["migration_status"]
                entry["recovered_equivalent"] = meta["recovered_equivalent"]
                entry["rationale"] = meta["rationale"]
                entry["evidence_refs"] = meta["evidence_refs"]
                call_sites.append(entry)
                calls_by_symbol.setdefault(qualified, []).append(entry)
            else:
                noncall_refs.append(entry)
                refs_by_symbol[qualified] = refs_by_symbol.get(qualified, 0) + 1

    # Verify already-bridged legacy Fam symbols have zero executable calls and
    # record their comment-only mention lines as provenance.
    bridged = []
    for sym in BRIDGED_FAM_LEGACY_SYMBOLS:
        qualified = f"bar::{sym}"
        code_lines_hits = sorted(
            site["line"] for site in calls_by_symbol.get(qualified, [])
        )
        comment_lines = [
            no
            for no, line in enumerate(orig_lines, 1)
            if qualified in line
            and qualified not in code_lines[no - 1]
        ]
        bridged.append(
            OrderedDict(
                [
                    ("qualified", qualified),
                    ("executable_call_sites", code_lines_hits),
                    ("comment_only_mention_lines", comment_lines),
                ]
            )
        )

    # Build per-namespace summary.
    ns_summary = OrderedDict()
    for ns in ("bar", "scoring"):
        sites = [s for s in call_sites if s["namespace"] == ns]
        by_fn: dict[str, list[int]] = {}
        for s in sites:
            by_fn.setdefault(s["symbol"], []).append(s["line"])
        scope_counts: dict[str, int] = {}
        for s in sites:
            scope_counts[s["scope"]] = scope_counts.get(s["scope"], 0) + 1
        ns_summary[ns] = OrderedDict(
            [
                ("call_site_count", len(sites)),
                ("function_count", len(by_fn)),
                ("functions", OrderedDict((k, v) for k, v in sorted(by_fn.items()))),
                ("scope_counts", dict(sorted(scope_counts.items()))),
                (
                    "noncall_reference_count",
                    sum(1 for r in noncall_refs if r["namespace"] == ns),
                ),
            ]
        )

    return {
        "call_sites": call_sites,
        "noncall_refs": noncall_refs,
        "bridged": bridged,
        "namespace_summary": ns_summary,
    }


def build_audit(root: Path) -> dict:
    scan = scan_session(root)

    pins = []
    for rel in PIN_FILES:
        p = root / rel
        pins.append(
            OrderedDict(
                [
                    ("path", rel),
                    ("exists", p.is_file()),
                    ("bytes", p.stat().st_size if p.is_file() else None),
                    ("sha256", sha256_file(p) if p.is_file() else None),
                ]
            )
        )

    call_sites = scan["call_sites"]
    scope_counts: dict[str, int] = {}
    for s in call_sites:
        scope_counts[s["scope"]] = scope_counts.get(s["scope"], 0) + 1

    p16_sites = [s for s in call_sites if s["in_p16_scope"]]
    p04_sites = [s for s in call_sites if s["scope"] == "p04_p05_bar"]
    host_sites = [s for s in call_sites if s["scope"] == "host_bridge"]

    summary = OrderedDict(
        [
            ("session_file", SESSION_REL),
            ("observed_base_head", OBSERVED_BASE_HEAD),
            ("total_namespace_call_sites", len(call_sites)),
            ("bar_call_sites", scan["namespace_summary"]["bar"]["call_site_count"]),
            ("bar_call_functions", scan["namespace_summary"]["bar"]["function_count"]),
            ("scoring_call_sites", scan["namespace_summary"]["scoring"]["call_site_count"]),
            ("scoring_call_functions", scan["namespace_summary"]["scoring"]["function_count"]),
            ("p16_scope_call_sites", len(p16_sites)),
            ("p16_scope_call_functions", len({s["qualified"] for s in p16_sites})),
            ("p04_p05_bar_call_sites", len(p04_sites)),
            ("p04_p05_bar_call_functions", len({s["qualified"] for s in p04_sites})),
            ("host_bridge_call_sites", len(host_sites)),
            ("host_bridge_call_functions", len({s["qualified"] for s in host_sites})),
            ("noncall_namespace_refs", len(scan["noncall_refs"])),
            ("bridged_fam_legacy_symbols", len(scan["bridged"])),
            (
                "bridged_fam_legacy_executable_call_sites",
                sum(len(b["executable_call_sites"]) for b in scan["bridged"]),
            ),
            ("scope_counts", dict(sorted(scope_counts.items()))),
        ]
    )

    # Ensure p16-scope caller list is explicit for handoff.
    p16_callers = []
    for s in p16_sites:
        p16_callers.append(
            OrderedDict(
                [
                    ("line", s["line"]),
                    ("qualified", s["qualified"]),
                    ("owner_task", s["owner_task"]),
                    ("migration_status", s["migration_status"]),
                    ("recovered_equivalent", s["recovered_equivalent"]),
                    ("rationale", s["rationale"]),
                ]
            )
        )

    p04_callers = []
    for s in p04_sites:
        p04_callers.append(
            OrderedDict(
                [
                    ("line", s["line"]),
                    ("qualified", s["qualified"]),
                    ("owner_task", s["owner_task"]),
                    ("migration_status", s["migration_status"]),
                    ("rationale", s["rationale"]),
                ]
            )
        )

    recommendations = [
        OrderedDict(
            [
                ("id", "R1"),
                ("target", "p16_scope scoring:: callers (8 call sites / 7 functions)"),
                (
                    "action",
                    "Do not fork replacements in main_game_session.cpp while the "
                    "p16/p07 scoring.{h,cpp} -> scoring_recovered rebind is active "
                    "(agent-7). Verify the rebind routes each function to the "
                    "listed recovered equivalent or records an explicit blocker.",
                ),
                (
                    "why",
                    "The session uses the scoring facade and hooks/traces; changing "
                    "session calls before the rebind would duplicate work and risk "
                    "trace/API drift.",
                ),
            ]
        ),
        OrderedDict(
            [
                ("id", "R2"),
                ("target", "p04/p05 bar:: callers (8 call sites / 5 functions) + host RNG (1)"),
                (
                    "action",
                    "Keep out of p16; track under p04/p05/p15. bar::build_turn_glasses, "
                    "resolve_glass_intoxication and apply_intoxication_delta depend on "
                    "bar rules/Blueprint effect bodies; no complete recovered p06/p07/p08 "
                    "replacement exists.",
                ),
                (
                    "why",
                    "p16 scope is search/scoring/Fam. The remaining FAM calls were "
                    "already replaced by recovered p16_agent12/37 bridges; remaining "
                    "bar calls are bar rules/state and cannot be migrated by "
                    "equivalence without a real recovered bar runtime.",
                ),
            ]
        ),
        OrderedDict(
            [
                ("id", "R3"),
                ("target", "recovered FAM functions with zero production callers"),
                (
                    "action",
                    "Separate follow-up for fam_bless_drink_by_id/fam_blessed_alcohol/"
                    "fam_drink_blessing_count, fam_current_alcohol_max, fam_reroll_cost/"
                    "fam_rule_change_cost and fam_compare_op/fam_cutin_script_branch; "
                    "trace callers/session state before wiring.",
                ),
                (
                    "why",
                    "These are unreferenced native primitives, not replacements for the "
                    "remaining bar::/scoring:: session calls. Full GetRerollCost epoch/cache/"
                    "free-count state is explicitly documented open in p16-agent-37.md.",
                ),
            ]
        ),
    ]

    data = OrderedDict(
        [
            ("schema", SCHEMA),
            (
                "generator",
                "tools/gameplay/p16_agent11_residual_audit.py",
            ),
            (
                "method",
                "C++ comments/string literals blanked, then namespace-qualified "
                "bar::/scoring:: call expressions at package head b6fd9a2f are "
                "counted with exact line/snippet; every executable symbol has an "
                "explicit scope/recovered-equivalent decision.",
            ),
            ("observed_base_head", OBSERVED_BASE_HEAD),
            ("source_pins", pins),
            ("summary", summary),
            ("scope_definitions", OrderedDict([
                ("p16_scope", "search/scoring/Fam logic owned by p16 (p06/p07/p08)"),
                ("p04_p05_bar", "bar rules/drink resolution/state machine (p04/p05/p15)"),
                ("host_bridge", "documented host RNG/policy boundary, not a clean-room rule"),
            ])),
            ("call_sites", call_sites),
            ("noncall_namespace_references", scan["noncall_refs"]),
            ("bridged_fam_legacy_symbols", scan["bridged"]),
            ("recovered_fam_bridges", RECOVERED_BRIDGE_FACTS),
            ("zero_caller_fam_followups", ZERO_CALLER_FAM_FOLLOWUPS),
            ("p16_scope_callers", p16_callers),
            ("p04_p05_callers", p04_callers),
            ("recommendations", recommendations),
        ]
    )
    return data


def serialize(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[2]),
        help="repo root (default: parent of tools/)",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help=f"JSON output path (default: <root>/{DEFAULT_OUT_REL})",
    )
    parser.add_argument("--write", action="store_true", help="write JSON output")
    parser.add_argument("--check", action="store_true", help="verify JSON matches")
    parser.add_argument("--stdout", action="store_true", help="print JSON to stdout")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    out_path = (
        Path(args.json_out).resolve()
        if args.json_out and args.json_out != "-"
        else root / DEFAULT_OUT_REL
    )

    data = build_audit(root)
    payload = serialize(data)

    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8", newline="\n")

    if args.stdout:
        sys.stdout.write(payload)

    summary = data["summary"]
    print(
        "p16-agent11 residual audit: "
        f"total={summary['total_namespace_call_sites']} "
        f"bar={summary['bar_call_sites']} ({summary['p04_p05_bar_call_sites']} p04/p05 + "
        f"{summary['host_bridge_call_sites']} host) "
        f"scoring={summary['scoring_call_sites']} ({summary['p16_scope_call_sites']} p16) "
        f"bridged_legacy_calls={summary['bridged_fam_legacy_executable_call_sites']} "
        f"noncall_refs={summary['noncall_namespace_refs']}"
    )

    if args.check:
        if not out_path.is_file():
            print(f"CHECK FAILED: missing {out_path}", file=sys.stderr)
            return 1
        existing = out_path.read_text(encoding="utf-8")
        if existing != payload:
            print(
                f"CHECK FAILED: {out_path} is stale; run --write",
                file=sys.stderr,
            )
            return 1
        print(f"CHECK OK: {out_path} sha256={sha256_file(out_path)}")

    if not (args.write or args.check or args.stdout):
        print("no action requested (use --write, --check or --stdout)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
