# fix12 / agent-40 Round 4 — IsFamOverkill player-busted (`byte[+0x120]`) gate evidence

Scope: independent original-exe verification of the confirmed OPEN mismatch on
owner head `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (`origin/agent-20/fix12`
at the time of review), of the parallel review candidate fix
`9480e9de66a362864a38d482985e098c8a453f2c` (agent-21), and of the integrated
final owner branch head `e4803e4d5` (final source tree
`168120a5f6b9ec46497091e4d248b481722fbfdc`, fixing the gate via agent-16's
equivalent commit `d899995c16333df7feeb72f615cb2808e8052c93`).

Original exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
ImageBase `0x140000000` (from `C:\dgps4-cache\original\...`; never committed).
Static original-exe evidence only — no live original runtime capture
(`B_RUNTIME_CAPTURE`), PS4 console PENDING (0/12).

## Files

| File | What it is |
| --- | --- |
| `isfamoverkill_exe_probe.json` | Derived output of `tools/parity/fix12_agent40_isfamoverkill_exe_probe.py` (18,595 B, LF; sha256 `325f3f21d4b888ac8b9d1c010fd7a88dda7cd19ad073dd011ef5829bf61ff885`; 32/32 checks). Contains full Capstone disassembly of `IsFamOverkill` `0x144df26b0` (219 B), `CalcVictoryCoinReward` `0x144ded2b0` (308 B), `IsBusted` `0x144cf8d30` (first 0x20 B), 20 instruction anchors, all 4 direct call sites in `.text`, and the port mapping to both `9480e9de` (a21) and final-tree `d899995c1` (a16). Pinned by `tests/parity/test_fix12_agent40_isfamoverkill_probe.py` (9 tests). |
| `isfamoverkill_bustboth_probe.cpp` | Independent host runtime probe source (agent-40): drives the shipped port session `Rig` through `Cheer` for BustBoth (player and Fam both bust) and BustBartender (player safe). Expects original exe semantics: BustBoth overkill=false / no bonus; BustBartender overkill=true / +5*excess bonus. |
| `isfamoverkill_probe_on_candidate_9480e9de.txt` | Probe output linked against the fresh Release build of `9480e9de`: `MATCH_ORIGINAL (fails=0)` — BustBoth player 19/14, fam 21/6, excess 15 (trace) -> `overkill=false excess=0 base=80 coins=80`; BustBartender player 1/14, fam 17/6, excess 11 -> `overkill=true excess=11 base=91 coins=91`. |
| `isfamoverkill_probe_on_baseline_af2ddd78.txt` | Same probe source linked against a fresh Release build of owner tree `af2ddd78`: reproduces the over-award (`MISMATCH_ORIGINAL (fails=1)`): BustBoth `overkill=true excess=15`, `base=155 coins=155` (original base 80 + illegal 5*15 bonus); BustBartender unchanged 91. |
| `isfamoverkill_probe_on_final_168120a5.txt` | Same probe source linked against a fresh Release build of final owner head `e4803e4d5` (source tree `168120a5`): `MATCH_ORIGINAL (fails=0)` with the same 80/91 values. |
| `agent21_overkill_probe_on_candidate_9480e9de.txt` | agent-21's own `overkill_player_busted_probe.cpp` re-compiled by agent-40 against the fresh `9480e9de` build libs: `23/23 PASS, 0 FAIL`. |
| `agent57_overkill_exe_audit_run_by_a40.txt` | `tools/parity/fix12_agent57_overkill_exe_audit.py` run by agent-40 against the original exe: `checks=8 passed=8 failed=0 verdict=PASS`. |

## Recovered original semantics (pinned by the exe probe)

`IsFamOverkill 0x144df26b0`:

- Fam component `[obj+0xb8]+0x340` -> `esi = GetExcessAlcohol(FamStatus)` (`call 0x144daa4d0`).
- Rule `[obj+0x2d0]`: margin = `max(1, [rule+0xec])`, default `0xa` if rule null.
- Player component `[obj+0xb0]+0x340`:
  - `0x144df273c: cmp byte ptr [rdx+0x120], 0`
  - `0x144df2745: mov dl, 1` / `0x144df2749: xor dl, dl`
  - `0x144df275f: cmp esi, eax` ; `jl 0x144df2779` (return false)
  - `0x144df2763: test dl, dl` ; `jne 0x144df2779` (player busted -> return false)
  - `0x144df2767: mov al, 1` ret; `0x144df277e: xor al, al` ret.
- `IsBusted 0x144cf8d30`: `movzx eax, byte ptr [rcx+0x120]` (same player status byte).
- `CalcVictoryCoinReward 0x144ded2b0`: `base = (fam[+0x124] + player[+0x124]) * level_mult(default 2)`;
  `0x144ded350: call 0x144df26b0`; `test al, al; je 0x144ded3a1` skips the bonus;
  on true: `bonus = max(0, rule[+0xf0] default 5) * GetExcessAlcohol(FamStatus)`, `coins = base + bonus`.
- Direct call sites of `0x144df26b0` in `.text` (E8 rel32): exactly 4 —
  `0x144d2398e` (Kismet predicate thunk `0x144d23970`), `0x144d9156e` (bool wrapper
  `0x144d91550`), `0x144ded350` (`CalcVictoryCoinReward`), `0x144df7f66` (composite
  predicate `0x144df7ef0`).

## Consequence for the port

`af2ddd78` hardcoded `status_obj["byte_0x120"] = 0` in `scoring.cpp` and evaluated
overkill in `CheerState` before `player_busted` was computed, so BustBoth/T27 both-bust
awarded `OverkillCoinPerAlcohol(5) * excess` when the original pays base only.
Both review fix `9480e9de` and the owner-integrated final-tree fix
`d899995c1` (source tree `168120a5`) thread `player_busted` through
`VictoryCoinInput`, `evaluate_overkill(..., player_busted)`,
`evaluate_victory_coin_reward`'s `status_obj["byte_0x120"]`,
`apply_fam_overkill` / `apply_battle_overkill`, `bind_overkill` and
`SessionContext.last_player_busted`, and compute the bust flags in `CheerState`
before `evaluate_overkill`. The Round 4 runtime probe on a fresh build of the
final tree reports `MATCH_ORIGINAL (fails=0)` (see
`reports/helpers/fix12-agent-40.md`).

## Reproduce

```powershell
python -X utf8 tools\parity\fix12_agent40_isfamoverkill_exe_probe.py --out reports\evidence\fix12\agent-40\isfamoverkill_exe_probe.json
python -X utf8 -m unittest tests.parity.test_fix12_agent40_isfamoverkill_probe -v
```

The exe probe requires `capstone` and `pefile` (installed on this host: capstone
5.0.7, pefile 2024.8.26). Without the original exe the tool fails closed; the
unittest skips only its live re-run test.
