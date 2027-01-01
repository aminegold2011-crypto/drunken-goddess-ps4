# par03 agent-43 evidence bundle (independent exe-emulation differential)

Branch `agent-43/help-par03`, report `reports/helpers/par03-agent-43.md`.
Covers P03-E (independent formula/constant re-derivation from the original exe
via direct emulation), cross-checks P03-B (coin/score/XP transitions), and
serves big-team rows P93-48 / P95-19 (p86 scoring/result/session conformance).

## Provenance

- Original executable (NOT included here):
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  size `151393064`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  image base `0x140000000`.
- Pinned candidate: `origin/agent-2/p95 @ a520f1f10b4615923f5560f90e2937974afea171`
  (worktree used: `C:\dgps4-a43\work\cand_par03`).
  Scoring files are byte-identical to candidate `2c594d42`:
  - `src/gameplay/scoring_recovered.cpp` (66,343 B)
    sha256 `e67b79066ce3a268772deee3b9eb758d6deaab74e5e7103615a73e07518b3676`
  - `tools/gameplay/p07_scoring_model.py` (110,860 B)
    sha256 `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264`
  - `analysis/gameplay/scoring_vectors.json` (244,126 B)
    sha256 `2bbea42d1118c1cf201acd3f193462deb74004820a304cc5fba2b7cec9c9b7e7`
- Level table input (candidate extract):
  `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json` (2,891 B, 20 rows)
  sha256 `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf`.
- fix03 comparison worktree: `C:\dgps4-a43\work\fix03_a43` =
  `origin/agent-37/fix03 @ fa616d3c`.
- Toolchain: Python 3.12.10, Unicorn 2.1.4, Capstone 5.0.7, pefile (IAT import check),
  Windows x64 host.

## Files

| file | bytes | sha256 |
|---|---:|---|
| `par03_emu43.py` | 15462 | `355d95e0217a253d32a3b4c8f49bb0e22f80f0295032e0180ed2d5754744d794` |
| `par03_probe43.py` | 46886 | `3b6206c40416e6ee0659083990d7df264cbb19e4c7b5a7ff3a518b36b24c49df` |
| `par03_agent43_results.json` | 110813 | `f9aa93e23b73e96e6ed40f5e2725d29a234a84b31f270bbc7cd5c079b65e8acb` |
| `par03_run4.txt` | 14628 | `5f00144b386845a84fe28d94a9f9028ce93ba1d7f1e8921080d957cc1c383aaf` |
| `p02c_recheck_a520f1f1.json` | 59930 | `9a7316aca667696e2f4f19cd9992d3e856e05e243923d4e4972e395807f7ebce` |
| `p02c_fixed_real_finite.json` | 59475 | `ef8df3434ad32f778b40d7985f324e56f083280cdeeca1f69a0942113cbcf29b` |
| `patch_a17_fixed.py` | 1420 | `be56e599d875f41b0cca4087ff322fe4a4a5374d556f7543c4e3752cbc351e5b` |
| `delta_vs_agent17.json` | 8642 | `2d99cc7acbbace8e36c40bca55707999fd0ce34b58a9aebf36740b0a34a6de91` |
| `corpus_audit.json` | 3590 | `be76b631d4637cae411d5ac084e20037f4cc5b5982c9d50ff4d0d51aaeef5b07` |
| `make_fix03b_probe.py` | 11237 | `bc0dc950b316a7f7a1a20f311a09c09f96ec645eb453018ebeb67404dc893800` |
| `par03_probe43_fix03b.py` | 48392 | `b5c1581dca8fb44c290261af59310ebb730326663c56c30d26abcde6f055c445` |
| `par03_agent43_results_fix03b.json` | 118259 | `3e3ab49b595f832b531d29fc6838c3c7c2446a85466183f8eee76dfc62cdd24b` |
| `par03_fix03b_run.txt` | 5109 | `b541ea18a9de80bb4f42c248f25626cac81292cafb2a96cde50fc502bfff8d77` |

No original game binaries, media, or cooked assets are stored in this directory;
only our scripts and derived JSON/text outputs.

## How the differential works

`par03_emu43.py` maps the original exe image pages into Unicorn and executes the
original shipping functions directly. External boundaries are hooked with real
semantics where they affect results: CRT `_finite` through its real IAT slot
`0x1468f2910` (`isfinite` on the double in `xmm0`), `ShippingDemoFlag`
(`xor al,al; ret` static bytes), default difficulty modifiers rodata at
`0x14874f600`, broadcast delegate `0x142302eb0` (records delegate offset and
payload), `GetLevelRow`/DataTable row lookup over the real 20-row table, stat
subsystem `0x144de9ec0` + `AddSaveStat` `0x144dd9de0` (records UTF-16 FName and
`r8d` value), and allocator/array-free helpers needed by `CalcDrinkDeckBonus`.
`Rule` inputs come from `p07_scoring_model.Rule`, and the port outputs come from
`p07_scoring_model.py` itself.

`par03_probe43.py` runs 196 test cases across 16 groups. Each case compares
exe-emulated values/state/event sequence against the port reference model.

## Reproduce

```powershell
cd C:\dgps4-a43\work
python par03_probe43.py > par03_run4.txt 2>&1
# expected first line: SUMMARY {'MATCH': 166, 'MISMATCH': 30} total 196
python make_par03_evidence.py
```

Agent-17 harness re-check (copy of agent-17's `emu_lib.py`/`p02c_probe.py` in
`work\a17_fixed`, patched by `patch_a17_fixed.py` to implement real `_finite`
instead of patching the call site to `mov eax,2; nop`):
`p02c_recheck_a520f1f1.json` (unmodified rerun) and
`p02c_fixed_real_finite.json` (real `_finite`), summarized in
`delta_vs_agent17.json`. `corpus_audit.json` audits the 414-vector corpus.

## fix03 register (adapted probe)

`make_fix03b_probe.py` derives `par03_probe43_fix03b.py` from `par03_probe43.py`:
it switches `CAND` to `work\fix03_a43`, sets the fix03 `PlayerState` fields
`cached_alcohol_flag` / `cached_alcohol` / `alcohol_max_base`, maps the
`cached_alcohol_changed` event to exe broadcast `+0xa0`, compares full state plus
broadcast canon for `ApplyLevelRow`, adds two `add_battle_xp` cached/flag cases,
and replaces the split-only `apply_level_row` aliases with synthetic-caps flag0 /
null-rule flag1 / row1 cases (197 cases). Run:

```powershell
cd C:\dgps4-a43\work
python make_fix03b_probe.py
python par03_probe43_fix03b.py > par03_fix03b_run.txt 2>&1
# expected first line: SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197
```

The 11 MISMATCH rows on `fa616d3c` are: 5 `+inf` XPMultiplier regressions
(`effective_total_xp` hard_posinf_37/0/-5, `get_difficulty_preview` posinf_mult,
`add_battle_xp` posinf_mult_hard_broadcast_sequence), 5 `COIN_ZERO` payload rows
(3 `add_coin_helper` + 2 `set_coin_wrapper`), and 1 `calc_drink_deck_bonus`
`special_raw_256_byte0` row.

## Scope / limitations

- Host-only, function-level emulation of the original x86-64 exe; no live
  Blueprint/result-flow VM execution and no PS4 console/PKG capture.
- `MakeLevelUpParamDiff 0x144e03bf0` is stubbed (level-up param payloads are not
  compared; `level_up_params` matches structurally only).
- `GetDifficulty` demo-build flag is set to its shipped static value.
- Hooked external boundaries are listed above; all scoring numbers, state
  writes, and broadcast delegate offsets/payloads come from unmodified exe code.
