#!/usr/bin/env python3
"""Differential conformance harness: p12 Python codec vs p73 C++ codec (p45 helper agent-12).

Reads the p12 reference codec from a checkout/worktree
(``tools/gameplay/bcs_save_codec.py``) and compiles the p73 ``dg_save`` C++
sources (``src/save``) with ``tools/rev/p45_agent12_p73_driver.cpp``, then
feeds both the same inputs:

  * all p12 + p73 ``.sav`` fixtures (generic GVAS + typed load + canonical
    re-serialization)
  * every committed live-vector INI (tests/rev/p45_agent12_live/*.ini) plus
    the p12/p73 static INI fixtures (document parse/serialize, typed BCS
    settings extraction, apply-to-document re-serialization)

and writes a compact deterministic JSON report comparing success/error codes,
typed values, unknown-field lists and exact output bytes.

Usage:
  python tools/rev/p45_agent12_conformance.py \
      --p12-root C:/Users/RDP/AppData/Local/Temp/opencode/p12 \
      --p73-root C:/Users/RDP/AppData/Local/Temp/opencode/p73 \
      --out analysis/rev/p45_agent12_conformance.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def norm_error_code(code: str) -> str:
    return "".join(ch for ch in code.lower() if ch.isalnum())


def round_float(x: float) -> Any:
    if math.isnan(x):
        return "nan"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    s = f"{x:.9g}"
    try:
        return float(s)
    except ValueError:
        return s


def norm_p12_value(value: Any, StructValue: type) -> Any:
    if isinstance(value, StructValue):
        return {k: norm_p12_value(v, StructValue) for k, v in value.values.items()}
    if isinstance(value, dict):
        return {str(k): norm_p12_value(v, StructValue) for k, v in value.items()}
    if isinstance(value, list):
        return [norm_p12_value(v, StructValue) for v in value]
    if isinstance(value, tuple):
        return [norm_p12_value(v, StructValue) for v in value]
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return round_float(value)
    return value


def deep_equal(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, float) and isinstance(b, float):
            if math.isnan(a) and math.isnan(b):
                return True
        return float(a) == float(b)
    if type(a) is not type(b):
        # int/float handled above; str vs other mismatch
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(deep_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(deep_equal(x, y) for x, y in zip(a, b))
    return a == b


def first_diff_offset(a: bytes, b: bytes) -> int | None:
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return i
    if len(a) != len(b):
        return n
    return None


def ini_semantic_view(data: bytes) -> dict[str, dict[str, list[str]]]:
    """Section -> key -> ordered values, independent of codec line models.

    Used to decide whether two serialized INI documents carry the same
    settings even when inserted missing keys land in a different position
    (p12 inserts in schema order, p73 appends at the end of the section).
    Section headers are compared verbatim inside the brackets so that a
    trailing-space header such as ``[BCS ]`` stays distinct from ``[BCS]``.
    """
    text = data.decode("utf-8", errors="replace")
    if text.startswith("\ufeff"):
        text = text[1:]
    sections: dict[str, dict[str, list[str]]] = {"": {}}
    current = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections.setdefault(current, {})
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            sections.setdefault(current, {}).setdefault(key.strip(), []).append(value.strip())
    return {s: k
            for s, k in sections.items() if k}


def semantic_view_diff(a: bytes, b: bytes, limit: int = 20) -> list[dict]:
    va = ini_semantic_view(a)
    vb = ini_semantic_view(b)
    diffs = []
    for sec in sorted(set(va) | set(vb)):
        ka = va.get(sec, {})
        kb = vb.get(sec, {})
        for key in sorted(set(ka) | set(kb)):
            if ka.get(key) != kb.get(key):
                diffs.append(
                    {"section": sec, "key": key, "p12": ka.get(key), "p73": kb.get(key)}
                )
                if len(diffs) >= limit:
                    return diffs
    return diffs


def load_p12_module(p12_root: Path):
    codec_path = p12_root / "tools" / "gameplay" / "bcs_save_codec.py"
    if not codec_path.is_file():
        raise SystemExit(f"p12 codec not found: {codec_path}")
    spec = importlib.util.spec_from_file_location("p45_agent12_p12_codec", codec_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod, codec_path


def build_driver(p73_root: Path, repo_root: Path, work_dir: Path, cxx: str) -> tuple[Path, dict]:
    src_dir = p73_root / "src" / "save"
    driver_src = repo_root / "tools" / "rev" / "p45_agent12_p73_driver.cpp"
    if not src_dir.is_dir():
        raise SystemExit(f"p73 src/save not found: {src_dir}")
    if not driver_src.is_file():
        raise SystemExit(f"driver source not found: {driver_src}")
    out_exe = work_dir / "p45_agent12_p73_driver.exe"
    sources = sorted((src_dir / "src").glob("*.cpp"))
    if not sources:
        raise SystemExit(f"no p73 sources in {src_dir / 'src'}")
    cmd = [
        cxx,
        "-std=c++17",
        "-O1",
        "-I",
        str(src_dir / "include"),
        str(driver_src),
        *[str(s) for s in sources],
        "-o",
        str(out_exe),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_exe.is_file():
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        raise SystemExit(f"failed to compile p73 driver (exit {proc.returncode})")
    ver = subprocess.run([cxx, "--version"], capture_output=True, text=True)
    info = {
        "cxx": cxx,
        "cxx_version": (ver.stdout or ver.stderr).splitlines()[0].strip() if (ver.stdout or ver.stderr) else "",
        "driver_source_sha256": sha256_file(driver_src),
        "driver_exe_sha256": sha256_file(out_exe),
        "p73_source_count": len(sources),
        "p73_sources_sha256": sha256_bytes(
            b"".join(s.name.encode() + b"\0" + sha256_file(s).encode() + b"\n" for s in sources)
        ),
    }
    return out_exe, info


def run_p73_driver(driver: Path, args: list[str]) -> tuple[dict | None, str | None]:
    proc = subprocess.run([str(driver), *args], capture_output=True)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return None, f"driver exit {proc.returncode}: {err[:400]}"
    text = proc.stdout.decode("utf-8", errors="replace").strip()
    line = text.splitlines()[-1] if text else ""
    try:
        return json.loads(line), None
    except json.JSONDecodeError as exc:
        return None, f"driver JSON error: {exc}: {line[:300]}"


def p12_gvas_case(p12, data: bytes, resave_path: Path) -> dict:
    rec: dict[str, Any] = {}
    # generic
    try:
        doc = p12.parse_gvas(data)
        rec["generic_ok"] = True
        rec["class_name"] = doc.header.class_name.text
        rec["header"] = {
            "file_version": doc.header.file_version,
            "ue4_version": doc.header.ue4_version,
            "ue5_version": doc.header.ue5_version,
            "engine_major": doc.header.engine_major,
            "engine_minor": doc.header.engine_minor,
            "engine_patch": doc.header.engine_patch,
            "engine_changelist": doc.header.engine_changelist,
            "engine_branch": doc.header.engine_branch.text,
            "custom_version_format": doc.header.custom_version_format,
            "custom_version_count": len(doc.header.custom_versions),
            "class_name": doc.header.class_name.text,
        }
        rec["class_leading_byte"] = doc.class_leading_byte
        rec["trailer_hex"] = doc.trailer.hex()
        rec["properties_count"] = len(doc.properties)
    except p12.CodecError as exc:
        rec["generic_ok"] = False
        rec["error_code"] = exc.code
        rec["error"] = exc.message
    except Exception as exc:  # pragma: no cover - defensive
        rec["generic_ok"] = False
        rec["error_code"] = "OTHER"
        rec["error"] = f"{type(exc).__name__}: {exc}"
    # tolerant generic (diagnostic only)
    try:
        p12.parse_gvas(data, p12.ORIGINAL_TOLERANT_POLICY)
        rec["generic_tolerant_ok"] = True
    except p12.CodecError as exc:
        rec["generic_tolerant_ok"] = False
        rec["generic_tolerant_error_code"] = exc.code
    except Exception as exc:
        rec["generic_tolerant_ok"] = False
        rec["generic_tolerant_error_code"] = "OTHER"
        rec["generic_tolerant_error"] = str(exc)
    # typed strict
    try:
        tf = p12.load_typed(data)
        rec["typed_ok"] = True
        rec["schema"] = tf.schema_name
        rec["values"] = {
            k: norm_p12_value(v, p12.StructValue) for k, v in tf.values.items()
        }
        rec["unknown_fields"] = tf.unknown_paths()
        try:
            out = p12.save_typed(tf)
            resave_path.write_bytes(out)
            rec["resave_len"] = len(out)
            rec["resave_sha256"] = sha256_bytes(out)
            rec["resave_equals_input"] = out == data
        except p12.CodecError as exc:
            rec["resave_error_code"] = exc.code
            rec["resave_error"] = exc.message
        except Exception as exc:
            rec["resave_error_code"] = "OTHER"
            rec["resave_error"] = f"{type(exc).__name__}: {exc}"
    except p12.CodecError as exc:
        rec["typed_ok"] = False
        rec["typed_error_code"] = exc.code
        rec["typed_error"] = exc.message
    except Exception as exc:
        rec["typed_ok"] = False
        rec["typed_error_code"] = "OTHER"
        rec["typed_error"] = f"{type(exc).__name__}: {exc}"
    # tolerant typed (diagnostic only)
    try:
        tf = p12.load_typed(data, p12.ORIGINAL_TOLERANT_POLICY)
        rec["typed_tolerant_ok"] = True
        rec["typed_tolerant_schema"] = tf.schema_name
    except p12.CodecError as exc:
        rec["typed_tolerant_ok"] = False
        rec["typed_tolerant_error_code"] = exc.code
    except Exception as exc:
        rec["typed_tolerant_ok"] = False
        rec["typed_tolerant_error_code"] = "OTHER"
    return rec


def compare_gvas_case(
    name: str,
    paths: dict[str, Path],
    data: bytes,
    p12_rec: dict,
    p73_rec: dict,
    resave_p12: bytes | None,
    resave_p73: bytes | None,
) -> dict:
    ag: dict[str, Any] = {}
    ag["generic_ok_agree"] = p12_rec.get("generic_ok") == p73_rec.get("generic_ok")
    if p12_rec.get("generic_ok") and p73_rec.get("generic_ok"):
        ag["class_name_agree"] = p12_rec.get("class_name") == p73_rec.get("class_name")
        ag["header_equal"] = deep_equal(p12_rec.get("header"), p73_rec.get("header"))
        ag["leading_byte_agree"] = p12_rec.get("class_leading_byte") == p73_rec.get("class_leading_byte")
        ag["trailer_agree"] = p12_rec.get("trailer_hex") == p73_rec.get("trailer_hex")
        ag["properties_count_equal"] = p12_rec.get("properties_count") == p73_rec.get("properties_count")
    elif not p12_rec.get("generic_ok") and not p73_rec.get("generic_ok"):
        ag["generic_error_code_agree"] = norm_error_code(
            p12_rec.get("error_code", "")
        ) == norm_error_code(p73_rec.get("error_code", ""))
    ag["typed_ok_agree"] = p12_rec.get("typed_ok") == p73_rec.get("typed_ok")
    if p12_rec.get("typed_ok") and p73_rec.get("typed_ok"):
        ag["schema_agree"] = p12_rec.get("schema") == p73_rec.get("schema")
        ag["values_equal"] = deep_equal(p12_rec.get("values"), p73_rec.get("values"))
        if not ag["values_equal"]:
            diffs = {}
            pv = p12_rec.get("values") or {}
            qv = p73_rec.get("values") or {}
            for k in sorted(set(pv) | set(qv)):
                if not deep_equal(pv.get(k), qv.get(k)):
                    diffs[k] = {"p12": pv.get(k), "p73": qv.get(k)}
            ag["value_diffs"] = diffs
        ag["unknown_fields_equal"] = p12_rec.get("unknown_fields") == p73_rec.get("unknown_fields")
        ag["unknown_fields_set_equal"] = sorted(p12_rec.get("unknown_fields") or []) == sorted(
            p73_rec.get("unknown_fields") or []
        )
        if not ag["unknown_fields_equal"]:
            ag["unknown_fields_p12"] = p12_rec.get("unknown_fields")
            ag["unknown_fields_p73"] = p73_rec.get("unknown_fields")
        if resave_p12 is not None and resave_p73 is not None:
            ag["resave_bytes_equal"] = resave_p12 == resave_p73
            ag["resave_equals_input_p12"] = resave_p12 == data
            ag["resave_equals_input_p73"] = resave_p73 == data
            if resave_p12 != resave_p73:
                ag["resave_first_diff_offset"] = first_diff_offset(resave_p12, resave_p73)
                ag["resave_len_p12"] = len(resave_p12)
                ag["resave_len_p73"] = len(resave_p73)
        else:
            ag["resave_both_ok"] = resave_p12 is not None and resave_p73 is not None
    elif not p12_rec.get("typed_ok") and not p73_rec.get("typed_ok"):
        ag["typed_error_code_agree"] = norm_error_code(
            p12_rec.get("typed_error_code", "")
        ) == norm_error_code(p73_rec.get("typed_error_code", ""))
    informational = {
        "unknown_fields_set_equal",
        "resave_equals_input_p12",
        "resave_equals_input_p73",
    }
    all_agree = all(
        v for k, v in ag.items() if isinstance(v, bool) and k not in informational
    )
    semantic_agree = all(
        v
        for k, v in ag.items()
        if isinstance(v, bool)
        and k not in informational
        and k != "unknown_fields_equal"
    ) and ag.get("unknown_fields_set_equal", True)
    return {
        "name": name,
        "sources": sorted(paths),
        "input_bytes": len(data),
        "input_sha256": sha256_bytes(data),
        "p12": p12_rec,
        "p73": p73_rec,
        "agreements": ag,
        "all_agree": all_agree,
        "semantic_agree": semantic_agree,
    }


def p12_ini_case(p12, data: bytes) -> dict:
    rec: dict[str, Any] = {}
    try:
        doc = p12.IniDocument.parse(data)
        rec["parse_ok"] = True
        ser = doc.serialize()
        rec["serialized_len"] = len(ser)
        rec["serialized_sha256"] = sha256_bytes(ser)
        rec["serialized_equals_input"] = ser == data
    except p12.CodecError as exc:
        rec["parse_ok"] = False
        rec["error_code"] = exc.code
        rec["error"] = exc.message
        return rec
    except UnicodeDecodeError as exc:
        rec["parse_ok"] = False
        rec["error_code"] = "PARSE_ERROR"
        rec["error"] = f"UnicodeDecodeError: {exc}"
        return rec
    except Exception as exc:
        rec["parse_ok"] = False
        rec["error_code"] = "OTHER"
        rec["error"] = f"{type(exc).__name__}: {exc}"
        return rec
    try:
        values, unknown = p12.settings_from_ini(doc)
        rec["typed_ok"] = True
        rec["values"] = norm_p12_value(values, p12.StructValue)
        rec["unknown_keys"] = unknown
    except p12.CodecError as exc:
        rec["typed_ok"] = False
        rec["typed_error_code"] = exc.code
        rec["typed_error"] = exc.message
        return rec
    except Exception as exc:
        rec["typed_ok"] = False
        rec["typed_error_code"] = "OTHER"
        rec["typed_error"] = f"{type(exc).__name__}: {exc}"
        return rec
    # apply round trip on a fresh parse
    try:
        doc2 = p12.IniDocument.parse(data)
        p12.apply_settings_to_ini(doc2, values)
        applied = doc2.serialize()
        rec["apply_ok"] = True
        rec["applied_len"] = len(applied)
        rec["applied_sha256"] = sha256_bytes(applied)
    except p12.CodecError as exc:
        rec["apply_ok"] = False
        rec["apply_error_code"] = exc.code
        rec["apply_error"] = exc.message
    except Exception as exc:
        rec["apply_ok"] = False
        rec["apply_error_code"] = "OTHER"
        rec["apply_error"] = f"{type(exc).__name__}: {exc}"
    return rec


def compare_ini_case(
    labels: list[str],
    data: bytes,
    p12_rec: dict,
    p73_rec: dict,
    p12_ser: bytes | None,
    p73_ser: bytes | None,
    p12_app: bytes | None,
    p73_app: bytes | None,
) -> dict:
    ag: dict[str, Any] = {}
    ag["parse_ok_agree"] = p12_rec.get("parse_ok") == p73_rec.get("parse_ok")
    if p12_rec.get("parse_ok") and p73_rec.get("parse_ok"):
        ag["serialized_equal"] = p12_ser == p73_ser
        ag["serialized_equals_input_p12"] = p12_ser == data
        ag["serialized_equals_input_p73"] = p73_ser == data
        if p12_ser != p73_ser:
            ag["serialized_first_diff_offset"] = first_diff_offset(p12_ser or b"", p73_ser or b"")
        ag["typed_ok_agree"] = p12_rec.get("typed_ok") == p73_rec.get("typed_ok")
        if p12_rec.get("typed_ok") and p73_rec.get("typed_ok"):
            ag["values_equal"] = deep_equal(p12_rec.get("values"), p73_rec.get("values"))
            if not ag["values_equal"]:
                pv = p12_rec.get("values") or {}
                qv = p73_rec.get("values") or {}
                ag["value_diffs"] = {
                    k: {"p12": pv.get(k), "p73": qv.get(k)}
                    for k in sorted(set(pv) | set(qv))
                    if not deep_equal(pv.get(k), qv.get(k))
                }
            ag["unknown_keys_equal"] = p12_rec.get("unknown_keys") == p73_rec.get("unknown_keys")
            ag["unknown_keys_sorted_equal"] = sorted(p12_rec.get("unknown_keys") or []) == sorted(
                p73_rec.get("unknown_keys") or []
            )
            if not ag["unknown_keys_equal"]:
                ag["unknown_keys_p12"] = p12_rec.get("unknown_keys")
                ag["unknown_keys_p73"] = p73_rec.get("unknown_keys")
            ag["apply_ok_agree"] = p12_rec.get("apply_ok") == p73_rec.get("apply_ok")
            if p12_rec.get("apply_ok") and p73_rec.get("apply_ok"):
                ag["applied_equal"] = p12_app == p73_app
                ag["applied_semantic_equal"] = p12_app is not None and p73_app is not None and (
                    ini_semantic_view(p12_app) == ini_semantic_view(p73_app)
                )
                if p12_app != p73_app:
                    ag["applied_first_diff_offset"] = first_diff_offset(p12_app or b"", p73_app or b"")
                    ag["applied_len_p12"] = len(p12_app or b"")
                    ag["applied_len_p73"] = len(p73_app or b"")
                if not ag["applied_semantic_equal"]:
                    ag["applied_semantic_diffs"] = semantic_view_diff(
                        p12_app or b"", p73_app or b""
                    )
        elif not p12_rec.get("typed_ok") and not p73_rec.get("typed_ok"):
            ag["typed_error_code_agree"] = norm_error_code(
                p12_rec.get("typed_error_code", "")
            ) == norm_error_code(p73_rec.get("typed_error_code", ""))
    elif not p12_rec.get("parse_ok") and not p73_rec.get("parse_ok"):
        ag["parse_error_code_agree"] = norm_error_code(
            p12_rec.get("error_code", "")
        ) == norm_error_code(p73_rec.get("error_code", ""))
    informational = {
        "serialized_equals_input_p12",
        "serialized_equals_input_p73",
        "unknown_keys_sorted_equal",
    }
    all_bools = [
        v for k, v in ag.items() if isinstance(v, bool) and k not in informational
    ]
    semantic_bools = [
        v
        for k, v in ag.items()
        if isinstance(v, bool)
        and k not in informational
        and k not in ("unknown_keys_equal", "applied_equal")
    ]
    return {
        "labels": labels,
        "input_bytes": len(data),
        "input_sha256": sha256_bytes(data),
        "p12": p12_rec,
        "p73": p73_rec,
        "agreements": ag,
        "all_agree": all(all_bools),
        "semantic_agree": all(semantic_bools) and ag.get("unknown_keys_sorted_equal", True),
    }


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--p12-root", required=True, help="p12 checkout/worktree root")
    ap.add_argument("--p73-root", required=True, help="p73 checkout/worktree root")
    ap.add_argument(
        "--out",
        default=str(repo_root / "analysis" / "rev" / "p45_agent12_conformance.json"),
        help="output JSON report path",
    )
    ap.add_argument("--work-dir", default="", help="scratch/build directory (default: temp)")
    ap.add_argument("--driver", default="", help="prebuilt p73 driver executable (skips compile)")
    ap.add_argument("--cxx", default=os.environ.get("CXX", "g++"), help="C++ compiler for driver")
    ap.add_argument("--only-gvas", action="store_true")
    ap.add_argument("--only-ini", action="store_true")
    args = ap.parse_args(argv)

    p12_root = Path(args.p12_root).resolve()
    p73_root = Path(args.p73_root).resolve()
    out_path = Path(args.out).resolve()
    work_dir = Path(args.work_dir).resolve() if args.work_dir else Path(
        tempfile.mkdtemp(prefix="p45_agent12_conf_")
    )
    work_dir.mkdir(parents=True, exist_ok=True)

    p12, p12_codec_path = load_p12_module(p12_root)
    driver_info: dict[str, Any]
    if args.driver:
        driver = Path(args.driver).resolve()
        if not driver.is_file():
            raise SystemExit(f"driver not found: {driver}")
        driver_info = {"prebuilt": True, "driver_exe_sha256": sha256_file(driver)}
    else:
        driver, driver_info = build_driver(p73_root, repo_root, work_dir, args.cxx)
    driver_info["source_sha256"] = sha256_file(repo_root / "tools" / "rev" / "p45_agent12_conformance.py")
    driver_info["p12_codec_sha256"] = sha256_file(p12_codec_path)
    driver_info["p12_codec_bytes"] = p12_codec_path.stat().st_size
    driver_info["p12_root_name"] = p12_root.name
    driver_info["p73_root_name"] = p73_root.name

    report: dict[str, Any] = {
        "task": "p45",
        "agent": 12,
        "kind": "differential_conformance_p12_python_vs_p73_cpp",
        "toolchain": driver_info,
        "gvas": None,
        "ini": None,
    }

    # ---------------- GVAS fixtures ----------------
    if not args.only_ini:
        p12_vec = p12_root / "tests" / "gameplay" / "save_vectors"
        p73_fix = p73_root / "src" / "save" / "tests" / "fixtures"
        fixture_paths: dict[str, dict[str, Path]] = {}
        for src_name, d in (("p12", p12_vec), ("p73", p73_fix)):
            if not d.is_dir():
                continue
            for f in sorted(d.glob("*.sav")):
                fixture_paths.setdefault(f.name, {})[src_name] = f
        gvas_cases = []
        for name in sorted(fixture_paths):
            paths = fixture_paths[name]
            chosen = paths.get("p12") or paths["p73"]
            data = chosen.read_bytes()
            variant_note = None
            if "p12" in paths and "p73" in paths and paths["p12"].read_bytes() != paths["p73"].read_bytes():
                variant_note = "p12/p73 copies of same fixture differ; p12 copy used"
            resave_p12_path = work_dir / f"gvas_{len(gvas_cases)}_p12.sav"
            resave_p73_path = work_dir / f"gvas_{len(gvas_cases)}_p73.sav"
            p12_rec = p12_gvas_case(p12, data, resave_p12_path)
            p73_rec, driver_err = run_p73_driver(
                driver, ["gvas", str(chosen), str(resave_p73_path)]
            )
            if p73_rec is None:
                p73_rec = {"driver_error": driver_err}
            if p73_rec.get("generic_ok") is False and "typed_ok" not in p73_rec:
                p73_rec["typed_ok"] = False
                p73_rec["typed_error_code"] = p73_rec.get("error_code", "")
                p73_rec["typed_error"] = (
                    "not attempted: generic GVAS parse failed (" + str(p73_rec.get("error", "")) + ")"
                )
            resave_p12 = resave_p12_path.read_bytes() if resave_p12_path.exists() else None
            resave_p73 = resave_p73_path.read_bytes() if resave_p73_path.exists() else None
            case = compare_gvas_case(name, paths, data, p12_rec, p73_rec, resave_p12, resave_p73)
            if variant_note:
                case["variant_note"] = variant_note
            gvas_cases.append(case)
        gvas_mismatches = [c["name"] for c in gvas_cases if not c["all_agree"]]
        gvas_semantic_mismatches = [c["name"] for c in gvas_cases if not c["semantic_agree"]]
        gvas_summary = {
            "total": len(gvas_cases),
            "all_agree": sum(1 for c in gvas_cases if c["all_agree"]),
            "semantic_agree": sum(1 for c in gvas_cases if c["semantic_agree"]),
            "disagree": gvas_mismatches,
            "semantic_disagree": gvas_semantic_mismatches,
            "generic_ok_true": sum(1 for c in gvas_cases if c["p73"].get("generic_ok")),
            "typed_ok_both": sum(
                1 for c in gvas_cases if c["p12"].get("typed_ok") and c["p73"].get("typed_ok")
            ),
            "typed_fail_both": sum(
                1
                for c in gvas_cases
                if not c["p12"].get("typed_ok") and not c["p73"].get("typed_ok")
            ),
            "resave_bytes_equal_count": sum(
                1 for c in gvas_cases if c["agreements"].get("resave_bytes_equal")
            ),
            "resave_equals_input_both": sum(
                1
                for c in gvas_cases
                if c["agreements"].get("resave_equals_input_p12")
                and c["agreements"].get("resave_equals_input_p73")
            ),
        }
        report["gvas"] = {"summary": gvas_summary, "cases": gvas_cases}
        print(
            f"GVAS fixtures: {gvas_summary['total']} total, {gvas_summary['all_agree']} agree, "
            f"disagree={gvas_mismatches}"
        )

    # ---------------- INI vectors ----------------
    if not args.only_gvas:
        live_dir = repo_root / "tests" / "rev" / "p45_agent12_live"
        ini_groups: dict[str, list[str]] = {}
        contents: dict[str, bytes] = {}
        ordered_hashes: list[str] = []

        def add_ini(label: str, path: Path) -> None:
            if not path.is_file():
                return
            data = path.read_bytes()
            h = sha256_bytes(data)
            if h not in contents:
                contents[h] = data
                ordered_hashes.append(h)
                ini_groups[h] = []
            ini_groups[h].append(label)

        if live_dir.is_dir():
            for f in sorted(live_dir.glob("*.ini")):
                add_ini(f"live/{f.name}", f)
        for label_dir, d, pat in (
            ("p12_static", p12_root / "tests" / "gameplay" / "save_vectors", "*.ini"),
            ("p73_fixture", p73_root / "src" / "save" / "tests" / "fixtures", "*.ini"),
        ):
            if d.is_dir():
                for f in sorted(d.glob(pat)):
                    add_ini(f"{label_dir}/{f.name}", f)

        ini_cases = []
        for idx, h in enumerate(ordered_hashes):
            data = contents[h]
            labels = sorted(ini_groups[h])
            p12_rec = p12_ini_case(p12, data)
            p12_ser = None
            if p12_rec.get("parse_ok"):
                p12_ser = p12.IniDocument.parse(data).serialize()
            p12_app = None
            if p12_rec.get("parse_ok") and p12_rec.get("apply_ok"):
                doc2 = p12.IniDocument.parse(data)
                vals, _ = p12.settings_from_ini(doc2)
                p12.apply_settings_to_ini(doc2, vals)
                p12_app = doc2.serialize()
            # write input to scratch with stable name for driver
            scratch_in = work_dir / f"ini_{idx}.ini"
            scratch_in.write_bytes(data)
            ser_out = work_dir / f"ini_{idx}.ser.ini"
            app_out = work_dir / f"ini_{idx}.app.ini"
            for stale in (ser_out, app_out):
                if stale.exists():
                    stale.unlink()
            p73_rec, driver_err = run_p73_driver(
                driver, ["ini", str(scratch_in), str(ser_out), str(app_out)]
            )
            if p73_rec is None:
                p73_rec = {"driver_error": driver_err}
            p73_ser = ser_out.read_bytes() if ser_out.exists() else None
            p73_app = app_out.read_bytes() if app_out.exists() else None
            case = compare_ini_case(labels, data, p12_rec, p73_rec, p12_ser, p73_ser, p12_app, p73_app)
            case["id"] = idx
            ini_cases.append(case)
        ini_mismatches = [c["labels"] for c in ini_cases if not c["all_agree"]]
        # categorize disagreements for the summary
        cats: dict[str, int] = {}
        for c in ini_cases:
            for k, v in c["agreements"].items():
                if isinstance(v, bool) and not v:
                    cats[k] = cats.get(k, 0) + 1
        ini_semantic_mismatches = [c["labels"] for c in ini_cases if not c.get("semantic_agree")]
        ini_summary = {
            "unique_inputs": len(ini_cases),
            "labels_total": sum(len(c["labels"]) for c in ini_cases),
            "all_agree": sum(1 for c in ini_cases if c["all_agree"]),
            "semantic_agree": sum(1 for c in ini_cases if c.get("semantic_agree")),
            "disagree_count": len(ini_mismatches),
            "semantic_disagree_count": len(ini_semantic_mismatches),
            "disagreement_categories": dict(sorted(cats.items())),
            "parse_ok_true": sum(1 for c in ini_cases if c["p12"].get("parse_ok")),
            "typed_ok_both": sum(
                1 for c in ini_cases if c["p12"].get("typed_ok") and c["p73"].get("typed_ok")
            ),
            "typed_fail_both": sum(
                1
                for c in ini_cases
                if c["p12"].get("parse_ok")
                and c["p12"].get("typed_ok") is False
                and c["p73"].get("typed_ok") is False
            ),
        }
        report["ini"] = {"summary": ini_summary, "cases": ini_cases}
        print(
            f"INI vectors: {ini_summary['unique_inputs']} unique ({ini_summary['labels_total']} labels), "
            f"{ini_summary['all_agree']} byte-strict agree, {ini_summary['semantic_agree']} semantic agree, "
            f"categories={ini_summary['disagreement_categories']}"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out_path} ({out_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
