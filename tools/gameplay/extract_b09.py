#!/usr/bin/env python3
"""Deterministic extraction for task b09 (bar / drink / skill-item rule research).

Reads the original UE5 IoStore container directly (.utoc/.ucas + Oodle DLL),
parses Zen packages / unversioned property headers / localization tables, and
joins resolved import metadata produced by the companion CUE4Parse helper
(tools/gameplay/cue_meta_dump).  Emits analysis/gameplay/skill_items.json.

This script does not read or reference any iOS-port artifact.

Example (paths are local to the fleet agents; originals are never committed):

  dotnet run --project tools/gameplay/cue_meta_dump/cue_meta_dump.csproj -- \
      "C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks" \
      "meta_clean.json" "meta_targets.txt"

  python tools/gameplay/extract_b09.py \
      --paks "C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks" \
      --oodle "<path>/oodle-data-shared.dll" \
      --meta meta_clean.json \
      --out analysis/gameplay/skill_items.json

The meta_targets.txt file is the list of asset basenames to resolve; see
tools/gameplay/README.md for the exact list and provenance of the Oodle DLL.
"""
from __future__ import annotations

import argparse
import collections
import ctypes
import hashlib
import json
import os
import re
import struct
import sys

# ---------------------------------------------------------------------------
# IoStore (.utoc/.ucas) reader
# ---------------------------------------------------------------------------

class IoStore:
    def __init__(self, paks_dir, base="PUKEY_GODDESS_SHOT_TRICK-Windows"):
        self.dir = paks_dir
        self.toc_path = os.path.join(paks_dir, base + ".utoc")
        self.cas_path = os.path.join(paks_dir, base + ".ucas")
        with open(self.toc_path, "rb") as f:
            d = f.read()
        self.d = d
        assert d[:16] == b"-==--==--==--==-", "unexpected utoc magic"
        self.version = d[16]
        (self.header_size, self.entry_count, self.block_count, self.block_entry_size,
         self.method_count, self.method_name_len, self.block_size, self.dir_index_size,
         self.partition_count) = struct.unpack_from("<9I", d, 20)
        pos = self.header_size
        self.ids = []
        for i in range(self.entry_count):
            b = d[pos + i * 12: pos + (i + 1) * 12]
            self.ids.append((int.from_bytes(b[0:8], "little"), int.from_bytes(b[8:10], "little"), b[11]))
        pos += self.entry_count * 12
        self.offs = []
        for i in range(self.entry_count):
            b = d[pos + i * 10: pos + (i + 1) * 10]
            self.offs.append((int.from_bytes(b[0:5], "big"), int.from_bytes(b[5:10], "big")))
        pos += self.entry_count * 10
        seeds_count = struct.unpack_from("<I", d, 84)[0]
        overflow_count = struct.unpack_from("<I", d, 96)[0]
        self.seeds = list(struct.unpack_from("<%di" % seeds_count, d, pos)) if seeds_count else []
        pos += seeds_count * 4
        self.overflow = list(struct.unpack_from("<%di" % overflow_count, d, pos)) if overflow_count else []
        pos += overflow_count * 4
        self.blocks = []
        for i in range(self.block_count):
            b = d[pos + i * 12: pos + (i + 1) * 12]
            self.blocks.append((int.from_bytes(b[0:5], "little"),
                                int.from_bytes(b[5:8], "little"),
                                int.from_bytes(b[8:11], "little"),
                                b[11]))
        pos += self.block_count * 12
        names = d[pos: pos + self.method_count * self.method_name_len]
        self.methods = ["None"] + [
            names[i * self.method_name_len:(i + 1) * self.method_name_len].split(b"\0")[0].decode()
            for i in range(self.method_count)
        ]
        pos += self.method_count * self.method_name_len
        self.dir_index_offset = pos
        self.dirs = []
        self.files = []
        self.strings = []
        self._parse_dir_index()
        pos += self.dir_index_size
        self.meta_offset = pos
        self.metas = []
        for i in range(self.entry_count):
            b = d[pos + i * 24: pos + (i + 1) * 24]
            self.metas.append((b[:20].hex(), b[20]))
        self._path_cache = None

    def _rstr(self, pos):
        d = self.d
        n = struct.unpack_from("<i", d, pos)[0]
        pos += 4
        if n < 0:
            n = -n
            s = d[pos:pos + n * 2 - 2].decode("utf-16le", "replace")
            return s, pos + n * 2
        s = d[pos:pos + n - 1].decode("utf8", "replace")
        return s, pos + n

    def _parse_dir_index(self):
        d = self.d
        pos = self.dir_index_offset
        self.mount, pos = self._rstr(pos)
        ndirs, = struct.unpack_from("<I", d, pos); pos += 4
        self.dirs = [struct.unpack_from("<4i", d, pos + i * 16) for i in range(ndirs)]
        pos += ndirs * 16
        nfiles, = struct.unpack_from("<I", d, pos); pos += 4
        self.files = [struct.unpack_from("<3i", d, pos + i * 12) for i in range(nfiles)]
        pos += nfiles * 12
        nstr, = struct.unpack_from("<I", d, pos); pos += 4
        for _ in range(nstr):
            s, pos = self._rstr(pos)
            self.strings.append(s)
        assert pos == self.dir_index_offset + self.dir_index_size, "directory index size mismatch"

    def walk_paths(self):
        if self._path_cache is not None:
            return self._path_cache
        paths = {}
        stack = [(0, "")]
        while stack:
            di, prefix = stack.pop()
            name_i, firstchild, nextsib, firstfile = self.dirs[di]
            cur = prefix
            if name_i >= 0:
                cur = prefix + ("/" if prefix else "") + self.strings[name_i]
            fi = firstfile
            while fi != -1:
                ni, nextfile, ud = self.files[fi]
                fname = self.strings[ni]
                full = (cur + "/" if cur else "") + fname
                paths[ud] = full
                fi = nextfile
            children = []
            ci = firstchild
            while ci != -1:
                children.append((ci, cur))
                ci = self.dirs[ci][2]
            stack.extend(reversed(children))
        self._path_cache = paths
        return paths


class IoStoreX:
    def __init__(self, paks, oodle_dll):
        self.io = IoStore(paks)
        self.cache = {}
        self.calls = 0
        self.dll = ctypes.CDLL(oodle_dll)
        fn = self.dll.OodleLZ_Decompress
        fn.restype = ctypes.c_ssize_t
        fn.argtypes = [ctypes.c_void_p, ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_ssize_t,
                       ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t,
                       ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ssize_t, ctypes.c_int]
        self.fn = fn
        self.f = open(self.io.cas_path, "rb")
        self.paths = self.io.walk_paths()
        self.by_path = {}
        for ud_s, p in self.paths.items():
            self.by_path[p] = int(ud_s)
        self.suffix_map = collections.defaultdict(list)
        for p, ud in self.by_path.items():
            self.suffix_map[os.path.basename(p)].append((p, ud))

    def find_file(self, basename):
        hits = self.suffix_map.get(basename, [])
        if len(hits) != 1:
            raise KeyError("expected exactly one match for %s, got %d" % (basename, len(hits)))
        return hits[0][1]

    def block(self, bi):
        d = self.cache.get(bi)
        if d is not None:
            return d
        o, cs, us, m = self.io.blocks[bi]
        self.f.seek(o)
        comp = self.f.read(cs)
        if m == 0:
            data = comp
        else:
            out = ctypes.create_string_buffer(us)
            r = self.fn(comp, cs, out, us, 1, 0, 0, None, 0, None, None, None, 0, 3)
            if r != us:
                raise RuntimeError("oodle fail block %d: %d != %d" % (bi, r, us))
            data = out.raw
            self.calls += 1
        if len(self.cache) > 600:
            self.cache.clear()
        self.cache[bi] = data
        return data

    def read_chunk(self, ud):
        off, ln = self.io.offs[ud]
        bs = self.io.block_size
        out = bytearray()
        pos = off
        rem = ln
        while rem > 0:
            bi = pos // bs
            inb = pos % bs
            take = min(bs - inb, rem)
            blk = self.block(bi)
            out += blk[inb:inb + take]
            pos += take
            rem -= take
        return bytes(out)

    def read_asset(self, basename):
        return self.read_chunk(self.find_file(basename))


# ---------------------------------------------------------------------------
# Zen package + unversioned property header parser
# ---------------------------------------------------------------------------

def _parse_mapped(b, o):
    a, e = struct.unpack_from("<II", b, o)
    return (a & 0x3FFFFFFF, a >> 30, e)


def parse_zen(data):
    if len(data) < 60:
        raise ValueError("short package")
    vals = struct.unpack_from("<15I", data, 0)
    keys = ["bHasVersioningInfo", "HeaderSize", "NameIndex", "NameExtra", "PackageFlags",
            "CookedHeaderSize", "ImportedPublicExportHashesOffset", "ImportMapOffset",
            "ExportMapOffset", "ExportBundleEntriesOffset", "DependencyBundleHeadersOffset",
            "DependencyBundleEntriesOffset", "ImportedPackageNamesOffset",
            "CellImportMapOffset", "CellExportMapOffset"]
    s = dict(zip(keys, vals))
    pos = 60
    if s["bHasVersioningInfo"] != 0:
        raise ValueError("versioning info present; not handled")
    n_names, n_bytes = struct.unpack_from("<iI", data, pos); pos += 8
    hashver = struct.unpack_from("<Q", data, pos)[0]; pos += 8
    hashes = list(struct.unpack_from("<%dQ" % n_names, data, pos)) if n_names else []
    pos += 8 * n_names
    headers = []
    for i in range(n_names):
        d0, d1 = data[pos + 2 * i], data[pos + 2 * i + 1]
        headers.append((((d0 & 0x7F) << 8) + d1, (d0 & 0x80) != 0))
    pos += 2 * n_names
    names = []
    for ln, wide in headers:
        if wide:
            nstr = data[pos:pos + ln * 2].decode("utf-16le", "replace")
            pos += ln * 2
        else:
            nstr = data[pos:pos + ln].decode("utf-8", "replace")
            pos += ln
        names.append(nstr)
    s["NameMap"] = names
    imp_off, exp_off, bundle_off = s["ImportMapOffset"], s["ExportMapOffset"], s["ExportBundleEntriesOffset"]
    n_imp = (exp_off - imp_off) // 8
    s["imports"] = [struct.unpack_from("<Q", data, imp_off + 8 * i)[0] for i in range(n_imp)]
    n_exp = (s["CellImportMapOffset"] - exp_off) // 72
    exports = []
    for i in range(n_exp):
        o = exp_off + 72 * i
        cook_off, cook_sz = struct.unpack_from("<QQ", data, o)
        name_idx, name_type, name_extra = _parse_mapped(data, o + 16)
        outer, cls, sup, tmpl, pubhash = struct.unpack_from("<5Q", data, o + 24)
        flags, filt = struct.unpack_from("<IB", data, o + 64)
        exports.append(dict(CookedSerialOffset=cook_off, CookedSerialSize=cook_sz,
                            NameIndex=name_idx, NameType=name_type, NameExtra=name_extra,
                            OuterIndex=outer, ClassIndex=cls, SuperIndex=sup, TemplateIndex=tmpl,
                            PublicExportHash=pubhash, ObjectFlags=flags, FilterFlags=filt))
    s["exports"] = exports
    s["payloads"] = []
    for ex in exports:
        a = s["HeaderSize"] + ex["CookedSerialOffset"]
        b = a + ex["CookedSerialSize"]
        s["payloads"].append(data[a:b])
    return s


def parse_unversioned_header(payload, start=0):
    pos = start
    frags = []
    zero_bits = 0
    while True:
        v = struct.unpack_from("<H", payload, pos)[0]; pos += 2
        skip = v & 0x7F
        has_zero = (v & 0x80) != 0
        valnum = (v >> 9) & 0x7F
        is_last = (v & 0x100) != 0
        frags.append(dict(skip=skip, has_zero=has_zero, valnum=valnum, is_last=is_last))
        if has_zero:
            zero_bits += valnum
        if is_last:
            break
        if pos > 400:
            raise ValueError("unversioned header too long")
    zero_mask = None
    if zero_bits > 0:
        if zero_bits <= 8:
            nb = 1
        elif zero_bits <= 16:
            nb = 2
        else:
            nb = ((zero_bits + 31) // 32) * 4
        zm = int.from_bytes(payload[pos:pos + nb], "little")
        pos += nb
        zero_mask = [(zm >> i) & 1 for i in range(zero_bits)]
    idx = 0
    props = []
    zi = 0
    for fr in frags:
        idx += fr["skip"]
        for _ in range(fr["valnum"]):
            if fr["has_zero"]:
                nz = zero_mask[zi] == 0 if zi < len(zero_mask) else True
                zi += 1
            else:
                nz = True
            props.append((idx, nz))
            idx += 1
    return dict(pos=pos, frags=frags, props=props, zero_bits=zero_bits)


# ---------------------------------------------------------------------------
# Small serialization helpers
# ---------------------------------------------------------------------------

def read_fstring(buf, pos):
    n = struct.unpack_from("<i", buf, pos)[0]; pos += 4
    if n == 0:
        return "", pos
    if n < 0:
        nbytes = (-n) * 2
        s = buf[pos:pos + nbytes].decode("utf-16le", "replace"); pos += nbytes
        if s.endswith("\x00"):
            s = s[:-1]
        return s, pos
    s = buf[pos:pos + n].decode("utf-8", "replace"); pos += n
    if s.endswith("\x00"):
        s = s[:-1]
    return s, pos


def sha256_hex(b):
    return hashlib.sha256(b).hexdigest()


def short_class(raw):
    if not raw:
        return None
    m = re.match(r"[A-Za-z0-9_]+'[^']*\.([A-Za-z0-9_]+)'?$", raw)
    if m:
        return m.group(1)
    return raw


def clean_imports(meta_rec):
    out = []
    for imp in meta_rec.get("imports", []):
        if imp.get("kind") == "ResolvedExportObject":
            out.append({
                "index": imp["index"],
                "type": "PackageImport",
                "name": imp.get("name"),
                "class": short_class(imp.get("class")),
                "package": imp.get("package"),
            })
        elif imp.get("kind") == "ResolvedScriptObject":
            out.append({
                "index": imp["index"],
                "type": "ScriptImport",
                "name": imp.get("name"),
                "class": imp.get("class"),
            })
    return out


def import_summary(meta_rec):
    imps = clean_imports(meta_rec)
    pkg = [i for i in imps if i["type"] == "PackageImport"]
    scr = [i for i in imps if i["type"] == "ScriptImport"]
    return pkg, scr


# ---------------------------------------------------------------------------
# Localization table parser
# ---------------------------------------------------------------------------

def parse_localize_package(zen):
    pl = zen["payloads"][0]
    uh = parse_unversioned_header(pl)
    v = pl[uh["pos"]:]
    p = 0
    nlang = struct.unpack_from("<i", v, p)[0]; p += 4
    langs = []
    for _ in range(nlang):
        s, p = read_fstring(v, p)
        langs.append(s)
    nent = struct.unpack_from("<i", v, p)[0]; p += 4
    entries = {}
    for _ in range(nent):
        b0, b1 = v[p], v[p + 1]; p += 2
        key, p = read_fstring(v, p)
        n = struct.unpack_from("<i", v, p)[0]; p += 4
        texts = {}
        for li in range(n):
            s, p = read_fstring(v, p)
            lang = langs[li] if li < len(langs) else "lang_%d" % li
            texts[lang] = s
        entries[key] = {"b0": b0, "b1": b1, "texts": texts}
    trailing = v[p:]
    return {"languages": langs, "entries": entries, "trailing_hex": trailing.hex(),
            "props": uh["props"]}


# ---------------------------------------------------------------------------
# Effect export decoding (schema names still unknown -> labelled candidates)
# ---------------------------------------------------------------------------

def decode_effect_export(pl):
    uh = parse_unversioned_header(pl)
    v = pl[uh["pos"]:]
    nonzero = [p for p, z in uh["props"] if z]
    zero = [p for p, z in uh["props"] if not z]
    rec = {
        "schema_props_nonzero": nonzero,
        "schema_props_zero": zero,
        "value_len": len(v),
        "raw_hex": v.hex(" "),
        "raw_sha256": sha256_hex(v),
    }
    cand = {}
    if len(v) >= 4:
        cand["int32_at_0"] = struct.unpack_from("<i", v, 0)[0]
    if len(v) == 4:
        cand["int32_le"] = struct.unpack_from("<i", v, 0)[0]
    if len(v) == 8:
        cand["int32_at_4"] = struct.unpack_from("<i", v, 4)[0]
        cand["int64_le"] = struct.unpack_from("<q", v, 0)[0]
    if len(v) >= 8:
        f = struct.unpack_from("<f", v, 4)[0]
        # Filter denormal noise when the word at offset 4 is really a small
        # integer (e.g. 01 00 00 00). Real floats observed are 0.0, 2.0, 3.0.
        if f == f and (f == 0.0 or 1e-6 <= abs(f) < 1e9):
            cand["float32_at_4"] = round(f, 6)
    if len(v) > 8:
        rec["remaining_hex_after_8"] = v[8:].hex(" ")
    if cand:
        rec["candidate_values"] = cand
    return rec


# ---------------------------------------------------------------------------
# Main extraction
# ---------------------------------------------------------------------------

DATA_ASSET_PATTERNS = [
    ("drink", re.compile(r"^DA_Drink_\d{4}$")),
    ("skill_v2", re.compile(r"^DA_SkillItemV2_\d{4}$")),
    ("skill_legacy", re.compile(r"^DA_SkillItem_\d{4}$")),
    ("fam_item", re.compile(r"^DA_FamSkillItem_\d{4}$")),
    ("fam_deck", re.compile(r"^DA_FamSkillItem_Deck$")),
    ("fam_cutin", re.compile(r"^DA_FamTrickCutIn$")),
    ("deck_template", re.compile(r"^DA_DeckTemplate\d{2}$")),
    ("key_item", re.compile(r"^DA_KeyItem_\w+$")),
    ("main_rule", re.compile(r"^DA_MainGameRule$")),
]


def classify_asset(name):
    for kind, rx in DATA_ASSET_PATTERNS:
        if rx.match(name):
            return kind
    if name in ("BP_Drink", "BP_DrinkPlacementHandler", "BP_SkillItem", "BP_SkillItemPlacementHandler",
                "SM_DrinkPlane") or name.startswith("BP_DrinkEffect_") or name.startswith("BP_DrinkResultEffect_"):
        return "bar_system"
    if name.startswith("DA_LocalizeTextData_"):
        return "localization"
    if name.startswith("BP_SkillEffect_") or name.startswith("GA_FamSkillEffect_") or name.startswith("GA_SkillEffect_"):
        return "effect_catalog"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paks", required=True)
    ap.add_argument("--oodle", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    io = IoStoreX(args.paks, args.oodle)
    with open(args.meta, encoding="utf-8") as f:
        meta_list = json.load(f)
    meta_by_asset = {}
    for rec in meta_list:
        base = rec["package"].rstrip("/").split("/")[-1]
        meta_by_asset[base] = rec

    def get_meta(name):
        if name not in meta_by_asset:
            raise KeyError("asset missing from CUE4Parse metadata: " + name)
        return meta_by_asset[name]

    def load_zen(name):
        return parse_zen(io.read_asset(name + ".uasset"))

    def main_payload(name):
        z = load_zen(name)
        if len(z["payloads"]) < 1:
            raise ValueError("no exports: " + name)
        return z, z["payloads"][0]

    # ---- localization -----------------------------------------------------
    loc_assets = sorted(n for n in meta_by_asset if n.startswith("DA_LocalizeTextData_"))
    loc_tables = {}
    loc_summary = []
    for asset in loc_assets:
        z = load_zen(asset)
        table = parse_localize_package(z)
        short = asset[len("DA_LocalizeTextData_"):]
        loc_tables[short] = table
        loc_summary.append({
            "table": short,
            "asset": asset,
            "package": get_meta(asset)["package"],
            "entry_count": len(table["entries"]),
            "language_count": len(table["languages"]),
            "trailing_hex": table["trailing_hex"],
        })
    all_languages = loc_tables["Drink"]["languages"] if "Drink" in loc_tables else []
    # Verify every table uses the same language order. Language labels are
    # compared case-insensitively because DA_LocalizeTextData_System spells
    # zh-Hans/zh-Hant/pt-BR with different casing than the other tables.
    language_label_variants = []
    for tname, table in loc_tables.items():
        raw_langs = table["languages"]
        if [x.casefold() for x in raw_langs] != [x.casefold() for x in all_languages]:
            raise ValueError("language order mismatch in " + tname)
        if raw_langs != all_languages:
            language_label_variants.append({
                "table": tname,
                "raw_labels": raw_langs,
                "canonical_labels": all_languages,
            })
            for rec in table["entries"].values():
                texts = rec["texts"]
                rec["texts"] = {all_languages[i]: texts.get(raw_langs[i], "") for i in range(len(all_languages))}
            table["raw_languages"] = raw_langs
            table["languages"] = all_languages
    # Keep en+ja for the 5 core gameplay/rule tables in the manifest; the
    # full 15-language parse is verified for all 17 tables by entry counts.
    keep_full = ("Drink", "Trick", "FamRule", "Item", "Help")
    loc_export = {}
    for tname in keep_full:
        ent = loc_tables[tname]["entries"]
        loc_export[tname] = {
            key: {lang: rec["texts"].get(lang, "") for lang in ("en", "ja")}
            for key, rec in ent.items()
        }

    def loc_pair(table, key):
        rec = loc_tables[table]["entries"].get(key)
        if not rec:
            return None
        return {"en": rec["texts"].get("en", ""), "ja": rec["texts"].get("ja", "")}

    missing_loc = []

    def loc_for_keys(table, keys):
        out = {}
        for k in keys:
            pair = loc_pair(table, k)
            if pair is None:
                missing_loc.append({"table": table, "key": k})
            else:
                out[k] = pair
        return out

    # ---- catalog of all target data assets --------------------------------
    asset_names = sorted(meta_by_asset)
    groups = collections.defaultdict(list)
    for n in asset_names:
        groups[classify_asset(n)].append(n)

    # ---- drinks -----------------------------------------------------------
    drinks = []
    for asset in groups["drink"]:
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        v = pl[uh["pos"]:]
        drink_id = struct.unpack_from("<q", v, 0)[0]
        const_int64 = struct.unpack_from("<q", v, 8)[0]
        if v[16] != 0:
            raise ValueError("unexpected prefix pad byte in " + asset)
        text_key, after = read_fstring(v, 17)
        expected_key = "SYS_02BOT_%d_00" % drink_id
        if text_key != expected_key:
            raise ValueError("%s: text key %r != expected %r" % (asset, text_key, expected_key))
        m = get_meta(asset)
        pkg, scr = import_summary(m)
        textures = [i["name"] for i in pkg if i["class"] == "Texture2D"]
        skill_refs = [i["name"] for i in pkg if i["class"] == "BCS_SkillItemDataAsset"]
        other = [i for i in pkg if i["class"] not in ("Texture2D", "BCS_SkillItemDataAsset")]
        loc = loc_for_keys("Drink", [text_key])
        rec = {
            "asset": asset,
            "package": m["package"],
            "class": "BCS_DrinkDataAsset",
            "package_flags": "0x%X" % m["flags"],
            "drink_id": drink_id,
            "text_key": text_key,
            "name": loc.get(text_key, {}),
            "constant_int64_0x0b": const_int64,
            "bottle_texture": textures[0] if len(textures) == 1 else textures,
            "referenced_skill_items": skill_refs,
            "base_skill_items": [s for s in skill_refs if s in ("DA_SkillItemV2_0001", "DA_SkillItemV2_0002", "DA_SkillItemV2_0003")],
            "additional_skill_items": [s for s in skill_refs if s not in ("DA_SkillItemV2_0001", "DA_SkillItemV2_0002", "DA_SkillItemV2_0003")],
            "other_package_imports": other,
            "script_import_classes": [i["name"] for i in scr if i["name"] and i["name"].startswith("BCS_")],
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "schema_props_zero": [p for p, zz in uh["props"] if not zz],
            "payload_size": len(pl),
            "payload_sha256": sha256_hex(pl),
            "prefix_tail_hex": v[after:].hex(" "),
            "payload_hex": pl.hex(" "),
            "name_map": z["NameMap"],
        }
        drinks.append(rec)

    # ---- modern skill items (V2) -----------------------------------------
    def parse_skill_prefix(asset, z, pl, uh):
        v = pl[uh["pos"]:]
        props = [p for p, zz in uh["props"] if zz]
        if 1 in props and v[0] == 1:
            leading_bool = True
            id_off = 1
        else:
            leading_bool = False
            id_off = 0
        item_id = struct.unpack_from("<q", v, id_off)[0]
        const_off = id_off + 8
        const_int64 = struct.unpack_from("<q", v, const_off)[0]
        pad_off = const_off + 8
        if v[pad_off] != 0:
            raise ValueError("unexpected pad byte in " + asset)
        text_key, after = read_fstring(v, pad_off + 1)
        return {
            "leading_bool": leading_bool,
            "id_offset": id_off,
            "item_id": item_id,
            "const_int64": const_int64,
            "text_key": text_key,
            "after_key": after,
            "value": v,
        }

    def build_skill_item(asset, kind):
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        m = get_meta(asset)
        pkg, scr = import_summary(m)
        props_nonzero = [p for p, zz in uh["props"] if zz]
        props_zero = [p for p, zz in uh["props"] if not zz]
        prefix = parse_skill_prefix(asset, z, pl, uh)
        v = prefix["value"]
        text_keys_found = []
        for mm in re.finditer(rb"SYS_00TRK_[A-Za-z0-9_]+", v):
            k = mm.group().decode("ascii")
            if k not in text_keys_found:
                text_keys_found.append(k)
        hex_ids = []
        for mm in re.finditer(rb"(?<![0-9A-F])[0-9A-F]{32}(?![0-9A-F])", v):
            h = mm.group().decode("ascii")
            if h not in hex_ids:
                hex_ids.append(h)
        types = sorted({n.split("::", 1)[1] for n in z["NameMap"] if n.startswith("EBCS_SkillType::")})
        card_textures = [i["name"] for i in pkg if i["class"] == "Texture2D" and (i["name"].startswith("T_CARD_") or i["name"].startswith("GUI_Item_"))]
        other_textures = [i["name"] for i in pkg if i["class"] == "Texture2D" and i["name"] not in card_textures]
        script_assets = [i["name"] for i in pkg if i["class"] == "CBS_ScriptAsset"]
        media_sources = [i["name"] for i in pkg if i["class"] == "FileMediaSource"]
        referenced_items = [i["name"] for i in pkg if i["class"] == "BCS_SkillItemDataAsset"]
        effect_bps = [{"name": i["name"], "package": i["package"]} for i in pkg
                      if i["class"] == "BlueprintGeneratedClass" and (i["name"].startswith("BP_SkillEffect_") or i["name"].startswith("GA_"))]
        effect_names = [e["name"] for e in effect_bps]
        known_classes = {"Texture2D", "BCS_SkillItemDataAsset", "CBS_ScriptAsset", "FileMediaSource", "BlueprintGeneratedClass"}
        other_pkg = [i for i in pkg if i["class"] not in known_classes and not i["name"].startswith("Default__")]
        all_pkg_names = {i["name"] for i in pkg}
        # Effect exports (1..N) resolved against C# metadata class field.
        effect_exports = []
        meta_exports = m.get("exports", [])
        for ex_i in range(1, len(z["payloads"])):
            pl_ex = z["payloads"][ex_i]
            exm = meta_exports[ex_i] if ex_i < len(meta_exports) else {}
            info = decode_effect_export(pl_ex)
            info = {
                "index": ex_i,
                "export_name": z["NameMap"][z["exports"][ex_i]["NameIndex"]],
                "class": exm.get("class", {}).get("name"),
                "serial_size": z["exports"][ex_i]["CookedSerialSize"],
                **info,
            }
            effect_exports.append(info)
        text_types = set(types)
        cat = "legacy_item" if kind == "skill_legacy" else ("buff_debuff" if "BuffDebuff" in text_types else "active_skill")
        loc_texts = loc_for_keys("Trick", text_keys_found)
        first_key = text_keys_found[0] if text_keys_found else None
        rec = {
            "asset": asset,
            "category": cat,
            "skill_types": types,
            "package": m["package"],
            "class": "BCS_SkillItemDataAsset",
            "package_flags": "0x%X" % m["flags"],
            "item_id": prefix["item_id"],
            "leading_bool_schema_index_1": prefix["leading_bool"],
            "constant_int64": prefix["const_int64"],
            "text_key": first_key,
            "text_keys_found": text_keys_found,
            "name": loc_texts.get(first_key, {}) if first_key else {},
            "localized_texts": loc_texts,
            "embedded_hex_ids": hex_ids,
            "card_textures": card_textures,
            "other_textures": other_textures,
            "effect_blueprints": effect_bps,
            "effect_blueprint_names": sorted(set(effect_names)),
            "skill_script_assets": script_assets,
            "media_sources": media_sources,
            "referenced_skill_items": referenced_items,
            "other_package_imports": other_pkg,
            "script_import_classes": [i["name"] for i in scr if i["name"] and i["name"].startswith("BCS_")],
            "schema_props_nonzero": props_nonzero,
            "schema_props_zero": props_zero,
            "payload_size": len(pl),
            "payload_sha256": sha256_hex(pl),
            "payload_hex": pl.hex(" "),
            "value_tail_hex": v[prefix["after_key"]:].hex(" "),
            "effect_exports": effect_exports,
            "name_map": z["NameMap"],
        }
        return rec

    skill_items_v2 = [build_skill_item(n, "skill_v2") for n in sorted(groups["skill_v2"])]

    # Validate expected text-key sets for every V2 item.
    for rec in skill_items_v2:
        iid = rec["item_id"]
        if iid <= 10:
            expected = ["SYS_00TRK_%02d_%02d" % (iid, lv) for lv in range(5)]
        else:
            base = iid // 100  # 1 for 0101..0104, 2 for 0201..0204
            lv = iid % 100
            expected = ["SYS_00TRK_%d_00_%02d" % (base * 100 + 1, lv),
                        "SYS_00TRK_%d_%02d" % (base * 100 + 1, lv)]
        if rec["text_keys_found"] != expected:
            raise ValueError("%s: text keys %r != expected %r" %
                             (rec["asset"], rec["text_keys_found"], expected))

    # ---- legacy skill items (old three-key assets) ------------------------
    skill_items_legacy = []
    for asset in sorted(groups["skill_legacy"]):
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        m = get_meta(asset)
        pkg, scr = import_summary(m)
        v = pl[uh["pos"]:]
        asset_num = int(re.search(r"(\d+)$", asset).group(1))
        p = 0
        lead_bool = v[p]; p += 1
        item_id = struct.unpack_from("<q", v, p)[0]; p += 8
        pad = v[p]; p += 1
        empty_str, p = read_fstring(v, p)
        guid1, p = read_fstring(v, p)
        jp_name, p = read_fstring(v, p)
        fixed1 = v[p:p + 38]; p += 38
        guid2, p = read_fstring(v, p)
        jp_desc, p = read_fstring(v, p)
        tail = v[p:]
        if lead_bool != 1 or item_id != asset_num or pad != 0 or empty_str != "":
            raise ValueError("unexpected legacy prefix in " + asset)
        if fixed1[:4] != b"\xfb\xff\xff\xff" or len(tail) != 46:
            raise ValueError("unexpected legacy block sizes in " + asset)
        if not re.fullmatch(r"[0-9A-F]{32}", guid1) or not re.fullmatch(r"[0-9A-F]{32}", guid2):
            raise ValueError("unexpected legacy GUID strings in " + asset)
        textures = [i["name"] for i in pkg if i["class"] == "Texture2D"]
        other_pkg = [i for i in pkg if i["class"] != "Texture2D" and not i["name"].startswith("Default__")]
        types = sorted({n.split("::", 1)[1] for n in z["NameMap"] if n.startswith("EBCS_SkillType::")})
        skill_items_legacy.append({
            "asset": asset,
            "category": "legacy_item",
            "skill_types": types,
            "package": m["package"],
            "class": "BCS_SkillItemDataAsset",
            "package_flags": "0x%X" % m["flags"],
            "item_id": item_id,
            "leading_bool_schema_index_1": bool(lead_bool),
            "pad_byte_after_id": pad,
            "embedded_fstring_empty": empty_str,
            "guid_strings": [guid1, guid2],
            "embedded_hex_ids": [guid1, guid2],
            "embedded_japanese_name": jp_name,
            "embedded_japanese_description": jp_desc,
            "text_key": None,
            "localized_texts": {},
            "card_textures": textures,
            "other_package_imports": other_pkg,
            "script_import_classes": [i["name"] for i in scr if i["name"] and i["name"].startswith("BCS_")],
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "schema_props_zero": [p for p, zz in uh["props"] if not zz],
            "payload_size": len(pl),
            "payload_sha256": sha256_hex(pl),
            "payload_hex": pl.hex(" "),
            "fixed_block_hex": fixed1.hex(" "),
            "fixed_block_int32_le": list(struct.unpack_from("<9i", fixed1, 0)),
            "tail_hex": tail.hex(" "),
            "name_map": z["NameMap"],
            "notes": "Old-format key/skill asset (package flags 0x80042200). No localization key: Japanese name/description and two 32-hex GUID strings are embedded directly. fixed_block starts with int32 -5; the only package import (index 4) is the GUI_Item_KEY_*_KARI texture, so -5 is a candidate FPackageIndex reference to it, not confirmed.",
        })

    # ---- Fam skill items ---------------------------------------------------
    fam_items = []
    fam_ability_classes = set()
    for asset in sorted(groups["fam_item"]):
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        m = get_meta(asset)
        pkg, scr = import_summary(m)
        v = pl[uh["pos"]:]
        keys_found = []
        for mm in re.finditer(rb"SYS_01RUL_[A-Za-z0-9_]+", v):
            k = mm.group().decode("ascii")
            if k not in keys_found:
                keys_found.append(k)
        types = sorted({n.split("::", 1)[1] for n in z["NameMap"] if n.startswith("EBCS_SkillType::")})
        script_classes = [i["name"] for i in scr if i["name"] and (i["name"].startswith("BCS_") or i["name"].startswith("GA_"))]
        ability_classes = sorted({nm for nm in script_classes if nm.startswith("BCS_FamSkillAbility_")})
        for nm in ability_classes:
            fam_ability_classes.add(nm)
        ability_bps = [{"name": i["name"], "package": i["package"]} for i in pkg
                       if i["class"] == "BlueprintGeneratedClass" and i["name"].startswith("GA_FamSkillEffect_")]
        textures = [i["name"] for i in pkg if i["class"] == "Texture2D"]
        known = {"Texture2D", "BlueprintGeneratedClass"}
        other_pkg = [i for i in pkg if i["class"] not in known and not i["name"].startswith("Default__")]
        effect_exports = []
        meta_exports = m.get("exports", [])
        for ex_i in range(1, len(z["payloads"])):
            pl_ex = z["payloads"][ex_i]
            exm = meta_exports[ex_i] if ex_i < len(meta_exports) else {}
            info = decode_effect_export(pl_ex)
            effect_exports.append({
                "index": ex_i,
                "export_name": z["NameMap"][z["exports"][ex_i]["NameIndex"]],
                "class": exm.get("class", {}).get("name"),
                "serial_size": z["exports"][ex_i]["CookedSerialSize"],
                **info,
            })
        loc_texts = loc_for_keys("FamRule", keys_found)
        first_key = keys_found[0] if keys_found else None
        num_ids = [int(x) for x in re.findall(r"\d+", asset)]
        asset_num = num_ids[-1] if num_ids else None
        rec = {
            "asset": asset,
            "asset_number": asset_num,
            "package": m["package"],
            "class": "BCS_FamSkillItemDataAsset",
            "package_flags": "0x%X" % m["flags"],
            "skill_types": types,
            "text_key": first_key,
            "text_keys_found": keys_found,
            "name": loc_texts.get(first_key, {}) if first_key else {},
            "localized_texts": loc_texts,
            "ability_script_classes": ability_classes,
            "script_import_classes": sorted(set(script_classes)),
            "ability_blueprints": ability_bps,
            "blueprint_names": sorted({b["name"] for b in ability_bps}),
            "textures": textures,
            "other_package_imports": other_pkg,
            "name_map_asset_references": [n for n in z["NameMap"] if n.startswith("/Game/") and n != m["package"]],
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "schema_props_zero": [p for p, zz in uh["props"] if not zz],
            "payload_size": len(pl),
            "payload_sha256": sha256_hex(pl),
            "payload_hex": pl.hex(" "),
            "leading_bytes_hex": v[:8].hex(" "),
            "effect_exports": effect_exports,
            "name_map": z["NameMap"],
        }
        fam_items.append(rec)

    # ---- Fam skill deck ----------------------------------------------------
    fam_deck = None
    if groups["fam_deck"]:
        asset = groups["fam_deck"][0]
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        v = pl[uh["pos"]:]
        count = struct.unpack_from("<i", v, 0)[0]
        body = v[4:4 + count * 3]
        trailing = v[4 + count * 3:]
        rec = {
            "asset": asset,
            "package": get_meta(asset)["package"],
            "class": "BCS_SkillItemDeckDataAsset",
            "package_flags": "0x%X" % get_meta(asset)["flags"],
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "count": count,
            "entry_width_bytes": 3,
            "entry_hex": body.hex(" "),
            "distinct_entries": sorted(set(body[i:i + 3].hex(" ") for i in range(0, len(body), 3))),
            "trailing_hex": trailing.hex(" "),
            "payload_hex": pl.hex(" "),
            "notes": "count=20 followed by 20 x 3-byte repeated entries '80 05 03'; field names/types not yet decoded.",
        }
        fam_deck = rec

    # ---- legacy FamTrickCutIn ---------------------------------------------
    fam_cutin = None
    if groups["fam_cutin"]:
        asset = groups["fam_cutin"][0]
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        v = pl[uh["pos"]:]
        i32 = list(struct.unpack_from("<%di" % (len(v) // 4), v, 0))
        fam_cutin = {
            "asset": asset,
            "package": get_meta(asset)["package"],
            "class": "BCS_FamTrickCutInDataAsset",
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "name_map": z["NameMap"],
            "payload_int32": i32,
            "payload_hex": pl.hex(" "),
            "notes": "NameMap lists EBCS_FamTrickCutIn::* enum labels and PF_FAM_TRICK_TYPE-* animation paths; int32 table not mapped to property names.",
        }

    # ---- deck templates ----------------------------------------------------
    deck_templates = []
    for asset in sorted(groups["deck_template"]):
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        v = pl[uh["pos"]:]
        vals = list(struct.unpack_from("<%di" % (len(v) // 4), v, 0))
        deck_templates.append({
            "asset": asset,
            "package": get_meta(asset)["package"],
            "class": "BCS_DrinkDeckTemplateDataAsset",
            "package_flags": "0x%X" % get_meta(asset)["flags"],
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "values_int32": vals,
            "payload_hex": pl.hex(" "),
            "notes": "Raw int32 values in schema-property order; field names/types not yet decoded (no .usmap).",
        })

    # ---- key items ---------------------------------------------------------
    key_items = []
    for asset in sorted(groups["key_item"]):
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        m = get_meta(asset)
        v = pl[uh["pos"]:]
        keys_found = []
        for mm in re.finditer(rb"SYS_00KEY_[A-Za-z0-9_]+", v):
            k = mm.group().decode("ascii")
            if k not in keys_found:
                keys_found.append(k)
        loc_texts = loc_for_keys("Item", keys_found)
        first_key = keys_found[0] if keys_found else None
        lead_i64 = struct.unpack_from("<q", v, 0)[0]
        key_items.append({
            "asset": asset,
            "package": m["package"],
            "class": "BCS_KeyItemDataAsset",
            "package_flags": "0x%X" % m["flags"],
            "text_key": first_key,
            "text_keys_found": keys_found,
            "name": loc_texts.get(first_key, {}) if first_key else {},
            "localized_texts": loc_texts,
            "leading_int64": lead_i64,
            "name_map": z["NameMap"],
            "name_map_asset_references": [n for n in z["NameMap"] if n.startswith("/Game/") and n != m["package"]],
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "schema_props_zero": [p for p, zz in uh["props"] if not zz],
            "payload_size": len(pl),
            "payload_sha256": sha256_hex(pl),
            "payload_hex": pl.hex(" "),
            "notes": "Embedded FStrings parsed from payload; NameMap /Game references recorded but not resolved as hard imports by CUE4Parse.",
        })

    # ---- MainGameRule ------------------------------------------------------
    main_rule = None
    if groups["main_rule"]:
        asset = groups["main_rule"][0]
        z, pl = main_payload(asset)
        uh = parse_unversioned_header(pl)
        m = get_meta(asset)
        pkg, scr = import_summary(m)
        v = pl[uh["pos"]:]
        main_rule = {
            "asset": asset,
            "package": m["package"],
            "class": "BCS_MainGameRuleDataAsset",
            "package_flags": "0x%X" % m["flags"],
            "schema_props_nonzero": [p for p, zz in uh["props"] if zz],
            "schema_props_zero": [p for p, zz in uh["props"] if not zz],
            "payload_size": len(pl),
            "payload_sha256": sha256_hex(pl),
            "name_map_asset_references": [n for n in z["NameMap"] if n.startswith("/Game/") and n != m["package"]],
            "name_map_short_references": [n for n in z["NameMap"] if not n.startswith("/Game/") and not n.startswith("BCS_") and n not in (asset,)],
            "package_imports": pkg,
            "script_import_classes": [i["name"] for i in scr if i["name"]],
            "payload_hex": pl.hex(" "),
            "notes": "21 nonzero unversioned properties; payload is mixed ints/floats/import-index references. Property names/types are unknown without mappings; only raw bytes + NameMap/import references are claimed.",
        }

    # ---- bar-system blueprint assets --------------------------------------
    bar_system = []
    for asset in sorted(groups["bar_system"]):
        z = load_zen(asset)
        m = get_meta(asset)
        pkg, scr = import_summary(m)
        meta_exports = m.get("exports", [])
        exports = []
        for i, ex in enumerate(z["exports"]):
            exm = meta_exports[i] if i < len(meta_exports) else {}
            exports.append({
                "index": i,
                "name": z["NameMap"][ex["NameIndex"]],
                "class": exm.get("class", {}).get("name"),
                "serial_size": ex["CookedSerialSize"],
                "flags": "0x%X" % ex["ObjectFlags"],
            })
        bar_system.append({
            "asset": asset,
            "package": m["package"],
            "flags": "0x%X" % m["flags"],
            "export_count": len(exports),
            "exports": exports,
            "name_map": z["NameMap"],
            "package_import_names": sorted({i["name"] for i in pkg if i["name"] and not i["name"].startswith("Default__")}),
            "script_import_names": sorted({i["name"] for i in scr if i["name"] and not i["name"].startswith("/Script")}),
        })

    # ---- skill effect asset catalog ----------------------------------------
    effect_catalog = []
    for asset in sorted(groups["effect_catalog"]):
        m = get_meta(asset)
        klass = None
        if m.get("exports"):
            klass = m["exports"][0].get("class", {}).get("name")
        effect_catalog.append({
            "asset": asset,
            "package": m["package"],
            "class": klass,
            "package_flags": "0x%X" % m["flags"],
        })

    # ---- sanity checks -----------------------------------------------------
    if len(drinks) != 12 or len(skill_items_v2) != 18 or len(skill_items_legacy) != 3:
        raise ValueError("unexpected drink/skill asset counts")
    if len(fam_items) != 19 or len(deck_templates) != 4 or len(key_items) != 3:
        raise ValueError("unexpected fam/deck/key asset counts")
    for rec in fam_items:
        n = rec["asset_number"]
        expected = ["SYS_01RUL_%02d_00" % n, "SYS_01RUL_%02d_01" % n]
        if rec["text_keys_found"] != expected:
            raise ValueError("%s: text keys %r != expected %r" %
                             (rec["asset"], rec["text_keys_found"], expected))
    for rec in key_items:
        suffix = rec["text_key"].split("_")[2]
        if rec["text_keys_found"] != ["SYS_00KEY_%s_00" % suffix, "SYS_00KEY_%s_01" % suffix]:
            raise ValueError("unexpected key item text keys in " + rec["asset"])
    if len(loc_tables) != 17 or len(all_languages) != 15:
        raise ValueError("unexpected localization table/language counts")

    # Localization missing keys are collected as evidence of extraction gaps.
    missing_loc_unique = []
    seen_missing = set()
    for item in missing_loc:
        t = (item["table"], item["key"])
        if t not in seen_missing:
            seen_missing.add(t)
            missing_loc_unique.append(item)

    # ---- build manifest ----------------------------------------------------
    ext_counts = collections.Counter(os.path.splitext(p)[1].lower() or "<noext>" for p in io.paths.values())
    out = {
        "schema": "drunken-goddess-ps4/b09-skill-items/1",
        "task": "b09",
        "title": "Bar / drink / skill-item rule research inventory",
        "generator": "tools/gameplay/extract_b09.py",
        "source": {
            "container": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc/.ucas",
            "utoc_version": io.io.version,
            "toc_entry_count": io.io.entry_count,
            "compression_block_count": io.io.block_count,
            "compression_methods": io.io.methods,
            "container_files_with_paths": len(io.paths),
            "file_extensions_top": ext_counts.most_common(12),
            "oodle_calls_this_run": io.calls,
            "metadata_helper": "tools/gameplay/cue_meta_dump (CUE4Parse 1.2.2.202612, EGame.GAME_UE5_6, empty mappings)",
            "metadata_asset_count": len(meta_list),
        },
        "evidence_levels": {
            "confirmed": [
                "localization: all 17 DA_LocalizeTextData_* tables parsed (1447 entries, 15 languages each); DA_LocalizeTextData_System differs only in label casing (zh-Hans/zh-Hant/pt-BR)",
                "drinks: 12 assets, drink_id equals numeric suffix, embedded SYS_02BOT_<id>_00 keys, bottle textures, base (0001/0002/0003) and bonus skill-item imports",
                "skill items V2: 18 assets; EBCS_SkillType::* from NameMap; int64 item ids 1..10 / 101..104 / 201..204; exact text-key sets; effect blueprint classes; card textures; script/media imports; localized name + level descriptions",
                "legacy skill items: 3 assets; embedded Japanese name/description, two 32-hex GUID strings, item id, GUI_Item_KEY_*_KARI texture; no localization key",
                "fam skill items: 19 assets; SYS_01RUL_<nn>_00/_01 keys, localized name/description where present, BCS_FamSkillAbility_* classes, GA_FamSkillEffect_* blueprints, icon textures; rule 10 localization absent in original table",
                "key items: 3 assets, SYS_00KEY_* keys + en/ja name/description, int64 prefix, NameMap asset references",
                "resolved imports/exports/metadata for 157 packages via CUE4Parse helper; IoStore container stats (5970 TOC entries, 24930 blocks, 5365 files with paths)",
            ],
            "partial": [
                "unversioned property payloads: schema property indices (present/zero) and raw bytes extracted; property names/types unknown without .usmap",
                "effect export payloads: raw bytes + candidate int32/int64/float32 values; class linkage confirmed from metadata, field semantics not confirmed",
                "DA_FamSkillItem_Deck: count=20 followed by 20 identical 3-byte records 80 05 03 plus 4 zero bytes; field meaning unknown",
                "DA_DeckTemplate00..03: raw int32 sequences 60,3,3,0 / 40,4,2,0 / 5,1,0 / 6,0; field names/meaning unknown",
                "DA_MainGameRule: 21 nonzero schema props, 950-byte raw payload, resolved imports + NameMap asset references; field names/semantics unknown",
                "DA_FamTrickCutIn: 66 int32 values + 9 enum labels/9 animation name pairs; index mapping not decoded",
            ],
            "blocked": [
                "No .usmap / type mappings for UE5.6 unversioned properties found in the provided cache",
                "Main .pak v12 index not decoded; only IoStore container files are covered",
                "Localization keys SYS_01RUL_10_00/01 referenced by DA_FamSkillItem_0010 are absent from all 17 localization tables",
            ],
        },
        "summary": {
            "drinks": len(drinks),
            "skill_items_v2": len(skill_items_v2),
            "skill_items_v2_active": sum(1 for x in skill_items_v2 if x["category"] == "active_skill"),
            "skill_items_v2_buff_debuff": sum(1 for x in skill_items_v2 if x["category"] == "buff_debuff"),
            "skill_items_legacy": len(skill_items_legacy),
            "fam_skill_items": len(fam_items),
            "fam_skill_item_deck": 1 if fam_deck else 0,
            "fam_trick_cutin": 1 if fam_cutin else 0,
            "deck_templates": len(deck_templates),
            "key_items": len(key_items),
            "main_game_rule": 1 if main_rule else 0,
            "bar_system_assets": len(bar_system),
            "effect_catalog_assets": len(effect_catalog),
            "localization_tables": len(loc_summary),
            "localization_entries_total": sum(x["entry_count"] for x in loc_summary),
            "languages": all_languages,
            "fam_ability_script_classes": sorted(fam_ability_classes),
            "fam_ga_blueprints": sorted({b["name"] for x in fam_items for b in x["ability_blueprints"]}),
        },
        "naming_patterns": {
            "drinks": "DA_Drink_NNNN.uasset under /Game/Bacchus/Gameplay/MainGame/Drink; NNNN is 10..120 step 10 and equals the first int64 field (drink_id); text key SYS_02BOT_<id>_00; bottle texture T_BOTTLE_I_<tier>_<Name>_<id> (tier 00 for ids 10/20, tier 01 for 30..120)",
            "skill_items_v2": "DA_SkillItemV2_NNNN.uasset under /Game/Bacchus/Gameplay/MainGame/SkillItem; 0001..0010 = 10 active skills (EBCS_SkillType::ActiveSkill), keys SYS_00TRK_<nn>_00..04; 0101..0104 = Demon's Liver Lv.1..MAX and 0201..0204 = Bad Buzz Lv.1..MAX (EBCS_SkillType::BuffDebuff), keys SYS_00TRK_101_00_<lv>/SYS_00TRK_101_<lv> and SYS_00TRK_201_00_<lv>/SYS_00TRK_201_<lv> (lv=1..4)",
            "skill_items_legacy": "DA_SkillItem_0006..0008.uasset under SkillItem; package flags 0x80042200; item ids 6/7/8; no localization key; payload embeds Japanese name (Silver/Gold/Fam key), Japanese description, two 32-hex GUID strings, 38-byte fixed block, 46-byte tail; texture GUI_Item_KEY_SILVER/GOLD/FAMROOM_KARI",
            "fam_skill_items": "DA_FamSkillItem_0001..0019.uasset under SkillItem/FamSkill; text keys SYS_01RUL_<nn>_00/_01 (FamRule table, 01..09 + 11..19 present, 10 missing); icons RuleIcon_<nn> or T_Bowl01_C; optional BCS_FamSkillAbility_* class and/or GA_FamSkillEffect_* blueprint",
            "key_items": "DA_KeyItem_<Name>.uasset under MainGame/KeyItem; text keys SYS_00KEY_<01..03>_00/_01 (Item table: 01 Silver, 02 Gold, 03 Goddess Fragment)",
            "decks": "DA_FamSkillItem_Deck.uasset under SkillItem/FamSkill; DA_DeckTemplate00..03.uasset under MainGame/Deck",
            "effect_classes": "BP_SkillEffect_* under SkillItem/Skill; GA_FamSkillEffect_* under SkillItem/Skill/Ability/FamSkilllAbility (sic); GA_SkillEffect_* under SkillItem/Skill/Ability",
        },
        "drinks": drinks,
        "skill_items_v2": skill_items_v2,
        "skill_items_legacy": skill_items_legacy,
        "fam_skill_items": fam_items,
        "fam_skill_item_deck": fam_deck,
        "fam_trick_cutin": fam_cutin,
        "deck_templates": deck_templates,
        "key_items": key_items,
        "main_game_rule": main_rule,
        "bar_system_assets": bar_system,
        "effect_class_catalog": effect_catalog,
        "localization": {
            "languages": all_languages,
            "language_label_variants": language_label_variants,
            "tables_summary": loc_summary,
            "entries_en_ja": loc_export,
        },
        "missing_localization_keys": missing_loc_unique,
        "extraction_gaps": [
            {
                "id": "G1_unversioned_property_schema",
                "status": "blocked_without_mappings",
                "detail": "All target DA_* packages use unversioned properties (PackageFlags 0x80002200; legacy DA_SkillItem_* 0x80042200). Unversioned headers give schema indices and zero masks, but property names/types require FProperty/type mappings (.usmap) not present in the provided cache. CUE4Parse with empty mappings cannot serialize property tags.",
                "next_steps": [
                    "Find or generate a .usmap for this UE5.6 build (or dump UScriptStruct/FProperty reflection from a matching build; shipping exe contains property-name strings such as DrinkID/DrinkName but not a directly usable mapping table).",
                    "Re-run this script with parsed property maps to replace schema_props_nonzero + payload_hex with named/typed fields.",
                ],
            },
            {
                "id": "G2_main_pak_v12",
                "status": "not_parsed",
                "detail": "PUKEY_GODDESS_SHOT_TRICK-Windows.pak uses footer/index version 12 and was not parsed by CUE4Parse; only IoStore container paths were enumerated (5365 files).",
                "next_steps": [
                    "Use a UE5.6-capable pak reader or confirm the pak contains only duplicate/loose content not present in IoStore.",
                ],
            },
            {
                "id": "G3_fam_item_0010_localization",
                "status": "data_gap_in_original",
                "detail": "DA_FamSkillItem_0010 payload references SYS_01RUL_10_00 and SYS_01RUL_10_01, but DA_LocalizeTextData_FamRule has 38 entries covering rules 01-09 and 11-19 plus PV; no SYS_01RUL_10_* key exists in any of the 17 localization tables.",
                "next_steps": [
                    "Check shipped localization in .pak/global.ucas or confirm rule 10 (key SYS_01RUL_10_*) is unused/cut content.",
                ],
            },
            {
                "id": "G4_effect_payload_semantics",
                "status": "partially_decoded",
                "detail": "Skill effect exports are small (4-25 byte value) unversioned payloads. Candidate values are recorded with raw hex: e.g. Check exports int32 90/0/30/60; Cool Off has int32 -1/-3/-2/-1 and -10/-8/-8/-8; Demon's Liver (0101..0104) and Bad Buzz (0201..0204) payloads are int32 at offset 0 = -1..-4 and +1..+4 (followed by int32 0), matching their localized reduce/increase-by-N descriptions (hypothesis, field names unconfirmed); FamRule Double/Triple exports carry int32 -4/-3 and float32 2.0/3.0. Field names/units and exact behavior must be confirmed against BP_SkillEffect_* / GA_* blueprint bytecode or runtime tests.",
                "next_steps": [
                    "Decode blueprint bytecode / Kismet strings for BP_SkillEffect_* and GA_FamSkillEffect_* assets (NameMap already extracted here), or validate values by in-game/host behavior tests.",
                ],
            },
            {
                "id": "G5_deck_rule_layout",
                "status": "partially_decoded",
                "detail": "DA_FamSkillItem_Deck exposes int32 20 + 20x3 bytes (all 80 05 03) + 4 zero bytes; DA_DeckTemplate* expose raw tail int32 sequences (60,3,3,0), (40,4,2,0), (5,1,0), (6,0); DA_MainGameRule has 21 nonzero schema props and a 950-byte payload with mixed alignment/import refs. Field names/semantics are not claimed.",
                "next_steps": [
                    "Map to BCS_DrinkDeckTemplateDataAsset / BCS_MainGameRuleDataAsset property names once mappings or a matching editor binary is available.",
                ],
            },
            {
                "id": "G6_bottle_values",
                "status": "hypothesis_only",
                "detail": "Localization text states ABV facts for some bottles (Water default -3, Hellspirytus 9; Astaquila dynamic and interacts with FamRule 06/11) and FamRule effects (Double/Triple multipliers etc.). The drink payload tail after the text key (recorded as prefix_tail_hex) is not decoded into named ABV fields; do not treat those bytes as confirmed ABV values without schema.",
                "next_steps": [
                    "Use property mappings to identify the ABV/alcohol field in BCS_DrinkDataAsset and cross-check with localized rules.",
                ],
            },
        ],
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # console summary
    print("wrote", args.out, "bytes", os.path.getsize(args.out))
    print("summary", json.dumps({k: v for k, v in out["summary"].items() if k not in ("languages", "fam_ability_script_classes")}, ensure_ascii=False))
    print("oodle_decompress_calls", io.calls)
    if missing_loc_unique:
        print("missing_localization_keys", missing_loc_unique)


if __name__ == "__main__":
    main()
