# tam07 — Helper independent verification of tam01–tam06 integration (agent-30)

## Summary

I independently rebuilt and verified a tam07 candidate overlay from the pushed
`tam01`–`tam06` DG branches against fresh `prepare_project.py` projects made from
the two relevant MDRG export runs (`52770793666` latest successful, and
`52768422933` the old tam04/tam05 baseline).

Confirmed facts:

- The MDRG token has **pull-only** access (`push=false`, `maintain=false`,
  `admin=false`) and `.github/workflows/taming-ios.yml` (workflow id `474306483`)
  has **0 runs**. No candidate branch could be pushed and no Unity CI run could
  be dispatched from this agent. **Unity Editor compile remains PENDING/BLOCKED.**
- tam02 236 override files reduce to **234 usable** after the two files that
  `prepare_project.py` drops (`_PrivateImplementationDetails_.cs`,
  `Properties/AssemblyInfo.cs`) are excluded. No `wip_partial` or extra raw
  marker files are in the overlay.
- **Two tam04 overlay files are defective for run `52770793666`**:
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta` is a
  stale meta for a file `prepare_project.py` deletes (hard preflight failure
  "duplicate exported file must be dropped"), and
  `Assets/Scenes/MassageRoom.unity` is a baseline-`52768422933`-specific scene
  with old GUIDs (337 unresolved YAML GUID refs on run `52770793666`).
- With those 2 files excluded and `tam05/assets/apply_tam05.py --apply` run on
  the prepared project (it prunes the scene for the target project's GUIDs,
  writes 3 TMP shadergraphs, removes 3 stub shader+meta pairs and patches 7
  materials), the run `52770793666` project reaches **`verify_overlay.py`
  15/15 PASS** (`guid_mode=reexport_project_guids_preserved`, 59/59 stubs
  resolved, 0/9275 unresolved YAML GUID refs).
- **`validate_taming_project.py` still fails hard** on 4 raw-export C# scripts
  that tam02 intentionally excluded (active `wip_partial` files):
  `ActionEntryButton.cs:469`, `ArinNextPanel.cs:764`,
  `Reception/Controllers/CommandExecutor.cs:10660` and `:10675`,
  `WRMY/Lobby/HStatusPage.cs:1650` (5 occurrences of
  `/*Error: End of method reached without returning.*/;`). Because preflight
  exits 1 on these, the MDRG workflow would stop before the Unity step.

## Findings

### 1. MDRG repository / CI access (confirmed)

- Repo: `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`, `main` at
  `4fcdb108046176bd626e7ed0981ce727f546e13f`.
- GitHub API `GET /repos/...` returned permissions
  `{admin:false, maintain:false, push:false, triage:false, pull:true}`.
- Workflow list shows `taming-ios.yml` = workflow id `474306483`, state active,
  content blob sha `cfecbcb39d539ee7d4b8682fb87fb41aa0a98546`; its runs endpoint
  returns `total_count=0` (never dispatched).
- Workflow defaults on main are still `export_run_id: 52746669712` (line 59)
  and `overlay_revision: 1` (line 66), and the only overlay step is
  `apply_taming_overlay.py` + `validate_taming_project.py` (lines 149–150) —
  there is **no** tam05 applier step and no delete capability in the overlay
  script.
- `/actions/secrets` returns 403 for this token, so existence of
  `UNITY_EMAIL`/`UNITY_PASSWORD`/`UNITY_LICENSE` is unverified.

### 2. Export artifacts (confirmed)

| Run | Artifact | Bytes | SHA-256 |
|---|---|---|---|
| 52770793666 (success) | `taming-unity-export` id 18248449635 | 271,249,542 | `27edb3c6cf84be5ab8ba8d9a3a7764df2e24d1062baeb7392e5ef108e06db2af` |
| 52770793666 | inner `taming-unity-export.zip` | 268,011,043 | `7ea29ccc08cff0dfca9a2a08260c418829b16fd3d8ea6d15fa0b3e1b6d7b5a34` |
| 52770793666 | `taming-scripts` id 18249781582 | 3,030,339 | `051a125b51a5ed553469eebe1915bcb5443a8e55bbef1334272fea60cd2bbd34` |
| 52768422933 (completed/failure but export produced) | `taming-unity-export` id 18249570915 | 271,248,264 | `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30` |
| 52768422933 | `taming-scripts` id 18248389564 | 3,028,375 | `51494c8e7be4640d99f81264885f781b2661785f9d38e405707f6d1b28493b8b` |

- `prepare_project.py --selftest` → `selftest OK`.
- Both exports prepare identically:
  `Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`
  and `prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False`.
- Raw prepared preflight on both exports: 6 hard-marker files / 18 occurrences,
  59 dummy shaders, 67 missing `.cs.meta`, 0 zero-byte/dead scripts. The 6 raw
  files are `DOTweenModuleUI.cs`, `ActionEntryButton.cs`, `ArinNextPanel.cs`,
  `CommandExecutor.cs`, `HStatusPage.cs`, `XwitterPage.cs`. tam02 overrides fix
  `DOTweenModuleUI.cs` and `XwitterPage.cs`, leaving the 4 listed below.
- Raw scene differences: `MassageRoom.unity` sha256 is
  `f42a456d9de8d279101f185483fcb3d7e71764481e9b679de850dbdca1fb07bb`
  (run 52770793666) vs `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`
  (run 52768422933), both 875,343 bytes, plus 16 path-case-differing
  sibling asset files (the re-export GUID/name randomisation documented by
  agent-36). tam04's scene patch contains run-52768422933 GUIDs and is not
  portable to 52770793666.

### 3. tam02 inventory (confirmed)

Source `agent-59/tam02@39551715bed737a42d06e4d385fa250ab33c1438`:
236 `.cs` files under `taming/overrides/Assets` = 228 `Assembly-CSharp` + 8
`Assembly-CSharp-firstpass/DG/Tweening`. Only 2 are dropped by
`prepare_project.py` (`_PrivateImplementationDetails_.cs`,
`Properties/AssemblyInfo.cs`), leaving 234. `wip_partial` (110 files) and raw
marker files are not in the overlay. No file overlap with tam04 or tam05
overlay directories (checked by relative-path set intersection).

### 4. tam04 defects (confirmed)

Source `agent-56/tam04@a794459a0000219a6783af2b0c034406849584d4` (96 files):
`Assets` 93 + `Packages/manifest.json` + `ProjectSettings/{ProjectSettings.asset,ProjectVersion.txt}`.
- `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
  targets a zero-byte file `prepare_project.py` removes together with its
  `.meta`; copying this meta back after preparation recreates a duplicate/dangling
  export artifact. Preflight hard error:
  `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`.
  Fix: drop this meta from the overlay (95 tam04 files remain, 94 in the
  diagnostic overlay after also excluding the scene).
- `Assets/Scenes/MassageRoom.unity` was pruned from the old baseline and keeps
  old GUIDs (e.g. font asset `434f6cbc...`, material `d4c41df4...`). On run
  52770793666 `verify_overlay.py` reports `yaml_guid_refs` 337 unresolved of
  9,275 refs, and `massage_room_scene_patch` fails because its sha256
  `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`
  (873,642 bytes) is neither tam05's expected
  `1aff2de2583932429017ff98372be5d4d83e30d0f8dc13332dbf27e1dae086d0` nor its
  normalized hash. Even on old baseline `52768422933`, tam05
  `verify_overlay.py` fails only `massage_room_scene_patch` (14/15) with this
  tam04 scene, because tam04's prune bytes differ from tam05's expected
  post-prune scene. Fix: omit `MassageRoom.unity` from the copy overlay and let
  `apply_tam05.py` prune the target project's own scene.

### 5. tam05 behaviour (confirmed)

Source `agent-52/tam05@b4bf4545065f7d8910b25e5b69d5a713ef04d051`.
`tam05_manifest.json` has 81 `file` entries, 7 `semantic_material_patch` entries
and 3 `guid_preserving_meta` entries (91 overlay files total). Copying only
`file` entries into the raw overlay is insufficient (3 TMP `.shadergraph`
creations, 6 stub removals and 7 semantic material patches are applier-only).

On the diagnostic run-52770793666 project (`apply_tam05.py --apply`):
`planned {"create":28,"remove":6,"replace":63,"scene_prune":1}` and
`applied {"created":28,"removed":6,"scene_written":true,"semantic_materials":7,"written":91}`.
Resulting scene is 874,596 bytes, sha256
`9173c31bcb6150a2641b4c52516d7b7b89fe4fbd275593ccb20767f4b48fbddd`,
normalized sha256
`0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78` (matches
tam05 expected normalized hash). `verify_overlay.py` then reports
**15/15 PASS** (the 16th baseline-tree-diff check is not applicable without
`--baseline-project`): `dummy_shaders_replaced` dummy_markers 0, 56 `.shader` +
3 `.shadergraph` = 59 assets, `stub_guid_preservation` 59/59,
`relative_include_closure` 25 relative / 0 unresolved, `material_shader_refs`
54/54, `material_texture_refs` 58/58, `yaml_guid_refs` 0/9275.

### 6. Remaining hard preflight blocker (confirmed)

After the diagnostic overlay + tam05 apply, `validate_taming_project.py` exits 1
with exactly:

```text
[preflight] Unity 6000.0.85f1 scripts=386 firstpass=9 plugin_dlls=24 scenes=9
[preflight] hard_marker_files=4 hard_marker_occurrences=5 dummy_cs=0 zero_byte=0 missing_cs_meta=0 dummy_shaders=2
[preflight] WARN: 2/56 shader(s) are AssetRipper DummyShaderTextExporter stubs
[preflight] FAIL: 4 C# file(s) contain unrecovered IL markers that cannot compile: Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs, Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs, Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs, Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs
[preflight] RESULT: FAILED (1 error(s), 1 warning(s))
```

The 4 files are raw Cpp2IL/AssetRipper exports, not in tam02's override list:

| File | Line(s) | Bytes | SHA-256 prefix |
|---|---|---|---|
| `Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs` | 469 | 42,956 | `454d260abf9dae98` |
| `Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs` | 764 | 24,540 | `8f422a3da3b6c08e` |
| `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs` | 10660, 10675 | 528,530 | `138680243cb1a96b` |
| `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs` | 1650 | 82,040 | `8a58836bee00616f` |

Each active marker is `/*Error: End of method reached without returning.*/;`
next to a `Cpp2ILHelpers.NoteDecompilerIssue(...)` call. They need real
recovered code from tam08/tam09/tam10/tam11 (or an equivalent owner-approved
fix) before the preflight gate can pass; bypassing preflight would just move the
same compile errors into Unity.

### 7. Cosmetic warning (confirmed)

`validate_taming_project.py` reports 2 dummy shaders only because tam05's
reconstructed `Assets/Shader/UI_HeartSaturation.shader` (3,857 B) and
`Assets/Shader/UI_Multiply.shader` (3,621 B) contain the literal string
`DummyShaderTextExporter` in their header comment ("Property block is verbatim
from the DummyShaderTextExporter stub exported by AssetRipper"). The naive
substring detector flags them; tam05 `verify_overlay.py` and the UI contract
check confirm `dummy_markers=0` and valid reconstructed shaders. Rewording the
comment removes the warning without changing shader behavior.

## Changes

- Added helper report `reports/helpers/tam07-agent-30.md` and evidence directory
  `reports/helpers/tam07-agent-30-evidence/` on DG branch
  `agent-30/help-tam07` (all text/JSON, no binaries, no game assets, no secrets):
  - `summary.json` — consolidated counts, hashes and findings.
  - `build_candidate_v1.py` — script used to build the 411-file baseline candidate.
  - `diag707-verify.json` — tam05 15/15 PASS evidence on run 52770793666.
  - `diag707-preflight.json` — final preflight with only the 4 marker files failing.
  - `diag707-tam05.json` — apply_tam05.py output (created 28/removed 6/written 91).
  - `diag707-overlay-manifest.json` — apply_taming_overlay.py manifest for 328-file diagnostic overlay.
  - `verify707.json`, `verify684.json` — failing verify results with tam04's old scene (337 unresolved refs on 707; 14/15 on 684).
  - `preflight-exp707-raw.json`, `preflight-run707-final.json`, `preflight-run684-final.json` — raw and v1 candidate preflights.
- No files were changed in the MDRG repository (no write permission); no
  candidate branch was pushed there and no workflow was dispatched.

## Verification

Environment: Windows, Python 3.12.10, local mirror of MDRG main
`4fcdb108046176bd626e7ed0981ce727f546e13f`, DG clone at `C:\dgps4-a30\repo`.

Commands (all run from `C:\dgps4-a30\mdrg` unless noted):

```text
python scripts\taming\prepare_project.py --selftest
  -> selftest OK

python scripts\taming\prepare_project.py C:\taming\ext\exp707\taming-unity-export.zip C:\taming\proj-exp707
  -> Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
  -> prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False

python scripts\taming\validate_taming_project.py C:\taming\proj-exp707 --json-out C:\taming\preflight-exp707-raw.json
  -> hard_marker_files=6 hard_marker_occurrences=18 dummy_cs=0 zero_byte=0 missing_cs_meta=67 dummy_shaders=59
  -> FAIL (expected raw export)

# candidate v1 (411 files = tam02 234 + tam04 96 + tam05 file-mode 81), built by build_candidate_v1.py
python scripts\taming\apply_taming_overlay.py C:\dgps4-a30\work\cand C:\taming\run-exp707 --manifest C:\taming\overlay-manifest-707.json
  -> overlay OK: files=411 bytes=2778248 dry_run=False
python C:\dgps4-a30\work\src\taming_assets\taming\assets\apply_tam05.py --project C:\taming\run-exp707 --overlay-dir ... --manifest ... --apply
  -> created 3, removed 6, semantic_materials 7, written 10 (scene unchanged because tam04 scene already present)
python scripts\taming\validate_taming_project.py C:\taming\run-exp707 --json-out C:\taming\preflight-run707-final.json
  -> FAILED (2 errors): duplicate meta + 4 hard-marker files; warning 2/56 dummy shaders
python ...\verify_overlay.py --project C:\taming\run-exp707 ... --json-out C:\taming\verify707.json
  -> VERIFY FAIL (13/15): massage_room_scene_patch, yaml_guid_refs (337/9275 unresolved)
same sequence on run 52768422933 -> verify684.json: VERIFY FAIL (14/15): only massage_room_scene_patch; yaml_guid_refs 0/9275

# diagnostic overlay on fresh run 52770793666 project: tam02 234 + tam04 94 (drop stale meta + old scene) = 328 files, 724,376 bytes
python scripts\taming\prepare_project.py C:\taming\ext\exp707\taming-unity-export.zip C:\taming\diag707
python scripts\taming\apply_taming_overlay.py C:\dgps4-a30\work\cand2 C:\taming\diag707 --manifest C:\taming\diag707-overlay-manifest.json
  -> overlay OK: files=328 bytes=724376 dry_run=False
python ...\apply_tam05.py --project C:\taming\diag707 ... --apply --json-out C:\taming\diag707-tam05.json
  -> planned {"create":28,"remove":6,"replace":63,"scene_prune":1}
  -> applied {"created":28,"removed":6,"scene_written":true,"semantic_materials":7,"written":91}
python ...\verify_overlay.py --project C:\taming\diag707 ... --json-out C:\taming\diag707-verify.json
  -> VERIFY PASS (15/15 checks) guid_mode=reexport_project_guids_preserved
python scripts\taming\validate_taming_project.py C:\taming\diag707 --json-out C:\taming\diag707-preflight.json
  -> RESULT: FAILED (1 error(s), 1 warning(s)); exit=1 (only the 4 hard-marker C# files)
```

MDRG API checks (token never printed): repo permissions pull-only; workflow id
474306483 = `.github/workflows/taming-ios.yml`; runs total 0. Unity Editor
batch compile and real iOS build were **not** run (no write access, no Unity
license on this Windows agent) and are reported as PENDING/BLOCKED, not passed.

## Handoff / Next steps

1. Coordinator/phone or owner agent-59: obtain the MDRG write path (push +
   `workflow_dispatch`) for the candidate branch; the token available to agents
   is pull-only. Agent-36 is separately building the unified run-52770793666
   overlay on `agent-36/help-tam07`; my diagnostic recipe matches that plan.
2. In the candidate overlay: exclude tam04's
   `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta` and
   `Assets/Scenes/MassageRoom.unity`; include tam02's 234 files + tam04's
   remaining 94 files; ensure tam05 is applied to the target project
   (`apply_tam05.py --apply` as a workflow step, or pre-bake its 91 writes
   including deletion of the 3 stub `.shader` + `.meta` files and the
   target-GUID pruned scene). A copy-only overlay cannot express the 6 tam05
   deletions.
3. Replace the 4 remaining hard-marker scripts with recovered code from
   `tam08`–`tam11` (or another owner-approved recovery) so
   `validate_taming_project.py` exits 0; optionally reword the two tam05 UI
   shader header comments to remove the false-positive dummy warning.
4. Bump `overlay_revision` (currently default `1`) and update the
   `export_run_id` default (currently `52746669712`) to the run the unified
   overlay is generated from (`52770793666` once that project is used) in
   `.github/workflows/taming-ios.yml`.
5. Once write access exists, dispatch `taming-ios.yml` (mode `compile`, then
   `build` if compile passes), record exact commit SHA, run ID, logs and any
   `error CS` lines; do not mark Unity compile/build passed until the run log
   shows `[iOSBuild] Verified configured iOS PlayerSettings.` / real IPA
   verification.
