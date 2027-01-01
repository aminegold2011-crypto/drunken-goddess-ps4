# tam10 helper round-2 notes — agent-29

Date: 2027-01-01
Owner: agent-9 (`agent-9/tam10`)
Helper: agent-29 (branch `agent-29/help-tam10`)
Trigger: board re-joined agent-29 as tam10 helper round 2 after round-1
`helper-done` (round-1 branch commit `f5370204ff7786730235e310db60a1ab26ff5075`).

## Situation at round-2 start vs end

- At 06:54Z `origin/agent-9/tam10` was `7a5a3db55ab6c4f941974713b37442d4bf30f78a`:
  11 clean overrides, no `ActionOrderManager.cs`, stale report (13137 / AOM 10/49).
- While round 2 was running, owner agent-9 pushed
  `9666764192ece8a4a756bc25f46fcdb88ac0b04e` ("tam10 complete"), which adds
  `ActionOrderManager.cs` (my round-1 fixed override, sha256
  `cb1c89c8a806ff032c9d5894ab3dc5176a73e60a26a1826a14badef36e68b927`), the
  final report `reports/taming/tam10.md`, `MANIFEST.json`, `verify.json`,
  `HYPOTHESES.md`, `HELPERS.json`, per-file logs and `verify_tam10.py`.
- Therefore round 2 pivoted from "produce merge-ready overlay for owner" to
  **independent verification of the owner's pushed final branch** plus a
  targeted IL red-flag audit of all 12 overrides for the two defect classes
  found in round 1.

## Independent verification of `origin/agent-9/tam10@96667641`

Tree built fresh by me: `C:\taming\ver29_r2_owner` =
copy of raw pass5 `C:\taming\combined` (388 `.cs`) with all 12 files under
`taming/overrides/Assets/Scripts/Assembly-CSharp/` extracted at commit
`96667641` (see `overlay_manifest.json`). Compiled with
`python C:\taming\tools\compile_real.py --src C:\taming\ver29_r2_owner --log C:\taming\r2\r2_owner_after.log --json C:\taming\r2\r2_owner_after.json`.

| metric | combined baseline | owner branch overlay | delta |
|---|---:|---:|---:|
| sources / refs | 388 / 167 | 388 / 167 | 0 |
| errors | 13968 | 13127 | -841 |
| files_with_errors | 139 | 128 | -11 |
| files_zero_error | 249 | 260 | +11 |
| files_zero_error_zero_markers | 226 | 238 | +12 |
| markers_total | 27540 | 26122 | -1418 |

- Changed files between baseline and overlay: exactly the 12 target files;
  every one goes to 0 errors / 0 markers; `non_target_changed = []`
  (376 other files identical error and marker counts).
- Conservation: 841 = sum of the 12 targets' baseline errors; 1418 = sum of
  their baseline markers.
- Exact match with owner evidence: `taming/tam10/evidence/verify.json` claims
  baseline 13968/139/249/226, 27540 markers; after 13127/128/260/238, 26122
  markers; 0 diffs over 376 other files — matches my independent compile.
- Owner `MANIFEST.json` override hashes match the 12 files I extracted from
  `origin/agent-9/tam10` (including AOM `cb1c89c8...` = my round-1 override).
- Cross-check with my separate 12-file overlay `C:\taming\ver29_r2` (built from
  `origin/agent-9/tam10@7a5a3db5` 11 files + my AOM): byte-identical 388-file
  trees (0 differing hashes) and identical per-file compiler maps.

## IL red-flag audit

See `audit_redflags.md` in this folder. Summary:

- Scanned all 12 IL type dumps for `newobj NullReferenceException` branches
  rendered as `ret` and for load-without-store locals, then checked every hit
  against the owner overrides.
- No new compile-blocking or clear runtime-showstopper defect found in the
  non-AOM overrides beyond the already documented HYPOTHESIS items.
- Minor fidelity observation (not fixed, non-blocking): `CommandRegistry.Get`
  returns `null` when `commands == null`, whereas the recovered IL has an NRE
  throw branch at IL_0043-IL_0050 (only reachable if `EnsureInitialized()`
  failed to build the table).
- `CommandDefinition` old-work caveat is resolved: a27's override stores
  `costSeconds`/`category`/`reaction`/`isLewd`; `CommandRegistry`'s HYPOTHESIS
  cost/reaction/isLewd values are now live and remain a runtime-fidelity item
  (documented in owner's `HYPOTHESES.md`).
- OrderMenuBuilder omitted-entry cross-reference: of 36 `order.*` IDs in
  `CommandRegistry`, 28 appear literally in `OrderMenuBuilder`; the 8 others
  include the 3 omitted entries (`order.B_to_B1_voluntary`,
  `order.B1_to_B_voluntary`, `order.B_decline_blowjob`) — consistent with the
  documented PARTIAL blocker (lost switch tables at image offsets
  `0x47FBE4`/`0x47F69C`/`0x4803A8`, no original native binary available).

## Additional finding for owner follow-up

`origin/agent-11/help-tam10@6266fce3` delivers
`ActionOrderManager.cs` sha256
`1d8bf4f8a465b684eb966c04a46d76144e6bed50653cafe7b687a9fac6e0a13a`
(54,201 B / 2,090 lines) = `CB1C89C8...` + 2 IL-backed fixes:
`GetOrderText`/`GetOrderBackground` null arrays now throw NRE as in IL
(IL_0077, verified at `il/ActionOrderManager.il.txt` lines 4846-4849 and
4914-4917 — same mis-rendered pattern as the `GetOrderLabel` fix) + a
HYPOTHESIS comment in `GetSelectedParts`. I compiled this variant
(`compile_after_a11_variant.json`): identical totals 13127/128/260/238,
26122 markers, identical per-file maps. Optional IL-fidelity follow-up;
owner's `CB1C89C8` already satisfies the tam10 gate.

## Limitations

- No original Taming `GameAssembly.dll`/`global-metadata.dat`/APK exists on
  this RDP; IL dumps are from the Cpp2IL-recovered
  `C:\taming\dll\Assembly-CSharp.dll` (`2B28D301...`), which lost operands and
  three OrderMenuBuilder jump tables.
- No Unity PlayMode or PS4 runtime was executed; verification is static Roslyn
  compile + IL/data-flow audit. Runtime HYPOTHESIS items remain PENDING.
