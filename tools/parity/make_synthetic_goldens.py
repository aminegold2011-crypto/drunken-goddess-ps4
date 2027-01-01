#!/usr/bin/env python3
"""Regenerate the p14 synthetic unit-vector goldens (deterministic).

The synthetic corpus is a harness self-test: clearly labelled ``source:
"synthetic"`` vectors that exercise the complete load -> replay -> diff
pipeline in CI before real original captures (p02) and real port emitters
(p51/p20) are wired.  They are **not** game evidence and must never be cited
as original-game behaviour.

Run from the repository root::

    python tools/parity/make_synthetic_goldens.py
    python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json

The script rewrites ``tools/parity/goldens/replays/synthetic.*.replay.json``,
``tools/parity/goldens/synthetic/*.jsonl`` and ``tools/parity/goldens/manifest.json``.
Every byte written is a pure function of this script.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import runner as parity_runner  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "tools" / "parity" / "goldens" / "manifest.json"
GOLDENS_DIR = MANIFEST_PATH.parent


def _fixture_hash(label: str) -> str:
    """Deterministic synthetic fixture hash (never a hash of real game data)."""
    return hashlib.sha256(("synthetic-fixture:" + label).encode("utf-8")).hexdigest()


def _spec(
    scenario: str,
    *,
    ticks: int,
    screens: List[str],
    vector: List[Dict[str, Any]],
    summary: Dict[str, Any],
    description: str,
) -> Dict[str, Any]:
    entry_id = f"synthetic.{scenario}"
    return {
        "schema": parity_schema.REPLAY_SCHEMA,
        "id": entry_id,
        "scenario": scenario,
        "producer": "synthetic-vector",
        "tick_rate": 60,
        "ticks": ticks,
        "screens": screens,
        "provenance": "synthetic-unit-vector",
        "description": (
            "SYNTHETIC fixture (not game evidence): " + description
        ),
        "evidence": (
            "harness self-test vector; values are chosen fixtures, not captured "
            "from the original game or the port"
        ),
        "vector": vector,
        "summary": summary,
    }


def build_specs() -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. boot -> title -> menu
    # ------------------------------------------------------------------
    specs.append(
        _spec(
            "boot_title_menu",
            ticks=90,
            screens=["boot", "title", "menu"],
            vector=[
                {"type": "state", "tick": 0, "screen": "boot", "phase": "enter",
                 "raw": "boot_checks", "stack_depth": 1},
                {"type": "event", "tick": 6, "name": "boot.checks.started",
                 "data": {"sequence": 1, "state": "boot_checks"}},
                {"type": "event", "tick": 18, "name": "boot.splash.shown",
                 "data": {"sequence": 2, "state": "splash"}},
                {"type": "state", "tick": 30, "screen": "boot", "phase": "exit",
                 "raw": "splash"},
                {"type": "state", "tick": 30, "screen": "title", "phase": "enter",
                 "from": "boot", "raw": "title", "stack_depth": 1},
                {"type": "input", "tick": 36, "device": "action", "action": "Confirm",
                 "state": "press", "action_set": "GameControls"},
                {"type": "ui", "tick": 37, "screen": "title", "widget": "TitleLogo",
                 "visible": True},
                {"type": "ui", "tick": 38, "screen": "title", "widget": "MainMenuButton",
                 "visible": True, "focus": True},
                {"type": "screenshot", "tick": 40, "id": "title",
                 "sha256": _fixture_hash("boot_title_menu/title"), "width": 1920,
                 "height": 1080, "screen": "title"},
                {"type": "state", "tick": 48, "screen": "title", "phase": "exit",
                 "raw": "title"},
                {"type": "state", "tick": 48, "screen": "menu", "phase": "enter",
                 "from": "title", "raw": "main_menu", "stack_depth": 2},
                {"type": "ui", "tick": 54, "screen": "menu", "widget": "MainMenuPanel",
                 "visible": True},
                {"type": "ui", "tick": 55, "screen": "menu", "widget": "StartButton",
                 "visible": True, "focus": True},
                {"type": "ui", "tick": 56, "screen": "menu", "widget": "SettingsButton",
                 "visible": True, "focus": False},
                {"type": "input", "tick": 60, "device": "action", "action": "MoveDown",
                 "state": "press", "action_set": "MenuControls"},
                {"type": "ui", "tick": 62, "screen": "menu", "widget": "ItemList",
                 "focus": True, "value": "settings"},
                {"type": "event", "tick": 70, "name": "menu.item_focused",
                 "data": {"item": "settings"}},
            ],
            summary={
                "type": "summary", "tick": 89, "result": "ok", "final_screen": "menu",
                "counters": {"ticks": 90, "transitions": 2, "synthetic": True},
            },
            description="boot/title/menu screen transition and focus fixture.",
        )
    )

    # ------------------------------------------------------------------
    # 2. bar round (score, rng, audio, input)
    # ------------------------------------------------------------------
    specs.append(
        _spec(
            "bar_round",
            ticks=150,
            screens=["boot", "title", "menu", "bar_round"],
            vector=[
                {"type": "state", "tick": 0, "screen": "boot", "phase": "enter",
                 "raw": "boot_checks", "stack_depth": 1},
                {"type": "state", "tick": 10, "screen": "boot", "phase": "exit",
                 "raw": "boot_checks"},
                {"type": "state", "tick": 10, "screen": "title", "phase": "enter",
                 "from": "boot", "raw": "title", "stack_depth": 1},
                {"type": "state", "tick": 20, "screen": "title", "phase": "exit",
                 "raw": "title"},
                {"type": "state", "tick": 20, "screen": "menu", "phase": "enter",
                 "from": "title", "raw": "main_menu", "stack_depth": 2},
                {"type": "state", "tick": 30, "screen": "menu", "phase": "exit",
                 "raw": "main_menu"},
                {"type": "state", "tick": 30, "screen": "bar_round", "phase": "enter",
                 "from": "menu", "raw": "bar_round", "stack_depth": 2},
                {"type": "audio", "tick": 32, "action": "play", "cue": "synthetic.bar_bgm",
                 "channel": "music", "volume": 0.8, "loop": True},
                {"type": "ui", "tick": 34, "screen": "bar_round", "widget": "RoundHud",
                 "visible": True},
                {"type": "input", "tick": 36, "device": "keyboard", "key": "Enter",
                 "state": "press"},
                {"type": "input", "tick": 36, "device": "action", "action": "Confirm",
                 "state": "press", "action_set": "GameControls"},
                {"type": "event", "tick": 40, "name": "bar_round.started",
                 "data": {"round": 1}},
                {"type": "rng", "tick": 45, "stream": "gameplay", "draw": 1,
                 "value": 1686629713, "bits": 32},
                {"type": "score", "tick": 46, "target": "score", "value": 1250,
                 "delta": 250, "reason": "fixture_drink_served"},
                {"type": "ui", "tick": 47, "screen": "bar_round", "widget": "ScoreLabel",
                 "visible": True, "value": 1250},
                {"type": "input", "tick": 60, "device": "action", "action": "Confirm",
                 "state": "hold", "action_set": "GameControls"},
                {"type": "rng", "tick": 61, "stream": "gameplay", "draw": 2,
                 "value": 305419896, "bits": 32},
                {"type": "score", "tick": 62, "target": "score", "value": 1500,
                 "delta": 250, "reason": "fixture_drink_served"},
                {"type": "ui", "tick": 75, "screen": "bar_round", "widget": "ScoreLabel",
                 "value": 1500},
                {"type": "event", "tick": 80, "name": "bar_round.round_ended",
                 "data": {"round": 1, "score": 1500}},
                {"type": "audio", "tick": 81, "action": "stop", "cue": "synthetic.bar_bgm",
                 "channel": "music"},
                {"type": "ui", "tick": 90, "screen": "bar_round", "widget": "RoundHud",
                 "visible": False},
            ],
            summary={
                "type": "summary", "tick": 149, "result": "ok",
                "final_screen": "bar_round",
                "counters": {"ticks": 150, "score": 1500, "rng_draws": 2},
            },
            description="bar_round scoring, rng, audio and HUD fixture.",
        )
    )

    # ------------------------------------------------------------------
    # 3. search mode
    # ------------------------------------------------------------------
    specs.append(
        _spec(
            "search",
            ticks=120,
            screens=["boot", "title", "menu", "search"],
            vector=[
                {"type": "state", "tick": 0, "screen": "boot", "phase": "enter",
                 "raw": "boot_checks", "stack_depth": 1},
                {"type": "state", "tick": 8, "screen": "boot", "phase": "exit",
                 "raw": "boot_checks"},
                {"type": "state", "tick": 8, "screen": "title", "phase": "enter",
                 "from": "boot", "raw": "title", "stack_depth": 1},
                {"type": "state", "tick": 16, "screen": "title", "phase": "exit",
                 "raw": "title"},
                {"type": "state", "tick": 16, "screen": "menu", "phase": "enter",
                 "from": "title", "raw": "main_menu", "stack_depth": 2},
                {"type": "input", "tick": 24, "device": "action", "action": "OpenSearch",
                 "state": "press", "action_set": "MenuControls"},
                {"type": "state", "tick": 25, "screen": "menu", "phase": "exit",
                 "raw": "main_menu"},
                {"type": "state", "tick": 25, "screen": "search", "phase": "enter",
                 "from": "menu", "raw": "search", "stack_depth": 2},
                {"type": "event", "tick": 26, "name": "search.opened",
                 "data": {"tab": "fixture_tab"}},
                {"type": "ui", "tick": 28, "screen": "search", "widget": "SearchRoot",
                 "visible": True},
                {"type": "ui", "tick": 30, "screen": "search", "widget": "SearchTabs",
                 "focus": True, "value": 0},
                {"type": "input", "tick": 34, "device": "action", "action": "TabRight",
                 "state": "press", "action_set": "SearchControls"},
                {"type": "ui", "tick": 36, "screen": "search", "widget": "SearchTabs",
                 "focus": True, "value": 1},
                {"type": "input", "tick": 40, "device": "keyboard", "key": "Right",
                 "state": "hold"},
                {"type": "input", "tick": 41, "device": "action", "action": "MoveRight",
                 "state": "hold", "action_set": "SearchControls"},
                {"type": "event", "tick": 44, "name": "search.query_changed",
                 "data": {"query": "fixture", "cursor": 1}},
                {"type": "rng", "tick": 50, "stream": "search", "draw": 1,
                 "value": 3735928559, "bits": 32},
                {"type": "event", "tick": 52, "name": "search.item_found",
                 "data": {"item": "synthetic_item_01", "slot": 0}},
                {"type": "ui", "tick": 53, "screen": "search", "widget": "ResultGrid",
                 "visible": True, "focus": True, "value": "synthetic_item_01"},
                {"type": "ui", "tick": 60, "screen": "search", "widget": "ItemDetail",
                 "visible": True, "text": "synthetic fixture detail"},
                {"type": "state", "tick": 90, "screen": "search", "phase": "exit",
                 "raw": "search"},
                {"type": "state", "tick": 90, "screen": "menu", "phase": "enter",
                 "from": "search", "raw": "main_menu", "stack_depth": 2},
                {"type": "event", "tick": 91, "name": "search.closed",
                 "data": {"items_found": 1}},
            ],
            summary={
                "type": "summary", "tick": 119, "result": "ok", "final_screen": "menu",
                "counters": {"ticks": 120, "items_found": 1, "query_chars": 7},
            },
            description="search mode tab/query/result fixture.",
        )
    )

    # ------------------------------------------------------------------
    # 4. result screen
    # ------------------------------------------------------------------
    specs.append(
        _spec(
            "result",
            ticks=80,
            screens=["bar_round", "result"],
            vector=[
                {"type": "state", "tick": 0, "screen": "bar_round", "phase": "enter",
                 "raw": "bar_round", "stack_depth": 2},
                {"type": "event", "tick": 5, "name": "bar_round.round_ended",
                 "data": {"round": 1, "score": 3200}},
                {"type": "score", "tick": 6, "target": "score", "value": 3200,
                 "delta": 1950, "reason": "fixture_round_result"},
                {"type": "audio", "tick": 10, "action": "one_shot",
                 "cue": "synthetic.result_stinger", "channel": "sfx", "volume": 1.0},
                {"type": "state", "tick": 20, "screen": "bar_round", "phase": "exit",
                 "raw": "bar_round"},
                {"type": "state", "tick": 20, "screen": "result", "phase": "enter",
                 "from": "bar_round", "raw": "result", "stack_depth": 2},
                {"type": "ui", "tick": 22, "screen": "result", "widget": "ResultPanel",
                 "visible": True},
                {"type": "ui", "tick": 24, "screen": "result", "widget": "ScoreSummary",
                 "visible": True, "text": "fixture score 3200"},
                {"type": "ui", "tick": 26, "screen": "result", "widget": "RankBadge",
                 "visible": True, "value": "fixture_rank"},
                {"type": "screenshot", "tick": 30, "id": "result",
                 "sha256": _fixture_hash("result/result"), "width": 1920,
                 "height": 1080, "screen": "result"},
                {"type": "input", "tick": 40, "device": "action", "action": "Confirm",
                 "state": "press", "action_set": "GameControls"},
                {"type": "event", "tick": 45, "name": "result.confirmed",
                 "data": {"next": "fixture_next"}},
            ],
            summary={
                "type": "summary", "tick": 79, "result": "ok", "final_screen": "result",
                "counters": {"ticks": 80, "score": 3200},
            },
            description="result screen score summary and confirm fixture.",
        )
    )

    # ------------------------------------------------------------------
    # 5. save / load
    # ------------------------------------------------------------------
    save_slot_sha = _fixture_hash("save/slot_01")
    specs.append(
        _spec(
            "save_load",
            ticks=100,
            screens=["boot", "title", "menu", "save", "load"],
            vector=[
                {"type": "state", "tick": 0, "screen": "boot", "phase": "enter",
                 "raw": "boot_checks", "stack_depth": 1},
                {"type": "state", "tick": 6, "screen": "boot", "phase": "exit",
                 "raw": "boot_checks"},
                {"type": "state", "tick": 6, "screen": "title", "phase": "enter",
                 "from": "boot", "raw": "title", "stack_depth": 1},
                {"type": "state", "tick": 12, "screen": "title", "phase": "exit",
                 "raw": "title"},
                {"type": "state", "tick": 12, "screen": "menu", "phase": "enter",
                 "from": "title", "raw": "main_menu", "stack_depth": 2},
                {"type": "input", "tick": 18, "device": "action", "action": "SaveGame",
                 "state": "press", "action_set": "MenuControls"},
                {"type": "state", "tick": 19, "screen": "menu", "phase": "exit",
                 "raw": "main_menu"},
                {"type": "state", "tick": 19, "screen": "save", "phase": "enter",
                 "from": "menu", "raw": "save", "stack_depth": 2},
                {"type": "save", "tick": 20, "action": "save", "slot": "slot_01",
                 "result": "ok", "sha256": save_slot_sha, "size": 4096},
                {"type": "event", "tick": 21, "name": "save.completed",
                 "data": {"slot": "slot_01", "result": "ok"}},
                {"type": "ui", "tick": 24, "screen": "save", "widget": "SaveSlotList",
                 "visible": True, "focus": True, "value": "slot_01"},
                {"type": "state", "tick": 30, "screen": "save", "phase": "exit",
                 "raw": "save"},
                {"type": "state", "tick": 30, "screen": "load", "phase": "enter",
                 "from": "save", "raw": "load", "stack_depth": 2},
                {"type": "save", "tick": 31, "action": "load", "slot": "slot_01",
                 "result": "ok", "sha256": save_slot_sha, "size": 4096},
                {"type": "event", "tick": 32, "name": "load.completed",
                 "data": {"slot": "slot_01", "result": "ok"}},
                {"type": "ui", "tick": 34, "screen": "load", "widget": "SaveSlotList",
                 "visible": True, "focus": True, "value": "slot_01"},
                {"type": "ui", "tick": 36, "screen": "load", "widget": "LoadButton",
                 "visible": True, "focus": False},
                {"type": "save", "tick": 40, "action": "load", "slot": "slot_02",
                 "result": "missing"},
                {"type": "event", "tick": 41, "name": "load.failed",
                 "data": {"reason": "missing", "slot": "slot_02"}},
                {"type": "ui", "tick": 45, "screen": "load", "widget": "LoadError",
                 "visible": True, "text": "fixture slot missing"},
                {"type": "save", "tick": 50, "action": "delete", "slot": "slot_02",
                 "result": "missing"},
                {"type": "state", "tick": 60, "screen": "load", "phase": "exit",
                 "raw": "load"},
                {"type": "state", "tick": 60, "screen": "menu", "phase": "enter",
                 "from": "load", "raw": "main_menu", "stack_depth": 2},
            ],
            summary={
                "type": "summary", "tick": 99, "result": "ok", "final_screen": "menu",
                "counters": {"ticks": 100, "saves": 1, "loads": 2, "deletes": 1},
            },
            description="save/load/delete slot fixture.",
        )
    )

    # ------------------------------------------------------------------
    # 6. settings
    # ------------------------------------------------------------------
    specs.append(
        _spec(
            "settings",
            ticks=100,
            screens=["boot", "title", "menu", "settings"],
            vector=[
                {"type": "state", "tick": 0, "screen": "boot", "phase": "enter",
                 "raw": "boot_checks", "stack_depth": 1},
                {"type": "state", "tick": 5, "screen": "boot", "phase": "exit",
                 "raw": "boot_checks"},
                {"type": "state", "tick": 5, "screen": "title", "phase": "enter",
                 "from": "boot", "raw": "title", "stack_depth": 1},
                {"type": "state", "tick": 10, "screen": "title", "phase": "exit",
                 "raw": "title"},
                {"type": "state", "tick": 10, "screen": "menu", "phase": "enter",
                 "from": "title", "raw": "main_menu", "stack_depth": 2},
                {"type": "input", "tick": 16, "device": "action",
                 "action": "OpenSettings", "state": "press",
                 "action_set": "MenuControls"},
                {"type": "state", "tick": 17, "screen": "menu", "phase": "exit",
                 "raw": "main_menu"},
                {"type": "state", "tick": 17, "screen": "settings", "phase": "enter",
                 "from": "menu", "raw": "settings", "stack_depth": 2},
                {"type": "ui", "tick": 18, "screen": "settings", "widget": "SettingsRoot",
                 "visible": True},
                {"type": "ui", "tick": 20, "screen": "settings", "widget": "VolumeSlider",
                 "visible": True, "focus": True, "value": 0.75},
                {"type": "ui", "tick": 22, "screen": "settings",
                 "widget": "VibrationToggle", "visible": True, "value": True},
                {"type": "input", "tick": 26, "device": "action", "action": "MoveLeft",
                 "state": "press", "action_set": "MenuControls"},
                {"type": "ui", "tick": 27, "screen": "settings", "widget": "VolumeSlider",
                 "visible": True, "focus": True, "value": 0.5},
                {"type": "event", "tick": 28, "name": "settings.changed",
                 "data": {"key": "master_volume", "value": 0.5}},
                {"type": "audio", "tick": 29, "action": "play", "cue": "synthetic.ui_move",
                 "channel": "ui", "volume": 0.8, "loop": False},
                {"type": "input", "tick": 36, "device": "keyboard", "key": "Escape",
                 "state": "press"},
                {"type": "input", "tick": 37, "device": "action", "action": "Cancel",
                 "state": "press", "action_set": "MenuControls"},
                {"type": "audio", "tick": 40, "action": "play", "cue": "synthetic.ui_back",
                 "channel": "ui", "volume": 0.8, "loop": False},
                {"type": "state", "tick": 42, "screen": "settings", "phase": "exit",
                 "raw": "settings"},
                {"type": "state", "tick": 42, "screen": "menu", "phase": "enter",
                 "from": "settings", "raw": "main_menu", "stack_depth": 2},
                {"type": "ui", "tick": 43, "screen": "menu", "widget": "MainMenuPanel",
                 "visible": True},
            ],
            summary={
                "type": "summary", "tick": 99, "result": "ok", "final_screen": "menu",
                "counters": {"ticks": 100, "changed": 1},
            },
            description="settings slider/toggle/cancel fixture.",
        )
    )

    return specs


def _dumps_replay(spec: Dict[str, Any]) -> str:
    return (
        json.dumps(spec, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )


def main() -> int:
    replays_dir = GOLDENS_DIR / "replays"
    replays_dir.mkdir(parents=True, exist_ok=True)
    specs = build_specs()
    # Rebuild the synthetic entries with deterministic order, but preserve any
    # non-synthetic entries (e.g. source=original reference captures). Running
    # this generator must never drop real captures from the unified manifest.
    if MANIFEST_PATH.exists():
        existing = parity_goldens.load_manifest(MANIFEST_PATH)
        existing["entries"] = [
            e for e in existing["entries"] if e.get("source") != "synthetic"
        ]
        MANIFEST_PATH.write_bytes(
            parity_goldens.canonical_manifest_text(existing).encode("utf-8")
        )
    for spec in specs:
        entry_id = spec["id"]
        replay_rel = f"replays/{entry_id}.replay.json"
        replay_path = GOLDENS_DIR / replay_rel
        replay_path.write_bytes(_dumps_replay(spec).encode("utf-8"))
        records, _meta = parity_runner.execute_replay(
            replay_path, repo_root=REPO_ROOT
        )
        # Write via a temporary path under the goldens dir, then let add-golden
        # validate + copy + hash + update the manifest.
        tmp_rel = f"synthetic/.tmp-{entry_id}.jsonl"
        tmp_path = GOLDENS_DIR / tmp_rel
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        parity_schema.write_trace_file(tmp_path, records)
        try:
            entry = parity_goldens.add_golden(
                MANIFEST_PATH,
                tmp_path,
                entry_id,
                replay=replay_rel,
                gate=True,
                tolerance_profile="exact",
                description=spec["description"],
                added_by="agent-17/p14",
                replace=True,
                write=True,
            )
        finally:
            if tmp_path.exists():
                tmp_path.unlink()
        print(
            f"wrote {entry['path']} records={entry['records']} "
            f"bytes={entry['bytes']} sha256={entry['sha256']}"
        )
    print(f"manifest {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()} entries={len(specs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
