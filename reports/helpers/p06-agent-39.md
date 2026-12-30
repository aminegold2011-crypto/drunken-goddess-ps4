# p06 — agent-39 helper slice: C02 eligibility branch and ResultIndex ctor/defaults

## Summary

Additive helper slice for p06 (owner agent-1, `origin/agent-1/p06` @ `160112a`)
on branch `agent-39/help-p06` based on `main` @ `6ed57ab`. Closed the two
owner-handoff mechanics from the original shipping exe using raw-PE anchors and
Unicorn emulation of the original x64 bytes:

1. **C02** — complete `0x144e2f600` eligibility control flow including the
   `obj+0x124` required-special-drink branch and helper `0x144dcdac0`, plus the
   final-level mode ordering (`soul+0x198` reject, stage/flag skips).
2. **ResultIndex ctor/defaults (C06/C03)** — real ctor is `0x14448f6f0` (not
   owner-cited `0x144479600`); disassembled and emulated ctor, eval `0x14448f730`
   and compare `0x14448d300`, confirming `Op=0` / `Value=1` defaults and vtable.

Also produced an independent cross-check of owner p06 oracle/vectors/probe.
Deliverables are new `p06_agent39_*` files plus docs/report only; no owner files
were modified and no original binaries/assets were committed. No iOS-port
material was used.

## Findings

### Eligibility `0x144e2f600` (confirmed by disassembly + emulation)

- Args `(rcx=this, rdx=soul, r8d=level, r9d=phase)`, returns `al`.
- Rejects null soul and `byte[soul+0x30]==0`; when `byte[soul+0x3c] != 1`,
  looks up `this+0x78` (`0x1418274d0`) keyed by `qword[soul+0x34]` and rejects
  if the result slot has `max(s32[slot],0) > 0`. `byte[soul+0x3c]==1` skips this.
  Confirmed with category 0/1/2 and acquired counts positive/zero/negative.
- Calls `get_progress = 0x144e2dc40` (call 1). If progress is non-null and
  `HasFinalLevelFlag(progress)` (`0x144e0c540`) is nonzero, enters final-level
  mode at `0x144e2f680` (`r15b=1`):
  - rejects if `s32[soul+0x198] != 0` (flags preserved through `mov r15b,1; jmp
    0x144e2f797; jne reject`);
  - still runs the RequiredSoulIDs loop (`soul+0x128` ptr, `soul+0x130` count,
    8-byte IDs via `0x1418274d0`);
  - then returns true at `0x144e2f7e2` (`test r15b,r15b; jne 0x144e2f818`),
    skipping min-level, allowed-levels, min-phase, C02 and `+0x138` checks.
- Non-final path: reject if `s32[soul+0x108] > level`; if
  `s32[soul+0x118] != 0` require `level` in `s32[soul+0x110][0:count]`; reject if
  `s32[soul+0x120] > phase`; then C02 at `0x144e2f6e4`.
- **C02 (`soul+0x124`)**: `cmp dword [rdi+0x124], esi; jle 0x144e2f79d` skips the
  whole branch when requirement `<= 0` (no progress needed, no allocation, no
  helper). When `> 0`: call getter again (call 2); null progress rejects;
  otherwise copy TArray `{ptr=qword[progress+0x2e0], count=s32[progress+0x2e8]}`
  via `0x14115d520(8,8,count,0,&ptr,count,&capacity)` and
  `0x1467d6535(ptr, src, count*8)` when count != 0 (zero count skips both);
  call helper `0x144dcdac0(&local)`; reject if `signed(eax) < s32[soul+0x124]`;
  free local ptr via `0x1411c4430` when nonzero. Observed alloc sizes 24/32/40
  bytes for count 3/4/5 and `alloc=frees` in all alloc vectors.
- Helper `0x144dcdac0` (pdata `0x144dcdac0..0x144dcdc29`): skips null elements;
  accepts only `byte[elem+0x30]!=0 && byte[elem+0x48]!=0 && byte[elem+0x49]==0`;
  inserts dword `[elem+0x34]` into a stack TSet (`0x141265780`); returns unique
  key count. Duplicate `[10,10,20,20]` gives unique=2 (4 inserts); mixed 6-element
  array gives unique=1. Any nonzero byte passes `+0x30/+0x48`; `+0x49` must be 0.
- After RequiredSoulIDs, non-final mode checks `qword[soul+0x138] != 0`: calls
  getter again (call 3) and requires progress plus
  `0x144e0bdb0(progress, key)` true. Aux counts confirm `get_progress=2` for
  C02-only paths and `3` for C02 + `+0x138` path; `flag_lookup=1` only when
  reached and non-final; final-level mode never calls it.
- Layout confidence: high for structural behavior and offsets (raw bytes +
  emulation). `progress+0x2e0/+0x2e8` is `TArray<BCS_DrinkDataAsset*>` with
  dereferenced `[+0x34]` compare in `0x144e06618`/`0x144e0c980`; `+0x30/+0x48/+0x49/+0x34`
  match `BCS_DrinkDataAsset` property order and `0x144dee180` uses. `soul+0x190/+0x198`
  is read as ptr/count stride `0x28` in AcquireSoul `0x144e293e0` (`0x144e299c7`);
  matching cooked `GrantKeyItems` only on `DA_Soul_Special_Gold01/Silver01` is
  high-confidence correlation, exact serialized property name not directly
  proven. `soul+0x124` label `required_special_drinks` is behavioral (owner marks
  property unproven). `0x144e0bdb0` keyed save-flag lookup semantics are per owner.

### ResultIndex (`CBS_Condition_ResultIndex`)

- Real ctor `0x14448f6f0` (pdata `0x14448f6f0..0x14448f727`) entry bytes
  `40534883ec20488bd9e8022c06fd488b`. Calls `0x1414f2300`, then base ctor
  `0x14447e970` (calls `0x1414e9bf0`, sets base state), then tail `0x14448f709`:
  writes `[obj]=0x147566188`, `byte[obj+0x38]=0` (Op default 0),
  `dword[obj+0x3c]=1` (Value default 1), returns `rax=obj`.
- Emulated ctor from `0xCC`-filled object diff: offset 0 = `8861564701000000`
  (`0x147566188`); offset 40 = `00`; offset 44 = 8 zero bytes; offset 56 = `00`;
  offset 60 = `01000000`; all other bytes remain `0xCC`. Counts `pre_ctor=1`,
  `base_ctor=1`, `base2=1`. `0x147566428` is the eval-function pointer slot
  (`vtable+0x2a0`), not the object vtable pointer; UTF-16
  `CBS_Condition_ResultIndex` is at `0x147566438`.
- Eval `0x14448f730` (pdata `0x14448f730..0x14448f751`): `0x144487040(cond)` →
  context; null context false; `0x144487810(ctx)` → current index; reads
  `byte[cond+0x38]`, `dword[cond+0x3c]`; calls `0x14448d300(op, index, value)`.
  After real ctor defaults: idx 1 true, idx 2 false.
- Compare `0x14448d300`: `cmp cl,5; ja false`; jump table at `0x14448d34c`:
  op 0 `==`, 1 `!=`, 2 signed `<`, 3 `<=`, 4 `>`, 5 `>=`; ops 6 and 255 false.
  Verified 64 vectors including signed boundaries.
- Owner-cited `0x144479600` is unrelated code
  (`4c8bdc4883ec7884c90f85a300000048...`). Owner probe already anchors the correct
  ctor `0x14448f6f0` as `u17_resultindex_ctor`, but owner docs/JSON/report cite
  `0x144479600`; owner caveat IDs are inconsistent (docs table: C03 = U17 ctor,
  C06 = U18 native effects; report/U17 section swap them). Both still point to
  the wrong ctor address.

### Owner p06 cross-check (owner worktree `160112a`)

- Owner committed vectors: 91,870 bytes, SHA-256
  `e5abadb98f273a4c76db14ff39f97098d4cb7145640f2ec7d02a3bdec40d3ea4`, 267 vectors
  (`U04=21`: 11 `soul_eligibility`, 10 `required_coin`; `U17=35`: 28 `compare_op`,
  4 `cond_result_index`, 3 `cond_game_level`). Owner oracle `--check` PASS
  (12/12 pins, 13 fact groups); owner probe `--check` 128/128.
- Owner vectors are byte-exact when regenerated in a full owner checkout. In a
  partial extracted root, oracle `--check` fails only on missing evidence files
  while its `vectors` list is identical.
- Native replay: owner's 11 `soul_eligibility` vectors agree 11/11 with Unicorn.
- **Owner oracle omissions/divergences** (displayed as 6 disagreement cases in
  `p06_agent39_owner_crosscheck.json`):
  - C02 absent: source mentions `0x124` only in a docstring marking it
    excluded/unproven; no `required_special_drinks` in oracle or vectors. Native
    rejects requirement > 0 when progress is null or zero special drinks exist;
    owner oracle returns true.
  - Final-level ordering differs: owner checks min-level/allowed-levels/min-phase
    first and checks `+0x138` before/independent of final mode; native skips all
    of those in final mode. Four probe cases (`final_level_skips_min_level`,
    `_skips_phase`, `_skips_allowed_levels`, `_skips_required_flag`) show
    owner=false/native=true.
  - The owner's one committed final-level vector agrees because it only sets
    `has_final_level_flag=true` and `final_level_flag=1`, which both models reject.

## Changes

All files are new and additive; no owner files touched.

- `tools/rev/p06_agent39_probe.py` — PE parser (stdlib), 24 static anchors,
  reference models, Unicorn emulation/hooks for eligibility/helper/compare/
  ResultIndex ctor+eval; CLI `--exe`, `--emit`, `--check`, `--expect-json`, `--json`.
- `analysis/rev/p06_agent39_vectors.json` — 163 deterministic vectors
  (`soul_eligibility` 64, `compare_op` 64, `cond_result_index` 32,
  `cond_result_index_after_ctor` 2, `resultindex_ctor` 1), 86,622 bytes, SHA-256
  `61fee3f9db3bb07391f037634e627f6f2b6ffe1029f45650896c900266f10507`.
- `tools/rev/p06_agent39_owner_crosscheck.py` — owner file/hash checks, owner
  oracle/probe subprocess checks, owner eligibility replay on native Unicorn,
  12 oracle-vs-native probe cases, C06 address/source audit.
- `analysis/rev/p06_agent39_owner_crosscheck.json` — 21,395 bytes, SHA-256
  `dc4062410d7311a0394af40ce3473dfaa350e348d7ed875a4cbab70214117a43`.
- `tests/rev/test_p06_agent39.py` — 24 tests: committed artifact snapshots and
  semantics, reference-model agreement, live probe replay when exe+unicorn exist,
  optional `P06_OWNER_ROOT` crosscheck replay; owner files not required.
- `docs/rev/p06_agent39_closing_u04_resultindex.md` — recovered mechanics,
  confidence labels, evidence and blockers.
- `reports/helpers/p06-agent-39.md` — this report.

## Verification

Environment: Windows, Python 3.12.10, unicorn 2.1.4, capstone 5.0.7, pefile
2024.8.26, pytest 9.2.0, git 2.56.1.windows.2. Exe SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151,393,064
bytes), verified by probe on every run.

1. Probe check:
   `python tools\rev\p06_agent39_probe.py --check` →
   `anchors 24/24 passed`, `vectors 163/163 passed by_rule={"compare_op": 64,
   "cond_result_index": 32, "cond_result_index_after_ctor": 2,
   "resultindex_ctor": 1, "soul_eligibility": 64}`, `RESULT: PASS`.
   Initial run failed 8/163 vectors because the `0x1467ca450` cookie hook
   returned `RAX=0`, clobbering the helper's `EAX` return value; fixed the hook to
   preserve `RAX` (cookie check is a no-op on return value in this path), then
   163/163 passed.
2. Committed vectors determinism:
   `python tools\rev\p06_agent39_probe.py --emit analysis\rev\p06_agent39_vectors.json`
   → 86,622 bytes / SHA-256 above; then
   `python tools\rev\p06_agent39_probe.py --check --expect-json analysis\rev\p06_agent39_vectors.json`
   → `CHECK OK: analysis\rev\p06_agent39_vectors.json
   sha256=61fee3f9db3bb07391f037634e627f6f2b6ffe1029f45650896c900266f10507`.
3. Owner cross-check:
   `python tools\rev\p06_agent39_owner_crosscheck.py --owner-root
   C:\dgps4-a39\scratch\owner-wt --emit
   analysis\rev\p06_agent39_owner_crosscheck.json --expect-json
   analysis\rev\p06_agent39_owner_crosscheck.json` →
   `owner vectors ... sha256=e5abadb98f273a4c76db14ff39f97098d4cb7145640f2ec7d02a3bdec40d3ea4
   ok=True count=267`; `owner oracle --check: rc=0 ok=True`; `owner probe --check:
   rc=0 ok=True checks=128/128 failed=0`; `owner eligibility replay: 11/11 agree`;
   `oracle_vs_native disagreements: c02_required_drinks_no_progress,
   c02_required_drinks_progress_empty,final_level_skips_min_level,
   final_level_skips_phase,final_level_skips_allowed_levels,
   final_level_skips_required_flag`; `C06 audit: correct=0x14448f6f0
   in_probe=True docs_still_cite_0x144479600=True`; `CHECK OK`; `RESULT: PASS`
   (21,395 bytes / SHA-256 above).
4. Tests:
   `python -m pytest tests\rev\test_p06_agent39.py -q` →
   `23 passed, 1 skipped` (skip is optional owner replay without env).
   With `P06_OWNER_ROOT=C:\dgps4-a39\scratch\owner-wt`:
   `24 passed in 1.37s` (live probe replay + owner crosscheck replay both pass).
   Initial test run had 5 assertion mismatches (test expectations for C02+flag
   getter count, owner compare vector count, disagreement ordering, doc absent);
   corrected to observed/verified values, now all pass.
5. `git status`/delivery: only `p06_agent39_*`, `test_p06_agent39.py`,
   `docs/rev/p06_agent39_closing_u04_resultindex.md` and this report are added;
   no original exe/assets or secrets committed.

## Handoff / Next steps

- Merge/cherry-pick helper files additively onto p06 main integration; do not
  overwrite owner deliverables. Owner/integrator should fold the C02 rule,
  final-level ordering fix, corrected ctor `0x14448f6f0`, and the 6 divergence
  cases into the owner oracle/docs/vectors (currently only documented and
  reproduced here, not edited on the owner branch).
- Reconcile owner caveat IDs: docs call U17 ResultIndex ctor C03, report calls it
  C06; both cite wrong `0x144479600` while owner probe already has correct
  `0x14448f6f0`.
- If exact serialized property names are required, next probe is to correlate
  `soul+0x124` and `soul+0x198` against cooked `souls` reflection/usmap offsets;
  this slice proves behavior and structural layout only.
- Console/PS4 verification is console-PENDING (no Orbis/GNM hardware run); this
  slice is static disassembly + host Unicorn emulation + unit tests only.
