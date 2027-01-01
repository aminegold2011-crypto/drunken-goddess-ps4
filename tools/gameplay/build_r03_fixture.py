#!/usr/bin/env python3
"""Derive the r03 gameplay bundle test fixture from the e08 extracted JSON.

The fixture is a *derived* document, never a copy of raw game binaries:

* Seven asset-wrapper tables come from ``analysis/gameplay/extracted/data``:
  drinks (12), skill_items (21), fam_skills (19), key_items (3),
  deck_templates (4), game_levels (5), main_game_rule (1).
* The player level DataTable comes from
  ``analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json`` (20 rows).
* The four localization tables referenced by those records (Drink 12, FamRule 38,
  Trick 72, Item 38 entries) are included with only the ``en`` and ``ja``
  languages kept, to keep the committed fixture small. The confirmed original
  gap (DA_FamSkillItem_0010 references SYS_01RUL_10_00/_01, absent from
  DA_LocalizeTextData_FamRule) is preserved on purpose so the loader reports it
  as localization warnings.

Usage:
    python tools/gameplay/build_r03_fixture.py            # write fixture
    python tools/gameplay/build_r03_fixture.py --check    # verify up to date
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXTRACTED = REPO_ROOT / "analysis" / "gameplay" / "extracted"
DEFAULT_OUT = REPO_ROOT / "tests" / "fixtures" / "gameplay" / "r03_gameplay_bundle.json"

WRAPPER_TABLES = [
    "drinks",
    "skill_items",
    "fam_skills",
    "key_items",
    "deck_templates",
    "game_levels",
    "main_game_rule",
]
TEXT_TABLES = ["Drink", "FamRule", "Trick", "Item"]
FIXTURE_LANGUAGES = ["en", "ja"]


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def build_bundle() -> dict:
    tables: dict = {}
    for name in WRAPPER_TABLES:
        wrapper = load_json(EXTRACTED / "data" / f"{name}.json")
        tables[name] = {
            "category": wrapper["category"],
            "assetCount": wrapper["assetCount"],
            "assets": wrapper["assets"],
        }

    tables["player_levels"] = load_json(
        EXTRACTED / "data" / "tables" / "DT_PlayerLevelStatus.json"
    )

    text_tables = []
    for table_name in TEXT_TABLES:
        source = load_json(
            EXTRACTED / "text" / f"DA_LocalizeTextData_{table_name}.json"
        )
        filtered_entries = []
        for entry in source["entries"]:
            filtered_entries.append(
                {
                    "key": entry["key"],
                    "texts": {
                        language: entry["texts"][language]
                        for language in FIXTURE_LANGUAGES
                    },
                }
            )
        text_tables.append(
            {
                "asset": source["asset"],
                "className": source["className"],
                "name": source["name"],
                "exportIndex": source["exportIndex"],
                "languages": list(FIXTURE_LANGUAGES),
                "entryCount": len(filtered_entries),
                "entries": filtered_entries,
            }
        )
    tables["text_tables"] = text_tables
    return {"schemaVersion": 1, "tables": tables}


def serialize(bundle: dict) -> bytes:
    text = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def describe(bundle: dict) -> list[str]:
    tables = bundle["tables"]
    lines = []
    for name in WRAPPER_TABLES:
        lines.append(f"{name}: {len(tables[name]['assets'])} assets")
    lines.append(f"player_levels: {len(tables['player_levels']['rows'])} rows")
    for table in tables["text_tables"]:
        lines.append(
            f"text_tables[{table['name']}]: {len(table['entries'])} entries, "
            f"languages={','.join(table['languages'])}"
        )
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the output file already equals the derived bytes",
    )
    args = parser.parse_args()

    bundle = build_bundle()
    payload = serialize(bundle)
    digest = hashlib.sha256(payload).hexdigest()

    if args.check:
        if not args.out.exists():
            print(f"missing fixture: {args.out}", file=sys.stderr)
            return 1
        existing = args.out.read_bytes()
        if existing != payload:
            print(
                f"fixture out of date: {args.out} "
                f"(existing sha256 {hashlib.sha256(existing).hexdigest()}, "
                f"derived sha256 {digest})",
                file=sys.stderr,
            )
            return 1
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(payload)

    try:
        shown = args.out.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        shown = str(args.out)
    print(f"fixture: {shown}")
    for line in describe(bundle):
        print(f"  {line}")
    print(f"  bytes={len(payload)} sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
