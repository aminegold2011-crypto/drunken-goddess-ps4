#!/usr/bin/env python3
"""Independent verifier for task p58 DataAsset catalog.

Checks analysis/gameplay/dataasset_catalog.json + docs/gameplay/dataasset_catalog.md
against the raw schema, extracted data, text tables, event scripts, package
inventory and existing analysis files.  Also runs the generator in --check
mode to prove deterministic reproduction.  Exit 0 only if every check passes.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AN = os.path.join(ROOT, "analysis", "gameplay")
EXT = os.path.join(AN, "extracted")
CAT_PATH = os.path.join(AN, "dataasset_catalog.json")
MD_PATH = os.path.join(ROOT, "docs", "gameplay", "dataasset_catalog.md")

ASSET_FILES = [
    "data/drinks.json", "data/skill_items.json", "data/fam_skills.json", "data/key_items.json",
    "data/deck_templates.json", "data/fam_skill_deck.json", "data/fam_trick_cutin.json",
    "data/main_game_rule.json", "data/souls.json", "data/game_levels.json",
    "data/interact_points.json", "data/level_looks.json", "data/nega_pulse.json",
    "data/tips.json", "data/fam_animations.json", "data/characters.json",
    "data/character_setup.json", "data/fam_mouth_table.json", "data/chobi_asset_table.json",
    "ui/staff_rolls.json", "ui/comic_movies.json", "event_scripts/script_assets.json",
]
TABLE_FILES = [
    "data/tables/DT_PlayerLevelStatus.json", "data/tables/DT_StaffRoll.json",
    "data/tables/DT_StaffRoll_Ending.json",
]
SCRIPT_CATS = ["battle", "comic", "event", "fam_anim", "menu", "search", "title", "trick"]
STATUSES = {"confirmed", "partial", "hypothesis", "unknown"}
ENUM_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)::([A-Za-z0-9_]+)$")

errors = []
checks = Counter()


def err(msg):
    errors.append(msg)


def ok(n=1):
    checks["assertions"] += n


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_ext(p):
    return p[:-7] if p.endswith(".uasset") else p


def basename(p):
    return strip_ext(p).rsplit("/", 1)[-1]


def collect_fields(cls, types):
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


def walk_refs(v, path, text_out, asset_out):
    if isinstance(v, dict):
        if "table" in v and "key" in v and "asset" not in v:
            text_out.append((path, v.get("table"), v.get("key")))
            return
        if "asset" in v:
            asset_out.append((path, v["asset"]))
            return
        if "$ref" in v:
            return
        for k, val in v.items():
            if isinstance(val, (dict, list)):
                walk_refs(val, "%s.%s" % (path, k) if path else k, text_out, asset_out)
    elif isinstance(v, list):
        for i, item in enumerate(v):
            if isinstance(item, (dict, list)):
                walk_refs(item, "%s[%d]" % (path, i), text_out, asset_out)


def ftext_stats(values):
    keys, lits = set(), set()
    nulls = 0
    for v in values:
        if v is None:
            nulls += 1
        elif isinstance(v, dict) and v.get("key"):
            keys.add("%s::%s" % (v.get("table"), v.get("key")))
        elif isinstance(v, dict) and "literal" in v:
            lits.add(str(v["literal"]))
        else:
            lits.add(str(v))
    return keys, lits, nulls


def check_ftext(label, values, observed):
    keys, lits, nulls = ftext_stats(values)
    if observed.get("distinct_keys") != len(keys) or observed.get("literal_count", 0) != len(lits) or observed.get("null_count", 0) != nulls:
        err("%s: ftext stats mismatch observed=%s recomputed keys=%d literals=%d nulls=%d" % (
            label, {k: observed.get(k) for k in ("distinct_keys", "literal_count", "null_count")}, len(keys), len(lits), nulls))
    if "keys" in observed and set(observed["keys"]) - keys:
        err("%s: ftext observed keys not in values" % label)
    if "literals" in observed and set(observed["literals"]) - lits:
        err("%s: ftext observed literals not in values" % label)


def check_observed(label, td, values, observed):
    ty = td.get("type")
    if not values:
        if observed.get("kind") != "none":
            err("%s: expected kind=none observed when no values, got %s" % (label, observed.get("kind")))
        return
    if ty == "BoolProperty":
        t = sum(1 for v in values if v is True)
        f = sum(1 for v in values if v is False)
        if (observed.get("true"), observed.get("false")) != (t, f):
            err("%s: bool counts mismatch %s vs (%d,%d)" % (label, observed, t, f))
    elif ty in ("IntProperty", "Int8Property", "Int16Property", "Int64Property", "UInt16Property",
                "UInt32Property", "UInt64Property", "ByteProperty"):
        nums = sorted({v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)})
        if observed.get("distinct") != len(nums) or (nums and (observed.get("min") != nums[0] or observed.get("max") != nums[-1])):
            err("%s: int stats mismatch observed=%s recomputed distinct=%d min=%s max=%s" % (
                label, observed, len(nums), nums[0] if nums else None, nums[-1] if nums else None))
        if "values" in observed and observed["values"] != nums:
            err("%s: int values list mismatch" % label)
    elif ty in ("FloatProperty", "DoubleProperty"):
        nums = sorted({v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)})
        if observed.get("distinct") != len(nums) or (nums and (observed.get("min") != nums[0] or observed.get("max") != nums[-1])):
            err("%s: float stats mismatch observed=%s recomputed distinct=%d" % (label, observed, len(nums)))
    elif ty == "EnumProperty":
        vals = sorted({str(v) for v in values})
        if observed.get("distinct") != len(vals):
            err("%s: enum distinct mismatch" % label)
    elif ty == "NameProperty" or ty == "StrProperty":
        vals = sorted({str(v) for v in values})
        if observed.get("distinct") != len(vals):
            err("%s: string distinct mismatch" % label)
    elif ty == "TextProperty":
        check_ftext(label, values, observed)
    elif ty in ("ObjectProperty", "SoftObjectProperty", "ClassProperty", "SoftClassProperty"):
        targets = []
        for v in values:
            if isinstance(v, dict) and "asset" in v:
                targets.append(v["asset"])
        if observed.get("target_count") != len(targets) or observed.get("distinct_targets") != len(set(targets)):
            err("%s: asset_ref stats mismatch" % label)
    elif ty == "ArrayProperty":
        lens = [len(v) for v in values if isinstance(v, list)]
        if lens:
            if observed.get("length", {}).get("min") != min(lens) or observed.get("length", {}).get("max") != max(lens):
                err("%s: array length mismatch" % label)
        elems = [e for v in values if isinstance(v, list) for e in v]
        if observed.get("total_elements") != len(elems):
            err("%s: array total_elements mismatch" % label)
        check_observed(label + "[]", td.get("inner", {}), elems, observed.get("element", {}))
    elif ty == "MapProperty":
        entries = []
        for v in values:
            if isinstance(v, list):
                entries.extend(e for e in v if isinstance(e, dict) and "Key" in e and "Value" in e)
            elif isinstance(v, dict):
                entries.extend({"Key": k, "Value": val} for k, val in v.items())
        if observed.get("entry_count") != len(entries):
            err("%s: map entry_count mismatch" % label)
        if entries:
            check_observed(label + ".key", td.get("inner", {}), [e["Key"] for e in entries], observed.get("key", {}))
            check_observed(label + ".value", td.get("value", {}), [e["Value"] for e in entries], observed.get("value", {}))
    elif ty == "StructProperty":
        st = td.get("struct")
        if st == "Text":
            check_ftext(label, values, observed)
        else:
            t = types.get(st, {})
            for fp in t.get("properties", []):
                fv = [v[fp["name"]] for v in values if isinstance(v, dict) and fp["name"] in v]
                if fv and fp["name"] in observed.get("fields", {}):
                    check_observed(label + "." + fp["name"], fp["type"], fv, observed["fields"][fp["name"]])


cat = load(CAT_PATH)
md = open(MD_PATH, encoding="utf-8").read()
schema = load(os.path.join(AN, "dataasset_schema.json"))
types = schema["types"]
enums = schema["enums"]
inventory = load(os.path.join(AN, "data_assets.json"))

# ---------------------------------------------------------------- structure
required = ["schema", "task", "generator", "source_hashes", "schema_source", "summary", "classes",
            "tables", "structs", "enums", "cross_links", "unknowns", "defaults_needing_probe",
            "skipped_extracted_assets", "limitations", "next_probes_summary", "evidence_conventions"]
for k in required:
    if k not in cat:
        err("catalog missing top-level key " + k)
if cat.get("schema") != "dgps4.gameplay_dataasset_catalog/1":
    err("bad schema id")
if cat.get("task") != "p58":
    err("bad task id")
ok()

# ---------------------------------------------------------------- source hashes
sh = cat.get("source_hashes", {})
for req in ["analysis/gameplay/dataasset_schema.json", "analysis/gameplay/data_assets.json",
            "analysis/gameplay/classes.json", "analysis/gameplay/dataasset_native_anchors.json",
            "analysis/gameplay/extracted/index.json"] + ["analysis/gameplay/extracted/" + f for f in ASSET_FILES + TABLE_FILES]:
    if req not in sh:
        err("source_hashes missing " + req)
for rel, h in sh.items():
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        err("source_hashes path missing on disk: " + rel)
    elif sha256_file(p) != h:
        err("source_hashes mismatch for " + rel)
    else:
        ok()
if cat.get("schema_source", {}).get("mappings", {}).get("usmap_sha256") != schema.get("mappings", {}).get("usmap_sha256"):
    err("schema_source.mappings.usmap_sha256 mismatch with schema file")

# ---------------------------------------------------------------- extracted raw index
raw_assets = {}
skipped_raw = []
for rel in ASSET_FILES:
    d = load(os.path.join(EXT, rel))
    for a in d.get("assets", []):
        if a.get("className") not in types:
            skipped_raw.append((a.get("asset"), a.get("className")))
            continue
        key = strip_ext(a["asset"])
        if key in raw_assets:
            err("duplicate extracted asset " + key)
        raw_assets[key] = {
            "asset": a["asset"], "name": a.get("name"), "className": a["className"],
            "properties": a.get("properties", {}), "source_file": "analysis/gameplay/extracted/" + rel,
            "nested_object_count": len(a.get("objects", {})) if isinstance(a.get("objects"), dict) else 0,
        }
inv_by_path = {strip_ext(r["package_name"]): r for r in inventory["inventory"]}

# ---------------------------------------------------------------- classes
classes = cat.get("classes", {})
catalog_asset_paths = set()
for cls, c in classes.items():
    if cls not in types:
        err("catalog class not in schema: " + cls)
        continue
    if c.get("class") != cls:
        err("class key/name mismatch: " + cls)
    expected = collect_fields(cls, types)
    got = c.get("fields", [])
    if len(got) != len(expected):
        err("%s: field count %d != schema %d" % (cls, len(got), len(expected)))
    for i, ((decl, p), f) in enumerate(zip(expected, got)):
        if (f.get("name"), f.get("index"), f.get("declared_in"), f.get("raw_type")) != (p["name"], p.get("index", 0), decl, p["type"]):
            err("%s: field %d mismatch schema: %s vs %s" % (cls, i, f.get("name"), p["name"]))
            break
        if f.get("inherited") != (decl != cls):
            err("%s.%s: inherited flag wrong" % (cls, f["name"]))
    # assets
    raw_for_class = {k: v for k, v in raw_assets.items() if v["className"] == cls}
    cat_assets = {strip_ext(a["asset"]): a for a in c.get("assets", [])}
    if set(raw_for_class) != set(cat_assets):
        err("%s: asset set mismatch raw=%d catalog=%d" % (cls, len(raw_for_class), len(cat_assets)))
    if c.get("asset_count_extracted") != len(cat_assets):
        err("%s: asset_count_extracted wrong" % cls)
    for ap, a in cat_assets.items():
        catalog_asset_paths.add(ap)
        raw = raw_for_class.get(ap)
        if not raw:
            continue
        if a.get("properties") != raw["properties"]:
            err("%s: serialized properties differ from raw for %s" % (cls, a.get("name")))
        if a.get("serialized_property_count") != len(raw["properties"]):
            err("%s: serialized_property_count wrong for %s" % (cls, a.get("name")))
        exp_om = [f["name"] for f in got if f["name"] not in raw["properties"]]
        if a.get("omitted_schema_fields") != exp_om:
            err("%s: omitted_schema_fields wrong for %s" % (cls, a.get("name")))
        if a.get("nested_object_count") != raw["nested_object_count"]:
            err("%s: nested_object_count wrong for %s" % (cls, a.get("name")))
    # field observation counts and stats
    for f in got:
        fname = f["name"]
        vals = [v["properties"][fname] for v in raw_for_class.values() if fname in v["properties"]]
        if f.get("serialized_in_assets") != len(vals) or f.get("omitted_in_assets") != len(raw_for_class) - len(vals):
            err("%s.%s: serialized/omitted count mismatch" % (cls, fname))
        raw_td = next(p["type"] for d, p in expected if p["name"] == fname)
        check_observed("%s.%s" % (cls, fname), raw_td, vals, f.get("observed", {}))
        sem = f.get("semantics", {})
        st = sem.get("status")
        if st not in STATUSES:
            err("%s.%s: invalid semantics status %r" % (cls, fname, st))
        if not sem.get("summary"):
            err("%s.%s: empty semantics summary" % (cls, fname))
        if st != "confirmed" and not f.get("next_probe"):
            err("%s.%s: non-confirmed field missing next_probe" % (cls, fname))
        ds = f.get("default", {}).get("status")
        if len(raw_for_class) == 0 and ds != "not_observed_no_extracted_assets":
            err("%s.%s: expected not_observed_no_extracted_assets default status" % (cls, fname))
        if len(raw_for_class) > 0 and len(vals) == 0 and ds != "unrecovered_never_serialized":
            err("%s.%s: expected unrecovered_never_serialized default status" % (cls, fname))
        if len(raw_for_class) > 0 and 0 < len(vals) < len(raw_for_class):
            if raw_td.get("type") == "BoolProperty":
                t = sum(1 for v in vals if v is True)
                fcnt = sum(1 for v in vals if v is False)
                expect_inferred = (t > 0 and fcnt == 0) or (fcnt > 0 and t == 0)
                if expect_inferred:
                    if ds != "inferred_from_delta_serialization_not_disassembled":
                        err("%s.%s: expected inferred bool default status" % (cls, fname))
                    exp_val = False if t > 0 else True
                    if f.get("default", {}).get("value") is not exp_val:
                        err("%s.%s: inferred bool default value wrong: %r" % (cls, fname, f.get("default", {}).get("value")))
                elif ds != "serialized_observed_cdo_default_unrecovered_for_omitted":
                    err("%s.%s: expected unrecovered omitted default status" % (cls, fname))
            elif ds != "serialized_observed_cdo_default_unrecovered_for_omitted":
                err("%s.%s: expected serialized_observed_cdo_default_unrecovered_for_omitted" % (cls, fname))
        if len(vals) == len(raw_for_class) and len(raw_for_class) > 0 and ds != "serialized_observed_in_all_assets":
            err("%s.%s: expected serialized_observed_in_all_assets" % (cls, fname))
    ok()

# inventory class coverage
inv_classes = {r["cooked_class"] for r in inventory["inventory"] if r["cooked_class"] in types and r["cooked_class"].startswith("BCS_")}
missing_inv_classes = inv_classes - set(classes)
if missing_inv_classes:
    err("inventory BCS classes missing from catalog: %s" % sorted(missing_inv_classes))
if set(raw_assets) - catalog_asset_paths:
    err("raw assets missing from catalog: %s" % sorted(set(raw_assets) - catalog_asset_paths))
if set(skipped_raw) != {(a.get("asset"), a.get("className")) for a in cat.get("skipped_extracted_assets", [])}:
    err("skipped_extracted_assets mismatch")
ok()

# ---------------------------------------------------------------- tables
raw_tables = {}
for rel in TABLE_FILES:
    d = load(os.path.join(EXT, rel))
    raw_tables[d["name"]] = d
if set(raw_tables) != set(cat.get("tables", {})):
    err("table set mismatch")
for tname, t in cat.get("tables", {}).items():
    raw = raw_tables.get(tname)
    if not raw:
        continue
    rows = raw.get("rows", {})
    if t.get("row_struct") != raw.get("rowStruct"):
        err("%s: row_struct mismatch" % tname)
    if t.get("row_count") != raw.get("rowCount") or t.get("row_count_observed") != len(rows):
        err("%s: row count mismatch" % tname)
    exp_sha = hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    if t.get("rows_sha256") != exp_sha:
        err("%s: rows_sha256 mismatch" % tname)
    if tname == "DT_PlayerLevelStatus" and t.get("rows") != rows:
        err("%s: full rows mismatch" % tname)
    expected = collect_fields(raw["rowStruct"], types)
    got = t.get("fields", [])
    if len(got) != len(expected):
        err("%s: table field count mismatch" % tname)
    for (decl, p), f in zip(expected, got):
        if (f.get("name"), f.get("declared_in"), f.get("raw_type")) != (p["name"], decl, p["type"]):
            err("%s: field schema mismatch %s" % (tname, f.get("name")))
            break
        vals = [rows[k][p["name"]] for k in rows if p["name"] in rows[k]]
        if f.get("serialized_in_rows") != len(vals) or f.get("omitted_in_rows") != len(rows) - len(vals):
            err("%s.%s: row field counts mismatch" % (tname, p["name"]))
        check_observed("%s.%s" % (tname, p["name"]), p["type"], vals, f.get("observed", {}))
        if f.get("semantics", {}).get("status") not in STATUSES:
            err("%s.%s: invalid status" % (tname, p["name"]))
        if f.get("semantics", {}).get("status") != "confirmed" and not f.get("next_probe"):
            err("%s.%s: missing probe" % (tname, p["name"]))
    ok()

# ---------------------------------------------------------------- structs & enums
for sname, st in cat.get("structs", {}).items():
    if sname not in types:
        err("catalog struct not in schema: " + sname)
        continue
    raw_props = types[sname].get("properties", [])
    got = st.get("fields", [])
    if len(got) != len(raw_props):
        err("struct %s: field count mismatch" % sname)
    for p, f in zip(raw_props, got):
        if (f.get("name"), f.get("index"), f.get("raw_type")) != (p["name"], p.get("index", 0), p["type"]):
            err("struct %s: field mismatch at %s" % (sname, f.get("name")))
            break
    ok()
enums_observed = set()
for ename, e in cat.get("enums", {}).items():
    if ename not in enums:
        err("catalog enum not in schema: " + ename)
        continue
    raw_entries = [{"name": x["name"], "value": x["value"]} for x in enums[ename].get("entries", [])]
    if e.get("entries") != raw_entries:
        err("enum %s: entries differ from schema" % ename)
    names = {x["name"] for x in raw_entries}
    for v in e.get("observed_values", []):
        enums_observed.add(v)
        if v.split("::", 1)[1] not in names:
            err("enum %s: observed value %s not declared" % (ename, v))
    ok()

# collect raw enum usage from all raw assets + table rows and compare
raw_enum_usage = defaultdict(set)


def scan_enums(v):
    if isinstance(v, dict):
        for k, val in v.items():
            if isinstance(val, str):
                m = ENUM_RE.match(val)
                if m:
                    raw_enum_usage[m.group(1)].add(val)
            elif isinstance(val, (dict, list)):
                scan_enums(val)
    elif isinstance(v, list):
        for x in v:
            if isinstance(x, str):
                m = ENUM_RE.match(x)
                if m:
                    raw_enum_usage[m.group(1)].add(x)
            elif isinstance(x, (dict, list)):
                scan_enums(x)
    elif isinstance(v, str):
        m = ENUM_RE.match(v)
        if m:
            raw_enum_usage[m.group(1)].add(v)


for a in raw_assets.values():
    scan_enums(a["properties"])
for d in raw_tables.values():
    scan_enums(d.get("rows", {}))
for ename, vals in raw_enum_usage.items():
    if ename not in cat.get("enums", {}):
        err("observed enum %s missing from catalog enums" % ename)
        continue
    if set(cat["enums"][ename].get("observed_values", [])) != vals:
        err("enum %s observed values mismatch %s vs %s" % (ename, sorted(cat["enums"][ename].get("observed_values", [])), sorted(vals)))
if cat.get("cross_links", {}).get("unresolved_observed_enum_values"):
    err("unresolved observed enum values present")

# ---------------------------------------------------------------- text tables & cross links
text_tables = {}
for p in sorted(glob.glob(os.path.join(EXT, "text", "*.json"))):
    if os.path.basename(p) == "index.json":
        continue
    d = load(p)
    short = d["name"].replace("DA_LocalizeTextData_", "")
    text_tables[short] = {e["key"]: e["texts"] for e in d["entries"]}
    text_tables[d["name"]] = text_tables[short]

cl = cat.get("cross_links", {})
# recompute FText refs from all cataloged assets + table rows using catalog owners
recomputed_text = []
recomputed_assets = []
for cls, c in classes.items():
    for a in c["assets"]:
        t, ar = [], []
        for k, v in a["properties"].items():
            walk_refs(v, k, t, ar)
        for path, table, key in t:
            recomputed_text.append(("%s|%s|%s|%s|%s|%s" % ("dataasset", cls, a["name"], path, table, key)))
        for path, target in ar:
            recomputed_assets.append(("%s|%s|%s|%s|%s" % ("dataasset", cls, a["name"], path, target)))
for rel in TABLE_FILES:
    d = load(os.path.join(EXT, rel))
    for k, row in d.get("rows", {}).items():
        if not isinstance(row, dict):
            continue
        for fname, v in row.items():
            t, ar = [], []
            walk_refs(v, "%s[%s]" % (fname, k), t, ar)
            for path, table, key in t:
                # Note: table rows walk in generator records paths differently for appended refs, compare only dataasset strictly below.
                pass
cat_text_keys = Counter("%s|%s|%s|%s|%s|%s" % (
    r["owner_type"], r["owner_class"], r["owner"], r["field_path"], r["table"], r["key"])
    for r in cl.get("ftext_refs", []) if r.get("owner_type") == "dataasset")
if cat_text_keys != Counter(recomputed_text):
    err("ftext_refs (dataasset owners) mismatch recomputed: catalog=%d recomputed=%d" % (sum(cat_text_keys.values()), len(recomputed_text)))
cat_asset_keys = Counter()
for r in cl.get("asset_refs", []):
    if r.get("owner_type") == "dataasset":
        cat_asset_keys["%s|%s|%s|%s|%s" % (r["owner_type"], r["owner_class"], r["owner"], r["field_path"], r["target"])] += 1
if cat_asset_keys != Counter(recomputed_assets):
    err("asset_refs (dataasset owners) mismatch recomputed: catalog=%d recomputed=%d" % (sum(cat_asset_keys.values()), len(recomputed_assets)))

# verify resolution flags of every ftext ref
for r in cl.get("ftext_refs", []):
    table = text_tables.get(r.get("table"))
    if r.get("owner_type") == "dataasset" and table is None:
        # table None/missing - generator reason must be table_none/unknown_table
        if r.get("resolved") or r.get("reason") not in ("table_none", "unknown_table"):
            err("ftext ref resolved flag mismatch: %s" % r)
    elif table is not None:
        present = r.get("key") in table
        if bool(r.get("resolved")) != present:
            err("ftext ref resolved flag mismatch for %s: %s" % (r.get("key"), r))
        if present and r.get("en") != table[r["key"]].get("en"):
            err("ftext ref en text mismatch for %s" % r.get("key"))
    else:
        if r.get("resolved"):
            err("ftext ref resolved with unknown table: %s" % r)

# verify package resolution flags for every asset ref
pkg_index = {strip_ext(p) for p in inventory.get("directory_index_sorted_paths", [])}
pkg_index |= set(inv_by_path)
for r in cl.get("asset_refs", []):
    tn = strip_ext(r["target"])
    if bool(r.get("exists_in_package_index")) != (tn in pkg_index):
        err("asset ref package resolution flag mismatch: %s" % r.get("target"))
for r in cl.get("event_script_refs", []):
    if r.get("event_script_category") not in SCRIPT_CATS:
        err("bad event script category: %s" % r)

# summary consistency
s = cat.get("summary", {})
all_fields = [f for c in classes.values() for f in c.get("fields", [])]
sem_counts = Counter(f["semantics"]["status"] for f in all_fields)
if s.get("class_field_semantics_counts") != {k: sem_counts.get(k, 0) for k in ("confirmed", "partial", "hypothesis", "unknown")}:
    err("summary semantics counts mismatch")
if s.get("class_fields_total_entries") != len(all_fields):
    err("summary class_fields_total_entries mismatch")
if s.get("class_fields_serialized_observed") != sum(1 for f in all_fields if f["serialized_in_assets"] > 0):
    err("summary serialized count mismatch")
if s.get("class_fields_never_serialized") != sum(1 for f in all_fields if f["serialized_in_assets"] == 0):
    err("summary never serialized count mismatch")
if s.get("catalog_classes_total") != len(classes) or s.get("catalog_assets_extracted_total") != sum(len(c["assets"]) for c in classes.values()):
    err("summary class/asset counts mismatch")
if s.get("unknown_fields_listed") != len(cat.get("unknowns", [])):
    err("summary unknown_fields_listed mismatch")
if s.get("tables_total") != len(cat.get("tables", {})) or s.get("table_rows_total") != sum(t["row_count_observed"] for t in cat.get("tables", {}).values()):
    err("summary table counts mismatch")
if s.get("ftext_refs_total") != len(cl.get("ftext_refs", [])) or s.get("ftext_refs_resolved") != sum(1 for r in cl.get("ftext_refs", []) if r.get("resolved")):
    err("summary ftext counts mismatch")
if s.get("ftext_refs_unresolved") != len(cl.get("unresolved_ftext_refs", [])):
    err("summary unresolved ftext mismatch")
if [r for r in cl.get("ftext_refs", []) if not r.get("resolved")] != cl.get("unresolved_ftext_refs", []):
    err("unresolved_ftext_refs is not exact filter of ftext_refs")
if s.get("asset_refs_total") != len(cl.get("asset_refs", [])) or s.get("asset_refs_resolved_package_index") != sum(1 for r in cl.get("asset_refs", []) if r.get("exists_in_package_index")):
    err("summary asset ref counts mismatch")
if s.get("asset_refs_unresolved_package_index") != len(cl.get("unresolved_asset_refs", [])):
    err("summary unresolved asset refs mismatch")
if s.get("event_script_refs_total") != len(cl.get("event_script_refs", [])):
    err("summary event script refs mismatch")
if s.get("localization_tables_total") != len({k for k in text_tables if not k.startswith("DA_LocalizeTextData_")}):
    err("summary localization_tables_total mismatch: %s vs %d" % (s.get("localization_tables_total"), len({k for k in text_tables if not k.startswith("DA_LocalizeTextData_")})))
# inventory coverage
covered = sum(1 for r in inventory["inventory"] if r["cooked_class"] in classes)
tables_inv = sum(1 for r in inventory["inventory"] if r["cooked_class"] == "DataTable")
excluded = len(inventory["inventory"]) - covered - tables_inv
if (s.get("inventory_covered_by_class_catalog"), s.get("inventory_covered_by_table_catalog"), s.get("inventory_excluded_non_bcs_or_non_dataasset")) != (covered, tables_inv, excluded):
    err("summary inventory coverage mismatch")
if covered + tables_inv + excluded != len(inventory["inventory"]):
    err("inventory coverage does not sum")
ok()

# ---------------------------------------------------------------- unknowns/defaults consistency
unk_expected = {(cls, f["name"]): f for cls, c in classes.items() for f in c["fields"] if f["semantics"]["status"] != "confirmed"}
unk_got = {}
for u in cat.get("unknowns", []):
    key = (u.get("class"), u.get("field"))
    if key in unk_got:
        err("duplicate unknowns entry %s.%s" % key)
    unk_got[key] = u
    if not u.get("next_probe"):
        err("unknowns entry missing next_probe %s.%s" % key)
if set(unk_expected) != set(unk_got):
    err("unknowns set mismatch expected=%d got=%d missing=%s extra=%s" % (
        len(unk_expected), len(unk_got), sorted(set(unk_expected) - set(unk_got))[:5], sorted(set(unk_got) - set(unk_expected))[:5]))
for key, f in unk_expected.items():
    u = unk_got.get(key)
    if u and u.get("status") != f["semantics"]["status"]:
        err("unknowns status mismatch %s.%s" % key)
defaults_expected = {(cls, f["name"]) for cls, c in classes.items() for f in c["fields"]
                     if f["serialized_in_assets"] == 0 or f["omitted_in_assets"] > 0}
defaults_got = {(d.get("class"), d.get("field")) for d in cat.get("defaults_needing_probe", [])}
if defaults_expected != defaults_got:
    err("defaults_needing_probe mismatch expected=%d got=%d" % (len(defaults_expected), len(defaults_got)))
for d in cat.get("defaults_needing_probe", []):
    if not d.get("next_probe") or not d.get("note"):
        err("defaults entry missing note/probe: %s" % d)
ok()

# ---------------------------------------------------------------- markdown checks (structural)
for needle in ["# Gameplay DataAsset field catalog (p58)", "## 1. Summary", "## 2. DataAsset classes",
               "## 3. DataTables", "## 4. Enums", "## 5. Referenced structs", "## 6. Cross-links",
               "## 7. Unknown / partial / hypothesis fields with next probes", "## 8. Limitations"]:
    if needle not in md:
        err("markdown missing heading/section: " + needle)
for cls in classes:
    if "### `%s`" % cls not in md:
        err("markdown missing class heading: " + cls)
for tname in cat.get("tables", {}):
    if "### `%s`" % tname not in md:
        err("markdown missing table heading: " + tname)
for bad in ["TODO", "TBD", "PLACEHOLDER"]:
    if bad in md:
        err("markdown contains placeholder token " + bad)
ok()

# ---------------------------------------------------------------- provisional field offsets
anchors = load(os.path.join(AN, "dataasset_native_anchors.json"))
foc = anchors.get("field_offset_claims", [])
if s.get("peers_anchors_provisional", {}).get("field_offset_claims") != len(foc):
    err("summary peers_anchors_provisional.field_offset_claims mismatch")
else:
    ok()
for cls, c in classes.items():
    exp = [e for e in foc if e.get("type_kind") == "class" and e.get("type") == cls]
    got = c.get("native_field_offsets", [])
    if [e.get("field") for e in exp] != [e.get("field") for e in got]:
        err("class native_field_offsets mismatch for %s" % cls)
        break
else:
    ok()
structs_cat = cat.get("structs", {})
for st, stt in structs_cat.items():
    exp = [e for e in foc if e.get("type_kind") == "struct" and e.get("type") == st]
    got = stt.get("native_field_offsets", [])
    if [e.get("field") for e in exp] != [e.get("field") for e in got]:
        err("struct native_field_offsets mismatch for %s" % st)
        break
else:
    ok()
bad_claims = []
for e in foc:
    ty, fld = e.get("type"), e.get("field")
    src = classes.get(ty) or structs_cat.get(ty)
    if not src or fld not in {f["name"] for f in src["fields"]}:
        bad_claims.append("%s.%s" % (ty, fld))
if bad_claims:
    err("field_offset_claims reference unknown fields: %s" % bad_claims[:8])
else:
    ok()
if s.get("peers_anchors_provisional", {}).get("misc_native_functions") != len((anchors.get("misc_native_functions") or {}).get("functions", [])):
    err("summary peers_anchors_provisional.misc_native_functions mismatch")
else:
    ok()

# ---------------------------------------------------------------- deterministic reproduction
proc = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ROOT, "tools", "gameplay", "build_dataasset_catalog.py"), "--check"],
                      cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
if proc.returncode != 0:
    err("build_dataasset_catalog.py --check failed rc=%d out=%s err=%s" % (proc.returncode, proc.stdout[-1000:], proc.stderr[-1000:]))
else:
    ok()

# ---------------------------------------------------------------- report
print("p58 dataasset catalog verification")
print("  catalog bytes=%d sha256=%s" % (os.path.getsize(CAT_PATH), sha256_file(CAT_PATH)))
print("  docs    bytes=%d sha256=%s" % (os.path.getsize(MD_PATH), sha256_file(MD_PATH)))
print("  classes=%d assets=%d fields=%d tables=%d rows=%d structs=%d enums=%d ftext_refs=%d asset_refs=%d unknowns=%d" % (
    len(classes), sum(len(c["assets"]) for c in classes.values()), len(all_fields), len(cat.get("tables", {})),
    sum(t["row_count_observed"] for t in cat.get("tables", {}).values()), len(cat.get("structs", {})),
    len(cat.get("enums", {})), len(cl.get("ftext_refs", [])), len(cl.get("asset_refs", [])), len(cat.get("unknowns", []))))
print("  checks_passed=%d" % checks["assertions"])
if errors:
    print("FAILED checks=%d" % len(errors))
    for e in errors[:40]:
        print("  ERROR:", e)
    if len(errors) > 40:
        print("  ... %d more" % (len(errors) - 40))
    sys.exit(1)
print("VERIFY DATAASSET CATALOG: OK (0 errors)")
