#!/usr/bin/env python3
"""fix12 helper (agent-49): original-exe proof for Op/Value condition defaults.

Resolves the R2-1 question from the fix12 round-2 review: when a decoded
``BCS_ChobiCondition_*`` export omits ``Value`` (for example ``CS_Battle_Lose``
export 25, ``BCS_ChobiCondition_RemainLife_0``, properties ``[]``), what does
the original shipping game compare against?

The original executable's constructors for the Op/Value condition classes
write ``byte[obj+0x38] = 0`` (``ECBS_CompareOp::Equal``, 0x14448d300 maps
0..5 to ==, !=, <, <=, >, >=) and ``dword[obj+0x3c] = 1`` (``Value = 1``):

  * ``BCS_ChobiCondition_RemainLife``       ctor 0x144d92740
  * ``BCS_ChobiCondition_GameLevel``        ctor 0x144d91930
  * ``BCS_ChobiCondition_ChallengeBGMLevel`` ctor 0x144d90a20
  * ``BCS_ChobiCondition_CurrentPhase``     ctor 0x144d90c90
  * ``BCS_ChobiCondition_FamTableLevel``    ctor 0x144d916e0
  * ``CBS_Condition_ResultIndex``           ctor 0x14448f6f0 (docs U17)

Each constructor is 55 bytes (``.pdata`` anchored) and contains the exact store
sequences ``c6 43 38 00`` at function offset 32 and
``c7 43 3c 01 00 00 00`` at function offset 42.  Therefore an omitted ``Value``
compares against 1, never 0: ``RemainLife == 0`` must NOT satisfy
``CS_Battle_Lose`` export 25; ``RemainLife == 1`` selects Case_0 (export 28,
EVE_021_000/EVE_021_010).

Inputs:
  * ``analysis/gameplay/event_scripts_decoded.json`` (source occurrence table,
    read directly, no repo imports);
  * the original shipping executable (never committed):
      PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
      151,393,064 B
      sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
      image base 0x140000000
    Default path:
      C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\...exe
    (override with --exe or DG_ORIGINAL_EXE; --skip-exe runs offline only).

Deterministic output (no timestamps): ``--json-out`` writes the evidence JSON,
``--check`` compares against committed evidence, ``--check-offline`` validates
only the decoded-data half when the original exe is unavailable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12.condition_default_probe/1"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PINNED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PINNED_EXE_BYTES = 151393064
PINNED_SCRIPTS_SHA256 = "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"

TRACKED_CLASSES = [
    "BCS_ChobiCondition_RemainLife",
    "BCS_ChobiCondition_GameLevel",
    "BCS_ChobiCondition_ChallengeBGMLevel",
    "BCS_ChobiCondition_CurrentPhase",
    "BCS_ChobiCondition_FamTableLevel",
]

# total / propertyless occurrence counts across the 126 decoded scripts.
EXPECTED_OCCURRENCES = {
    "BCS_ChobiCondition_RemainLife": {"total": 6, "propertyless": 2},
    "BCS_ChobiCondition_GameLevel": {"total": 31, "propertyless": 2},
    "BCS_ChobiCondition_ChallengeBGMLevel": {"total": 3, "propertyless": 1},
    "BCS_ChobiCondition_CurrentPhase": {"total": 30, "propertyless": 5},
    "BCS_ChobiCondition_FamTableLevel": {"total": 14, "propertyless": 0},
}

# (asset name suffix, export_index, class, required property names/values or None)
EXPECTED_KEY_USES = [
    ("CS_Battle_Lose", 25, "BCS_ChobiCondition_RemainLife", {"Op": None, "Value": None}),
    ("CS_Search_DoorToBar", 44, "BCS_ChobiCondition_RemainLife", {"Op": None, "Value": None}),
    ("CS_Search_BarDrinkTalk", 843, "BCS_ChobiCondition_GameLevel", {"Op": None, "Value": None}),
    ("CS_Serach_ConfirmFinishSearch", 12, "BCS_ChobiCondition_GameLevel", {"Op": None, "Value": None}),
    ("CS_Search_FamTalk_Normal", 144, "BCS_ChobiCondition_ChallengeBGMLevel",
     {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": None}),
    ("CS_Battle_Bottle_Wait_Select", 91, "BCS_ChobiCondition_CurrentPhase",
     {"Op": None, "Value": None}),
]

# class, ctor VA, .pdata size, sha256 of the full 55-byte constructor.
CTOR_SPECS = [
    ("BCS_ChobiCondition_RemainLife", 0x144D92740, 55,
     "f74490d3a52e177208355516598f659e44b0744f89a8d0cedfc261dd9df887fa"),
    ("BCS_ChobiCondition_GameLevel", 0x144D91930, 55,
     "eff3fa446b8cba1f5520b1a2ad2e73a658573fb2ab0b2fce68aad610f053572a"),
    ("BCS_ChobiCondition_ChallengeBGMLevel", 0x144D90A20, 55,
     "c2effb7cf287fed7a2116d31f802932826f2190378b861bf7bb3978edeec0e9f"),
    ("BCS_ChobiCondition_CurrentPhase", 0x144D90C90, 55,
     "c4825b4f5b162304cc27b4b9ab135982c7f7c9ee9f9fe248f61ef58f3965bfc6"),
    ("BCS_ChobiCondition_FamTableLevel", 0x144D916E0, 55,
     "cec21e526959981e4f0a0a9a9a11a485a78856fe1f10875483a80b805760de9d"),
    ("CBS_Condition_ResultIndex", 0x14448F6F0, 55,
     "516efecf7582aa9ee3ef9e40d8bc4ad7e82fd32109d71fb99690b15205e78edf"),
]

OP_STORE_OFFSET = 32
VALUE_STORE_OFFSET = 42
OP_STORE_BYTES = bytes.fromhex("c6433800")
VALUE_STORE_BYTES = bytes.fromhex("c7433c01000000")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def canonical_sha256(obj) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(raw)


class PEImage:
    """Minimal stdlib PE32+ parser (sections + .pdata exception directory)."""

    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.size = len(self.data)
        self.sha256 = sha256_bytes(self.data)
        data = self.data
        if data[:2] != b"MZ":
            raise ValueError(f"{path}: not an MZ executable")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            raise ValueError(f"{path}: missing PE signature")
        self.pe_offset = pe
        coff = pe + 4
        self.machine = struct.unpack_from("<H", data, coff)[0]
        sections_count = struct.unpack_from("<H", data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"{path}: expected PE32+ magic 0x20b, got {magic:#x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.sections = []
        so = opt + opt_size
        for _ in range(sections_count):
            name = data[so:so + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vrva, rawsize, rawptr = struct.unpack_from("<IIII", data, so + 8)
            self.sections.append((name, vsize, vrva, rawsize, rawptr))
            so += 40
        data_dir = opt + 112
        exc_rva, exc_size = struct.unpack_from("<II", data, data_dir + 3 * 8)
        self.pdata = {}
        exc_off = self.rva_to_off(exc_rva)
        if exc_off is None:
            raise ValueError("exception directory (.pdata) not mapped")
        for i in range(exc_size // 12):
            b, e, u = struct.unpack_from("<III", data, exc_off + i * 12)
            if e >= b:
                self.pdata[b] = {"size": e - b, "unwind_rva": hex(u)}

    def rva_to_off(self, rva: int):
        for _name, vsize, vrva, rawsize, rawptr in self.sections:
            if vrva <= rva < vrva + max(vsize, rawsize):
                delta = rva - vrva
                if delta < rawsize:
                    return rawptr + delta
        return None

    def section_of_rva(self, rva: int):
        for name, vsize, vrva, rawsize, _rawptr in self.sections:
            if vrva <= rva < vrva + max(vsize, rawsize):
                return name
        return None


def build_offline(repo: Path, scripts_json: Path) -> dict:
    raw = scripts_json.read_bytes()
    decoded = json.loads(raw.decode("utf-8"))
    occurrences = {c: {"total": 0, "propertyless": 0} for c in TRACKED_CLASSES}
    propertyless = []
    for asset in decoded["assets"]:
        asset_path = asset.get("asset_path", "")
        for exp in asset.get("exports", []):
            cls = exp.get("class_name")
            if cls not in occurrences:
                continue
            occurrences[cls]["total"] += 1
            props = {p["name"]: p.get("value") for p in (exp.get("properties") or [])}
            if "Value" not in props:
                occurrences[cls]["propertyless"] += 1
                propertyless.append({
                    "asset_path": asset_path,
                    "export_index": exp["export_index"],
                    "export_name": exp.get("name"),
                    "class_name": cls,
                    "properties": {k: props[k] for k in sorted(props)},
                })
    propertyless.sort(key=lambda x: (x["asset_path"], x["export_index"]))

    checks = []
    for cls in TRACKED_CLASSES:
        exp = EXPECTED_OCCURRENCES[cls]
        act = occurrences[cls]
        checks.append({
            "id": f"offline.occurrences.{cls}",
            "ok": act == exp,
            "expected": exp,
            "actual": act,
        })

    key_uses = []
    for suffix, idx, cls, want in EXPECTED_KEY_USES:
        match = None
        for asset in decoded["assets"]:
            ap = asset.get("asset_path", "")
            if not ap.endswith(suffix):
                continue
            for exp in asset.get("exports", []):
                if exp["export_index"] == idx:
                    props = {p["name"]: p.get("value") for p in (exp.get("properties") or [])}
                    match = {
                        "asset_path": ap,
                        "export_index": idx,
                        "export_name": exp.get("name"),
                        "class_name": exp.get("class_name"),
                        "properties": {k: props[k] for k in sorted(props)},
                        "value_property_present": "Value" in props,
                    }
                    break
            if match is not None:
                break
        ok = (
            match is not None
            and match["class_name"] == cls
            and match["value_property_present"] is False
            and (want.get("Op") is None or match["properties"].get("Op") == want["Op"])
        )
        key_uses.append({"expected": {"asset_suffix": suffix, "export_index": idx,
                                      "class_name": cls, **want},
                         "actual": match, "ok": ok})
        checks.append({
            "id": f"offline.key_use.{suffix}.{idx}",
            "ok": ok,
            "expected": {"class_name": cls, **want},
            "actual": match,
        })

    return {
        "event_scripts_decoded": {
            "path": "analysis/gameplay/event_scripts_decoded.json",
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "sha256_match": sha256_bytes(raw) == PINNED_SCRIPTS_SHA256,
            "assets": len(decoded["assets"]),
        },
        "tracked_classes": TRACKED_CLASSES,
        "occurrences": occurrences,
        "propertyless_total": len(propertyless),
        "propertyless": propertyless,
        "key_uses": key_uses,
        "checks": checks,
    }


def probe_exe(exe_path: Path) -> dict:
    pe = PEImage(exe_path)
    ctors = []
    checks = []
    for cls, va, pdata_size, want_sha in CTOR_SPECS:
        rva = va - pe.image_base
        off = pe.rva_to_off(rva)
        pd = pe.pdata.get(rva)
        actual_pdata_size = pd["size"] if pd else None
        code = b""
        if off is not None and actual_pdata_size:
            code = pe.data[off:off + actual_pdata_size]
        op_off = code.find(OP_STORE_BYTES)
        val_off = code.find(VALUE_STORE_BYTES)
        got_sha = sha256_bytes(code) if code else ""
        ok = (
            off is not None
            and actual_pdata_size == pdata_size
            and got_sha == want_sha
            and op_off == OP_STORE_OFFSET
            and val_off == VALUE_STORE_OFFSET
        )
        rec = {
            "class_name": cls,
            "ctor_va": hex(va),
            "rva": hex(rva),
            "file_offset": hex(off) if off is not None else None,
            "section": pe.section_of_rva(rva),
            "pdata_size": actual_pdata_size,
            "expected_pdata_size": pdata_size,
            "bytes_sha256": got_sha,
            "expected_bytes_sha256": want_sha,
            "full_bytes_hex": code.hex(),
            "op_store": {
                "offset": op_off,
                "expected_offset": OP_STORE_OFFSET,
                "bytes_hex": code[op_off:op_off + len(OP_STORE_BYTES)].hex() if op_off >= 0 else None,
                "field": "byte[obj+0x38]",
                "decoded_instruction": "mov byte ptr [rbx+0x38], 0",
                "value": 0,
                "enum": "ECBS_CompareOp::Equal",
            },
            "value_store": {
                "offset": val_off,
                "expected_offset": VALUE_STORE_OFFSET,
                "bytes_hex": code[val_off:val_off + len(VALUE_STORE_BYTES)].hex() if val_off >= 0 else None,
                "field": "dword[obj+0x3c]",
                "decoded_instruction": "mov dword ptr [rbx+0x3c], 1",
                "value": 1,
            },
            "ok": ok,
        }
        ctors.append(rec)
        checks.append({
            "id": f"exe.ctor.{cls}",
            "ok": ok,
            "expected": {
                "va": hex(va),
                "pdata_size": pdata_size,
                "bytes_sha256": want_sha,
                "op_store_offset": OP_STORE_OFFSET,
                "value_store_offset": VALUE_STORE_OFFSET,
            },
            "actual": {
                "va": hex(va),
                "pdata_size": actual_pdata_size,
                "bytes_sha256": got_sha,
                "op_store_offset": op_off,
                "value_store_offset": val_off,
            },
        })
    exe = {
        "status": "CHECKED",
        "file_name": exe_path.name,
        "bytes": pe.size,
        "expected_bytes": PINNED_EXE_BYTES,
        "sha256": pe.sha256,
        "expected_sha256": PINNED_EXE_SHA256,
        "sha256_match": pe.sha256 == PINNED_EXE_SHA256,
        "image_base": hex(pe.image_base),
        "pe_offset": hex(pe.pe_offset),
        "machine": hex(pe.machine),
        "constructors": ctors,
        "checks": checks,
    }
    checks = [{"id": "exe.size_and_sha256", "ok": pe.size == PINNED_EXE_BYTES and pe.sha256 == PINNED_EXE_SHA256,
               "expected": {"bytes": PINNED_EXE_BYTES, "sha256": PINNED_EXE_SHA256},
               "actual": {"bytes": pe.size, "sha256": pe.sha256}}] + checks
    exe["checks"] = checks
    return exe


def build_probe(repo: Path, scripts_json: Path, exe_path: Path | None, skip_exe: bool) -> dict:
    offline = build_offline(repo, scripts_json)
    if skip_exe:
        exe = {"status": "SKIPPED", "checks": []}
    else:
        if exe_path is None or not exe_path.exists():
            raise FileNotFoundError(f"original exe not found: {exe_path}")
        exe = probe_exe(exe_path)
    probe = {
        "schema": SCHEMA,
        "generator": "tools/parity/fix12_condition_default_probe.py",
        "source": {
            "event_scripts_decoded": offline["event_scripts_decoded"],
            "exe": {k: v for k, v in exe.items() if k not in ("constructors", "checks")},
        },
        "offline": offline,
        "exe": exe,
        "checks": {"offline_checks": offline["checks"], "exe_checks": exe["checks"]},
    }
    canon = dict(probe)
    canon.pop("probe_canonical_sha256", None)
    probe["probe_canonical_sha256"] = canonical_sha256(canon)
    return probe


def diff_paths(ref, gen, path="$", out=None, limit=25):
    if out is None:
        out = []
    if len(out) >= limit:
        return out
    if type(ref) is not type(gen):
        out.append({"path": path, "ref": repr(ref)[:160], "generated": repr(gen)[:160]})
        return out
    if isinstance(ref, dict):
        for k in sorted(set(ref) | set(gen)):
            if k not in ref:
                out.append({"path": f"{path}.{k}", "ref": "<missing>", "generated": repr(gen[k])[:160]})
            elif k not in gen:
                out.append({"path": f"{path}.{k}", "ref": repr(ref[k])[:160], "generated": "<missing>"})
            else:
                diff_paths(ref[k], gen[k], f"{path}.{k}", out, limit)
            if len(out) >= limit:
                break
    elif isinstance(ref, list):
        if len(ref) != len(gen):
            out.append({"path": f"{path}.length", "ref": len(ref), "generated": len(gen)})
        for i in range(min(len(ref), len(gen))):
            diff_paths(ref[i], gen[i], f"{path}[{i}]", out, limit)
            if len(out) >= limit:
                break
    else:
        if ref != gen:
            out.append({"path": path, "ref": repr(ref)[:160], "generated": repr(gen)[:160]})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repository root (default: cwd)")
    ap.add_argument("--scripts-json", default="", help="event_scripts_decoded.json path")
    ap.add_argument("--exe", default="", help="original shipping exe path (default: env DG_ORIGINAL_EXE or cache path)")
    ap.add_argument("--skip-exe", action="store_true", help="check decoded-data half only (no exe)")
    ap.add_argument("--json-out", default="", help="write deterministic probe JSON to this path")
    ap.add_argument("--check", default="", help="compare generated probe against reference JSON")
    ap.add_argument("--check-offline", default="", help="compare only offline section against reference JSON")
    ap.add_argument("--quiet", action="store_true", help="only print failures and final status")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    scripts_json = (Path(args.scripts_json) if args.scripts_json
                    else repo / "analysis" / "gameplay" / "event_scripts_decoded.json")
    if args.skip_exe or args.check_offline:
        exe_path = None
    else:
        exe_arg = args.exe or os.environ.get("DG_ORIGINAL_EXE", "") or str(DEFAULT_EXE)
        exe_path = Path(exe_arg)
    try:
        probe = build_probe(repo, scripts_json, exe_path, args.skip_exe or bool(args.check_offline))
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    offline_checks = probe["checks"]["offline_checks"]
    exe_checks = probe["checks"]["exe_checks"]
    failed_offline = [c for c in offline_checks if not c["ok"]]
    failed_exe = [c for c in exe_checks if not c["ok"]]

    if not args.quiet:
        src = probe["source"]["event_scripts_decoded"]
        print(f"event_scripts_decoded sha256={src['sha256']} bytes={src['bytes']} assets={src['assets']}")
        for cls in TRACKED_CLASSES:
            occ = probe["offline"]["occurrences"][cls]
            print(f"{cls}: total={occ['total']} propertyless={occ['propertyless']}")
        print(f"propertyless_total={probe['offline']['propertyless_total']}")
        if probe["exe"].get("status") == "CHECKED":
            exe = probe["exe"]
            ok_n = sum(1 for c in exe["constructors"] if c["ok"])
            print(f"exe sha256={exe['sha256']} match={exe['sha256_match']} "
                  f"constructors_ok={ok_n}/{len(exe['constructors'])}")
        else:
            print("exe: SKIPPED")
        print(f"offline_checks={sum(1 for c in offline_checks if c['ok'])}/{len(offline_checks)} "
              f"exe_checks={sum(1 for c in exe_checks if c['ok'])}/{len(exe_checks)} "
              f"probe_canonical_sha256={probe['probe_canonical_sha256']}")

    for c in failed_offline + failed_exe:
        print(f"FAIL {c['id']}")
        print(f"     expected={json.dumps(c['expected'], ensure_ascii=False)[:400]}")
        print(f"     actual  ={json.dumps(c['actual'], ensure_ascii=False)[:400]}")

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(probe, indent=1, ensure_ascii=False) + "\n"
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"wrote {out_path} bytes={out_path.stat().st_size} sha256={sha256_file(out_path)}")

    rc = 0 if not (failed_offline or failed_exe) else 1

    if args.check_offline:
        ref_path = Path(args.check_offline)
        if not ref_path.exists():
            print(f"ERROR: reference JSON not found: {ref_path}", file=sys.stderr)
            return 2
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        diffs = diff_paths(ref.get("offline"), probe["offline"], "$.offline")
        if diffs:
            for d in diffs:
                print(f"DIFF {d['path']}: ref={d['ref']} generated={d['generated']}")
            return 1
        print(f"OFFLINE CHECK PASS: decoded usage matches {ref_path} "
              f"(offline_checks={sum(1 for c in offline_checks if c['ok'])}/{len(offline_checks)})")
    elif args.check:
        ref_path = Path(args.check)
        if not ref_path.exists():
            print(f"ERROR: reference JSON not found: {ref_path}", file=sys.stderr)
            return 2
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        diffs = diff_paths(ref, probe)
        if diffs:
            for d in diffs:
                print(f"DIFF {d['path']}: ref={d['ref']} generated={d['generated']}")
            return 1
        print(f"CHECK PASS: generated probe matches {ref_path} "
              f"(offline_checks={sum(1 for c in offline_checks if c['ok'])}/{len(offline_checks)} "
              f"exe_checks={sum(1 for c in exe_checks if c['ok'])}/{len(exe_checks)})")

    if rc == 0 and not args.quiet:
        print(f"PASS: {sum(1 for c in offline_checks if c['ok'])}/{len(offline_checks)} offline checks, "
              f"{sum(1 for c in exe_checks if c['ok'])}/{len(exe_checks)} exe checks")
    return rc


if __name__ == "__main__":
    sys.exit(main())
