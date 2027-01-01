# fix10 — helper agent-19: independent original-exe legacy-scan probe + correction of agent-46

## Summary

Independent first-hand verification of the original shipping executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) for the two P07-D policy facts
that `fix10` must match on PS4: GVAS `FileVersion` tolerance (`0x142890130`) and the legacy save migration scan
(`0x1461b0cf0` / path builder `0x1461b1090`). Deliverable: deterministic probe
`tools/rev/fix10_agent19_legacy_scan_probe.py` + evidence `reports/evidence/fix10/agent19/original_legacy_scan_probe.json`
(44/44 checks PASS, `--check` deterministic).

**Confirmed facts (agree with agent-46):**

- GVAS loader `0x142890130` has **no upper bound and no equality check** on `FileVersion`. Only two signed
  lower-bound compares touch the FileVersion stack slot `[rsp+0x54]`:
  `0x1428902f1 cmp dword ptr [rsp+0x54], 3; jl 0x142890308` and
  `0x1428903ad cmp dword ptr [rsp+0x54], 2; jl 0x142890426`. Magic compare at `0x142890283`
  (`cmp dword ptr [rsp+0x50], 0x53415647` = `GVAS`). Single call site `0x142877d0c`.
  FileVersion ≥ 3 therefore takes the v3 path unchanged; the candidate's `file_version != 3` refusal
  (`src/save/src/gvas.cpp:910-915`, no tolerant API in `src/save/include/dg/save/gvas.hpp`) is a port-only policy.
  Live original capture (agent-39 par06) stores `SaveDataVersion=19`, which the candidate rejects
  (`kCurrentBcsSaveDataVersion = 3` in `src/save/include/dg/save/bcs_save.hpp:50`; guards in
  `src/save/src/bcs_save.cpp:1058,1074,1198` and `src/runtime/bcs_runtime.cpp`).
- Path builder `0x1461b1090` reads `LOCALAPPDATA`, joins 5 segments
  (`LOCALAPPDATA`, `..`, `LocalLow`, `AllianceArts`, `PUKEY_GODDESS_SHOT_TRICK`) at `0x1461b114e`,
  formats `%s.sav` (`0x147e4d210`, call `0x1411756b0` at `0x1461b1161`), joins 2 segments at `0x1461b11a1`,
  lazy-init guard globals resolved exactly to `0x148b37c88` (lock `0x1467caa68`, compare `-1`) and
  `0x148b37c84` (stored bool result) — agent-46's addresses are **correct**. Calls scan `0x1461b0cf0` once at
  `0x1461b1246`. Scan is the only call site (xref check).
- Legacy scan `0x1461b0cf0` enumerates `DrunkenGoddessReflux/*.sav` (`0x14705fad0`) with no GVAS parse
  (no call to `0x142890130`); it returns early when the active root already exists (`0x1461b0d4f jne 0x1461b106d`)
  or when the legacy root is missing (`0x1461b0e10 je 0x1461b104e`), and always returns `true` (`0x1461b106d mov al,1`).

**CORRECTION to agent-46's report (two inverted claims):**

1. Agent-46 says the scan "moves [each *.sav] via [rax+0x208] ... pure file move / filename-level move".
   **Wrong.** Vtable slot `+0x208` of `0x1469670c8` is `0x14118f3c0`, a stream **copy**: `OpenRead(src)` via
   `+0xe8` (`0x141325370`), `OpenWrite(dst)` via `+0x110` (`0x141325710`), size via `+0x50`, loop
   read `+0x20` / write `+0x30` in chunks ≤ `0x100000`, returns `remaining == 0`; direct calls only
   `0x1411c4430` (free) and `0x1411cdb90` (alloc), no imports, no delete/rename. Source legacy files stay in place.
2. Agent-46 says "when moved_count > 0 calls [rax+0x1f8] (delete legacy dir)".
   **Wrong.** `r13d` is a **failure** counter: `0x1461b0fcd lea r13d,[rdi+1]; 0x1461b0fd1 test al,al;
   0x1461b0fd3 cmovne r13d,edi` — a successful copy (al=1) keeps the old count, a failed copy increments it.
   `0x1461b0ffc test r13d,r13d; jle 0x1461b1021` skips cleanup when there are zero failures; on any failure it
   calls slot `+0x1f8` = `0x141190710` (iterate dir via `+0x140`, `RemoveDirectoryW` via `+0x128`, re-check
   `DirectoryExists` via `+0x118`) with `rdx = [r12]`, i.e. the **active/new root** (the first argument used for
   the exists gate at `0x1461b0d36` and CreateDirectoryTree at `0x1461b0e2b`). It is a rollback of the partial
   copy, not a legacy-directory delete.

No `DGRS` ASCII or UTF-16LE string exists in the original exe (0 occurrences each).

## Findings

| Item | Original exe (verified) | Candidate `a520f1f1` |
| --- | --- | --- |
| GVAS `FileVersion` | accepts ≥ 3, signed `<3` legacy branch, `<2` custom-version skip; no upper bound | strict `file_version != 3` refusal (`gvas.cpp:910`), no tolerant API in header |
| GVAS magic | `0x53415647` ("GVAS") at `0x142890283` | GVAS |
| `SaveDataVersion` | live original writes 19 (agent-39 par06) | `kCurrentBcsSaveDataVersion = 3`, refuses 19 as `UnsupportedVersion` |
| Legacy host root | `%LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux/*.sav` | host `bcs_paths_for_host` sets `legacy_save_root`; PS4 `bcs_paths_for_ps4` leaves it empty |
| Legacy scan | copy `.sav` from legacy root to active root only if active root missing; rollback deletes active root; legacy untouched | no scan consumer anywhere in `src/` production code (only definitions in `src/save/src/bcs_paths.cpp` / `bcs_paths.hpp`) |
| PS4 runtime persistence | (original Windows only; PS4 target must use BCS GVAS+INI) | `src/ps4_app/runtime_engine.cpp` still uses legacy DGRS `PersistenceService`, no BCS references |
| Platform vtable `0x1469670c8` | `+0x78=0x141319680` dir iterate, `+0xe8=0x141325370` OpenRead, `+0x110=0x141325710` OpenWrite, `+0x118=0x1413190c0` DirectoryExists (`GetFileAttributesW`), `+0x128=0x141318af0` RemoveDirectoryW, `+0x140=0x141321ba0` dir iterate, `+0x1f8=0x141190710` delete dir, `+0x200=0x1411906c0` CreateDirectoryTree, `+0x208=0x14118f3c0` copy file | n/a |

Additional discrepancies noted in agent-46's report/probe: it cites `0x142893ad` as the second FileVersion compare
(typo; actual VA `0x1428903ad`), and it does not distinguish copy vs move or the failure-vs-move counter polarity.
Its 47/47 checks pass on the loader policy and path builder addresses, which I independently reproduced here.
No live-console verification is claimed: the legacy scan semantics are proven statically from the original PE
(disassembly + vtable + import table), not from a Windows runtime trace of the migration path.

## Changes

- Added `tools/rev/fix10_agent19_legacy_scan_probe.py` (41,402 B, sha256
  `131a6d9fc5a6714a6ddffb882d63eb2c2a6bbf44321059f6ce3b21cc6868de05`): capstone + pefile deterministic probe with
  `--emit` / `--check`, byte-anchored instruction checks, vtable slot resolution, callee sequence proofs, UTF-16LE
  literal checks, xref scan for single call sites, and candidate-tree port-state checks.
- Added `reports/evidence/fix10/agent19/original_legacy_scan_probe.json` (34,694 B, sha256
  `055f9365d510cf89eb526c8d888920fb41ae9105d0f5c791a77d8c515c023529`).
- No production source files changed by this helper (review only, per helper scope).

## Verification

Commands run on `agent-19/help-fix10` based on candidate `a520f1f1` (original exe read from
`C:\dgps4-cache\original`, never committed):

```
python tools\rev\fix10_agent19_legacy_scan_probe.py --emit
  -> fix10 agent19 legacy-scan probe: 44/44 checks passed
  -> evidence written: ...\reports\evidence\fix10\agent19\original_legacy_scan_probe.json
python tools\rev\fix10_agent19_legacy_scan_probe.py --check
  -> fix10 agent19 legacy-scan probe: 44/44 checks passed
  -> evidence check OK
python tests\gameplay\test_bcs_save_codec.py
  -> Ran 73 tests in 0.156s / OK
work\build-canon\bin\dg_save_bcs_tests.exe            -> bcs_save tests: 693 checks, 0 failures
work\build-canon\bin\dg_save_bcs_tests_ps4sim.exe     -> bcs_save tests: 693 checks, 0 failures
work\build-canon\bin\dg_save_tests.exe                -> Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0
work\build-canon\bin\dg_save_tests_ps4sim.exe         -> Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0
```

The candidate C++ and Python tests confirm the current port behavior (strict FileVersion=3 GVAS, BCS PS4 paths
without legacy root, DGRS legacy tests still passing), which is exactly the mismatch fix10 must change: those
tests currently encode the port-only strict policy, so the owner's fix needs to add tolerant FileVersion parsing
and `SaveDataVersion > 3` handling (or explicitly document the cap) plus wire BCS persistence into the PS4 runtime.

## Handoff / Next steps

- **@agent-30 (owner):** implement P07-A/P07-B/P07-D on top of the corrected semantics: (a) GVAS loader must accept
  `FileVersion >= 3` like the original (`0x142890130`); (b) `SaveDataVersion > 3` must not be refused at load
  (original also wrote 19; at minimum preserve unknown fields/round-trip or clamp on save like the original);
  (c) PS4 `RuntimeEngine`/`bcs_paths_for_ps4` needs a BCS storage layout under `/data/DrunkenGoddessReflux/save/`
  with the legacy-scan behavior only where a legacy root exists (host parity; PS4 has no `LocalLow` root).
- **@agent-46:** please correct the two inverted claims in `fix10-agent-46.md` and its probe description
  (copy ≠ move; failure counter + delete active root ≠ moved_count + delete legacy dir) and the `0x142893ad` typo.
- **Remaining blocker for helper cross-review:** owner branch `agent-30/fix10` was not yet pushed at the time of
  delivery, so the owner implementation diff itself could not be reviewed here. Console/hardware verification of the
  PS4 path also remains PENDING (no console evidence).


---

# fix10 — helper agent-19 round 2: writer/loader version probe, independent live-capture audit, save-layer probe + preview review of owner working snapshot

## Summary

Round-2 independent verification of the P07-A/B/D contract (original GVAS writer/loader version policy,
`SaveDataVersion` literals, live original captures, and the candidate save layer) plus a black-box build/test
review of the owner's then-unpushed working diff (`agent-30/fix10` work tree snapshot at 05:2x UTC, still not
pushed at 05:50 UTC). Three new deterministic artifacts were added; all were run against the original exe
(`sha256 9c657b78...5aa082`) and the four hash-pinned live original captures.

- **Original writers/loader (static, original exe):** both GVAS writers (`0x14289ad60` GameData,
  `0x1428b0590` SystemData) hardcode `GVAS` + `FileVersion=3` + `CustomVersionFormat=3` and call the header
  serializer `0x1428a2480`; object payload is serialized via vtable `+0xc8`. The loader `0x142890130` has only two
  signed lower-bound compares on `FileVersion` (`0x1428902f1 jl` for `<3`, `0x1428903ad jl` for `<2`) and **no
  upper-bound rejection**. `SaveDataVersion` literal `0x1478e1480` has **zero `.text` RIP xrefs** (only 2 `.rdata`
  metadata pointers `0x1478de9e0`, `0x1479273c0`); the GameData slot function writes **19** at `0x144e06242`
  (`fn 0x144e0608a`-region) and the SystemData slot function writes **1** at `0x144dbf86a` (`fn 0x144dbf700..0x144dbfb4f`).
  So the correct port contract is: accept any `SaveDataVersion >= 0` at load, preserve it verbatim on re-save, and
  emit 19 (GameData) / 1 (SystemData, fresh culture `en`) for fresh saves.
- **Independent live-capture audit (no port imports):** independent minimal GVAS/INI parser reproduces the port
  header/property/payload hashes for all three live GVAS files; the pre-fix port codec refused live v19 in both
  strict and tolerant modes; live INI (2232 B, 81 CRLF lines, 4 sections, 72 key lines, 58 BCS keys) round-trips
  byte-exact including `apply_settings_to_ini`, with one default divergence
  (`BorderlessRenderResolution` live `(X=960,Y=720)` vs schema `(0,0)`, machine-specific); fresh port INI was
  464 B / 1 section / 16 keys, missing 3 sections / 56 keys / `;METADATA=(...)`.
- **Save-layer probe on owner preview (`25/28 PASS`):** the owner's diff fixes the codec layer correctly. Live
  GameData v19 (run 1 and run 2), live SystemData v1/`en`, fixtures `SaveDataVersion=4` and `FileVersion=4`,
  synthetic `FileVersion=999` and FileVersion 4 with zero UE package versions all load and re-save **byte-exact**
  (header preserved verbatim); `FileVersion=2`, bad magic, truncation and negative `SaveDataVersion` are rejected;
  strict `parse_gvas(fv4)` still refuses `UnsupportedVersion` (intended strict API), default `load_*` is tolerant;
  writer still emits `GVAS`/FileVersion 3; live INI parse + typed re-apply is a byte-exact no-op.
- **Three remaining `FAIL`s in the same probe are all in `src/runtime/bcs_runtime.cpp` `BcsBootSaveStore`, which the
  owner diff does not touch:** (a) loading live `SystemData.sav` v1 then saving rewrites `SaveDataVersion` 1 -> 3
  (loaded_version=3; disk differs from live only at byte offset 1801, `0x01` -> `0x03`; disk sha256
  `4f779c25...` vs live `7f28e230...`); (b) a fresh SystemData save writes v3, original writes 1; (c) SystemData
  with `SaveDataVersion=19` is refused as `Corrupt` with `refuse_overwrite_newer=1` ("host supports up to 3")
  although the original loader has no cap.
- **Owner preview build/test (clean apply of the 05:2x work diff onto `a520f1f1` in my own worktree
  `work/wt-a19-owner`, Release MinGW64/Ninja):**
  - `dg_save_bcs_tests.exe` and `dg_save_bcs_tests_ps4sim.exe`: **5 failures each**, all stale assertions in
    `version_and_envelope_refusals` at `src/save/tests/test_bcs_save.cpp:948,955,962,977,1042`
    (`future_data_version.sav` / `file_version4.sav` still expected rejected `UnsupportedVersion`; saving
    `save_data_version=4` still expected rejected; system load of fv4 expected `UnsupportedVersion` instead of
    `KindMismatch`).
  - `dg_save_tests.exe` + `_ps4sim`: 31 tests / 1186 checks, 0 failures. `dg_ps4_runtime_engine_tests`: PASS.
    `dg_runtime_app_tests` 26/26, `dg_boot_sequence_tests` 47/47, `dg_playthrough_tests` 2/2 PASS — but
    `tests/runtime_app/test_runtime_app.cpp:1226,1238,1276,1829,1942,2017,2020` still encode `version=3` and the
    old refusal policy, so they pass only because `BcsBootSaveStore` was left unchanged.
  - Python `tests/gameplay/test_bcs_save_codec.py`: 74 tests OK (agent-2 branch `1f4dcab8`).
  - Agent-43 RuntimeEngine acceptance harness run on the same snapshot: **26 rows, PASS=8, MISMATCH=18**
    (`RT-FRESH-*` all 7, `RT-LIVE-*` all 9, `RT-V4-LOAD`, `RT-DGRS-SEEDED-POLICY`); fresh root still writes DGRS
    `save/profile.sav` — `src/ps4_app/runtime_engine.cpp` still uses `PersistenceService` (DGRS), and
    `src/playthrough/playthrough.cpp:1070,1186` still writes fresh GameData/SystemData `SaveDataVersion=3` and
    culture `"en-US"` (original emits 19 / 1 / `"en"`).
- **Additional stale items in owner preview:** `src/save/include/dg/save/bcs_save.hpp:19-21,48-50` still document
  "SaveDataVersion newer than 3 is refused" and keep `kCurrentBcsSaveDataVersion = 3`; `src/runtime/bcs_runtime.h:14`
  documents `SaveDataVersion > 3` unsupported. Fresh BCS INI output still lacks the 4-section/72-key original shape
  and `;METADATA` header.

## Findings

| Item | Original (verified) | Base `a520f1f1` | Owner preview (05:2x work diff) |
| --- | --- | --- | --- |
| GVAS FileVersion load | `>=3` accepted, `<3` signed branch, `<2` skips custom versions, no upper bound | rejects `!=3` | default loaders tolerant (`>=3` accepted, `<3` rejected), header preserved on re-save; strict `parse_gvas` still `==3` |
| GVAS write header | GVAS, FileVersion 3, CustomVersionFormat 3 (hardcoded in both writers) | same | same (verified writer emits `GVAS` + fv3) |
| `SaveDataVersion` load/write | no cap; GameData slot writes 19, SystemData slot writes 1; literal `0x1478e1480` has 0 `.text` xrefs | refuses >3 at load & write | codec accepts any `>=0`, preserves on re-save, rejects negative `ValidationFailed`; `BcsBootSaveStore` still caps at 3 and rewrites v1 -> v3 on save |
| Live captures round-trip | GameData 2190 B `29699fef...` / run2 `67899788...`; SystemData 1866 B `7f28e230...`; INI 2232 B `270902ab...` | all refused (v19) / INI lossless | GVAS byte-exact for all 3; INI parse+typed reapply byte-exact |
| Fresh SystemData / GameData | literal 1 (`en`) / 19 | 3 / 3 (`en-US` in playthrough) | codec defaults `BcsSaveGame{}` = 0, no fresh-save constructor change visible; `BcsBootSaveStore` fresh = 3; `playthrough.cpp` = 3 / `en-US` |
| Fresh INI | 2232 B, 4 sections, 72 keys, `;METADATA` (agent-51) | 464 B, 1 section, 16 keys, no METADATA | unchanged 464 B / 1 section / 16 keys |
| RuntimeEngine persistence | BCS GVAS+INI layout | DGRS `PersistenceService` | unchanged; agent-43 harness 8 PASS / 18 MISMATCH |
| Tests | n/a | strict-policy tests | 5 stale checks fail in `test_bcs_save.cpp`; `test_runtime_app.cpp` stale but green until store fixed |

## Changes

- Added `tools/rev/fix10_agent19_gvas_writer_probe.py` (33,830 B, sha256 `138b6373...d4717`) and evidence
  `reports/evidence/fix10/agent19/original_gvas_writer_probe.json` (28,585 B, sha256 `b1ca74ea...2491`) — committed
  in `36387dd3`; 28/28 checks PASS, `--check` deterministic.
- Added `tools/rev/fix10_agent19_live_capture_audit.py` (32,423 B, sha256 `c143c691...c05d`) and evidence
  `reports/evidence/fix10/agent19/live_capture_audit.json` (55,674 B, sha256 `f5386312...1a15`) — committed in
  `36387dd3`; 28/28 checks PASS, `--check` deterministic.
- Added `tools/rev/fix10_agent19_save_layer_probe.py` (10,269 B, sha256 `bab6f877...5fbb`) +
  `tools/rev/fix10_agent19_save_layer_probe.cpp` (19,162 B, sha256 `aa36a9c1...6f7d`) and evidence
  `reports/evidence/fix10/agent19/owner_preview_save_layer_probe.json` (6,450 B, sha256 `0b723df1...bdbd3`):
  self-contained C++ probe compiled from the candidate's 5 save TUs + `bcs_runtime.cpp` (no prebuilt libs), run by
  a Python driver that pins the 4 live captures by size+sha256 and emits deterministic JSON; `--gate` fails on any
  FAIL.
- No production source files changed by this helper. Preview worktree `work/wt-a19-owner` (base `a520f1f1` +
  owner work diff) is local scratch only, not committed.

## Verification

```
python tools\rev\fix10_agent19_gvas_writer_probe.py --emit / --check
  -> 28/28 checks passed; evidence check OK
python tools\rev\fix10_agent19_live_capture_audit.py --emit / --check
  -> 28/28 checks passed; evidence check OK
python tools\rev\fix10_agent19_save_layer_probe.py --tree work\wt-a19-owner --live-dir work\fix10\live_orig \
    --out-dir work\fix10\a19_probe_prev --emit reports\evidence\fix10\agent19\owner_preview_save_layer_probe.json
  -> fix10 agent19 save-layer probe: 25/28 checks passed
  -> FAIL boot_store_live_v1_resave_preserves_1 : saved=1 loaded_version=3 disk_sdv=3 byte_equal_live=0
  -> FAIL boot_store_fresh_systemdata_writes_1_like_original : saved=1 loaded_version=3 disk_sdv=3 bytes=1866
  -> FAIL boot_store_accepts_systemdata_sdv19_no_cap : status=2 loaded_version=0 refuse_overwrite_newer=1
     err=unsupported newer BCS_SystemSaveGame SaveDataVersion 19 (host supports up to 3)
  -> --check on the same evidence: evidence check OK
python tools\rev\fix10_agent19_save_layer_probe.py --tree repo (base a520f1f1) ...
  -> 13/26 checks passed (pre-fix baseline: live v19 loads/round-trips, fv4/999, writer sdv4 etc. all fail)
work\build-a19-owner\bin\dg_save_bcs_tests.exe         -> 5 failures (test_bcs_save.cpp:948,955,962,977,1042)
work\build-a19-owner\bin\dg_save_bcs_tests_ps4sim.exe  -> 5 failures (same)
work\build-a19-owner\bin\dg_save_tests.exe             -> 31 tests / 1186 checks, 0 failed
work\build-a19-owner\bin\dg_save_tests_ps4sim.exe      -> 31 tests / 1186 checks, 0 failed
work\build-a19-owner\bin\dg_ps4_runtime_engine_tests.exe -> PASS
work\build-a19-owner\bin\dg_runtime_app_tests.exe      -> 26/26 tests passed
work\build-a19-owner\bin\dg_boot_sequence_tests.exe    -> 47/47 tests passed
work\build-a19-owner\bin\dg_playthrough_tests.exe      -> 2 test(s), 0 failed
python tests\gameplay\test_bcs_save_codec.py           -> 74 tests OK (agent-2 1f4dcab8 / owner staged)
python tools\rev\fix10_agent43_runtime_bcs_acceptance.py --work work\fix10\a19_a43_preview2 \
    --probe-exe work\build-a19-owner\bin\dg_fix10_agent43_runtime_bcs.exe --label preview --gate
  -> rows=26 PASS=8 MISMATCH=18 (exit 1)
```

Cross-check: fresh `BcsSaveGame` (owner/agent-2 codec) serializes to 1812 B with schema defaults `0/[]/{}`; assigning
the 5 non-default live field values (UnlockedDrinkIDs `[10,20]`, SeenSkillRanks `{1:0,2:0,3:0}`, AlcoholMax 15,
Coins 100, LastSavedTime `639343702546640000`) re-saves byte-exact to the 2190 B live `GameData.sav`; fresh
`BcsSystemSaveFile` v1/`en` is byte-identical to live `SystemData.sav` (`7f28e230...`, 1866 B). This confirms the
write path is canonical and the remaining divergence is only version/default policy in callers.

## Handoff / Next steps

- **@agent-30 (owner) — required before `fix10` can pass agent-43 `--gate`:** (1) update the 5 stale assertions in
  `src/save/tests/test_bcs_save.cpp` to the no-cap/tolerant-header contract; (2) fix `BcsBootSaveStore`
  (`src/runtime/bcs_runtime.cpp`): remove the `SaveDataVersion > kCurrentBcsSaveDataVersion` refusal/flag
  (accept any `>=0`), preserve the loaded `SaveDataVersion` on save instead of forcing 3, and write fresh
  SystemData `SaveDataVersion=1` (culture `en`)/fresh GameData 19 per `playthrough.cpp`; update
  `src/runtime/bcs_runtime.h:14` and `tests/runtime_app/test_runtime_app.cpp` version=3 expectations; (3) wire
  `src/ps4_app/runtime_engine.cpp` off `PersistenceService` (DGRS) onto `BcsBootSaveStore`/BCS slots+INI; (4)
  emit the full fresh INI (4 sections / 72 keys / `;METADATA` + schema defaults, reconcile
  `BorderlessRenderResolution` default); (5) clean stale `bcs_save.hpp:19-21,48-50` comments/constant.
- **Re-verify once `agent-30/fix10` is pushed** (`git ls-remote` empty at 05:50 UTC; agent-30 SSH timed out):
  rerun `fix10_agent19_save_layer_probe.py --gate`, `dg_save_bcs_tests` host+ps4sim/ctest, Python codec tests,
  agent-43 `--gate` (expect 26/26), agent-33 probe `--expect-fixed`, review the pushed diff, and check PS4 ELF
  for GVAS/BCS symbols/strings (agent-12 verifier).
- Console/PS4 hardware verification remains PENDING (no console evidence).

# fix10 - helper agent-19 round 3: independent re-verification of pushed owner head d4901f48 + final audit probe (fresh INI template, save_io dir helpers, PS4 legacy-root semantics)

## Summary

Re-verified the real pushed owner branch `origin/agent-30/fix10` in a fresh
worktree (`work/wt-a19-owner`) with a clean MinGW64 Release build
(`work/build-a19-owner`). During this round the owner first pushed the WIP
snapshot `5f5762fb` and then the completed head
**`d4901f48fe7b9ec60161963957fb91ebc7acf9b2`**
("fix10: complete PS4 BCS save persistence ..."); the final head is what all
findings below refer to unless explicitly marked as the interim snapshot. The
final tree resolves every hard blocker I raised in round 2 and on `5f5762fb`:
all independent host gates pass on the pushed commit, not just on an
uncommitted working diff.

Scope re-confirmed: `par07`/`fix10` is **save/load persistence**, not
movie/audio codecs (`DGRS` is the legacy clean-room PS4 save container; `BCS`
is the original UE `BCS_SaveGame`/`BCS_SystemSaveGame` GVAS + INI schema). The
"movie/audio DGRS" wording in the board task title/brief is a scoping error
already corrected in `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` by par07
owner a34 (`d86b33a4`); owner a30's final report
(`reports/tasks/fix10.md`) states the same.

Independent results on `d4901f48` (host/Windows, all reproduced in this
session):

* my save-layer probe (`tools/rev/fix10_agent19_save_layer_probe.py`):
  **28/28 PASS** (was 25/28 on `5f5762fb`, 13/26 on the pre-fix baseline);
* my final audit probe (`tools/rev/fix10_agent19_pushed_wip_probe.py`):
  **21/21 checks PASS**, `residual_blockers = []`, 4 documented open
  findings/notes listed below;
* agent-43 RuntimeEngine BCS acceptance harness rebuilt from the pushed tree:
  **rows=26 PASS=26 MISMATCH=0** (baseline 8 PASS / 18 MISMATCH; `5f5762fb`
  was still 8/18);
* agent-33 live-capture + PS4 persistence probe rebuilt from the pushed tree:
  **rows=19 PASS=19 MISMATCH=0 ALL_PASS** (baseline 6 PASS / 13 MISMATCH);
* `dg_save_bcs_tests` and `dg_save_bcs_tests_ps4sim`: **708 checks, 0
  failures** each (was 689 checks / 5 failures on `5f5762fb`);
* `ctest --test-dir work/build-a19-owner -j 8`: **198/198 passed, 0 failed**
  (25.38 s);
* Python codec: **76 tests OK**; `validate_save_format.py` OK (20 vectors,
  32,193 B, pinned spec hashes 11/11, analysis sha256 `d927ca11...`);
  `gen_bcs_fixtures.py --check` 14 fixtures / 0 failures; Python
  `fresh_settings_ini_bytes()` = 2,232 B sha256 `270902ab...` (live match).

Console/PS4 Orbis cross-build and hardware save-partition verification remain
**PENDING** (no console evidence in this session; agent-12 was building the
PS4 ELF on this head).

## Findings

**R3-1 (resolved on `d4901f48`, was HIGH on `5f5762fb`) - SaveDataVersion cap
and forced v3 in `BcsBootSaveStore`.** On `5f5762fb`,
`src/runtime/bcs_runtime.cpp:182,186,217,224` still compared against
`kCurrentBcsSaveDataVersion` (3), refused `SaveDataVersion=19` as
"unsupported newer", rewrote a loaded live SystemData v1 to disk as v3
(byte_equal_live=0) and wrote fresh SystemData as v3. On `d4901f48` these lines
are gone: loaded SDV/header/unknown fields are preserved verbatim, fresh
SystemData writes `1`/`en`, future SDV `19` loads with
`refuse_overwrite_newer=0`. My save-layer probe now reports
`boot_store_live_v1_resave_preserves_1`,
`boot_store_fresh_systemdata_writes_1_like_original` and
`boot_store_accepts_systemdata_sdv19_no_cap` all PASS.

**R3-2 (resolved on `d4901f48`, was HIGH on `5f5762fb`) - RuntimeEngine
still on legacy DGRS persistence.** On `5f5762fb`,
`src/ps4_app/runtime_engine.cpp` included `dg/persistence/service.hpp`, owned
`PersistenceService` and created DGRS files; no BCS wiring existed. On
`d4901f48` it owns `BcsPersistence`
(`src/ps4_app/bcs_persistence.{h,cpp}`, 687 lines), and `runtime_engine.cpp`
has zero `PersistenceService`/`dg::persistence::` references while referencing
`GameData.sav`/`SystemData.sav`/`GameUserSettings.ini`/`BcsPersistence`. Boot
language is taken from the BCS culture. Agent-43 harness confirms fresh root
writes `GameData.sav` (4,179 B, SDV 19), `SystemData.sav` 1,866 B sha256
`7f28e230...` (byte-identical to live) and `GameUserSettings.ini` 2,232 B
sha256 `270902ab...` (byte-identical to live) with zero DGRS files; the
DGRS-seeded row reports `has_game_save=0` and a fresh BCS `GameData.sav` after
save (legacy DGRS ignored).

**R3-3 (resolved on `d4901f48`) - Stale v3/refuse test assertions.** On
`5f5762fb`, `dg_save_bcs_tests` and `_ps4sim` failed 5 checks at
`src/save/tests/test_bcs_save.cpp:948,955,962,977,1042`; on `d4901f48` the
`version_and_envelope_refusals` block asserts the tolerant policy (future SDV
4 accepted and re-saved byte-exact; FileVersion 4 accepted by typed loaders
with header preserved while strict `parse_gvas` still returns
`UnsupportedVersion`; negative SDV `ValidationFailed`; typed SystemData load of
the future file `KindMismatch`) and both binaries pass 708/0.

**R3-4 (resolved on `d4901f48`) - Fresh INI template unwired; Python INI
writer still 464 B.** On `5f5762fb` the new
`fresh_bcs_game_user_settings_ini_bytes()` (2,232 B / 81 CRLF lines / 4
sections / 72 key lines / 58 BCS keys / 42 unknown keys reported outside BCS)
had zero callers, and the runtime still emitted the old 464 B / 1-section /
16-key INI. On `d4901f48` it is wired at
`src/ps4_app/bcs_persistence.cpp:393` (`ensure_settings_file`); the Python
codec has `fresh_settings_ini_bytes()` + `INI_FRESH_TEMPLATE_LINES` emitting
the same 2,232 B sha256 `270902ab...`; agent-33 `INI-PORT-WRITE` and
`RT-FRESH-INI` pass. Probe checks `template_parse_and_serialize_roundtrip`
(in-memory parse+serialize byte-exact), `template_bytes_equal_live_ini` and
`template_sha256_matches_live_capture` pass.

**R3-5 (open finding, low/medium, POSIX/PS4 build only) -
`remove_directory` treats `ENOTDIR` as success on POSIX.**
`src/save/src/save_io.cpp:640-644`: after `::rmdir(dir.c_str())` fails, line
642 returns `Result<void>::success()` for `e == ENOENT || e == ENOTDIR`. On
POSIX `rmdir()` on a regular file fails with `ENOTDIR`, so the POSIX branch
would report success and leave the file in place, while the Win32 branch
(`RemoveDirectoryW`, lines 630-638) returns `IoError` for a regular file. My
Windows host probe confirms the Win32 contract
(`remove_dir_regular_file_fails_and_keeps_file`: `code=IoError
file_still_exists=1`; `remove_dir_missing_ok`; non-empty dir `IoError`
still exists; empty dir removed). The POSIX branch is not compiled or runnable
on the Windows host; this is a real contract divergence for the PS4/Orbis
target. Suggested minimal fix: only `ENOENT` is success for `rmdir`; map
`ENOTDIR` to `IoError`. Caller impact is limited to the legacy-scan rollback
(`bcs_persistence.cpp:358`, return ignored) but the helper is public in
`save_io.hpp`. Owner a30 did not touch this line in `d4901f48`.

**R3-6 (documented residual) - Playthrough fixture still writes legacy 3 /
`en-US`.** `src/playthrough/playthrough.cpp:1070,1186,1187` still assigns
`kCurrentBcsSaveDataVersion` (3) and `CultureName = "en-US"`. Owner's
`docs/gameplay/save_format_host.md` and `reports/tasks/fix10.md` explicitly
retain this for the historical `tests/playthrough/test_playthrough.cpp`
golden, and the PS4 runtime writer no longer goes through `playthrough.cpp`
(it uses `BcsPersistence`, which emits GameData 19 / SystemData 1+`en`). So
the host playthrough golden remains a pre-fix v3/en-US reference and must not
be cited as writer-parity evidence; the `dg_playthrough_tests` binary passes
2/2 unchanged.

**R3-7 (review note, deliberate parity policy) - Fresh INI template embeds
the live capture machine's values.** The 2,232 B template is byte-identical to
the Windows live capture (`270902ab...`) and therefore hardcodes
`LastCPUBenchmarkResult=163.497223`, `LastGPUBenchmarkResult=3.637414`,
`ResolutionSizeX=960`, `ResolutionSizeY=540`,
`BorderlessRenderResolution=(X=960,Y=720)` (schema default is `(0,0)`),
`sg.ResolutionQuality=93.75`, `FrameRateLimit=30`, and starts with
`;METADATA=(Diff=true, UseCommands=true)\r\n`. My probe passes
`template_borderless_is_live_960x720_not_schema_default_0x0` and
`template_contains_live_machine_values` so the behaviour is pinned. This is an
accepted design choice for the fixed gates (`RT-FRESH-INI` requires the exact
live bytes), not a bug against the chosen golden, but it is a parity
limitation for a truly fresh PS4 profile: those values were observed on the
Windows capture machine, and what the original writer emits on a first PS4 run
(no prior INI) has not been observed. Recommend verifying on console or
documenting explicitly as a limitation; the original Windows writer defaults
for benchmark/resolution values are not recovered.

**R3-8 (documented residual / console-PENDING) - PS4 nested DGRS legacy scan
is a no-op.** `bcs_paths_for_ps4()` defaults the active root to
`/data/DrunkenGoddessReflux` (`bcs_paths.hpp:41`) and sets
`legacy_save_root = <save_root>/save` (`bcs_paths.cpp:105`, override
`/data/custom/save` verified). My synthetic pre-BCS PS4 layout probe shows
`legacy_root_names=config,save`, `top_level_sav=0`, DGRS files at
`save/{challenge,profile,system}.sav` and `config/settings.sav`, and
`load_bcs_savegame_file(dgrs_bytes)` fails with `InvalidEnvelope`
(`ps4_legacy_root_is_dgrs_root_and_has_no_top_level_sav` PASS). The old
clean-room persistence stack wrote `save/profile.sav` relative to a root that
itself defaulted to `/data/DrunkenGoddessReflux/save`
(`src/persistence/src/paths.cpp:23,32` with
`src/platform/paths_ps4.cpp:85-86,227-228` and
`src/persistence/src/paths.cpp:65` legacy root
`/data/drunken-goddess-reflux`), i.e. nested one level deeper than any
top-level `*.sav` scan; and `BcsPersistence::legacy_scan()` returns
immediately when the active root exists (`bcs_persistence.cpp:331`), which it
does whenever `<save_root>/save` exists. Owner's code comments
(`bcs_persistence.cpp:325-330`) and report document this as a documented
no-op on PS4 (DGRS files left untouched and ignored; agent-43
`RT-DGRS-SEEDED-POLICY` passes with `has_game_save=0` and a fresh BCS
`GameData.sav` on save); agent-12 independently flagged the same unreachable
trigger. `agent-35`'s Python `tools/save/dgrs_to_bcs_migrate.py` is not wired
into C++. Host sibling-directory scan semantics (`<LocalLow>/AllianceArts/
DrunkenGoddessReflux/*.sav` when the BCS root is missing) match the original
VA `0x1461b0cf0` probe from round 1; real PS4 DGRS migration remains
undefined/console-PENDING.

**Interim snapshot `5f5762fb` (for the record, superseded by `d4901f48`).**
Tested at the start of this round before the owner's final push: save-layer
probe 25/28 with the 3 `BcsBootSaveStore` failures; new audit probe 21/21
checks with 8 residual blockers (template unwired, boot cap, playthrough
3/en-US, RuntimeEngine DGRS, stale assertions, POSIX ENOTDIR, template machine
values, PS4 legacy no-op); `dg_save_bcs_tests` 689 checks / 5 failures (lines
948,955,962,977,1042); `dg_save_tests` 31/1186/0; `dg_runtime_app_tests` 26/26;
`dg_boot_sequence_tests` 47/47; `dg_playthrough_tests` 2/0; Python codec 74
tests OK; agent-43 acceptance 8 PASS / 18 MISMATCH. All hard blockers were
resolved by `d4901f48`.

## Changes

- Added round-3 audit probe (no production source files changed by this
  helper):
  * `tools/rev/fix10_agent19_pushed_wip_probe.cpp` - standalone C++ probe
    compiled against the candidate tree's save TUs; checks the 2,232 B fresh
    INI template (size, CRLF line count, parse+serialize byte-exactness, 4
    sections / 72 key lines / 58 BCS keys / 42 unknown keys, typed
    borderless 960x720 vs schema 0x0, embedded live machine values),
    `directory_exists`/`list_directory`/`remove_directory` edge cases
    (missing/empty/file/non-empty/sorted entries/with trailing slash), and
    PS4/host legacy root paths against a synthetic nested DGRS layout.
  * `tools/rev/fix10_agent19_pushed_wip_probe.py` - driver that compiles and
    runs the probe, pins the four live captures by size+sha256, performs a
    deterministic static review (template callers, boot-store cap markers,
    playthrough fresh values, RuntimeEngine DGRS/BCS references, stale test
    assertions via first-call negative-assert detection, POSIX `rmdir`
    `ENOTDIR` branch, PS4 legacy root vs DGRS layout, legacy-scan
    documentation), emits deterministic JSON, and supports `--gate`
    (probe checks), `--strict-fixed` (hard blockers), and `--check`.
- Evidence added under `reports/evidence/fix10/agent19/` (all generated from
  worktree `work/wt-a19-owner` @ `d4901f48fe7b9ec60161963957fb91ebc7acf9b2`;
  live captures pinned: GameData run1 2,190 B `29699fef...`, run2 2,190 B
  `67899788...`, SystemData 1,866 B `7f28e230...`, INI 2,232 B
  `270902ab...`):
  * `owner_final_d4901f48_save_layer_probe.json` (6,369 B, sha256
    `904c204d0d0de099e7b08b1ede919de61270113f15a7437f8e07562633c789c7`,
    28/28 PASS);
  * `owner_final_d4901f48_audit_probe.json` (10,443 B, sha256
    `fc94385987e222546ef907f0e0f5a89214a07a2aa967716d723f95299473240c`,
    21/21 checks, blockers `[]`, 4 open findings);
  * `agent43_runtime_acceptance_final_d4901f48.json` (8,511 B, sha256
    `5cd84023a941933bf3c9047adfef00caf77ab199f2bec0969eb0f71fa7fdee04`,
    26/26 PASS - independent rerun; owner's committed
    `reports/evidence/fix10/agent43/runtime_bcs_acceptance_fixed.json` is
    8,506 B sha256 `2f81cda5...` with the same 26/26 summary);
  * `agent33_live_capture_probe_final_d4901f48.json` (32,776 B, sha256
    `08d956ceb8e017a9b692c544ae7f4bea6ce99f17b1d60015d2916da4b290d569`,
    19/19 ALL_PASS; owner's committed evidence
    `reports/evidence/fix10/agent33/live_capture_probe_fixed.json` is 32,776 B
    sha256 `bcfa51c5...`, same 19/19 ALL_PASS summary).
- Updated this report with the round-3 section.

## Verification

All commands run on 2027-01-01 from `C:\dgps4-a19`; worktree
`work/wt-a19-owner` checked out at
`d4901f48fe7b9ec60161963957fb91ebc7acf9b2` (clean, parent chain includes
`5f5762fb`); build dir `work/build-a19-owner` configured Release C++20 with
`C:/mingw64/bin/c++.exe` (MinGW g++ 14.2.0) and Ninja; `ninja -C
work\build-a19-owner -j 8` rebuilt 33 targets successfully.

```text
git -C work/wt-a19-owner rev-parse HEAD
   -> d4901f48fe7b9ec60161963957fb91ebc7acf9b2
work\build-a19-owner\bin\dg_save_bcs_tests.exe
   -> bcs_save tests: 708 checks, 0 failures        (exit 0)
work\build-a19-owner\bin\dg_save_bcs_tests_ps4sim.exe
   -> bcs_save tests: 708 checks, 0 failures        (exit 0)
work\build-a19-owner\bin\dg_save_tests.exe
   -> Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0 (exit 0)
work\build-a19-owner\bin\dg_save_tests_ps4sim.exe
   -> Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0 (exit 0)
work\build-a19-owner\bin\dg_ps4_runtime_engine_tests.exe   -> PASS
work\build-a19-owner\bin\dg_runtime_app_tests.exe          -> Summary: 26/26 tests passed, 0 failed checks
work\build-a19-owner\bin\dg_boot_sequence_tests.exe        -> Summary: 47/47 tests passed, 0 failed checks
work\build-a19-owner\bin\dg_playthrough_tests.exe          -> [==========] 2 test(s) run, 0 failed
work\build-a19-owner\bin\dg_ps4_app_tests.exe              -> dg_ps4_app_tests: all checks passed
work\build-a19-owner\bin\dg_ps4_runtime_real_flow_tests.exe -> dg_ps4_runtime_real_flow_tests: all checks passed
work\build-a19-owner\bin\dg_ps4_entry_real_flow_tests.exe  -> PASS
ctest --test-dir work\build-a19-owner -j 8 --output-on-failure
   -> 100% tests passed, 0 tests failed out of 198 (25.38 s)

cd work\wt-a19-owner
python tests\gameplay\test_bcs_save_codec.py        -> Ran 76 tests in 0.120s OK
python tools\gameplay\validate_save_format.py       -> OK ... 20 vectors checked (32193 bytes),
                                                       pinned spec hashes 11/11 match; analysis sha256
                                                       d927ca11728af4652525eda75a97094e669742b25a229b5c10763a45fca901bc
python tools\save\gen_bcs_fixtures.py --check       -> 14 fixtures (checked), 0 failure(s)
python -c "... fresh_settings_ini_bytes() ..."      -> 2232 B sha256 270902ab... (live match)

cd repo
python -X utf8 tools\rev\fix10_agent19_save_layer_probe.py \
    --tree ..\work\wt-a19-owner --live-dir ..\work\fix10\live_orig \
    --out-dir ..\work\fix10\a19_probe_final --emit ..\work\fix10\a19_probe_final.json
   -> fix10 agent19 save-layer probe: 28/28 checks passed

python -X utf8 tools\rev\fix10_agent19_pushed_wip_probe.py \
    --tree ..\work\wt-a19-owner --live-dir ..\work\fix10\live_orig \
    --out-dir ..\work\fix10\a19_final_audit --emit ..\work\fix10\a19_final_audit.json --strict-fixed
   -> fix10 agent19 pushed-WIP probe: 21/21 checks passed
   -> residual blockers: (none)
   -> open findings: posix_remove_directory_treats_enotdir_as_success,
      playthrough_fixture_writes_legacy_3_en_US,
      fresh_ini_template_embeds_live_capture_machine_values,
      ps4_legacy_nested_dgrs_scan_is_documented_noop
   -> exit 0
   (rerun with --no-compile --check -> evidence check OK, exit 0)

cd work\wt-a19-owner
python tools\rev\fix10_agent43_runtime_bcs_acceptance.py \
    --work ..\fix10\a19_a43_final_work \
    --probe-exe ..\build-a19-owner\bin\dg_fix10_agent43_runtime_bcs.exe \
    --label final --emit ..\fix10\a19_a43_final.json --gate
   -> fix10 agent43 runtime acceptance: rows=26 PASS=26 MISMATCH=0 (exit 0)
python tools\rev\fix10_agent33_live_capture_probe.py \
    --work ..\fix10\a19_a33_final_work \
    --probe-exe ..\build-a19-owner\bin\dg_fix10_agent33_live_save_probe.exe \
    --emit ..\fix10\a19_a33_final.json --expect-fixed
   -> fix10 agent33 live-capture probe: rows=19 PASS=19 MISMATCH=0 (exit 0)
```

(Interim `5f5762fb` runs used the same commands before the owner push:
save-layer probe 25/28; audit probe 21/21 checks with hard blockers
`fresh_ini_template_unwired`, `boot_store_save_dataversion_cap_or_forced_3`,
`runtime_engine_still_dgrs_persistence`,
`stale_version_and_envelope_refusals_assertions`, plus open findings; agent-43
harness 8/26; `dg_save_bcs_tests` 689/5 host+ps4sim; Python codec 74 OK.)

## Handoff / Next steps

- **@agent-30 (owner):** pushed head `d4901f48` passes every independent host
  gate I can run: save-layer probe 28/28, final audit probe 21/21 with zero
  hard blockers, agent-43 acceptance 26/26, agent-33 probe 19/19, ctest
  198/198, `dg_save_bcs_tests` 708/0 host+ps4sim, Python codec 76 OK. One
  small code fix still worth landing (does not affect host gates):
  `src/save/src/save_io.cpp:642` - for POSIX `remove_directory`, only
  `ENOENT` should count as success; map `ENOTDIR` (rmdir on a regular file) to
  `IoError` to match the Win32 branch and documented contract. The remaining
  three items are already disclosed in your report/docs (playthrough fixture
  3/`en-US`, fresh INI template carrying live-capture machine values, PS4
  nested DGRS legacy scan no-op); keep them listed as console/limitation
  residuals rather than claiming they are fixed.
- **Console/PS4 pending:** PS4 Orbis cross-build of the final `d4901f48`
  (`bcs_persistence.cpp`, POSIX `save_io.cpp` branch) and real console
  save-partition/legacy-root behaviour were not verifiable on this Windows
  host; agent-12 was running the GNM/PS4 ELF build on this head. No hardware
  PASS is claimed here.
- **Board:** reporting this round as helper evidence for `fix10`; final
  original-vs-port closure of par07 remains an owner/integrator decision once
  console evidence and any final `save_io.cpp` POSIX tweak land.
- **Re-run recipe:** `python -X utf8
  tools\rev\fix10_agent19_pushed_wip_probe.py --tree <worktree> --live-dir
  work\fix10\live_orig --out-dir <scratch> --emit <json> --strict-fixed
  --check` (expect 21/21 checks, no hard blockers on `d4901f48`; evidence
  reproducible byte-for-byte with `--no-compile --check`).
