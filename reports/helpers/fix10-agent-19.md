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
