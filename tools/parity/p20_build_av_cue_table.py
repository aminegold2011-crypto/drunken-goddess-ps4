#!/usr/bin/env python3
"""p20 - derive the unconditional top-level AV cue table for the host playthrough.

The p13 recovery (``tools/gameplay/recover_av_cues.py``) decodes every
EventScript cue command from the committed derived manifests
(``analysis/gameplay/story_bundle.json``, command schema, audio/video/Fam
manifests) together with handler semantics recovered from the original
Windows UE 5.8 shipping executable (sha256 pinned below).

The p20 host playthrough composes the recovered r15 ``MainGameSession``
scenario, which invokes real EventScripts (``CS_EVENT_000_00``,
``CS_Battle_Win``, ...). That host scenario records script invocation entries
but does not execute the EventScript VM itself, so it has no presentation sink
for audio. To surface *real* cue records (never fabricated names), this tool
extracts only the commands that are guaranteed to execute whenever the script
runs:

* the cue event is a direct child of the script root command list
  (``branch_trail == [CBS_ScriptAsset/Commands]`` - no IF/Switch/Random branch),
* the command is an audible play command (``PlaySE`` or ``PlayBGM``),
* the sound reference resolves to a real entry in the committed
  ``data/audio/audio_cue_manifest.json`` (``assets`` or ``cues``).

The compact JSON table is consumed by ``src/playthrough/playthrough.cpp``:
when the r15 session trace reports ``script <name>``, the playthrough emits one
``audio`` trace record per table entry at that script's dispatch tick. Cue
identity, action, channel, volume and loop come from the recovered data;
intra-script Wait timing is not modelled by the host scenario and is documented
in ``docs/parity_playthrough.md``.

Usage:
  python tools/parity/p20_build_av_cue_table.py
  python tools/parity/p20_build_av_cue_table.py --check
  python tools/parity/p20_build_av_cue_table.py --out analysis/parity/p20_av_cue_table.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.gameplay import recover_av_cues as rac  # noqa: E402

SCHEMA = "dgps4.p20-av-cue-table/1"
GENERATOR = "tools/parity/p20_build_av_cue_table.py"
DEFAULT_OUT = "analysis/parity/p20_av_cue_table.json"
MANIFEST_PATH = "data/audio/audio_cue_manifest.json"
PLAY_COMMANDS = ("PlaySE", "PlayBGM")


def _asset_id_for(logical: str, assets: dict, cues: dict):
    """Map /Game/Bacchus/Audio/<cat>/<name> to its cue manifest id/category."""
    parts = [p for p in logical.split("/") if p]
    if len(parts) < 2:
        return None, None
    name = parts[-1]
    folder = parts[-2].lower()
    cand = f"{folder}/{name}"
    if cand in assets:
        return cand, str(assets[cand].get("cat") or folder)
    if name in cues:
        return name, str(cues[name].get("cat") or "se")
    return None, None


def build(repo: Path) -> dict:
    repo = repo.resolve()
    av = rac.generate(repo)
    manifest_text = (repo / MANIFEST_PATH).read_text(encoding="utf-8")
    manifest = json.loads(manifest_text)
    assets = manifest.get("assets") or {}
    cues = manifest.get("cues") or {}

    by_script: dict[str, list[dict]] = {}
    skipped: list[dict] = []
    for event in av["cue_events"]:
        trail = event.get("branch_trail") or []
        if (
            len(trail) != 1
            or trail[0].get("class_name") != "CBS_ScriptAsset"
            or trail[0].get("branch_key") != "Commands"
        ):
            continue
        command = event.get("command")
        if command not in PLAY_COMMANDS:
            continue
        props = event.get("effective_properties") or {}
        logical = str(props.get("Sound") or "")
        asset_id, category = _asset_id_for(logical, assets, cues)
        if not asset_id:
            skipped.append(
                {
                    "script": event["script_basename"],
                    "command": command,
                    "sound": logical,
                }
            )
            continue
        entry: dict = {
            "action": "play" if command == "PlayBGM" else "one_shot",
            "asset": logical,
            "category": category,
            "command": command,
            "cue": asset_id,
            "export_index": int(event.get("export_index", 0)),
            "order": int(event.get("top_level_order_index", 0)),
        }
        if command == "PlayBGM":
            # All 31 committed BGM assets carry the loop flag; PlayBGM has no
            # Volume property in the recovered command defaults.
            if "loop" in (assets.get(asset_id, {}).get("flags") or []):
                entry["loop"] = True
            entry["channel"] = "bgm"
        else:
            if "Volume" in props:
                entry["volume"] = float(props["Volume"])
            if "Loop" in props:
                entry["loop"] = bool(props["Loop"])
            if props.get("Name"):
                entry["name"] = str(props["Name"])
            entry["channel"] = category
        by_script.setdefault(str(event["script_basename"]), []).append(entry)

    scripts: dict[str, list[dict]] = {}
    for name in sorted(by_script):
        entries = sorted(
            by_script[name], key=lambda e: (e["order"], e["export_index"])
        )
        scripts[name] = entries

    result = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "generator_version": "1.0.0",
        "source": {
            "recovery_tool": "tools/gameplay/recover_av_cues.py",
            "recovery_schema": av.get("schema"),
            "recovery_generator_version": av.get("generator_version"),
            "source_exe_sha256": av.get("source_exe", {}).get("sha256"),
            "cue_manifest": MANIFEST_PATH,
            "cue_manifest_sha256": hashlib.sha256(
                manifest_text.encode("utf-8")
            ).hexdigest(),
            "recovery_inputs": av.get("inputs", []),
        },
        "selection": {
            "branch_trail": ["CBS_ScriptAsset/Commands"],
            "commands": list(PLAY_COMMANDS),
            "rule": "direct unconditional top-level audio play commands only; "
            "no IF/Switch/Random branch and no StopSE/StopBGM/movie commands",
            "skipped_unresolved": skipped,
        },
        "counts": {
            "scripts": len(scripts),
            "entries": sum(len(v) for v in scripts.values()),
            "play_bgm": sum(
                1 for v in scripts.values() for e in v if e["command"] == "PlayBGM"
            ),
            "play_se": sum(
                1 for v in scripts.values() for e in v if e["command"] == "PlaySE"
            ),
        },
        "scripts": scripts,
    }
    return result


def canonical_text(result: dict) -> str:
    return (
        json.dumps(result, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        + "\n"
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO_ROOT), help="Repository root")
    ap.add_argument("--out", default=DEFAULT_OUT, help="Output JSON path")
    ap.add_argument("--check", action="store_true", help="Fail if outdated")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    out = Path(args.out)
    if not out.is_absolute():
        out = repo / out
    text = canonical_text(build(repo))
    if args.check:
        if not out.exists():
            print(f"MISSING {out}", file=sys.stderr)
            return 1
        if out.read_text(encoding="utf-8") != text:
            print(
                f"STALE {out}: regenerate with {GENERATOR} --out {args.out}",
                file=sys.stderr,
            )
            return 1
        print(
            f"OK {out} sha256={hashlib.sha256(text.encode('utf-8')).hexdigest()} "
            f"bytes={len(text.encode('utf-8'))}"
        )
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(
        f"WROTE {out} sha256={hashlib.sha256(text.encode('utf-8')).hexdigest()} "
        f"bytes={len(text.encode('utf-8'))}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
