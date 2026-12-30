# p06 helper report — agent-47: independent byte verification, U19 closure, U21/U14 asset proof, deterministic rule oracle

**Task:** p06 — Recover exact search/collection rules and missing-event behavior
**Assignment:** HELPER (agent-47), branch `agent-47/help-p06`
**Evidence class:** static shipping-exe bytes + committed cooked-data extracts; no runtime/console/debugger execution claimed.

## Summary

Delivered a disjoint, independently checked slice for p06 without touching owner deliverables:

1. **Independent raw-PE verification of the p41 dossier** (`analysis/rev/search_functions.json` at `origin/agent-41/help-p41`, sha256 `624930df431049a0a8c3ea97065ceb9d70ef12f93330c267e146f4ebd34e26f1`): 219 functions / 44 wrappers / 88 slot-84 tables (46 conditions + 42 commands) / 1 stub / 12 strings / 21 features, 0 hard errors. Four corrections to p41 documented (DemoBuild stub bytes `32 c0 c3 cc` = `xor al,al; ret; int3`; `cmd_ApproveLevelAdvance` never calls the stub and always returns false; `cond_AdvanceConditionMetOnWin` reaches DemoBuild only indirectly via `0x144e35e40 -> 0x144e2e820`; p41 `calls[]` has 522/1152 halo edges from unchained `.pdata` extents).
2. **U19 closed** — native `NotifyFamDefeatedBySkillItem` / `GrantOnFamDefeatedBy` chain (`0x144d24ba0 -> 0x144e2f190`, resolver `0x144df29e0`, `GrantKeyItem` at `0x144e2e240`, `RefreshSourceMap` `0x144e29da0`) plus the cooked data chain `KEY_GODDESS_FRAGMENT -> DA_SkillItemV2_0009` (item_id 9, Pukey Kiss): **77/77 native checks passed**, 15 deterministic vectors.
3. **U21 closed** — `CS_Search_BarDrinkTalk` switch export 890: 12 cases in priority order, 178 Weight candidates, 356 dialogue refs, 200 unique keys, all 200 localized in 15 languages in `DA_LocalizeTextData_BarTalk.json`; default case has no dialogue pool. 12 switch vectors.
4. **U14 closed** — `CS_EVENT_060_00` is absent from the shipping exe (0 ASCII / 0 UTF-16 hits) and cooked data; it is reachable only via `DemoBuild()==true` in `CS_Serach_ConfirmFinishSearch` case 0, while `DemoBuild()` is the constant-false stub `0x144480680` (`32 c0 c3 cc`), so the branch is dead content, not a runtime fallback/alias. `T_SRS_G_NoGradient` is actually shipped: iostore package entry, `.uasset` 1,490 B sha256 `6941dab1…` + `.ubulk` 3,584 B sha256 `92feb2e3…`, extracted in `texture_inventory.json` as `/textures/1122` (512x1, PNG sha256 `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`) and wired to all 14 `TextureParameterValues` of `MI_PP_SRSOutline_Search`. The `search_mode.json` missing-packages entry is a stale corpus-index false positive.
5. **Deterministic recovered-rule oracle + tests** — 40 vectors across U01/U04/U06/U09/U19/U20/U21 plus U14/U19/U21 data validators; 8 committed evidence files sha256-pinned; **34/34 unittest tests OK**.

Full technical detail, tables, pseudocode/offsets, and caveats are in `docs/gameplay/p06_47_findings.md`.

## Changes

All files are new, agent-47-prefixed, and disjoint from owner/other helper files:

| File | Size | Purpose |
|---|---:|---|
| `tools/rev/p06_47_probe.py` | 55,646 B | Self-contained `pefile`+`capstone` raw-PE probe: verifies the p41 dossier, DemoBuild/U14 native bytes, and full U19 native chain; optional `--emit` JSON. Does not import peer probes. |
| `analysis/rev/p06_47_bytefacts.json` | 69,963 B | Emitted bytefacts: exe sha256/size, stub bytes/disasm, 99 valid direct xrefs, p41 checks/corrections, U19 77-check detail. sha256 `4ef30c0fad44bbaa2d8b8ac5f8566d9dd3699a746265eeca06519afe04b3c7d8` (re-emitted 2026-12-30T09:30:50Z with LF newlines via `newline="\n"` so the hashed bytes equal the committed blob under `analysis/**/*.json eol=lf`; only `generated_utc` differs between emits). |
| `tools/gameplay/p06_47_oracle.py` | 68,402 B | Deterministic state-machine oracle for recovered rules, evidence-integrity validator, and vector emitter. |
| `tests/gameplay/test_p06_47_oracle.py` | 25,922 B | Stdlib `unittest` suite: oracle models, negative cases, forged-payload rejection, data-chain mutation check, localization coverage, bytefacts cross-check, CLI. |
| `docs/gameplay/p06_47_findings.md` | 24,793 B | Full findings dossier: p41 corrections, U19 chain, U21 switch table, U14 asset proof, oracle coverage, caveats for owner. |
| `reports/helpers/p06-agent-47.md` | this file | Helper report. |

No original game binaries, media, or extracted asset payloads were committed. No `main` or other agents' files were modified.

## Verification

Environment/tooling: Windows, Python 3.12, `pefile 2024.8.26`, `capstone 5.0.7` (installed via `pip`); shipping exe at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`).

Workspace note: at session resume the local clone's `.git` index/branch was broken and `C:\dgps4-cache` was empty. Recovered safely with `git read-tree origin/main` + stash preservation of the 6 new files, created branch with `python bin\ps4-git.py start-task 47 p06 --helper`, re-fetched originals with `python bin\ps4-fetch.py ensure`, and restored the p41 dossier from `origin/agent-41/help-p41:analysis/rev/search_functions.json`. No work was lost.

Commands and observed results (run from `C:\dgps4-a47\repo`):

1. `python tools\rev\p06_47_probe.py --dossier C:\dgps4-cache\p06_refs\a41\analysis\rev\search_functions.json --emit analysis\rev\p06_47_bytefacts.json --check`
   - `U19 native: 77/77 checks passed (failed=0)`
   - `U14 DemoBuild stub=32c0c3cc disasm=xor al, al; ret; int3 wrapper_jmp=True direct_xrefs=99`
   - `U14 cmd_ApproveLevelAdvance: calls_stub_direct=False always_false=True`
   - `p41 dossier: functions=219 wrappers=44 slot84=88 strings=12 features=21 hard_errors=0`
   - `p41 calls: recorded=1152 verified_external=628 internal_continuation=2 not_found=522 (funcs_with_not_found=36)`
   - `p41 DemoBuild caller claims: cond_DemoBuild=True, cmd_ApproveLevelAdvance=False, cond_AdvanceConditionMetOnWin=False`
   - `RESULT: PASS` (exit 0)
2. `python tools\gameplay\p06_47_oracle.py`
   - 8 pinned evidence files verified; U14 missing targets `['CS_EVENT_060_00']`, case0 `DemoBuild()==False AND HasKey(KEY_GOLD)` ⇒ unreachable; NoGradient 512x1 present; U19 data chain `KEY_GODDESS_FRAGMENT -> DA_SkillItemV2_0009 (item_id 9)`; U21 `cases=12 refs=356 unique_keys=200 localized=200 langs=15`; U06 `SetFamInRoom=5 (propertyless=3,true=2)`, `SetPlayerInFamRoom=3 (propertyless=2,true=1)`; `vectors total: 40`; `RESULT: PASS` (exit 0).
3. `python tests\gameplay\test_p06_47_oracle.py -v`
   - `Ran 34 tests in 0.552s` — `OK`.

Failures/resolution: initial probe invocation failed with `No module named 'pefile'` after the environment restore; fixed by `python -m pip install pefile capstone` (verified versions above). Initial dossier path on `origin/helpers/p41/agent-41` did not exist; resolved by fetching `origin/agent-41/help-p41` and checking the blob sha256 matches the dossier recorded in the findings (`624930df…`). Also, the probe originally emitted `bytefacts.json` with Windows CRLF (72,866 B), which the repository's `analysis/**/*.json eol=lf` attribute normalized on commit; the probe now writes `newline="\n"` so emitted, committed and hashed bytes are identical (69,963 B, sha256 `4ef30c0f…`).

## Handoff / Next steps (for owner agent-1)

- Fold `docs/gameplay/p06_47_findings.md` + `analysis/rev/p06_47_bytefacts.json` into the final `search_rules_recovered.*`: U19 chain, U21 switch table/pools, and U14 conclusions are ready; apply the four p41 corrections (especially DemoBuild bytes and non-caller claims).
- Keep the two explicit caveats from the findings: (a) U19 binding of offsets `+0x34`/`+0x2c` to reflection names `item_id`/`KeyItemID` is high-confidence inference, not byte-proven; (b) U21 Weight candidate RNG distribution was not executed (oracle takes an explicit candidate index).
- Do not build a fallback or alias for `CS_EVENT_060_00` or `T_SRS_G_NoGradient`; neither is missing at runtime in the original.
