#!/usr/bin/env python3
"""Independent p10/p44/p53 expectation extractor + p18 flow-binding auditor.

Helper slice for task p18 (agent-49): independently audit the owner's
``analysis/ui/runtime/p18_flow_bindings.json`` against the recovered p10 state
machine, the r13 ``ui_bindings`` screen registry, the p44 navigation rules,
the p53 timer/animation sites and the cooked widget animations.

Subcommands
-----------
``expect``
    Derive ``analysis/ui/runtime/p18_agent49_p10_expectations.json`` from the
    committed p10/p44/p53/layout/state-machine artifacts only (no owner
    binding file is read).  Deterministic: sorted keys, LF newlines, no
    timestamps and no absolute host paths.

``r13-gaps``
    Compare the independent expectations against the existing r13
    ``ui_bindings`` screen registry (``src/ui/screens/ui_bindings.cpp`` +
    ``analysis/ui/inputs/r13_registry.json`` + the runtime bindings report) and
    write ``analysis/ui/runtime/p18_agent49_r13_gap_audit.json``: which flows,
    events, navigation edges, timers and animations the r13 registry does NOT
    model yet (i.e. what a complete p18 flow bindings file has to add).

``audit``
    Load the owner ``p18_flow_bindings.json``, compare every flow, screen,
    navigation edge, timer and animation against the independent expectations,
    reconcile the owner summary counts, and write a deterministic gap report
    ``analysis/ui/runtime/p18_agent49_flow_audit.json``.

Stdlib only (Python 3.12).  Exit code 0 when the report is written (use
``--strict`` to exit 1 when gaps are found); the owner-audit report carries
``"status"`` (``pass`` / ``gaps``) so callers can inspect every gap in one run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

SCHEMA_EXPECTATIONS = "dgps4.p18_agent49_p10_expectations/1"
SCHEMA_R13_GAPS = "dgps4.p18_agent49_r13_gap_audit/1"
SCHEMA_AUDIT = "dgps4.p18_agent49_flow_audit/1"
GENERATOR = "tools/ui/p18_agent49_audit.py"

REPO_DEFAULT = Path(__file__).resolve().parents[2]

INPUT_PATHS = [
    "analysis/ui/recovered_ui_flow.json",
    "analysis/ui/inputs/p44/ui_nav_rules.json",
    "analysis/ui/inputs/p44/ui_blueprint_behavior.json",
    "analysis/ui/inputs/p53/blueprint_evidence.json",
    "analysis/ui/umg_bytecode_lift.json",
    "analysis/gameplay/state_machine.json",
    "analysis/ui/layouts/index.json",
    "analysis/ui/layouts/screens.json",
    "analysis/ui/runtime/ui_layouts_bundle.json",
    "analysis/ui/inputs/r13_registry.json",
    "src/ui/screens/ui_bindings.cpp",
    "src/ui/screens/ui_bindings.h",
]

OWNER_COUNTS = {"flows": 37, "navigation": 33, "timers": 16, "enter_animations": 12}

# p10 flow trigger prefixes that differ from the functional screen id.
TRIGGER_SCREEN_ALIASES = {"difficulty": "difficulty_select"}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _dump_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_bytes(text.encode("utf-8"))


def _input_table(repo: Path) -> list[dict]:
    rows = []
    for rel in INPUT_PATHS:
        p = repo / rel
        if not p.is_file():
            rows.append({"path": rel, "present": False, "bytes": 0, "sha256": None})
            continue
        data = p.read_bytes()
        rows.append({"path": rel, "present": True, "bytes": len(data),
                     "sha256": _sha256(data)})
    return sorted(rows, key=lambda r: r["path"])


def _short_package(asset_path: str) -> str:
    name = asset_path.replace("\\", "/").rsplit("/", 1)[-1]
    if name.endswith(".uasset"):
        name = name[: -len(".uasset")]
    return name


# ---------------------------------------------------------------------------
# Expectation extraction (p10 / p44 / p53 / layouts / state machine)
# ---------------------------------------------------------------------------

def extract_expectations(repo: Path) -> dict:
    flow = _load_json(repo / "analysis/ui/recovered_ui_flow.json")
    nav_raw = _load_json(repo / "analysis/ui/inputs/p44/ui_nav_rules.json")
    p44 = _load_json(repo / "analysis/ui/inputs/p44/ui_blueprint_behavior.json")
    p53 = _load_json(repo / "analysis/ui/inputs/p53/blueprint_evidence.json")
    lift = _load_json(repo / "analysis/ui/umg_bytecode_lift.json")
    sm = _load_json(repo / "analysis/gameplay/state_machine.json")
    layouts_index = _load_json(repo / "analysis/ui/layouts/index.json")

    # ---- screens (p10 functional screens + bundle groups) -----------------
    screens = []
    for s in flow["screens"]:
        screens.append({
            "id": s["id"],
            "kind": s["kind"],
            "packages": list(s.get("packages", [])),
            "primary_packages": list(s.get("r13_primary_packages", [])),
            "bundle_screens": list(s.get("bundle_screens", [])),
            "controls": [{"id": c["id"], "raw": c["raw"]} for c in s.get("controls", [])],
            "totals": dict(s.get("totals", {})),
        })
    screens.sort(key=lambda s: s["id"])
    screen_ids = [s["id"] for s in screens]
    bundle_groups = []
    for g in flow.get("bundle_screen_groups", []):
        if isinstance(g, dict):
            bundle_groups.append(g.get("id") or g.get("group") or g.get("name"))
        else:
            bundle_groups.append(str(g))
    bundle_groups = sorted(x for x in bundle_groups if x)

    # ---- flows (p10 37 flows) ---------------------------------------------
    flows = []
    for f in flow["flows"]:
        refs = sorted(set(re.findall(r"\bG\d{2,}\b", " ".join(
            [str(f.get("trigger", "")), str(f.get("result", "")), str(f.get("evidence", ""))]))))
        flows.append({
            "id": f["id"],
            "index": f.get("index"),
            "trigger": f.get("trigger"),
            "trigger_screens": list(f.get("trigger_screens", [])),
            "result": f.get("result"),
            "status": f.get("status"),
            "evidence": f.get("evidence"),
            "state_machine_refs": refs,
        })
    flows.sort(key=lambda f: (f["index"] if isinstance(f["index"], int) else 999, f["id"]))
    flow_status = Counter(f["status"] for f in flows)

    # atomic trigger tokens: split on '/' and ',' outside parentheses; a bare
    # continuation after `screen.control/continuation` inherits the screen
    # prefix (e.g. `title.discord/twitter` -> title.discord + title.twitter).
    trigger_tokens = []
    for f in flows:
        raw = str(f.get("trigger", ""))
        base = re.sub(r"\([^)]*\)", "", raw)
        last_screen = None
        for piece in re.split(r"\s*/\s*|,\s*", base):
            piece = piece.strip()
            if not piece:
                continue
            head = piece.split(".", 1)[0]
            if "." in piece and (head in screen_ids or head in TRIGGER_SCREEN_ALIASES):
                last_screen = head
            elif last_screen is not None and "." not in piece and " " not in piece and re.fullmatch(r"[a-z_]+", piece):
                piece = f"{last_screen}.{piece}"
            else:
                last_screen = None
            trigger_tokens.append({"flow": f["id"], "token": piece,
                                   "screens": f["trigger_screens"]})
    trigger_tokens.sort(key=lambda x: (x["token"], x["flow"]))

    # normalized trigger events: screen-scoped control tokens vs global events
    for f in flows:
        scoped = []
        events = []
        for t in trigger_tokens:
            if t["flow"] != f["id"]:
                continue
            tok = t["token"]
            if "." in tok:
                head, rest = tok.split(".", 1)
                screen = TRIGGER_SCREEN_ALIASES.get(head, head)
                if screen in screen_ids:
                    scoped.append({"screen": screen, "rest": rest, "token": tok})
                else:
                    events.append(tok)
            else:
                events.append(tok)
        f["trigger_controls"] = scoped
        f["trigger_events"] = events

    # ---- navigation (p44 ui_nav_rules + p10 nav) --------------------------
    rules = []
    unified = []
    for r in nav_raw["rules"]:
        configured = OrderedDict()
        pkg = r.get("package") or _short_package(r.get("asset_path", ""))
        owner = r.get("navigation_export_widget_path") or r.get("owner_widget") or r.get("navigation_export_name")
        for direction in sorted(r.get("directions_configured", {})):
            d = r["directions_configured"][direction]
            configured[direction] = {"rule": d.get("rule"), "target_widget": d.get("target_widget")}
            unified.append({
                "source": "serialized_rule",
                "package": pkg,
                "owner": owner,
                "direction": direction,
                "rule": d.get("rule"),
                "target_widget": d.get("target_widget"),
            })
        rules.append({
            "package": pkg,
            "owner_widget": owner,
            "navigation_export_name": r.get("navigation_export_name"),
            "directions_configured": configured,
            "directions_unset": sorted(r.get("directions_unset", [])),
        })
    rules.sort(key=lambda r: (r["package"], r["owner_widget"] or ""))

    edges = []
    for e in nav_raw["explicit_edges"]:
        src = e.get("source", "")
        kind = "runtime" if "runtime" in src else "serialized"
        edges.append({
            "package": e.get("package"),
            "owner": e.get("owner_widget"),
            "direction": e.get("direction"),
            "target_widget": e.get("target_widget"),
            "target_expr": e.get("target_expr"),
            "kind": kind,
            "source": src,
            "function": e.get("function"),
            "bytecode_offset": e.get("bytecode_offset"),
        })
    edges.sort(key=lambda e: (e["package"] or "", e["direction"] or "", e["owner"] or "",
                              e["kind"], e["target_widget"] or "", e["target_expr"] or ""))

    overrides = []
    for o in nav_raw.get("runtime_overrides", []):
        overrides.append({
            "package": o.get("package"),
            "function": o.get("function"),
            "bytecode_offset": o.get("bytecode_offset"),
            "direction": o.get("direction"),
            "direction_enum_value": o.get("direction_enum_value"),
            "owner_expr": o.get("owner_expr"),
            "target_expr": o.get("target_expr"),
            "target_widget": o.get("target_widget"),
        })
    overrides.sort(key=lambda o: (o["package"] or "", o["bytecode_offset"] if isinstance(o["bytecode_offset"], int) else -1, o["direction"] or ""))
    for o in overrides:
        unified.append({
            "source": "runtime_override",
            "package": o["package"],
            "owner": o["owner_expr"],
            "direction": o["direction"],
            "rule": "Explicit",
            "target_widget": o.get("target_widget"),
            "target_expr": o.get("target_expr"),
            "function": o["function"],
            "bytecode_offset": o["bytecode_offset"],
        })
    unified.sort(key=lambda u: (u["package"] or "", u["direction"] or "", u["owner"] or "", u["source"]))
    unified_keys = {(u["package"], u["owner"], u["direction"]) for u in unified}
    nav = {
        "summary_p44": {k: nav_raw.get("summary", {}).get(k) for k in (
            "navigation_export_count", "navigation_owner_count", "owners_with_rules",
            "owners_without_properties", "packages_with_navigation", "directions_configured",
            "directions_unset", "explicit_edges_serialized", "explicit_edges_runtime",
            "explicit_edges_total", "runtime_override_calls", "rules_by_kind")},
        "rules": rules,
        "explicit_edges": edges,
        "runtime_overrides": overrides,
        "unified_bindings": unified,
        "unified_unique_keys": len(unified_keys),
        "p10_nav_counts": {
            "rules": len(flow.get("navigation", {}).get("rules", [])),
            "explicit_edges": len(flow.get("navigation", {}).get("explicit_edges", [])),
            "runtime_overrides": len(flow.get("navigation", {}).get("runtime_overrides", [])),
        },
        "count_reconciliation": {
            "configuration_directions": 22,
            "explicit_edges_serialized": 13,
            "explicit_edges_runtime": 5,
            "runtime_override_calls": 5,
            "unique_bindings_rule_dirs_plus_runtime_overrides": len(unified_keys),
            "raw_sum_rules_plus_edges_plus_overrides": 14 + 18 + 5,
            "owner_claim_navigation": OWNER_COUNTS["navigation"],
            "note": "22 serialized rule directions (13 Explicit incl. edges + 4 Custom + 4 Wrap + 1 Stop) "
                    "plus 5 runtime SetNavigationRuleExplicit overrides = 27 binding calls / 26 distinct "
                    "(package, owner, direction) keys (two Right overrides share the same "
                    "WB_MainGame_BeforeStart_V2 CallFunc_Array_Get_Item_1 owner); the 5 runtime "
                    "explicit_edges are the same 5 sites as runtime_overrides. The owner '33 nav' claim "
                    "does not match any committed p44/p10 count and needs the owner file/schema to reconcile.",
        },
    }

    # ---- timers (p53 sites + handle ops, cross-checked with lift) ---------
    lift_packages = lift.get("packages", {})

    timer_sites = []
    timer_ops = []
    for p in p53["packages"]:
        name = p.get("asset_name") or _short_package(p.get("package", ""))
        by_delegate = {}
        for d in p.get("delegate_binds") or []:
            dv = d.get("delegate", {}).get("name")
            if dv and d.get("function_name"):
                by_delegate.setdefault(dv, d["function_name"])
        for t in p.get("timers") or []:
            args = t.get("args", [])
            delegate_var = args[0].get("name") if len(args) > 0 else None
            if len(args) > 1:
                time_val = args[1].get("value") if args[1].get("kind") == "const" else args[1].get("name")
            else:
                time_val = None
            looping = args[2].get("value") if len(args) > 2 and args[2].get("kind") == "const" else None
            max_once = args[3].get("value") if len(args) > 3 and args[3].get("kind") == "const" else None
            init_delay = args[4].get("value") if len(args) > 4 and args[4].get("kind") == "const" else None
            variance = args[5].get("value") if len(args) > 5 and args[5].get("kind") == "const" else None
            timer_sites.append({
                "package": name,
                "function": t.get("function"),
                "line_index": t.get("line_index"),
                "call": t.get("call"),
                "delegate_var": delegate_var,
                "delegate_function": by_delegate.get(delegate_var),
                "time": time_val,
                "looping": looping,
                "max_once_per_frame": max_once,
                "initial_start_delay": init_delay,
                "initial_start_delay_variance": variance,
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

    # cross-check: literal K2_SetTimerDelegate call sites in the bytecode lift
    lift_timer_calls = []
    lift_handle_assigns = []
    call_re = re.compile(r"KismetSystemLibrary\.K2_SetTimerDelegate\(")
    assign_re = re.compile(r"^\s*([A-Za-z0-9_ ]+?)\s*=\s*CallFunc_K2_SetTimerDelegate_ReturnValue")
    for pkg_name in sorted(lift_packages):
        p = lift_packages[pkg_name]
        for fn in p.get("functions", []):
            lines = fn.get("pseudocode", [])
            for i, line in enumerate(lines):
                if call_re.search(line):
                    handle = None
                    if i + 1 < len(lines):
                        m = assign_re.match(lines[i + 1])
                        if m:
                            handle = m.group(1).strip()
                    lift_timer_calls.append({"package": pkg_name, "function": fn.get("name"),
                                             "line_index": i, "handle_var_after": handle})
                elif assign_re.match(line):
                    m = assign_re.match(line)
                    lift_handle_assigns.append({"package": pkg_name, "function": fn.get("name"),
                                                "line_index": i, "handle_var": m.group(1).strip()})
    lift_timer_calls.sort(key=lambda x: (x["package"], x["function"] or "", x["line_index"]))
    lift_handle_assigns.sort(key=lambda x: (x["package"], x["function"] or "", x["line_index"]))
    ops_by_call = Counter(op["call"] for op in timer_ops)
    timers = {
        "sites": timer_sites,
        "handle_ops": timer_ops,
        "counts": {
            "packages": len(sorted({t["package"] for t in timer_sites} | {t["package"] for t in timer_ops})),
            "sites": len(timer_sites),
            "handle_ops": len(timer_ops),
            "handle_ops_by_call": dict(sorted(ops_by_call.items())),
            "sites_plus_ops": len(timer_sites) + len(timer_ops),
        },
        "lift_cross_check": {
            "k2_set_timer_delegate_calls": lift_timer_calls,
            "call_count": len(lift_timer_calls),
            "handle_assign_lines": lift_handle_assigns,
        },
        "count_reconciliation": {
            "owner_claim_timers": OWNER_COUNTS["timers"],
            "sites": len(timer_sites),
            "handle_ops": len(timer_ops),
            "sites_plus_ops": len(timer_sites) + len(timer_ops),
            "note": "originals expose 5 K2_SetTimerDelegate call sites (4 packages) and 14 timer handle ops "
                    "(10 ClearAndInvalidate + 4 IsValid). No committed count equals the owner '16 timers'; "
                    "reconcile with the owner file/schema when available.",
        },
    }

    # ---- named animations from the 101 cooked widget documents ------------
    layout_files = sorted((repo / "analysis/ui/layouts/widgets").glob("**/*.json"))
    animations = []
    anim_packages = set()
    all_packages = set()
    for path in layout_files:
        doc = _load_json(path)
        pkg = doc.get("asset_name") or _short_package(doc.get("file", path.name))
        all_packages.add(pkg)
        for a in doc.get("animations") or []:
            bindings = []
            for b in a.get("animation_bindings") or []:
                bindings.append(b.get("widget_name"))
            animations.append({
                "package": pkg,
                "name": a.get("name"),
                "display_label": a.get("display_label"),
                "bindings": [b for b in bindings if b],
                "binding_count": len(bindings),
                "playback_range": a.get("playback_range"),
            })
            anim_packages.add(pkg)
    animations.sort(key=lambda a: (a["package"], a["name"] or ""))

    play_calls = []
    for p in p53["packages"]:
        name = p.get("asset_name") or _short_package(p.get("package", ""))
        for a in p.get("animation_calls") or []:
            anim_name = None
            for arg in a.get("args", []):
                if arg.get("kind") == "instance_variable":
                    anim_name = arg.get("name")
                    break
            play_calls.append({
                "package": name,
                "function": a.get("function"),
                "call": (a.get("call") or "").split(":")[-1],
                "animation": anim_name,
                "line_index": a.get("line_index"),
            })
    play_calls.sort(key=lambda c: (c["package"], c["function"] or "", c["line_index"] if isinstance(c["line_index"], int) else -1))
    documented_pairs = sorted({(c["package"], c["animation"]) for c in play_calls if c["animation"]})

    # candidate "enter" sets (reconciliation only; owner definition pending)
    enter_labels = {"Start", "In", "FadeIn", "Show", "BlackIn", "FadeInV2", "FadeInMessage",
                    "FadeIn_Fam", "FadeIn_Player", "Draw", "LevelUp", "RoundUp"}
    enter_candidates = [a for a in animations
                        if (a["display_label"] or (a["name"] or "").removesuffix("_INST")) in enter_labels]
    anims = {
        "named_animations": animations,
        "counts": {
            "layout_packages": len(all_packages),
            "packages_with_animations": len(anim_packages),
            "named_animations": len(animations),
            "bytecode_animation_calls": len(play_calls),
            "distinct_package_animation_pairs_in_bytecode": len(documented_pairs),
        },
        "bytecode_animation_calls": play_calls,
        "count_reconciliation": {
            "owner_claim_enter_animations": OWNER_COUNTS["enter_animations"],
            "named_animations": len(animations),
            "packages_with_animations": len(anim_packages),
            "bytecode_calls": len(play_calls),
            "distinct_package_label_pairs": len(documented_pairs),
            "entry_like_label_candidates": len(enter_candidates),
            "note": "'12 enter anims' is not derivable from committed p10/p53 counts "
                    "(77 named / 33 packages / 61 distinct called labels / "
                    f"{len(enter_candidates)} entry-like label candidates); needs owner list to reconcile.",
        },
    }

    # ---- state machine (gameplay evidence) --------------------------------
    state_ids = sorted(s.get("id") for s in sm.get("states", []))
    transition_ids = sorted(t.get("id") for t in sm.get("transitions", []))
    state_machine = {
        "states": state_ids,
        "state_count": len(state_ids),
        "transition_count": len(transition_ids),
        "flows": sorted(sm.get("flows", {}).keys()),
        "flow_step_counts": {k: len(v.get("steps", [])) for k, v in sorted(sm.get("flows", {}).items())
                             if isinstance(v, dict)},
        "transition_ids": transition_ids,
    }

    # ---- ui_blueprint_behavior summary ------------------------------------
    p44_packages = p44.get("packages", {})
    p44_package_items = p44_packages.items() if isinstance(p44_packages, dict) else []
    p44_summary = {
        "packages": len(p44_packages),
        "runtime_nav_overrides": len(p44.get("runtime_navigation_overrides") or []),
        "packages_with_timer_calls": sorted(
            name for name, p in p44_package_items
            if any("SetTimer" in str(t) for t in p.get("call_tags", []))),
    }

    return {
        "schema": SCHEMA_EXPECTATIONS,
        "generator": GENERATOR,
        "inputs": _input_table(repo),
        "screens": {
            "count": len(screens),
            "ids": screen_ids,
            "items": screens,
            "bundle_screen_groups": bundle_groups,
            "bundle_screen_group_count": len(bundle_groups),
        },
        "flows": {
            "count": len(flows),
            "by_status": dict(sorted(flow_status.items())),
            "items": flows,
            "trigger_tokens": trigger_tokens,
        },
        "navigation": nav,
        "timers": timers,
        "animations": anims,
        "state_machine": state_machine,
        "ui_blueprint_behavior": p44_summary,
        "owner_claims": dict(OWNER_COUNTS),
        "self_check": {
            "screens_18": len(screens) == 18,
            "flows_37": len(flows) == 37,
            "nav_rules_14": len(rules) == 14,
            "nav_edges_18": len(edges) == 18,
            "nav_runtime_overrides_5": len(overrides) == 5,
            "nav_unified_27_calls_26_unique_keys": len(unified) == 27 and len(unified_keys) == 26,
            "timer_sites_5": len(timer_sites) == 5,
            "timer_handle_ops_14": len(timer_ops) == 14,
            "lift_timer_calls_5": len(lift_timer_calls) == 5,
            "named_animations_77": len(animations) == 77,
            "anim_packages_33": len(anim_packages) == 33,
            "state_machine_states_22": len(state_ids) == 22,
            "state_machine_transitions_42": len(transition_ids) == 42,
        },
    }


# ---------------------------------------------------------------------------
# r13 ui_bindings static extraction + gap audit
# ---------------------------------------------------------------------------

def _scan_parens(text: str, open_idx: int) -> tuple[str, int]:
    """Return (inside_text, close_idx) for the '(' at open_idx (string-aware)."""
    depth = 0
    in_str = False
    esc = False
    i = open_idx
    while i < len(text):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return text[open_idx + 1:i], i
        i += 1
    raise ValueError(f"unbalanced parentheses at {open_idx}")


def _split_args(argstr: str) -> list[str]:
    out, depth, in_str, esc, cur = [], 0, False, False, []
    for c in argstr:
        if in_str:
            cur.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
            cur.append(c)
        elif c == "(":
            depth += 1
            cur.append(c)
        elif c == ")":
            depth -= 1
            cur.append(c)
        elif c == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return out


def _c_str(expr: str) -> str | None:
    expr = expr.strip()
    m = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', expr)
    if m:
        return m.group(1).replace('\\xE2\\x96\\xB2', '\\xE2\\x96\\xB2')
    return None


def _parse_chained_calls(chain: str) -> dict:
    """Parse `.key("x")`, `.del("W", "D")`, ... chained builder calls."""
    out: dict = {"delegates": [], "methods": []}
    pos = 0
    pat = re.compile(r"\.([A-Za-z_]\w*)\s*\(")
    while True:
        m = pat.search(chain, pos)
        if not m:
            break
        name = m.group(1)
        inner, close = _scan_parens(chain, m.end() - 1)
        args = _split_args(inner)
        out["methods"].append(name)
        if name == "del" and len(args) >= 2:
            out["delegates"].append({"component": _c_str(args[0]) or args[0],
                                     "delegate": _c_str(args[1]) or args[1]})
        elif name == "key_on" and len(args) >= 2:
            out["key"] = _c_str(args[0])
            out["key_widget"] = _c_str(args[1])
        elif name == "key" and args:
            out["key"] = _c_str(args[0])
        elif name == "runtime_key" and args:
            out["runtime_key"] = _c_str(args[0])
        elif name == "runtime_var" and args:
            out["runtime_var"] = _c_str(args[0])
        elif name == "literal" and args:
            out["literal"] = _c_str(args[0])
        elif name == "guard" and args:
            out["guard"] = _c_str(args[0])
        elif name == "vis" and args:
            out["visibility"] = _c_str(args[0])
        elif name == "group" and args:
            out["group"] = _c_str(args[0])
        elif name == "page" and args:
            out["page"] = _c_str(args[0])
        elif name == "note" and args:
            out["note"] = _c_str(args[0])
        elif name == "nonfocus":
            out["focusable"] = False
        elif name == "def":
            out["default_focus"] = True
        pos = close + 1
    return out


def parse_ui_bindings_cpp(repo: Path) -> dict:
    text = (repo / "src/ui/screens/ui_bindings.cpp").read_text(encoding="utf-8")
    screens: dict[str, dict] = {}
    for m in re.finditer(r's\.id = "([a-z_]+)";(.*?)screens\.push_back\(s\);', text, re.S):
        sid, body = m.group(1), m.group(2)
        vars_ = dict(re.findall(r'const char\*\s+(\w+)\s*=\s*"((?:[^"\\]|\\.)*)";', body))
        groups_m = re.search(r"s\.x07_groups\s*=\s*\{([^}]*)\};", body)
        groups = re.findall(r'"([^"]+)"', groups_m.group(1)) if groups_m else []
        layouts = []
        lay_m = re.search(r"s\.layouts\s*=\s*\{(.*?)\};", body, re.S)
        if lay_m:
            for lm in re.finditer(r'Layout\("([^"]+)",\s*"([^"]+)"(?:\s*,\s*(true|false))?', lay_m.group(1)):
                layouts.append({"package": lm.group(1), "group": lm.group(2),
                                "primary": lm.group(3) != "false"})
        layer = re.search(r's\.layer\s*=\s*"([^"]*)"', body)
        interactive = re.search(r"s\.interactive\s*=\s*(true|false)", body)
        has_focus = re.search(r"s\.has_focus\s*=\s*(true|false)", body)
        back_action = re.search(r's\.back_action\s*=\s*"([^"]*)"', body)

        controls = []
        dynamic_rows = []
        rows_m = re.search(r"kRows\[\]\s*=\s*\{(.*?)\};", body, re.S)
        if rows_m:
            for rm in re.finditer(r'\{\s*"(row_[a-z_]+)",\s*"([^"]+)",\s*"([^"]+)",\s*"([a-z]+)"\s*\}', rows_m.group(1)):
                dynamic_rows.append({"id": rm.group(1), "path": rm.group(2),
                                     "key": rm.group(3), "page": rm.group(4)})

        for pm in re.finditer(r"s\.controls\.push_back\(", body):
            open_idx = pm.end() - 1
            stmt, _ = _scan_parens(body, open_idx)
            cb = stmt.find("CtrlBuilder(")
            if cb < 0:
                continue
            first_args, after_cb = _scan_parens(stmt, cb + len("CtrlBuilder"))
            args = _split_args(first_args)
            if len(args) < 3:
                continue
            id_expr, pkg_expr, widget_expr = args[0], args[1], args[2]
            chain = stmt[after_cb + 1:]
            chain_info = _parse_chained_calls(chain)
            id_lit = _c_str(id_expr)
            pkg_lit = _c_str(pkg_expr)
            if pkg_lit is None and pkg_expr in vars_:
                pkg_lit = vars_[pkg_expr]
            if id_lit is None:
                # dynamic row loop: r.action / S / widget_path.c_str()
                for row in dynamic_rows:
                    ctrl = {
                        "id": row["id"], "package": pkg_lit or "WB_Setting",
                        "widget": (vars_.get("P", "") + row["path"]) if "P" in vars_ else row["path"],
                        "delegates": list(chain_info["delegates"]),
                        "key": row["key"], "visibility": "page", "page": row["page"],
                        "focusable": chain_info.get("focusable", True),
                        "default_focus": chain_info.get("default_focus", False),
                        "dynamic_row": True,
                    }
                    controls.append(ctrl)
                continue
            widget = _c_str(widget_expr)
            if widget is None:
                wm = re.search(r'std::string\((\w+)\)\s*\+\s*"([^"]*)"', widget_expr)
                if wm:
                    widget = vars_.get(wm.group(1), "") + wm.group(2)
                else:
                    widget = widget_expr
            controls.append({
                "id": id_lit,
                "package": pkg_lit or pkg_expr,
                "widget": widget,
                "delegates": list(chain_info["delegates"]),
                "key": chain_info.get("key"),
                "key_widget": chain_info.get("key_widget"),
                "runtime_key": chain_info.get("runtime_key"),
                "runtime_var": chain_info.get("runtime_var"),
                "literal": chain_info.get("literal"),
                "guard": chain_info.get("guard"),
                "visibility": chain_info.get("visibility"),
                "group": chain_info.get("group"),
                "page": chain_info.get("page"),
                "focusable": chain_info.get("focusable", True),
                "default_focus": chain_info.get("default_focus", False),
                "dynamic_row": False,
                "note": chain_info.get("note"),
            })

        screens[sid] = {
            "id": sid,
            "groups": groups,
            "layouts": layouts,
            "layer": layer.group(1) if layer else None,
            "interactive": (interactive.group(1) == "true") if interactive else None,
            "has_focus": (has_focus.group(1) == "true") if has_focus else None,
            "back_action": back_action.group(1) if back_action else None,
            "controls": controls,
            "dynamic_rows": dynamic_rows,
            "static_control_statements": len([c for c in controls if not c["dynamic_row"]]),
        }

    unknown = []
    um = re.search(r"known_unknown_items\(\)\s*\{.*?kItems\s*=\s*\{(.*?)\n\s*\};", text, re.S)
    if um:
        for im in re.finditer(r'\{"([a-z0-9_.]+)",\s*"([a-z]+)",\s*"', um.group(1)):
            unknown.append({"id": im.group(1), "area": im.group(2)})
    return {"screens": screens, "known_unknown_items": unknown}


def extract_r13_actions_from_report(report: dict) -> dict:
    """Map screen -> sorted action ids observed in the r13 binding report."""
    out: dict[str, set] = {}
    for b in report.get("bindings", []):
        bid = b.get("id", "")
        screen = b.get("screen")
        if not screen or not bid.startswith("screen."):
            continue
        parts = bid.split(".")
        if len(parts) < 4:
            continue
        action = parts[2]
        if action in ("layout", "text"):
            continue
        out.setdefault(screen, set()).add(action)
    return {k: sorted(v) for k, v in sorted(out.items())}


def _flow_r13_resolution(flow: dict, r13_controls: dict, screen_ids: set) -> dict:
    """Classify a p10 flow's trigger tokens vs the r13 screen/control registry."""
    resolved, unmatched, events = [], [], []
    for tc in flow.get("trigger_controls", []):
        screen, rest = tc["screen"], tc["rest"]
        controls = set(r13_controls.get(screen, []))
        parts = [p for p in rest.split("/") if p]
        for part in parts:
            qualifier = None
            if part not in controls and " " in part:
                first, qualifier = part.split(" ", 1)
                if first in controls:
                    resolved.append({"token": f"{screen}.{first}", "match": "control",
                                     "qualifier": qualifier.strip()})
                    continue
                part = first
            if part in controls:
                resolved.append({"token": f"{screen}.{part}", "match": "control"})
            elif part == "tabs" and any(c.startswith("tab_") for c in controls):
                resolved.append({"token": f"{screen}.{part}", "match": "control-family",
                                 "controls": sorted(c for c in controls if c.startswith("tab_"))})
            elif part == "rows" and any(c.startswith("row_") for c in controls):
                resolved.append({"token": f"{screen}.{part}", "match": "control-family",
                                 "controls": sorted(c for c in controls if c.startswith("row_"))})
            else:
                unmatched.append({"token": f"{screen}.{part}", "actions": sorted(controls)})
    events.extend(flow.get("trigger_events", []))

    result = str(flow.get("result", ""))
    targets = set()
    for sid in screen_ids:
        if re.search(r"\b" + re.escape(sid) + r"\b", result):
            targets.add(sid)
    if re.search(r"\bconfirm\b", result):
        targets.add("settings_confirm")
    return {
        "resolved_controls": resolved,
        "unmatched_trigger_tokens": unmatched,
        "trigger_events": events,
        "target_screens": sorted(targets),
        "target_screens_missing_in_r13": sorted(t for t in targets if t not in screen_ids),
    }


def r13_gap_audit(repo: Path, expectations: dict, report_path: Path | None = None) -> dict:
    parsed = parse_ui_bindings_cpp(repo)
    r13_reg = _load_json(repo / "analysis/ui/inputs/r13_registry.json")
    r13_report = None
    if report_path and report_path.is_file():
        r13_report = _load_json(report_path)
    elif (repo / "analysis/ui/runtime/p18_agent49_r13_bindings_report.json").is_file():
        r13_report = _load_json(repo / "analysis/ui/runtime/p18_agent49_r13_bindings_report.json")

    p10_screens = {s["id"]: s for s in expectations["screens"]["items"]}
    r13_screens = parsed["screens"]
    screen_ids = set(p10_screens)
    r13_ids = set(r13_screens)

    # ---- screens & controls ------------------------------------------------
    r13_controls = {sid: sorted(c["id"] for c in s["controls"]) for sid, s in r13_screens.items()}
    report_actions = extract_r13_actions_from_report(r13_report) if r13_report else {}
    screen_rows = []
    controls_missing, controls_extra, rows_expected_total, rows_actual_total = [], [], 0, 0
    for sid in sorted(screen_ids):
        p10 = p10_screens[sid]
        r13 = r13_screens.get(sid)
        expected_exact, expected_row_total = set(), 0
        for c in p10["controls"]:
            rm = re.match(r"(\d+)\s+row_\*", c["raw"])
            if rm and c["id"] == rm.group(1):
                expected_row_total += int(rm.group(1))
            elif c["raw"].startswith("15 row_*"):
                expected_row_total += 15
            else:
                expected_exact.add(c["id"])
        actual = set(r13_controls.get(sid, [])) if r13 else set()
        actual_rows = {c for c in actual if c.startswith("row_")}
        expected_rows = {c for c in actual_rows} if expected_row_total else set()
        missing = sorted((expected_exact - actual) | (expected_rows - actual_rows))
        extra = sorted(actual - expected_exact - expected_rows)
        controls_missing.extend({"screen": sid, "control": c} for c in missing)
        controls_extra.extend({"screen": sid, "control": c} for c in extra)
        rows_expected_total += expected_row_total
        rows_actual_total += len(actual_rows)
        screen_rows.append({
            "screen": sid,
            "kind_p10": p10["kind"],
            "layer_r13": r13["layer"] if r13 else None,
            "kind_matches_layer": (r13 is not None and p10["kind"] == r13["layer"]),
            "p10_controls": [c["id"] for c in p10["controls"]],
            "p10_row_wildcard": expected_row_total,
            "r13_controls": sorted(actual),
            "r13_row_controls": sorted(actual_rows),
            "report_actions": report_actions.get(sid, []),
            "controls_missing_in_r13": missing,
            "controls_extra_in_r13": extra,
            "p10_packages": p10["packages"],
            "r13_layouts": [l["package"] for l in r13["layouts"]] if r13 else [],
            "r13_groups": r13["groups"] if r13 else [],
        })

    # ---- r13_registry.json (r13 baseline flows) cross-check ----------------
    r13_reg_flows = r13_reg.get("flows", [])
    reg_flow_mismatches = []
    for i, pf in enumerate(expectations["flows"]["items"]):
        rf = r13_reg_flows[i] if i < len(r13_reg_flows) else None
        if rf is None:
            reg_flow_mismatches.append({"index": i, "flow": pf["id"], "issue": "missing_in_r13_registry"})
            continue
        for k in ("trigger", "result", "status"):
            if rf.get(k) != pf.get(k):
                # r13 registry uses 'confirmed' vs p10 'confirmed'; any diff is recorded
                reg_flow_mismatches.append({"flow": pf["id"], "field": k,
                                            "r13": rf.get(k), "p10": pf.get(k)})

    # ---- flows vs r13 control registry -------------------------------------
    flow_rows = []
    for f in expectations["flows"]["items"]:
        res = _flow_r13_resolution(f, r13_controls, screen_ids)
        res.update({"id": f["id"], "trigger": f["trigger"], "status": f["status"],
                    "trigger_screens": f["trigger_screens"], "result": f["result"]})
        flow_rows.append(res)
    flows_with_event_triggers = [r["id"] for r in flow_rows if r["trigger_events"]]
    flows_with_unmatched_tokens = [r["id"] for r in flow_rows if r["unmatched_trigger_tokens"]]
    flows_with_control_triggers = [r["id"] for r in flow_rows if r["resolved_controls"]]
    event_rollup: dict[str, list[str]] = {}
    for r in flow_rows:
        for ev in r["trigger_events"]:
            event_rollup.setdefault(ev, []).append(r["id"])
    event_triggers = [{"event": ev, "flows": sorted(set(fids))}
                      for ev, fids in sorted(event_rollup.items())]

    # ---- navigation / timers / animations missing in r13 -------------------
    nav = expectations["navigation"]
    timers = expectations["timers"]
    anims = expectations["animations"]
    r13_text = (repo / "src/ui/screens/ui_bindings.cpp").read_text(encoding="utf-8")
    r13_has_timer_code = bool(re.search(r"\b(timer|SetTimer|TimerHandle)\b", r13_text))
    r13_has_anim_code = bool(re.search(r"\b(PlayAnimation|ui_animation|AnimInstance)\b", r13_text))
    r13_has_nav_rules = any(u.get("area") == "navigation" and "rules" in u.get("id", "")
                            for u in parsed["known_unknown_items"])

    return {
        "schema": SCHEMA_R13_GAPS,
        "generator": GENERATOR,
        "inputs": [
            {"path": "src/ui/screens/ui_bindings.cpp", "bytes": (repo / "src/ui/screens/ui_bindings.cpp").stat().st_size,
             "sha256": _sha256((repo / "src/ui/screens/ui_bindings.cpp").read_bytes())},
            {"path": "analysis/ui/inputs/r13_registry.json",
             "bytes": (repo / "analysis/ui/inputs/r13_registry.json").stat().st_size,
             "sha256": _sha256((repo / "analysis/ui/inputs/r13_registry.json").read_bytes())},
        ] + ([{
            "path": "analysis/ui/runtime/p18_agent49_r13_bindings_report.json",
            "bytes": (repo / "analysis/ui/runtime/p18_agent49_r13_bindings_report.json").stat().st_size,
            "sha256": _sha256((repo / "analysis/ui/runtime/p18_agent49_r13_bindings_report.json").read_bytes()),
        }] if r13_report is not None else []),
        "screens": {
            "p10_count": len(p10_screens),
            "r13_count": len(r13_screens),
            "p10_minus_r13": sorted(screen_ids - r13_ids),
            "r13_minus_p10": sorted(r13_ids - screen_ids),
            "kind_layer_mismatches": [r for r in screen_rows if not r["kind_matches_layer"]],
            "controls": {
                "p10_exact_controls": sum(len(r["p10_controls"]) - (1 if r["p10_row_wildcard"] else 0) for r in screen_rows),
                "p10_row_wildcard_total": rows_expected_total,
                "r13_static_controls": sum(len([c for c in r13_controls.get(s, []) if not c.startswith("row_")]) for s in r13_ids),
                "r13_row_controls": rows_actual_total,
                "missing_in_r13": controls_missing,
                "extra_in_r13": controls_extra,
                "matches": not controls_missing and not controls_extra and rows_expected_total == rows_actual_total,
            },
            "rows": screen_rows,
        },
        "r13_registry": {
            "functional_screens": len(r13_reg.get("functional_screens", [])),
            "flows": len(r13_reg_flows),
            "screen_ids_equal_p10": {s.get("id") for s in r13_reg.get("functional_screens", [])} == screen_ids,
            "flow_field_mismatches": reg_flow_mismatches,
            "note": "analysis/ui/inputs/r13_registry.json is the r13 baseline registry (same 18 screens / 37 flows "
                    "as p10 by trigger/result text); it has no navigation/timer/animation binding data.",
        },
        "r13_runtime_report": {
            "present": r13_report is not None,
            "schema": r13_report.get("schema") if r13_report else None,
            "summary": r13_report.get("summary") if r13_report else None,
            "screens_with_actions": len(report_actions),
            "actions_total": sum(len(v) for v in report_actions.values()),
        },
        "flows": {
            "count": len(flow_rows),
            "with_r13_control_triggers": flows_with_control_triggers,
            "with_event_triggers": flows_with_event_triggers,
            "with_unmatched_trigger_tokens": flows_with_unmatched_tokens,
            "event_triggers": event_triggers,
            "event_trigger_count": len(event_triggers),
            "target_screens_missing_in_r13": sorted({t for r in flow_rows for t in r["target_screens_missing_in_r13"]}),
            "items": flow_rows,
            "note": "r13 ui_bindings models only screens/controls/delegates; the 37 flow transitions, "
                    "their events and targets are not modelled in r13 (p18 flow runtime must bind them).",
        },
        "missing_in_r13": {
            "navigation": {
                "r13_rules_unknown_item": r13_has_nav_rules,
                "expected_unique_bindings": nav["unified_unique_keys"],
                "expected_rule_directions": 22,
                "expected_runtime_overrides": 5,
                "expected_explicit_edges": 18,
                "bindings": nav["unified_bindings"],
            },
            "timers": {
                "r13_has_timer_code": r13_has_timer_code,
                "expected_sites": timers["counts"]["sites"],
                "expected_handle_ops": timers["counts"]["handle_ops"],
                "expected_packages": timers["counts"]["packages"],
                "sites": timers["sites"],
                "handle_ops": timers["handle_ops"],
            },
            "animations": {
                "r13_has_animation_code": r13_has_anim_code,
                "expected_named": anims["counts"]["named_animations"],
                "expected_packages": anims["counts"]["packages_with_animations"],
                "expected_bytecode_calls": anims["counts"]["bytecode_animation_calls"],
                "named_animations": [{"package": a["package"], "name": a["name"],
                                      "display_label": a["display_label"], "binding_count": a["binding_count"]}
                                     for a in anims["named_animations"]],
            },
            "flows": {
                "expected": len(flow_rows),
                "with_event_triggers": flows_with_event_triggers,
                "with_unmatched_trigger_tokens": flows_with_unmatched_tokens,
            },
        },
        "count_reconciliation": {
            "navigation": nav["count_reconciliation"],
            "timers": timers["count_reconciliation"],
            "animations": anims["count_reconciliation"],
            "flows": {"owner_claim_flows": OWNER_COUNTS["flows"],
                      "p10_flows": len(flow_rows),
                      "r13_registry_flows": len(r13_reg_flows),
                      "matches": len(flow_rows) == OWNER_COUNTS["flows"]},
        },
        "verdict": {
            "controls_complete": not controls_missing and not controls_extra and rows_expected_total == rows_actual_total,
            "r13_missing_nav_bindings": nav["unified_unique_keys"],
            "r13_missing_timer_sites": timers["counts"]["sites"],
            "r13_missing_timer_ops": timers["counts"]["handle_ops"],
            "r13_missing_named_animations": anims["counts"]["named_animations"],
            "r13_missing_flows": len(flow_rows),
        },
    }


# ---------------------------------------------------------------------------
# Owner flow-binding normalization + audit (schema-adaptive)
# ---------------------------------------------------------------------------

def _walk_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _walk_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_strings(v)


def _record_text(rec) -> str:
    return " ".join(_walk_strings(rec))


def _flatten_records(obj, path=""):
    """All dict entries that look like binding records."""
    out = []
    if isinstance(obj, dict):
        keys = set(obj.keys())
        if keys & {"id", "kind", "type", "event", "trigger", "target", "package", "flow",
                   "func", "function", "timer", "timer_id", "animation", "anim", "screen",
                   "owner", "direction", "delegate", "name", "handle", "label", "action"}:
            out.append((path, obj))
        for k in sorted(obj, key=str):
            v = obj[k]
            if isinstance(v, (dict, list)):
                out.extend(_flatten_records(v, f"{path}.{k}" if path else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_flatten_records(v, f"{path}[{i}]"))
    return out


def _section_items(bindings: dict, name_hints: tuple[str, ...]) -> list[tuple[str, dict]]:
    """Collect records from top-level or one-level-nested sections matching hints."""
    out = []
    if not isinstance(bindings, dict):
        return out
    for k, v in bindings.items():
        kl = str(k).lower()
        if any(h in kl for h in name_hints) and isinstance(v, list):
            for i, item in enumerate(v):
                if isinstance(item, dict):
                    out.append((f"{k}[{i}]", item))
        elif isinstance(v, dict):
            for k2, v2 in v.items():
                kl2 = str(k2).lower()
                if any(h in kl2 for h in name_hints) and isinstance(v2, list):
                    for i, item in enumerate(v2):
                        if isinstance(item, dict):
                            out.append((f"{k}.{k2}[{i}]", item))
    return out


def _match_record(candidates: list[tuple[str, dict]], groups: list[list[str]],
                  forbidden: tuple[str, ...] = ()) -> tuple[str, dict] | None:
    """First record whose text contains every token of any one token group."""
    for path, rec in candidates:
        text = _record_text(rec)
        low = text.lower()
        if any(f.lower() in low for f in forbidden):
            continue
        for tokens in groups:
            if all(t and str(t).lower() in low for t in tokens):
                return path, rec
    return None


def _flatten_values(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _flatten_values(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _flatten_values(v)
    elif isinstance(obj, (str, int, float, bool)):
        yield obj


def audit_bindings(repo: Path, bindings_path: Path, expectations: dict) -> dict:
    raw_bytes = bindings_path.read_bytes()
    bindings = json.loads(raw_bytes.decode("utf-8"))
    all_text = " ".join(_walk_strings(bindings))
    records = _flatten_records(bindings)
    nav = expectations["navigation"]
    timers = expectations["timers"]
    anims = expectations["animations"]

    # -- schema snapshot -----------------------------------------------------
    top_keys = sorted(bindings.keys()) if isinstance(bindings, dict) else []
    sections = {}
    if isinstance(bindings, dict):
        for k in sorted(bindings):
            v = bindings[k]
            if isinstance(v, (list, dict)):
                sections[k] = {"type": type(v).__name__, "count": len(v)}
    record_keys = Counter()
    for _, r in records:
        for k in r:
            record_keys[k] += 1

    flow_recs = _section_items(bindings, ("flow", "transition"))
    screen_recs = _section_items(bindings, ("screen",))
    nav_recs = _section_items(bindings, ("nav", "navigation", "focus", "direction"))
    timer_recs = _section_items(bindings, ("timer", "schedule"))
    anim_recs = _section_items(bindings, ("anim", "enter"))
    # A non-empty typed section is authoritative for its category; the global
    # record corpus is only used when the owner schema has no such section.
    flow_pool = flow_recs or records
    nav_pool = nav_recs or records
    timer_pool = timer_recs or records
    anim_pool = anim_recs or records

    # -- 1. flows ------------------------------------------------------------
    missing_flows, matched_flows = [], []
    flow_detail = []
    for f in expectations["flows"]["items"]:
        fid = f["id"]
        tokens = [t["token"] for t in expectations["flows"]["trigger_tokens"] if t["flow"] == fid]
        trigger_texts = [f["trigger"]] + tokens
        hit = None
        for path, rec in flow_pool:
            text = _record_text(rec)
            if fid in text or any(t and t in text for t in trigger_texts):
                hit = (path, rec)
                break
        if hit is None and not flow_recs:
            for path, rec in records:
                text = _record_text(rec)
                if fid in text:
                    hit = (path, rec)
                    break
        if hit is None:
            # token probe only when flows are not stored in a dedicated section
            present_tokens = [t for t in tokens if t in all_text] if not flow_recs else []
            if present_tokens and f["trigger_events"]:
                matched_flows.append(fid)
                flow_detail.append({"id": fid, "matched": "global_token_only",
                                    "tokens": present_tokens,
                                    "target_screens": f.get("trigger_screens", [])})
            else:
                missing_flows.append({"id": fid, "trigger": f["trigger"],
                                      "trigger_screens": f["trigger_screens"],
                                      "status": f["status"]})
                flow_detail.append({"id": fid, "matched": None,
                                    "expected_trigger": f["trigger"]})
            continue
        path, rec = hit
        rtext = _record_text(rec)
        targets = set()
        for sid in expectations["screens"]["ids"]:
            if re.search(r"\b" + re.escape(sid) + r"\b", str(f.get("result", ""))):
                targets.add(sid)
        targets |= set(f.get("trigger_screens", []))
        missing_targets = sorted(t for t in targets if t not in rtext)
        matched_flows.append(fid)
        flow_detail.append({"id": fid, "matched": path, "record": rec,
                            "target_screens": sorted(targets),
                            "target_screens_not_in_record": missing_targets})

    expected_flow_ids = {f["id"] for f in expectations["flows"]["items"]}
    extra_flows = []
    for path, rec in flow_recs:
        text = _record_text(rec)
        if not any(fid in text for fid in expected_flow_ids) and not any(
                t["token"] in text for t in expectations["flows"]["trigger_tokens"]):
            extra_flows.append({"path": path, "record": rec})

    # -- 2. screens ----------------------------------------------------------
    screen_ids = expectations["screens"]["ids"]
    screens_seen, screens_missing = [], []
    for sid in screen_ids:
        hit = False
        for _, r in records:
            if any(isinstance(v, str) and v == sid for v in r.values()):
                hit = True
                break
        if not hit:
            for _, r in screen_recs:
                if sid in _record_text(r):
                    hit = True
                    break
        if not hit:
            hit = sid in all_text and sid in ("title", "boot") and False
        if hit:
            screens_seen.append(sid)
        else:
            screens_missing.append(sid)

    # -- 3. navigation -------------------------------------------------------
    nav_missing = []
    nav_matched = []
    for u in nav["unified_bindings"]:
        pkg = u["package"]
        direction = u["direction"]
        target = u.get("target_widget") or u.get("target_expr") or ""
        alternate = u.get("target_expr") if u.get("target_widget") else u.get("target_widget")
        if u["source"] == "serialized_rule":
            groups = [[pkg, direction, u.get("owner") or "", target or u.get("rule") or ""]]
            if target:
                groups.append([pkg, direction, target])
        else:
            groups = [[pkg, direction, target],
                      [pkg, direction, u.get("owner") or "", target]]
            if alternate:
                groups[0].append(alternate)
        hit = _match_record(nav_pool, groups)
        if hit is None:
            if u["source"] == "runtime_override":
                groups2 = [[pkg, direction, u.get("owner") or ""]]
                hit = _match_record(nav_pool, groups2)
        if hit is None:
            nav_missing.append(u)
        else:
            nav_matched.append({"source": u["source"], "package": pkg, "direction": direction,
                                "owner": u["owner"], "target": target or u.get("rule"),
                                "matched": hit[0], "record": hit[1]})

    # explicit edges (18 = 13 serialized inside rule dirs + 5 runtime overrides)
    edges_missing = []
    for e in nav["explicit_edges"]:
        target = e.get("target_widget") or e.get("target_expr") or ""
        if e["kind"] == "serialized":
            groups = [[e["package"], e["direction"], e["owner"] or "", target]]
        else:
            groups = [[e["package"], e["direction"], target],
                      [e["package"], e["direction"], e["owner"] or ""]]
        hit = _match_record(nav_pool, groups)
        if hit is None:
            edges_missing.append(e)

    overrides_missing = []
    for o in nav["runtime_overrides"]:
        target = o.get("target_expr") or o.get("target_widget") or ""
        groups = [[o["package"], o["direction"], target],
                  [o["package"], o["direction"], o.get("owner_expr") or ""]]
        hit = _match_record(nav_pool, groups)
        if hit is None:
            overrides_missing.append(o)

    # -- 4. timers -----------------------------------------------------------
    timer_sites_missing, timer_sites_matched = [], []
    for t in timers["sites"]:
        groups = []
        if t["delegate_function"]:
            groups.append([t["package"], t["delegate_function"]])
        if t["delegate_var"]:
            groups.append([t["package"], t["delegate_var"]])
        if t["time"] is not None:
            groups.append([t["package"], str(t["time"])])
        if not groups:
            groups.append([t["package"], t["function"] or ""])
        hit = _match_record(timer_pool, groups)
        if hit is None:
            timer_sites_missing.append(t)
        else:
            timer_sites_matched.append({"package": t["package"], "delegate_function": t["delegate_function"],
                                        "time": t["time"], "matched": hit[0], "record": hit[1]})
    def _op_key(op: dict) -> tuple[str, str, str]:
        call_kind = "ClearAndInvalidate" if "ClearAndInvalidate" in (op["call"] or "") else (
            "IsValid" if "IsValid" in (op["call"] or "") else (op["call"] or ""))
        return (op["package"], op["handle_var"] or "", call_kind)

    op_counts = Counter(_op_key(op) for op in timers["handle_ops"])
    op_key_hits: dict[tuple[str, str, str], tuple[str, dict] | None] = {}
    for key in sorted(op_counts):
        groups = [[key[0], key[1], key[2]]]
        op_key_hits[key] = _match_record(timer_pool, groups)
    timer_ops_missing, timer_ops_matched = [], []
    for op in timers["handle_ops"]:
        key = _op_key(op)
        hit = op_key_hits[key]
        if hit is None:
            timer_ops_missing.append(op)
    for key in sorted(op_counts):
        hit = op_key_hits[key]
        if hit is not None:
            timer_ops_matched.append({"package": key[0], "handle_var": key[1],
                                      "call_kind": key[2], "occurrences_expected": op_counts[key],
                                      "matched": hit[0], "record": hit[1]})
    timer_ops_keys_expected = len(op_counts)
    timer_ops_keys_missing = sorted(f"{k[0]}:{k[1]}:{k[2]}" for k, v in op_key_hits.items() if v is None)

    # -- 5. animations -------------------------------------------------------
    anim_missing, anim_matched = [], []
    for a in anims["named_animations"]:
        label = a["display_label"] or (a["name"] or "").removesuffix("_INST")
        groups = [[a["package"], label], [a["package"], a["name"] or ""]]
        hit = _match_record(anim_pool, groups)
        if hit is None:
            anim_missing.append({"package": a["package"], "name": a["name"],
                                 "display_label": label})
        else:
            anim_matched.append({"package": a["package"], "label": label,
                                 "matched": hit[0], "record": hit[1]})

    # -- 6. state machine refs ----------------------------------------------
    sm_refs_missing = []
    for f in expectations["flows"]["items"]:
        for ref in f["state_machine_refs"]:
            if ref not in all_text:
                sm_refs_missing.append({"flow": f["id"], "ref": ref})

    # -- 7. summary / count reconciliation ----------------------------------
    summary_numbers = {}
    if isinstance(bindings, dict):
        for key in ("summary", "counts", "meta", "stats"):
            v = bindings.get(key)
            if isinstance(v, dict):
                for k, val in v.items():
                    if isinstance(val, (int, float, bool)) or isinstance(val, str):
                        summary_numbers[f"{key}.{k}"] = val
                if key == "meta" and isinstance(v.get("summary"), dict):
                    for k, val in v["summary"].items():
                        if isinstance(val, (int, float, bool)) or isinstance(val, str):
                            summary_numbers[f"meta.summary.{k}"] = val

    findings = {
        "flows": {
            "expected": len(expected_flow_ids),
            "matched": len(matched_flows),
            "missing": missing_flows,
            "extra": extra_flows,
            "detail": flow_detail,
            "records_in_flow_sections": len(flow_recs),
        },
        "screens": {
            "expected": len(screen_ids),
            "seen": len(screens_seen),
            "seen_ids": screens_seen,
            "missing": screens_missing,
            "records_in_screen_sections": len(screen_recs),
        },
        "navigation": {
            "expected_unique_bindings": len(nav["unified_bindings"]),
            "matched": len(nav_matched),
            "missing": nav_missing,
            "explicit_edges_expected": len(nav["explicit_edges"]),
            "explicit_edges_missing": edges_missing,
            "runtime_overrides_expected": len(nav["runtime_overrides"]),
            "runtime_overrides_missing": overrides_missing,
            "records_in_nav_sections": len(nav_recs),
        },
        "timers": {
            "expected_sites": len(timers["sites"]),
            "matched_sites": len(timer_sites_matched),
            "missing_sites": timer_sites_missing,
            "expected_handle_ops": len(timers["handle_ops"]),
            "expected_handle_op_keys": timer_ops_keys_expected,
            "matched_handle_op_keys": len(timer_ops_matched),
            "missing_handle_op_keys": timer_ops_keys_missing,
            "missing_handle_ops": timer_ops_missing,
            "handle_ops_note": "p53 records 14 handle ops over 8 distinct (package, handle_var, call-kind) keys; "
                               "coverage is audited at key granularity with expected occurrence counts",
            "records_in_timer_sections": len(timer_recs),
        },
        "animations": {
            "expected_named": len(anims["named_animations"]),
            "matched": len(anim_matched),
            "missing": anim_missing,
            "records_in_anim_sections": len(anim_recs),
        },
        "state_machine_refs_missing": sm_refs_missing,
    }
    gap_counts = {
        "flows_missing": len(missing_flows),
        "flows_extra": len(extra_flows),
        "screens_missing": len(screens_missing),
        "navigation_missing": len(nav_missing),
        "explicit_edges_missing": len(edges_missing),
        "runtime_overrides_missing": len(overrides_missing),
        "timer_sites_missing": len(timer_sites_missing),
        "timer_handle_ops_missing": len(timer_ops_missing),
        "timer_handle_op_keys_missing": len(timer_ops_keys_missing),
        "animations_missing": len(anim_missing),
        "state_machine_refs_missing": len(sm_refs_missing),
    }
    # informational screen-control coverage: p10 controls appear in r13 ui_bindings, not necessarily here
    report = {
        "schema": SCHEMA_AUDIT,
        "generator": GENERATOR,
        "bindings_input": {
            "path": "analysis/ui/runtime/p18_flow_bindings.json",
            "bytes": len(raw_bytes),
            "sha256": _sha256(raw_bytes),
        },
        "bindings_schema_snapshot": {
            "top_level_keys": top_keys,
            "sections": sections,
            "schema_field": bindings.get("schema") if isinstance(bindings, dict) else None,
            "record_count": len(records),
            "record_key_frequency": dict(sorted(record_keys.items())),
            "summary_numbers": dict(sorted(summary_numbers.items())),
        },
        "summary_reconciliation": {
            "owner_claims": expectations.get("owner_claims", OWNER_COUNTS),
            "independent_counts": {
                "flows": len(expected_flow_ids),
                "screens": len(screen_ids),
                "navigation_unique_bindings": len(nav["unified_bindings"]),
                "navigation_rule_directions": 22,
                "navigation_runtime_overrides": len(nav["runtime_overrides"]),
                "navigation_explicit_edges": len(nav["explicit_edges"]),
                "timer_sites": len(timers["sites"]),
                "timer_handle_ops": len(timers["handle_ops"]),
                "timer_handle_op_keys": len({(op["package"], op["handle_var"] or "",
                                              "ClearAndInvalidate" if "ClearAndInvalidate" in (op["call"] or "")
                                              else "IsValid" if "IsValid" in (op["call"] or "") else op["call"] or "")
                                             for op in timers["handle_ops"]}),
                "timer_sites_plus_ops": len(timers["sites"]) + len(timers["handle_ops"]),
                "named_animations": len(anims["named_animations"]),
                "animation_packages": anims["counts"]["packages_with_animations"],
                "bytecode_animation_calls": anims["counts"]["bytecode_animation_calls"],
            },
            "status": "pending_schema_review" if not bindings.get("schema") or True else "checked",
            "note": "compare owner summary numbers in bindings_schema_snapshot.summary_numbers against "
                    "independent_counts; '12 enter anims' and '33 nav' and '16 timers' need the owner "
                    "generator's definitions to reconcile.",
        },
        "gaps": findings,
        "gap_counts": gap_counts,
        "status": "pass" if sum(gap_counts.values()) == 0 else "gaps",
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=REPO_DEFAULT)
    sub = parser.add_subparsers(dest="command", required=True)

    p_expect = sub.add_parser("expect", help="derive independent p10 expectations")
    p_expect.add_argument("--out", type=Path,
                          default=Path("analysis/ui/runtime/p18_agent49_p10_expectations.json"))
    p_expect.add_argument("--strict", action="store_true")

    p_r13 = sub.add_parser("r13-gaps", help="audit r13 ui_bindings against the expectations")
    p_r13.add_argument("--expectations", type=Path,
                       default=Path("analysis/ui/runtime/p18_agent49_p10_expectations.json"))
    p_r13.add_argument("--out", type=Path,
                       default=Path("analysis/ui/runtime/p18_agent49_r13_gap_audit.json"))
    p_r13.add_argument("--strict", action="store_true")

    p_audit = sub.add_parser("audit", help="audit owner p18_flow_bindings.json")
    p_audit.add_argument("--bindings", type=Path,
                         default=Path("analysis/ui/runtime/p18_flow_bindings.json"))
    p_audit.add_argument("--expectations", type=Path,
                         default=Path("analysis/ui/runtime/p18_agent49_p10_expectations.json"))
    p_audit.add_argument("--out", type=Path,
                         default=Path("analysis/ui/runtime/p18_agent49_flow_audit.json"))
    p_audit.add_argument("--strict", action="store_true")

    args = parser.parse_args()
    repo = args.repo.resolve()

    if args.command == "expect":
        expectations = extract_expectations(repo)
        out = args.out if args.out.is_absolute() else repo / args.out
        _dump_json(out, expectations)
        failed = [k for k, ok in expectations["self_check"].items() if not ok]
        print(f"wrote {out.relative_to(repo) if out.is_relative_to(repo) else out} "
              f"({out.stat().st_size} bytes) sha256={_sha256(out.read_bytes())}")
        print("self_check:", " ".join(f"{k}={'OK' if v else 'FAIL'}" for k, v in sorted(expectations["self_check"].items())))
        if failed and args.strict:
            return 1
        return 0

    if args.command == "r13-gaps":
        exp_path = args.expectations if args.expectations.is_absolute() else repo / args.expectations
        expectations = _load_json(exp_path) if exp_path.is_file() else extract_expectations(repo)
        report = r13_gap_audit(repo, expectations)
        out = args.out if args.out.is_absolute() else repo / args.out
        _dump_json(out, report)
        print(f"wrote {out} ({out.stat().st_size} bytes) sha256={_sha256(out.read_bytes())}")
        print("r13 gaps:", json.dumps(report["verdict"], sort_keys=True))
        if args.strict and (report["verdict"]["r13_missing_nav_bindings"] or
                            report["verdict"]["r13_missing_timer_sites"] or
                            report["verdict"]["r13_missing_named_animations"] or
                            report["verdict"]["r13_missing_flows"]):
            return 1
        return 0

    if args.command == "audit":
        bindings_path = args.bindings if args.bindings.is_absolute() else repo / args.bindings
        if not bindings_path.is_file():
            raise SystemExit(f"bindings file not found: {bindings_path}")
        exp_path = args.expectations if args.expectations.is_absolute() else repo / args.expectations
        expectations = _load_json(exp_path) if exp_path.is_file() else extract_expectations(repo)
        report = audit_bindings(repo, bindings_path, expectations)
        out = args.out if args.out.is_absolute() else repo / args.out
        _dump_json(out, report)
        print(f"wrote {out} ({out.stat().st_size} bytes) sha256={_sha256(out.read_bytes())}")
        print("gap_counts:", json.dumps(report["gap_counts"], sort_keys=True))
        print("status:", report["status"])
        if args.strict and report["status"] != "pass":
            return 1
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
