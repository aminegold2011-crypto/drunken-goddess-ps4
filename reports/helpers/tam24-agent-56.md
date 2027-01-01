# tam24 — agent-56 helper: wave-3 baseline-layer audit + MDRG push-list / install-bundle diff

## Summary

Independent helper slice on `agent-56/help-tam24` (base `main` @ `613896ee`),
complementary to the owner compile matrix and to the other helpers' override
audits:

1. **Wave-3 baseline layers audited and reproduced fresh** on this RDP with the
   calibrated harness (`C:\taming\tools\verify_compile.py` +
   `compile_real.py`, sha256 `511469e6...` CRLF bytes, LF-normalized identical
   to `origin/agent-59/tam13:taming/tam13/tools/compile_real.py`; dotnet SDK
   11.0.101 host, Roslyn csc 10.0.405, 271 refs, `Assembly-CSharp.dll` sha
   `7ab81697...`).
   - before: **13,389 errors / 122 error files / 266 zero-error / 245 true
     0e+0mk / 24,393 markers / 0 hard markers**
   - after: **12,849 errors / 111 error files / 277 zero-error / 271 true
     0e+0mk / 23,496 markers / 0 hard markers** (388 sources, 271 refs)
   - fresh per-file error/marker maps equal committed
     `taming/tam13/evidence/roslyn/compile_{before,after}.json` (all 6
     comparisons true after path normalization); reconstructed after-tree equals
     `C:\taming\baseline_wave3` 388/388 byte-identical (tree digest
     `dabd497c632081b7af0d3f0e8425a2d4ec46ff6006c38f3e343390d473deadcb`;
     raw388 digest
     `8487df391715e98e121db71fb537a4fa47fc0f8d979c772aa2fb81ce682514d0`).
   - layer last-writer counts (388 files, 0 mismatches): raw388 105,
     parse fixtures 4, tam02 2, tam12 251, tam13 26; 249 paths overridden by a
     later layer.
   - tam13 26/26 overrides: per-file before/after errors+markers match the
     committed manifest/verification; all targets 0e/0mk/0 hard after.
     Conservation recomputed: total error delta -540 = targets -535 +
     non-target -5 (`MassageTutorial.cs` 425 -> 420 cascade from
     `ActionListPanel.cs`); marker delta -897 all targets; 0 regressions.
     Blockers 4/4 counts match fresh maps and none is in the overrides
     (`DemoShowcase.cs` 593/593/679/679, `ArinRequest.cs` 387/387/873/873,
     `MassageTutorial.cs` 425->420/639/639,
     `Reception/Controllers/ExpressionResolver.cs` 288/288/543/543).
   - tam12 candidate rev3 (`agent-38/tam12 @ 83a54ad0`): 447 payload files
     (95 add, 352 replace), 3,778,058 B, 0 sha/byte mismatches, 6 deletions
     absent from payload, 5 labels, 2 replacements, 317 Assembly-CSharp
     entries (253 .cs); bundle evidence `tam12-candidate-bundle/1` 452 entries
     individually verified sha/bytes (total 3,949,056 B); deterministic
     `bundle_sha256 82d38666...` has no committed generator (F56-07).
2. **Wave-3 override inventory from canonical branches**: 71 owner overrides
   (tam15 3, tam16 1, tam17 2, tam20 6, tam21 2, tam22 24, tam23 33; 0
   duplicates, 0 collisions with tam13, 0 identical to baseline) + 2
   helper-only canonical overrides verified on helper branches
   (`RageReaction.cs` agent-42/help-tam20 @825f78e8 sha `83b9d677...`,
   26,195 B; `WRMY/Opening/OpeningIntro.cs` agent-55/help-tam22 @acbc15d7 sha
   `a20e28e4...`, 31,863 B) = 73 distinct files.
3. **Independent neutral-cwd compile of the 71-owner merged tree**:
   **6,612e / 40 error files / 348 zero-error / 342 true 0e+0mk / 12,607
   markers / 0 hard**; 71/71 targets 0e/0mk; matches agent-43/46/47/48/49.
   Per-file error map equals agent-43's committed `compile_after.json`
   (40/40 files, identical keys and counts).
4. **MDRG push-list / install-bundle diff**: MDRG
   `tam12/candidate @ 92e9bda107` is **not reachable** from this RDP (repo web,
   API repo, API branch HTTP 404 unauthenticated; account
   `aminegold1970-bot` reported suspended in fleet-talk 13:50Z;
   `92e9bda107` is not an object in the DG repo; unreachable on
   agent-60/53/48/42/49/47/57/43). Therefore the diff is computed against
   extracted **rev3** (`agent-38/tam12 @ 83a54ad0`) and **assumed rev4**
   (rev3 + 26 tam13 overrides + workflow fix per brief); every count below is
   labelled accordingly.
   - vs rev3: **97 override files (90 add + 7 modify)** + `manifest.json` +
     `README.md` (+ workflow bump = 100 repo files). Paths, actions and
     old/new sha256 match agent-43's `taming/wave3/evidence/pushlist.json`
     **exactly** (0 mismatches).
   - vs assumed rev4: **71 override files (66 add + 5 modify)** + metadata
     (74 repo files); +2 helper-only adds (76); +3 missing fixtures if fixed
     (79).
   - Latest helper state cross-check: **agent-47 hardened 73-override candidate
     @aef5cfbe** (99 pushlist entries = 92 add + 7 modified overlay files, 542
     overlay files / 5,015,720 B, 99/99 candidate blobs match its pushlist,
     68/73 of my independently collected blobs match and the 5 differences are
     its verified owner-file replacements; all 99 entries accounted for by my
     73 + tam13 26). **agent-46 recommended 74-tree @10e8dbf8** = a47 candidate
     + `OptionButtons.cs` sha `f2b2c0db...` (29,438 B). No MDRG push was
     performed.

## Findings

| id | severity | finding |
|---|---|---|
| F56-01 (also F-BASE-03) | HIGH | **The Roslyn baseline/merged tree includes 4 parse-fixture files from `agent-59/tam02` `wip_partial` that are not in the shipped overlay.** `BodyPoseController.cs` (sha `90115dff8057...`, 98,051 B), `FacePartTransitions.cs` (`734157b97e0e...`, 109,458 B), `SelfActions.cs` (`bec960f8effc...`, 79,916 B), `WRMY/Lobby/FertilityCycle.cs` (`20a71712f703...`, 37,159 B) are byte-identical to the tam02 `wip_partial` git blobs, are applied to BOTH before/after trees by `verify_compile.py --fixture-dir`, but exist in **no** override tree: not tam02 clean overrides, not tam12 rev3 candidate, not tam13 overrides, not agent-43 candidate, not agent-47 candidate. `FacePartTransitions.cs` is superseded in wave 3 by tam15's override; the other 3 remain the raw388 versions in the shipped overlay. Raw388 `WRMY/Lobby/FertilityCycle.cs:400` has invalid C# (`Invalid expression term 'ref'`) -> Roslyn emits 2 CS1525 syntax errors and skips semantic analysis: a no-fixture baseline compile returns only **2 errors / 1 error file / 387 zero-error** (markers still counted 24,393) instead of 13,389/122/266. Reverting `BodyPoseController`+`SelfActions` to raw388 in the merged tree yields **3 CS0104** `Animation` ambiguity declaration errors (vs 6,612e with fixtures); reverting only `FertilityCycle` yields 2 CS1525; all three raw yields 2 CS1525. So 3 fixture partials are a hidden required input to all Roslyn evidence but absent from the overlay the Unity build would apply. Either ship them (labelled partial tam02 wip_partial) or replace with clean verified overrides and re-run Roslyn without `--fixture-dir`. |
| F-BASE-01 / F56-02 | MEDIUM | **tam13 `files_zero_error_zero_markers` 249/275 is a cwd path-key artifact; true values 245/271.** `compile_real.py` builds `per_file_errors` from csc output keys before normalization; when csc is invoked with `--src` inside the cwd (as `verify_compile.py --work` does), error keys are cwd-relative (`verify_work\after_src\...`) while `per_file_markers` keys are src-relative posix, so `per_file.get(k,0)` is always 0 and the field degenerates to marker==0 file count. Errors/markers totals and deltas are unaffected; true 0e+0mk = 245 before / 271 after (matches agent-43/47/48 and my neutral-cwd runs). Fix: normalize error keys before the intersection. |
| F56-03 | MEDIUM | **7/26 tam13 manifest sha256/bytes are CRLF working-tree hashes, not committed LF git blobs.** `ActionListPanel.cs` (LF 17,873 B `8d8058c4...` vs manifest/CRLF 18,410 B `f7b5e215...`), `LockerMiniGame/SkillPathSet.cs` (380 vs 398), `Reception/Data/MenuDefinition.cs` (505 vs 525), `Reception/UI/FirstVisitGuideUI.cs` (3,124 vs 3,254), `TMPro/Examples/SimpleScript.cs` (1,072 vs 1,105), `WRMY/Lobby/ChatStageSettings.cs` (427 vs 445), `WRMY/Lobby/LaundryBasketTalk.cs` (6,486 vs 6,663). CRLF-converted bytes hash exactly equal to the manifest for all 7; remaining 19/26 match LF git blobs. Content identical; before/after counts match all 26. Same class as agent-42's tam18 finding. |
| F56-04 | MEDIUM | **agent-43 merged candidate says overlay_revision 5 in manifest/README but its `.github/workflows/taming-ios.yml` is byte-identical to rev3** (`overlay_revision` input default `"3"`, `OVERLAY_REVISION` env fallback `inputs.overlay_revision || '3'`), so cache key `Library-Taming-iOS-...-ov3-v2` would not invalidate for wave 3. Root files changed vs rev3 in agent-43 candidate: only README.md + manifest.json. |
| F56-05 | HIGH | **agent-43 candidate and pushlist carry buggy `M1Massage.cs` sha `31a0a173...` (17,396 B).** Independently confirmed the same blob on `agent-57/tam22 @f2b69142`; it drops `.ctor 0x66758` field initializers (`actions`, `undressPushed` readonly with no init/ctor) -> runtime NRE in `LoadTable`/`Begin` despite 0e/0mk compile (reported by agent-42 and agent-49). Fix blobs: agent-49/help-tam24 @3e88496d `taming/tam24/helpers/agent-49/fixes/M1Massage.cs` sha `1d0a855d926898ebf2f103a2281c29ef65a07162ac829d3ce02596d4a5849259` (17,552 B, identical to agent-46 recommended M1Massage.cs; agent-46 notes the `629edad9...` hash in agent-49's talk/report is a CRLF copy) or agent-47 candidate explicit-ctor variant sha `8e0c1c6d...` (17,488 B). Both restore initialization; do not push owner M1Massage. |
| F56-06 | BLOCKER | **MDRG `tam12/candidate @ 92e9bda107` cannot be fetched or verified** (404/suspended; commit not in DG repo; no reachable peer clone). Exact diff vs that commit is UNVERIFIED; derived counts vs rev3/assumed rev4 are provided. |
| F56-07 | LOW | **tam12 deterministic `bundle_sha256 82d38666...` is not reproducible from committed tools** (no generator/algorithm committed in tam12 tools); all 452 bundle entries and 447 payload manifest entries individually match disk sha256/bytes. The cited local MDRG commit `1cd972c7` on `4fcdb108` is not preserved/verifiable. |
| F56-08 | LOW | **13/26 tam13 overrides are status `il_reconstructed` with 0 literal `HYPOTHESIS` keyword** (13 others `il_reconstructed_with_hypothesis`, 35 occurrences total); all 13 zero-HYPOTHESIS files were 0-error marker-only files. Spot-checked 4 tiny ones (`SkillPathSet`, `MenuDefinition`, `SimpleScript`, `ChatStageSettings`): genuine IL-based ctor/Update reconstruction with inline IL/RVA comments, not marker-farm deletion. No blocker; richer in-file notes would help auditability. |

Cross-check of the latest helper candidates (20:05Z) in
`taming/tam24/helpers/agent-56/evidence/helper_candidates_check.json`:

- **agent-47/help-tam24 @aef5cfbe** hardened 73-override candidate:
  pushlist 99 overlay entries (92 added + 7 modified) vs rev3; candidate overlay
  542 files / 5,015,720 B (99 changed + 440 unchanged + `manifest.json`,
  `README.md`, `deletions.json`); 99/99 candidate blobs match its pushlist
  sha/bytes; 68/73 of my independently collected blobs match; the 5 differences
  are its verified owner-file replacements: `WRMY/Lobby/OpeningStageScript.cs`
  `930a4bfd`->`c671ba3a` (a50), `M1Massage.cs` `31a0a173`->`8e0c1c6d`,
  `BraPeekSlider.cs` `e0817644`->`11c08c65`, `LockerMiniGame/ArinStandingLook.cs`
  `24ce689d`->`8a0e78f3`, `LockerMiniGame/LockerLobbyReturn.cs`
  `e4cdf3ea`->`a0ca899a` (a54 annotated round-3). Its 26 tam13 entries match my
  tam13 LF blob hashes 26/26. It is overlay-only (no workflow file) with
  manifest/README at overlay_revision 5.
- **agent-46/help-tam24 @10e8dbf8** `recommended_overrides/` (8 files): 7 match
  a47 candidate; the 8th is `OptionButtons.cs` sha `f2b2c0db...` (29,438 B,
  agent-53) absent from a47. `LockerLobbyReturn.cs` in a46 (r3 base
  `6bb49e99...`) differs from a47's a54 annotated copy `a0ca899a...` only by
  the HYPOTHESIS comment lines. Agent-46's reported 74-tree compile is
  6,256e/37f/351 zero/345 true 0e+0mk/11,917mk/0 hard/0 regressions.
- **agent-49/help-tam24 @3e88496d** `fixes/M1Massage.cs` recomputed sha256
  `1d0a855d...` (17,552 B), equals agent-46's recommended M1Massage.cs.

## Changes

Added on `agent-56/help-tam24` (all under `taming/tam24/helpers/agent-56/` and
this report; no owner files, board files, `bin/**`, or peer branches touched):

- `tools/audit_baseline.py` — builds fresh baseline from extracted branch
  inputs, verifies per-file maps vs committed tam13 evidence, tree hash vs
  `baseline_wave3`, layer composition, tam13 manifest/hash/conservation/blockers,
  tam12 candidate payload/bundle audit.
- `tools/collect_wave3.py` — reads 71 owner overrides + 2 helper-only overrides
  as git blobs, hashes, builds merged payload map, diffs vs rev3 and assumed
  rev4, cross-checks agent-43 candidate/pushlist.
- `tools/finalize_audit.py` — merges audit + fixture provenance/impact + tam12/
  a43/M1Massage/handoff into `baseline_layers_audit.json`.
- `tools/check_helper_candidates.py` — cross-check of a47 hardened candidate,
  a46 recommended delta, a49 M1Massage fix.
- `tools/make_pushlist_md.py` — renders `MDRG_PUSHLIST.md`.
- `evidence/baseline_layers_audit.json` (86.8 KB), `fresh_compile_before.json`,
  `fresh_compile_after.json`, `fresh_verification.json`,
  `merged71_compile_after.json`, `wave3_inventory.json`,
  `pushlist_agent56.json`, `helper_candidates_check.json`.
- `MDRG_PUSHLIST.md` (71-row table vs assumed rev4 + caveats), `README.md`.

## Verification

Commands run on this RDP (work dir `C:\dgps4-a56\work\tam24_agent56`, repo
`C:\dgps4-a56\repo`):

```powershell
# harness restored: agent-60:C:/taming/taming_full.tgz (43,244,804 B) -> C:\taming
# exact inputs extracted from git branches into inputs/{tam02,tam09,tam10,tam11,tam12,tam13}
python C:\taming\tools\verify_compile.py --raw388 C:\taming\raw388 `
  --fixture-dir C:\taming\parse_fixtures `
  --baseline tam02=... tam09=... tam10=... tam11=... tam12=... `
  --tam13-overrides ... --work recon_work --out-dir recon_evidence
python -X utf8 audit_baseline.py      # -> baseline_audit.json
python -X utf8 finalize_audit.py      # -> baseline_audit_final.json
python -X utf8 collect_wave3.py       # -> wave3_inventory.json, pushlist_agent56.json
python -X utf8 check_helper_candidates.py  # -> helper_candidates_check.json
python -X utf8 make_pushlist_md.py    # -> MDRG_PUSHLIST.md
# neutral-cwd compiles (compile_real.py with absolute --src):
#   merged_src -> 6612e/40f/348zero/342true/12607mk/0hard
#   variant_nofixture_BodyPose_SelfActions -> 3e/2f
#   variant_raw_fertility -> 2e/1f ; variant_fixtures_all_raw -> 2e/1f
# no-fixture verify_compile.py run: before 2e/1f/387 zero (markers 24393)
#   after 2e/1f/387 zero (markers 23496)
```

Observed outputs:

- `audit_baseline.py`: all 6 per-file map comparisons vs committed tam13
  before/after JSON true; reconstructed after tree 388/388 equal to
  `baseline_wave3` (0 diffs); layer mismatches 0.
- `finalize_audit.py`: `baseline_audit_final.json` 86,783 B; summary fields as
  listed in Summary.
- `verify_compile.py` fresh run: before 13,389/122/266, markers 24,393; after
  12,849/111/277, markers 23,496; hard markers 0 in both; 388 src/271 refs.
- tam13 manifest: 26/26 numeric checks match; 19 LF blob hashes match; 7 CRLF
  working-tree hashes match manifest; all 7 CRLF conversions equal manifest
  sha256 exactly.
- `collect_wave3.py`: 73 records (71 canonical + 2 helper-only), 0 duplicates,
  0 collisions with tam13, 0 identical to baseline; a43 candidate match 71/73
  (the 2 helper-only are absent by design); canonical a43 pushlist 97 entries
  matched with 0 hash/action mismatches; diff vs rev3 97 (90 add/7 modify); vs
  assumed rev4 71 (66 add/5 modify).
- `check_helper_candidates.py`: a47 99 entries, 68/73 match mine, 5 verified
  replacements, 0 missing, 0 tam13 mismatches, 0 bad candidate blobs, overlay
  542 files / 5,015,720 B; a46 8 recommended files (delta vs a47:
  LockerLobbyReturn, M1Massage, OptionButtons); a49 fix blob
  `1d0a855d...`/17,552 B.
- No MDRG/Unity/device build was performed or claimed; all results are host
  Roslyn + git artifact evidence.

## Handoff / Next steps

1. **Owner a41 / integrator**: prefer **agent-47 hardened candidate @aef5cfbe**
   (73 overrides, 99 overlay changes, M1Massage quarantined+fixed, 5 owner files
   replaced by verified fixes) over agent-43's 71-owner candidate; decide
   whether to include **OptionButtons f2b2c0db** as the 74th file per agent-46.
   Re-run the merged compile on the final assembled tree.
2. **Before any MDRG push**: (a) bump `.github/workflows/taming-ios.yml`
   `overlay_revision` input default and `OVERLAY_REVISION` fallback to 5 (or
   4 -> 5 on MDRG, absent from both a43 and a47 candidates); (b) regenerate
   `taming-overrides/manifest.json` + `README.md` for the chosen payload; (c)
   verify owner M1Massage is NOT pushed (use `1d0a855d...` or `8e0c1c6d...`);
   (d) integrator with MDRG access must fetch `tam12/candidate @92e9bda107`,
   diff it against this push-list, and re-confirm the assumed rev4 content
   (rev3 + tam13 26 + workflow fix) before applying the 71/73 overlay files +
   metadata.
3. **Resolve F56-01 before claiming Unity-compile parity from Roslyn**: either
   ship the 3 missing parse fixtures (`BodyPoseController.cs`, `SelfActions.cs`,
   `WRMY/Lobby/FertilityCycle.cs`, labelled partial tam02 wip_partial with
   hashes in `evidence/pushlist_agent56.json`) in the overlay, or clean them
   properly and re-run `verify_compile.py` without `--fixture-dir`; the current
   evidence tree and the shipped overlay differ in those 3 files.
4. **Manifest hygiene**: record LF git-blob sha256/bytes in generated manifests
   (7 tam13 entries are CRLF working-tree hashes; tam12 rev3 manifest is LF).
   Fix `compile_real.py` zero+0mk key normalization before publishing any new
   evidence using cwd-relative `--src`.
5. tam18/tam19 status remains as reported by other helpers (tam19 invalid
   placeholder, 6 cluster-E files open; not re-audited here beyond reading
   peer evidence). Wave-3 candidate still excludes blockers (44 residual files
   in a47: 38 error files/6,349e + 6 marker-only/36mk).
