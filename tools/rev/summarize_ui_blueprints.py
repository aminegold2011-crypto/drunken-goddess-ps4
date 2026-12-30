#!/usr/bin/env python3
"""Summarize cooked UMG/Blueprint bytecode for the UI dossier (task p44).

Input is the raw dump emitted by ``tools/rev/ui_kismet_dump`` (CUE4Parse reads
the shipping cooked packages).  The raw dump is large because every function
contains full pseudo-code; this tool extracts the deterministic, reviewable
subset needed by ``docs/rev/ui_dossier.md`` and
``analysis/rev/ui_nav_rules.json``:

* every UI-related package and its UFunction call list;
* significant pseudo-code lines (flow calls, text keys, widget property writes,
  literals, timers, URLs);
* runtime WidgetNavigation overrides (WB_Title);
* URL and StringTable-key cross references.

Output: ``analysis/rev/ui_blueprint_behavior.json`` (derived metadata only,
no original game bytes).

Reproduce the raw input (from the repo root, with CUE4Parse restored)::

    dotnet run --project tools/rev/ui_kismet_dump -c Release -- \
        --all --out C:/dgps4-cache/work/ui_kismet_allpackages.json

Then::

    python tools/rev/summarize_ui_blueprints.py \
        --kismet C:/dgps4-cache/work/ui_kismet_allpackages.json

Deterministic: sorted keys, indent=2, ensure_ascii=false, LF, one trailing LF,
no timestamps or absolute host paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "dgps4.rev.ui_blueprint_behavior/1"
TOOL = "tools/rev/summarize_ui_blueprints.py"
TOOL_VERSION = "1.0.0"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KISMET = r"C:\dgps4-cache\work\ui_kismet_allpackages.json"
DEFAULT_OUT = str(REPO_ROOT / "analysis/rev/ui_blueprint_behavior.json")

# Packages outside Art/UI that still drive UI construction / screen flow.
EXTRA_PREFIXES = (
    "WB_",
    "BP_PlayerController",
    "BP_GameMode",
    "BP_GameInstance",
    "BP_HUD",
    "GA_MainGameState",
    "GA_PlayerState",
    "GA_GameMode",
)
EXTRA_EXACT = {
    "BP_GameMode_Boot",
    "BP_GameMode_MainGame",
    "BP_PlayerController_Boot",
    "BP_PlayerController_MainGame",
    "BP_GameInstance",
}
# Packages that must keep all significant flow lines even when the generic
# per-package cap is reached (screen-flow hubs).
CURATED_ALL_LINES = {
    "WB_Title",
    "WB_GameOver",
    "WB_DifficultySelect",
    "WB_GameMenu",
    "WB_GameMenu_QuitDialogue",
    "WB_Setting",
    "WB_Setting_Confirm",
    "WB_Setting_TabButton",
    "WB_Setting_VolumeRow",
    "WB_Setting_OptionRow",
    "WB_Setting_OptionList",
    "WB_Setting_ChoiceButton",
    "WB_Setting_ChoiceButtonLang",
    "WB_TipsList",
    "WB_TipsList_Entry",
    "WB_ComicEvent",
    "WB_Ending",
    "WB_Ending_Kari",
    "WB_Boot",
    "WB_LanguageSelect",
    "WB_OverkillBonus",
    "GA_MainGameState_GameOver",
    "GA_MainGameState_Ending",
    "GA_MainGameState_Ending_01",
    "BP_PlayerController_Boot",
    "BP_PlayerController_MainGame",
}
MAX_LINES_PER_FUNCTION = 160
MAX_LINES_PER_PACKAGE = 700

URL_RE = re.compile(r'https?://[^"\'\s\\]+')
TEXTCONST_KEY_RE = re.compile(r'key="([A-Za-z0-9_.]+)"')
OBJECT_RE = re.compile(r"Object<([A-Za-z0-9_]+)>")
QUOTED_SINGLE_RE = re.compile(r"'([^'\n]{1,200})'")
QUOTED_DOUBLE_RE = re.compile(r'"([^"\n]{1,500})"')
NAV_CALL_RE = re.compile(r"SetNavigationRuleExplicit\((\d+),\s*([^()]+)\)")
CONTEXT_EXPR_RE = re.compile(r"Context\(([^|]+?)\s*\|")
OFFSET_RE = re.compile(r"^@(\d+):")

# Significant pseudo-code line patterns for UI flow / behavior evidence.
SIGNIFICANT_RE = re.compile(
    r"LaunchURL|OpenLevel|OpenConfirmDialog|OpenChoiceDialog|OpenDifficultySelect|"
    r"OpenCreditsDialog|OpenSettingMenu|OpenGameMenu|RunGameMenuScript|"
    r"RunSettingMenuScript|RunScript|Create\(|AddToPlayerScreen|RemoveFromParent|"
    r"SetTextPropertyByName|SetBoolPropertyByName|SetIntPropertyByName|SetText\(|"
    r"MakeLiteralText|TextConst\[|SetVisibility|SetIsEnabled|SetRenderOpacity|"
    r"SetColorAndOpacity|SetNavigationRule|PlayAnimation|PlayManagedSE|"
    r"AsyncSaveData|ResetProgressForNewGame|DeleteSaveData|DeleteSavedLanguage|"
    r"QuitGame|SetMenuInputLocked|SetLanguage|AchieveEnding|SetSkipAvailable|"
    r"SkipToEnd|NotifyGrowthFinished|Show Choise UI|ShowChoice|SelectDifficulty|"
    r"SetCardSelected|GetSelectedDifficulty|SetEntry|SetNew|OnReadClosed|"
    r"RequestSkip|NotifyComic|AddChildToVerticalBox|Delay\(|Format\(|"
    r"GetChallenge|StartChallenge|MarkChallengeSeen|PrepareNormal|"
    r"PrepareChallenge|StartNewGameWithDifficulty|ResolveRetryButtonText|"
    r"GetRetryOpenLevelOptions|SetupChallengeGameOver|SetXPTableDifficulty|"
    r"AddBattleXP|SetBGM|PlaySE|OpenTrickList|GetSource|IsValid|Quit|"
    r"SetMessage|SubmitAnswer|SetTabSelected|SelectTab|SetOption|OnApplySettings|"
    r"OnChanged|ResetTab|SetInput|BindDelegate|AddDelegate|PlayMovie"
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def package_basename(pkg_path: str) -> str:
    return pkg_path.rstrip("/").split("/")[-1]


def is_ui_package(pkg_path: str) -> bool:
    base = package_basename(pkg_path)
    if "/Art/UI/" in pkg_path or "/Art/UI" in pkg_path:
        return True
    if base in EXTRA_EXACT:
        return True
    return base.startswith(EXTRA_PREFIXES)


def extract_literals(pseudo_lines: list[str]) -> dict:
    urls: list[str] = []
    text_keys: list[str] = []
    object_refs: list[str] = []
    string_literals: list[str] = []
    for line in pseudo_lines:
        for m in URL_RE.finditer(line):
            url = m.group(0)
            if url not in urls:
                urls.append(url)
        for m in TEXTCONST_KEY_RE.finditer(line):
            key = m.group(1)
            if key not in text_keys:
                text_keys.append(key)
        for m in OBJECT_RE.finditer(line):
            name = m.group(1)
            if name not in object_refs:
                object_refs.append(name)
        for m in QUOTED_DOUBLE_RE.finditer(line):
            s = m.group(1)
            if s and s not in string_literals and len(string_literals) < 120:
                string_literals.append(s)
        for m in QUOTED_SINGLE_RE.finditer(line):
            s = m.group(1)
            if s and s not in string_literals and len(string_literals) < 120:
                string_literals.append(s)
    return {
        "object_refs": sorted(object_refs),
        "string_literals": sorted(string_literals),
        "text_keys": sorted(text_keys),
        "urls": sorted(urls),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kismet", default=DEFAULT_KISMET, help="raw ui_kismet_dump --all JSON")
    ap.add_argument("--out", default=DEFAULT_OUT, help="output JSON path")
    args = ap.parse_args()

    kpath = Path(args.kismet)
    raw = kpath.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    if doc.get("schema") != "dgps4.ui_kismet_dump/1":
        print(f"warning: unexpected kismet schema {doc.get('schema')!r}", file=sys.stderr)

    packages_out: dict[str, dict] = {}
    runtime_nav_overrides: list[dict] = []
    url_refs: dict[str, list[dict]] = {}
    text_key_refs: dict[str, list[dict]] = {}
    subsystem_refs: Counter = Counter()
    all_packages_meta: list[dict] = []

    for pkg in sorted(doc.get("packages", []), key=lambda p: p.get("file", "")):
        pkg_path = pkg.get("package") or ("/" + pkg.get("file", "").rsplit(".", 1)[0])
        base = package_basename(pkg_path)
        all_packages_meta.append(
            {
                "file": pkg.get("file"),
                "function_count": pkg.get("function_count", 0),
                "generated_class": pkg.get("generated_class"),
                "package": pkg_path,
            }
        )
        if not is_ui_package(pkg_path):
            continue

        pkg_calls: set[str] = set()
        pkg_text_keys: set[str] = set()
        pkg_urls: set[str] = set()
        pkg_obj_refs: set[str] = set()
        handlers: list[dict] = []
        functions_meta: list[dict] = []
        seen_handler_names: set[str] = set()
        package_line_budget = MAX_LINES_PER_PACKAGE
        package_lines: list[dict] = []

        for fn in sorted(pkg.get("functions", []), key=lambda f: (f.get("export_index", 0), f.get("name", ""))):
            fname = fn.get("name", "")
            pseudo = fn.get("pseudo") or []
            calls = sorted(fn.get("calls") or [])
            lits = extract_literals(pseudo)
            functions_meta.append(
                {
                    "bytecode_count": fn.get("bytecode_count", 0),
                    "calls": calls,
                    "event_graph_call_offset": fn.get("event_graph_call_offset", 0),
                    "event_graph_function": fn.get("event_graph_function"),
                    "export_index": fn.get("export_index"),
                    "flags": fn.get("flags"),
                    "name": fname,
                }
            )
            pkg_calls.update(calls)
            pkg_text_keys.update(lits["text_keys"])
            pkg_urls.update(lits["urls"])
            pkg_obj_refs.update(lits["object_refs"])

            # Per-line cross references.
            for line in pseudo:
                off_m = OFFSET_RE.match(line)
                offset = int(off_m.group(1)) if off_m else None
                for m in URL_RE.finditer(line):
                    url_refs.setdefault(m.group(0), []).append(
                        {"function": fname, "offset": offset, "package": base}
                    )
                for m in TEXTCONST_KEY_RE.finditer(line):
                    text_key_refs.setdefault(m.group(1), []).append(
                        {"function": fname, "offset": offset, "package": base}
                    )
                for m in OBJECT_RE.finditer(line):
                    if m.group(1).startswith(("BCS_", "CBS_")):
                        subsystem_refs[m.group(1)] += 1
                nav_m = NAV_CALL_RE.search(line)
                if nav_m:
                    ctx_m = CONTEXT_EXPR_RE.search(line)
                    target_expr = nav_m.group(2).strip()
                    target_var = None
                    if target_expr.startswith("var:"):
                        target_var = target_expr[4:]
                    runtime_nav_overrides.append(
                        {
                            "direction_enum_value": int(nav_m.group(1)),
                            "function": fname,
                            "line_offset": offset,
                            "owner_expr": ctx_m.group(1).strip() if ctx_m else None,
                            "package": base,
                            "raw_line": line.strip(),
                            "target_expr": target_expr,
                            "target_widget": target_var,
                        }
                    )

            significant = [line for line in pseudo if SIGNIFICANT_RE.search(line)]
            if significant:
                curated = base in CURATED_ALL_LINES
                fn_cap = MAX_LINES_PER_FUNCTION if curated else 60
                selected = significant[:fn_cap]
                if not curated:
                    room = max(0, package_line_budget - len(package_lines))
                    selected = selected[:room]
                    package_line_budget -= len(selected)
                if selected:
                    package_lines.append(
                        {
                            "function": fname,
                            "line_count": len(selected),
                            "lines": selected,
                        }
                    )
                seen_handler_names.add(fname)

        # Significant package-level lists (all functions, not only capped lines).
        if package_lines:
            handlers = package_lines

        packages_out[base] = {
            "call_tags": sorted(pkg_calls),
            "empty_bytecode_functions": sorted(pkg.get("empty_bytecode_functions") or []),
            "file": pkg.get("file"),
            "function_count": len(functions_meta),
            "functions": functions_meta,
            "generated_class": pkg.get("generated_class"),
            "object_refs": sorted(pkg_obj_refs),
            "package": pkg_path,
            "significant_handlers": handlers,
            "significant_handler_count": len(seen_handler_names),
            "text_keys": sorted(pkg_text_keys),
            "urls": sorted(pkg_urls),
        }

    def dedupe_refs(refs: list[dict]) -> list[dict]:
        seen = set()
        out = []
        for r in refs:
            k = (r["package"], r["function"], r["offset"])
            if k in seen:
                continue
            seen.add(k)
            out.append(r)
        return sorted(out, key=lambda r: (r["package"], r["function"], -1 if r["offset"] is None else r["offset"]))

    urls_out = [
        {"url": url, "references": dedupe_refs(refs)}
        for url, refs in sorted(url_refs.items())
    ]
    text_keys_out = [
        {"key": key, "references": dedupe_refs(refs)}
        for key, refs in sorted(text_key_refs.items())
    ]

    runtime_nav_overrides.sort(
        key=lambda r: (r["package"], r["function"], -1 if r["line_offset"] is None else r["line_offset"], r["owner_expr"] or "")
    )

    total_selected_functions = sum(p["function_count"] for p in packages_out.values())

    out = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "inputs": {
            "kismet_dump": {
                "path": "$DGPS4_CACHE/work/ui_kismet_allpackages.json",
                "sha256": sha256_bytes(raw),
                "size": len(raw),
                "schema": doc.get("schema"),
                "tool": doc.get("tool"),
                "cue4parse_version": doc.get("cue4parse_version"),
                "engine": doc.get("engine"),
                "packages_scanned": doc.get("packages_scanned"),
                "packages_matched": doc.get("packages_matched"),
                "packages_with_functions": doc.get("packages_with_functions"),
                "functions_with_bytecode": doc.get("functions_with_bytecode"),
                "packages_failed": doc.get("packages_failed"),
            }
        },
        "summary": {
            "all_packages_with_functions": len(all_packages_meta),
            "all_functions_with_bytecode": doc.get("functions_with_bytecode"),
            "packages_selected": len(packages_out),
            "functions_selected": total_selected_functions,
            "signature_handlers_with_lines": sum(p["significant_handler_count"] for p in packages_out.values()),
            "runtime_nav_overrides": len(runtime_nav_overrides),
            "urls_distinct": len(urls_out),
            "text_keys_distinct": len(text_keys_out),
            "string_table_keys_referenced": len(text_keys_out),
            "packages_with_urls": sorted({r["package"] for item in urls_out for r in item["references"]}),
        },
        "runtime_navigation_overrides": runtime_nav_overrides,
        "urls": urls_out,
        "text_keys": text_keys_out,
        "packages": {k: packages_out[k] for k in sorted(packages_out)},
        "all_packages_index": all_packages_meta,
        "conventions": {
            "json_encoding": "UTF-8, ensure_ascii=false, indent=2, sorted keys, LF newlines, single trailing newline; no timestamps or absolute host paths",
            "pseudo_lines": "Only significant flow/UI lines are retained; full pseudo-code is regenerated by tools/rev/ui_kismet_dump and is not committed.",
            "runtime_navigation_overrides": "SetNavigationRuleExplicit(direction_enum_value, target_expr) executed at runtime in Blueprint bytecode; UE EUINavigation enum values: Left=0, Right=1, Up=2, Down=3. target_expr is the raw pseudo-code argument; target_widget is set only when the argument is a direct widget variable (var:NAME).",
            "confidence": "Bytecode pseudo-code derived from cooked UFunction exports via CUE4Parse; class/property names match cooked reflection data.",
        },
        "reproduction": [
            "dotnet run --project tools/rev/ui_kismet_dump -c Release -- --all --out C:/dgps4-cache/work/ui_kismet_allpackages.json",
            "python tools/rev/summarize_ui_blueprints.py --kismet C:/dgps4-cache/work/ui_kismet_allpackages.json",
        ],
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = canonical_json(out)
    out_path.write_bytes(text.encode("utf-8"))
    print(
        f"[ui-blueprint-summary] packages_selected={len(packages_out)} "
        f"functions={total_selected_functions} nav_overrides={len(runtime_nav_overrides)} "
        f"urls={len(urls_out)} text_keys={len(text_keys_out)} "
        f"-> {out_path} ({out_path.stat().st_size} bytes, sha256={sha256_file(out_path)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
