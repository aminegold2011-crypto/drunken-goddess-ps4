#!/usr/bin/env python3
"""fix10 helper agent-51: live original schema vs port defaults / fresh output.

Reads the four live original captures (GameData.sav, GameData run2, SystemData,
GameUserSettings.ini -- extracted from a43 evidence with
fix10_agent51_extract_live.py) and reports:

  * INI inventory: sections, raw key lines, unique keys, duplicate key lines,
    unknown keys (unique and line-based), typed fields differing from port
    defaults, fresh Python default INI shape vs live.
  * Live GVAS typed decode with the Python reference codec, using an
    analysis-only SaveDataVersion cap bypass (the reference still caps SDV at
    3; the bypass is restored in a finally block and only exposes downstream
    typed decode of the live v19 GameData / v1 SystemData).
  * Byte-exact round-trip of every committed valid fixture/vector.

Values printed here are derived from the original captures; no original bytes
are written into the repo.  Pass --json-out to emit a machine-readable summary.

Usage:
  python tools/rev/fix10_agent51_schema_analysis.py \
      --live-dir work/fix10_agent51/live \
      --json-out work/fix10_agent51/schema_analysis.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_LIVE = REPO.parent / "work" / "fix10_agent51" / "live"
sys.path.insert(0, str(REPO / "tools" / "gameplay"))
import bcs_save_codec as c  # noqa: E402


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def scan_ini_sections(doc):
    """Returns {section: [key names in raw line order]} for every section."""
    out: dict[str, list[str]] = {}
    current = None
    for line in doc.lines:
        if line.kind == "section":
            current = line.section
            out.setdefault(current, [])
        elif line.kind == "key":
            if current is not None and line.key is not None:
                out[current].append(line.key)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-dir", default=str(DEFAULT_LIVE))
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    repo = pathlib.Path(args.repo).resolve()
    live_dir = pathlib.Path(args.live_dir)
    evidence: dict = {"live_files": {}, "ini": {}, "gvas": {}, "roundtrip": {}}

    print("== Live captures ==")
    for name in ("GameData_live.sav", "GameData_live_run2.sav", "SystemData.sav", "GameUserSettings.ini"):
        p = live_dir / name
        b = p.read_bytes()
        evidence["live_files"][name] = {"size": len(b), "sha256": sha(b)}
        print(f"{name}: {len(b)} B sha256={sha(b)}")

    # ---- INI fixtures vs live ----
    print("\n== INI files ==")
    ini_files = {}
    ini_paths = []
    for sub in (repo / "src" / "save" / "tests" / "fixtures", repo / "tests" / "gameplay" / "save_vectors"):
        for p in sorted(sub.glob("*.ini")):
            ini_paths.append(p)
    ini_paths.append(live_dir / "GameUserSettings.ini")
    for p in ini_paths:
        b = p.read_bytes()
        try:
            doc = c.IniDocument.parse(b)
        except c.CodecError as exc:
            ini_files[p.name] = {"size": len(b), "sha256": sha(b), "parse_error": str(exc)}
            print(f"{p.name}: {len(b)} B PARSE ERR {exc}")
            continue
        secs = doc.section_names()
        key_lines = sum(1 for l in doc.lines if l.kind == "key")
        info = {
            "size": len(b), "sha256": sha(b), "lines": len(doc.lines),
            "sections": secs, "key_lines": key_lines,
            "eol_crlf": b.count(b"\r\n"), "lf_only": b.count(b"\n") - b.count(b"\r\n"),
        }
        ini_files[p.name] = info
        print(f"{p.name}: {len(b)} B sha={sha(b)[:16]} lines={len(doc.lines)} secs={len(secs)} "
              f"key_lines={key_lines} eol_crlf={info['eol_crlf']} lf_only={info['lf_only']}")
    evidence["ini"]["files"] = ini_files

    # ---- Live INI detailed key inventory ----
    live_ini = (live_dir / "GameUserSettings.ini").read_bytes()
    doc = c.IniDocument.parse(live_ini)
    bcs_sec = c.INI_SETTINGS_SECTION_NAME
    by_section = scan_ini_sections(doc)
    key_lines = by_section.get(bcs_sec, [])
    counts: dict[str, int] = {}
    for k in key_lines:
        counts[k] = counts.get(k, 0) + 1
    uniques = list(dict.fromkeys(key_lines))
    duplicates = {k: v for k, v in counts.items() if v > 1}
    vals, unknown = c.settings_from_ini(doc)
    defaults = c.new_typed_file(c.CLASS_GAME_USER_SETTINGS).values
    diffs = []
    for field in c.SCHEMA_SETTINGS.fields:
        name = field[0]
        if vals[name] != defaults[name]:
            diffs.append({"field": name, "live": str(vals[name]), "default": str(defaults[name])})
    known_observed = set(c.INI_OBSERVED_KEYS)
    known_present = sorted(k for k in uniques if k in known_observed)
    unknown_unique = [k for k in uniques if k not in known_observed]
    cpp_style_unknown_line_count = len(key_lines) - sum(1 for k in key_lines if k in known_observed)

    print("\n== Live INI inventory ==")
    for i, line in enumerate(doc.lines, 1):
        if line.kind in ("section", "comment", "blank"):
            print(f"  line {i}: {line.kind} {line.text!r} eol={line.eol!r}")
    print(f"  BCS section raw key lines={len(key_lines)} unique={len(uniques)}")
    print(f"  duplicate BCS key lines: {duplicates}")
    print(f"  known observed BCS keys present ({len(known_present)}): {known_present}")
    print(f"  unknown unique keys ({len(unknown_unique)}): {unknown_unique}")
    print(f"  C++ keys() line-based unknown count (raw lines minus known)={cpp_style_unknown_line_count}")
    print(f"  typed fields differing from port defaults: {diffs}")
    evidence["ini"]["live_inventory"] = {
        "total_lines": len(doc.lines),
        "sections": doc.section_names(),
        "section_key_lines": {s: len(ks) for s, ks in by_section.items()},
        "section_unique_keys": {s: len(set(ks)) for s, ks in by_section.items()},
        "bcs_section": {
            "raw_key_lines": len(key_lines),
            "unique_keys": len(uniques),
            "duplicate_key_lines": duplicates,
            "known_observed_present": known_present,
            "unknown_unique_count": len(unknown_unique),
            "unknown_unique": unknown_unique,
            "cpp_keys_unknown_line_count": cpp_style_unknown_line_count,
        },
        "typed_fields_differing_from_defaults": diffs,
    }

    # ---- Fresh INI from Python defaults ----
    fresh = c.IniDocument.parse(b"")
    v, u = c.settings_from_ini(fresh)
    c.apply_settings_to_ini(fresh, v)
    fresh_bytes = fresh.serialize()
    fdoc = c.IniDocument.parse(fresh_bytes)
    fresh_sections = scan_ini_sections(fdoc)
    fresh_keys = fresh_sections.get(bcs_sec, [])
    live_secs = doc.section_names()
    missing_sections = [s for s in live_secs if s not in fresh_sections]
    live_keys_missing_from_fresh = [k for k in uniques if k not in fresh_keys]
    print(f"\n== Fresh INI (Python defaults) == {len(fresh_bytes)} B sha={sha(fresh_bytes)}")
    print(f"  sections={fdoc.section_names()} key_lines={sum(1 for l in fdoc.lines if l.kind == 'key')}")
    print(f"  live sections missing from fresh: {missing_sections}")
    print(f"  live BCS key names missing from fresh ({len(live_keys_missing_from_fresh)}): "
          f"{live_keys_missing_from_fresh}")
    print(f"  fresh BCS keys ({len(fresh_keys)}): {fresh_keys}")
    evidence["ini"]["fresh_python_default"] = {
        "size": len(fresh_bytes), "sha256": sha(fresh_bytes),
        "sections": fdoc.section_names(), "bcs_keys": fresh_keys,
        "live_sections_missing": missing_sections,
        "live_bcs_keys_missing_count": len(live_keys_missing_from_fresh),
        "live_bcs_keys_missing": live_keys_missing_from_fresh,
    }

    # ---- Live GVAS typed decode (analysis-only SDV cap bypass) ----
    print("\n== Live GVAS typed decode (analysis-only SDV-cap bypass) ==")
    orig_validate = c._validate_save_data_version

    def no_cap(schema, values):
        ver = values["SaveDataVersion"]
        if not isinstance(ver, int) or isinstance(ver, bool):
            raise c._validation("sdv not int")
        if ver < 0:
            raise c._validation(f"{schema.name}.SaveDataVersion {ver} is negative")

    gvas_ev: dict = {}
    c._validate_save_data_version = no_cap
    try:
        gd = c.load_typed((live_dir / "GameData_live.sav").read_bytes(), c.ORIGINAL_TOLERANT_POLICY)
        gd2 = c.load_typed((live_dir / "GameData_live_run2.sav").read_bytes(), c.ORIGINAL_TOLERANT_POLICY)
        sy = c.load_typed((live_dir / "SystemData.sav").read_bytes(), c.ORIGINAL_TOLERANT_POLICY)
        gd_def = c.new_typed_file(c.CLASS_SAVEGAME)
        sy_def = c.new_typed_file(c.CLASS_SYSTEM_SAVEGAME)
        print(f"live GameData class={gd.class_name} sdv={gd.values['SaveDataVersion']} "
              f"unknown_props={len(gd.unknown_properties)} unknown_paths={gd.unknown_paths()}")
        print(f"live SystemData class={sy.class_name} sdv={sy.values['SaveDataVersion']} "
              f"culture={sy.values['CultureName']!r} unknown_props={len(sy.unknown_properties)}")
        print(f"port fresh defaults: GameData sdv={gd_def.values['SaveDataVersion']} ; "
              f"SystemData sdv={sy_def.values['SaveDataVersion']} culture={sy_def.values['CultureName']!r}")
        diff_fields = []
        for name, _desc, _default in c.SCHEMA_SAVEGAME.fields:
            lv = gd.values[name]
            dv = gd_def.values[name]
            if lv != dv:
                diff_fields.append({"field": name, "live": str(lv)[:200], "default": str(dv)[:200]})
        print(f"live GameData fields differing from port defaults ({len(diff_fields)}):")
        for d in diff_fields:
            print(f"    {d['field']}: live={d['live']} | default={d['default']}")
        r2 = [{"field": n, "run1": str(gd.values[n]), "run2": str(gd2.values[n])}
              for n, _, _ in c.SCHEMA_SAVEGAME.fields if gd.values[n] != gd2.values[n]]
        print(f"live run1 vs run2 differing fields ({len(r2)}): {r2}")
        gvas_ev = {
            "gamedata": {"class": gd.class_name, "save_data_version": gd.values["SaveDataVersion"],
                         "unknown_properties": len(gd.unknown_properties),
                         "fields_differing_from_defaults": diff_fields},
            "systemdata": {"class": sy.class_name, "save_data_version": sy.values["SaveDataVersion"],
                           "culture": sy.values["CultureName"],
                           "unknown_properties": len(sy.unknown_properties)},
            "defaults": {"gamedata_sdv": gd_def.values["SaveDataVersion"],
                         "systemdata_sdv": sy_def.values["SaveDataVersion"],
                         "systemdata_culture": sy_def.values["CultureName"]},
            "run1_vs_run2_diffs": r2,
        }
    finally:
        c._validate_save_data_version = orig_validate
    evidence["gvas"]["live_typed_cap_bypass_analysis"] = gvas_ev

    # ---- Valid base round-trip ----
    print("\n== Valid base round-trip (Python reference) ==")
    rt = []
    for label, sub in (("fixture", repo / "src" / "save" / "tests" / "fixtures"),
                       ("vector", repo / "tests" / "gameplay" / "save_vectors")):
        if not sub.exists():
            continue
        for p in sorted(sub.glob("*.sav")):
            b = p.read_bytes()
            try:
                d = c.parse_gvas(b, c.ORIGINAL_TOLERANT_POLICY)
                out = c.serialize_gvas(d)
                exact = out == b
                rt.append({"file": f"{label}/{p.name}", "size": len(b), "byte_exact": exact,
                           "class": d.header.class_name.text})
                print(f"  {label}/{p.name}: in={len(b)} out={len(out)} byte_exact={exact} "
                      f"class={d.header.class_name.text}")
            except c.CodecError as exc:
                rt.append({"file": f"{label}/{p.name}", "size": len(b), "parse_error": str(exc)})
                print(f"  {label}/{p.name}: {len(b)} B parse err {exc}")
    evidence["roundtrip"] = {
        "files": len(rt),
        "byte_exact": sum(1 for r in rt if r.get("byte_exact")),
        "parse_errors": [r for r in rt if "parse_error" in r],
    }

    if args.json_out:
        out_path = pathlib.Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"\nwrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
