# tam12 — Helper a26: independent Roslyn rebuild, IL audit, and candidate provenance verification

Branch: `agent-26/help-tam12` (helper for owner `agent-38/tam12` @ `83a54ad0`).

## Summary

- Independently downloaded export/scripts artifacts for run `52770793666`
  (`taming-unity-export` id 18248449635, `taming-scripts` id 18249781582), built a
  fresh Roslyn harness from 271 Unity 6000.0.85f1 reference DLLs + real
  `System.Runtime.CompilerServices.Unsafe.dll` (sha256 `01748200...`), and
  reproduced the owner's clean-tree Roslyn result exactly: **15,296 -> 13,389
  errors** (-1,907), **27,567 -> 24,393 markers** (-3,174), **5 -> 0 hard
  markers**, conservation true, **0 per-file regressions** across 388 sources.
- Independently generated the 4 marker overrides from the fresh raw388 tree
  (`build_marker_overrides.py`, ilspycmd `-il` on recovered
  `Assembly-CSharp.dll`, 3,726,848 B, sha256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`); all 4
  output sha256 hashes match the owner's candidate byte-for-byte. Verified IL
  RVAs/instructions for all four fixes against the run-707 DLL.
- Audited all 447 payload files of `taming/tam12/candidate` against the claimed
  source branches and the freshly generated marker files: **447/447 sha256,
  bytes, and provenance match**, 0 extra payload files, deletions consistent (6),
  deterministic bundle (452 files, 3,949,056 B) sha256
  `82d38666faecb356a74984e74c04b57f85764c118540f480dc52c5d43d02b2aa` reproduced,
  no `wip_partial` promotion, no tam08 DemoShowcase, `LockerHotspot.cs` resolves
  to tam11.
- Independently assembled a pristine run-707 Unity project (`prepare_project.py`,
  7,190 files), applied the candidate overlay (447 files / 3,778,058 B / 6
  deletions), and ran `validate_taming_project.py`: **RESULT OK, 0 errors, 0
  warnings**, hard markers 0, dummy shaders 0, missing meta 0. Second apply is
  idempotent (`deletions=0 already_missing=6`). tam05 verify **15/15 PASS**;
  workflow invariants **11/11 PASS**.
- Built a fixture-safe marker-fix variant for the legacy tam02 `wip_partial`
  context (`build_marker_overrides_wip.py`): **13,934 -> 12,203 errors** (-1,731
  with wave2), 0 regressions, hard 5 -> 0, vs owner raw388 markers on the same
  fixture causing +27 error regressions (12,240). This confirms the owner's
  attribution of those regressions to fixture-only field/property differences
  and shows the candidate's raw388-based markers are correct for the actual
  candidate.
- MDRG push/dispatch remains blocked: independent probe with `PROJECT_TOKEN`
  (`aminegold2011-crypto`) shows repo permissions `pull=true, push=false,
  admin=false`, remote branch 404, workflow runs 0. No Unity compile is claimed.

## Findings

### 1. Clean candidate Roslyn tree (fresh artifacts, independent run)

Artifacts: scripts 3,030,339 B (388 scripts), export zip 268,011,043 B.
`Assembly-CSharp.dll` 3,726,848 B sha256 `7AB81697...` (run 707); the older run
527684 DLL `2B28D301...` has different RVAs for `CommandExecutor` lambdas and is
not the candidate export.

Baseline = raw388 (run 707) + 4 parse-only fixtures (`FertilityCycle.cs`,
`FacePartTransitions.cs`, `SelfActions.cs`, `BodyPoseController.cs` from tam02
`wip_partial`) + tam02 clean 228 Assembly-CSharp overrides.
After = baseline + tam09 2 + tam10 12 + tam11 10 + 4 tam12 marker files.

| metric | before | after | delta |
|---|---:|---:|---:|
| errors | 15,296 | 13,389 | -1,907 |
| files with errors | 141 | 122 | -19 |
| zero-error files | 247 | 266 | +19 |
| zero-error + 0 markers | 225 | 245 | +20 |
| markers | 27,567 | 24,393 | -3,174 |
| hard markers | 5 | 0 | -5 |

Per-file conservation and zero regressions all true; 20/24 wave2 targets are
0 error / 0 marker / 0 hard; 4 retain documented cascade CS0122 only
(`ActionOrderManager.cs` 15, `CharacterInteractionMenu.cs` 11,
`PoseChangeTalk.cs` 15, `WRMY/Lobby/LobbyEasterEggs.cs` 1).
Marker targets: `ActionEntryButton.cs` 127->124 errors (188->187 markers),
`ArinNextPanel.cs` 91->89 (130->121), `CommandExecutor.cs` 435->422 (1480->1476),
`HStatusPage.cs` 212->212 (413->412). Exact match to owner evidence:
`taming/tam12/agent-26/evidence/roslyn_clean_verification_a26.json`.

### 2. IL verification on run-707 `Assembly-CSharp.dll` (`ilspycmd 11.3.0.10298 -il`)

- `ActionEntryButton.HandleClick` RVA `0x2acec`, size `0x9b`: `IL_0018 brtrue
  IL_005a` (ret) when `customPress != null`; `IL_003a brtrue IL_005b` loads
  `customClick` delegate fields and ends at `IL_0096 NoteDecompilerIssue` with
  no invoke/ret in recovered IL; `IL_0049 SelectAction(actionKey)`+`ret` only
  when both are null. Owner rewrite (`if customPress != null return; if
  customClick != null { customClick(); return; } SelectAction`) matches IL; the
  `customClick(); return;` invoke/ret is a lost-IL reconstruction (high
  confidence, disclosed as marker-fix only).
- `ArinNextPanel.AddLayoutHeight` RVA `0x3dab8`, size `0x6e`: only resolved calls
  are `AddComponent<LayoutElement>()` (`IL_0009`) and `set_minHeight(height)`
  (`IL_0037`); `IL_003c..0069` are two unresolved metadata loads
  (`Il2CppClass<LayoutElement> +398/+3A0`), `Indirect jump: v78`, and missing
  ret. Owner keeps only the two resolved operations; `preferredHeight` is
  unproven and correctly not added.
- `CommandExecutor.<>c__DisplayClass18_0.<StartOutfitChangeFlow>b__2` RVA
  `0x1f0d54` and `b__3` RVA `0x1f0dbc`, size `0x59` each: load
  `onOutfitChange` then `onFinish`; both invokes + ret lost (`Indirect call v4`,
  `Indirect jump v52`). Owner rewrites both lambdas to `onOutfitChange();
  onFinish();`; no other CommandExecutor markers were altered (1476 remain).
- `WRMY.Lobby.HStatusPage.Refresh` RVA `0x177244`, size `0x705`: `IL_06f6
  brtrue IL_052d`; true path sets `_content` size/anchored position and
  `_scroll.verticalNormalizedPosition` then branches to `IL_0593 ret`; false path
  `IL_06fb` is the Cpp2IL "non empty stack (-58)" warning stub with no ret.
  `IL_05ef` is reached by earlier branches, so the false path must `return;`
  (owner fix) rather than fall through.

All 4 generated raw388 marker outputs match candidate hashes: AE `71cb2422...`,
AN `79040dd9...`, CE `6be16383...`, HS `9308e48b...`.

### 3. Candidate payload/provenance audit (owner `83a54ad0`)

`audit_candidate_provenance.py` result (evidence
`candidate_provenance_a26.json`): 452 files, 3,949,056 B, bundle sha
`82d38666...` matches owner manifest; 447 payload files, 3,778,058 B, 95 add /
352 replace, 447/447 sha+bytes+source match; labels registered for 4 marker files
+ `OrderMenuBuilder.cs`; deletions 6 consistent between `manifest.json` and
`deletions.json` (key `delete`); 0 hard markers in all 261 candidate `.cs`; no
`wip_partial` content promoted (4 marker files match raw388-based generator, not
wip copies); no tam08 files; `LockerHotspot.cs` = tam11.

Provenance mapping verified: tam02 233 (236 branch `.cs` minus superseded
LockerHotspot, `AssemblyInfo.cs`, `_PrivateImplementationDetails_.cs`), tam04
94, tam05 91 + tam05-scene 1 (MassageRoom matches tam07 base candidate
`9173c31b...`), tam09 2, tam10 12, tam11 10, tam12-markers 4. 10 tam05 files
(7 `.mat`, 3 `.shadergraph.meta`) carry GUIDs normalized by applying tam05 to
export run 707 (e.g. shadergraph meta guid `b363bec5...`); they match the tam07
base candidate and pass tam05 verify/preflight. The 2 UI shaders match a52's
comment-only fixes (`446fa7f5...`, `566dcf2d...`).

### 4. Fresh project preflight / tam05 / invariants

- `prepare_project.py` on run-707 export: `Prepared UnityProject: 386 scripts,
  24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`; 7,190 files.
- Candidate `apply_taming_overlay.py`: `overlay OK: files=447 bytes=3778058
  deletions=6 already_missing=0`; second run `deletions=0 already_missing=6`.
- `validate_taming_project.py`: `RESULT: OK (0 warning(s))`, errors `[]`,
  warnings `[]`; hard_marker_files 0 / occurrences 0; dummy_shaders 0; zero_byte
  0; missing_cs_meta []; scripts_cs 386; firstpass_cs 9; plugin_dlls 24;
  plugin_metas 24; scenes 9.
- `verify_overlay.py` (tam05 manifest/overlay): `VERIFY PASS (15/15 checks)`,
  includes `massage_room_scene_patch` sha `9173c31b...`, `ui_material_contracts`,
  GUID preservation.
- `check_workflow_invariants.py`: `RESULT: PASS (11/11 checks passed)` (YAML
  parsed, export default 52770793666, overlay_revision 3, deletions support,
  cache key scoped, compile log gates).

### 5. Legacy `wip_partial` fixture note

The tam09/tam10/tam11 validation context uses tam02 `wip_partial` (110 files) as
a compile fixture, where the 4 marker files are tam02 partial copies with field
renames (e.g. `Rect.height`, `Button.onClick`, dropped `base._002Ector()`).
Overlaying raw388 marker files there regresses errors (AE +3, CE +10, HS +14;
12,214 -> 12,240 with wave2). Our `build_marker_overrides_wip.py` patches the
wip_partial copies instead: 13,934 -> 12,203 errors (-1,731), 139 files -> 118,
zero-error 249 -> 270, zero+0mk 226 -> 249, markers 27,540 -> 24,364, hard 5 -> 0,
conservation true, 0 regressions; per-file deltas AE 121->118, AN 90->88, CE
408->402, HS 195->195. This variant is fixture-only and must not replace the
candidate's raw388 overrides; it is useful only if the legacy fixture tree is
ever compiled again.

### 6. MDRG handoff blocker (independently confirmed)

`GET /repos/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS` with
`PROJECT_TOKEN` returns user `aminegold2011-crypto`, permissions
`{admin:false, maintain:false, push:false, triage:false, pull:true}`; branch
`tam12/candidate` 404; workflow `taming-ios.yml` id 474306483 active with
`runs_total: 0`. No fleet2 admin token exists on this RDP. Push + dispatch must
be done by the phone/fleet2-token holder using owner's `install_candidate.py` /
bundle.

Minor non-blocking doc nits: candidate manifest source string says tam02 has
"234 Assembly-CSharp .cs" (actual branch: 228 Assembly-CSharp + 8 DOTween = 236
`.cs`, candidate uses 225 + 8 = 233); candidate README says generator
`taming/tam12/build_candidate.py` (actual `taming/tam12/tools/build_candidate.py`).
`Hstatus2Manager.cs` (4) / `MeasureManager.cs` (10) carry inherited comment-only
`//IL_` tokens, unchanged and not hard markers.

## Changes

All added on `agent-26/help-tam12`:

- `taming/tam12/agent-26/audit_candidate_provenance.py` — deterministic
  bundle/manifest/source-branch/deletion/label/marker/wip-promotion audit tool.
- `taming/tam12/agent-26/build_marker_overrides_wip.py` — wip_partial fixture-safe
  marker override generator (IL evidence in docstring, strict hash/marker checks).
- `taming/tam12/agent-26/evidence/` — `candidate_provenance_a26.json`,
  `roslyn_clean_verification_a26.json`, `roslyn_clean_before_a26.json`,
  `roslyn_clean_after_a26.json`, `roslyn_legacy_wip_verification_a26.json`,
  `marker_overrides_wip_a26.json`, `markers_raw388_a26.json`, `preflight_a26.json`,
  `tam05_verify_a26.json`, `workflow_invariants_a26.json`, `mdrg_probe_a26.json`.
- `reports/helpers/tam12-agent-26.md` (this report).

No candidate, owner branch, or original game binary was modified or committed.

## Verification

Commands run (Windows PowerShell, `.NET SDK` csc via Roslyn harness, Python
3.12, `ilspycmd 11.3.0.10298`):

```powershell
# marker generation from fresh raw388 (run 707)
python ...\taming\tam12\tools\build_marker_overrides.py `
  --raw388 C:\taming\s527707-raw\Assets\Scripts\Assembly-CSharp `
  --out C:\taming\a26\markers_raw388 --json-out C:\taming\a26\markers_raw388.json

# clean candidate Roslyn verification (388 sources, 271 refs)
python ...\taming\tam12\tools\verify_compile.py `
  --raw388 C:\taming\s527707-raw\Assets\Scripts\Assembly-CSharp `
  --fixture-dir C:\taming\a26\parse_fixtures --fixture-label "4 parse-only fixtures..." `
  --baseline tam02=...\wt_a26_tam02\taming\overrides\Assets\Scripts\Assembly-CSharp `
  --wave2 tam09=... --wave2 tam10=... --wave2 tam11=... `
  --marker-dir C:\taming\a26\markers_raw388 `
  --work C:\taming\a26\work_clean --out-dir C:\taming\a26\clean `
  --refs C:\taming\unityrefs\refs2 `
  --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll

# legacy wip fixture variant
python ...\build_marker_overrides_wip.py --wip-partial ...\tam02\wip_partial\Assets\Scripts\Assembly-CSharp `
  --out C:\taming\a26\marker_overrides_wip --json-out C:\taming\a26\marker_overrides_wip.json
python ...\verify_compile.py ... --tam02-wip ... --marker-dir C:\taming\a26\marker_overrides_wip ...

# fresh project assembly + preflight + tam05 + invariants
python C:\taming\mdrg_scripts\prepare_project.py C:\taming\e527707\taming-unity-export.zip C:\taming\a26\unity_pristine
python ...\candidate\scripts\taming\apply_taming_overlay.py ...\candidate\taming-overrides C:\taming\a26\unity_candidate --manifest ...
python C:\taming\mdrg_scripts\validate_taming_project.py C:\taming\a26\unity_candidate --json-out C:\taming\a26\preflight_a26.json
python ...\wt_a26_tam05\taming\assets\verify_overlay.py --project C:\taming\a26\unity_candidate --manifest ...\tam05_manifest.json --overlay-dir ...\overlay --json-out ...
python ...\tools\check_workflow_invariants.py --workflow ...\candidate\.github\workflows\taming-ios.yml --overlay-script ... --deletions ...

# provenance audit
python repo\taming\tam12\agent-26\audit_candidate_provenance.py --candidate ...\candidate `
  --work C:\dgps4-a26\work --markers C:\taming\a26\markers_raw388 `
  --raw388 C:\taming\s527707-raw\Assets\Scripts\Assembly-CSharp --json-out ...
```

Results: clean Roslyn 15,296 -> 13,389 / -3,174 markers / -5 hard / conserved /
0 regressions; legacy wip 13,934 -> 12,203 / 0 regressions; provenance
`all_payload_sha_and_provenance_ok=true`, 447/447; bundle sha `82d38666...`;
preflight OK 0/0; tam05 15/15; invariants 11/11; second overlay apply
idempotent. Failures observed: MDRG branch/dispatch blocked by token permissions
(no push attempted); a16/a30 helper branches were not present on origin at
verification time; no Unity compile/IPA run was possible without fleet2 token.

## Handoff / Next steps

1. Phone/fleet2-token holder: push `taming/tam12/candidate` (or
   `taming/tam12/agent-2/candidate`) to MDRG and dispatch `taming-ios.yml`
   `mode=compile export_run_id=52770793666 overlay_revision=3`; capture run ID
   and Unity logs before claiming any compile/IPA result.
2. When a16/a30 publish `agent-16/help-tam12` / `agent-30/help-tam12`, integrate
   any full 0/0 reconstructions of the 4 marker files (or the 4 cascade CS0122
   producer classes) as overlay revision 4, then re-run our provenance audit and
   clean-tree Roslyn verification.
3. Keep the 4 marker files labelled MARKER-FIX ONLY/PARTIAL; do not promote tam02
   or tam09/tam10 `wip_partial`; do not include tam08 DemoShowcase.
