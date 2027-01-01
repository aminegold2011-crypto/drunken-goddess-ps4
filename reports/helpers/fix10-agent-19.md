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
