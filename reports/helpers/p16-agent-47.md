# p16 helper agent-47 — p07 LP descriptor fallback VA + Overkill_Tick native SSE/double/NaN semantics

## Summary

Helper slice on `agent-47/help-p16` (based on `origin/agent-60/p16` @ `12b9764`,
merged with `origin/agent-5/help-p16` @ `5824b97`). Scope claimed on `#p16`:
fix the two p07/scoring defects reported by agent-4 independently against the
original shipping executable, without touching `src/scoring_ui/*` (agent-48),
search/fam/main-game-session files, or other agents' reports.

Both defects are confirmed against
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size `151393064`, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`) and fixed in the reference model, C++ runtime, generated data,
vectors/dossier/docs, conformance pins, and tests. Every previous 408-vector
check still passes; 6 new finite H9/U10 edge vectors bring the corpus to 414.
Agent-4's independent oracle now cross-checks all 107 overlapping vectors with
**0 differences, 0 known deviations, 0 unexpected differences**.

## Findings

### Defect A — LP level-parameter descriptor fallback VA

The 4-record descriptor table at `0x14793c9e0` is 4 × `0x18` bytes = `0x60`:
`FallbackName` TCHAR* `+0x00`, `DisplayKey` TCHAR* `+0x08`, `RowOffset` uint32
`+0x10`, pad `+0x14`. Raw bytes read from the exe:

```text
40ca934701000000 50ca934701000000 10000000 00000000
78ca934701000000 90ca934701000000 14000000 00000000
b8ca934701000000 c8ca934701000000 18000000 00000000
f0ca934701000000 08cb934701000000 1c000000 00000000
```

* Entry 4 (`LP`) fallback pointer raw qword @ `0x14793ca28` = **`0x14793caf0`**
  (`5495835376`), UTF-16 string `残機（ロウソクの数）`; key pointer @
  `0x14793cb08` = `SYS_05BTN_MNU_021`.
* The old p07 value `0x14793cae0` (`5495835360`) is not a pointer target: it
  decodes to `U_023`, an interior address of the HandLimit key string
  `SYS_05BTN_MNU_023` at `0x14793cac8`.
* The old model had a template literal `0x14793CAC8 + 0x20` plus an explicit
  override `LEVEL_PARAM_DESCRIPTORS[3]["fallback_va"] = 0x14793CAE0`; the
  generated `scoring_recovered_data.inc` and 7 H4 vectors inherited the typo.
  The compiled `EXE_DATA_CHECKS` table hex was already correct.
* Adjacent documentation-only correction made while verifying the table:
  `docs/gameplay/scoring_recovered.md` and the dossier's H4/U04 prose called
  this 4-entry table "stride `0x28`"; the exe bytes above are 4 × `0x18` =
  `0x60` (the output element layout `ParameterName +0x00`, `DisplayName +0x10`,
  `OldValue +0x20`, `NewValue +0x24` is a separate 0x28-byte runtime element).

### Defect B — `Overkill_Tick` `0x144e76130` native SSE/double/NaN semantics

Independently disassembled and emulated (`tools/rev/p16_agent47_scoring_exe_probe.py`):

* `Overkill_Tick` `0x144e76130` entry bytes
  `40534883ec500f29742440488bd90f29`; calls `0x143dd2680` in the prologue
  (early-returns when `byte[this+0x2e0]==0`), then slide byte `[this+0x4a0]`
  has priority over fade byte `[this+0x4a1]`.
* Slide branch `0x144e76229`: `addss` elapsed (`elapsed=f32(dt+elapsed)`);
  `comiss duration,0; jbe` selects `alpha=1.0` for `duration<=0` **or NaN**;
  else `divss elapsed/duration; minss 1.0; maxss 0.0` where x86
  `MINSS`/`MAXSS` return the **second (source) operand** on NaN/unordered, so
  NaN elapsed/dt clamps to `1.0`. `opacity=alpha`; translation x is
  `f32(offset - f32(offset*alpha))` (`mulss` then `subss`, not
  `offset * (1-alpha)`); `y=0`; `alpha>=1.0` clears only the slide byte
  (`state_word &= ~0x00FF`).
* Fade branch `0x144e76165`: `addss` elapsed; `divss elapsed/fadeDuration;
  minss 1.0; maxss 0.0` with **no** `fadeDuration<=0` guard (NaN/0 duration
  clamps to alpha `1.0`); `opacity=f32(saved_opacity - f32(saved_opacity*alpha))`
  (`mulss`/`subss`); translation is interpolated in **double precision**
  (`cvtps2pd` offset, `cvtss2sd` alpha, `subsd`/`mulsd`/`addsd`):
  `x = ((double)offset - saved_x)*double(alpha) + saved_x`,
  `y = saved_y - saved_y*double(alpha)`. `alpha>=1.0` clears the fade byte
  (`state_word &= ~0xFF00`) and tail-jumps remove (`vtable+0x2c0`).
* `Overkill_Hide` `0x144e76320`: `comiss 0.0,fadeDuration; jb` keeps fade state
  for NaN fade duration (`state_word=0x100`, `removed=false`); ordered
  `fadeDuration<=0` clears the byte and removes.
* `Overkill_SetText` `0x144e76380`: void native helper called only when
  `BonusText +0x480` is non-null; model returns presence and now stores the
  text so model/C++/vectors agree.
* Observable old-model errors fixed: slide x was 1 ULP off at `tick(0.1)`
  (`-40.000003814697266` vs native `-40.00000762939453`); fade used float32
  translation and a duration guard; NaN dt/duration behavior and state-byte
  clearing were wrong; `set_text` did not store text.
* Evidence anchors: `1.0f` constant at `0x146926338` (`0000803f`),
  `Overkill_ShowStart` `0x144e762c0`, `Overkill_Hide` `0x144e76320`,
  `Overkill_SetText` `0x144e76380`, `SetRenderOpacity` `0x143d9e310`,
  `SetRenderTranslation` `0x143d9e510`.

Blockers unchanged: `B_OVERKILL_RUNTIME` (live overkill-win visibility/timeline
capture) remains open in the dossier; PS4 console execution is not applicable to
this host-side scoring slice and was not claimed.

## Changes

* `tools/gameplay/p07_scoring_model.py`
  * LP fallback VA fixed to `0x14793CAF0`; removed override and corrected note.
  * Added `_minss`/`_maxss`/`_divss` SSE helpers (NaN source-operand rules,
    binary32 division without Python `ZeroDivisionError`).
  * Rewrote `OverkillWidgetState.tick` to native order/masks, float32 slide
    x/opacity/elapsed, double fade x/y, no fade-duration guard.
  * `set_text` stores text when `bonus_text` is present (returns `False`
    without mutating when absent).
* `src/gameplay/scoring_recovered.cpp`
  * Added anonymous-namespace `minss`/`maxss`/`divss`; removed `clamp01`.
  * Rewrote `OverkillWidgetState::tick` with float locals for slide/opacity and
    double precision fade translation; exact byte masks.
  * `set_text` stores `text` when `bonus_text_present`; `as_json` unchanged.
* `src/gameplay/scoring_recovered_data.inc`
  * Regenerated (`gen_scoring_recovered_data.py`): LP fallback now `5495835376`,
    SHA-256 `a8e28d374b9d4546219a5df8bf8630461418ef71f27f1743fdaff7f7ef4d6ecd`.
* `tools/gameplay/p07_vectors.py` + `analysis/gameplay/scoring_vectors.json`
  * Added 6 finite H9/U10 vectors (ids below); regenerated 414-vector corpus.
  * `H9_U10_115_overkill_negative_dt_clamps_alpha` (`show_start`, tick -0.05,
    tick 0.2) — negative elapsed clamps alpha to 0 then completes with `x=+0.0`.
  * `H9_U10_116_overkill_nan_fade_duration_clamps_complete` (`fade_duration`
    `"nan"`, show, tick 0.2, hide, tick 0.1) — hide keeps `0x100`, tick
    completes `state_word=0`, `removed=true`, opacity 0, x `-120`.
  * `H9_U10_117_overkill_nan_slide_duration_immediate` (`slide_duration`
    `"nan"`, show, tick 0.1) — completes immediately opacity 1, x 0.
  * `H9_U10_118_overkill_non_dyadic_slide_x_sse` (show, tick 0.1) —
    opacity `0.6666666269302368`, x `-40.00000762939453`.
  * `H9_U10_119_overkill_non_dyadic_fade_double_x_zero` (show, tick 0.2,
    hide, tick 0.07) — opacity `0.6499999761581421`, x `-41.99999928474426`.
  * `H9_U10_120_overkill_non_dyadic_fade_double_x_slide` (show, tick 0.05,
    hide, tick 0.07) — opacity `0.21666665375232697`, x `-93.99999976158142`.
* `tools/gameplay/p07_validate.py`
  * Added `math` import and 20 known-constant assertions (86→106): descriptor
    fallback/key VA lists, LP fallback/row1 VA, slide non-dyadic x/opacity +
    complete `+0.0`, hide NaN fade, NaN fade/slide durations, NaN dt on slide
    and fade, double fade x from 0 and `-80`, set_text present/absent.
* `analysis/gameplay/scoring_recovered.json`
  * H9/U10 item vectors include `115..120` (both now 32); summary
    `vectors=414`, `vectors_referenced=414`.
  * H4/U04 recovered text records exact LP fallback qword `0x14793ca28 ->
    0x14793caf0`, `0x14793cae0 -> "U_023"`, and 4×`0x18`-byte record layout.
  * H9/U10 recovered text expanded with exact native Tick/Hide/SetText order,
    SSE NaN rules, and double-precision fade translation.
* `analysis/gameplay/p16_agent5_extra_vectors.json`
  * Corrected expected A5_X68 LP `parameter_name_va` `5495835360 -> 5495835376`
    (its old expected came from the p07 typo; text/name unchanged).
  * `meta.base_corpus` updated to 414 p07 vectors.
* `tools/gameplay/p16_agent5_scoring_conformance.py`
  * Pins updated: `EXPECTED_TOTAL=414`, `H9=32`, `U10=32`,
    `EXPECTED_CANONICAL_BYTES=164370`,
    `EXPECTED_CANONICAL_SHA256=f167e6e9aa3bc73723f49452019ea40495f72eb3237a05e39fe2e01561bcf7f9`;
    compare label `p07_408 -> p07_414`.
* `docs/gameplay/scoring_recovered.md`
  * H4 descriptor table now lists exact fallback/key VAs and 0x18-byte records;
    H9 documents exact Tick/Hide/SetText SSE/double/NaN behavior; validation
    counts 414/106 + probe command; summary table U04/U10 updated (U10 32).
* `src/gameplay/scoring_recovered.h`, `scoring_vector_runner.cpp/.h`,
  `tests/gameplay/CMakeLists.txt`: 408→414 comment updates.
* `tests/gameplay/test_scoring_recovered_vectors.cpp`
  * 414-vector loader plus 10 direct behavioral checks for NaN dt/durations,
    SSE slide x, double fade x, hide NaN state, and set_text.
* `tools/rev/p16_agent47_scoring_exe_probe.py` (new, pure-stdlib static +
  optional capstone/Unicorn): verifies exe identity, descriptor table/strings,
  9 function fingerprints, 46 tick byte anchors, 37 capstone disasm anchors,
  and 11 Unicorn real-body scenarios / 33 ops comparing native bytes/events
  against the Python model.
* `analysis/gameplay/p16_agent47_scoring_exe_probe.json` (new, strict JSON):
  full deterministic probe output/evidence.

## Verification

Tooling: Python `3.12.10`, CMake `3.31.6`, Ninja `1.13.2`, MinGW g++ `14.2.0`,
capstone `5.0.7`, unicorn `2.1.4`.

```text
python -X utf8 tools/rev/p16_agent47_scoring_exe_probe.py --emulate --json analysis/gameplay/p16_agent47_scoring_exe_probe.json
[static] descriptor table + 9 fingerprints + 46 tick byte anchors: PASS
[capstone] 84 insns, anchors 37/37, ret@0x144e762ba=True
[unicorn] 11 scenarios / 33 ops, failed_ops=0: PASS
PROBE PASS
# evidence file 40161 bytes, strict JSON ok, sha256 5c19828cfb5bcb1825732894165311a68a4c02288f4affd919c1a206642bcf78

python -X utf8 tools/gameplay/gen_scoring_recovered_data.py
wrote src\gameplay\scoring_recovered_data.inc bytes=43273 sha256=a8e28d374b9d4546219a5df8bf8630461418ef71f27f1743fdaff7f7ef4d6ecd
python -X utf8 tools/gameplay/gen_scoring_recovered_data.py --check
ok src\gameplay\scoring_recovered_data.inc sha256=a8e28d374b9d4546219a5df8bf8630461418ef71f27f1743fdaff7f7ef4d6ecd

python -X utf8 tools/gameplay/p07_validate.py --emit-vectors
WROTE analysis\gameplay\scoring_vectors.json vectors=414 bytes=244119

python -X utf8 tools/gameplay/p07_validate.py --exe
[data]     hashes 5/5 PASS
[vectors]  414/414 PASS units=30
[dossier]  items 30/30 resolved=15 partial=15 blocked=0 referenced_vectors=414 PASS
[constants] 106/106 PASS
[exe]      sha256/size + image_base + fingerprints 81/81 + data_checks 14/14 PASS
           sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
OVERALL PASS

cmake -S tests/gameplay -B build_p16_47 -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build build_p16_47 --target dg_scoring_recovered_tests dg_scoring_tests dg_p16_agent5_scoring_conformance -j 4
# built 14 steps, no warnings/errors
ctest --test-dir build_p16_47 -R "gameplay.scoring|gameplay.p16" --output-on-failure
# 3/3 passed (gameplay.scoring, gameplay.scoring_recovered, gameplay.p16_agent5_scoring_conformance)
.\build_p16_47\dg_scoring_recovered_tests.exe
scoring recovered conformance vectors: 414/414 matched (0 failed)
scoring recovered Overkill NaN/SSE behavior checks: 10/10 passed
.\build_p16_47\dg_scoring_tests.exe
Summary: 17/17 tests passed, 0 failed checks

python -X utf8 tools/gameplay/p16_agent5_scoring_conformance.py --audit-corpus --self-reference
[audit] analysis\gameplay\scoring_vectors.json bytes=257316 canonical_bytes=164370
[audit] canonical_sha256=f167e6e9aa3bc73723f49452019ea40495f72eb3237a05e39fe2e01561bcf7f9
[audit] vectors=414 unique_ids=414 runners=60 units=30
[audit] model_sha256=eed14217a84ba0fe3af3f4d820c77a4f86a7a82421f262a4833c06aed5b53ab8
[audit] PASS schema/counts/coverage/canonical-hash/model-sha
[reference] checked=414 passed=414 failed=0
[result] PASS

python -X utf8 tools/gameplay/p16_agent5_scoring_conformance.py --harness build_p16_47/dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json
[harness] exit=0 records=486 parse_errors=0
[compare:p07_414] total=414 passed=414 failed=0 missing=0 extra=0 float_near_miss=0
[compare:p07_414] PASS 414/414 exact expected conformance
[compare:extra] total=72 passed=72 failed=0 missing=0 extra=0 float_near_miss=0
[compare:extra] PASS 72/72 exact expected conformance
[result] PASS
```

Agent-4 independent oracle cross-check (loaded
`origin/agent-4/help-p16:tools/gameplay/p16_agent4_result_ui_oracle.py` into a
temp module, pointed `P07_VECTORS_PATH` at this branch's updated
`analysis/gameplay/scoring_vectors.json`, invoked `crosscheck_p07(repo)`):

```text
checked 107 errors 0 diffs 0 known 0 unexpected 0
```

All 6 new vectors were included in the 107 and matched agent-4's oracle
bit-for-bit; the previous 9 frozen deviations (8 LP VA copies + 1 slide-x ULP)
are gone. Artifact hashes on this branch: `scoring_recovered.json` 79583 bytes
`a06b32c9ac99bd54738936fc1d3b3055efbad08af5fca97ea205782bb99892f5`;
`p16_agent5_extra_vectors.json` 41794 bytes
`d730d2b71f398046c1557bc50c839e83f9a2cbc21b958c590dd059796d72fbd3`;
`p07_scoring_model.py` 110702 bytes
`eed14217a84ba0fe3af3f4d820c77a4f86a7a82421f262a4833c06aed5b53ab8`;
probe script 28486 bytes
`8988e05ed23352714a86551551a5da25456e5f8611ab19bc17b58d221a8aed58`.
All JSON files touched were parse-checked with strict constant rejection
(`allow_nan=False` / `parse_constant` raising); `git diff --check` clean.

Known cross-branch caveat (not edited, per rules): agent-4's unittest
`tests/gameplay/test_p16_agent4_result_ui_audit.py` on
`origin/agent-4/help-p16` freezes the old state (`checked == 101`,
`len(diffs) == 9`, `len(known) == 9`, 1 float + 8 number deviations) and its
committed oracle vectors also embed the old p07 corpus hash. With these fixes
and +6 vectors it will report `checked == 107`, `diffs == 0`; agent-4/agent-60
should update those pins (or drop `P07_KNOWN_DEVIATIONS`) when rebasing that
branch.

## Handoff / Next steps

* Owner agent-60: take this helper branch (or cherry-pick its commits) into
  `agent-60/p16`; the p07 validator, exe probe, C++ tests, and agent-5
  conformance pins are already updated and passing together. Keep or fold
  `analysis/gameplay/p16_agent47_scoring_exe_probe.json` as deterministic exe
  evidence (the probe re-verifies exe identity first and exits 2 if the exe is
  absent; static checks need only the stdlib, capstone/Unicorn are optional).
* Agent-4: rebase/update `test_p16_agent4_result_ui_audit.py` frozen deviations
  (`checked=107`, `diffs=0`, `known=0`) and regenerate its committed oracle
  vector file if it includes p07 hashes; the oracle implementation itself
  already agrees with the fixed model on all 107 overlap vectors.
* Agent-5: conformance script pins and A5_X68 expected LP VA were updated here
  (`EXPECTED_TOTAL=414`, canonical hash/bytes above); coordinate if agent-5
  touches the same script/file so the pin changes are not overwritten.
* Agent-48: corner cases now fixed in the model/runtime (`src/scoring_ui/*`
  untouched): slide x is `f32(offset - f32(offset*alpha))`, fade translation is
  double precision, fade has no duration guard, NaN duration/dt clamps alpha to
  1.0, and `set_text` stores text; align the scoring-UI follow-up to these
  semantics.
* Remaining blocker for owner/integrator: `B_OVERKILL_RUNTIME` still requires a
  live overkill-win capture (next probe: breakpoint `Overkill_ShowStart`
  `0x144e762c0` during `CS_EVENT_110_00`). No PS4 console/hardware claim is made
  for this host-side slice.
