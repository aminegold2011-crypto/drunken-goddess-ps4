#!/usr/bin/env python3
"""P08-C (endings / credits / gallery) independent parity comparator.

Compares the pinned candidate worktree (origin/agent-2/p95 @ 2c594d42) against
the decoded original game data committed under analysis/ and records exact
field-level differences, bundle/thumbnail evidence and static runtime wiring
facts. Read-only: does not modify the candidate tree.

Usage:
  python p08c_compare.py --repo <candidate-worktree> --out p08c_compare.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
from collections import Counter


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_info(path: pathlib.Path) -> dict:
    return {"bytes": path.stat().st_size, "sha256": sha256(path)}


def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def diff(a, b, path=""):
    """Recursively list differences between a (expected) and b (actual)."""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append({"path": f"{path}.{k}", "expected": "<absent>", "actual": b[k]})
            elif k not in b:
                out.append({"path": f"{path}.{k}", "expected": a[k], "actual": "<absent>"})
            else:
                out.extend(diff(a[k], b[k], f"{path}.{k}"))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append({"path": f"{path}.length", "expected": len(a), "actual": len(b)})
        for i, (x, y) in enumerate(zip(a, b)):
            out.extend(diff(x, y, f"{path}[{i}]"))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if abs(float(a) - float(b)) > 1e-12:
            out.append({"path": path, "expected": a, "actual": b})
    else:
        if a != b:
            out.append({"path": path, "expected": a, "actual": b})
    return out


# ---------------------------------------------------------------------------
# C++ generated data parsers
# ---------------------------------------------------------------------------
def split_cpp_top(s: str):
    parts, cur, inq, esc = [], [], False, False
    for ch in s:
        if inq:
            cur.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                inq = False
        else:
            if ch == '"':
                inq = True
                cur.append(ch)
            elif ch == ",":
                parts.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def parse_cpp_scalar(tok: str):
    if tok == "nullptr":
        return None
    if tok == "true":
        return True
    if tok == "false":
        return False
    if tok.startswith('"') and tok.endswith('"'):
        return json.loads(tok)
    if "::" in tok:
        return tok.split("::")[-1]
    if re.fullmatch(r"-?\d+", tok):
        return int(tok)
    return float(tok)


NATIVE_FIELDS = [
    "kind", "script_id", "script_rel_path", "asset_path", "export_index",
    "exec_order", "command_name", "class_name", "has_win", "win",
    "has_event_scene", "event_scene", "ending_id", "image_path",
    "heading_table", "heading_key", "voice_key", "name_key", "fade_seconds",
    "keep_back_seconds", "layout", "has_zoom", "zoom", "focus_x", "focus_y",
]


def parse_native_inc(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("{NativeScriptKind::"):
            continue
        inner = s[1:]
        inner = inner.rstrip(",")
        if inner.endswith("}"):
            inner = inner[:-1]
        toks = split_cpp_top(inner)
        if len(toks) != len(NATIVE_FIELDS):
            raise SystemExit(f"native row has {len(toks)} fields, expected {len(NATIVE_FIELDS)}: {s[:120]}")
        vals = [parse_cpp_scalar(t) for t in toks]
        rows.append(dict(zip(NATIVE_FIELDS, vals)))
    header = {}
    m = re.search(r"kNativeEffectScripts\{\{", text)
    m2 = re.search(r"Q8 native effect commands: (\d+) commands across (\d+) scripts \((\d+) in execution order, (\d+) nested/outside chain\)", text)
    m3 = re.search(r"Source: (\S+) sha256=([0-9a-f]{64})", text)
    if m2:
        header["commands"] = int(m2.group(1))
        header["scripts"] = int(m2.group(2))
        header["in_execution_order"] = int(m2.group(3))
        header["outside_chain"] = int(m2.group(4))
    if m3:
        header["source"] = m3.group(1)
        header["source_sha256"] = m3.group(2)
    script_rows = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('{"CS_') and s.endswith("},"):
            toks = split_cpp_top(s.strip("{},").strip())
            if len(toks) == 5:
                script_rows.append({
                    "script_id": parse_cpp_scalar(toks[0]),
                    "script_rel_path": parse_cpp_scalar(toks[1]),
                    "asset_path": parse_cpp_scalar(toks[2]),
                    "first_command": parse_cpp_scalar(toks[3]),
                    "command_count": parse_cpp_scalar(toks[4]),
                })
    return header, rows, script_rows


def parse_scoring_endings(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    blocks = re.findall(r"EndingDef e;\n(.*?)catalog\.endings\.push_back\(e\);", text, re.S)
    out = []
    for b in blocks:
        e = {}
        for m in re.finditer(r"e\.(\w+) = (.*?);", b):
            e[m.group(1)] = parse_cpp_scalar(m.group(2))
        out.append(e)
    return out


def prop_value(export: dict, name: str, default=None):
    for p in export.get("properties") or []:
        if p.get("name") == name:
            return p.get("value")
    return default


def instanced_path(value):
    if isinstance(value, dict):
        st = value.get("instanced_struct")
        if isinstance(st, dict):
            return (st.get("properties") or {}).get("Path")
    return None


def text_prop(value):
    if isinstance(value, dict):
        return {
            "table": value.get("table_id"),
            "key": value.get("key"),
        }
    return {"table": None, "key": None}


def decoded_index(decoded: dict):
    """Map class_name -> list of command records."""
    idx = {}
    for asset in decoded["assets"]:
        order = asset.get("execution_order_export_indices") or []
        for ex in asset["exports"]:
            cls = ex.get("class_name")
            if not cls:
                continue
            idx.setdefault(cls, []).append({
                "asset": asset,
                "export": ex,
                "exec_order": order.index(ex["export_index"]) if ex["export_index"] in order else -1,
            })
    return idx


def compare_native_effects(repo: pathlib.Path, decoded: dict, out: dict):
    inc_path = repo / "src/gameplay/native_script_effects_data.inc"
    header, rows, script_rows = parse_native_inc(inc_path)
    idx = decoded_index(decoded)
    mismatches = []
    counts_inc = dict(sorted(Counter(r["kind"] for r in rows).items()))

    def expected_show(end):
        ex = end["export"]
        img = instanced_path(prop_value(ex, "Image"))
        heading = text_prop(prop_value(ex, "Heading"))
        voice = text_prop(prop_value(ex, "Voice"))
        name = text_prop(prop_value(ex, "Name"))
        layout = prop_value(ex, "Layout")
        has_zoom = any(prop_value(ex, p) is not None for p in ("Zoom", "FocusX", "FocusY"))
        return {
            "kind": "ShowEnding",
            "script_id": end["asset"]["asset_path"].split("/")[-1],
            "script_rel_path": end["asset"]["event_script_relative_path"],
            "asset_path": end["asset"]["asset_path"],
            "export_index": ex["export_index"],
            "exec_order": end["exec_order"],
            "command_name": ex["name"],
            "class_name": ex["class_name"],
            "has_win": False, "win": False,
            "has_event_scene": False, "event_scene": False,
            "ending_id": 0,
            "image_path": img,
            "heading_table": heading["table"],
            "heading_key": heading["key"],
            "voice_key": voice["key"],
            "name_key": name["key"],
            "fade_seconds": prop_value(ex, "FadeSeconds", 0.0),
            "keep_back_seconds": 0.0,
            "layout": layout,
            "has_zoom": has_zoom,
            "zoom": prop_value(ex, "Zoom", 0.0) if has_zoom else 0.0,
            "focus_x": prop_value(ex, "FocusX", 0.0) if has_zoom else 0.0,
            "focus_y": prop_value(ex, "FocusY", 0.0) if has_zoom else 0.0,
        }

    def expected_hide(end):
        ex = end["export"]
        return {
            "kind": "HideEnding",
            "script_id": end["asset"]["asset_path"].split("/")[-1],
            "script_rel_path": end["asset"]["event_script_relative_path"],
            "asset_path": end["asset"]["asset_path"],
            "export_index": ex["export_index"],
            "exec_order": end["exec_order"],
            "command_name": ex["name"],
            "class_name": ex["class_name"],
            "has_win": False, "win": False,
            "has_event_scene": False, "event_scene": False,
            "ending_id": 0,
            "image_path": None, "heading_table": None, "heading_key": None,
            "voice_key": None, "name_key": None,
            "fade_seconds": prop_value(ex, "FadeSeconds", 0.0),
            "keep_back_seconds": prop_value(ex, "KeepBackSeconds", 0.0),
            "layout": None, "has_zoom": False, "zoom": 0.0,
            "focus_x": 0.0, "focus_y": 0.0,
        }

    def expected_achieve(end):
        ex = end["export"]
        return {
            "kind": "AchieveEnding",
            "script_id": end["asset"]["asset_path"].split("/")[-1],
            "script_rel_path": end["asset"]["event_script_relative_path"],
            "asset_path": end["asset"]["asset_path"],
            "export_index": ex["export_index"],
            "exec_order": end["exec_order"],
            "command_name": ex["name"],
            "class_name": ex["class_name"],
            "has_win": False, "win": False,
            "has_event_scene": False, "event_scene": False,
            "ending_id": prop_value(ex, "EndingID", 0),
            "image_path": None, "heading_table": None, "heading_key": None,
            "voice_key": None, "name_key": None,
            "fade_seconds": 0.0, "keep_back_seconds": 0.0,
            "layout": None, "has_zoom": False, "zoom": 0.0,
            "focus_x": 0.0, "focus_y": 0.0,
        }

    classes = {
        "ShowEnding": ("BCS_ChobiCommand_ShowEnding", expected_show),
        "HideEnding": ("BCS_ChobiCommand_HideEnding", expected_hide),
        "AchieveEnding": ("BCS_ChobiCommand_AchieveEnding", expected_achieve),
    }
    per_kind = {}
    for kind, (cls, builder) in classes.items():
        expected = [builder(e) for e in idx.get(cls, [])]
        expected.sort(key=lambda r: (r["asset_path"], r["export_index"]))
        actual = sorted([r for r in rows if r["kind"] == kind],
                        key=lambda r: (r["asset_path"], r["export_index"]))
        diffs = []
        for i in range(max(len(expected), len(actual))):
            if i >= len(expected) or i >= len(actual):
                diffs.append({"index": i, "expected": expected[i] if i < len(expected) else None,
                              "actual": actual[i] if i < len(actual) else None})
                continue
            d = diff(expected[i], actual[i])
            for item in d:
                item["rank"] = i
                item["asset_path"] = expected[i]["asset_path"]
                item["export_index"] = expected[i]["export_index"]
            diffs.extend(d)
        mismatches.extend(diffs)
        per_kind[kind] = {"decoded": len(expected), "inc_rows": len(actual), "field_diffs": len(diffs)}

    # P08-C command classes absent from the native-effect table.
    p08c_absent = {
        "BCS_ChobiCommand_PlayStaffRoll": "PlayStaffRoll",
        "BCS_ChobiCommand_ShowDeathCall": "ShowDeathCall",
        "BCS_ChobiCommand_HideDeathCall": "HideDeathCall",
        "BCS_ChobiCommand_ShowTipsList": "ShowTipsList",
        "BCS_ChobiCommand_MarkTipAcquired": "MarkTipAcquired",
        "BCS_ChobiCommand_MarkPaintingSeen": "MarkPaintingSeen",
        "BCS_ChobiCommand_RecordOneNight": "RecordOneNight",
    }
    absent = []
    for cls, kind in p08c_absent.items():
        exports = idx.get(cls, [])
        absent.append({
            "class": cls, "kind": kind,
            "decoded_exports": len(exports),
            "inc_rows": counts_inc.get(kind, 0),
            "exports": [
                {
                    "asset_path": e["asset"]["asset_path"],
                    "export_index": e["export"]["export_index"],
                    "name": e["export"]["name"],
                    "exec_order": e["exec_order"],
                    "properties": e["export"].get("properties"),
                } for e in exports
            ],
        })

    # Generator whitelist lines for provenance.
    gen_path = repo / "tools/gameplay/gen_native_script_effects.py"
    gen_lines = gen_path.read_text(encoding="utf-8").splitlines()
    whitelist_block = []
    if "CLASS_TO_KIND = {" in "\n".join(gen_lines):
        start = next(i for i, l in enumerate(gen_lines) if "CLASS_TO_KIND = {" in l)
        for l in gen_lines[start:start + 20]:
            whitelist_block.append(l)
            if l.strip() == "}":
                break

    out["native_script_effects"] = {
        "inc": {"path": "src/gameplay/native_script_effects_data.inc", **file_info(inc_path),
                "header": header, "scripts": len(script_rows), "rows": len(rows),
                "counts_by_kind": counts_inc},
        "decoded": {"path": "analysis/gameplay/event_scripts_decoded.json",
                    **file_info(repo / "analysis/gameplay/event_scripts_decoded.json"),
                    "header_source_sha256": header.get("source_sha256")},
        "per_kind": per_kind,
        "field_diffs": mismatches,
        "absent_from_native_table": absent,
        "generator_whitelist": whitelist_block,
        "verdict": "PASS" if not mismatches else "MISMATCH",
    }


def compare_scoring(repo: pathlib.Path, out: dict):
    scoring_path = repo / "analysis/gameplay/scoring.json"
    scoring = load_json(scoring_path)
    inc_path = repo / "src/gameplay/scoring_data.inc"
    actual = parse_scoring_endings(inc_path)
    expected = []
    for ent in scoring["endings"]["entries"]:
        se = ent["ShowEnding"]
        gc = ent.get("growth_command")
        follow = "None"
        retry = ""
        if gc:
            follow = gc.get("command")
            retry = (gc.get("props") or {}).get("RetryText", "")
        has_zoom = "Zoom" in se
        layout = "Full" if se.get("Layout") == "EBCS_EndingLayout::Full" else "Normal"
        expected.append({
            "ending_id": ent["EndingID"],
            "script": ent["script"],
            "name_key": ent["story_name_key"],
            "name_en": ent["story_name_en"],
            "heading_key": ent["heading_key"],
            "heading_en": ent["heading_en"],
            "fade_seconds": se["FadeSeconds"],
            "layout": layout,
            "has_zoom": has_zoom,
            "zoom": se.get("Zoom", 0.0),
            "focus_x": se.get("FocusX", 0.0),
            "focus_y": se.get("FocusY", 0.0),
            "follow_up": follow,
            "retry_text_key": retry,
            "is_challenge_ending": ent["script"] == "CS_EVENT_CHALLENGE_100_00",
        })
    diffs = []
    if len(expected) != len(actual):
        diffs.append({"path": "count", "expected": len(expected), "actual": len(actual)})
    for i in range(max(len(expected), len(actual))):
        if i >= len(expected) or i >= len(actual):
            diffs.append({"path": f"[{i}]", "expected": expected[i] if i < len(expected) else None,
                          "actual": actual[i] if i < len(actual) else None})
            continue
        d = diff(expected[i], actual[i], f"[{i}]")
        diffs.extend(d)
    # Cross-check ShowEnding command fields vs scoring.json (script wiring).
    idx = decoded_index(load_json(repo / "analysis/gameplay/event_scripts_decoded.json"))
    show_by_asset = {}
    for item in idx.get("BCS_ChobiCommand_ShowEnding", []):
        asset_name = item["asset"]["asset_path"].split("/")[-1]
        show_by_asset.setdefault(asset_name, []).append(item["export"])
    show_diffs = []
    for ent in scoring["endings"]["entries"]:
        se = ent["ShowEnding"]
        exports = show_by_asset.get(ent["script"], [])
        if not exports:
            show_diffs.append({"ending_id": ent["EndingID"], "error": "no ShowEnding export in script"})
            continue
        ex = exports[0]
        ex_img = instanced_path(prop_value(ex, "Image"))
        checks = {
            "Image": ex_img == se["Image"],
            "Heading": (text_prop(prop_value(ex, "Heading"))["key"] == se["Heading"]),
            "Voice": (text_prop(prop_value(ex, "Voice"))["key"] == se["Voice"]),
            "Name": (text_prop(prop_value(ex, "Name"))["key"] == se["Name"]),
            "FadeSeconds": prop_value(ex, "FadeSeconds", 0.0) == se["FadeSeconds"],
        }
        for f in ("Layout", "Zoom", "FocusX", "FocusY"):
            checks[f] = prop_value(ex, f) == se.get(f)
        bad = [k for k, v in checks.items() if not v]
        if bad:
            show_diffs.append({"ending_id": ent["EndingID"], "fields": bad})
    out["scoring_endings"] = {
        "scoring_json": {"path": "analysis/gameplay/scoring.json", **file_info(scoring_path)},
        "scoring_data_inc": {"path": "src/gameplay/scoring_data.inc", **file_info(inc_path)},
        "catalog_entries": len(actual),
        "source_entries": len(expected),
        "field_diffs": diffs,
        "show_ending_vs_scoring": show_diffs,
        "ending_images": [e["ShowEnding"]["Image"] for e in scoring["endings"]["entries"]],
        "verdict": "PASS" if not diffs and not show_diffs else "MISMATCH",
    }


def lower_langs(d: dict) -> dict:
    return {str(k).lower(): v for k, v in (d or {}).items()}


def compare_text_and_loc(repo: pathlib.Path, out: dict):
    orig_dir = repo / "analysis/gameplay/extracted/text"
    text = load_json(repo / "data/gameplay/text.json")
    tables = {t["name"]: t for t in text["data"]["tables"]}
    loc = load_json(repo / "data/localization/localization.json")
    loc_entries = loc["entries"]
    res = {}
    for name in ("DA_LocalizeTextData_EndingCall", "DA_LocalizeTextData_Item", "DA_LocalizeTextData_UI"):
        orig = load_json(orig_dir / f"{name}.json")
        cand = tables.get(name)
        info = {"orig_entries": len(orig["entries"]), "cand_entries": len(cand["entries"]) if cand else 0,
                "key_diffs": 0, "value_diffs": 0}
        if cand:
            oe = {e["key"]: lower_langs(e["texts"]) for e in orig["entries"]}
            ce = {e["key"]: lower_langs(e["texts"]) for e in cand["entries"]}
            info["key_diffs"] = len(set(oe) ^ set(ce))
            vd = []
            for k in sorted(set(oe) & set(ce)):
                d = diff(oe[k], ce[k], k)
                vd.extend(d)
            info["value_diffs"] = len(vd)
            if vd:
                info["value_diff_sample"] = vd[:10]
            # Strict casing check: raw language tag sets and values, no lowercasing.
            roe = {e["key"]: e["texts"] for e in orig["entries"]}
            rce = {e["key"]: e["texts"] for e in cand["entries"]}
            strict_tag = []
            strict_val = 0
            for k in sorted(set(roe) & set(rce)):
                if set(roe[k]) != set(rce[k]):
                    strict_tag.append(k)
                for lang in set(roe[k]) & set(rce[k]):
                    if roe[k][lang] != rce[k][lang]:
                        strict_val += 1
            info["strict_tagset_diff_keys"] = len(strict_tag)
            info["strict_value_diffs"] = strict_val
            info["orig_language_tags"] = list(orig["entries"][0]["texts"].keys()) if orig["entries"] else []
            info["cand_language_tags"] = list(cand["entries"][0]["texts"].keys()) if cand["entries"] else []
        res[name] = info

    # Localization END_* entries vs original EndingCall table; tips-relevant
    # Item/UI entries against candidate loc (PREFIX.KEY schema).
    def loc_lookup(orig_table_name: str, orig_key: str):
        suffix = "." + orig_key
        hits = [k for k in loc_entries if k.endswith(suffix)]
        return hits

    loc_checks = {}
    for table_name, orig_table in (
        ("DA_LocalizeTextData_EndingCall", load_json(orig_dir / "DA_LocalizeTextData_EndingCall.json")),
        ("DA_LocalizeTextData_Item_SYS_MEMO", None),
        ("DA_LocalizeTextData_UI_SYS_DIALOGUE_FEMMEART", None),
    ):
        if orig_table is None:
            base = load_json(orig_dir / ("DA_LocalizeTextData_Item.json" if "Item" in table_name else "DA_LocalizeTextData_UI.json"))
            if "Item" in table_name:
                entries = [e for e in base["entries"] if e["key"].startswith("SYS_MEMO_")]
            else:
                entries = [e for e in base["entries"] if "FEMMEART" in e["key"]]
        else:
            entries = orig_table["entries"]
        missing, multi, value_diffs = [], [], []
        for e in entries:
            hits = loc_lookup(table_name, e["key"])
            if not hits:
                missing.append(e["key"])
                continue
            if len(hits) > 1:
                multi.append({"key": e["key"], "hits": hits})
            lv = lower_langs(loc_entries[hits[0]])
            ov = lower_langs(e["texts"])
            d = diff(ov, lv, e["key"])
            value_diffs.extend(d)
        loc_checks[table_name] = {
            "keys": len(entries), "found": len(entries) - len(missing),
            "missing": missing[:20], "missing_count": len(missing),
            "multi_hits": multi[:10], "multi_count": len(multi),
            "value_diffs": len(value_diffs), "value_diff_sample": value_diffs[:6],
            "candidate_key_example": (loc_lookup(table_name, entries[0]["key"]) or [None])[0] if entries else None,
        }

    # Candidate System table localization coverage (owner's casing finding).
    sys_table = load_json(orig_dir / "DA_LocalizeTextData_System.json")
    sys_hits = 0
    sys_missing = []
    for e in sys_table["entries"]:
        if loc_lookup("DA_LocalizeTextData_System", e["key"]):
            sys_hits += 1
        else:
            sys_missing.append(e["key"])
    sys_cand = tables.get("DA_LocalizeTextData_System") or {"entries": []}
    sys_oe = {e["key"]: e["texts"] for e in sys_table["entries"]}
    sys_ce = {e["key"]: e["texts"] for e in sys_cand["entries"]}
    sys_tag_diff = []
    sys_strict_val = 0
    for k in sorted(set(sys_oe) & set(sys_ce)):
        if set(sys_oe[k]) != set(sys_ce[k]):
            sys_tag_diff.append({
                "key": k,
                "orig_only": sorted(set(sys_oe[k]) - set(sys_ce[k])),
                "cand_only": sorted(set(sys_ce[k]) - set(sys_oe[k])),
            })
        for lang in set(sys_oe[k]) & set(sys_ce[k]):
            if sys_oe[k][lang] != sys_ce[k][lang]:
                sys_strict_val += 1

    out["text_localization"] = {
        "text_json": {"path": "data/gameplay/text.json", **file_info(repo / "data/gameplay/text.json")},
        "localization_json": {"path": "data/localization/localization.json",
                              **file_info(repo / "data/localization/localization.json")},
        "end_call_original": {"path": "analysis/gameplay/extracted/text/DA_LocalizeTextData_EndingCall.json",
                              **file_info(orig_dir / "DA_LocalizeTextData_EndingCall.json")},
        "candidate_loc_schema": loc.get("format"), "candidate_loc_languages": loc.get("languages"),
        "tables": res,
        "loc_value_checks": loc_checks,
        "system_table_loc": {"entries": len(sys_table["entries"]), "found_by_key_suffix": sys_hits,
                             "missing_count": len(sys_missing), "missing_sample": sys_missing[:8]},
        "system_table_text_strict": {
            "cand_entries": len(sys_cand["entries"]),
            "strict_tagset_diff_keys": len(sys_tag_diff),
            "tagset_diff_sample": sys_tag_diff[:3],
            "strict_value_diffs_on_common_tags": sys_strict_val,
            "note": "P08-B casing defect (outside P08-C tables): System table stores lowercase zh-hans/zh-hant/pt-br tags",
        },
        "endcall_verdict": "PASS" if (res["DA_LocalizeTextData_EndingCall"]["key_diffs"] == 0
                                      and res["DA_LocalizeTextData_EndingCall"]["value_diffs"] == 0
                                      and loc_checks["DA_LocalizeTextData_EndingCall"]["missing_count"] == 0
                                      and loc_checks["DA_LocalizeTextData_EndingCall"]["value_diffs"] == 0)
                                     else "MISMATCH",
    }


def normalize_staff_roll_asset(a: dict) -> dict:
    p = a["properties"]
    out = {
        "id": a["name"], "asset": a["asset"], "className": a["className"],
        "exportIndex": a["exportIndex"],
        "allowSkip": p.get("bAllowSkip"),
        "blankRowHeight": p.get("BlankRowHeight"),
        "lineSpacing": p.get("LineSpacing"),
        "scrollSpeed": p.get("ScrollSpeed"),
        "fontObject": (p.get("FontObject") or {}).get("asset"),
        "rowsTable": (p.get("RowsTable") or {}).get("asset"),
        "headingStyle": {"fontSize": p["HeadingStyle"]["FontSize"]} if "HeadingStyle" in p else None,
        "roleStyle": {"fontSize": p["RoleStyle"]["FontSize"]} if "RoleStyle" in p else None,
        "nameStyle": {"fontSize": p["NameStyle"]["FontSize"]} if "NameStyle" in p else None,
        "maxConsecutiveBlankRows": p.get("MaxConsecutiveBlankRows"),
        "targetDurationSeconds": p.get("TargetDurationSeconds"),
        "holdSeconds": p.get("EndHoldSeconds"),
        "skipButtonClass": p.get("SkipButtonClass"),
        "entries": [],
        "centerOverrides": [],
    }
    for e in p.get("Entries", []):
        t = e.get("Text")
        out["entries"].append({"type": e.get("Type"),
                               "text": None if t is None else {"literal": t.get("literal")}})
    for c in p.get("CenterOverrides", []):
        st = c.get("Style") or {}
        col = st.get("Color") or {}
        img = c.get("Image")
        out["centerOverrides"].append({
            "text": c.get("Text"),
            "useImage": c.get("bUseImage"),
            "image": (img or {}).get("asset") if isinstance(img, dict) else img,
            "imageSize": {"x": (c.get("ImageSize") or {}).get("X"), "y": (c.get("ImageSize") or {}).get("Y")},
            "style": {
                "fontSize": st.get("FontSize"),
                "color": {"r": col.get("R"), "g": col.get("G"), "b": col.get("B"),
                          "a": col.get("A"), "hex": col.get("Hex")},
                "typeface": st.get("Typeface"), "letterSpacing": st.get("LetterSpacing"),
            },
            "extraSpaceAbove": c.get("ExtraSpaceAbove"),
            "extraSpaceBelow": c.get("ExtraSpaceBelow"),
        })
    return out


def normalize_candidate_staff_roll_asset(a: dict) -> dict:
    out = {k: a.get(k) for k in (
        "id", "asset", "className", "exportIndex", "allowSkip", "blankRowHeight",
        "lineSpacing", "scrollSpeed", "fontObject", "rowsTable", "headingStyle",
        "roleStyle", "nameStyle", "maxConsecutiveBlankRows",
        "targetDurationSeconds", "holdSeconds", "skipButtonClass")}
    out["skipButtonClass"] = a.get("skipButtonClass")
    out["entries"] = a.get("entries")
    out["centerOverrides"] = a.get("centerOverrides")
    return out


def compare_staff_rolls(repo: pathlib.Path, out: dict):
    orig = load_json(repo / "analysis/gameplay/extracted/ui/staff_rolls.json")
    ui_meta = load_json(repo / "data/gameplay/ui_metadata.json")
    data = ui_meta["data"]
    orig_by_id = {a["name"]: a for a in orig["assets"]}
    cand_by_id = {a["id"]: a for a in data["staffRolls"]}
    diffs = []
    per_asset = {}
    for name in sorted(set(orig_by_id) | set(cand_by_id)):
        if name not in orig_by_id or name not in cand_by_id:
            diffs.append({"asset": name, "error": "missing on one side"})
            continue
        e = normalize_staff_roll_asset(orig_by_id[name])
        c = normalize_candidate_staff_roll_asset(cand_by_id[name])
        d = diff(e, c)
        for item in d:
            item["asset"] = name
        diffs.extend(d)
        per_asset[name] = {"entries": len(e["entries"]), "centerOverrides": len(e["centerOverrides"]),
                           "diffs": len(d)}
    # staff roll tables
    tables = {t["name"]: t for t in data["staffRollTables"]}
    table_res = {}
    table_diffs = []
    for name in ("DT_StaffRoll", "DT_StaffRoll_Ending"):
        ot = load_json(repo / f"analysis/gameplay/extracted/data/tables/{name}.json")
        ct = tables.get(name)
        if not ct:
            table_diffs.append({"table": name, "error": "missing in ui_metadata"})
            continue
        o_rows = ot["rows"]
        c_rows = {r["key"]: r for r in ct["rows"]}
        missing = sorted(set(o_rows) - set(c_rows))
        extra = sorted(set(c_rows) - set(o_rows))
        bad_rows = []
        for key in sorted(set(o_rows) & set(c_rows)):
            exp = {"left": o_rows[key]["Left"], "center": o_rows[key]["Center"], "right": o_rows[key]["Right"]}
            act = {"left": c_rows[key]["left"], "center": c_rows[key]["center"], "right": c_rows[key]["right"]}
            if exp != act:
                bad_rows.append({"row": key, "expected": exp, "actual": act})
        meta_diffs = []
        exp_meta = {"name": ot["name"], "asset": ot["asset"], "className": ot["className"],
                    "exportIndex": ot["exportIndex"], "rowStruct": ot["rowStruct"], "rowCount": ot["rowCount"]}
        act_meta = {k: ct.get(k) for k in exp_meta}
        meta_diffs = diff(exp_meta, act_meta)
        td = len(missing) + len(extra) + len(bad_rows) + len(meta_diffs)
        table_diffs.append({"table": name, "diffs": td})
        table_res[name] = {"orig_rows": len(o_rows), "cand_rows": len(ct["rows"]),
                           "missing_rows": len(missing), "extra_rows": len(extra),
                           "bad_rows": len(bad_rows), "bad_row_sample": bad_rows[:5],
                           "meta_diffs": meta_diffs, "diffs": td}
    out["staff_rolls"] = {
        "orig_staff_rolls": {"path": "analysis/gameplay/extracted/ui/staff_rolls.json",
                             **file_info(repo / "analysis/gameplay/extracted/ui/staff_rolls.json")},
        "ui_metadata": {"path": "data/gameplay/ui_metadata.json",
                        **file_info(repo / "data/gameplay/ui_metadata.json"),
                        "schema": ui_meta.get("schema"), "schemaVersion": ui_meta.get("schemaVersion"),
                        "generator": ui_meta.get("generator")},
        "per_asset": per_asset,
        "field_diffs": diffs,
        "tables": table_res,
        "table_field_diffs": table_diffs,
        "verdict": "PASS" if not diffs and all(t["diffs"] == 0 for t in table_diffs) else "MISMATCH",
    }


def compare_tips(repo: pathlib.Path, out: dict):
    orig = load_json(repo / "analysis/gameplay/extracted/data/tips.json")
    oa = orig["assets"][0]
    o_entries = oa["properties"]["Entries"]
    cand = load_json(repo / "data/gameplay/tips.json")
    c_entries = cand["data"]["entries"]
    norm_o = [{
        "id": e["ID"], "textKey": e["TextKey"], "textTable": e["TextTable"],
        "title": e["Title"], "body": e["Body"], "listText": e["ListText"],
        "overrideListText": e["bOverrideListText"],
    } for e in o_entries]
    norm_c = [{
        "id": e["id"], "textKey": e["textKey"], "textTable": e["textTable"],
        "title": e["title"], "body": e["body"], "listText": e["listText"],
        "overrideListText": e["overrideListText"],
    } for e in c_entries]
    omap = {e["id"]: e for e in norm_o}
    cmap = {e["id"]: e for e in norm_c}
    diffs = []
    for k in sorted(set(omap) | set(cmap)):
        if k not in omap or k not in cmap:
            diffs.append({"id": k, "error": "missing on one side"})
        else:
            diffs.extend([{**d, "id": k} for d in diff(omap[k], cmap[k])])
    order_changed = [e["id"] for e in norm_o] != [e["id"] for e in norm_c]
    # Derived resolution flags: check _TITLE/_TEXT convention in text.json.
    text = load_json(repo / "data/gameplay/text.json")["data"]["tables"]
    tmap = {t["name"]: {e["key"] for e in t["entries"]} for t in text}
    derived = []
    for e in c_entries:
        k = e["textKey"]
        table = e["textTable"]
        exact = (table in tmap and k in tmap[table])
        suffix = None
        for tname in ("DA_LocalizeTextData_Item", "DA_LocalizeTextData_UI"):
            if k + "_TITLE" in tmap[tname] and k + "_TEXT" in tmap[tname]:
                suffix = tname
                break
        derived.append({"id": e["id"], "textKey": k, "textTable": table,
                        "cand_textResolved": e.get("textResolved"),
                        "exact_key_in_table": exact, "title_text_pair_table": suffix})
    out["tips"] = {
        "orig": {"path": "analysis/gameplay/extracted/data/tips.json",
                 **file_info(repo / "analysis/gameplay/extracted/data/tips.json")},
        "cand": {"path": "data/gameplay/tips.json", **file_info(repo / "data/gameplay/tips.json"),
                 "counts": cand.get("counts"), "tableAsset": cand["data"].get("tableAsset"),
                 "tableId": cand["data"].get("tableId")},
        "orig_entries": len(o_entries), "cand_entries": len(c_entries),
        "field_diffs": diffs,
        "entry_order_sorted_differs_from_asset": order_changed,
        "orig_order_ids": [e["id"] for e in norm_o],
        "cand_order_ids": [e["id"] for e in norm_c],
        "derived_resolution": derived,
        "derived_flags_mismatch": [d for d in derived if d["cand_textResolved"] is not (d["exact_key_in_table"])],
        "verdict": "PASS" if not diffs else "MISMATCH",
    }


def compare_comic_movies(repo: pathlib.Path, out: dict):
    orig = load_json(repo / "analysis/gameplay/extracted/ui/comic_movies.json")
    ui_meta = load_json(repo / "data/gameplay/ui_metadata.json")["data"]
    cand = {a["id"]: a for a in ui_meta["comicMovies"]}

    def norm_o(a):
        p = a["properties"]["FamAnimationData"]
        mp = p["MediaPlayerOptions"]
        return {
            "id": a["name"], "asset": a["asset"], "className": a["className"],
            "exportIndex": a["exportIndex"],
            "data": {
                "mediaSource": (p.get("MediaSource") or {}).get("asset"),
                "reopenOnReplay": p.get("bReopenOnReplay"),
                "mediaPlayerOptions": {
                    "tracks": {k.lower(): v for k, v in (mp.get("Tracks") or {}).items()},
                    "tracksByLanguage": {k.lower(): v for k, v in (mp.get("TracksByLanguage") or {}).items()},
                    "trackSelection": mp.get("TrackSelection"),
                    "seekTimeTicks": (mp.get("SeekTime") or {}).get("Ticks"),
                    "seekTimeType": mp.get("SeekTimeType"),
                    "playOnOpen": mp.get("PlayOnOpen"),
                    "loop": mp.get("Loop"),
                },
            },
        }

    diffs = []
    per_asset = {}
    for a in orig["assets"]:
        name = a["name"]
        if name not in cand:
            diffs.append({"asset": name, "error": "missing in ui_metadata.comicMovies"})
            continue
        e = norm_o(a)
        d = diff(e, cand[name])
        for item in d:
            item["asset"] = name
        diffs.extend(d)
        per_asset[name] = {"diffs": len(d)}
    extra = sorted(set(cand) - {a["name"] for a in orig["assets"]})
    out["comic_movies"] = {
        "orig": {"path": "analysis/gameplay/extracted/ui/comic_movies.json",
                 **file_info(repo / "analysis/gameplay/extracted/ui/comic_movies.json"),
                 "assetCount": orig.get("assetCount")},
        "cand_count": len(cand),
        "per_asset": per_asset,
        "extra_in_candidate": extra,
        "field_diffs": diffs,
        "verdict": "PASS" if not diffs and not extra else "MISMATCH",
    }


def compare_bundle_and_ui(repo: pathlib.Path, out: dict):
    manifest_path = repo / "analysis/bundle_v2/manifest.json"
    manifest = load_json(manifest_path)
    entries = {e["path"]: e for e in manifest["entries"]}
    packs = {p["id"]: p for p in manifest["packs"]}
    thumbnails = []
    for p in sorted(entries):
        if p.startswith("textures/ui/ending/thumbnail/"):
            e = entries[p]
            packs_ok = None
            if e.get("pack") in packs:
                packs_ok = (e["offset"] + e["size"]) <= packs[e["pack"]]["bytes"]
            thumbnails.append({
                "path": p, "type": e.get("type"), "format": e.get("format"),
                "pack": e.get("pack"), "offset": e.get("offset"), "size": e.get("size"),
                "raw_size": e.get("raw_size"), "codec": e.get("codec"),
                "sha256": e.get("sha256"), "meta": e.get("meta"),
                "within_pack_bounds": packs_ok,
            })
    scoring = load_json(repo / "analysis/gameplay/scoring.json")
    expected_names = sorted(
        e["ShowEnding"]["Image"].split("/")[-1].split(".")[0].lower()
        for e in scoring["endings"]["entries"])
    manifest_names = sorted(t["path"].split("/")[-1] for t in thumbnails)

    # Dataset entries vs committed files / bundle.
    dataset_paths = {
        "gameplay/ui_metadata": repo / "data/gameplay/ui_metadata.json",
        "gameplay/tips": repo / "data/gameplay/tips.json",
        "gameplay/text": repo / "data/gameplay/text.json",
        "data/localization/strings": repo / "data/localization/localization.json",
        "data/ui/layouts": repo / "analysis/ui/runtime/ui_layouts_bundle.json",
    }
    dataset_checks = {}
    for ep, fp in dataset_paths.items():
        e = entries.get(ep)
        fi = file_info(fp)
        dataset_checks[ep] = {
            "manifest_sha256": e.get("sha256") if e else None,
            "file_sha256": fi["sha256"],
            "manifest_raw_size": e.get("raw_size") if e else None,
            "file_bytes": fi["bytes"],
            "match": bool(e and e.get("sha256") == fi["sha256"] and e.get("raw_size") == fi["bytes"]),
            "schema": (e or {}).get("meta", {}).get("schema"),
            "pack": (e or {}).get("pack"),
        }

    bundle_path = repo / "analysis/ui/runtime/ui_layouts_bundle.json"
    bundle_raw = bundle_path.read_text(encoding="utf-8")
    bundle = json.loads(bundle_raw)
    screens = {s["id"]: s for s in bundle["screens"]}
    packages = bundle.get("packages", {})
    layout_summary = {}
    for pkg in ("WB_Ending", "WB_Ending_Kari", "WB_Credits", "WB_ComicEvent", "WB_TipsList"):
        p = packages.get(pkg)
        layout_summary[pkg] = {
            "in_bundle_packages": p is not None,
            "keys": sorted(p.keys())[:20] if isinstance(p, dict) else None,
            "totals": (p or {}).get("totals") if isinstance(p, dict) else None,
        }

    flow = load_json(repo / "analysis/ui/runtime/p18_flow_bindings.json")
    flow_screens = flow.get("screens")
    flow_screen_ids = [s["id"] for s in flow_screens] if isinstance(flow_screens, list) else sorted(flow_screens)
    target_rules = []
    for r in flow.get("dispatch_rules", []):
        s = json.dumps(r, ensure_ascii=False)
        if any(w in s for w in ("title.credits", "credits.back", "ending_requested", "ending_kari_requested",
                                "ending_kari_finished", "tip_requested", "comic_requested")):
            target_rules.append(r)
    scenarios = {s["id"]: s for s in flow.get("scenarios", [])}
    target_scenarios = {}
    for sid in ("ending", "ending_kari", "credits", "tips", "comic"):
        s = scenarios.get(sid)
        target_scenarios[sid] = {"initial": (s or {}).get("initial"), "steps": (s or {}).get("steps")}
    target_flow_entries = []
    for f in flow.get("flows", []):
        s = json.dumps(f, ensure_ascii=False)
        if any(w in s for w in ("title.credits", "ending_requested", "ending_kari_requested", "ending_kari_finished")):
            target_flow_entries.append(f)
    title_bundle = screens.get("title", {})
    ending_bundle = screens.get("ending", {})
    out["bundle_ui"] = {
        "manifest": {"path": "analysis/bundle_v2/manifest.json", **file_info(manifest_path),
                     "schema": manifest.get("schema"), "entries": len(manifest["entries"]),
                     "packs": len(manifest["packs"])},
        "thumbnails": {
            "count": len(thumbnails), "entries": thumbnails,
            "expected_from_scoring": expected_names, "manifest_names": manifest_names,
            "names_match": expected_names == manifest_names,
            "verdict": "PASS" if len(thumbnails) == 11 and expected_names == manifest_names
                       and all(t["within_pack_bounds"] for t in thumbnails) else "MISMATCH",
        },
        "dataset_checks": dataset_checks,
        "layouts_bundle": {
            "path": "analysis/ui/runtime/ui_layouts_bundle.json",
            **file_info(bundle_path),
            "schema": bundle.get("schema"),
            "screens": len(bundle["screens"]),
            "packages": len(packages),
            "screen_ids": [s["id"] for s in bundle["screens"]],
            "title_screen_packages": title_bundle.get("packages"),
            "ending_screen_packages": ending_bundle.get("packages"),
            "packages": layout_summary,
            "t_ending_references_raw": len(re.findall(r"T_ENDING|t_ending", bundle_raw)),
            "wb_credits_defaults_rolldata": None,
        },
        "flow_bindings": {
            "path": "analysis/ui/runtime/p18_flow_bindings.json",
            **file_info(repo / "analysis/ui/runtime/p18_flow_bindings.json"),
            "screen_ids": flow_screen_ids,
            "scenario_count": len(flow.get("scenarios", [])),
            "scenario_ids": [s["id"] for s in flow.get("scenarios", [])],
            "dispatch_rule_count": len(flow.get("dispatch_rules", [])),
            "flow_count": len(flow.get("flows", [])),
            "target_rules": target_rules,
            "target_scenarios": target_scenarios,
            "target_flows": target_flow_entries,
        },
    }
    # WB_Credits defaults
    credits_path = repo / "analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Credits.json"
    if credits_path.exists():
        cj = load_json(credits_path)
        defaults = (cj.get("widget_blueprint") or {}).get("defaults") or {}
        out["bundle_ui"]["layouts_bundle"]["wb_credits_defaults_rolldata"] = defaults.get("RollData")
        out["bundle_ui"]["wb_credits_layout"] = {
            "path": "analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Credits.json",
            "class_hierarchy": cj.get("class_hierarchy"),
            "widgets": len(cj.get("widgets", [])),
            "texts": len(cj.get("texts", [])),
            "asset_refs": len(cj.get("asset_refs", [])),
        }


def grep_lines(repo: pathlib.Path, rel: str, pattern: str):
    p = repo / rel
    if not p.exists():
        return []
    rx = re.compile(pattern)
    out = []
    for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if rx.search(line):
            out.append({"line": i, "text": line.strip()})
    return out


def compare_runtime_static(repo: pathlib.Path, out: dict):
    src_files = [p for p in (repo / "src").rglob("*") if p.is_file() and p.suffix in (".cpp", ".h", ".hpp", ".inc", ".c")]
    def scan_src(pattern):
        rx = re.compile(pattern)
        hits = []
        for p in sorted(src_files):
            rel = p.relative_to(repo).as_posix()
            if rel in ("src/gameplay/native_script_effects_data.inc",):
                continue
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if rx.search(line):
                    hits.append({"file": rel, "line": i, "text": line.strip()[:220]})
        return hits

    event_router_dispatch = grep_lines(repo, "src/event_runtime/src/event_router.cpp",
                                       r"presentation_|mark_unrouted|RouteCategory::Ui|on_save_event|bind_runtime_services")
    runtime_engine = repo / "src/ps4_app/runtime_engine.cpp"
    re_text = runtime_engine.read_text(encoding="utf-8")
    scenarios = sorted(set(re.findall(r'apply_ui_scenario\("([^"]+)"', re_text)))
    dispatch_events = sorted(set(re.findall(r'dispatch_ui\("([^"]+)"', re_text)))
    presentation_calls = re.findall(r"(adopt_presentation_service|set_presentation_service)", re_text)
    main_game_refs = [{"line": i, "text": l.strip()} for i, l in
                      enumerate(re_text.splitlines(), 1)
                      if re.search(r"MainGameSession|run_full_round_scenario|run_ending_family|ending", l, re.I)]

    entry_flow_h = (repo / "src/ps4_app/runtime_entry_flow.h").read_text(encoding="utf-8")
    enum_block = re.search(r"enum class EntryFlowCommand[^{]*\{(.*?)\};", entry_flow_h, re.S)
    enum_values = []
    if enum_block:
        for item in enum_block.group(1).split(","):
            name = item.split("=")[0].strip()
            if name:
                enum_values.append(name)

    cm = (repo / "src/ps4_app/CMakeLists.txt").read_text(encoding="utf-8")
    m = re.search(r"target_link_libraries\(dg_ps4_app(.*?)\)", cm, re.S)
    linked = [l.strip() for l in (m.group(1).splitlines() if m else []) if l.strip() and not l.strip().startswith("#")]

    # Command table entries for P08-C classes.
    cmd_rows = []
    for rel in ("src/story/src/command_table.cpp", "src/story/src/recovered_vm_table.inc"):
        for line in (repo / rel).read_text(encoding="utf-8").splitlines():
            if re.search(r"BCS_ChobiCommand_(AchieveEnding|ShowEnding|HideEnding|PlayStaffRoll|ShowDeathCall|HideDeathCall|ShowTipsList|MarkTipAcquired|MarkPaintingSeen|RecordOneNight)", line):
                if "{" in line:
                    cmd_rows.append({"file": rel, "text": line.strip()[:240]})

    # Event category table entries for P08-C event kinds.
    cat_rows = []
    cat_path = repo / "src/event_runtime/src/event_category_table.inc"
    if cat_path.exists():
        for line in cat_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r'\s*\{"(\w+)",\s*"(\w+)"\}', line)
            if m and m.group(1) in (
                "achieve_ending", "show_ending", "hide_ending", "play_staff_roll",
                "show_death_call", "hide_death_call", "show_tips_list",
                "mark_tip_acquired", "mark_painting_seen", "record_one_night"):
                cat_rows.append({"event": m.group(1), "category": m.group(2)})

    # Captures / goldens coverage.
    goldens = load_json(repo / "analysis/parity/p20_original_goldens.json")
    golden_screens = sorted({s for c in goldens["captures"] for s in c["golden"].get("screens", [])})
    trace = load_json(repo / "analysis/parity/p20_trace_golden.json")
    trace_screens = trace.get("covered_screens", [])
    keywords = ("ending", "credit", "staff", "gallery", "tips", "comic")
    capture_files = []
    for root_dir in ("analysis/parity",):
        base = repo / root_dir
        if base.exists():
            for p in base.rglob("*"):
                if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp"):
                    if any(k in p.name.lower() for k in keywords):
                        capture_files.append(p.relative_to(repo).as_posix())

    out["runtime_static"] = {
        "event_router_dispatch": event_router_dispatch,
        "event_category_rows": cat_rows,
        "story_command_rows": cmd_rows,
        "runtime_engine": {
            "path": "src/ps4_app/runtime_engine.cpp", **file_info(runtime_engine),
            "apply_ui_scenarios": scenarios,
            "dispatch_ui_events": dispatch_events,
            "presentation_service_calls": len(presentation_calls),
            "bind_runtime_services_lines": grep_lines(repo, "src/ps4_app/runtime_engine.cpp", r"bind_runtime_services"),
            "main_game_refs": main_game_refs,
        },
        "presentation_service_callers": {
            "src_ps4_app": [h for h in scan_src(r"presentation_service") if h["file"].startswith("src/ps4_app/")],
            "src_total": scan_src(r"presentation_service"),
            "outside_tests_trace": scan_src(r"(adopt_presentation_service|set_presentation_service)"),
        },
        "native_script_effects_callers": [
            h for h in scan_src(r"native_script_effects|NativeScriptEffects|ending_presentation_from_command|show_ending\(")
            if not h["file"].startswith("src/gameplay/native_script_effects")
        ],
        "scoring_ui_bind_ending_callers": scan_src(r"bind_ending\("),
        "screen_manager_refs_outside_screens": [
            h for h in scan_src(r"ScreenManager") if not h["file"].startswith("src/ui/screens/")
        ],
        "credits_scroll_lines": grep_lines(repo, "src/ui/screens/screen_manager.cpp", r"credits_scroll"),
        "src_staffroll_refs": [h for h in scan_src(r"staffRoll|StaffRoll") if "native_script_effects" not in h["file"]],
        "src_staffroll_any": scan_src(r"staffRoll|StaffRoll"),
        "src_comicmovie_refs": scan_src(r"comicMovies|ComicMovie|comic_movie"),
        "ps4_app_CMake": {"path": "src/ps4_app/CMakeLists.txt", "linked_libraries": linked,
                          "has_dg_scoring_ui": "dg_scoring_ui" in cm,
                          "has_dg_native_script_effects": "dg_native_script_effects" in cm},
        "entry_flow_header": {"path": "src/ps4_app/runtime_entry_flow.h",
                              "has_ending_or_credits": bool(re.search(r"ending|credits|staff", entry_flow_h, re.I)),
                              "command_names": enum_values},
        "ps4_entry_ending_credits_refs": grep_lines(repo, "src/ps4_app/ps4_entry.cpp", r"(?i)ending|credits|staff"),
        "goldens": {
            "p20_original_goldens": {"path": "analysis/parity/p20_original_goldens.json",
                                     "captures": len(goldens["captures"]),
                                     "screens_union": golden_screens,
                                     "ending_credits_gallery_captured": any(
                                         any(k in s.lower() for k in keywords) for s in golden_screens)},
            "p20_trace_golden": {"path": "analysis/parity/p20_trace_golden.json",
                                 "source": trace.get("source"),
                                 "covered_screens": trace_screens,
                                 "ending_credits_gallery_covered": any(
                                     any(k in s.lower() for k in keywords) for s in trace_screens)},
            "capture_images_named_ending_credits_staff_gallery_tips_comic": capture_files,
        },
        "ui_bindings_refs": grep_lines(repo, "src/ui/screens/ui_bindings.cpp", r'"(credits|ending|ending_kari|tips|comic)"'),
        "ui_catalog_screen_map": grep_lines(repo, "src/ui/runtime/ui_catalog.cpp", r'"(ending|ending_kari|credits|tips|comic)"'),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    repo = pathlib.Path(args.repo).resolve()
    out = {"tool": "p08c_compare.py", "schema": "par08.p08c.compare/1", "repo": str(repo)}
    try:
        import subprocess
        out["candidate_commit"] = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        out["candidate_branch"] = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"], text=True).strip()
    except Exception as exc:  # pragma: no cover
        out["git_error"] = str(exc)

    decoded_path = repo / "analysis/gameplay/event_scripts_decoded.json"
    decoded = load_json(decoded_path)
    compare_native_effects(repo, decoded, out)
    compare_scoring(repo, out)
    compare_text_and_loc(repo, out)
    compare_staff_rolls(repo, out)
    compare_tips(repo, out)
    compare_comic_movies(repo, out)
    compare_bundle_and_ui(repo, out)
    compare_runtime_static(repo, out)

    out["summary"] = {
        "native_script_effects": out["native_script_effects"]["verdict"],
        "scoring_endings": out["scoring_endings"]["verdict"],
        "endcall_text_and_loc": out["text_localization"]["endcall_verdict"],
        "staff_rolls": out["staff_rolls"]["verdict"],
        "tips": out["tips"]["verdict"],
        "comic_movies": out["comic_movies"]["verdict"],
        "thumbnails": out["bundle_ui"]["thumbnails"]["verdict"],
        "datasets_match_manifest": all(v["match"] for v in out["bundle_ui"]["dataset_checks"].values()),
        "datasets_not_matching": [k for k, v in out["bundle_ui"]["dataset_checks"].items() if not v["match"]],
    }
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))
    for k in ("native_script_effects", "scoring_endings", "staff_rolls", "tips", "comic_movies"):
        sec = out[k]
        n = len(sec.get("field_diffs", []))
        print(f"{k}: diffs={n}")
    for k, t in out["text_localization"]["tables"].items():
        print(f"text[{k}]: keys {t['cand_entries']}/{t['orig_entries']} key_diffs={t['key_diffs']} value_diffs={t['value_diffs']}")
    for k, v in out["text_localization"]["loc_value_checks"].items():
        print(f"loc[{k}]: found={v['found']}/{v['keys']} missing={v['missing_count']} value_diffs={v['value_diffs']}")
    print("thumbnails:", out["bundle_ui"]["thumbnails"]["count"],
          "names_match=", out["bundle_ui"]["thumbnails"]["names_match"])


if __name__ == "__main__":
    sys.exit(main())
