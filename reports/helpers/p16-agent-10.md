# p16 — agent-10 helper report: B_LP_START (`StartNewGameWithDifficulty` initial LP, H5/U05)

## Summary

Resolved the p07 blocker `B_LP_START` statically against the original Windows UE 5.8
shipping executable: a fresh `StartNewGameWithDifficulty` produces **level 1, LP = 0,
MaxLP = 0**. `ApplyLevelRow 0x144e05e50` copies `DT_PlayerLevelStatus` row 1 `LP`
(`row+0x1c = 0`) raw into both subsystem `MaxLP (+0x248)` and `LP (+0x244)` with **no
additive base constant anywhere in the path**. The fresh subsystem constructor
(`0x144d11460`, reached through registration-supplied thunk `0x144d0f5c0`) initializes
`+0x244=+0x248=0`, `+0x24c=1` (level), `+0x250=0` (XP), `+0x254=0` (difficulty),
`+0x1b4=0`, `+0x3f0=0`, `+0x418..+0x41b=0`, so `0x144e106f0` takes its reset path
`0x144e10ca9`, computes level 1 from XP 0, and applies DT row 1.

Delivered **new files only** (per owner instruction), leaving `scoring_recovered.json`,
`scoring_recovered.md` and `p07_scoring_model.py` untouched to avoid conflicts with
agents 25/44/45:

- `analysis/gameplay/p16_agent10_lp_start_evidence.json` — 58 verified instruction
  anchors, 17 function fingerprints, constructor defaults, pseudocode, DT rows, derived
  vectors and exact proposed p07 edits (`proposed_p07_updates`).
- `tools/rev/p16_agent10_lp_start_probe.py` — pure-stdlib PE probe + derived model; exits
  0/1/2; `--write-evidence` / `--verify-evidence`.
- `tests/gameplay/test_p16_agent10_lp_start_probe.py` — 11 stdlib unittest cases (native
  exe test auto-skips if the exe is absent).

Remaining caveat: live runtime capture is still pending (`B_RUNTIME_CAPTURE`) to confirm
no external gameplay code calls `SetLP 0x144e12ae0` immediately after new-game creation.
`B_SHOW_GROWTH_LEFT` (optional second item in the helper brief) was **not** covered; it
remains open. No unchecked checklist items.

## Findings

All VAs are RVA-relative to ImageBase `0x140000000`; original exe SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size `151,393,064`.

### 1. Root call chain

- `StartNewGameWithDifficulty` UFunction exec thunk `0x144d2a650` (table entry
  `0x147919b40`) reads the single byte parameter (`movzx edx,[rsp+0x38]`, `0x144d2a6ae`),
  calls impl `0x144e13350` at `0x144d2a6c3`, and stores `AL` to `RESULT_DECL` at
  `0x144d2a6d2`.
- Impl `0x144e13350` (full control flow decompiled):
  - reject (return 0) if `byte[+0x418] != 0` (`0x144e1335a`) or `byte[+0x419] != 0`
    (`0x144e1336d`);
  - if `byte[+0x3f0] == 1` (`0x144e1337a`) call `0x144e0e300(this)` and reject if false;
  - save `old_diff = byte[+0x254]` (`0x144e13398`), set `dword[+0x1b0]=0`,
    `byte[+0x1d4]=0`; call `ShippingDemoFlag 0x144480680` (returns 0 in shipping exe) and
    store `byte[+0x254] = difficulty` (`0x144e133b8`);
  - call reset/transition core `0x144e106f0` (`0x144e133c1`); on false restore old
    difficulty (`0x144e133cf`) and return 0;
  - on true: `GetOwner 0x142f057b0` (`0x144e133e9`) → `Notify 0x144e124c0`
    (`0x144e133f1`), return 1. **No LP write in this function or in the notify helpers.**

### 2. Constructor chain and fresh defaults (closes the fresh-state unknown)

- Class registration `0x144cfba40` (`BCS_PlayerProgressSubsystem`, name `0x147919bd0`,
  module `/Script/Bacchus` `0x1478458c0`, class slot `0x148afe418`, size `0x510`,
  align `8`, flags `0x10000000`) stores constructor thunk `0x144d0f5c0` at
  `[r11-0x30]` (`lea rax,[rip+...]` at `0x144cfbaaf`).
- Thunk `0x144d0f5c0`: reads `obj = [rcx]` from `FObjectInitializer`, then
  `jmp 0x144d11460` (`0x144d0f5ce`).
- Constructor `0x144d11460` calls `0x142ef0f70` (UObject base ctor), writes vtable
  `0x14790b3c0`, and sets these fields with `rdi = 0`:

| Field | Offset | Fresh value | Evidence |
| --- | --- | --- | --- |
| pending flag | `+0x1b4` | `0` | `0x144d1160c mov qword [rbx+0x1b0], rdi` (covers `+0x1b0..+0x1b7`) |
| LP / MaxLP | `+0x244` / `+0x248` | `0` / `0` | `0x144d11683 mov qword [rbx+0x244], rdi` |
| Level / XP | `+0x24c` / `+0x250` | `1` / `0` | `0x144d1168a mov qword [rbx+0x24c], 1` |
| Difficulty | `+0x254` | `0` | `0x144d11695 mov byte [rbx+0x254], dil` |
| Rule ptr / DataTable ptr | `+0x2d0` / `+0x2d8` | `0` / `0` | `0x144d1172b`, `0x144d11732` |
| Save obj | `+0x3d8` | `0` | `0x144d1180d` |
| Alt mode flag | `+0x3f0` | `0` | `0x144d11822` |
| Blocking flags | `+0x418..+0x41b` | `0` | `0x144d11841 mov dword [rbx+0x418], edi` |
| Alt flag 41c | `+0x41c` | `0` | `0x144d11847` |

Other constructor values (same function): `+0x19c=1`, `+0x238=100`, `+0x23c=10`,
`+0x264=3`, `+0x268=7` (match DT row 1 SoulCapacity/SoulVariety).

### 3. Reset path of `0x144e106f0` (fresh state)

Fresh state has `+0x1b0 == 0`, `+0x1b6 == 0`, `+0x1b4 == 0`, `+0x3f0 == 0`, `+0x418/+0x419 == 0`,
`+0x3d8 == 0`; so the core follows the normal reset path `0x144e10ca9` (the old-save
copies at `0x144e10d1e..` are null-guarded, `test rcx,rcx; je 0x144e10dc1`).
Decompiled reset sequence at `0x144e1113a`:

```text
0x144e11142  byte[+0x254] = saved_diff (the new difficulty)
0x144e11151  dword[+0x250] = max(0, old_xp = 0) = 0
0x144e11157  r15d = GetMaxPlayerLevel 0x144e0b670(this)
             = max(1, DT row count) = 20 (or 20 if +0x2d8 == 0); optional cap rule+0x180 if >= 1
0x144e1115f  if qword[+0x2d8] != 0:
0x144e111b5      threshold = GetEffectiveTotalXP thunk 0x144e0ad70 -> impl 0x144e07f00(this, eff_diff)
0x144e111c5      candidate = CalcLevelForXP 0x144e07fb0(this, threshold, eff_diff)
             else:
0x144e111cc      candidate = saved level (+0x24c) = 1
0x144e111d0  level = max(1, min(r15d, candidate))
0x144e111e9  dword[+0x24c] = level
0x144e111ef  row = GetLevelRow 0x144e0b130(this, level)
0x144e111ff  if row != null: ApplyLevelRow 0x144e05e50(this, row)
```

Details verified by anchors in the evidence JSON:

- `GetEffectiveTotalXP_impl 0x144e07f00`: `xp = max(0, +0x250) = 0`;
  `mult = float[rule+0x44]` (default `0x144de61c0` gives `1.0f` at `0x146926338`);
  `roundpd xmm3, xmm2, 1` (`0x144e07f91`), `minsd` with `2147483647.0` (`0x144e07f97`,
  constant `0x14695a190`), `maxsd 0.0` (`0x144e07f9f`), `cvttsd2si` (`0x144e07fa3`).
  With XP 0 the threshold is **0** for any finite non-negative multiplier.
- `CalcLevelForXP 0x144e07fb0`: if `+0x2d8 == 0` returns 1 (`0x144e07fce`);
  `difficulty == 1` (Hard) uses `row+0x0c XPToThisLevelHard` (`0x144e080b9`), any other
  value uses `row+0x08 XPToThisLevel` (`0x144e080c0`). Cumulative sum: DT row 1 = 0,
  not `> 0`; row 2 = 30 (Normal) / 33 (Hard), `threshold 0 < 30/33` at level 2, so it
  returns `max(1, 2-1) = 1` (`0x144e080dc..0x144e080e2`). **Normal and Hard both → 1.**
- `GetLevelRow 0x144e0b130(this, 1)` returns DT row 1 when `+0x2d8 != 0`, else null.
- `ApplyLevelRow 0x144e05e50` (`0x144e05efc..0x144e05f0d`):
  `eax = dword[row+0x1c]`; `dword[+0x248] = eax` (MaxLP); reload `eax = row+0x1c`;
  `dword[+0x244] = eax` (LP). Row 1 `LP = 0` → **LP = MaxLP = 0**.
- If DataTable is not loaded yet (`+0x2d8 == 0`): reset uses saved level `+0x24c = 1`,
  `GetLevelRow` returns null, `ApplyLevelRow` is skipped, leaving constructor
  `LP = MaxLP = 0`. Both cases are vectorized.

### 4. LP writers in the subsystem range (no hidden base)

Displacement scan of `0x144c00000..0x144fa0000` for writes to `+0x244` finds only:

- `0x144e05f0d` — `ApplyLevelRow`, raw `row+0x1c` (copied to `+0x248` and `+0x244`);
- `0x144e11c35` — load path `0x144e11a60`; after `ApplyLevelRow`, if
  `save+0x1c8 > 0` or `(legacy_flag && save+0x28 >= 0x13)`, sets
  `LP = clamp(save+0x1c8, 0, MaxLP)`; otherwise LP stays at row.LP (= MaxLP);
- `0x144e12b05` — `SetLP 0x144e12ae0(subsystem, newLP)` clamps to `[0, +0x248]`
  (exec thunk `0x144d28b40`); not called by `StartNewGameWithDifficulty`;
- `0x144e056a7` — `AddBattleXP 0x144e05570` carry: `LP = clamp(0..newMaxLP, oldLP + max(0, newMaxLP-oldMaxLP))`;
- `0x144d11460` constructor qword zero store (`+0x244/+0x248 = 0`).

`StartNewGameWithDifficulty` itself only reaches `Notify 0x144e124c0` after success.
**Conclusion: no additive base LP constant exists in the fresh-game path; the DT row LP
column is the absolute LP/MaxLP capacity (row 1–2 = 0, 3–5 = 1, 6–9 = 2, 10–20 = 3).**

### 5. Vectors (derived from the verified model in the probe/evidence)

- Fresh `StartNewGameWithDifficulty` with DataTable present, difficulty `0, 1, 2, 255`:
  **level 1, LP 0, MaxLP 0, XP 0** (`fresh_new_game_difficulty_*`).
- Fresh with DataTable null (`+0x2d8 == 0`), difficulty `0, 1`:
  **level 1, LP 0, MaxLP 0** (`fresh_new_game_no_table_*`).
- Reset path from an old level 5 / XP 0 state: **level 1, LP 0, MaxLP 0**.
- `ApplyLevelRow` LP/MaxLP table baseline: `lp_by_level` 1..20 = `[0,0,1,1,1,2,2,2,2,3,3,3,3,3,3,3,3,3,3,3]`;
  `lp_bands` = `{0:[1,2], 1:[3,4,5], 2:[6,7,8,9], 3:[10..20]}`.
- `CalcLevelForXP` sanity boundaries (unchanged from p07 dossier):
  Normal `0→1, 29→1, 30→2, 62→2, 63→3, 100→4`; Hard `32→1, 33→2, 70→2, 71→3`.
- `GetEffectiveTotalXP` with XP 0: `0` (Normal and Hard multiplier 1.5).

### 6. Adjacent observation (outside B_LP_START; flagged, not edited into p07)

`GetEffectiveTotalXP_impl 0x144e07f00` uses `roundpd xmm3, xmm2, 1` (`66 0f 3a 09 da 01`),
i.e. **round-to-nearest-even**, not `floor` as stated in current scoring dossier/model
text. Examples with multiplier `1.5f`: `29 × 1.5 = 43.5 → 44`; `31 × 1.5 = 46.5 → 46`
(floor would give 43 / 46). Fresh XP = 0 is unaffected (0 → 0). Suggested follow-up for
the H6/scoring owner: verify hard-XP boundary vectors and the `roundpd` note; no change
made here.

## Changes

New files only:

- `analysis/gameplay/p16_agent10_lp_start_evidence.json` (32 KB, SHA-256
  `1ca211a9b1a8c638eec2f82b3d5cd09d4f24341b0ef12f3369c19ed985cdc491`)
- `tools/rev/p16_agent10_lp_start_probe.py` (SHA-256
  `d9161dfb91f0eb5d8f663bb544648c58f33012d8b344d7b5006bc9a1235311f1`)
- `tests/gameplay/test_p16_agent10_lp_start_probe.py` (SHA-256
  `f8987555743f5cf74125ed39eca78b23b6577ec990df125130acc99a4887d4fc`)
- `reports/helpers/p16-agent-10.md` (this report)

No edits to `analysis/gameplay/scoring_recovered.json`, `docs/gameplay/scoring_recovered.md`,
`tools/gameplay/p07_scoring_model.py`, `p07_validate.py` or CMake files. Branch was reset
to owner head `e9bfca6` (`origin/agent-60/p16`) before writing; clean new files on top.

## Verification

Commands (from `C:\dgps4-a10` / `repo`), all observed:

```text
python repo\tools\rev\p16_agent10_lp_start_probe.py --exe <original exe> --verify-evidence repo\analysis\gameplay\p16_agent10_lp_start_evidence.json
exe: size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
dt : sha256=f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf rows=20
checks: fingerprints=17 instruction_anchors=58
  vector fresh_new_game_difficulty_0: level=1 lp=0 max_lp=0
  vector fresh_new_game_difficulty_1: level=1 lp=0 max_lp=0
  vector fresh_new_game_difficulty_2: level=1 lp=0 max_lp=0
  vector fresh_new_game_difficulty_255: level=1 lp=0 max_lp=0
  LP bands: {'0': [1, 2], '1': [3, 4, 5], '2': [6, 7, 8, 9], '3': [10, ..., 20]}
failures: 0
evidence verified: repo\analysis\gameplay\p16_agent10_lp_start_evidence.json
```

```text
cd repo
python -m unittest tests/gameplay/test_p16_agent10_lp_start_probe.py -v
Ran 11 tests in 0.181s
OK
python tools/gameplay/p07_validate.py
[data]     hashes 5/5 PASS
[vectors]  414/414 PASS units=30
[dossier]  items 30/30 resolved=15 partial=15 blocked=0 referenced_vectors=414 PASS
[constants] 106/106 PASS
OVERALL PASS
```

Environment: Python 3.12.10 (Windows). The probe is pure stdlib; analysis used capstone
5.0.7 / pefile 2024.8.26 / unicorn 2.1.4 (all pre-installed earlier this session; not
required by the delivered probe or tests). Initial anchor guesses had 8 byte-string
typos, caught and corrected against exe bytes before evidence generation; one unittest
assertion case mismatch was fixed. No unresolved test failures.

## Handoff / Next steps

For the p16/p07 owner (exact text is also in
`analysis/gameplay/p16_agent10_lp_start_evidence.json` → `proposed_p07_updates`):

1. `docs/gameplay/scoring_recovered.md`
   - Replace the H5 section (`### H5 — LP column interpretation (partial; blocker B_LP_START)` …)
     with the recovered text under `proposed_p07_updates["docs/gameplay/scoring_recovered.md"]["h5_block_new"]`:
     title `(static recovery complete; runtime capture pending B_RUNTIME_CAPTURE)`, add the
     `StartNewGameWithDifficulty 0x144d2a650 → 0x144e13350 → 0x144e106f0` reset-path paragraph,
     ending fresh level 1 / LP 0 / MaxLP 0, and keep live `B_RUNTIME_CAPTURE` caveat.
   - Update U05 table row from `partial` to `resolved (static)` using `u05_table_row_new`.
   - Replace blocker table row `| B_LP_START | H5/U05 | Decompile ... |` with
     `blocker_table_row_new` (resolved; live check folded into `B_RUNTIME_CAPTURE`).
2. `tools/gameplay/p07_scoring_model.py`
   - Remove `B_LP_START` from `BLOCKERS` (or replace with the resolved note in
     `proposed_p07_updates["tools/gameplay/p07_scoring_model.py"]["BLOCKERS.B_LP_START"]["replacement"]`);
     keep `B_RUNTIME_CAPTURE`.
   - Add the 7 function fingerprints listed under `FUNCTION_FINGERPRINTS` in the evidence
     JSON (`StartNewGameWithDifficulty_exec/impl`, ctor thunk/ctor, `ResetOrTransitionCore`,
     `DeleteOldSave_0x144e11540`, `NotifyHelper_0x144e124c0`), all verified against the exe.
3. `analysis/gameplay/scoring_recovered.json`
   - Remove `blocker_catalog.B_LP_START` and its entry in `global_blockers`.
   - Update `items.H5`: status resolved (static; keep `B_RUNTIME_CAPTURE` if retained),
     replace `recovered` text with the paragraph in `proposed_p07_updates`, add evidence
     refs `p16_agent10_lp_start_evidence.json`, `0x144d2a650/0x144e13350`,
     `0x144e106f0`, `0x144d11460`; update `items.U05` similarly. Grep for other
     `B_LP_START` mentions (e.g. helper-evidence blocks around the H3/H5 entries) and
     apply the same wording.
4. Runtime follow-up (not blocking the static recovery): capture a fresh save on a live
   run and confirm `+0x244 = +0x248 = 0` immediately after new-game creation and that no
   external caller invokes `SetLP 0x144e12ae0`; record under `B_RUNTIME_CAPTURE`.
5. Optional H6 follow-up: check the `roundpd imm=1` (round-to-nearest-even) finding for
   `GetEffectiveTotalXP 0x144e07f00` against current dossier/model “floor” wording.
6. `B_SHOW_GROWTH_LEFT` (`ShowGrowthScreenLeftOnly` exec 74/105 body) was not decompiled
   in this bounded slice; keep it open.
