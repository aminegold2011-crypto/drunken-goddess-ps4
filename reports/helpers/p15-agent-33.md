# p15 helper (agent-33) — p04/p05 documentation patch set + include hash update

## Summary

Helper branch `agent-33/help-p15` (based on owner branch `origin/agent-20/p15`
@ `edf747b46cec102fd370f1b6317740291dd8def6`) applies the owner-approved docs
slice for p15: agent-57's P0/P1 patch proposals for
`docs/gameplay/bar_rules_refactor.md`, `docs/gameplay/bar_runtime.md`,
`docs/gameplay/session_controller.md` and `docs/gameplay/state_machine.md`,
plus agent-21's typed rank-map include size/hash update in
`docs/gameplay/bar_rules_recovered.md`.

Only those five documentation files and this helper report were added/modified.
No source, test, tool, generator, data or owner files were touched:
`src/gameplay/bar_rules.*`, `src/gameplay/bar_rules_data.inc`,
`src/gameplay/main_game_session.*`, `tests/test_bar_rules.cpp`,
`tests/test_bar_runtime.cpp` and `tests/gameplay/test_main_game_session_*`
are untouched.

## Findings

- **p04/p05 truth confirmed on `edf747b`:**
  - `analysis/gameplay/bar_rules_recovered.json` is 112,216 bytes, sha256
    `8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39`
    (24 units = 6 resolved, 14 partial, 4 blocked; 442 vectors).
  - `analysis/gameplay/bar_state_machine_recovered.json` is 328,429 bytes,
    sha256 `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`:
    22 states, 42 transitions (39 `confirmed`, T12
    `confirmed_call_partial_guard`, G13 `confirmed_dev_path`, T29
    `blocked_reclassified`), Q1/Q2/Q4/Q5/Q6/Q7/Q8 resolved + Q3 partial,
    46 trace vectors, 30 native anchors, 153 Kismet citations.
  - `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py`:
    `checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774` -> `PASS`.
- **Source facts checked against `edf747b`:**
  - `src/gameplay/bar_rules.cpp`: `unresolved_mechanics()` returns 18 ids
    (`U02,U03,U04,U05,U06,U07,U08,U09,U10,U12,U14,U16,U17,U18,U19,U20,U21,U24`);
    `hook_registry()` returns 15 bindings = 11 `ActiveBlocked` + 4
    `RemovedProven`; `classify_drink` occurs once in the file only as the
    `RemovedProven` binding string.
  - `src/gameplay/bar_rules.h`: `RuleHooks` (line 744) has 11 hook fields;
    `classify_drink` is absent; `bar::build_turn_glasses` is at line 920.
  - `src/gameplay/main_game_session.cpp:722` calls `bar::build_turn_glasses`;
    `classify_drink` does not occur in `main_game_session.cpp`;
    `tests/gameplay/test_main_game_session_results.cpp:157` documents the
    recovered U01 default 3-glass board test.
  - `tests/test_bar_rules.cpp`: 18 `DG_TEST`; `tests/test_bar_rule_vectors.cpp`:
    1 `DG_TEST`; `tests/test_bar_runtime.cpp`: 7 `DG_TEST` and uses
    `fam_activation_halve` (U04).
- **Localization/script evidence re-checked:** `SYS_05BTN_END_000` is present in
  `analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json` with
  `ja: タイトル`, `en: Title Screen`; `SYS_05BTN_MNU_012` is also present.
- **Include hash update (agent-21 handoff):**
  - At `edf747b`, `python tools\gameplay\gen_bar_rules_data.py --check` still
    reports the old include `64626 bytes, sha256
    054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917` because
    `agent-21/help-p15` is not merged into the owner branch yet.
  - Verified on `origin/agent-21/help-p15` (`git show`): `bar_rules_data.inc` is
    64743 bytes, sha256
    `4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463`.
  - `bar_rules_recovered.md` now quotes that new include size/hash (lines 1415-1419
    and the verification block line 1478) and notes the 10th header source
    `analysis/gameplay/bar_rules_blueprints.json` (sha256
    `36a7d44326b37f25bee0f54087a6e9d8f1e45cc23fbfd20d3a05c85c83b5b320`). The
    quoted output matches the tree after agent-21 is cherry-picked; the bullet
    says explicitly it is "after the agent-21 typed rank-map source fix".
- **Helper-branch artifacts are labelled, not assumed present:** references to
  `agent-26` p14 parity (`tools/gameplay/p15_bar_parity.py`,
  `tools/parity/goldens/p15/`), `agent-15` p05 code-gap audit report,
  `agent-38` independent 19/19 test report, and `agent-21`'s
  `tests/gameplay/test_bar_rules_data_typed.py` state that they live on the
  respective helper branches (merge pending), since those files are not in
  `edf747b`.

## Changes

| File | Old (edf747b) | New | What changed |
| --- | --- | --- | --- |
| `docs/gameplay/bar_rules_refactor.md` | 233 lines, 19,488 B, `ff8a346175f888e0c562082ecb13f85ab4a64a124d090965624dba3f6599fd49` | 290 lines, 25,845 B, `6abfbede51ef6e83e152395f1a1ab33ec0b0d864412d5ea00c2e01316ee49623` | P0 rewrite: status 18 unresolved / 6 resolved, p04/p05 evidence chain, 11 ActiveBlocked + 4 RemovedProven hooks, removed-hooks table with `classify_drink` and corrected Femme wrapper VAs, U01/U15/U22/U23 resolved table, 18-row blocker register with p04 status, 11 active-hooks list, 18 `DG_TEST` + 442-vector/p05 test coverage, handoff items |
| `docs/gameplay/bar_runtime.md` | 114 lines, 6,337 B, `49c54985bf892442016a8c0f6fa5f686594590d99fca4d850d86933c21bfcb69` | 137 lines, 7,814 B, `67ecea8d00bdccecdd65312c0d82620045a174a14ebc2276b66caedf31e5f1cf` | P1 patches: legacy r15/r16 labels, `bar_rules` naming, step 2 no `classify_drink` + 11 ActiveBlocked pass-through hooks, `unresolved_id` limited to the 18 ids, tests section adds `dg_bar_rules_tests`/p04 442 vectors/p14 parity note and classify_drink removal |
| `docs/gameplay/session_controller.md` | 398 lines, 36,269 B, `425e73d5d7cf14c40ca91d1727a7971334351d15d01890d96a37a1ecf8ad48eb` | 422 lines, 44,048 B, `7f2f655b8bbea6545fbe773acd6f8215e117ce9db39651dfa0c049c2a5bed5a2` | P1 patches: legacy-seam scope banner with p05 sha256/status, policy-seam note, G09 literal note at line 81, `build_turn_glasses` recovered U01 rows, legacy-vs-p05 confidence counts, transition rows T06/T08/T10/T19/T23/T24/T25/T27/T29/G09/G13, state rows p05 notes, policy hooks disposition column with classify_drink removed, marker note, tests/evidence bullets, Q1-Q8 p05 table |
| `docs/gameplay/state_machine.md` | 415 lines, 64,654 B, `4628909ac927b3e2c5d7d16e05ea63f9070b274cb72cf47d06bd55b11e33fdd6` | 419 lines, 70,994 B, `a9dbf551219605de64132826526a00158cb9acf8a3172b5391df78f740564b7c` | P1 patches: title/supersession banner, scoped legacy provenance, p05 labels in §4, T06/T08/T27/T29/G09/G13 rows, mermaid labels, §6.6 Q5 resolution, §6.8 remaining Q3 list, `SYS_05BTN_END_000` localization + `WB_GameMenu` p05 Q6 chain, p05 counts, Q1-Q8 table, §9 wave-5 note and checklist items I3/I6/I11/I12/I15/I16; legacy JSON-pinned fields untouched |
| `docs/gameplay/bar_rules_recovered.md` | 1,482 lines, 102,505 B, `bc3767a8a746ab6924baee231710550268b9c52eac3a152b6ee21893df9918bd` | 1,485 lines, 102,708 B, `f9b92bcfd03f76fb6c2c17e3e06b1985c98cba55bae0cb5c775da104102285a5` | Updated generated-include size/hash to 64743 B / `4877412047b1...d0463` with 10th source note (`bar_rules_blueprints.json`) |
| `reports/helpers/p15-agent-33.md` | absent | new | this helper report |

`git diff --stat`: 5 files changed, 329 insertions(+), 218 deletions(-) in
`docs/gameplay/` (numstat before report: 5/2, 144/87, 36/13, 95/71, 49/45);
`git diff --check`: no output (clean).

## Verification

All commands run from `C:\dgps4-a33\repo` (Python 3.12.10) at `edf747b` +
uncommitted docs changes unless noted:

- `python tools\gameplay\verify_bar_rules_recovered.py --check`
  - `up to date: analysis/gameplay/bar_rule_vectors.json (119659 bytes, sha256 35c0c9b1...73f8)`
  - `up to date: analysis/gameplay/bar_rules_recovered.json (112216 bytes, sha256 8019f112...beb39)`
  - `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25`
- `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py`
  - `bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774` then `PASS`.
- `python tests\gameplay\test_bar_state_machine.py`
  - `Ran 32 tests in 0.055s` / `OK`.
- `python tools\gameplay\gen_bar_rules_data.py --check`
  - On `edf747b` (agent-21 not yet cherry-picked): `up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256 054251fc...7917)`. Expected; the doc now reflects the agent-21 cherry-pick state (64743 B / `48774120...0463`).
- Python checks over the five docs:
  - UTF-8 decode all OK; hashes/line/byte counts recorded in the table above.
  - Markdown relative links: 0 missing in all five docs.
  - Code fences balanced (2/0/4/10/82); all modified Markdown tables have consistent column counts (the only flagged pre-existing rows are `state_machine.md` lines 25-26, unchanged from HEAD and outside this patch).
- `git show origin/agent-21/help-p15:src/gameplay/bar_rules_data.inc` piped through
  SHA-256/length: 64,743 bytes,
  `4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463`.
- `git status --short`: only the five `docs/gameplay/*.md` files modified before
  adding this report; no source/test/tool/data files modified.

## Handoff / Next steps

- Owner agent-20: cherry-pick/merge `agent-21/help-p15` (typed rank-map
  generator + `bar_rules_data.inc` 64743 B / `487741...0463`) and change
  `tests/test_bar_rules.cpp:2338` ClearCards rank0 expectation to
  `DG_CHECK_EQ(e.param, rank);` so `dg_bar_rules_tests` is 19/19. After that,
  `gen_bar_rules_data.py --check` will match the new values now quoted in
  `bar_rules_recovered.md`.
- Merge helper branches `agent-26/help-p15` (p14 parity corpus
  `tools/gameplay/p15_bar_parity.py`, `tools/parity/goldens/p15/`) and
  `agent-21/help-p15` if the owner wants every doc-referenced file present on
  `agent-20/p15`; the docs explicitly mark them as helper-branch artifacts
  while unmerged.
- P2 docs (`boot_state_machine.md`, `boot_sequence.md`,
  `docs/architecture/core_loop.md`) were intentionally not edited; they are
  owned by b15/b18/g06/d08 and routed to the integrator per agent-57.
- Remaining evidence blockers to leave documented, not invented: p04 U02/U10/U16/U17
  blocked + 14 partial; p05 `B-Q3-EXTERNAL-CALLERS`,
  `B-T29-BLUEPRINT-ENDING-TRIGGER`, `B-UFS-STARTSEARCHMODE-COMMAND`,
  `B-HELPER-SYMBOLS`.
