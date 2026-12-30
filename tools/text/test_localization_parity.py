#!/usr/bin/env python3
"""Deterministic verification of the p55 localization/font parity outputs.

Runs the generator in --check mode and validates schemas, counts, hashes and
cross-file joins for:

  * analysis/localization/locale_parity.json
  * analysis/text/font_usage_map.json
  * docs/text/localization_parity.md

Usage:
    python tools/text/test_localization_parity.py
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCALE_REL = "analysis/localization/locale_parity.json"
FONTS_REL = "analysis/text/font_usage_map.json"
DOC_REL = "docs/text/localization_parity.md"

HEX64 = re.compile(r"^[0-9a-f]{64}$")


def fail(msg: str) -> None:
    raise AssertionError(msg)


def check(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def load_canonical(rel: str):
    p = ROOT / rel
    raw = p.read_bytes()
    check(b"\r" not in raw, f"{rel}: CR bytes present")
    check(raw.endswith(b"\n"), f"{rel}: missing trailing newline")
    text = raw.decode("utf-8")
    obj = json.loads(text)
    canon = json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    check(canon == text, f"{rel}: not canonical (indent=2, sort_keys=True, LF, trailing newline)")
    return obj, raw


def main() -> int:
    # 1. Generator must reproduce committed outputs byte-for-byte.
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "text" / "build_localization_parity.py"), "--check"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    check(proc.returncode == 0, f"generator --check failed:\n{proc.stdout}\n{proc.stderr}")
    for line in proc.stdout.splitlines():
        check(line.startswith("OK "), f"unexpected --check line: {line!r}")

    loc, loc_raw = load_canonical(LOCALE_REL)
    fonts, fonts_raw = load_canonical(FONTS_REL)
    doc = (ROOT / DOC_REL).read_text(encoding="utf-8")
    check(doc.endswith("\n") and "\r" not in doc, "doc must be LF-only with trailing newline")
    print(f"OK generator --check; locale={len(loc_raw)} B; fonts={len(fonts_raw)} B; doc={len(doc.encode('utf-8'))} B")

    # 2. Schema / checks.
    check(loc["schema"] == "dg.localization.locale_parity/1", "locale schema")
    check(loc["task"] == "p55" and loc["title"], "locale task/title")
    check(loc["validation"]["all_checks_passed"] is True, "locale validation")
    check(all(loc["checks"].values()) and len(loc["checks"]) == loc["validation"]["checks_total"], "locale checks")
    check(fonts["schema"] == "dg.font_usage_map/1", "fonts schema")
    check(fonts["task"] == "p55" and fonts["title"], "fonts task/title")
    check(fonts["validation"]["all_checks_passed"] is True, "fonts validation")
    check(all(fonts["checks"].values()) and len(fonts["checks"]) == fonts["validation"]["checks_total"], "fonts checks")

    # 3. Locale summary / locales / tables.
    s = loc["summary"]
    for key, val in {
        "tables": 17, "languages": 15, "keys": 1447, "values": 21705,
        "non_empty_values": 21705, "empty_values": 0, "characters": 863185,
        "namespaces": 105, "unique_raw_namespaces": 101, "unique_values": 18664,
        "duplicate_value_occurrences": 3041, "unique_glyph_codepoints": 3023,
        "newline_occurrences": 7078, "newline_values": 6219,
        "trailing_whitespace_values": 4, "all_values_nfc": True,
        "placeholder_value_count": 45, "placeholder_key_count": 3,
        "percent_sign_values": 225, "printf_style_format_values": 0,
        "html_xml_tag_like_values": 0, "layout_table_keys_referenced": 91,
        "layout_missing_keys": 0, "exe_embedded_keys": 46,
        "exe_embedded_keys_missing": 0, "runtime_text_keys_from_blueprints": 35,
        "runtime_bare_keys_resolved": 21, "runtime_guid_literal_keys": 14,
        "table_only_keys": 221, "audio_only_keys": 11,
        "locres_excluded_files": 49, "locres_excluded_entries": 863621,
        "locres_overlap_keys": 0,
    }.items():
        check(s[key] == val, f"locale summary[{key}] = {s[key]!r} != {val!r}")
    check(HEX64.match(s["glyph_codepoints_sha256"]) is not None, "glyph digest hex")
    check(HEX64.match(s["record_digest_sha256"]) is not None, "record digest hex")

    locales = loc["locales"]
    check(len(locales) == 15, "15 locale rows")
    expected_ids = ["en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de", "es", "es-419", "it", "pt-BR", "pl", "tr", "th"]
    check([l["id"] for l in locales] == expected_ids, "locale ids/menu order")
    check([l["menu_order"] for l in locales] == list(range(15)), "menu order sequence")
    for l in locales:
        st = l["stats"]
        check(st["values"] == 1447 and st["empty_values"] == 0, f"{l['id']} values")
        check(st["nfc_violations"] == 0, f"{l['id']} nfc")
        check(st["leading_whitespace_values"] == 0, f"{l['id']} leading ws")
        check(HEX64.match(st["value_stream_sha256"]) is not None, f"{l['id']} stream sha")
        check(HEX64.match(st["glyph_codepoints_sha256"]) is not None, f"{l['id']} glyph sha")
        check(st["replacement_char_occurrences"] == 0 and st["non_bmp_char_occurrences"] == 0, f"{l['id']} chars")
        check(st["control_chars"] == {"U+000A": st["newline_occurrences"]}, f"{l['id']} controls")
        check(l["id"] in loc["fallback"]["lookup_chains"], f"{l['id']} fallback chain")
    check(len({l["stats"]["value_stream_sha256"] for l in locales}) == 15, "unique value streams")
    check(sum(l["stats"]["characters"] for l in locales) == 863185, "chars sum")
    check(sum(l["stats"]["distinct_glyph_codepoints"] for l in locales) > 3023, "per-locale glyph sum > union")
    check(sum(l["stats"]["trailing_whitespace_values"] for l in locales) == 4, "trailing ws sum")
    check(sum(l["placeholder_values"] for l in locales) == 45, "placeholder rows sum")
    es = next(l for l in locales if l["id"] == "es")
    check(es["font_manifest_id"] == "es-ES", "es manifest alias")
    check(next(l for l in locales if l["id"] in ("th", "zh-Hant"))["locres_present"] is False, "th/zh-Hant no locres")
    check(sum(1 for l in locales if not l["locres_present"]) == 2, "two locales without locres")

    tables = loc["tables"]
    check(len(tables) == 17, "17 tables")
    check(sum(t["key_count"] for t in tables) == 1447, "table keys sum")
    check(sum(t["characters"] for t in tables) == 863185, "table chars sum")
    check(sum(t["namespace_count"] for t in tables) == 105, "table-qualified namespace sum")
    check(all(t["empty_values"] == 0 and t["language_count"] == 15 for t in tables), "tables non-empty/15 langs")
    check(all(HEX64.match(t["asset_sha256"]) and t["asset_size"] > 0 for t in tables), "table hashes")
    check(all(t["raw_languages_native_column_order"][0] == "ja" for t in tables), "native tables start ja")

    # 4. Placeholders / fallback / missing keys / anomalies.
    ph = loc["placeholders"]
    check(ph["policy"]["brace_placeholder_tokens"] == ["{0}"], "brace tokens")
    check(len(ph["brace_placeholder_keys"]) == 3, "placeholder keys")
    for rec in ph["brace_placeholder_keys"]:
        check(set(rec["values_by_language"]) == set(expected_ids), f"{rec['full_key']} 15 languages")
        check(all("{0}" in v for v in rec["values_by_language"].values()), f"{rec['full_key']} token in all")
        check(sum(v.count("{0}") for v in rec["values_by_language"].values()) == 15, f"{rec['full_key']} exactly one token")
    check(ph["percent_summary"]["values_with_percent"] == 225, "percent values")
    check(ph["percent_summary"]["printf_specifier_values"] == 0, "printf 0")
    check(ph["percent_summary"]["keys_with_percent"] == 15, "percent keys")
    check(sum(ph["percent_summary"]["per_language_values"].values()) == 225, "percent per-lang sum")

    fb = loc["fallback"]
    check(fb["default_language"] == "en", "default en")
    check(fb["language_aliases"] == {"es-ES": "es"}, "alias es-ES->es")
    check(len(fb["lookup_chains"]) == 15, "15 chains")
    check(fb["lookup_chains"]["es-419"] == ["es-419", "es", "en"], "es-419 chain")
    check(fb["lookup_chains"]["pt-BR"] == ["pt-BR", "en", "pt"], "pt-BR chain")
    check(fb["lookup_chains"]["zh-Hans"] == ["zh-Hans", "en", "zh"], "zh-Hans chain")
    check(len(fb["rules"]) == 4, "4 fallback rules")
    check(len(fb["config_evidence"]["supported_languages"]) == 15, "15 supported languages")
    check(len(fb["config_evidence"]["cultures_to_stage_added"]) == 15, "15 cultures staged")

    mk = loc["missing_keys"]
    check(mk["referenced_but_missing_from_tables"]["count"] == 0, "0 referenced missing")
    check(len(mk["exe_embedded_keys"]["keys"]) == 46, "46 exe keys")
    check(all(k["present"] for k in mk["exe_embedded_keys"]["keys"]), "exe keys all present")
    check(mk["layout_string_table_keys"]["rows"] == 142 and mk["layout_string_table_keys"]["unique_keys"] == 91, "layout st keys")
    check(len(mk["layout_string_table_keys"]["keys"]) == 91 and all(k.startswith(("UI.", "Trick.", "System.", "Bar_", "Battle.", "Event.", "Item.", "Help.", "Drink.", "Past.", "EndingCall.", "FamRule.", "SoulsSkill.", "Trophy.", "DEMO.")) for k in mk["layout_string_table_keys"]["keys"]), "layout key list")
    check(mk["runtime_text_keys_from_p44_blueprints"]["total"] == 35, "p44 runtime total")
    check(len(mk["unresolved_runtime_guid_literal_keys"]["keys"]) == 14, "14 GUID keys")
    for g in mk["unresolved_runtime_guid_literal_keys"]["keys"]:
        check(re.match(r"^[0-9A-F]{32}$", g["key"]) and g["references"], f"GUID key {g.get('key')}")
    check(mk["tables_never_referenced_outside_self"]["count"] == 221, "table-only count")
    check(len(mk["tables_never_referenced_outside_self"]["keys"]) == 221, "table-only list")
    check(mk["tables_never_referenced_outside_self"]["by_table"] == {"Bar_Souls": 54, "DEMO": 5, "Event": 3, "FamRule": 2, "Help": 14, "Item": 28, "System": 5, "Trick": 2, "Trophy": 70, "UI": 38}, "table-only by table")
    check(mk["referenced_only_by_audio_tokens"]["count"] == 11, "audio-only count")
    check(mk["locres_excluded"]["file_count"] == 49 and mk["locres_excluded"]["entry_count"] == 863621 and mk["locres_excluded"]["missing_game_languages_in_locres"] == ["th", "zh-Hant"], "locres exclusion")

    an = loc["anomalies"]
    check(len(an["trailing_whitespace_values"]) == 4, "trailing list")
    check(all(x["language"] == "ja" and x["trailing"] and not x["leading"] for x in an["trailing_whitespace_values"]), "trailing all ja")
    check(an["trailing_whitespace_values"][-1]["key"] == "SYS_VERSION.SYS_VERSION_DEMO_000" and an["trailing_whitespace_values"][-1]["last_codepoint"] == "U+0020", "trailing space anomaly")
    check(an["locres_excluded"]["overlap_key_count"] == 0 and an["locres_excluded"]["overlap_namespace_count"] == 0, "locres zero overlap")
    check(an["language_aliases"] == {"es-ES": "es"}, "anomaly alias")

    # 5. Exe evidence cross-check against probe script expectations (no exe read here).
    exe = loc["exe"]
    check(exe["sha256"] == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082", "exe sha")
    check(exe["size"] == 151393064, "exe size")
    ep = loc["exe_policy"]
    check(ep["BCS_LocalizedTextSubsystem::GetLocalizedText"]["impl_va"] == "0x144e92e00", "GetLocalizedText impl VA")
    check(ep["sub_144e92af0_fallback_helper"]["va"] == "0x144e92af0", "fallback helper VA")
    check([x["value"] for x in ep["sub_144e92af0_fallback_helper"]["string_literals"]] == ["ja", "ja-JP", "en", "en-US", "zh", "zh-CN"], "fallback culture literals")
    check([x["value"] for x in ep["BCS_LevelRoundBannerWidget::GetLevelLabelText"]["string_literals"]] == ["SYS_DIALOGUE_99inHELL_TITLE", "DA_LocalizeTextData_UI", "SYS_05BTN_TURN_000"], "GetLevelLabelText literals")
    check([x["value"] for x in ep["sub_144e60f99_level_round_caller"]["string_literals"]] == ["/{0}", "{0}/{1}", "SYS_05BTN_TURN_010", "DA_LocalizeTextData_UI", "SYS_05BTN_TURN_020"], "caller literals")
    check(ep["localization_subsystem_symbols_from_p44"]["GetDefaultCulture"]["string_literals"][0]["value"] == "epiclocale=", "GetDefaultCulture literal")
    for info in loc["inputs"]:
        if "group" in info:
            check(info["group"] == "analysis/ui/layouts/widgets/**/*.json" and info["count"] == 101, "locale widget group")
            continue
        rel = info["path"]
        p = ROOT / rel
        check(p.exists() and p.stat().st_size == info["bytes"], f"input size {rel}")
        check(hashlib.sha256(p.read_bytes()).hexdigest() == info["sha256"], f"input sha {rel}")
    for key in ("p44_blueprint_text_keys", "p44_ui_dossier", "p53_widget_assets_map", "p53_recovered_widget_trees", "exe_disassembly_method"):
        check(key in loc["external_evidence"], f"external evidence key {key}")

    # 6. Fonts map.
    fs = fonts["summary"]
    for key, val in {
        "ui_font_assets": 5, "composite_fonts": 2, "single_fonts": 3,
        "font_materials": 3, "font_material_sites": 8, "manifest_faces": 17,
        "baked_faces": 15, "unbaked_faces": 2, "atlas_pages": 47,
        "atlas_page_bytes": 49283072, "atlas_glyph_records": 92157,
        "atlas_nonempty_glyphs": 92011, "atlas_kerning_pairs": 11595,
        "atlas_size_records": 145, "locale_stacks": 15,
        "inventory_font_files": 48, "inventory_unique_payloads": 39,
        "inventory_selected_faces": 17, "excluded_entries": 31,
        "excluded_unique_payloads": 22, "excluded_unique_bytes": 14462060,
        "layout_packages": 101, "layout_text_rows": 279,
        "layout_widget_font_sites": 170, "layout_font_override_sites": 13,
        "layout_default_font_sites": 3, "layout_material_sites": 8,
        "layout_total_font_sites": 186, "layout_table_keys": 91,
        "layout_format_bindings": 22,
    }.items():
        check(fs[key] == val, f"fonts summary[{key}] = {fs[key]!r} != {val!r}")

    assets = fonts["ui_font_assets"]
    check([a["asset_name"] for a in assets] == ["Font_Main", "Font_Heading", "Amarante-Regular_Font", "MiSans-Demibold_Font", "promptfont_Font"], "font asset list")
    for a in assets:
        check(HEX64.match(a["package_sha256"]) is not None, f"{a['asset_name']} package sha")
        check(a["package_size"] > 0 and a["pak_path"], f"{a['asset_name']} package metadata")
        sc = a["layout_site_counts"]
        check(sc["total"] == sc["widget_font"] + sc["font_override"] + sc["default_font"], f"{a['asset_name']} site counts")
    main = assets[0]
    check(main["composite_role"] == "main" and main["default_face"] == "oswald_medium", "Font_Main role")
    check(main["layout_site_counts"] == {"widget_font": 119, "font_override": 13, "default_font": 2, "total": 134}, "Font_Main sites")
    heading = assets[1]
    check(heading["composite_role"] == "heading" and heading["layout_site_counts"]["total"] == 20, "Font_Heading sites")
    check(assets[2]["face_id"] == "amarante_regular" and assets[2]["layout_site_counts"]["total"] == 11, "Amarante")
    check(assets[3]["face_id"] == "mi_sans_demibold" and assets[3]["layout_site_counts"]["total"] == 10, "MiSans")
    check(assets[4]["face_id"] == "promptfont" and assets[4]["layout_site_counts"]["total"] == 11, "promptfont")

    mats = fonts["font_materials"]
    check([m["material"] for m in mats] == ["MI_FontGlow_Outline", "MI_FontGlow_Outline_BlackBelt", "M_FontGlow"], "materials list")
    check(mats[0]["package_sha256"] == "6fc4ff7615a6883b733b6cf6cf43984e69a87ebfb114c7219a8dff517944117c", "MI glow sha")
    check(mats[1]["package_sha256"] == "0774f5f5cf768918b15ffd45a34fb597d9e598bc337ddc7e2009aeecc4e05cbf", "MI blackbelt sha")
    check(sum(m["layout_site_count"] for m in mats) == 8, "material site sum")

    faces = fonts["font_faces"]
    check(len(faces) == 17, "faces 17")
    check(sum(1 for f in faces if f["atlas"]["baked"]) == 15, "baked 15")
    check(sum(1 for f in faces if not f["atlas"]["baked"]) == 2, "unbaked 2")
    for f in faces:
        check(HEX64.match(f["file_sha256"]) is not None and f["cmap_codepoints"] > 0, f"face {f['face_id']} metadata")
        check(f["inventory"]["file_name"] is not None, f"face {f['face_id']} inventory join")
    atlas = fonts["atlas"]
    check(len(atlas["pages"]) == 47 and len({p["sha256"] for p in atlas["pages"]}) == 47, "47 unique pages")
    check(all(p["width"] == 1024 and p["height"] == 1024 and p["pixel_format"] == "r8" and p["bytes"] == 1048576 for p in atlas["pages"]), "page shape")
    check(sum(p["bytes"] for p in atlas["pages"]) == 49283072, "page byte sum")
    check(atlas["bitmap_committed"] is False, "bitmaps not committed")
    check(atlas["coverage_summary"]["all_ok"] is True and atlas["coverage_summary"]["unexplained_misses"] == 0 and atlas["coverage_summary"]["baked_glyph_misses"] == 0 and atlas["coverage_summary"]["single_baked_misses"] == 0 and atlas["coverage_summary"]["unresolved_from_stacks"] == 0, "atlas all ok")
    check(atlas["coverage_summary"]["resolved"] == atlas["coverage_summary"]["required_resolutions"] == 16064, "atlas resolutions")
    check(len(atlas["tiers"]["main_q4"]) == 13 and len(atlas["tiers"]["heading_q4"]) == 6, "tiers")
    check(atlas["unbaked_faces"] == {"noto_emoji": "no_required_codepoints", "noto_serif_tibetan": "no_required_codepoints"}, "unbaked reasons")
    check(atlas["replacement_codepoints"]["noto_serif_black"] == 65533 and atlas["replacement_codepoints"]["mi_sans_thai_demibold"] is None, "replacement cps")

    lfm = fonts["locale_font_map"]
    check(len(lfm) == 15, "15 locale font rows")
    check([x["menu_order"] for x in lfm] == list(range(15)), "locale font menu order")
    for x in lfm:
        check(x["main"]["ok"] is True and x["heading"]["ok"] is True, f"{x['font_manifest_id']} stacks ok")
        check(not x["main"]["missing_from_stacks"] and not x["heading"]["missing_from_stacks"], f"{x['font_manifest_id']} no missing")
        check(x["main"]["resolved"] == x["main"]["required"] == x["heading"]["resolved"] == x["heading"]["required"], f"{x['font_manifest_id']} resolved==required")
    esf = next(x for x in lfm if x["font_manifest_id"] == "es-ES")
    check(esf["localization_id"] == "es", "es-ES locale font map join")

    lu = fonts["layout_usage"]
    check(lu["packages_total"] == 101 and lu["texts_total"] == 279, "layout counts")
    check(lu["classification_counts"] == {"empty_default": 8, "inline_guid_literal": 111, "literal_culture_invariant": 3, "table_string": 142, "umg_default_slot": 15}, "text classification")
    check(len(lu["text_rows"]) == 279, "279 text rows emitted")
    check(sum(1 for r in lu["text_rows"] if r["classification"] == "table_string" and r["resolved"]) == 142, "142 resolved table rows")
    check(len({r["key"] for r in lu["text_rows"] if r["classification"] == "table_string"}) == 91, "91 unique table keys")
    check(lu["font_site_kind_counts"] == {"font_override": 13, "widget_font": 170}, "font site kinds")
    check(lu["font_site_font_counts"] == {"Amarante-Regular_Font": 11, "Font_Heading": 19, "Font_Main": 132, "MiSans-Demibold_Font": 10, "promptfont_Font": 11}, "font site fonts")
    check(len(lu["widget_font_sites"]) == 183, "183 emitted widget sites")
    check(len(lu["default_font_sites"]) == 3, "3 default sites")
    check(len(lu["material_sites"]) == 8, "8 material sites")
    check(len(lu["format_bindings"]) == 22 and all(b["resolved"] for b in lu["format_bindings"]), "22 resolved format bindings")
    check(all(r["resolved"] in (True, None) for r in lu["text_rows"]), "text rows unresolved false")
    check(len(lu["per_package"]) == 101 and sum(p["texts_total"] for p in lu["per_package"]) == 279, "per-package summary")
    check(all(p["fonts_used"] or p["texts_total"] >= 0 for p in lu["per_package"]), "per-package fonts")
    lw = lu["line_wrap"]
    check(lw["text_widget_class_counts"] == {"BCS_ButtonGuideGlyph": 12, "BCS_FitTextBlock": 14, "TextBlock": 145}, "text widget classes")
    check(lw["text_widgets_total"] == 171, "171 text widgets")
    check(lw["property_site_counts"] == {"AutoWrapText": 5, "Justification": 82, "LineHeightPercentage": 30, "MinScale": 6, "NoWrapMinScale": 4, "NoWrapPreferredLanguages": 2, "WrapTextAt": 4, "WrappingPolicy": 3}, "line-wrap property sites")
    check(lw["wrap_only_property_site_count"] == 12 and lw["textblock_with_explicit_wrap_count"] == 9 and lw["textblock_without_explicit_wrap_count"] == 136, "explicit wrap counts")
    check(lw["property_value_counts"]["AutoWrapText"] == {"true": 5}, "AutoWrapText values")
    check(lw["property_value_counts"]["WrapTextAt"] == {"734.0": 2, "760.0": 1, "810.0": 1}, "WrapTextAt values")
    check(lw["property_value_counts"]["WrappingPolicy"] == {"ETextWrappingPolicy::AllowPerCharacterWrapping": 3}, "WrappingPolicy values")
    check(lw["property_value_counts"]["Justification"] == {"ETextJustify::Center": 66, "ETextJustify::Right": 16}, "Justification values")
    check(lw["property_value_counts"]["LineHeightPercentage"] == {"0.8": 14, "0.85": 12, "0.9": 2, "1.3": 1, "1.5": 1}, "LineHeightPercentage values")
    check(lw["property_value_counts"]["NoWrapPreferredLanguages"] == {'["ja","zh","th"]': 2}, "NoWrapPreferredLanguages values")
    check(lw["property_value_counts"]["MinScale"] == {"0.5": 6} and lw["property_value_counts"]["NoWrapMinScale"] == {"0.5": 4}, "fit scale values")
    fit = lw["fit_text_block"]
    check(fit["widget_count"] == 14 and len(fit["widgets"]) == 14, "14 FitTextBlock widgets")
    check(fit["font_objects"] == {"Font_Heading": 1, "Font_Main": 13}, "fit fonts")
    check(fit["fit_property_site_counts"] == {"FitVerticalAlignment": {"EVerticalAlignment::VAlign_Top": 1}, "Justification": {"ETextJustify::Center": 5}, "LineHeightPercentage": {"0.8": 1, "0.9": 2}, "MinScale": {"0.5": 6}, "NoWrapMinScale": {"0.5": 4}, "NoWrapPreferredLanguages": {'["ja","zh","th"]': 2}}, "fit widget values")
    check(lw["button_guide_glyph"]["font_objects"] == {"None": 1, "promptfont_Font": 11}, "glyph fonts")
    for info in fonts["inputs"]:
        if "group" in info:
            check(info["group"] == "analysis/ui/layouts/widgets/**/*.json" and info["count"] == 101, "fonts widget group")
            continue
        rel = info["path"]
        p = ROOT / rel
        check(p.exists() and p.stat().st_size == info["bytes"], f"font input size {rel}")
        check(hashlib.sha256(p.read_bytes()).hexdigest() == info["sha256"], f"font input sha {rel}")
    for group in (loc["inputs"], fonts["inputs"]):
        wg = next(i for i in group if i.get("group") == "analysis/ui/layouts/widgets/**/*.json")
        check(wg["count"] == 101 and len(wg["files"]) == 101, "101 widget input hashes")
        check(HEX64.match(wg["combined_sha256"]) is not None, "widget combined sha")

    # 7. Doc checks.
    for marker in (
        "## Summary",
        "## Shipped locales",
        "## Tables",
        "## Placeholder and formatting rules",
        "## Fallback rules and evidence",
        "## Missing / unresolved keys",
        "## Anomalies",
        "## Font assets, faces and atlas",
        "## Verification",
        "## Provenance and limitations",
        "BCS_LocalizedTextSubsystem::GetLocalizedText",
        "0x144e92af0",
        "SYS_05BTN_TURN_010",
        "MI_FontGlow_Outline_BlackBelt",
        "test_localization_parity.py",
        "Shipped locale",
        "### Line-wrap, justification and fit-text policy",
        "BCS_FitTextBlock",
        "WrappingPolicy",
        "NoWrapPreferredLanguages",
    ):
        check(marker in doc, f"doc marker missing: {marker!r}")
    check("Shipped shipped" not in doc, "doc typo")
    check("`/{0}`" in doc, "doc literal /{0}")
    check("role_definitions" in doc, "doc role_definitions mention")
    check("es-419 -> [es-419, es, en]" in json.dumps(loc["fallback"]["rules"], ensure_ascii=False) or "es-419 -> [es-419, es, en]" in " ".join(loc["fallback"]["rules"]), "doc fallback chain rule")
    check(doc.count("| `") >= 30, "doc tables rendered")

    print(f"OK {LOCALE_REL}: {s['languages']} locales / {s['tables']} tables / {s['keys']} keys / {s['values']} values")
    print(f"OK {FONTS_REL}: {fs['ui_font_assets']} font assets / {fs['font_materials']} materials / {fs['manifest_faces']} faces / {fs['atlas_pages']} atlas pages")
    print(f"OK {DOC_REL}: {len(doc.encode('utf-8'))} bytes")
    print("PASS test_localization_parity")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
