# tam12 — Taming wave-2 integration: merged clean overrides, IL marker fixes, preflight PASS, MDRG candidate bundle

Branch: `agent-38/tam12` (owner agent-38). Workspace `C:\dgps4-a38`, repo `C:\dgps4-a38\repo`.

## Summary

- Assembled the single merged Taming override tree/candidate on top of the tam07 MDRG
  candidate (overlay revision 2, 420 payload files): tam02 clean 228 Assembly-CSharp
  overrides + tam04 + tam05, plus **24 wave-2 clean overrides** (tam09 2, tam10 12,
  tam11 10; tam11 `LockerMiniGame/LockerHotspot.cs` supersedes tam02), plus **4 targeted
  IL-backed marker-file overrides** (tam12) and the 2 preflight-fixed UI shaders from
  helper a52. `wip_partial` was **never** promoted; tam08 delivered no clean override and
  is not included. Labels for `OrderMenuBuilder.cs` (tam10 PARTIAL) and tam11
  HYPOTHESIS/UNRECOVERED files are preserved in the files and manifest.
- Rebuilt the MDRG candidate: `taming/tam12/candidate` on `agent-38/tam12`,
  **overlay_revision 3**, export_run_id **52770793666** (tam07's verified default; the
  brief's older 52746669712 is superseded by tam07 and tam05 verify passes on both).
  Bundle = **452 files, 3,949,056 bytes**, deterministic bundle sha256
  `82d38666faecb356a74984e74c04b57f85764c118540f480dc52c5d43d02b2aa`; overlay manifest =
  447 payload files / 3,778,058 bytes (95 add, 352 replace, 6 deletions).
- `validate_taming_project.py` on a fresh pristine project + overlay: **RESULT OK —
  0 errors, 0 warnings** (`hard_marker_files=0`, `hard_marker_occurrences=0`,
  `dummy_shaders=0`, `scripts_cs=386`, `firstpass_cs=9`, `plugin_dlls=24`, `scenes=9`).
  tam05 verify 15/15 PASS, workflow invariants 11/11 PASS, tam07 CI 16/16, tam06 CI
  31/31, bash workflow check `bad=0`, tam05 tests 14/14.
- Fresh full-tree Roslyn (271 refs incl. real `System.Runtime.CompilerServices.Unsafe.dll`
  sha256 `01748200...`, .NET SDK 11.0.101 csc, 388 sources) on the **clean candidate
  base** (raw388 + 4 parse-only fixtures + tam02 clean 228):
  before **15,296 errors / 141 files with errors / 247 zero-error / 225 zero+0-marker /
  27,567 decompiler markers / 5 hard markers**; after (+24 wave2 +4 marker files):
  **13,389 errors / 122 files / 266 zero-error / 245 zero+0-marker / 24,393 markers /
  0 hard markers**. Delta: **−1,907 errors, −3,174 markers, −5 hard markers**;
  error, marker and hard-marker deltas are conserved across targets + non-target
  improvements; **0 per-file regressions** (errors/markers/hard).
- Marker files: all 5 raw `/*Error: End of method reached without returning.*/;`
  hard markers in 4 files cleared with IL-faithful targeted fixes from the recovered
  `Assembly-CSharp.dll` (sha256 `7ab81697...`, ilspycmd 9.1.0.7988 `-il`). These are
  labelled **tam12 MARKER-FIX ONLY** in the candidate manifest/README and in-file; they
  are **not** full-file 0/0 reconstructions (remaining raw decompiler diagnostics are
  documented below).
- MDRG push + `taming-ios.yml` compile dispatch are **BLOCKED by token permissions**:
  this RDP's `PROJECT_TOKEN` is aminegold2011-crypto with pull-only access to MDRG
  (`push=false admin=false`); a dispatch POST returns **403 "Must have admin rights to
  Repository."**; remote branch is 404; workflow has 0 runs. No fleet2 admin token exists
  on this RDP (or on agent-2, per independent probe). Exact export bundle + push/dispatch
  commands for the phone/fleet2 token are delivered in this repo and in "Handoff".
  **No Unity compile or IPA success is claimed.**

## Findings

### Inputs and merge

- tam02 `agent-59/tam02` @ `39551715`: clean overrides = 228 Assembly-CSharp (excludes
  `Properties/AssemblyInfo.cs`, `_PrivateImplementationDetails_.cs`) + 8 DOTween files;
  `tam02 wip_partial` (110 files) is compile-fixture only and was never promoted.
- tam04 `agent-56/tam04` @ `a794459`: 94 curated project/plugin-meta files.
- tam05 `agent-52/tam05` @ `b4bf4545`: 91 overlay files + 1 scene prune; **helper a52
  fixed 2 reconstructed UI shader preflight warnings** on `agent-52/help-tam12` @
  `5718cb9d` by rewording header comments only (removed literal `DummyShaderTextExporter`
  token; shader code/property blocks unchanged). Integrated:
  `Assets/Shader/UI_HeartSaturation.shader` (3859 B, sha256 `446fa7f5...`) and
  `Assets/Shader/UI_Multiply.shader` (3623 B, sha256 `566dcf2d...`). Manifest
  `sources.tam05` and README record the a52 replacement; `replacements` lists both files.
- tam07 `agent-2/tam07` @ `269479d2`: base candidate (425 files) with overlay revision 2.
- tam09 `agent-38/tam09` @ `2b340958`: 2 clean overrides (`TargetManager.cs`,
  `Lobby/DateSkip/CalendarGridUI.cs`).
- tam10 `agent-9/tam10` @ `96667641`: 12 clean overrides; `OrderMenuBuilder.cs` is
  PARTIAL (3 IL-lost switch methods + 3 state-dependent entries omitted) and labelled.
- tam11 `agent-18/tam11` @ `5478b0fc`: 10 clean overrides; `VersionLabel.cs` and
  `PoseChangeTalk.cs` carry labelled HYPOTHESIS/UNRECOVERED comments; `TowelOffer`
  skipped; `LockerMiniGame/LockerHotspot.cs` (tam11) correctly supersedes tam02's copy.
- tam08 `agent-16/tam08` @ `5c5f9cad`: no clean overrides (DemoShowcase WIP 356 errors /
  49 markers); not included.
- Collision audit (a2, independently confirmed by my build): only one duplicate path,
  `Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspot.cs`; latest clean wins
  (`tam02 -> tam11`). 69/251 override paths are byte-identical to raw388 (harmless
  no-ops); 2 files carry cosmetic `//IL_` comment lines (`Hstatus2Manager.cs`,
  `MeasureManager.cs`), flagged by a30, not active markers.

### Marker-file fixes (4 files, 5 hard markers -> 0)

Raw hard markers in raw388: 6 occurrences in 5 files; tam02 clean fixes
`XwitterPage.cs`, leaving exactly the 4 files/5 occurrences the tam07 preflight
flagged. All fixes derive from raw388 (the pristine candidate base; `wip_partial` is not
in the candidate) and are generated deterministically by
`taming/tam12/tools/build_marker_overrides.py`:

1. `ActionEntryButton.cs` — `HandleClick` RVA `0x2acec` (code size 0x9b): IL shows
   `customPress != null` returns; `customClick != null` loads delegate fields and ends at
   Cpp2IL "Indirect jump: v59" with no call/ret; `customClick == null` falls to
   `SelectAction(actionKey)`. Rewrite: `if (customPress != null) return; if (customClick
   != null) { customClick(); return; } ActionOrderManager.Instance.SelectAction(actionKey);`
   (a30 independent IL audit confirmed `return;` inside the `customClick` branch is
   required so `SelectAction` is not also called). Override sha256 `71cb2422...`, 42954 B.
2. `ArinNextPanel.cs` — `AddLayoutHeight` RVA `0x3dab8` (code size 0x6e): only two real
   operations resolved in IL: `go.AddComponent<LayoutElement>()` and
   `layoutElement.minHeight = height`; remaining notes are unresolved metadata loads plus
   lost trailing ret. Rewrite keeps only those two operations (`preferredHeight = height`
   from a30 is a plausible but unproven HYPOTHESIS and was intentionally not added).
   Override sha256 `79040dd9...`, 23957 B.
3. `Reception/Controllers/CommandExecutor.cs` — `<StartOutfitChangeFlow>b__2` RVA
   `0x1f0d54` and `b__3` RVA `0x1f0dbc` (code size 0x59 each): IL loads
   `DisplayClass18_0.onOutfitChange` then `onFinish`; both delegate invokes and the ret
   are lost. Rewrite both lambdas to `onOutfitChange(); onFinish();`. Override sha256
   `6be16383...`, 527872 B.
4. `WRMY/Lobby/HStatusPage.cs` — `Refresh` RVA `0x177244` (code size 0x705): a30's IL
   audit showed the `num2 > 0f` true path branches to IL_0593 ret, while the false path
   ends at the Cpp2IL "Method ends with non empty stack (-58)" stub with no ret — it
   must return, **not** fall through to `IL_05ef` (which is targeted by the earlier
   `goto IL_0105` / `goto IL_05ef` branches). My initial draft only removed the marker;
   after a30's audit I replaced the stack-warning Note + hard marker with `return;`.
   Override sha256 `9308e48b...`, 82214 B.

All four overrides were verified to contain 0 hard markers with the validator regex
(`/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=`). They remain heavily
damaged raw Cpp2IL output (see Roslyn breakdown); full-file 0/0 reconstruction was not
achieved in tam12 scope and is listed as follow-up (a16/a30 helper scopes had not pushed
branches to origin when this branch was finalised — only `origin/agent-52/help-tam12`
existed).

### Roslyn baseline note (wip_partial fixture hazard)

- The **candidate** tree is pristine raw export + overlay. Its baseline for before/after
  verification is raw388 + 4 parse-only syntax fixtures (`FertilityCycle.cs`,
  `FacePartTransitions.cs`, `SelfActions.cs`, `BodyPoseController.cs`, needed to avoid
  raw parse errors suppressing diagnostics) + tam02 clean 228 overrides. This is the
  clean tree reported above.
- The tam09/tam10/tam11 validation context additionally had tam02 `wip_partial` (110
  partial files) applied as a compile fixture. That context reproduces 13,934 -> 12,240
  errors (24/24 wave2 targets 0/0/0), but its 4 marker files are `wip_partial` copies,
  not raw388. Applying raw388-based marker fixes over that fixture shows +3/+10/+14
  error deltas on ActionEntryButton/CommandExecutor/HStatusPage; those are fixture-only
  artifacts (`wip_partial` is not in the candidate), whereas against the actual candidate
  baseline the same marker fixes are −3/−2/−13/0 errors with 0 regressions. Both runs are
  saved under `taming/tam12/evidence/roslyn_clean/` and `roslyn_legacy_wip/`.

## Changes

All on `agent-38/tam12` (repo `taming/tam12/` and `reports/taming/tam12.md`):

- `taming/tam12/candidate/` — rebuilt MDRG candidate bundle (452 files): `.github/workflows/taming-ios.yml`
  (defaults `mode=compile`, `export_run_id=52770793666`, `overlay_revision=3`),
  `scripts/taming/apply_taming_overlay.py`, `taming-overrides/` (447 payload files +
  `deletions.json` 6 paths + `manifest.json` + `README.md`).
- `taming/tam12/tools/` — deterministic tooling: `build_marker_overrides.py` (generates
  the 4 raw388-based marker overrides, checks hard markers), `build_candidate.py`
  (merge base + wave2 + markers + replacements, bump revision, rehash manifest/README),
  `install_candidate.py` (copy/verify against an MDRG checkout, `--check-only`),
  `compile_real.py` (Roslyn compile + per-file errors/markers/hard markers),
  `build_refs.py` (Unity 6000.0.85f1 refs2 builder), `verify_compile.py` (before/after
  trees, conservation, regression checks), `check_workflow_invariants.py` (tam07
  invariants with expected overlay revision 3).
- `taming/tam12/evidence/` — `roslyn_clean/` and `roslyn_legacy_wip/` (`compile_before/after.json/.log`,
  `verification.json`), `preflight.json`, `overlay_apply.json`, `tam05_verify.json`,
  `workflow_invariants.json`, `install_candidate.json`,
  `install_candidate_idempotent.json`, `install_candidate_negative.json`,
  `test_tam07_ci.log`, `test_tam06_ci.log`, `check_workflow_bash.log`, `test_tam05.log`,
  `mdrg_probe.json`, `candidate_bundle_manifest.json`.
- `reports/taming/tam12.md` (this report).
- Local-only (not in git): `C:\taming\mdrg_tam12` MDRG clone commit
  `1cd972c78ef481bc6a30e01e6dbd81e4960625b5` on base `4fcdb108046176bd626e7ed0981ce727f546e13f`
  (452 changed files), ready to push; `C:\taming\tam12_markers\` + `tam12_markers.json`;
  `C:\taming\ilspy\` IL dumps.

## Verification

Real commands and exact results (Windows PowerShell, repo `C:\dgps4-a38\repo`):

1. Markers:
   `python taming/tam12/tools/build_marker_overrides.py --raw388 C:\taming\raw388 --out C:\taming\tam12_markers --json-out C:\taming\tam12_markers.json`
   -> `total_raw_hard_markers: 5`, `total_out_hard_markers: 0`; out sha256 prefixes
   ActionEntryButton `71cb2422`, ArinNextPanel `79040dd9`, CommandExecutor `6be16383`,
   HStatusPage `9308e48b`.
2. Candidate build:
   `python taming/tam12/tools/build_candidate.py --tam07-candidate C:\taming\src\tam07\taming\tam07\candidate --pristine C:\taming\pristine --out C:\taming\tam12_candidate_build --wave2 tam09=... --wave2 tam10=... --wave2 tam11=... --marker-dir C:\taming\tam12_markers --marker-source tam12-markers --replace-file <2 a52 shaders> --labels C:\taming\tam12_labels.json --overlay-revision 3`
   -> `overlay_revision: 3`, `files: 447`, `bytes: 3778058`, `add: 95`, `replace: 352`,
   `deletions: 6`, `by_source: {tam05: 92, tam04: 94, tam02: 233, tam12-markers: 4, tam10: 12, tam11: 10, tam09: 2}`,
   `superseded: {LockerMiniGame/LockerHotspot.cs: tam02 -> tam11}`, `replaced_files: [UI_HeartSaturation.shader, UI_Multiply.shader]`.
   Bundle manifest: 452 files, 3,949,056 B, sha256 `82d38666...`.
3. Overlay + preflight on a fresh copy of `C:\taming\pristine`:
   `python C:\taming\tam12_candidate_build\scripts\taming\apply_taming_overlay.py C:\taming\tam12_candidate_build\taming-overrides C:\taming\tam12_project --manifest ...\overlay_apply.json`
   -> `overlay OK: files=447 bytes=3778058 deletions=6 already_missing=0 dry_run=False`.
   `python C:\taming\mdrg\scripts\taming\validate_taming_project.py C:\taming\tam12_project --json-out ...\preflight.json`
   -> `[preflight] Unity 6000.0.85f1 scripts=386 firstpass=9 plugin_dlls=24 scenes=9`;
   `hard_marker_files=0 hard_marker_occurrences=0 dummy_cs=0 zero_byte=0 missing_cs_meta=0 dummy_shaders=0`;
   `RESULT: OK (0 warning(s))`; JSON `errors: []`, `warnings: []`.
4. tam05 verify against project + a52 updated manifest/overlay:
   `verify_overlay.py --project C:\taming\tam12_project --manifest ...\tam05_manifest.json --overlay-dir ...\overlay --json-out ...\tam05_verify.json`
   -> `VERIFY PASS (15/15 checks) guid_mode=reexport_project_guids_preserved`, `ok: true`.
5. Workflow invariants (`check_workflow_invariants.py`, expected overlay revision 3):
   `RESULT: PASS (11/11 checks passed)`; workflow dispatch inputs mode `[compile, build]`,
   export_run_id `52770793666`, overlay_revision `3`, cache key rev-scoped, 6 deletions,
   overlay->preflight->unity order preserved.
6. Tests: tam07 CI `python -m unittest discover -s tests -v` -> `Ran 16 tests ... OK`;
   tam06 CI `python test_ci_scripts.py` -> `Ran 31 tests ... OK`;
   `check_workflow_bash.py` -> `workflow=taming-ios.yml steps=26 run_steps_checked=18 bad=0`;
   tam05 `python test_tam05.py` -> `Ran 14 tests ... OK`.
7. Candidate installer: `install_candidate.py --mdrg C:\taming\mdrg_tam12` -> `OK files=452
   bytes=3949056 copied=452 missing=0 mismatch=0 extra=0`; second `--check-only` -> `OK
   ... copied=0 missing=0 mismatch=0 extra=0`; negative test on pristine
   `C:\taming\mdrg` -> `FAILED ... missing=449 mismatch=3` (expected).
8. Roslyn clean tree (`compile_real.py` via `verify_compile.py`, .NET SDK 11.0.101,
   refs2 271 DLLs incl. real Unsafe sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`,
   4 parse fixtures, tam02 clean 228 baseline):
   - BEFORE: 15,296 errors / 141 files with errors / 247 zero-error / 225 zero+0-marker /
     27,567 markers / 5 hard markers in 4 files.
   - AFTER (28 applied: 24 wave2 + 4 markers): 13,389 errors / 122 files / 266 zero-error /
     245 zero+0-marker / 24,393 markers / 0 hard markers.
   - DELTA: errors −1,907 (targets −1,892 + non-target improvements −15), markers −3,174
     (all targets), hard −5 (all 4 marker targets); `error_delta_conserved`, `marker_delta_conserved`,
     `hard_marker_delta_conserved` all true; `zero_regressions`, `zero_marker_regressions`,
     `zero_hard_marker_regressions` all true.
   - Wave-2 24 targets: **20/24 are 0 errors / 0 markers / 0 hard** (`ArinIdleTalk`,
     `ConfirmWindowManager`, `GambleRoulette`, `CalendarGridUI`, `LockerCutscene`,
     `LockerHotspot`, `WomenRoomGate`, `MTimingBar`, `CommandRegistry`, `DanaController`,
     `OrderMenuBuilder`, `TouchMenuBuilder`, `CommandDefinition`, `CommandBox`, `HeartGauge`,
     `StatusHeartsUI`, `DanaVoiceManager`, `TargetManager`, `HintTooltip`, `VersionLabel`).
     The other 4 are marker/hard-clean (0 markers, 0 hard) but retain **cascade CS0122
     inaccessible-member errors** from still-unreconstructed raw producer classes:
     `ActionOrderManager.cs` 15 (from `ArinRequest`, `ArinMood`, `OrderSlotDrag`),
     `CharacterInteractionMenu.cs` 11 (`DialogueTrigger`, `FadeInOut`),
     `PoseChangeTalk.cs` 15 (`RageReaction`), `WRMY/Lobby/LobbyEasterEggs.cs` 1
     (`DialogueManager`). Their deltas are strongly negative (−280 err/−400 mk, −71/−103,
     −15/−53, −63/−119) — not regressions.
   - Marker targets (raw388 base): ActionEntryButton 127 err/188 mk/1 hard -> 124/187/0;
     ArinNextPanel 91/130/1 -> 89/121/0; CommandExecutor 435/1480/2 -> 422/1476/0;
     HStatusPage 212/413/1 -> 212/412/0. No error/marker/hard regression.
9. Roslyn legacy fixture context (tam02 clean+wip 110 fixture, `roslyn_legacy_wip/`):
   BEFORE 13,934 errors / 139 files / 249 zero / 226 zero+0mk / 27,540 markers / 5 hard;
   AFTER 12,240 / 118 / 270 / 249 / 24,366 / 0; delta −1,694 errors, −3,174 markers,
   −5 hard, conservation true, **24/24 wave2 targets 0/0/0**. Marker overrides based on
   raw388 show Δerrors +3/+10/+14 vs the wip_partial fixture copies there (fixture-only,
   explained above; not present in candidate).
10. MDRG probe (`evidence/mdrg_probe.json`, 2027-01-01):
    `GET /user` 200 `aminegold2011-crypto`; `GET repo` 200 permissions
    `{admin:false, maintain:false, push:false, triage:false, pull:true}`; workflow
    `taming-ios.yml` id `474306483` state `active`; remote branch `tam12/candidate` 404;
    workflow runs total `0`; `POST .../actions/workflows/taming-ios.yml/dispatches` ->
    **403 `{"message": "Must have admin rights to Repository."}`**. No fleet2 token in
    env, `C:\Users\RDP`, or `C:\ProgramData\opencode`; fleet2 admin token is phone-only
    at `/var/jb/tmp/opencode/gh_tokens/aminegold1970-bot.token` (a2 independently
    confirmed pull-only + no fleet2 token on its RDP).

Failures/blockers observed:
- MDRG branch push and workflow dispatch: **BLOCKED** (token permissions, above).
- Unity compile / iOS IPA: **NOT RUN / PENDING** (cannot dispatch without fleet2 admin
  token; no Unity Editor license/trigger on this RDP). No compile pass is claimed.
- 4 marker files are not full 0/0 reconstructions; 4 wave2 targets have cascade CS0122
  errors in the clean tree (not regressions). Both documented, not hidden.

## Handoff / Next steps

1. **Push the candidate and dispatch compile (phone or fleet2-token host).** Export
   bundle is complete in this branch: `taming/tam12/candidate/` (452 files, bundle sha256
   `82d38666faecb356a74984e74c04b57f85764c118540f480dc52c5d43d02b2aa`, manifest 447
   payload files, overlay revision 3, export 52770793666) + `taming/tam12/tools/install_candidate.py`
   + `taming/tam12/evidence/candidate_bundle_manifest.json`. Exact commands:
   ```sh
   # where fleet2 admin token is available (phone: /var/jb/tmp/opencode/gh_tokens/aminegold1970-bot.token)
   git clone https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS.git /tmp/mdrg-tam12
   cd /tmp/mdrg-tam12 && git checkout -b tam12/candidate
   # from a checkout of the DG repo at agent-38/tam12:
   python3 <dg-repo>/taming/tam12/tools/install_candidate.py --mdrg /tmp/mdrg-tam12
   # (alternatively: cp -r <dg-repo>/taming/tam12/candidate/. /tmp/mdrg-tam12/)
   git add -A && git commit -m "tam12 candidate: wave-2 clean overrides + 4 IL-faithful marker fixes + UI shader preflight fixes (overlay revision 3, export 52770793666)"
   git push origin tam12/candidate
   export GH_TOKEN="$(cat /var/jb/tmp/opencode/gh_tokens/aminegold1970-bot.token)"
   gh workflow run taming-ios.yml --repo aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS \
     --ref tam12/candidate -f mode=compile -f export_run_id=52770793666 -f overlay_revision=3
   gh run list --repo aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS \
     --workflow taming-ios.yml --limit 5 --json databaseId,status,conclusion,headBranch,url,createdAt
   ```
   A ready local commit exists at `C:\taming\mdrg_tam12` (`1cd972c7` on `4fcdb108`, 452
   changed files) but `C:\taming` is local to a38 and not restored across RDPs; the repo
   bundle is the durable artifact. After dispatch, capture run ID + Unity
   compile/export logs and record exact result; report any Unity license or compile
   failure truthfully.
2. **Full 0/0 reconstruction of the 4 marker files** (follow-up wave-3 override revision 4):
   ActionEntryButton.cs 124 err/187 markers, ArinNextPanel.cs 89/121, CommandExecutor.cs
   422/1476, HStatusPage.cs 212/412 on the clean base. Helper a16 (ActionEntryButton +
   ArinNextPanel full) and a30 (CommandExecutor + HStatusPage IL audit/fixes) were still
   working and had not pushed `agent-16/help-tam12` / `agent-30/help-tam12` before
   finalisation; integrate any delivered clean 0/0 versions when available and re-run
   `verify_compile.py` + candidate build + preflight.
3. **Cascade CS0122 fix** for the 4 wave2 clean-marker targets: reconstruct/adjust
   access modifiers in producer classes (`ArinRequest`, `ArinMood`, `OrderSlotDrag`,
   `DialogueTrigger`, `FadeInOut`, `RageReaction`, `DialogueManager`) with IL evidence so
   ActionOrderManager (15), CharacterInteractionMenu (11), PoseChangeTalk (15),
   LobbyEasterEggs (1) reach 0 errors in the clean tree.
4. Helpers not yet delivered as branches at finalisation: a2 (turnkey
   build/install/publish tooling; MDRG probe + collision audit already used), a56
   (independent combined-tree Roslyn), a5/a10/a30/a16/a34 (audit/marker files). Their
   scopes are superseded by the evidence above or listed in next steps 1–3.
5. Preserve labels: `OrderMenuBuilder.cs` PARTIAL; `VersionLabel.cs`/`PoseChangeTalk.cs`
   HYPOTHESIS/UNRECOVERED; tam12 marker files MARKER-FIX ONLY; do not promote
   `wip_partial` or tam08 DemoShowcase.
