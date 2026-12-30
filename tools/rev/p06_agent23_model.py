"""Reference model for the recovered U10/U15 native slice (task p06, agent-23).

Pure Python, stdlib only.  The semantics mirror the shipping exe
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (SHA-256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):

U10 (challenge rounds):
  0x144e0aec0  Resolve current UBCS_GameLevelDataAsset record
  0x144e0a690  LookupChallengeSkipCost(progress, count) -> cost or -1
  0x144e08170  CanAdvanceChallenge(progress, count)
  0x144e13590  AdvanceChallengeRounds(progress, count, cost)
  0x144d90be0 / 0x144d90b70  cond_ChallengeCanAdvance5 / 10
  0x144d72540 / 0x144d72570  cmd_AdvanceChallengeRounds ctor / Execute
  0x144e0c540  ChallengeMode check
U15 (level advance approval):
  0x144e29b80  set SoulSubsystem +0x31a (script approval byte)
  0x144d72660  cmd_ApproveLevelAdvance Execute
  0x144e2e820  AreAdvanceConditionsMet(soul, player, add)
  0x144e35e40  condition impl (add = ClearedRound < CurrentRound)
  0x144d90820  cond_AdvanceConditionMetOnWin
  0x144e35b20  TryAdvanceGameLevelOnRoundStart
  0x144e34710  resolve addressable key item entry (id at +0x2c)
  0x144e12940  SetGameLevel (clamp, reset CurrentLevelWinCount, notify)
  0x144e12a30  SetCurrentLevelWinCount (clamp>=0, +0x1a0 round%10==0)
  0x144e0d290  TouchProgress (+0x41a=1, broadcast byte on +0xb0)

Offsets confirmed by property descriptors for BCS_PlayerProgressSubsystem:
  +0x19c CurrentGameLevel, +0x238 CurrentCoins, +0x26c CurrentRound,
  +0x270 ClearedRound, +0x274 CurrentLevelWinCount, +0x2d0 MainGameRule.
For BCS_SoulSubsystem (class getter 0x144cff6e0):
  +0x58 OnKeyItemsChanged, +0xc8 OwnedKeyItemIDs, +0xd0 count.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

DEFAULT_SKIP_OPTIONS: tuple[tuple[int, int], ...] = ((5, 400), (10, 800))
# Cooked DA_GameLevel_05.AdvanceCondition.RequiredLevelWinCount (cooked JSON).
LEVEL5_REQUIRED_WIN_COUNT = 99


def s32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value & 0x80000000 else value


@dataclass
class ItemReq:
    """One 0x28-byte soft-object entry in an FKeyItemRequirement-like array.

    status:
      ok          entry+8 non-null, resolves, class check passes -> id at obj+0x2c
      nullptr     entry+8 == 0 (skipped in the required-item loop)
      demo        DemoBuild stub 0x144480680 returns true (forces id 0 / failure)
      unresolved  soft reference fails to resolve
      wrongclass  object resolves but class check fails
      id0         object resolves/class passes but id at +0x2c is 0
    """

    key_item_id: int = 0
    status: str = "ok"


@dataclass
class LevelData:
    skip_options: list[tuple[int, int]] = field(
        default_factory=lambda: list(DEFAULT_SKIP_OPTIONS)
    )
    enabled: bool = True                       # bEnabled, byte +0x90
    require_script_approval: bool = False      # bRequireScriptApproval, byte +0x91
    required_key_items: list[ItemReq] = field(default_factory=list)  # +0x98/+0xa0, stride 0x28
    required_level_win_count: int = 0          # +0xa8
    lost_key_items: list[ItemReq] = field(default_factory=list)      # +0x70/+0x78, stride 0x28


@dataclass
class GameRuleData:
    levels: list[LevelData | None]


@dataclass
class PlayerProgress:
    data: GameRuleData | None = None
    current_game_level: int = 1
    coins: int = 0
    win_count: int = 0
    current_round: int = 0
    cleared_round: int = 0
    flag_41a: bool = False
    flag_1a0: bool = False
    flag_1dc: int = 0
    flag_1e0: bool = False
    events: list[list[Any]] = field(default_factory=list)


@dataclass
class SoulSubsystem:
    owned_key_item_ids: list[int] = field(default_factory=list)
    approval_flag: bool = False  # byte +0x31a, set by 0x144e29b80
    lock_flag_319: int = 0       # byte +0x319, blocks TryAdvance
    events: list[list[Any]] = field(default_factory=list)


def default_levels() -> list[LevelData]:
    """Cooked AdvanceCondition / KeyItemsLostOnLevelStart data for DA_GameLevel_01..05.

    ChallengeSkipOptions is absent from all five cooked assets, so the ctor
    defaults (5 -> 400, 10 -> 800) apply to every level.
    Key item ids (101/102/103) are fixture ids for Silver/Gold/GoddessFragment.
    """

    return [
        LevelData(
            enabled=True,
            require_script_approval=False,
            required_key_items=[ItemReq(101, "ok")],
            required_level_win_count=0,
            lost_key_items=[],
        ),
        LevelData(
            enabled=True,
            require_script_approval=False,
            required_key_items=[ItemReq(102, "ok")],
            required_level_win_count=0,
            lost_key_items=[],
        ),
        LevelData(
            enabled=True,
            require_script_approval=True,
            required_key_items=[ItemReq(103, "ok")],
            required_level_win_count=3,
            lost_key_items=[ItemReq(101, "ok"), ItemReq(102, "ok")],
        ),
        LevelData(
            enabled=True,
            require_script_approval=False,
            required_key_items=[],
            required_level_win_count=3,
            lost_key_items=[],
        ),
        LevelData(
            enabled=True,
            require_script_approval=False,
            required_key_items=[],
            required_level_win_count=LEVEL5_REQUIRED_WIN_COUNT,
            lost_key_items=[],
        ),
    ]


def default_progress(current_game_level: int = 5, **kwargs: Any) -> PlayerProgress:
    return PlayerProgress(data=GameRuleData(default_levels()), current_game_level=current_game_level, **kwargs)


def resolve_level(progress: PlayerProgress, level: int) -> LevelData | None:
    """0x144e0aec0: data=[progress+0x2d0]; idx=level-1; bounds-checked soft-ref resolve."""
    if progress.data is None:
        return None
    idx = level - 1
    if idx < 0 or idx >= len(progress.data.levels):
        return None
    return progress.data.levels[idx]


def lookup_skip_cost(progress: PlayerProgress | None, count: int) -> int:
    """0x144e0a690: linear scan of (int32 count,int32 cost) pairs at rec+0x40."""
    if progress is None:
        return -1
    rec = resolve_level(progress, progress.current_game_level)
    if rec is None:
        return -1
    for key, value in rec.skip_options:
        if key == count:
            return value
    return -1


def challenge_mode(progress: PlayerProgress | None, demo: bool = False) -> bool:
    """0x144e0c540: !DemoBuild && data && count>1 && CurrentGameLevel==count."""
    if demo:
        return False
    if progress is None:
        return False
    if progress.data is None:
        return False
    count = len(progress.data.levels)
    if count <= 1:
        return False
    return progress.current_game_level == count


def can_advance(progress: PlayerProgress | None, count: int, demo: bool = False) -> bool:
    """0x144e08170: ChallengeCanAdvance5/10 predicate."""
    if demo:  # 0x144480680 -> false in shipping; if true, predicate returns false
        return False
    if progress is None:
        return False
    data = progress.data
    if data is None:
        return False
    data_count = len(data.levels)
    if data_count <= 1:
        return False
    if progress.current_game_level != data_count:
        return False
    rec = resolve_level(progress, progress.current_game_level)
    if rec is None:
        return False
    cost: int | None = None
    for key, value in rec.skip_options:
        if key == count:
            cost = value
            break
    if cost is None:
        return False
    if cost < 0:
        return False
    if not rec.enabled:
        return False
    eax = s32(progress.win_count + 1)
    if eax < 1:  # signed jl
        return False
    if count <= 0:
        return False
    if progress.coins < cost:
        return False
    required = rec.required_level_win_count
    if required <= 0:
        return False
    if (eax + count) > required:
        return False
    return True


def touch_progress(progress: PlayerProgress) -> None:
    """0x144e0d290: if byte+0x41a==0 set it 1 and broadcast byte 1 on +0xb0."""
    if not progress.flag_41a:
        progress.flag_41a = True
        progress.events.append(["progress_flag_b0", True])


def set_level_win_count(progress: PlayerProgress, value: int) -> None:
    """0x144e12a30: clamp >=0; if changed set +0x274, +0x1a0=(CurrentRound%10==0), touch."""
    value = max(0, value)
    if progress.win_count == value:
        return
    progress.win_count = value
    progress.flag_1a0 = (progress.current_round % 10) == 0
    touch_progress(progress)


def set_game_level(progress: PlayerProgress, new_level: int) -> bool:
    """0x144e12940: clamp [1,max(nlevels,1)]; if changed set level, reset win count, notify."""
    if progress.data is None:
        max_level = 1
    else:
        max_level = max(len(progress.data.levels), 1)
    new = new_level
    if new > max_level:  # cmovl eax, edx => eax = min(max_level, new_level)
        new = max_level
    if new < 1:
        new = 1
    old = progress.current_game_level
    if old == new:
        return False
    progress.current_game_level = new
    progress.win_count = 0
    progress.events.append(["level_changed", old, new])
    # Native then notifies world listener(s) via 0x142f057b0/0x144de9ec0 when a world exists.
    touch_progress(progress)
    return True


def advance_challenge_rounds(
    progress: PlayerProgress | None, count: int, cost: int, demo: bool = False
) -> bool:
    """0x144e13590: charge coins, add count to CurrentLevelWinCount, clear +0x1dc/+0x1e0, touch."""
    if demo:
        return False
    if progress is None:
        return False
    data = progress.data
    if data is None:
        return False
    data_count = len(data.levels)
    if data_count <= 1:
        return False
    if progress.current_game_level != data_count:
        return False
    rec = resolve_level(progress, progress.current_game_level)
    if rec is None:
        return False
    if not rec.enabled:
        return False
    if lookup_skip_cost(progress, count) != cost:
        return False
    r9 = s32(progress.win_count + 1)
    if r9 < 1:
        return False
    if count <= 0:
        return False
    if cost < 0:
        return False
    if progress.coins < cost:
        return False
    if rec.required_level_win_count <= 0:
        return False
    if (r9 + count) > rec.required_level_win_count:
        return False
    old_coins = progress.coins
    progress.coins = s32(progress.coins - cost)
    if progress.coins != old_coins:
        progress.events.append(["coins_changed", old_coins, progress.coins])
    set_level_win_count(progress, s32(r9 + count) - 1)
    progress.flag_1dc = 0
    progress.flag_1e0 = False
    touch_progress(progress)
    return True


def cmd_advance_challenge_rounds(
    progress: PlayerProgress | None,
    count: int = 5,
    demo: bool = False,
    ctx_present: bool = True,
) -> bool:
    """0x144d72570 Execute: resolve context/progress, lookup cost, call 0x144e13590, return false."""
    if not ctx_present or progress is None:
        return False
    cost = lookup_skip_cost(progress, count)
    advance_challenge_rounds(progress, count, cost, demo=demo)
    return False


def cmd_approve_level_advance(soul: SoulSubsystem | None, found: bool = True) -> bool:
    """0x144d72660 Execute: find SoulSubsystem entry, call 0x144e29b80, always return false."""
    if soul is not None and found:
        soul.approval_flag = True
    return False


def check_advance_condition(soul: SoulSubsystem, player: PlayerProgress | None, add: int) -> bool:
    """0x144e2e820: advance prerequisites used by TryAdvance and AdvanceConditionMetOnWin."""
    if player is None:
        return False
    max_level = max(len(player.data.levels), 1) if player.data is not None else 1
    lvl = min(max_level, player.current_game_level)
    rec = resolve_level(player, lvl)
    if rec is None:
        return False
    if not rec.enabled:
        return False
    if rec.require_script_approval:
        if not soul.approval_flag:
            return False
    else:
        if s32(player.win_count + add) < rec.required_level_win_count:
            return False
    for req in rec.required_key_items:
        if req.status == "nullptr":
            continue
        if req.status == "demo":
            return False
        if req.status in ("unresolved", "wrongclass"):
            return False
        kid = req.key_item_id if req.status == "ok" else 0
        if kid == 0:
            return False
        if kid not in soul.owned_key_item_ids:
            return False
    return True


def advance_condition_met_on_win(soul: SoulSubsystem, player: PlayerProgress | None) -> bool:
    """0x144e35e40: add = (ClearedRound < CurrentRound) ? 1 : 0; call 0x144e2e820."""
    if player is None:
        return False
    add = 1 if player.cleared_round < player.current_round else 0
    return check_advance_condition(soul, player, add)


def try_advance_game_level_on_round_start(
    soul: SoulSubsystem, player: PlayerProgress | None
) -> int:
    """0x144e35b20: advance one level if prerequisites pass; consumes approval byte; strips lost items."""
    def fail() -> int:
        soul.approval_flag = False
        return 0

    if soul.lock_flag_319 != 0:
        return fail()
    if player is None:
        return fail()
    cur = player.current_game_level
    max_level = max(len(player.data.levels), 1) if player.data is not None else 1
    if cur >= max_level:
        return fail()
    if not check_advance_condition(soul, player, 0):
        return fail()
    set_game_level(player, cur + 1)
    if player.current_game_level == cur:
        return fail()
    rec = resolve_level(player, player.current_game_level)
    if rec is None:
        soul.approval_flag = False
        return 1
    for req in rec.lost_key_items:
        kid = req.key_item_id if req.status == "ok" else 0
        if kid == 0 or not soul.owned_key_item_ids:
            continue
        old = list(soul.owned_key_item_ids)
        new = [item for item in old if item != kid]
        if len(new) != len(old):
            soul.owned_key_item_ids = new
            soul.events.append(["key_items_changed", old, new])
    soul.approval_flag = False
    return 1


# ---------------------------------------------------------------------------
# Declarative vector replay (used by tests and deterministic vector checks)
# ---------------------------------------------------------------------------

def _level_from_spec(spec: dict[str, Any] | None) -> LevelData | None:
    if spec is None:
        return None
    skip = spec.get("skip")
    if skip is None:
        options = list(DEFAULT_SKIP_OPTIONS)
    else:
        options = [(int(a), int(b)) for a, b in skip]

    def items(key: str) -> list[ItemReq]:
        out: list[ItemReq] = []
        for entry in spec.get(key, []):
            kid, status = entry
            out.append(ItemReq(int(kid), str(status)))
        return out

    return LevelData(
        skip_options=options,
        enabled=bool(spec.get("enabled", True)),
        require_script_approval=bool(spec.get("approval", False)),
        required_key_items=items("req_items"),
        required_level_win_count=int(spec.get("req_win", 0)),
        lost_key_items=items("lost_items"),
    )


def build_from_setup(setup: dict[str, Any]) -> tuple[PlayerProgress, SoulSubsystem]:
    if setup.get("data_null", False):
        data = None
    else:
        specs = setup.get("levels")
        if specs is None:
            specs = [
                {"req_items": [[101, "ok"]], "req_win": 0},
                {"req_items": [[102, "ok"]], "req_win": 0},
                {
                    "approval": True,
                    "req_items": [[103, "ok"]],
                    "req_win": 3,
                    "lost_items": [[101, "ok"], [102, "ok"]],
                },
                {"req_win": 3},
                {"req_win": LEVEL5_REQUIRED_WIN_COUNT},
            ]
        data = GameRuleData([_level_from_spec(spec) for spec in specs])
    progress = PlayerProgress(
        data=data,
        current_game_level=int(setup.get("level", 1)),
        coins=int(setup.get("coins", 0)),
        win_count=int(setup.get("win_count", 0)),
        current_round=int(setup.get("round", 0)),
        cleared_round=int(setup.get("cleared_round", 0)),
        flag_41a=bool(setup.get("flag41a", False)),
        flag_1a0=bool(setup.get("flag1a0", False)),
        flag_1dc=int(setup.get("d1dc", 0)),
        flag_1e0=bool(setup.get("b1e0", False)),
    )
    soul = SoulSubsystem(
        owned_key_item_ids=[int(x) for x in setup.get("owned", [])],
        approval_flag=bool(setup.get("approval", False)),
        lock_flag_319=int(setup.get("lock319", 0)),
    )
    return progress, soul


def snapshot(progress: PlayerProgress | None, soul: SoulSubsystem | None) -> dict[str, Any]:
    return {
        "level": None if progress is None else progress.current_game_level,
        "coins": None if progress is None else progress.coins,
        "win_count": None if progress is None else progress.win_count,
        "round": None if progress is None else progress.current_round,
        "flag41a": None if progress is None else progress.flag_41a,
        "flag1a0": None if progress is None else progress.flag_1a0,
        "d1dc": None if progress is None else progress.flag_1dc,
        "b1e0": None if progress is None else progress.flag_1e0,
        "approval": None if soul is None else soul.approval_flag,
        "owned": None if soul is None else soul.owned_key_item_ids,
        "progress_events": None if progress is None else progress.events,
        "soul_events": None if soul is None else soul.events,
    }


def run_vector(vector: dict[str, Any]) -> dict[str, Any]:
    setup = vector.get("setup", {})
    demo = bool(setup.get("demo", False))
    progress, soul = build_from_setup(setup)
    if setup.get("player_null", False):
        progress = None
    action = vector["action"]
    op = action["op"]
    args = action.get("args", {})
    result: Any = None
    if op == "lookup_skip_cost":
        result = lookup_skip_cost(progress, int(args["count"]))
    elif op == "can_advance":
        result = can_advance(progress, int(args["count"]), demo=demo)
    elif op == "challenge_mode":
        result = challenge_mode(progress, demo=demo)
    elif op == "advance_challenge_rounds":
        result = advance_challenge_rounds(
            progress, int(args["count"]), int(args["cost"]), demo=demo
        )
    elif op == "cmd_advance_challenge_rounds":
        result = cmd_advance_challenge_rounds(
            progress,
            int(args.get("count", 5)),
            demo=demo,
            ctx_present=bool(setup.get("ctx", True)),
        )
    elif op == "set_game_level":
        set_game_level(progress, int(args["new_level"]))
    elif op == "set_level_win_count":
        set_level_win_count(progress, int(args["value"]))
    elif op == "cmd_approve_level_advance":
        result = cmd_approve_level_advance(soul, found=bool(args.get("found", True)))
    elif op == "check_advance_condition":
        result = check_advance_condition(soul, progress, int(args.get("add", 0)))
    elif op == "advance_condition_met_on_win":
        result = advance_condition_met_on_win(soul, progress)
    elif op == "try_advance_on_round_start":
        result = try_advance_game_level_on_round_start(soul, progress)
    else:
        raise ValueError(f"unknown vector op: {op}")
    return {"result": result, "state": snapshot(progress, soul)}


def main(argv: Iterable[str] | None = None) -> int:
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Replay p06 agent-23 U10/U15 vectors")
    parser.add_argument("--vectors", required=True, type=Path)
    ns = parser.parse_args(list(argv) if argv is not None else None)
    payload = json.loads(ns.vectors.read_text(encoding="utf-8"))
    vector_list = payload["vectors"] if isinstance(payload, dict) else payload
    passed = 0
    failed = 0
    for vector in vector_list:
        actual = run_vector(vector)
        expected = vector["expect"]
        if actual == expected:
            passed += 1
        else:
            failed += 1
            print(f"FAIL {vector['id']}")
            print(f"  expected: {json.dumps(expected, sort_keys=True)}")
            print(f"  actual  : {json.dumps(actual, sort_keys=True)}")
    print(f"vectors: {passed} passed, {failed} failed, total {len(vector_list)}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
