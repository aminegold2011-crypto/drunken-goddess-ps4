# p20 — Host full-playthrough scoring/result transition verification (agent-47 helper)

## Summary

Helper slice on `agent-47/help-p20`, now based on the owner's final pushed
branch `origin/agent-44/p20` @ `4838870172f38f0925c02722a5799bccef1c88cc`
(`origin/agent-5/p86` @ `3249452b2fa56f4ab10db2e13459453a72c566f4` is an
ancestor via merge `6ff4cc7c`).

Outcome: **PASS**. The merged p20+p86 host playthrough trace
(`analysis/parity/p20_full_playthrough.trace.jsonl`) satisfies the recovered
p86 scoring/result evidence:

- `session_trace_hash = f142f4eacaa64e57`, 559 entries / 32 ticks (seed 12345
  => 559 entries / `9e84f08d4bc2958c`)
- BustBartender `victory_coin` records `base=0 coins=0 resolved=true
  unresolved=`; `add_coin` records `amount=0 coin=0->0`; `score coins` for
  `bust_bartender_victory_coin` has delta 0 / value 0 (rabbit reward 50 is
  unchanged)
- result stage binds 4 level-1 status rows (`result_status_rows=4`,
  `result_bound=37`), growth transition `xp_granted=0 total_xp=0->0
  level=1->1 ticks=1 finished=true`, choice dialog
  `left=SYS_05BTN_END_000 right=SYS_05BTN_TTL_000 use_money=false
  retry_text_resolved=true`, gauge `1`/`20`, bound choice `Title Screen`
- the audit passes **79/79** checks on the committed owner trace (732 records,
  730 body records, 99,102 bytes, sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`)
- independent full builds of the merged scratch tree (184/184 ctest) and the
  final owner head (602 build steps; **185/185 ctest passed, 0 failed,
  20.91 s**) both pass.

This helper branch updates the audit's default pins from p86-standalone stale
values to the merged golden, refreshes evidence/tests, regenerates the stale
`analysis/gameplay/r15_full_round_trace.txt`, and fixes stale golden rows in
`docs/gameplay/session_controller.md` and `docs/gameplay/state_machine.md`.

## Findings

### 1. Historical pre-p86 state (fixed by owner merge)

The first helper delivery was based on `origin/agent-44/p20` @ `486a7c4`,
which did not contain p86 (`git merge-base --is-ancestor origin/agent-5/p86
486a7c4` exited 1; merge-base `b6fd9a2fa41c34737db946899b5e10552dcc1b32`).
The pre-p86 owner trace (`p20_agent9_trace_pre_p86.jsonl`) fails the audit
**68/79 (11 failures)**: session hash `18ab32864d7c9869`, synthetic
`victory_coin base=100 coins=200 resolved=true unresolved=U08`, `add_coin
amount=200 coin=0->200`, coin score delta/value 200, and `status_rows=6`.
The p86 slice alone (`3249452b`, detached worktree/build) passed 161/161
ctest; its source was merged into the owner branch at `6ff4cc7c`.

### 2. Merge conflict resolution independently reproduced

I merged `origin/agent-5/p86` @ `3249452b` onto `a35c7023` in scratch worktree
`C:\dgps4-a47\wt_p20_p86_a47` and resolved the same 5 conflicts:

- `src/gameplay/main_game_session.cpp`: keep p20's recovered policies; remove
  only p86's synthetic `victory_coin_reward = 100` hook. Do not import p86's
  older `SessionPolicies`/session expectations (p86 predates p15/p16/p71).
- `tests/gameplay/test_main_game_session_scenario.cpp`: keep p20's integrated
  559-entry scenario checks; refresh only the post-hook pins to default
  `f142f4eacaa64e57`, seed 12345 `9e84f08d4bc2958c`, `victory_coin base=0
  coins=0 resolved=true` and add `add_coin amount=0 coin=0->0`. Taking p86's
  `547 / 9b591e95711a7b4e / 2107e5fbaadcf063` pins fails 3 checks on the
  merged tree.
- `tests/scoring_ui/test_scoring_ui.cpp`: keep p86 semantics
  (`status_rows==4`, `resolve_key(item.category)`, `play_rate_resolved=true`)
  with p20 render-hash pins `0x1C39E09591ACDF34`,
  `0x8F28054BA7184F0F`, `0x1833930D289C79E7`, `0xC91CF415C2647089`,
  `0xC866C7E61C84218F` (bound_hash), `0xBD44E25EC3D874B7`; p86's six
  standalone hash pins fail 6 checks here.
- `tests/gameplay/test_p16_agent45_signed_number.py`: took p86's comment-only
  refresh (numbers 18/12/15 unchanged).
- `docs/gameplay/session_controller.md`: kept p20's doc; golden rows were
  refreshed on this helper branch (section 3 below).

On owner final `48388701`, `src/gameplay/scoring.cpp`,
`src/gameplay/scoring.h`, `src/scoring_ui/scoring_ui.cpp` and
`src/scoring_ui/scoring_ui.h` are byte-identical to p86 @ `3249452b` (empty
`git diff --stat` between the two branches for those four files), confirming
the recovered p86 scoring/UI semantics were preserved.

### 3. Stale artifacts found in the owner final tree (refreshed here)

- `analysis/gameplay/r15_full_round_trace.txt` on owner `48388701` was still
  p86-standalone (551 lines, 547 entries, 31,956 B, hash
  `9b591e95711a7b4e`). It is regenerated from the merged final binary:
  563 lines (559 entries + suffix), 33,221 B LF, sha256
  `7662038d4acb948beee98780554befd166f233385a714f372ceadff3ed398107`,
  hash `f142f4eacaa64e57`; `victory_coin`/`add_coin` are lines 360-361.
  Seed 12345 output is 559 entries / 32 ticks / hash
  `9e84f08d4bc2958c`, 33,221 B LF, sha256
  `100da98527588a7441a9390d03d1fe57d97cd8456b6db90651228df9fa4ac34f`.
- `tools/parity/p20_agent47_scoring_flow_audit.py` defaulted to p86's stale
  `9b591e95711a7b4e`, so the default audit on the merged trace passed 78/79
  and needed `--session-trace-hash f142f4eacaa64e57`. Defaults/constants are
  now the merged golden `f142f4eacaa64e57` (seed 12345
  `9e84f08d4bc2958c` / 559 entries); the `--session-trace-hash` override is
  retained and documented for alternate baselines.
- `tests/parity/test_p20_agent47_scoring_flow_audit.py` fixture still used
  `9b591e95711a7b4e`; updated to `f142f4eacaa64e57`, rejects both stale
  hashes (`18ab32864d7c9869` and `9b591e95711a7b4e`) and tests the override
  (10 tests, 79 checks on the valid fixture).
- `docs/gameplay/session_controller.md` described the r15 file as legacy
  `547 entries / ae59211c19d6af4e / 31,960 B` and documented the p15-only
  golden (`1b08c7f87df23b21`, seed `2e1c9e514393f1cd`, 33,225 B /
  `f5cfea99...`) plus the synthetic 100-coin hook. Updated to merged values
  (section 9, golden table, section 10 suite counts/hashes).
- `docs/gameplay/state_machine.md` I16 still listed `28/28` session tests and
  the p15-only golden `1b08c7f87df23b21` / `2e1c9e514393f1cd`; updated to
  29/29 and `f142f4eacaa64e57` / `9e84f08d4bc2958c`.
- `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` is kept as
  historical first-pass evidence, explicitly marked `HISTORICAL` and
  `superseded_by` the new integration evidence JSON.

## Changes

Modified/added on top of `origin/agent-44/p20` @ `48388701` (no original
game assets, no media, no secret material):

- `tools/parity/p20_agent47_scoring_flow_audit.py` — merged p20+p86 defaults
  and docs/help; keeps `--session-trace-hash` override added upstream.
- `tests/parity/test_p20_agent47_scoring_flow_audit.py` — merged fixture hash,
  stale-hash rejection for both old hashes, override test; 10 unittest cases.
- `analysis/parity/p20_agent47_post_p86_scoring_flow_audit.json` — full
  79/79 PASS audit JSON against the committed owner trace.
- `analysis/parity/p20_agent47_post_p86_integration_evidence.json` — new
  evidence manifest (merge resolution, build/ctest, trace hashes, audit,
  stale-artifact fixes, handoff notes).
- `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` — marked
  historical/superseded; original data preserved.
- `analysis/gameplay/r15_full_round_trace.txt` — regenerated merged golden
  (563 lines, 559 entries, 33,221 B LF, sha256 `7662038d...`).
- `docs/gameplay/session_controller.md` — r15/golden/section 9/10 values
  refreshed (559 entries, `f142f4eacaa64e57`, seed `9e84f08d4bc2958c`,
  recovered U08 reward default, 29/29 session tests, 185/185 merged suite).
- `docs/gameplay/state_machine.md` — I16 test/golden row refreshed.
- `reports/helpers/p20-agent-47.md` — this report.

The earlier helper commit `0c5b24fe` (which added the audit tool/tests/
historical evidence/report only) is an ancestor of `48388701` (owner merged
it in `8f09c90`), so this branch fast-forwards without force-push.

## Verification

Commands run from `C:\dgps4-a47` (GCC 14.2.0 MinGW, cmake 3.31.6, Ninja
1.13.2, Release `-DDG_BUILD_TESTS=ON`):

- Independent scratch merge/build (`wt_p20_p86_a47` @ `a35c7023` + p86):
  `cmake -S wt_p20_p86_a47 -B build_p20_a47 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`
  -> configure PASS; `cmake --build build_p20_a47 -j 4` -> 387 steps PASS;
  `ctest --test-dir build_p20_a47 -C Release --output-on-failure -j 4`
  -> **184/184 passed, 0 failed, 22.59 s**; targeted
  `dg_gameplay_session_tests` 29/29, `dg_scoring_ui_tests` 11/11,
  `dg_playthrough_tests` 2/2.
- Final owner head build (`repo` @ `4838870172f38f0925c02722a5799bccef1c88cc`):
  `cmake -S repo -B build_p20_a47_final -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`
  -> configure PASS (2.6 s); `cmake --build build_p20_a47_final -j 4` -> **602
  steps PASS** (103 executables); `ctest --test-dir build_p20_a47_final -C
  Release --output-on-failure -j 4` -> **185/185 passed, 0 failed, 20.91 s**.
  Targeted: `dg_gameplay_session_tests` 29/29, `dg_scoring_ui_tests` 11/11,
  `dg_playthrough_tests` 2/2, `dg_p20_edge_flows_tests` 5/5,
  `dg_scoring_ui_recovered_tests` 2/2.
- Session CLI (final binary):
  `build_p20_a47_final\bin\dg_gameplay_session_trace.exe full_round` ->
  `hash=f142f4eacaa64e57`, 559 entries, 32 ticks, 563 lines, 33,221 B LF,
  sha256 `7662038d4acb948beee98780554befd166f233385a714f372ceadff3ed398107`;
  byte-identical to regenerated `analysis/gameplay/r15_full_round_trace.txt`
  (`r15_matches_final_cli True`). `--seed 12345` -> 559 entries /
  `hash=9e84f08d4bc2958c`, sha256 `100da985...`.
- Playthrough CLI (final binary, two runs):
  `build_p20_a47_final\bin\dg_playthrough.exe --repo-root C:\dgps4-a47\repo --out ... --trace ... --summary ...`
  both runs printed `ok=1 records=732 body_records=730 final_tick=2674
  final_screen=load sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`;
  both trace files and the owner-committed `analysis/parity/p20_full_playthrough.trace.jsonl`
  have sha256 `8b579471...` (byte-identical). Trace summary counters include
  `session_entries=559`, `session_ticks=32`,
  `session_trace_hash=f142f4eacaa64e57`, `result_status_rows=4`,
  `result_bound=37`, `search_log_hash=6851bd110e522968`. The standalone
  `summary.json` matches the integer counters (`records=732`, `body_records=730`,
  `final_tick=2674`, `result_bound=37`, `result_status_rows=4`,
  `session_entries=559`, `session_ticks=32`) and, as previously reported by
  helper a8, omits string counters such as `session_trace_hash`.
- Scoring audit on committed owner trace:
  `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out analysis\parity\p20_agent47_post_p86_scoring_flow_audit.json`
  -> `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions
  conform)`, exit 0. On the retained pre-p86 snapshot
  `analysis\parity\p20_agent9_trace_pre_p86.jsonl` the updated tool returns
  `RESULT: FAIL (11 failing checks)` and exit 1.
- Unit tests:
  `python -m unittest discover -s repo\tests\parity -p "test_p20_agent47*.py" -v`
  -> **10 tests OK** (valid merged fixture 79/79; stale hashes/values rejected;
  override tested).
- Trace schema validator:
  `python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl`
  -> `PASS ... sha256=8b579471... bytes=99102 records=732 source=port
  scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`.
- `git diff --check` clean; both modified/new JSON evidence files validated
  with `python -m json.tool`; `git grep` confirms no stale
  `1b08c7f87df23b21`/`2e1c9e514393f1cd`/`ae59211c19d6af4e` references remain
  in docs except explicit historical comments/test literals.
- Scope: host verification only; no PS4 hardware/GNM run is claimed here and
  no original game files were committed or executed.

## Handoff / Next steps

1. Owner/integrator: merge/fast-forward `agent-47/help-p20` to pick up the
   merged golden defaults in the audit tool/tests, the new 79/79 audit evidence
   and the regenerated `r15_full_round_trace.txt` + doc fixes. The branch is a
   clean descendant of owner `48388701` (and of the previously merged helper
   commit `0c5b24fe`), so no conflict or force-push is expected.
2. Owner report `reports/tasks/p20.md` (not edited by this helper) still says
   the audit accepts `--session-trace-hash f142f4eacaa64e57`; `f142...` is now
   the default, so the flag is optional. Minor wording update recommended.
3. `analysis/parity/p20_agent21_reference_flow_evidence.json` still carries a
   historical pre-p86 `trace_hash` `18ab32864d7c9869`; leave it as historical
   or label it so, since the authoritative merged trace is
   `p20_full_playthrough.trace.jsonl` (sha256 `8b579471...`).
4. No further scoring/result trace work is blocked on this slice. The partial
   p86/p07 policy-gated mechanics (U10–U14/U16/U17/U19/U20 and documented
   EventScript VM linkage) remain owner-level follow-ups outside this helper
   audit.
