# p16 — agent-21 helper: correct the inverted p08 Femme rule and refresh dependent pins

## Summary

Branch `agent-21/help-p16`, based on owner `origin/agent-60/p16` @
`b6fd9a2fa41c34737db946899b5e10552dcc1b32`. Follow-up requested by agent-60:
fix the p08 dossier erratum in which `runtime_model.femme.rule` and the
`0x144dd55f0` (`ApplyPlayerMaxDownUnlessStronger`) semantics claimed the
max-down effect applies when `playerAcc > famAcc`, then refresh every
dependent pin, generated artifact and doc so the p16 checks stay green.

Confirmed by raw PE disassembly of the original shipping executable that the
max-down helper `0x144deb260` is skipped iff `playerAcc > famAcc`; it is called
when `playerAcc <= famAcc` (ties and zero/zero included). The dossier JSON
(two text fields), `docs/gameplay/fam_runtime_recovered.md` §4.9/§10, the
generator/audit/parity pins, the regenerated FAM includes/vectors/probe JSON,
`tests/test_fam_skill_runtime.cpp`, the agent-57 inventory `recovered_sources`
entry and doc hash mentions were updated. The existing C++ implementation
(`p16_agent37_fam_session.cpp`) and its test were already correct and were not
changed beyond the header corrigendum comment.

No runtime behavior changed: only the generated file header hashes/vector
`source_sha256`/probe `inputs.recovered_json` hash changed, and all 136 FAM
parity vectors still match (136/136, 14 groups). Full host ctest is 158/159;
the single failure (`gameplay.p16_agent45_signed_number`) is pre-existing on
the untouched base head as reported by agent-17.

## Findings

Original executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
Disassembled with capstone 5.0.7 + pefile 2024.8.26 at `0x144dd55f0..0x144dd57ea`:

- `0x144dd56d9..0x144dd5701`: epoch compare (`+0x37c` vs `+0x4fc`); on change
  clears `qword [rbx+0x500]` (playerAcc + famAcc), `word [rbx+0x508]` (both
  flags) and `byte [rbx+0x50a]` (latch).
- `0x144dd5708: cmp byte [rbx+0x50a],0; jne 0x144dd57d8`: early return once
  the latch is set.
- `0x144dd5715..0x144dd577d`: mode 1 (`dl != 0`) adds `r8d` to `[rbx+0x500]`
  and writes `byte [rbx+0x508] = 1`; mode 0 adds to `[rbx+0x504]` and writes
  `byte [rbx+0x509] = 1`; both clamp to int32.
- `0x144dd577f/0x144dd5788`: both flags must be set. Then
  `0x144dd5791 mov eax,[rbx+0x504]` (famAcc),
  `0x144dd5797 mov byte [rbx+0x50a],1`,
  `0x144dd579e cmp dword [rbx+0x500],eax`,
  `0x144dd57a4 jg 0x144dd57d8` (skip iff playerAcc > famAcc; a tie falls
  through), `0x144dd57a6 mov edx,[rbx+0x4e8]`, `0x144dd57af call 0x144deb260`.
- `0x144dd57b4..0x144dd57d3`: only when mode 0 and
  `[rdi+0x120] == 0 && [rdi+0x124] >= [rdi+0x12c]` is Bust `0x144da9860`
  called.

The inverted predicate appeared in three places, all corrected:

1. `analysis/gameplay/fam_runtime_recovered.json`, `functions[]` entry
   `0x144dd55f0` `semantics` (line 653) previously said "if playerAcc<=famAcc
   return; else 0x144deb260(...)".
2. Same file, `runtime_model.femme.rule` (line 1000) previously said "only
   apply when playerAcc>famAcc".
3. `docs/gameplay/fam_runtime_recovered.md` §4.9 (line 211) previously said
   "applies only when `playerAcc > famAcc`".

The new JSON text states: early return if latch `+0x50a` set; mode1 adds to
playerAcc `+0x500` and sets `+0x508`; mode0 adds to famAcc `+0x504` and sets
`+0x509`; when both flags are set, latch `+0x50a` and call `0x144deb260` only
when `playerAcc <= famAcc` (strict greater-than jump skips iff
`playerAcc > famAcc`; tie inclusive). The absolute VA `0x144dd57a4` was
deliberately kept out of the JSON prose (it is documented in the markdown
corrigendum and this report) so the dossier's mapped-VA set stays at the 154
unique addresses already covered by the probe; adding it bumped the probe's
`all_vas_mapped` metric from 154 to 155 and was reverted.

## Changes

- `analysis/gameplay/fam_runtime_recovered.json` (was 136,636 B / `eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da`;
  now **136,997 B / `86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70`**):
  only the two strings above changed; all other bytes identical.
- `docs/gameplay/fam_runtime_recovered.md`: §4.9 corrigendum with exact
  disassembly (`0x144dd5791..0x144dd57a4`); deliverables table updated for the
  dossier and probe, plus stale reference-model (`21,087`/`be985f23…`) and
  probe-tool (`94,044`/`88acfc75…`) sizes/hashes that were already wrong;
  §10 verification values refreshed (`probe 112,744`/`2d9c8ad8…`,
  `vas_mapped=154`, `recovered_sha256=86e603aa…`).
- `tools/gameplay/p16_agent15_fam_catalog.py`: `SOURCE_SHA256` updated.
  Regenerated via `--write`:
  `src/gameplay/fam_skill_runtime_data.inc` **23,692 B / `3ed7c1d84f9acd2460ab5f9abd1894427887378de6d0963d35200f1674d338dc`**
  (only header `Source SHA-256` line changed) and
  `tests/vectors/p16_agent15_fam_vectors.json` **28,631 B / `0101618ddbf0923380a343ac182a0dca1032dd2bf53aabe4c16d2e6fe686273a`**
  (only `source_sha256` field changed).
- `tools/gameplay/gen_p16_agent12_fam_levels.py`: `DOSSIER_SHA256` updated.
  Regenerated `src/gameplay/p16_agent12_fam_levels_data.inc` **6,981 B /
  `6a746e9b6167bcc6b74a9033c6ae717613f872900ef80f4ad0b30e3b061d9aee`**
  (only `Dossier SHA-256` header line changed).
- `tools/gameplay/p16_agent15_fam_parity.py`: `PINNED` entries for dossier
  (136997 / `86e603aa…`), vectors (`0101618d…`) and `_data.inc` (`3ed7c1d8…`).
- `analysis/gameplay/fam_runtime_probe.json`: regenerated with
  `fam_recovery_probe.py --write`; **112,744 B / `2d9c8ad80a831f9ed47a473b3598084594f9050d48761edeedb1ddd9d3f321b1`**;
  diff is only `inputs.recovered_json` bytes/sha256 (4 lines).
- `tools/gameplay/p16_agent59_fam_data_audit.py`: `DOSSIER_SHA256` updated with
  history comment; `AUDITED_RUNTIME_PINS["src/gameplay/fam_skill_runtime_data.inc"]`
  updated to `3ed7c1d8…`. Regenerated
  `analysis/gameplay/p16_agent59_fam_data_audit.json` with `--json-out`
  (`dossier_sha256` + actual `runtime_pins` + regenerated `_data.inc` pin).
  The `.cpp`/`.h` expected pins remain the historical agent-59 audit pins;
  the tool reports `note: audited runtime files changed since audit slice
  authored: src/gameplay/fam_skill_runtime.cpp, src/gameplay/fam_skill_runtime.h`
  (both unchanged by this slice).
- `tests/test_fam_skill_runtime.cpp`: dossier sha256 pin updated.
- `analysis/gameplay/p16_agent57_cleanroom_inventory.json`: only the
  `recovered_sources` fam entry changed (136997 / `86e603aa…`);
  **269,350 B / `7a5dc1a7b4d058af46905d0b28c38ac629a9cf41296c48069ecb0d8a49b44d28`**.
  Baseline target snapshot and findings unchanged.
- `docs/gameplay/p16_agent57_cleanroom_audit.md`: inventory sha updated,
  dossier pin/bytes/refresh note updated, verification refresh bullet added.
- `src/gameplay/p16_agent37_fam_session.h`: corrigendum comment now records
  that the dossier erratum is fixed (no code change).
- `reports/helpers/p16-agent-21.md`: this report.

Intentionally not updated: `analysis/gameplay/p16_agent56_gap_audit.json`,
`analysis/gameplay/p16_agent56_conformance_matrix.json` (historical
agent-56 snapshots, not read by any test; owner noted they are not
pin-tested) and reports of other agents.

## Verification

All commands run from `C:\dgps4-a21\repo` (original exe present at the path
above):

- `python tools/gameplay/p16_agent59_fam_data_audit.py --json-out analysis/gameplay/p16_agent59_fam_data_audit.json`
  -> `data audit: checks=22 failures=0`; `dossier_pin` PASS bytes=136997
  sha256=`86e603aa…`; all raw-vs-dossier and raw-vs-include shape checks PASS.
- `python tools/gameplay/p16_agent15_fam_parity.py` -> exit 0;
  `ok tests/vectors/p16_agent15_fam_vectors.json bytes=28631 sha256=0101618d…`;
  `ok src/gameplay/fam_skill_runtime_data.inc bytes=23692 sha256=3ed7c1d8…`;
  `python-model vectors=136/136 groups=14 failed=0`; `parity ok`.
- `python tools/gameplay/p16_agent15_fam_catalog.py` -> exit 0, check mode
  confirms vectors and include byte-identical to generator.
- `python tools/gameplay/gen_p16_agent12_fam_levels.py` -> exit 0, check mode
  confirms `p16_agent12_fam_levels_data.inc` byte-identical (`6981` B /
  `6a746e9b…`).
- `python tools/gameplay/fam_recovery_probe.py` -> exit 0, check mode:
  `report matches fam_runtime_probe.json bytes=112744 sha256=2d9c8ad8…`;
  `checks=530/530 failed=0`; `native functions=73 bytes=22050 wrappers=33
  class_table=109 vas_mapped=154`; `data sources=11 gaps=20 blockers=10
  cutins=9`; `vectors=136/136 groups=14 recovered_sha256=86e603aa…`.
- `python tools/gameplay/p16_agent59_fam_edge_vectors.py --check` -> exit 0,
  275 vectors / 29 known_open / byte-identical to generator (unaffected).
- `python -m unittest tests.gameplay.test_p16_agent52_generated_data_literals -v`
  -> 20 tests OK (validates all generated `.inc` literal limits/generator
  round-trip, including the regenerated FAM includes).
- `python -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit -v`
  -> 17 tests, 3 failures, 1 skipped — **pre-existing on base b6fd9a2**:
  `test_recovered_sources_hashes_match` now passes the fam entry (verified
  directly: inventory fam sha/bytes match current dossier) and still fails on
  the pre-existing scoring entry (inventory `9306add6…`, current
  `scoring_recovered.json` from b6fd9a2 is `4dd09a445f16…`); plus
  `SCOR-EV-LP` (`partial` vs `resolved`) and `SCOR-HYPO-H5` (inverse) status
  expectations from the same unrefreshed scoring inventory. These three were
  reproduced on pristine b6fd9a2 by agent-17 and are outside this slice's fam
  erratum.
- Fresh build: `cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a21 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DCMAKE_C_COMPILER=gcc`
  -> configure OK (g++ 14.2.0, cmake 3.31.6, ninja 1.13.2); `cmake --build ... -j 8`
  -> `[500/501]` build exit 0.
- `ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a21 --output-on-failure -j 4`
  -> **158/159 passed (16.25 s)**, only failure
  `127 - gameplay.p16_agent45_signed_number` (pre-existing base b6fd9a2
  failure: dossier `summary.resolved` is 18 from agent-10's B_LP_START merge
  while the agent-45 unittest still expects 16). All FAM-related tests pass:
  `dg_fam_runtime_tests` (includes `test_fam_skill_runtime` dossier hash pin),
  `dg_fam_integration_tests`, `gameplay.p16_agent59_fam_conformance`,
  `gameplay.p16_agent32_fam_exe_conformance`,
  `gameplay.p16_agent12_fam_session`, `gameplay.p16_agent37_fam_session`.

## Handoff / Next steps

- Owner agent-60: merge `agent-21/help-p16`. No other helper branch appeared to
  touch these 15 files at base b6fd9a2; the only semantic change is the p08
  Femme predicate wording plus mechanical hash refreshes.
- Pre-existing failures left untouched (not caused by this slice): the
  agent-45 signed-number unittest expects dossier `resolved == 16` while the
  current dossier (after agent-10 B_LP_START) has 18; the agent-57 cleanroom
  inventory still pins the pre-agent-10 `scoring_recovered.json`
  (`9306add6…` vs current `4dd09a44…`) and two stale scoring recovered_status
  expectations (`SCOR-EV-LP`, `SCOR-HYPO-H5`). Refreshing that inventory
  against the baseline target snapshot with the current scoring dossier would
  clear those three; it was not done here to avoid touching scoring findings
  outside the p08 erratum slice.
- `analysis/gameplay/p16_agent56_gap_audit.json` and
  `p16_agent56_conformance_matrix.json` still record the old dossier hash
  (`eeeb9a50…`) as historical snapshots and were left unchanged.
- The rule 0017 amount/flags runtime trace blocker (see dossier
  `open_blockers` / gap 6/20) is unchanged; the corrected predicate is now
  consistent between dossier JSON, markdown documentation, C++ session adapter
  and tests.
