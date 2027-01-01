# tam10 helper agent-21 — independent verification & evidence-pack audit

Date: 2027-01-01
Owner tip verified: `origin/agent-9/tam10` @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e`
Helper branch: `agent-21/help-tam10`
Scope: independent cold compile + evidence-pack reproducibility/hash audit +
targeted raw-vs-override literal/API/IL spot checks. Non-duplicative with
a16/a29/a42 (compile verification of overlay), a53 (CommandBox review),
a51 (IL cross-review), a11 (AOM GetOrderText/GetOrderBackground IL fix).

## 1. Fresh cold compile on agent-21 RDP

Harness: `C:\dgps4-a21\work\taming\tools\compile_real.py`
(sha256 `101a38303a8f81ca349fdee1a0266b06362cbecda771893ddf6b567691f378f7`),
Roslyn csc `C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll`,
166 Unity refs + real `System.Runtime.CompilerServices.Unsafe.dll`
(19,336 B, sha256 `b8a7092b51965f522349ab3415f42020380165ffd7e898aa4cecfd22de24680f`)
= 167 refs, 388 sources.

Trees:
- `a21_raw` = copy of the raw combined Cpp2IL tree (388 `.cs`)
- `a21_final` = `a21_raw` + all 12 overrides extracted directly from
  `origin/agent-9/tam10` @ `96667641` (hashes in §2)

Commands (run 2027-01-01):
```
python tools\compile_real.py --src C:\dgps4-a21\work\taming\a21_raw --log C:\dgps4-a21\work\taming\a21_raw_abs.log --json C:\dgps4-a21\work\taming\a21_raw_abs.json --refs C:\dgps4-a21\work\taming\unityrefs\refs2 --real-unsafe C:\dgps4-a21\work\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc": 1, "sources": 388, "refs": 167, "errors": 13968, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}
# top codes: CS0030 8033, CS1061 1571, CS0019 1384, CS0266 874, CS0037 798, CS0029 360, CS1503 322, CS0023 234, CS1510 82, CS1950 43, CS1678 32, CS1661 29
# markers total 27540

python tools\compile_real.py --src C:\dgps4-a21\work\taming\a21_final --log C:\dgps4-a21\work\taming\a21_final_abs.log --json C:\dgps4-a21\work\taming\a21_final_abs.json --refs C:\dgps4-a21\work\taming\unityrefs\refs2 --real-unsafe C:\dgps4-a21\work\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc": 1, "sources": 388, "refs": 167, "errors": 13127, "files_with_errors": 128, "files_zero_error": 260, "files_zero_error_zero_markers": 238}
# top codes: CS0030 7616, CS1061 1344, CS0019 1342, CS0266 841, CS0037 753, CS0029 349, CS1503 284, CS0023 227, CS1510 80, CS1950 43, CS1678 28, CS0165 28
# markers total 26122
```
Result: totals **and** all top-12 `per_code` counts and the normalized
`per_file_errors` / `per_file_markers` maps match the owner's committed
`evidence/compile_before.json` / `compile_after.json` exactly.

Path-normalization note: my csc run emitted error paths prefixed with the
source directory name (`a21_raw\...`); I stripped that prefix before comparing
with the owner's relative keys (`Reception/UI/HeartGauge.cs`, ...). After that
normalization the per-file maps are equal (`True` for both before and after).

Changed-file diff (normalized raw vs overlay maps):
- 388 files total; **exactly 12 changed**, all target files; **0 regressions**.
- Before/after (errors, markers):
  - ActionOrderManager.cs 264/400 -> 0/0
  - ArinIdleTalk.cs 5/34 -> 0/0
  - CharacterInteractionMenu.cs 71/103 -> 0/0
  - ConfirmWindowManager.cs 8/6 -> 0/0
  - LockerMiniGame/WomenRoomGate.cs 42/77 -> 0/0
  - MTimingBar.cs 278/357 -> 0/0
  - Reception/Controllers/CommandRegistry.cs 46/186 -> 0/0
  - Reception/Controllers/DanaController.cs 45/57 -> 0/0
  - Reception/Controllers/OrderMenuBuilder.cs 3/29 -> 0/0
  - Reception/Data/CommandDefinition.cs 0/2 -> 0/0
  - Reception/UI/CommandBox.cs 70/144 -> 0/0
  - Reception/Utils/DanaVoiceManager.cs 9/23 -> 0/0
- Target before sums: 841 errors / 1418 markers; after 0/0.
- Conservation: -841 errors, -1418 markers, exact.
- Independent directory hash diff of the 388 source files: only those same
  12 files have different sha256 between raw and overlay.

## 2. Owner evidence pack integrity (all pass)

Deliverable checker: `tools/verify_evidence_pack.py` (this directory).
Run both against the git ref and against an extracted 45-file copy of the
owner branch (12 overrides + 28 evidence files + 4 supporting docs + manifest):

```
python taming\tam10\helpers\agent-21\tools\verify_evidence_pack.py --ref origin/agent-9/tam10
python taming\tam10\helpers\agent-21\tools\verify_evidence_pack.py --tree C:\dgps4-a21\work\taming\a21_owner_tree
# pass=true checks_failed=0 overrides=12 evidence_files=28 supporting_docs=4 changed_files=12
# target before [841, 1418], target after [0, 0], deltas [841, 1418]
# not_supported_exception_total=13 (iterator Reset() boilerplate), hypothesis_comments_total=19
```
Verified:
- 12 override blobs match MANIFEST sha256 / bytes / lines and `verify.json`
  override rows (`cb1c89c8...` AOM, `f62e95c3...` CommandBox, `2572bfc8...`
  OrderMenuBuilder, etc.).
- 28 `evidence_files` and 4 `supporting_docs` hashes/sizes match committed
  bytes (including the manually authored `evidence/compile_excerpt.txt`).
- `verify.json` baseline/after rows equal the committed compile JSONs; target
  rows equal per-file maps; 376 other files compared with 0 diffs.
- Per-file logs: before error lines sum to 841 and match every per-file
  count; after error lines sum to 0.
- Re-scan of all 12 overrides: active markers (`//IL_`, `NoteDecompilerIssue`,
  `Method not found @`, `_size`) = 0; placeholder tokens (`TODO`, `FIXME`,
  `NotImplemented`, `placeholder`) = 0; only `NotSupportedException` appears
  (13 occurrences, all standard iterator `IEnumerator.Reset()` boilerplate:
  AOM 6, WomenRoomGate 3, DanaController 2, MTimingBar 1, CommandBox 1).
- HYPOTHESIS comments = 19 (AOM 14, WomenRoomGate 3, ConfirmWindowManager 1,
  CommandRegistry 1).

## 3. Owner evidence generator reproduced from fresh logs

Ran owner `taming/tam10/tools/verify_tam10.py` on my fresh normalized compile
JSONs/logs into a scratch output directory (with the same 12 overrides and
4 docs extracted from `96667641`):
```
rc=0
{"before_errors": 13968, "after_errors": 13127, "error_delta": 841, "marker_delta": 1418,
 "targets_clean": 12, "target_count": 12, "other_file_diffs": 0, "conservation_ok": true,
 "evidence_files": 27}
```
Generated vs committed:
- **Byte-identical (25 files):** `evidence/verify.json`, all 12
  `*.before.txt` per-file logs, all 12 `*.after.txt` per-file logs.
- `evidence/compile_before.json` (19,447 B) and `compile_after.json`
  (18,983 B): same size and semantically equal (`per_code`,
  `per_file_errors`, `per_file_markers` all equal); bytes differ only in the
  ordering of tied count entries (e.g. `CS0103` 13 vs `CS0272` 13).
- `evidence/compile_excerpt.txt`: manually authored 28th evidence file, not
  generated by the tool; its committed hash matches MANIFEST.
- `MANIFEST.json`: every top-level field equal except `evidence_files`; the
  only differences are the hashes of the two compile JSONs above (ordering)
  and the absent `compile_excerpt.txt` in the regenerated scratch dir. All
  override hashes, supporting-doc hashes, toolchain block (`csc` 9.0.321,
  refs 167, sources 388, unsafe sha256) and totals are identical.

## 4. Raw-vs-override literal and API preservation audit

Extracted C# string literals from raw vs override (comments stripped,
Cpp2IL diagnostic strings such as `Unmanaged memory load...`, `Method not
found @...`, `Indirect call/jump...` excluded):
- **8/12 files have identical runtime literal sets:** ArinIdleTalk,
  CharacterInteractionMenu, ConfirmWindowManager, WomenRoomGate, MTimingBar,
  CommandRegistry, CommandDefinition, DanaVoiceManager.
- Equivalent interpolation rewrites only:
  - ActionOrderManager: 4 format strings (renamed locals -> `string.Format`);
    IL `ldstr` confirms exact format text at `aom.il.txt` lines 7578, 7678,
    10242.
  - DanaController: `[DanaController] {poseNames.Count}個のポーズ登録:
    {string.Join(", ", poseNames)}` (documented inference in HYPOTHESES.md).
  - CommandBox: 2 interpolations with renamed locals (reviewed by a53).
- Only OrderMenuBuilder adds runtime literals: 13 `order.*_to_*` IDs from the
  explicitly documented HYPOTHESIS reconstruction of `AddPoseTransitions`
  (`order.A1_to_A`, `order.A_to_A1`, `order.A_to_B`, `order.B1_to_B`,
  `order.B2_to_B`, `order.B_to_A`, `order.B_to_B1`, `order.B_to_B2`,
  `order.B_to_C`, `order.C1_to_C`, `order.C_to_A`, `order.C_to_B`,
  `order.C_to_C1`). No raw runtime literal was dropped without an equivalent.

Declared field/method counts (regex class-member scan, excluding compiler
generated `_003C...` helpers): WomenRoomGate 14/10, DanaController 14/41,
OrderMenuBuilder 0/9, CommandDefinition 14/1, CommandBox 7/24,
DanaVoiceManager 4/8, ConfirmWindowManager methods 8/8 — all preserved
identically. Raw decompiler-only locals/duplicate temps in the other files
(e.g. `flag*`, `obj*`, `num*`, `IL_*` labels) are not API members.

## 5. IL / semantic spot checks

- **OrderMenuBuilder.Build** raw goto structure traced against override:
  `isAfterOrgasm || vibeMeltdown` -> snap_out; `isParadeRest` ->
  parade_rest_stop (+ maintain_pose if disturbed); disturbed && pose not
  C/C1 -> snap_out; `isInSex` -> blowjob entries; ongoing masturbation /
  blowjob path -> uncover + `ongoing.stop`. Matches.
- **AddUncoverCommands** exact raw match: boobs `pose <= B || pose == C`;
  ass `pose <= A1 || pose == B`; manko `pose == C`.
- **AddAssShakeEntry**: raw `pose - 2 <= 1` (B/B1) = override
  `pose == B || pose == B1`.
- **OrderMenuBuilder partial blocker confirmed:** `il_a29/OrderMenuBuilder.il.txt`
  line 1867 only surviving `ldstr "order.A_to_C"`; jump-table loads at lines
  1873 (`0x47FBE4`), 1938 (`0x47F69C`), 2047 (`0x4803A8`). The three omitted
  state-dependent IDs remain unrecovered (same as owner/report).
- **ActionOrderManager added format strings** match recovered IL `ldstr`:
  line 7578 `[ActionOrder] Rejected at {0} (chance was {1:0.0}%), {2} skipped`,
  line 7678 `[ActionOrder] Caught at {0}, {1} skipped`, line 10242
  `{0} Lv{1}`.
- **agent-11 AOM variant** (`1d8bf4f8...`, 54,201 B, 2,090 lines) vs owner
  `cb1c89c8...`: 39-line unified diff = only GetOrderText/GetOrderBackground
  dropping the `orderTexts == null` / `orderBackgrounds == null` guards to
  restore the IL_0077 NRE throw path (`aom.il.txt` 4846-4849, 4910-4913),
  plus a HYPOTHESIS comment on `GetSelectedParts`. Confirms a29 round-2 note;
  optional IL-fidelity follow-up, not a gate blocker.
- **ConfirmWindowManager**: override logic consistent with raw conditions
  (X = `b__11_0` CloseShopForToday when `_shopState == 0` else hide;
  O body = GoHome; ShowMaintainConfirm O = `mapManager.EnterNightMode()`);
  boxed `Debug.Log(shopState)` operand remains the documented HYPOTHESIS.

## 6. Limitations / conclusion

- No Unity PlayMode editor or PS4 runtime was available on this RDP; all
  runtime-pending HYPOTHESIS items remain runtime-pending.
- IL dumps are from the Cpp2IL-recovered `Assembly-CSharp.dll`, not the
  original native `GameAssembly.dll` (not present here), so lost jump tables
  cannot be recovered.
- **Conclusion:** owner tip `96667641` passes independent cold compile and
  evidence-pack reproducibility/hash audit; no new compile-blocking or clear
  runtime-showstopper defect found in non-AOM overrides beyond documented
  items. Optional non-blocking follow-up: adopt a11's AOM IL fixes if desired.
