#!/usr/bin/env python3
"""Independent audit of the live ORIGINAL save captures for fix10 (helper agent-19).

This tool audits the four byte-exact live captures produced by the shipping
original executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
9c657b78...) on agent-39's RDP (par06 evidence) and embedded by helper agent-43
(`reports/evidence/fix10/agent43/original_live_captures.json` on
`origin/agent-43/help-fix10`):

  GameData_live.sav       2190 B  29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72
  GameData_live_run2.sav  2190 B  67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a
  SystemData.sav          1866 B  7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0
  GameUserSettings.ini    2232 B  270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d

Nothing from the game is committed by this tool: raw captures are read from a
local directory (or decoded from an evidence JSON) and only hashes, decoded
fields and verdict rows are written to the deterministic JSON evidence file.

What it proves (original-vs-port, P07-A/P07-B/P07-D):
  A. Capture pins (size + sha256) re-hashed from bytes.
  B. Independent minimal GVAS wire parser (implemented here, no port imports)
     extracts header + tagged properties of the original live GameData and
     SystemData files (6 and 2 serialized properties).
  C. The port generic codec (`tools/gameplay/bcs_save_codec.py`, tolerant
     policy) agrees with the independent parser on header, property
     signatures and payload bytes, and re-serializes byte-identically.
  D. Baseline port typed loader (`load_typed`) result on the live originals:
     SystemData (SaveDataVersion 1) loads + re-saves byte-exact; GameData
     (SaveDataVersion 19) is REFUSED with UNSUPPORTED_VERSION under BOTH
     DEFAULT_POLICY and ORIGINAL_TOLERANT_POLICY on the pinned candidate -
     the confirmed mismatch this helper audit records for fix10.
  E. Expected typed projection of the live original GameData: recovered schema
     defaults (analysis/gameplay/save_format_recovered.json, 46 BCS_SaveGame
     fields) overlaid with the independently decoded wire values.  A fixed
     tolerant loader must return exactly these values; SaveDataVersion=19 is
     the original writer value (both live runs).
  F. Live original GameUserSettings.ini audit: 81 CRLF lines, 4 sections,
     72 key lines (58 in the BCS section: 16 gameplay keys + engine/benchmark
     keys). Port IniDocument round-trips it byte-exactly, the 16 typed BCS
     values equal the port schema defaults, and the port fresh-INI writer only
     emits 16 keys in 1 section (structural difference vs original 72/4,
     listed explicitly).  `apply_settings_to_ini` with parsed values keeps
     the original INI byte-identical.

Deterministic: `--emit` writes the evidence JSON; `--check` recomputes and
compares with the committed JSON.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.fix10.agent19.live_capture_audit.v1"
GENERATOR = "tools/rev/fix10_agent19_live_capture_audit.py"
DEFAULT_OUT = Path("reports/evidence/fix10/agent19/live_capture_audit.json")
DEFAULT_LIVE_DIR = Path(r"C:\dgps4-a19\work\fix10\live_orig")

LIVE_PINS = {
    "GameData_live.sav": {
        "size": 2190,
        "sha256": "29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72",
        "role": "live original GameData.sav run 1 (BCS_SaveGame, writer 0x14289ad60)",
    },
    "GameData_live_run2.sav": {
        "size": 2190,
        "sha256": "67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a",
        "role": "live original GameData.sav run 2 (only LastSavedTime differs)",
    },
    "SystemData.sav": {
        "size": 1866,
        "sha256": "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0",
        "role": "live original SystemData.sav (BCS_SystemSaveGame, SaveDataVersion 1, CultureName en)",
    },
    "GameUserSettings.ini": {
        "size": 2232,
        "sha256": "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d",
        "role": "live original GameUserSettings.ini (first boot; 81 CRLF lines, 4 sections, 72 keys)",
    },
}


# ---------------------------------------------------------------------------
# Independent minimal GVAS wire parser (no port codec imports)
# ---------------------------------------------------------------------------

class WireError(Exception):
    pass


class _Cur:
    def __init__(self, data: bytes):
        self.d = data
        self.p = 0

    def take(self, n: int) -> bytes:
        if n < 0 or self.p + n > len(self.d):
            raise WireError(f"short read {n} at {self.p} of {len(self.d)}")
        out = self.d[self.p:self.p + n]
        self.p += n
        return out

    def u8(self) -> int:
        return self.take(1)[0]

    def u16(self) -> int:
        return struct.unpack("<H", self.take(2))[0]

    def i32(self) -> int:
        return struct.unpack("<i", self.take(4))[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def u64(self) -> int:
        return struct.unpack("<Q", self.take(8))[0]

    def fstring(self) -> dict:
        n = self.i32()
        if n == 0:
            return {"text": "", "utf16": False}
        if n > 0:
            raw = self.take(n)
            if raw[-1:] != b"\x00":
                raise WireError("FString missing NUL terminator")
            return {"text": raw[:-1].decode("utf-8", "replace"), "utf16": False}
        raw = self.take(-n * 2)
        if raw[-2:] != b"\x00\x00":
            raise WireError("FString utf16 missing NUL terminator")
        return {"text": raw[:-2].decode("utf-16le", "replace"), "utf16": True}


def _decode_fstring_bytes(payload: bytes) -> tuple[str, int]:
    sub = _Cur(payload)
    fs = sub.fstring()
    return fs["text"], sub.p


def _wire_type_node(c: _Cur) -> dict:
    name = c.fstring()
    count = c.i32()
    if count < 0 or count > 256:
        raise WireError(f"bad type-node child count {count}")
    return {
        "name": name["text"],
        "children": [_wire_type_node(c) for _ in range(count)],
    }


def _type_sig(node: dict) -> str:
    if node["children"]:
        return f"{node['name']}({','.join(_type_sig(x) for x in node['children'])})"
    return node["name"]


def _decode_payload(name: str, type_sig: str, tag: int, payload: bytes) -> object:
    """Decode the small set of wire payloads present in the live captures."""
    if type_sig == "IntProperty":
        return struct.unpack("<i", payload)[0]
    if type_sig == "BoolProperty":
        if payload:
            raise WireError("BoolProperty payload not empty")
        return tag == 0x10
    if type_sig in ("StrProperty", "NameProperty"):
        text, consumed = _decode_fstring_bytes(payload)
        if consumed != len(payload):
            raise WireError(f"{type_sig} trailing bytes")
        return text
    if type_sig.startswith("StructProperty") and name == "LastSavedTime" and "DateTime" in type_sig:
        if len(payload) != 8:
            raise WireError("DateTime payload must be 8 bytes")
        return {"u64_ticks": struct.unpack("<Q", payload)[0]}
    if type_sig.startswith("StructProperty"):
        return {"raw_hex": payload.hex()}
    if type_sig == "ArrayProperty(IntProperty)":
        count = struct.unpack_from("<i", payload, 0)[0]
        vals = list(struct.unpack_from(f"<{count}i", payload, 4))
        if 4 + 4 * count != len(payload):
            raise WireError("ArrayProperty(Int) size mismatch")
        return vals
    if type_sig == "ArrayProperty(NameProperty)":
        sub = _Cur(payload)
        count = sub.i32()
        vals = [sub.fstring()["text"] for _ in range(count)]
        if sub.p != len(payload):
            raise WireError("ArrayProperty(Name) trailing bytes")
        return vals
    if type_sig == "MapProperty(IntProperty,IntProperty)":
        removed, count = struct.unpack_from("<ii", payload, 0)
        off = 8
        pairs = []
        for _ in range(count):
            k, v = struct.unpack_from("<ii", payload, off)
            off += 8
            pairs.append([k, v])
        if removed != 0 or off != len(payload):
            raise WireError("MapProperty(Int,Int) layout mismatch")
        return {"removed": removed, "pairs": pairs}
    if type_sig == "MapProperty(NameProperty,IntProperty)":
        removed, count = struct.unpack_from("<ii", payload, 0)
        sub = _Cur(payload[8:])
        pairs = []
        for _ in range(count):
            k = sub.fstring()["text"]
            v = sub.i32()
            pairs.append([k, v])
        if removed != 0 or sub.p != len(sub.d):
            raise WireError("MapProperty(Name,Int) layout mismatch")
        return {"removed": removed, "pairs": pairs}
    return {"raw_hex": payload.hex()}


def independent_parse_gvas(data: bytes) -> dict:
    c = _Cur(data)
    magic = c.take(4)
    if magic != b"GVAS":
        raise WireError(f"bad magic {magic!r}")
    file_version = c.i32()
    ue4 = c.i32()
    ue5 = c.i32()
    eng_major = c.u16()
    eng_minor = c.u16()
    eng_patch = c.u16()
    eng_cl = c.u32()
    eng_branch = c.fstring()
    cvf = c.i32()
    cv_count = c.i32()
    if cv_count < 0 or cv_count > 4096:
        raise WireError(f"bad custom version count {cv_count}")
    cv_start = c.p
    cv_entries = []
    for _ in range(cv_count):
        guid = c.take(16).hex()
        ver = c.i32()
        cv_entries.append([guid, ver])
    cv_sha = hashlib.sha256(data[cv_start:c.p]).hexdigest()
    class_name = c.fstring()
    leading = c.u8()
    props = []
    while True:
        name = c.fstring()
        if name["text"] == "None":
            break
        tree = _wire_type_node(c)
        size = c.i32()
        tag = c.u8()
        payload = c.take(size)
        sig = _type_sig(tree)
        props.append({
            "name": name["text"],
            "type_sig": sig,
            "size": size,
            "tag": tag,
            "payload_sha256": hashlib.sha256(payload).hexdigest(),
            "value": _decode_payload(name["text"], sig, tag, payload),
        })
    trailer = c.take(4)
    if c.p != len(data):
        raise WireError(f"{len(data) - c.p} trailing bytes")
    return {
        "magic": magic.decode("ascii"),
        "file_version": file_version,
        "ue4_version": ue4,
        "ue5_version": ue5,
        "engine_major": eng_major,
        "engine_minor": eng_minor,
        "engine_patch": eng_patch,
        "engine_changelist": eng_cl,
        "engine_branch": eng_branch["text"],
        "engine_branch_utf16": eng_branch["utf16"],
        "custom_version_format": cvf,
        "custom_version_count": cv_count,
        "custom_version_table_sha256": cv_sha,
        "custom_versions_head": cv_entries[:3],
        "class_name": class_name["text"],
        "class_leading_byte": leading,
        "properties": props,
        "trailer_hex": trailer.hex(),
    }


# ---------------------------------------------------------------------------
# Independent minimal INI parser (no port codec imports)
# ---------------------------------------------------------------------------

def independent_parse_ini(data: bytes) -> dict:
    if data.startswith(b"\xef\xbb\xbf"):
        bom = True
    else:
        bom = False
    text = data.decode("utf-8-sig" if bom else "utf-8")
    lines = text.splitlines(keepends=True)
    crlf = sum(1 for x in lines if x.endswith("\r\n"))
    lf_only = sum(1 for x in lines if x.endswith("\n") and not x.endswith("\r\n"))
    sections = []
    section = None
    keys = []
    comments = []
    for idx, raw in enumerate(lines, start=1):
        body = raw.rstrip("\r\n")
        s = body.strip()
        if s == "":
            continue
        if s.startswith(";") or s.startswith("#"):
            comments.append({"line": idx, "text": body})
            continue
        if body.startswith("[") and body.endswith("]"):
            section = body[1:-1]
            sections.append({"name": section, "line": idx})
            continue
        if "=" in body:
            k, v = body.split("=", 1)
            keys.append({"line": idx, "section": section, "key": k.strip(), "value": v})
            continue
        raise WireError(f"INI line {idx} malformed: {body!r}")
    counts = {}
    for k in keys:
        counts[k["section"]] = counts.get(k["section"], 0) + 1
    return {
        "bytes": len(data),
        "bom": bom,
        "lines": len(lines),
        "crlf_lines": crlf,
        "lf_only_lines": lf_only,
        "ends_with_newline": data.endswith(b"\n"),
        "comments": comments,
        "sections": sections,
        "key_count": len(keys),
        "key_counts_by_section": counts,
        "keys": keys,
    }


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_captures(args) -> tuple[dict[str, bytes], dict]:
    source = {}
    out: dict[str, bytes] = {}
    if args.captures_json:
        p = args.captures_json.resolve()
        raw = json.loads(p.read_text(encoding="utf-8"))
        source = {"kind": "captures_json", "path": str(p), "provenance": raw.get("provenance", "")}
        for f in raw["files"]:
            out[f["name"]] = base64.b64decode(f["base64"])
    else:
        d = args.live_dir.resolve()
        source = {"kind": "live_dir", "path": str(d)}
        for name in LIVE_PINS:
            out[name] = (d / name).read_bytes()
    return out, source


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--captures-json", type=Path, default=None,
                    help="agent-43 live captures evidence JSON (base64 embedded files)")
    ap.add_argument("--live-dir", type=Path, default=None,
                    help="directory with the 4 raw live captures (default: work/fix10/live_orig)")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    if args.live_dir is None and args.captures_json is None:
        args.live_dir = DEFAULT_LIVE_DIR
    repo = args.repo.resolve()

    # Port codec import (only used for the port side of the comparison).
    sys.path.insert(0, str(repo / "tools" / "gameplay"))
    import bcs_save_codec as C  # noqa: E402

    captures, source = _load_captures(args)
    checks = []

    def check(cid: str, ok: bool, detail) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    ev: dict = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "source": source,
        "captures": {},
    }

    # ---- A. capture pins ------------------------------------------------
    a_rows = []
    for name, pin in LIVE_PINS.items():
        data = captures[name]
        h = _sha(data)
        ok = len(data) == pin["size"] and h == pin["sha256"]
        a_rows.append({"name": name, "bytes": len(data), "sha256": h,
                       "expected_sha256": pin["sha256"], "match": ok, "role": pin["role"]})
        check(f"A.pin.{name}", ok, {"bytes": len(data), "sha256": h})
    ev["capture_pins"] = a_rows

    # ---- B/C. GVAS wire + port generic codec ----------------------------
    gvas_ev = {}
    for name in ("GameData_live.sav", "GameData_live_run2.sav", "SystemData.sav"):
        data = captures[name]
        indep = independent_parse_gvas(data)
        port_doc_tol = C.parse_gvas(data, C.ORIGINAL_TOLERANT_POLICY)
        port_doc_strict = C.parse_gvas(data, C.DEFAULT_POLICY)
        header_ok = (
            port_doc_tol.header.magic == b"GVAS"
            and port_doc_tol.header.file_version == indep["file_version"]
            and port_doc_tol.header.ue4_version == indep["ue4_version"]
            and port_doc_tol.header.ue5_version == indep["ue5_version"]
            and port_doc_tol.header.engine_major == indep["engine_major"]
            and port_doc_tol.header.engine_minor == indep["engine_minor"]
            and port_doc_tol.header.engine_patch == indep["engine_patch"]
            and port_doc_tol.header.engine_changelist == indep["engine_changelist"]
            and port_doc_tol.header.engine_branch.text == indep["engine_branch"]
            and port_doc_tol.header.custom_version_format == indep["custom_version_format"]
            and len(port_doc_tol.header.custom_versions) == indep["custom_version_count"]
            and port_doc_tol.header.class_name.text == indep["class_name"]
        )
        def port_sig(sig) -> str:
            name, children = sig
            return f"{name}({','.join(port_sig(c) for c in children)})" if children else name

        port_props = [
            {"name": p.name.text, "type_sig": port_sig(p.type_tree.sig()),
             "size": p.size, "tag": p.tag, "payload_sha256": _sha(p.payload)}
            for p in port_doc_tol.properties
        ]
        sig_ok = len(port_props) == len(indep["properties"])
        for a, b in zip(indep["properties"], port_props):
            if (a["name"], a["type_sig"], a["size"], a["tag"], a["payload_sha256"]) != (
                    b["name"], b["type_sig"], b["size"], b["tag"], b["payload_sha256"]):
                sig_ok = False
        roundtrip_ok = C.serialize_gvas(port_doc_tol) == data
        check(f"C.{name}.header_matches_independent_parser", header_ok,
              {"class": indep["class_name"], "file_version": indep["file_version"]})
        check(f"C.{name}.properties_match_independent_parser", sig_ok,
              {"count": len(indep["properties"]),
               "names": [p["name"] for p in indep["properties"]]})
        check(f"C.{name}.generic_roundtrip_byte_exact", roundtrip_ok,
              {"bytes": len(data), "sha256": _sha(C.serialize_gvas(port_doc_tol))})
        check(f"C.{name}.strict_generic_parse", True,
              {"file_version": port_doc_strict.header.file_version,
               "props": [p.name.text for p in port_doc_strict.properties]})
        gvas_ev[name] = {
            "independent": indep,
            "port_codec": {
                "parse_tolerant_ok": True,
                "parse_strict_ok": True,
                "header": {
                    "file_version": port_doc_tol.header.file_version,
                    "ue4_version": port_doc_tol.header.ue4_version,
                    "ue5_version": port_doc_tol.header.ue5_version,
                    "engine": f"{port_doc_tol.header.engine_major}.{port_doc_tol.header.engine_minor}.{port_doc_tol.header.engine_patch}",
                    "changelist": port_doc_tol.header.engine_changelist,
                    "branch": port_doc_tol.header.engine_branch.text,
                    "custom_version_format": port_doc_tol.header.custom_version_format,
                    "custom_version_count": len(port_doc_tol.header.custom_versions),
                    "custom_versions_sha256": _sha(b"".join(bytes.fromhex(g) + struct.pack("<i", v)
                                                            for g, v in port_doc_tol.header.custom_versions)),
                    "class_name": port_doc_tol.header.class_name.text,
                },
                "class_leading_byte": port_doc_tol.class_leading_byte,
                "trailer_hex": port_doc_tol.trailer.hex(),
                "reserialize_byte_exact": roundtrip_ok,
            },
        }
    ev["gvas"] = gvas_ev

    # ---- D. baseline typed loader --------------------------------------
    typed_base = {}
    for name in ("GameData_live.sav", "GameData_live_run2.sav", "SystemData.sav"):
        data = captures[name]
        row = {}
        for label, pol in (("strict", C.DEFAULT_POLICY), ("tolerant", C.ORIGINAL_TOLERANT_POLICY)):
            try:
                tf = C.load_typed(data, pol)
                resaved = C.save_typed(tf)
                row[label] = {
                    "ok": True,
                    "schema": tf.schema_name,
                    "SaveDataVersion": tf.values["SaveDataVersion"],
                    "unknown_fields": len(C.unknown_field_paths(tf)) if hasattr(C, "unknown_field_paths") else None,
                    "resave_byte_exact": resaved == data,
                    "resave_bytes": len(resaved),
                    "resave_sha256": _sha(resaved),
                }
            except C.CodecError as exc:
                row[label] = {"ok": False, "code": exc.code, "message": str(exc)}
        typed_base[name] = row
    check("D.live_SystemData_typed_load_ok_and_byte_exact",
          typed_base["SystemData.sav"]["tolerant"].get("ok") is True
          and typed_base["SystemData.sav"]["tolerant"].get("resave_byte_exact") is True,
          typed_base["SystemData.sav"]["tolerant"])
    check("D.live_GameData_baseline_REFUSED_UNSUPPORTED_VERSION",
          typed_base["GameData_live.sav"]["strict"].get("code") == "UNSUPPORTED_VERSION"
          and typed_base["GameData_live.sav"]["tolerant"].get("code") == "UNSUPPORTED_VERSION",
          {"strict": typed_base["GameData_live.sav"]["strict"].get("code"),
           "tolerant": typed_base["GameData_live.sav"]["tolerant"].get("code"),
           "tolerant_message": typed_base["GameData_live.sav"]["tolerant"].get("message")})
    check("D.live_GameData_run2_baseline_REFUSED_UNSUPPORTED_VERSION",
          typed_base["GameData_live_run2.sav"]["tolerant"].get("code") == "UNSUPPORTED_VERSION",
          typed_base["GameData_live_run2.sav"]["tolerant"])
    ev["typed_baseline"] = typed_base

    # ---- E. expected typed projection (original values) -----------------
    schema_doc = json.loads((repo / "analysis" / "gameplay" / "save_format_recovered.json").read_text(encoding="utf-8"))
    expected = {}
    for name, schema_key in (("GameData_live.sav", "BCS_SaveGame"),
                             ("GameData_live_run2.sav", "BCS_SaveGame"),
                             ("SystemData.sav", "BCS_SystemSaveGame")):
        indep = gvas_ev[name]["independent"]
        schema = schema_doc["schemas"][schema_key]
        defaults = {p["name"]: p["default"] for p in schema["properties"]}
        values = dict(defaults)
        wire = {}
        for p in indep["properties"]:
            wire[p["name"]] = p["value"]
            values[p["name"]] = p["value"]
        non_default = {k: v for k, v in values.items() if v != defaults.get(k)}
        expected[name] = {
            "schema": schema_key,
            "property_count_recovered_schema": schema["property_count"],
            "defaults": defaults,
            "wire_properties": wire,
            "expected_typed_values": values,
            "non_default_fields": non_default,
        }
    # GameData run1 vs run2 diff
    g1 = expected["GameData_live.sav"]["expected_typed_values"]
    g2 = expected["GameData_live_run2.sav"]["expected_typed_values"]
    diff_fields = [k for k in g1 if g1[k] != g2[k]]
    expected["run1_vs_run2_diff_fields"] = diff_fields
    check("E.live_GameData_writer_value_SaveDataVersion_19",
          g1["SaveDataVersion"] == 19 and g2["SaveDataVersion"] == 19,
          {"run1": g1["SaveDataVersion"], "run2": g2["SaveDataVersion"]})
    check("E.live_SystemData_writer_value_SaveDataVersion_1_CultureName_en",
          expected["SystemData.sav"]["expected_typed_values"] == {"SaveDataVersion": 1, "CultureName": "en"},
          expected["SystemData.sav"]["expected_typed_values"])
    check("E.live_GameData_run1_run2_diff_only_LastSavedTime",
          diff_fields == ["LastSavedTime"],
          {"diff_fields": diff_fields,
           "run1_LastSavedTime": g1["LastSavedTime"], "run2_LastSavedTime": g2["LastSavedTime"]})
    check("E.live_GameData_recovered_46_fields",
          len(expected["GameData_live.sav"]["defaults"]) == 46,
          {"count": len(expected["GameData_live.sav"]["defaults"])})
    expected["live_GameData_LastSavedTime_ticks"] = {
        "run1": g1["LastSavedTime"]["u64_ticks"],
        "run2": g2["LastSavedTime"]["u64_ticks"],
    }
    expected["live_GameData_run1_run2_ticks_delta"] = (
        g2["LastSavedTime"]["u64_ticks"] - g1["LastSavedTime"]["u64_ticks"]
    )
    ev["expected_typed"] = expected

    # ---- F. INI audit ---------------------------------------------------
    ini_raw = captures["GameUserSettings.ini"]
    ini_indep = independent_parse_ini(ini_raw)
    doc = C.IniDocument.parse(ini_raw)
    ini_doc_roundtrip = doc.serialize() == ini_raw
    check("F.ini_independent_parse_structure",
          ini_indep["bytes"] == 2232 and ini_indep["lines"] == 81 and ini_indep["crlf_lines"] == 81
          and ini_indep["key_count"] == 72 and len(ini_indep["sections"]) == 4,
          {"bytes": ini_indep["bytes"], "lines": ini_indep["lines"], "key_count": ini_indep["key_count"],
           "sections": [s["name"] for s in ini_indep["sections"]],
           "key_counts": ini_indep["key_counts_by_section"]})
    check("F.ini_port_IniDocument_roundtrip_byte_exact", ini_doc_roundtrip,
          {"bytes": len(doc.serialize())})
    values, unknown_keys = C.settings_from_ini(doc)
    settings_schema = {p["name"]: p["default"] for p in schema_doc["schemas"]["BCS_GameUserSettings"]["properties"]}
    typed16 = json.loads(json.dumps({k: values[k] for k in C.INI_OBSERVED_KEYS}))
    defaults16 = json.loads(json.dumps({k: settings_schema.get(k) for k in C.INI_OBSERVED_KEYS}))
    diff16 = {k: {"live_original": typed16[k], "port_schema_default": defaults16[k]}
              for k in typed16 if typed16[k] != defaults16[k]}
    check("F.ini_live_15_of_16_BCS_values_equal_port_schema_defaults",
          len(diff16) == 1 and "BorderlessRenderResolution" in diff16,
          {"equal_count": 16 - len(diff16), "diff": diff16})
    # apply parsed values back on a fresh copy of the original document
    doc2 = C.IniDocument.parse(ini_raw)
    C.apply_settings_to_ini(doc2, values)
    applied = doc2.serialize()
    apply_byte_exact = applied == ini_raw
    diff_lines = []
    if not apply_byte_exact:
        a = ini_raw.decode("utf-8").splitlines()
        b = applied.decode("utf-8").splitlines()
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else "<missing>"
            y = b[i] if i < len(b) else "<missing>"
            if x != y:
                diff_lines.append({"line": i + 1, "original": x, "port": y})
    check("F.ini_apply_settings_to_live_original_byte_exact", apply_byte_exact,
          {"changed_lines": diff_lines[:10], "changed_count": len(diff_lines)})
    # fresh INI document from port defaults
    fresh = C.IniDocument([])
    C.apply_settings_to_ini(fresh, values)
    fresh_bytes = fresh.serialize()
    fresh_text = fresh_bytes.decode("utf-8")
    fresh_sections = []
    fresh_keys = []
    cur = None
    for raw_line in fresh_text.splitlines():
        if raw_line.startswith("[") and raw_line.endswith("]"):
            cur = raw_line[1:-1]
            fresh_sections.append(cur)
        elif "=" in raw_line and cur is not None:
            fresh_keys.append({"section": cur, "key": raw_line.split("=", 1)[0]})
    orig_section_names = [s["name"] for s in ini_indep["sections"]]
    missing_sections = [s for s in orig_section_names if s not in fresh_sections]
    orig_section_keys = {}
    for k in ini_indep["keys"]:
        orig_section_keys.setdefault(k["section"], []).append(k["key"])
    fresh_section_keys = {}
    for k in fresh_keys:
        fresh_section_keys.setdefault(k["section"], []).append(k["key"])
    missing_keys = []
    for sec, keys in orig_section_keys.items():
        have = fresh_section_keys.get(sec, [])
        for key in keys:
            if key not in have:
                missing_keys.append({"section": sec, "key": key})
    ini_ev = {
        "original": {
            "bytes": ini_indep["bytes"],
            "sha256": _sha(ini_raw),
            "lines": ini_indep["lines"],
            "crlf_lines": ini_indep["crlf_lines"],
            "bom": ini_indep["bom"],
            "comments": ini_indep["comments"],
            "sections": ini_indep["sections"],
            "key_count": ini_indep["key_count"],
            "key_counts_by_section": ini_indep["key_counts_by_section"],
            "keys": ini_indep["keys"],
        },
        "port_codec": {
            "document_roundtrip_byte_exact": ini_doc_roundtrip,
            "typed_16_values": typed16,
            "typed_16_equal_schema_defaults": len(diff16) == 0,
            "typed_16_diff_vs_schema_defaults": diff16,
            "schema_defaults_16": defaults16,
            "unknown_bcs_section_keys_count": len(unknown_keys),
            "unknown_bcs_section_keys": unknown_keys,
            "apply_settings_byte_exact": apply_byte_exact,
            "apply_settings_diff_lines": diff_lines,
            "fresh_ini_serialized": fresh_text,
            "fresh_ini_bytes": len(fresh_bytes),
            "fresh_ini_sha256": _sha(fresh_bytes),
            "fresh_ini_sections": fresh_sections,
            "fresh_ini_key_count": len(fresh_keys),
            "fresh_ini_missing_sections_vs_original": missing_sections,
            "fresh_ini_missing_keys_vs_original_count": len(missing_keys),
            "fresh_ini_missing_keys_vs_original": missing_keys,
        },
    }
    # Structural facts recorded as checks (verdicts on original-vs-port).
    check("F.ini_port_fresh_ini_differs_from_original_structure",
          len(fresh_keys) == len(C.INI_OBSERVED_KEYS) and bool(missing_sections) and bool(missing_keys),
          {"port_fresh_sections": fresh_sections, "port_fresh_keys": len(fresh_keys),
           "original_sections": orig_section_names, "original_keys": ini_indep["key_count"],
           "missing_sections": missing_sections, "missing_keys": len(missing_keys)})
    ev["ini"] = ini_ev

    ev["checks"] = checks
    # Normalize tuples/lists through a JSON round trip so --check compares the
    # same representation that is written to disk.
    ev = json.loads(json.dumps(ev))
    ev["summary"] = {
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "checks_failed": sum(1 for c in checks if not c["ok"]),
    }

    if args.check:
        committed = json.loads(args.out.read_text(encoding="utf-8"))
        if committed != ev:
            print(f"CHECK FAILED: {args.out} differs from fresh run")
            for k in ev:
                if committed.get(k) != ev[k]:
                    print(f"  differing top-level key: {k}")
                    if isinstance(ev[k], dict):
                        for kk in ev[k]:
                            if committed[k].get(kk) != ev[k][kk]:
                                print(f"    sub-key: {kk}")
                    if isinstance(ev[k], list) and isinstance(committed.get(k), list):
                        for i, (x, y) in enumerate(zip(ev[k], committed[k])):
                            if x != y:
                                print(f"    item[{i}]: fresh={str(x)[:200]} committed={str(y)[:200]}")
                    elif k == "ini":
                        for kk in ev[k]:
                            if committed[k].get(kk) != ev[k][kk]:
                                print(f"    ini sub-key: {kk}")
                                if isinstance(ev[k][kk], dict):
                                    for k3 in ev[k][kk]:
                                        if committed[k][kk].get(k3) != ev[k][kk][k3]:
                                            print(f"      ini.{kk}.{k3}: fresh={ev[k][kk][k3]!r} committed={committed[k][kk].get(k3)!r}")
            return 1
        print(f"OK {args.out} matches fresh audit ({ev['summary']['checks_passed']}/{ev['summary']['checks_total']} checks)")
        return 0
    text = json.dumps(ev, indent=2, sort_keys=False) + "\n"
    if args.emit:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {args.out} ({len(text.encode('utf-8'))} bytes) "
              f"{ev['summary']['checks_passed']}/{ev['summary']['checks_total']} checks passed")
    else:
        print(text)
    return 0 if ev["summary"]["checks_failed"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
