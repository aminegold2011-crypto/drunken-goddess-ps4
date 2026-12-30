#!/usr/bin/env python3
"""Build the task-p58 gameplay DataAsset field catalog (deterministic).

Outputs:
  analysis/gameplay/dataasset_catalog.json
  docs/gameplay/dataasset_catalog.md

Inputs are read-only and hashed into the catalog (schema, inventory, extracted
values/text/event-script index, existing gameplay analysis JSONs and docs).
Run with --check to verify the committed outputs reproduce byte-for-byte.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from dataasset_semantics import SEM, PROBES, DEFAULT_NOTES  # noqa: E402

AN = os.path.join(ROOT, "analysis", "gameplay")
EXT = os.path.join(AN, "extracted")
OUT_JSON = os.path.join(AN, "dataasset_catalog.json")
OUT_MD = os.path.join(ROOT, "docs", "gameplay", "dataasset_catalog.md")

ASSET_FILES = [
    "data/drinks.json",
    "data/skill_items.json",
    "data/fam_skills.json",
    "data/key_items.json",
    "data/deck_templates.json",
    "data/fam_skill_deck.json",
    "data/fam_trick_cutin.json",
    "data/main_game_rule.json",
    "data/souls.json",
    "data/game_levels.json",
    "data/interact_points.json",
    "data/level_looks.json",
    "data/nega_pulse.json",
    "data/tips.json",
    "data/fam_animations.json",
    "data/characters.json",
    "data/character_setup.json",
    "data/fam_mouth_table.json",
    "data/chobi_asset_table.json",
    "ui/staff_rolls.json",
    "ui/comic_movies.json",
    "event_scripts/script_assets.json",
]
TABLE_FILES = [
    "data/tables/DT_PlayerLevelStatus.json",
    "data/tables/DT_StaffRoll.json",
    "data/tables/DT_StaffRoll_Ending.json",
]
SCRIPT_CATEGORY_FILES = [
    "battle", "comic", "event", "fam_anim", "menu", "search", "title", "trick",
]
ANALYSIS_JSONS = [
    "skill_items.json", "scoring.json", "search_mode.json", "tables.json",
    "fam_runtime_manifest.json", "state_machine.json",
]
STATUSES = ("confirmed", "partial", "hypothesis", "unknown")
# Common English / generic identifiers whose raw word matches in docs are often unrelated
# (e.g. "Material" in an unrelated material row, "Left"/"Center"/"Right" table columns).
# A doc mention on these names still appears in doc_mentions, but does not by itself
# upgrade semantics to partial; curated SEM entries remain authoritative.
GENERIC_AUTO_MENTION = {
    "Assets", "Description", "Script", "FadeOutDuration", "bEnabled", "Material", "Zoom",
    "TextColor", "bIsEnabled", "Category", "SoulID", "Left", "Center", "Right", "Height",
    "Rate", "ID", "TP", "Source", "Icon", "Name", "Type", "Value", "Size", "Color",
}

BASIC_TYPES = {
    "BoolProperty": "bool",
    "IntProperty": "int32",
    "Int8Property": "int8",
    "Int16Property": "int16",
    "Int64Property": "int64",
    "UInt16Property": "uint16",
    "UInt32Property": "uint32",
    "UInt64Property": "uint64",
    "ByteProperty": "uint8",
    "FloatProperty": "float32",
    "DoubleProperty": "float64",
    "StrProperty": "FString",
    "NameProperty": "FName",
    "TextProperty": "FText",
    "ObjectProperty": "UObject*",
    "SoftObjectProperty": "TSoftObjectPtr",
    "ClassProperty": "UClass*",
    "SoftClassProperty": "TSoftClassPtr",
    "InterfaceProperty": "UInterface*",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json_rel(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def load_json_an(rel):
    with open(os.path.join(AN, rel), encoding="utf-8") as f:
        return json.load(f)


def load_json_ext(rel):
    with open(os.path.join(EXT, rel), encoding="utf-8") as f:
        return json.load(f)


def strip_ext(path):
    return path[:-7] if path.endswith(".uasset") else path


def basename(path):
    return strip_ext(path).rsplit("/", 1)[-1]


def type_display(td):
    ty = td.get("type")
    if ty == "ArrayProperty":
        return "TArray<%s>" % type_display(td.get("inner", {}))
    if ty == "SetProperty":
        return "TSet<%s>" % type_display(td.get("inner", {}))
    if ty == "MapProperty":
        return "TMap<%s, %s>" % (type_display(td.get("inner", {})), type_display(td.get("value", {})))
    if ty == "StructProperty":
        return td.get("struct", "?")
    if ty == "EnumProperty":
        inner = td.get("inner", {}).get("type")
        return td.get("enum", "?") + ("(byte)" if inner == "ByteProperty" else "")
    if ty == "TextProperty":
        return "FText"
    if ty == "BoolProperty":
        return "bool"
    return BASIC_TYPES.get(ty, ty or "?")


def collect_fields(cls, types):
    """Return [(declared_in_class, property_dict)] base-first for a schema type."""
    chain = []
    cur = cls
    seen = set()
    while cur and cur in types and cur not in seen:
        seen.add(cur)
        chain.append(cur)
        cur = types[cur].get("super")
    out = []
    for decl in reversed(chain):
        for p in types[decl].get("properties", []):
            out.append((decl, p))
    return out


# ------------------------------------------------------------------ observations
def summarize_ftext(values):
    keys, literals = set(), set()
    nulls = 0
    for v in values:
        if v is None:
            nulls += 1
        elif isinstance(v, dict) and v.get("key"):
            keys.add("%s::%s" % (v.get("table"), v.get("key")))
        elif isinstance(v, dict) and "literal" in v:
            literals.add(str(v["literal"]))
        else:
            literals.add(str(v))
    sk, sl = sorted(keys), sorted(literals)
    return {"kind": "ftext", "present_in_assets": len(values), "null_count": nulls,
            "distinct_keys": len(sk), "keys": sk[:15], "keys_truncated": len(sk) > 15,
            "literal_count": len(sl), "literals": sl[:15], "literals_truncated": len(sl) > 15}


def summarize(td, values, types):
    ty = td.get("type")
    if ty == "ArrayProperty":
        lens = [len(v) for v in values if isinstance(v, list)]
        elems = []
        for v in values:
            if isinstance(v, list):
                elems.extend(v)
        out = {"kind": "array", "present_in_assets": len(values), "total_elements": len(elems)}
        if lens:
            ds = sorted(set(lens))
            out["length"] = {"min": min(lens), "max": max(lens)}
            if len(ds) <= 20:
                out["length"]["values"] = ds
            else:
                out["length"]["distinct"] = len(ds)
        out["element"] = summarize(td.get("inner", {}), elems, types) if elems else {"kind": "none"}
        return out
    if ty == "MapProperty":
        entries = []
        for v in values:
            if isinstance(v, list):
                for e in v:
                    if isinstance(e, dict) and "Key" in e and "Value" in e:
                        entries.append(e)
            elif isinstance(v, dict):
                for k, val in v.items():
                    entries.append({"Key": k, "Value": val})
        out = {"kind": "map", "present_in_assets": len(values), "entry_count": len(entries)}
        if entries:
            out["key"] = summarize(td.get("inner", {}), [e["Key"] for e in entries], types)
            out["value"] = summarize(td.get("value", {}), [e["Value"] for e in entries], types)
        return out
    if ty == "StructProperty":
        st = td.get("struct")
        if st == "Text":
            return summarize_ftext(values)
        fields = types.get(st, {}).get("properties", []) if st in types else []
        out = {"kind": "struct", "struct": st, "present_in_assets": len(values)}
        if fields:
            sub = {}
            for fp in fields:
                fv = [v[fp["name"]] for v in values if isinstance(v, dict) and fp["name"] in v]
                if fv:
                    sub[fp["name"]] = summarize(fp["type"], fv, types)
            out["fields"] = sub
        else:
            out["sample"] = values[:2]
        return out
    if ty == "BoolProperty":
        t = sum(1 for v in values if v is True)
        f = sum(1 for v in values if v is False)
        return {"kind": "bool", "count": len(values), "true": t, "false": f, "other": len(values) - t - f}
    if ty in ("IntProperty", "Int8Property", "Int16Property", "Int64Property", "UInt16Property",
              "UInt32Property", "UInt64Property", "ByteProperty"):
        nums = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
        uniq = sorted(set(nums))
        out = {"kind": "int", "count": len(values), "distinct": len(uniq)}
        if uniq:
            out["min"] = uniq[0]
            out["max"] = uniq[-1]
        if len(uniq) <= 30:
            out["values"] = uniq
        return out
    if ty in ("FloatProperty", "DoubleProperty"):
        nums = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
        uniq = sorted(set(nums))
        out = {"kind": "float", "count": len(values), "distinct": len(uniq)}
        if uniq:
            out["min"] = uniq[0]
            out["max"] = uniq[-1]
        if len(uniq) <= 15:
            out["values"] = uniq
        return out
    if ty == "EnumProperty":
        vals = sorted({str(v) for v in values})
        return {"kind": "enum", "enum": td.get("enum"), "count": len(values), "distinct": len(vals),
                "values": vals[:40], "values_truncated": len(vals) > 40}
    if ty == "TextProperty":
        return summarize_ftext(values)
    if ty in ("ObjectProperty", "SoftObjectProperty", "ClassProperty", "SoftClassProperty"):
        targets = []
        nested = 0
        nulls = 0
        for v in values:
            if v is None:
                nulls += 1
            elif isinstance(v, dict) and "asset" in v:
                targets.append(v["asset"])
            elif isinstance(v, dict) and "$ref" in v:
                nested += 1
            else:
                targets.append(str(v))
        uniq = sorted(set(targets))
        return {"kind": "asset_ref", "present_in_assets": len(values), "target_count": len(targets),
                "distinct_targets": len(uniq), "targets": uniq[:12], "targets_truncated": len(uniq) > 12,
                "null_count": nulls, "nested_instance_refs": nested}
    if ty in ("NameProperty", "StrProperty"):
        vals = sorted({str(v) for v in values})
        return {"kind": "string", "count": len(values), "distinct": len(vals),
                "values": vals[:25], "values_truncated": len(vals) > 25}
    return {"kind": "other", "type": ty, "count": len(values), "sample": values[:2]}


def fmt_observed(o, depth=0):
    if not o:
        return "—"
    k = o.get("kind")
    if k == "none":
        return "—"
    if k == "bool":
        return "true=%d, false=%d" % (o["true"], o["false"])
    if k in ("int", "float"):
        if "values" in o:
            return "distinct=%d, values=%s" % (o["distinct"], ",".join(str(x) for x in o["values"][:12]) + ("…" if len(o["values"]) > 12 else ""))
        return "distinct=%d, range=%s..%s" % (o["distinct"], o.get("min"), o.get("max"))
    if k == "enum":
        return "values=%s" % ",".join(v.split("::")[-1] for v in o.get("values", [])[:8])
    if k == "string":
        return "distinct=%d: %s" % (o["distinct"], ",".join(o.get("values", [])[:6]))
    if k == "ftext":
        parts = []
        if o.get("distinct_keys"):
            parts.append("keys=%d: %s%s" % (o["distinct_keys"], ", ".join(x.split("::", 1)[-1] for x in o.get("keys", [])[:4]),
                                            "…" if o.get("keys_truncated") else ""))
        if o.get("literal_count"):
            parts.append("literals=%d: %s%s" % (o["literal_count"], ", ".join(o.get("literals", [])[:3]),
                                                "…" if o.get("literals_truncated") else ""))
        if o.get("null_count"):
            parts.append("null=%d" % o["null_count"])
        return "; ".join(parts) if parts else "—"
    if k == "asset_ref":
        return "refs=%d, distinct=%d%s" % (o["target_count"], o["distinct_targets"],
                                          (" [%s]" % ",".join(basename(t) for t in o.get("targets", [])[:4])) if depth < 2 else "")
    if k == "array":
        ln = o.get("length", {})
        l = "%s..%s" % (ln.get("min"), ln.get("max")) if ln else "0"
        return "len %s (%d elems); %s" % (l, o.get("total_elements", 0), fmt_observed(o.get("element", {}), depth + 1))
    if k == "map":
        return "entries=%d; key=%s; value=%s" % (
            o.get("entry_count", 0), fmt_observed(o.get("key", {}), depth + 1), fmt_observed(o.get("value", {}), depth + 1))
    if k == "struct":
        if "fields" in o:
            parts = ["%s=%s" % (fk, fmt_observed(fv, depth + 1)) for fk, fv in list(o["fields"].items())[:6]]
            return "{" + "; ".join(parts) + "}"
        return "struct %s" % o.get("struct")
    return str(o)[:100]


def summarize_mention(lines, field_name, limit=3, require_text=None):
    if len(field_name) < 3:
        return []
    pat = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(field_name) + r"(?![A-Za-z0-9_])")
    out = []
    for rel, lines_ in lines.items():
        for no, text in lines_:
            if pat.search(text):
                if require_text and require_text not in text:
                    continue
                out.append({"path": rel, "line": no, "excerpt": text.strip()[:180]})
                if len(out) >= limit:
                    return out
    return out


# ------------------------------------------------------------------ load inputs
def load_all():
    schema = load_json_an("dataasset_schema.json")
    types = schema["types"]
    enums = schema["enums"]
    inventory = load_json_an("data_assets.json")
    classes_an = load_json_an("classes.json")
    anchors = load_json_an("dataasset_native_anchors.json")
    index = load_json_ext("index.json")

    text_tables = {}
    text_languages = []
    text_dir = os.path.join(EXT, "text")
    for fn in sorted(os.listdir(text_dir)):
        if not fn.endswith(".json") or fn == "index.json":
            continue
        d = json.load(open(os.path.join(text_dir, fn), encoding="utf-8"))
        short = d["name"].replace("DA_LocalizeTextData_", "")
        entries = {e["key"]: e["texts"] for e in d["entries"]}
        if not text_languages:
            text_languages = list(d.get("languages", []))
        rec = {"asset": d["asset"], "class": d["className"], "name": d["name"], "short": short,
               "entry_count": d["entryCount"], "languages": d.get("languages", []), "entries": entries}
        text_tables[short] = rec
        text_tables[d["name"]] = rec

    script_index = {}
    script_counts = {}
    for cat in SCRIPT_CATEGORY_FILES:
        d = load_json_ext("event_scripts/%s.json" % cat)
        script_counts[cat] = len(d.get("assets", []))
        for a in d.get("assets", []):
            script_index[strip_ext(a["asset"])] = {"category": cat, "name": a["name"]}
            script_index["name:" + a["name"]] = {"category": cat, "name": a["name"]}

    pkg_index = set()
    inventory_by_path = {}
    inventory_class_counts = defaultdict(int)
    for p in inventory.get("directory_index_sorted_paths", []):
        pkg_index.add(strip_ext(p))
    for rec in inventory["inventory"]:
        p = strip_ext(rec["package_name"])
        pkg_index.add(p)
        inventory_by_path[p] = rec
        inventory_class_counts[rec["cooked_class"]] += 1

    analysis = {}
    for fn in ANALYSIS_JSONS:
        p = os.path.join(AN, fn)
        if os.path.exists(p):
            analysis[fn] = load_json_an(fn)

    doc_lines = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "docs", "gameplay", "*.md"))):
        rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
        if rel == "docs/gameplay/dataasset_catalog.md":
            continue
        with open(p, encoding="utf-8") as f:
            doc_lines[rel] = [(i + 1, ln.rstrip("\n")) for i, ln in enumerate(f)]

    return {
        "schema": schema, "types": types, "enums": enums, "inventory": inventory,
        "classes_an": classes_an, "anchors": anchors, "index": index,
        "text_tables": text_tables, "text_languages": text_languages,
        "script_index": script_index, "script_counts": script_counts,
        "pkg_index": pkg_index, "inventory_by_path": inventory_by_path,
        "inventory_class_counts": inventory_class_counts, "analysis": analysis, "doc_lines": doc_lines,
    }


def resolve_text(text_tables, table, key):
    if not table or table == "None":
        return {"resolved": False, "reason": "table_none"}
    t = text_tables.get(table)
    if t is None:
        return {"resolved": False, "reason": "unknown_table"}
    if not key or key == "None":
        return {"resolved": False, "reason": "empty_key"}
    e = t["entries"].get(key)
    if e is None:
        return {"resolved": False, "reason": "missing_key"}
    return {"resolved": True, "en": e.get("en"), "ja": e.get("ja"), "languages_present": len(e)}


# ------------------------------------------------------------------ reference walkers
ENUM_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)::([A-Za-z0-9_]+)$")


def walk_value(v, path, out_text, out_assets, out_enums):
    if isinstance(v, dict):
        if "table" in v and "key" in v and "asset" not in v:
            out_text.append((path, v.get("table"), v.get("key")))
            return
        if "asset" in v:
            out_assets.append((path, v["asset"], v.get("class"), v.get("name")))
            return
        if "$ref" in v:
            return
        for k, val in v.items():
            if isinstance(val, (dict, list)):
                walk_value(val, "%s.%s" % (path, k) if path else k, out_text, out_assets, out_enums)
            elif isinstance(val, str):
                m = ENUM_RE.match(val)
                if m:
                    out_enums.append(val)
    elif isinstance(v, list):
        for i, item in enumerate(v):
            if isinstance(item, (dict, list)):
                walk_value(item, "%s[%d]" % (path, i), out_text, out_assets, out_enums)
            elif isinstance(item, str):
                m = ENUM_RE.match(item)
                if m:
                    out_enums.append(item)
    elif isinstance(v, str):
        m = ENUM_RE.match(v)
        if m:
            out_enums.append(v)


def field_default(fname, declared_in, assets_count, serialized, omitted, default_notes, td=None, observed=None):
    key = (declared_in, fname)
    doc_note = default_notes.get(key)
    if assets_count == 0:
        st = "not_observed_no_extracted_assets"
        note = "No extracted asset instance for this class/table in the p58 extraction."
    elif serialized == 0:
        st = "unrecovered_never_serialized"
        note = doc_note or "Never serialized in extracted assets; CDO default is not stored in usmap or extracted JSON."
    elif omitted > 0:
        if td and td.get("type") == "BoolProperty" and observed and observed.get("kind") == "bool":
            t, f = observed.get("true", 0), observed.get("false", 0)
            inferred = False if (t > 0 and f == 0) else (True if (f > 0 and t == 0) else None)
            if inferred is not None:
                note = ("Serialized only as %s on %d row/asset(s) and omitted on %d. Under UE delta serialization omitted properties equal the CDO default, so the default is inferred %s (not disassembled; confirm via constructor/CDO dump)."
                        % (str(t > 0).lower(), serialized, omitted, str(inferred).lower()))
                if doc_note:
                    note += " Doc note: " + doc_note
                return {"status": "inferred_from_delta_serialization_not_disassembled", "value": inferred,
                        "inference": "bool_single_polarity_serialized", "note": note}
        st = "serialized_observed_cdo_default_unrecovered_for_omitted"
        note = doc_note or ("Omitted in %d of %d assets; UE omits CDO-default properties, concrete CDO default not recovered." % (omitted, assets_count))
    else:
        st = "serialized_observed_in_all_assets"
        note = doc_note or ""
    return {"status": st, "value": None, "note": note}


def build_field_entry(cls, decl, p, eff_index, assets, types, doc_lines, mention_cache):
    fname = p["name"]
    name = fname
    td = p["type"]
    vals = [a["properties"][fname] for a in assets if fname in a["properties"]]
    serialized = len(vals)
    omitted = len(assets) - serialized
    observed = summarize(td, vals, types) if vals else {"kind": "none", "present_in_assets": 0}
    ds = field_default(fname, decl, len(assets), serialized, omitted, DEFAULT_NOTES, td, observed)
    if name in GENERIC_AUTO_MENTION:
        # Require the declaring class name on the same doc line so generic words do not
        # pick up unrelated mentions.
        mentions = summarize_mention(doc_lines, name, require_text=cls)
    else:
        if name not in mention_cache:
            mention_cache[name] = summarize_mention(doc_lines, name)
        mentions = mention_cache[name]
    reg = SEM.get((decl, fname))
    if reg:
        status, summary, evidence = reg
    elif mentions and fname not in GENERIC_AUTO_MENTION:
        status = "partial"
        summary = "Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58."
        evidence = ["doc_mentions"]
    elif vals:
        status = "unknown"
        summary = "Serialized field; runtime semantics not recovered."
        evidence = ["observed_serialized_values"]
    else:
        status = "unknown"
        summary = "Declared in schema; never serialized in extracted assets; semantics and default unrecovered."
        evidence = ["schema_only"]
    assert status in STATUSES
    next_probe = None
    if status != "confirmed":
        next_probe = PROBES.get((decl, fname))
        if not next_probe:
            if vals:
                next_probe = ("Recover runtime semantics for %s.%s: xref readers in native UFunction tables "
                              "(p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values." % (decl, fname))
            else:
                next_probe = ("Recover CDO default and semantics for %s.%s: dump CDO / disassemble __DefaultConstructor "
                              "(reflection registration in analysis/gameplay/classes.json) and xref property readers." % (decl, fname))
    return {
        "name": fname,
        "index": p.get("index", 0),
        "effective_index": eff_index,
        "declared_in": decl,
        "inherited": decl != cls,
        "type_kind": td.get("type"),
        "type": type_display(td),
        "raw_type": td,
        "array_size": p.get("array_size", 1),
        "serialized_in_assets": serialized,
        "omitted_in_assets": omitted,
        "observed": observed,
        "default": ds,
        "semantics": {"status": status, "summary": summary, "evidence": evidence},
        "doc_mentions": mentions,
        "next_probe": next_probe,
    }


def build_classes(ctx):
    types = ctx["types"]
    assets_by_class = defaultdict(list)
    skipped = []
    for rel in ASSET_FILES:
        d = load_json_ext(rel)
        for a in d.get("assets", []):
            cls = a.get("className")
            if cls not in types:
                skipped.append({"source_file": "analysis/gameplay/extracted/" + rel, "asset": a.get("asset"), "className": cls, "reason": "class not in schema selection (non-BCS DataAsset-like)"})
                continue
            rec = dict(a)
            rec["_source"] = "analysis/gameplay/extracted/" + rel
            assets_by_class[cls].append(rec)

    inv_classes = sorted({c for c in ctx["inventory_class_counts"] if c in types and c.startswith("BCS_")})
    class_names = sorted(set(assets_by_class) | set(inv_classes))

    refl = {}
    for c in ctx["classes_an"].get("native_classes", {}).get("classes", []):
        refl[c["name"]] = {"record": c, "reflection": c.get("reflection", {})}
    se_refl = {}
    for t in ctx["classes_an"].get("native_structs_and_enums", {}).get("types", []):
        se_refl[t["name"]] = t

    anchors_by_class = defaultdict(list)
    for e in ctx["anchors"].get("class_function_tables", []):
        anchors_by_class[e["class"]].append({
            "kind": "ufunction_table", "table_va": e.get("table_va"), "functions": e.get("functions", []),
            "function_count_claimed": e.get("function_count_claimed"), "source": e.get("source"),
            "verification": ctx["anchors"].get("verification"),
        })
    for e in ctx["anchors"].get("table_va_only", []):
        anchors_by_class[e["class"]].append({
            "kind": "table_va_only", "table_va": e.get("table_va"), "source": e.get("source"),
            "verification": ctx["anchors"].get("verification"),
        })
    for e in ctx["anchors"].get("rule_notes", []):
        anchors_by_class[e.get("class")].append({
            "kind": "rule_note", "field": e.get("field"), "note": e.get("note"),
            "source": e.get("source"), "verification": e.get("status"),
        })

    offsets_by_type = defaultdict(list)
    for e in ctx["anchors"].get("field_offset_claims", []):
        rec = {"field": e.get("field"), "offset": e.get("offset"), "source": e.get("source"),
               "verification": e.get("status")}
        if e.get("note"):
            rec["note"] = e["note"]
        if e.get("inferred"):
            rec["inferred"] = True
        offsets_by_type[e.get("type")].append(rec)

    classes = {}
    mention_cache = {}
    for cls in class_names:
        t = types[cls]
        assets = sorted(assets_by_class.get(cls, []), key=lambda a: a.get("name") or a.get("asset") or "")
        fields_schema = collect_fields(cls, types)
        fields = []
        for i, (decl, p) in enumerate(fields_schema):
            fields.append(build_field_entry(cls, decl, p, i, assets, types, ctx["doc_lines"], mention_cache))
        asset_recs = []
        for a in assets:
            props = a.get("properties", {})
            asset_recs.append({
                "asset": a.get("asset"), "name": a.get("name"), "export_index": a.get("exportIndex"),
                "className": a.get("className"), "source_file": a["_source"],
                "serialized_property_count": len(props),
                "nested_object_count": len(a.get("objects", {})) if isinstance(a.get("objects"), dict) else 0,
                "omitted_schema_fields": [f["name"] for f in fields if f["name"] not in props],
                "properties": props,
            })
        r = refl.get(cls)
        se = se_refl.get(cls)
        refl_obj = None
        if r:
            refl_obj = dict(r["reflection"])
            refl_obj["related_data_assets"] = r["record"].get("related_data_assets", [])
            refl_obj["source"] = "analysis/gameplay/classes.json (native_classes)"
        elif se:
            refl_obj = dict(se.get("reflection", {}))
            refl_obj["source"] = "analysis/gameplay/classes.json (native_structs_and_enums)"
        classes[cls] = {
            "class": cls,
            "kind": "dataasset_class" if assets else "dataasset_class_schema_only",
            "super": t.get("super"),
            "super_chain": [x.get("name") for x in t.get("super_chain", [])],
            "schema_property_count_own": t.get("own_property_count", len(t.get("properties", []))),
            "schema_property_count_total": len(fields),
            "schema_property_names_own": [p["name"] for p in t.get("properties", [])],
            "asset_count_extracted": len(assets),
            "asset_count_inventory": ctx["inventory_class_counts"].get(cls, 0),
            "extracted_source_files": sorted({a["_source"] for a in assets}),
            "inventory_cooked_class_match": cls in ctx["inventory_class_counts"],
            "reflection": refl_obj,
            "native_anchors": anchors_by_class.get(cls, []),
            "native_field_offsets": offsets_by_type.get(cls, []),
            "fields": fields,
            "assets": asset_recs,
        }
    return classes, skipped


def row_sort_key(k):
    ks = str(k)
    return (0, int(ks), "") if ks.isdigit() else (1, 0, ks)


def build_tables(ctx):
    types = ctx["types"]
    tables = {}
    mention_cache = {}
    for rel in TABLE_FILES:
        d = load_json_ext(rel)
        rs = d["rowStruct"]
        rows = d.get("rows", {})
        fields_schema = collect_fields(rs, types) if rs in types else []
        row_keys = sorted(rows.keys(), key=row_sort_key)
        fields = []
        for i, (decl, p) in enumerate(fields_schema):
            fname = p["name"]
            vals = [rows[k][fname] for k in row_keys if isinstance(rows[k], dict) and fname in rows[k]]
            serialized = len(vals)
            omitted = len(row_keys) - serialized
            observed = summarize(p["type"], vals, types) if vals else {"kind": "none", "present_in_assets": 0}
            ds = field_default(fname, decl, len(row_keys), serialized, omitted, DEFAULT_NOTES, p["type"], observed)
            if fname in GENERIC_AUTO_MENTION:
                mentions = summarize_mention(ctx["doc_lines"], fname, require_text=rs)
            else:
                if fname not in mention_cache:
                    mention_cache[fname] = summarize_mention(ctx["doc_lines"], fname)
                mentions = mention_cache[fname]
            reg = SEM.get((decl, fname))
            if reg:
                status, summary, evidence = reg
            elif mentions and fname not in GENERIC_AUTO_MENTION:
                status = "partial"
                summary = "Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58."
                evidence = ["doc_mentions"]
            elif vals:
                status = "unknown"
                summary = "Serialized table field; runtime semantics not recovered (any doc_mentions listed are unqualified and may be unrelated)."
                evidence = ["observed_serialized_values"]
            else:
                status = "unknown"
                summary = "Declared in row schema; never serialized in extracted rows; semantics and default unrecovered."
                evidence = ["schema_only"]
            next_probe = None
            if status != "confirmed":
                next_probe = PROBES.get((decl, fname)) or (
                    "Recover runtime semantics for table row %s.%s: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning." % (decl, fname)
                )
            fields.append({
                "name": fname, "index": p.get("index", 0), "declared_in": decl, "inherited": decl != rs,
                "type_kind": p["type"].get("type"), "type": type_display(p["type"]), "raw_type": p["type"],
                "serialized_in_rows": serialized, "omitted_in_rows": omitted, "observed": observed,
                "default": ds, "semantics": {"status": status, "summary": summary, "evidence": evidence},
                "doc_mentions": mentions, "next_probe": next_probe,
            })
        entry = {
            "name": d["name"], "asset": d["asset"], "class": d["className"], "row_struct": rs,
            "row_count": d.get("rowCount"), "row_count_observed": len(rows),
            "source_file": "analysis/gameplay/extracted/" + rel,
            "key_stats": {"count": len(row_keys), "first": row_keys[0] if row_keys else None, "last": row_keys[-1] if row_keys else None},
            "fields": fields,
            "rows_sha256": hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(),
            "full_rows_in_catalog": d["name"] == "DT_PlayerLevelStatus",
        }
        if d["name"] == "DT_PlayerLevelStatus":
            entry["rows"] = {k: rows[k] for k in row_keys}
        else:
            entry["sample_rows"] = {k: rows[k] for k in row_keys[:2]}
        tables[d["name"]] = entry
    return tables

def type_refs(td, out_structs, out_enums):
    if not isinstance(td, dict):
        return
    if "struct" in td:
        out_structs.add(td["struct"])
    if "enum" in td:
        out_enums.add(td["enum"])
    for k in ("inner", "value"):
        if isinstance(td.get(k), dict):
            type_refs(td[k], out_structs, out_enums)


def build_structs_enums(ctx, classes, tables):
    types, enums = ctx["types"], ctx["enums"]
    struct_seed, enum_seed = set(), set()
    ref_by_struct = defaultdict(set)
    ref_by_enum = defaultdict(set)

    def add_refs(owner, fields):
        for f in fields:
            raw = f.get("raw_type")
            if not raw:
                continue
            ss, ee = set(), set()
            type_refs(raw, ss, ee)
            for s in ss:
                ref_by_struct[s].add(owner)
                if s in types:
                    struct_seed.add(s)
            for e in ee:
                ref_by_enum[e].add(owner)
                if e in enums:
                    enum_seed.add(e)

    for cls, c in classes.items():
        add_refs(cls, c["fields"])
    for tname, t in tables.items():
        add_refs("DataTable:%s(%s)" % (tname, t["row_struct"]), t["fields"])

    # transitive closure through referenced BCS/engine structs
    queue = list(struct_seed)
    seen = set()
    while queue:
        st = queue.pop()
        if st in seen:
            continue
        seen.add(st)
        t = types.get(st)
        if not t:
            continue
        for p in t.get("properties", []):
            ss, ee = set(), set()
            type_refs(p["type"], ss, ee)
            owner = "%s.%s" % (st, p["name"])
            for s in ss:
                ref_by_struct[s].add(owner)
                if s in types and s not in seen:
                    struct_seed.add(s)
                    queue.append(s)
            for e in ee:
                ref_by_enum[e].add(owner)
                if e in enums:
                    enum_seed.add(e)

    se_refl = {}
    for t in ctx["classes_an"].get("native_structs_and_enums", {}).get("types", []):
        se_refl[t["name"]] = t

    offsets_by_type = defaultdict(list)
    for e in ctx["anchors"].get("field_offset_claims", []):
        rec = {"field": e.get("field"), "offset": e.get("offset"), "source": e.get("source"),
               "verification": e.get("status")}
        if e.get("note"):
            rec["note"] = e["note"]
        if e.get("inferred"):
            rec["inferred"] = True
        offsets_by_type[e.get("type")].append(rec)

    structs = {}
    for st in sorted(struct_seed):
        t = types.get(st)
        if not t:
            continue
        structs[st] = {
            "name": st,
            "kind": "bcs_struct" if st.startswith("BCS_") else "engine_struct",
            "super": t.get("super"),
            "is_seed": t.get("is_seed"),
            "fields": [
                {"index": p.get("index", 0), "name": p["name"], "type": type_display(p["type"]),
                 "type_kind": p["type"].get("type"), "raw_type": p["type"], "array_size": p.get("array_size", 1)}
                for p in t.get("properties", [])
            ],
            "referenced_by": sorted(ref_by_struct.get(st, set())),
            "reflection": (se_refl.get(st) or {}).get("reflection"),
            "native_field_offsets": offsets_by_type.get(st, []),
        }
    return structs, enum_seed, ref_by_enum


def build_cross_links(ctx, classes, tables):
    text_refs, asset_refs = [], []
    enum_usage = defaultdict(set)
    owners = []

    def add_owner(owner_type, owner_class, owner_asset, props, field_paths=None):
        for k, v in props.items():
            t, ar, en = [], [], []
            walk_value(v, k, t, ar, en)
            for path, table, key in t:
                res = resolve_text(ctx["text_tables"], table, key)
                rec = {"owner_type": owner_type, "owner_class": owner_class, "owner": owner_asset,
                       "field_path": path, "table": table, "key": key}
                rec.update(res)
                text_refs.append(rec)
            for path, target, klass, name in ar:
                tn = strip_ext(target)
                inv = ctx["inventory_by_path"].get(tn)
                known = inv.get("cooked_class") if inv else None
                es = ctx["script_index"].get(tn) or ctx["script_index"].get("name:" + basename(tn))
                rec = {"owner_type": owner_type, "owner_class": owner_class, "owner": owner_asset,
                       "field_path": path, "target": target, "target_basename": basename(tn),
                       "exists_in_package_index": tn in ctx["pkg_index"], "known_class": known,
                       "value_class_hint": klass, "value_name_hint": name}
                if es:
                    rec["event_script_category"] = es["category"]
                asset_refs.append(rec)
            for e in en:
                en = e.split("::", 1)[0]
                enum_usage[en].add(e)

    for cls in sorted(classes):
        c = classes[cls]
        for a in c["assets"]:
            add_owner("dataasset", cls, a["name"], a["properties"])

    for rel in TABLE_FILES:
        d = load_json_ext(rel)
        rows = d.get("rows", {})
        for k in sorted(rows):
            row = rows[k]
            if isinstance(row, dict):
                for fname, v in row.items():
                    t, ar, en = [], [], []
                    walk_value(v, "%s[%s]" % (fname, k), t, ar, en)
                    for path, target, klass, name in ar:
                        tn = strip_ext(target)
                        inv = ctx["inventory_by_path"].get(tn)
                        asset_refs.append({
                            "owner_type": "datatable", "owner_class": d["rowStruct"], "owner": d["name"],
                            "field_path": path, "target": target, "target_basename": basename(tn),
                            "exists_in_package_index": tn in ctx["pkg_index"],
                            "known_class": inv.get("cooked_class") if inv else None,
                            "value_class_hint": klass, "value_name_hint": name,
                        })
                    for e in en:
                        enum_usage[e.split("::", 1)[0]].add(e)
                    # DT StaffRoll rows store plain strings/FText-like tables; only table/key dicts count as FText
                    for path, table, key in t:
                        res = resolve_text(ctx["text_tables"], table, key)
                        rec = {"owner_type": "datatable", "owner_class": d["rowStruct"], "owner": d["name"],
                               "field_path": path, "table": table, "key": key}
                        rec.update(res)
                        text_refs.append(rec)

    text_refs.sort(key=lambda r: (r["owner_type"], r["owner_class"], r["owner"] or "", r["field_path"], str(r["table"]), str(r["key"])))
    asset_refs.sort(key=lambda r: (r["owner_type"], r["owner_class"], r["owner"] or "", r["field_path"], r["target"]))
    unresolved_text = [r for r in text_refs if not r.get("resolved")]
    unresolved_assets = [r for r in asset_refs if not r.get("exists_in_package_index")]
    event_script_refs = [r for r in asset_refs if r.get("event_script_category")]
    return text_refs, asset_refs, enum_usage, unresolved_text, unresolved_assets, event_script_refs


def build_catalog():
    ctx = load_all()
    classes, skipped_assets = build_classes(ctx)
    tables = build_tables(ctx)
    structs, enum_seed, ref_by_enum = build_structs_enums(ctx, classes, tables)
    text_refs, asset_refs, enum_usage, unresolved_text, unresolved_assets, event_script_refs = build_cross_links(ctx, classes, tables)

    enums_out = {}
    unknown_enum_usage = {}
    for ename in sorted(set(enum_seed) | set(enum_usage)):
        e = ctx["enums"].get(ename)
        if not e:
            unknown_enum_usage[ename] = sorted(enum_usage.get(ename, set()))
            continue
        entries = [{"name": x["name"], "value": x["value"]} for x in e.get("entries", [])]
        names = {x["name"] for x in entries}
        observed = sorted(enum_usage.get(ename, set()))
        unknown_obs = [v for v in observed if v.split("::", 1)[1] not in names]
        enums_out[ename] = {
            "name": ename,
            "entries": entries,
            "value_to_name": {str(x["value"]): x["name"] for x in entries},
            "entry_count": len(entries),
            "referenced_by": sorted(ref_by_enum.get(ename, set())),
            "observed_values": observed,
            "unknown_observed_values": unknown_obs,
            "observed_only_not_in_schema_field_closure": ename not in enum_seed,
        }

    # ------------------------------------------------ summary / follow-ups
    all_fields = []
    for cls in sorted(classes):
        for f in classes[cls]["fields"]:
            all_fields.append((cls, f))
    sem_counts = {s: 0 for s in STATUSES}
    unknowns = []
    defaults_probe = []
    confirmed = 0
    serialized_any = 0
    never_serialized = 0
    require_default_probe = 0
    doc_mention_fields = 0
    for cls, f in all_fields:
        st = f["semantics"]["status"]
        sem_counts[st] += 1
        if st == "confirmed":
            confirmed += 1
        if f["serialized_in_assets"] > 0:
            serialized_any += 1
        else:
            never_serialized += 1
        if f["serialized_in_assets"] == 0 or f["omitted_in_assets"] > 0:
            require_default_probe += 1
        if f["doc_mentions"]:
            doc_mention_fields += 1
        if st != "confirmed":
            issue = {"unknown": "semantics_unknown", "partial": "semantics_partial", "hypothesis": "semantics_hypothesis"}[st]
            unknowns.append({
                "class": cls, "field": f["name"], "declared_in": f["declared_in"], "type": f["type"],
                "status": st, "issue": issue, "summary": f["semantics"]["summary"],
                "next_probe": f["next_probe"],
            })
        if f["serialized_in_assets"] == 0 or f["omitted_in_assets"] > 0:
            dp = PROBES.get((f["declared_in"], f["name"])) or f["next_probe"] or (
                "Recover CDO default for %s.%s via __DefaultConstructor/CDO dump and map the property offset (reflection record in analysis/gameplay/classes.json)."
                % (f["declared_in"], f["name"]))
            defaults_probe.append({
                "class": cls, "field": f["name"], "declared_in": f["declared_in"],
                "default_status": f["default"]["status"], "note": f["default"]["note"],
                "next_probe": dp,
            })

    table_fields = [(tname, f) for tname in sorted(tables) for f in tables[tname]["fields"]]
    table_sem_counts = {s: 0 for s in STATUSES}
    for tname, f in table_fields:
        table_sem_counts[f["semantics"]["status"]] += 1

    inventory_records = ctx["inventory"]["inventory"]
    covered_by_class = 0
    covered_by_table = 0
    excluded = defaultdict(int)
    for rec in inventory_records:
        cc = rec["cooked_class"]
        if cc in classes:
            covered_by_class += 1
        elif cc == "DataTable":
            covered_by_table += 1
        else:
            excluded[cc] += 1

    ftext_resolved = sum(1 for r in text_refs if r.get("resolved"))
    ftext_keys = sorted({"%s::%s" % (r.get("table"), r.get("key")) for r in text_refs})
    assets_serialized = sum(1 for cls in classes.values() for a in cls["assets"] if a["serialized_property_count"] > 0)
    total_assets = sum(len(c["assets"]) for c in classes.values())
    full_assets = sum(len(c["assets"]) for c in classes.values() if c["asset_count_extracted"] > 0)

    # source hashes
    rel_inputs = [
        "analysis/gameplay/dataasset_schema.json",
        "analysis/gameplay/data_assets.json",
        "analysis/gameplay/classes.json",
        "analysis/gameplay/dataasset_native_anchors.json",
        "analysis/gameplay/extracted/index.json",
    ]
    rel_inputs += ["analysis/gameplay/extracted/" + r for r in ASSET_FILES]
    rel_inputs += ["analysis/gameplay/extracted/" + r for r in TABLE_FILES]
    rel_inputs += ["analysis/gameplay/extracted/text/%s" % os.path.basename(p) for p in sorted(glob.glob(os.path.join(EXT, "text", "*.json"))) if os.path.basename(p) != "index.json"]
    rel_inputs += ["analysis/gameplay/extracted/event_scripts/%s.json" % c for c in SCRIPT_CATEGORY_FILES]
    rel_inputs += ["analysis/gameplay/%s" % fn for fn in ANALYSIS_JSONS if os.path.exists(os.path.join(AN, fn))]
    rel_inputs += [os.path.relpath(p, ROOT).replace(os.sep, "/") for p in sorted(glob.glob(os.path.join(ROOT, "docs", "gameplay", "*.md"))) if os.path.basename(p) != "dataasset_catalog.md"]
    source_hashes = {rel: sha256_file(os.path.join(ROOT, rel)) for rel in sorted(set(rel_inputs))}

    extracted_paths = {strip_ext(a["asset"]) for c in classes.values() for a in c["assets"]}
    inv_class_records = [r for r in inventory_records if r["cooked_class"] in classes]
    inv_class_matched = sum(1 for r in inv_class_records if strip_ext(r["package_name"]) in extracted_paths)
    summary = {
        "schema_types_total": len(ctx["types"]),
        "schema_enums_total": len(ctx["enums"]),
        "catalog_classes_total": len(classes),
        "catalog_classes_with_extracted_assets": sum(1 for c in classes.values() if c["asset_count_extracted"] > 0),
        "catalog_classes_schema_only": sum(1 for c in classes.values() if c["asset_count_extracted"] == 0),
        "catalog_assets_extracted_total": total_assets,
        "catalog_assets_with_serialized_properties": assets_serialized,
        "skipped_non_schema_extracted_assets": len(skipped_assets),
        "inventory_records_total": len(inventory_records),
        "inventory_covered_by_class_catalog": covered_by_class,
        "inventory_covered_by_table_catalog": covered_by_table,
        "inventory_excluded_non_bcs_or_non_dataasset": sum(excluded.values()),
        "inventory_excluded_by_class": dict(sorted(excluded.items())),
        "inventory_bcs_dataasset_classes_total": len([c for c in ctx["inventory_class_counts"] if c in ctx["types"] and c.startswith("BCS_")]),
        "inventory_bcs_dataasset_assets_total": sum(ctx["inventory_class_counts"].get(c, 0) for c in classes),
        "inventory_bcs_assets_matched_to_extracted": inv_class_matched,
        "inventory_bcs_assets_schema_only": len(inv_class_records) - inv_class_matched,
        "class_fields_total_entries": len(all_fields),
        "class_fields_unique_declared": len({(f["declared_in"], f["name"]) for _, f in all_fields}),
        "class_fields_serialized_observed": serialized_any,
        "class_fields_never_serialized": never_serialized,
        "class_fields_requiring_default_probe": require_default_probe,
        "class_fields_default_inferred_from_serialization": sum(1 for _, f in all_fields if f["default"]["status"] == "inferred_from_delta_serialization_not_disassembled"),
        "class_fields_default_documented_note": sum(1 for cls_, f in all_fields if (f["declared_in"], f["name"]) in DEFAULT_NOTES),
        "class_fields_with_doc_mentions": doc_mention_fields,
        "class_field_semantics_counts": sem_counts,
        "class_fields_confirmed_semantics": confirmed,
        "class_fields_non_confirmed": len(unknowns),
        "table_fields_total_entries": len(table_fields),
        "table_field_semantics_counts": table_sem_counts,
        "tables_total": len(tables),
        "table_rows_total": sum(t["row_count_observed"] for t in tables.values()),
        "structs_total": len(structs),
        "bcs_structs_total": sum(1 for s in structs.values() if s["kind"] == "bcs_struct"),
        "enums_total": len(enums_out),
        "ftext_refs_total": len(text_refs),
        "ftext_refs_resolved": ftext_resolved,
        "ftext_refs_unresolved": len(unresolved_text),
        "ftext_unique_keys_referenced": len(ftext_keys),
        "asset_refs_total": len(asset_refs),
        "asset_refs_resolved_package_index": len(asset_refs) - len(unresolved_assets),
        "asset_refs_unresolved_package_index": len(unresolved_assets),
        "event_script_refs_total": len(event_script_refs),
        "localization_tables_total": len({v["short"] for v in ctx["text_tables"].values()}),
        "localization_languages_total": len(ctx["text_languages"]),
        "unresolved_observed_enums": len(unknown_enum_usage),
        "unknown_fields_listed": len(unknowns),
        "default_probe_entries": len(defaults_probe),
        "peers_anchors_provisional": {
            "class_function_tables": len(ctx["anchors"].get("class_function_tables", [])),
            "table_va_only": len(ctx["anchors"].get("table_va_only", [])),
            "vtable_overrides": len(ctx["anchors"].get("vtable_overrides", [])),
            "rule_notes": len(ctx["anchors"].get("rule_notes", [])),
            "field_offset_claims": len(ctx["anchors"].get("field_offset_claims", [])),
            "class_field_offset_claims": sum(1 for e in ctx["anchors"].get("field_offset_claims", []) if e.get("type_kind") == "class"),
            "struct_field_offset_claims": sum(1 for e in ctx["anchors"].get("field_offset_claims", []) if e.get("type_kind") == "struct"),
            "misc_native_functions": len((ctx["anchors"].get("misc_native_functions") or {}).get("functions", [])),
        },
    }

    # localization table inventory summary
    loc_summary = {}
    for short, rec in sorted(ctx["text_tables"].items()):
        if rec["short"] != short:
            continue
        refs = [r for r in text_refs if r.get("table") in (short, rec["name"])]
        loc_summary[short] = {
            "asset": rec["asset"], "entry_count": rec["entry_count"], "languages": rec["languages"],
            "referenced_refs": len(refs), "referenced_unique_keys": len({r["key"] for r in refs}),
            "unresolved_refs": sum(1 for r in refs if not r.get("resolved")),
        }

    catalog = {
        "schema": "dgps4.gameplay_dataasset_catalog/1",
        "task": "p58",
        "generator": "tools/gameplay/build_dataasset_catalog.py",
        "generator_version": "1.0.0",
        "title": "Gameplay DataAsset field catalog and cross-links (bar, scoring, fam, deck, key items)",
        "evidence_conventions": {
            "confirmed": "explicitly verified from extracted values and/or existing gameplay docs/analysis cited on the field",
            "partial": "role/type/values known or referenced by docs, but full runtime rule not verified in p58",
            "hypothesis": "name/indirect evidence only; must not be treated as ported logic",
            "unknown": "no runtime-semantics evidence; next_probe mandatory",
            "defaults": "usmap and extracted JSON do not store CDO defaults. Only serialized values are confirmed; properties omitted in an asset equal the class CDO default under UE delta serialization. For bool properties serialized with only one polarity and omitted elsewhere, the opposite polarity is labelled inferred_from_delta_serialization_not_disassembled (not disassembled); all other omitted defaults are unrecovered unless a cited doc states them.",
            "native_anchors": "addresses and field offsets under native_anchors, native_field_offsets and cross_links.native_anchors are peer-reported from fleet chat (p39/p07/p08/p72/p41) and were NOT independently re-disassembled by p58; reflected offsets marked inferred are peer inference, not disassembly; reflection addresses come from locally extracted analysis/gameplay/classes.json.",
            "extracted_asset_policy": "per-asset properties are copied verbatim from analysis/gameplay/extracted/*.json (CUE4Parse extraction of original cooked data).",
        },
        "source_hashes": source_hashes,
        "schema_source": {
            "file": "analysis/gameplay/dataasset_schema.json",
            "tool": ctx["schema"].get("tool"),
            "mappings": ctx["schema"].get("mappings"),
            "selection": ctx["schema"].get("selection"),
        },
        "summary": summary,
        "classes": classes,
        "tables": tables,
        "structs": structs,
        "enums": enums_out,
        "cross_links": {
            "ftext_refs": text_refs,
            "unresolved_ftext_refs": unresolved_text,
            "asset_refs": asset_refs,
            "unresolved_asset_refs": unresolved_assets,
            "event_script_refs": event_script_refs,
            "event_script_catalog": {"by_category": ctx["script_counts"], "total_scripts": sum(ctx["script_counts"].values())},
            "localization_tables": loc_summary,
            "native_anchors": ctx["anchors"],
            "unresolved_observed_enum_values": unknown_enum_usage,
        },
        "unknowns": unknowns,
        "defaults_needing_probe": defaults_probe,
        "skipped_extracted_assets": skipped_assets,
        "limitations": [
            "CDO defaults for properties not serialized (or omitted in some assets) are not present in the usmap or extracted JSON; they require native constructor/CDO dumps (next probes are recorded per field).",
            "Semantics marked partial/hypothesis/unknown are not ported logic; they identify what still needs exe/Blueprint/EventScript evidence.",
            "Peer-reported native addresses and field offsets (p39/p07/p08/p72/p41) are provisional cross-links and were not re-disassembled in p58; p08-inferred offsets (CutInCategory, RandomFamSkillPairCostPercent) are explicitly marked inferred.",
            "Per-asset nested instanced objects (e.g. BCS_SkillEffect_* in skill_items.json objects map) are counted by count only in the owning asset record; their bodies remain in extracted JSON and are not duplicated in this catalog.",
            "Extracted values are limited to the p58 canonical extraction (analysis/gameplay/extracted); classes without extracted assets are schema-only and have no observed values.",
            "DT_StaffRoll/DT_StaffRoll_Ending rows are summarized/field-profiled; full 1181/183 rows live in the extracted JSON and are hashed (rows_sha256) rather than duplicated here.",
            "FText resolution covers the extracted 17 localization tables/15 languages; unresolved refs are listed explicitly. Inline FText literals (3 legacy skill names, staff-roll labels) are counted as literals, not localization keys.",
            "Enum coverage is anchored on schema field-type references; three media-option enums appear only inside serialized nested instanced values and are included with observed_only_not_in_schema_field_closure=true. Structs embedded only inside opaque InstancedStruct / nested object values are not part of the static struct closure.",
        ],
        "next_probes_summary": [
            "Recover CDO defaults for BCS_MainGameRuleDataAsset un-serialized properties via __DefaultConstructor/CDO dump and map offsets to property names.",
            "Map BCS_DrinkDataAsset callback 0x144cefce0 writes ([rbx+0x30]=1 etc.) to property offsets to confirm omitted defaults.",
            "Recover native readers/VAs for DataAsset fields from p39/p07/p08 function tables (peer anchors in dataasset_native_anchors.json) and replace provisional links with committed disassembly.",
            "Resolve field semantics marked unknown/partial/hypothesis using tools/gameplay/dataasset_catalog.json unknowns list and per-field next_probe commands.",
        ],
    }
    return catalog, ctx


def md_cell(s, limit=180):
    if s is None:
        return ""
    s = str(s).replace("|", "\\|").replace("\n", " ")
    if len(s) > limit:
        s = s[: limit - 1] + "…"
    return s


def fmt_semantics(f, width=140):
    sem = f["semantics"]
    txt = "%s — %s" % (sem["status"], md_cell(sem["summary"], width))
    if "see doc_mentions" in sem["summary"] and f.get("doc_mentions"):
        refs = ", ".join("%s#L%d" % (m["path"].replace("docs/gameplay/", ""), m["line"]) for m in f["doc_mentions"][:2])
        txt += " [%s]" % refs
    return txt


def fmt_default(ds):
    st = ds.get("status")
    if st == "not_observed_no_extracted_assets":
        return "no extracted assets"
    if st == "unrecovered_never_serialized":
        return "unrecovered (never serialized)"
    if st == "serialized_observed_in_all_assets":
        return "serialized in all"
    if st == "inferred_from_delta_serialization_not_disassembled":
        return "inferred %s (serialization)" % str(ds.get("value")).lower()
    if st == "serialized_observed_cdo_default_unrecovered_for_omitted":
        return "unrecovered where omitted"
    return st


def render_markdown(cat):
    s = cat["summary"]
    L = []
    A = L.append
    A("# Gameplay DataAsset field catalog (p58)")
    A("")
    A("Schema-level catalog of every gameplay DataAsset class/asset, DataTable, row struct, referenced struct/enum, serialized values, value ranges, default-recovery status, and cross-links to exe reflection/native anchors, FText UI strings, referenced packages and EventScripts.")
    A("")
    A("Generated deterministically by `tools/gameplay/build_dataasset_catalog.py` from `analysis/gameplay/dataasset_schema.json` (CUE4Parse usmap dump of the shipping exe), `analysis/gameplay/extracted/*` and existing gameplay analysis. Verify with `python tools/gameplay/verify_dataasset_catalog.py`.")
    A("")
    A("## 1. Summary")
    A("")
    A("| Metric | Value |")
    A("| --- | --- |")
    rows_summary = [
        ("Schema types / enums dumped (usmap)", "%d / %d" % (s["schema_types_total"], s["schema_enums_total"])),
        ("Cataloged DataAsset classes (with extracted assets / schema-only)", "%d (%d / %d)" % (s["catalog_classes_total"], s["catalog_classes_with_extracted_assets"], s["catalog_classes_schema_only"])),
        ("Extracted asset instances cataloged (with serialized props)", "%d (%d)" % (s["catalog_assets_extracted_total"], s["catalog_assets_with_serialized_properties"])),
        ("Inventory DataAsset-like records covered (class / DataTable / excluded)", "%d (%d / %d / %d)" % (s["inventory_records_total"], s["inventory_covered_by_class_catalog"], s["inventory_covered_by_table_catalog"], s["inventory_excluded_non_bcs_or_non_dataasset"])),
        ("Class field entries (unique declared) — serialized observed / never serialized", "%d (%d) — %d / %d" % (s["class_fields_total_entries"], s["class_fields_unique_declared"], s["class_fields_serialized_observed"], s["class_fields_never_serialized"])),
        ("Class field semantics counts (confirmed / partial / hypothesis / unknown)", "%d / %d / %d / %d" % tuple(s["class_field_semantics_counts"][k] for k in STATUSES)),
        ("Class fields requiring CDO-default probe (bool defaults inferred from serialization)", "%d (%d)" % (s["class_fields_requiring_default_probe"], s["class_fields_default_inferred_from_serialization"])),
        ("DataTables / rows / row fields", "%d / %d / %d" % (s["tables_total"], s["table_rows_total"], s["table_fields_total_entries"])),
        ("Referenced structs (BCS) / enums", "%d (%d) / %d" % (s["structs_total"], s["bcs_structs_total"], s["enums_total"])),
        ("FText references resolved / unresolved (unique keys)", "%d / %d (%d)" % (s["ftext_refs_resolved"], s["ftext_refs_unresolved"], s["ftext_unique_keys_referenced"])),
        ("Asset references resolved in package index / unresolved", "%d / %d" % (s["asset_refs_resolved_package_index"], s["asset_refs_unresolved_package_index"])),
        ("EventScript references", s["event_script_refs_total"]),
        ("Semantic unknowns listed / default probes", "%d / %d" % (s["unknown_fields_listed"], s["default_probe_entries"])),
    ]
    for k, v in rows_summary:
        A("| %s | %s |" % (k, v))
    A("")
    A("### Evidence conventions")
    A("")
    for k in ("confirmed", "partial", "hypothesis", "unknown", "defaults", "native_anchors"):
        A("- **%s**: %s" % (k, cat["evidence_conventions"][k]))
    A("")
    A("## 2. DataAsset classes")
    A("")
    for cls in sorted(cat["classes"]):
        c = cat["classes"][cls]
        A("### `%s`" % cls)
        A("")
        meta = []
        meta.append("assets extracted **%d** (inventory %d)" % (c["asset_count_extracted"], c["asset_count_inventory"]))
        meta.append("fields **%d** (own %d, super `%s`)" % (c["schema_property_count_total"], c["schema_property_count_own"], c.get("super")))
        if c["extracted_source_files"]:
            meta.append("source " + ", ".join("`%s`" % x.replace("analysis/gameplay/extracted/", "") for x in c["extracted_source_files"]))
        A("- " + " · ".join(meta))
        if c.get("reflection"):
            r = c["reflection"]
            rtxt = []
            for rk in ("registration_func_va", "class_slot_va", "record_file_offset", "source"):
                if r.get(rk):
                    rtxt.append("%s=%s" % (rk, r[rk]))
            if rtxt:
                A("- reflection: " + ", ".join(rtxt))
            if r.get("related_data_assets"):
                A("- related_data_assets: " + ", ".join("`%s`" % x.rsplit("/", 1)[-1] for x in r["related_data_assets"][:12]))
        if c["native_anchors"]:
            parts = []
            for na in c["native_anchors"]:
                if na["kind"] in ("ufunction_table", "table_va_only"):
                    fns = ", ".join("%s=%s" % (f["name"], f["va"]) for f in na.get("functions", [])[:8])
                    parts.append("%s table %s%s [%s, provisional]" % (na["kind"], na["table_va"], (": " + fns) if fns else "", na.get("source")))
            if parts:
                A("- native anchors: " + "; ".join(parts))
        if c.get("native_field_offsets"):
            otxt = []
            for of in c["native_field_offsets"]:
                t = "`%s`=%s" % (of["field"], of["offset"])
                if of.get("inferred"):
                    t += " (inferred)"
                if of.get("note"):
                    t += " [%s]" % of["note"]
                otxt.append(t)
            A("- native field offsets (peer-reported provisional, not re-disassembled by p58): " + "; ".join(otxt))
        if c["assets"]:
            names = [a["name"] for a in c["assets"]]
            if len(names) <= 20:
                A("- assets: " + ", ".join("`%s`" % n for n in names))
            else:
                A("- assets (%d): %s, … (%d more, full list in JSON)" % (len(names), ", ".join("`%s`" % n for n in names[:8]), len(names) - 8))
        A("")
        A("| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |")
        A("| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |")
        for f in c["fields"]:
            ds = fmt_default(f["default"])
            sem = fmt_semantics(f, 140)
            A("| %d | `%s` | `%s` | `%s` | %d | %d | %s | %s | %s |" % (
                f["effective_index"], f["name"], md_cell(f["type"], 70), f["declared_in"],
                f["serialized_in_assets"], f["omitted_in_assets"], md_cell(fmt_observed(f["observed"]), 160), ds, sem))
        A("")
        probes = [f for f in c["fields"] if f["next_probe"]]
        if probes:
            A("Follow-up probes:")
            for f in probes:
                A("- `%s.%s` [%s]: %s" % (cls, f["name"], f["semantics"]["status"], md_cell(f["next_probe"], 400)))
            A("")

    A("## 3. DataTables")
    A("")
    for tname in sorted(cat["tables"]):
        t = cat["tables"][tname]
        A("### `%s` — row struct `%s`, %d rows" % (tname, t["row_struct"], t["row_count_observed"]))
        A("")
        A("- source: `%s`; asset `%s`; keys %s..%s; rows sha256 `%s`" % (t["source_file"], t["asset"], t["key_stats"]["first"], t["key_stats"]["last"], t["rows_sha256"]))
        if t.get("rows") is not None:
            fnames = [f["name"] for f in t["fields"]]
            A("")
            A("| Key | " + " | ".join(fnames) + " |")
            A("| --- | " + " | ".join("---:" for _ in fnames) + " |")
            for k, row in t["rows"].items():
                A("| %s | %s |" % (k, " | ".join(str(row.get(n, "")) for n in fnames)))
            A("")
        A("| Field | Type | Serialized / Omitted rows | Observed | Default | Semantics |")
        A("| --- | --- | --- | --- | --- | --- |")
        for f in t["fields"]:
            A("| `%s` | `%s` | %d / %d | %s | %s | %s |" % (
                f["name"], md_cell(f["type"], 60), f["serialized_in_rows"], f["omitted_in_rows"],
                md_cell(fmt_observed(f["observed"]), 150), fmt_default(f["default"]), fmt_semantics(f, 140)))
        A("")
        for f in t["fields"]:
            if f["next_probe"]:
                A("- probe `%s.%s` [%s]: %s" % (t["row_struct"], f["name"], f["semantics"]["status"], md_cell(f["next_probe"], 400)))
        A("")

    A("## 4. Enums")
    A("")
    A("| Enum | Entries | Values | Referenced by | Observed values in extracted assets |")
    A("| --- | ---: | --- | --- | --- |")
    for ename in sorted(cat["enums"]):
        e = cat["enums"][ename]
        vals = ", ".join("%s=%s" % (x["name"], x["value"]) for x in e["entries"])
        A("| `%s` | %d | %s | %s | %s |" % (ename, e["entry_count"], md_cell(vals, 260),
                                             md_cell(", ".join(e["referenced_by"][:6]), 140),
                                             md_cell(", ".join(v.split("::")[-1] for v in e["observed_values"]) or "—", 140)))
    A("")
    obs_only = sorted(e["name"] for e in cat["enums"].values() if e.get("observed_only_not_in_schema_field_closure"))
    if obs_only:
        A("Enums observed only inside serialized nested instanced values (outside the static schema-field closure, e.g. MediaPlayerOptions): %s." % ", ".join("`%s`" % x for x in obs_only))
        A("")
    if cat["cross_links"]["unresolved_observed_enum_values"]:
        A("Unresolved observed enum values: `%s`" % json.dumps(cat["cross_links"]["unresolved_observed_enum_values"], ensure_ascii=False))
        A("")

    A("## 5. Referenced structs")
    A("")
    for st in sorted(cat["structs"]):
        stt = cat["structs"][st]
        fields = ", ".join("`%s`:%s" % (f["name"], f["type"]) for f in stt["fields"])
        line = "- **`%s`** (%s, super `%s`): %s" % (st, stt["kind"], stt.get("super"), fields)
        if stt.get("native_field_offsets"):
            line += "; native field offsets (peer-reported provisional): " + ", ".join(
                "`%s`=%s%s" % (of["field"], of["offset"], " (inferred)" if of.get("inferred") else "") for of in stt["native_field_offsets"])
        A(line)
    A("")

    cl = cat["cross_links"]
    A("## 6. Cross-links")
    A("")
    A("### 6.1 Native exe reflection and peer-reported provisional anchors")
    A("")
    A("Class reflection addresses (registration func / class slot / record offset) are embedded per class in section 2 and in JSON (`classes.<name>.reflection`). Peer-reported provisional anchors (not re-disassembled by p58):")
    A("")
    A("| Class / table | VA | Function | Source | Status |")
    A("| --- | --- | --- | --- | --- |")
    for e in cl["native_anchors"].get("class_function_tables", []):
        for fn in e.get("functions", []):
            A("| `%s` (%s) | `%s` | %s | %s | peer-reported provisional |" % (e["class"], e.get("table_va"), fn["va"], fn["name"], e.get("source")))
        if not e.get("functions"):
            A("| `%s` | `%s` | — | %s | peer-reported provisional |" % (e["class"], e.get("table_va"), e.get("source")))
    for e in cl["native_anchors"].get("table_va_only", []):
        A("| `%s` | `%s` | (table VA only) | %s | peer-reported provisional |" % (e["class"], e["table_va"], e.get("source")))
    for e in cl["native_anchors"].get("vtable_overrides", []):
        A("| `%s` | `%s` | slot %s %s | %s | peer-reported provisional |" % (e["class"], e["va"], e.get("slot"), e.get("name"), e.get("source")))
    A("")
    foc = cl["native_anchors"].get("field_offset_claims", [])
    if foc:
        A("Peer-reported provisional field offsets (not re-disassembled by p58; offset expressions like `0x140/0x148` are array data/num pairs as reported):")
        A("")
        A("| Type | Kind | Field | Offset | Note | Source | Status |")
        A("| --- | --- | --- | --- | --- | --- | --- |")
        for e in foc:
            A("| `%s` | %s | `%s` | `%s` | %s | %s | %s |" % (
                e["type"], e.get("type_kind"), e["field"], e["offset"],
                md_cell((e.get("note") or "") + (" (inferred by peer)" if e.get("inferred") else ""), 120),
                e.get("source"), e.get("status")))
        A("")
    misc = (cl["native_anchors"].get("misc_native_functions") or {}).get("functions", [])
    if misc:
        A("Additional peer-reported provisional native helper VAs (class attribution unconfirmed in source message): " + ", ".join(
            "`%s`=%s" % (f["name"], f["va"]) for f in misc) + ".")
        A("")
    A("### 6.2 FText / UI strings")
    A("")
    A("| Localization table | Entries | Referenced refs | Unique referenced keys | Unresolved refs |")
    A("| --- | ---: | ---: | ---: | ---: |")
    for short, r in cl["localization_tables"].items():
        A("| `%s` | %d | %d | %d | %d |" % (short, r["entry_count"], r["referenced_refs"], r["referenced_unique_keys"], r["unresolved_refs"]))
    A("")
    A("Resolved references carry `en` and `ja` text in `analysis/gameplay/dataasset_catalog.json` (`cross_links.ftext_refs`). Unresolved FText references (%d):" % len(cl["unresolved_ftext_refs"]))
    A("")
    for r in cl["unresolved_ftext_refs"][:80]:
        A("- `%s.%s` from `%s` → table `%s` key `%s` (%s)" % (r["owner_class"], r["field_path"], r["owner"], r["table"], r["key"], r.get("reason")))
    if len(cl["unresolved_ftext_refs"]) > 80:
        A("- … %d more in JSON" % (len(cl["unresolved_ftext_refs"]) - 80))
    if not cl["unresolved_ftext_refs"]:
        A("- none")
    A("")
    A("### 6.3 Asset references and EventScripts")
    A("")
    A("- Asset refs: %d total, %d resolved in the package index, %d unresolved." % (len(cl["asset_refs"]), s["asset_refs_resolved_package_index"], s["asset_refs_unresolved_package_index"]))
    A("- EventScript catalog available: %d scripts (%s)." % (cl["event_script_catalog"]["total_scripts"], ", ".join("%s=%d" % kv for kv in sorted(cl["event_script_catalog"]["by_category"].items()))))
    A("- EventScript references from cataloged assets: %d." % len(cl["event_script_refs"]))
    for r in cl["event_script_refs"][:120]:
        A("  - `%s.%s` (`%s`) → %s [%s]" % (r["owner_class"], r["field_path"], r["owner"], r["target_basename"], r.get("event_script_category")))
    if len(cl["event_script_refs"]) > 120:
        A("  - … %d more in JSON" % (len(cl["event_script_refs"]) - 120))
    if cl["unresolved_asset_refs"]:
        A("- Unresolved package refs (%d, first 40):" % len(cl["unresolved_asset_refs"]))
        for r in cl["unresolved_asset_refs"][:40]:
            A("  - `%s.%s` (`%s`) → `%s`" % (r["owner_class"], r["field_path"], r["owner"], r["target"]))
    A("")

    A("## 7. Unknown / partial / hypothesis fields with next probes")
    A("")
    A("Every non-confirmed class field is listed here and in JSON (`unknowns`); fields never serialized or omitted in some assets also appear in `defaults_needing_probe`. Total non-confirmed class fields: %d." % len(cat["unknowns"]))
    A("")
    cur = None
    for u in cat["unknowns"]:
        if u["class"] != cur:
            cur = u["class"]
            A("")
            A("### `%s`" % cur)
        A("- `%s` [%s%s] — %s Next probe: %s" % (
            u["field"], u["status"], ", inherited from " + u["declared_in"] if u["class"] != u["declared_in"] else "",
            md_cell(u["summary"], 220), md_cell(u["next_probe"], 320)))
    A("")
    A("## 8. Limitations")
    A("")
    for lim in cat["limitations"]:
        A("- " + lim)
    A("")
    A("## 9. Reproduction")
    A("")
    A("```powershell")
    A("python tools/gameplay/build_dataasset_catalog.py")
    A("python tools/gameplay/verify_dataasset_catalog.py")
    A("```")
    A("")
    return "\n".join(L)


def canonical_json(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify committed outputs reproduce exactly; do not write")
    args = ap.parse_args(argv)
    cat, _ctx = build_catalog()
    md = render_markdown(cat)
    if args.check:
        ok = True
        for path, expected in ((OUT_JSON, canonical_json(cat)), (OUT_MD, md)):
            if not os.path.exists(path):
                print("MISSING", path)
                ok = False
                continue
            actual = open(path, encoding="utf-8", newline="").read()
            if actual != expected:
                print("MISMATCH", path, "actual_bytes=%d expected_bytes=%d" % (len(actual.encode("utf-8")), len(expected.encode("utf-8"))))
                ok = False
            else:
                print("OK", os.path.relpath(path, ROOT), "bytes=%d sha256=%s" % (len(actual.encode("utf-8")), hashlib.sha256(actual.encode("utf-8")).hexdigest()))
        return 0 if ok else 1
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        f.write(canonical_json(cat))
    with open(OUT_MD, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)
    print("wrote", os.path.relpath(OUT_JSON, ROOT), os.path.getsize(OUT_JSON), "bytes sha256", sha256_file(OUT_JSON))
    print("wrote", os.path.relpath(OUT_MD, ROOT), os.path.getsize(OUT_MD), "bytes sha256", sha256_file(OUT_MD))
    s = cat["summary"]
    print("classes=%d assets=%d fields=%d semantics=%s tables=%d rows=%d unknowns=%d ftext=%d/%d assetrefs=%d/%d" % (
        s["catalog_classes_total"], s["catalog_assets_extracted_total"], s["class_fields_total_entries"],
        s["class_field_semantics_counts"], s["tables_total"], s["table_rows_total"], s["unknown_fields_listed"],
        s["ftext_refs_resolved"], s["ftext_refs_total"], s["asset_refs_resolved_package_index"], s["asset_refs_total"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
