# tam04 helper (agent-34) — deterministic missing `.cs.meta`, MassageRoom orphan wiring, cross-check

## Summary

Completed the disjoint tam04 helper slice agreed with owner `agent-56`:
deterministic `.cs.meta` generation for the NEW real ILSpy export (workflow run
52768422933, artifact 18249570915), repair of the 5 orphan `MonoBehaviour`
documents in `Assets/Scenes/MassageRoom.unity`, and meta/GUID/scene/build-list
cross-checks. Per the owner's 14:49 chat instruction, deliverables are under
`taming/tam04/helpers/agent-34/` (not the copy-only overlay root
`taming/project/`) plus this report; nothing outside those paths is modified.

On a fresh project prepared with `scripts/taming/prepare_project.py` at CI main
`4fcdb10`, `fix_meta_scene.py --apply` writes all **67 missing `.cs.meta`** files
and removes **5 orphan components** `[1108, 1388, 1209, 1333, 1412]`:
`missing_cs_meta 67 -> 0`, unresolved non-builtin YAML GUIDs `2 -> 0`,
missing `m_Script` `3 -> 0`, unresolved `m_Script` GUIDs `2 -> 0`,
`MassageRoom.unity` `e0e3670c…` (875343 B, 1506 docs, 483 MBs) ->
`21fa84cb…` (873642 B, 1501 docs, 478 MBs), `--check` exits 0 with 0 failures,
and re-apply is a no-op. Both export profiles (NEW 67 metas, legacy 11 metas)
also pass the self-contained `--selftest` and literal `metas/` + `git apply`
patch path.

## Findings

### Export / prepared-project count reconciliation

The NEW export has three different missing-meta counts depending on what was
dropped before the count:

| Baseline | `.cs` | Existing `.cs.meta` | Missing `.cs.meta` | Breakdown |
| --- | ---: | ---: | ---: | --- |
| Raw NEW export zip (`inner-export-new.zip`, 268,010,617 B, sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`) | 398 | 329 | 69 | 66 ACS + 3 firstpass, including 2 `AssemblyInfo.cs` and the 0-byte `_PrivateImplementationDetails_.cs` |
| NEW + CI main `4fcdb10` (`prepare_project.py`: `extracted=7194 dropped=5 plugin_metas_patched=24`) | 396 | 329 | **67** | 64 ACS + 2 firstpass + 1 Editor (`Assets/Editor/iOSBuild.cs`); drops 2 `AssemblyInfo.cs`, `_PrivateImplementationDetails_.cs`, `UnityConsentModule.dll` (+ existing `.meta`) and installs `iOSBuild.cs` |
| NEW + CI `8a37e22` (owner overlay `259a48c` baseline) | 397 | 329 | 68 | 65 ACS + 2 firstpass + 1 Editor; kept zero-byte `_PrivateImplementationDetails_.cs` and generated a meta for it |
| Legacy run 52746669712 + `4fcdb10` (compatibility only) | 340 | 329 | **11** | 9 ACS + 1 firstpass + 1 Editor |

- Existing `.cs.meta`: 329/329 are LF with trailing newline; 328/329 are
  byte-identical to the 278-byte `MonoImporter` template (the sole existing
  exception, `Assets/Scripts/Assembly-CSharp/Reception/Controllers/LangManager.cs.meta`,
  has pre-existing `executionOrder: -100` and is left untouched). Modal
  `timeCreated` is `1798640797` for NEW and `1798632873` for legacy.
- Generated GUIDs use `md5("taming-tam04-csmeta-v1:" + posix_relative_path)`,
  32 lowercase hex. All 67 NEW and 11 legacy GUIDs are unique and have **0
  collisions** against the 3552 existing GUIDs in each export. Every emitted
  meta is 278 B, LF, trailing newline, no CRLF.
- Raw export is 398 `.cs`; `prepare_project.py@4fcdb10` drops 3 `.cs`
  (2 `AssemblyInfo.cs` + `_PrivateImplementationDetails_.cs`) and installs
  `Assets/Editor/iOSBuild.cs`, giving 396 `.cs` and 69 - 3 + 1 = 67 missing
  metas. Current `validate_taming_project.py` lists both
  `_PrivateImplementationDetails_.cs` and `.cs.meta` in `DROPPED_FILES`.

### MassageRoom.unity orphan components

All 5 removed documents are unrecoverable, contain only the 10 base
MonoBehaviour fields (**0 serialized fields**), and are referenced only by their
owning GameObject's `m_Component` entry (confirmed by reference token counts
before removal):

- `&1108` on GO `&71` `ActionOrder` — unresolved GUID `dbbf95a7d8276e45c738f588a71798c2`
- `&1388` on GO `&308` `Debug` — unresolved GUID `b59dea4edaf6998877c99268e575505e`
- `&1209` on GO `&157` `Text_Rage (1)`, `&1333` on GO `&268` `Text_Rage`,
  `&1412` on GO `&330` `Text_Rage (1)` — `m_Script: {fileID: 0}`

Evidence for the two unresolved GUIDs: `export.log` reports "Could not read
MonoBehaviour structure for `MassageDebugTool` / `LanguageDebugSwitcher`. Reason:
Script ID is invalid"; `taming/AuxiliaryFiles/path_id_map.json` lists both as
`MonoScript` objects in `globalgamemanagers.assets` (PathID 1152 index 1110,
PathID 1843 index 1801); neither name occurs (ASCII or UTF-16) in
`Assembly-CSharp.dll` (NEW sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`,
3,724,800 B; legacy `7b7b0ce3…`, 4,066,304 B) or any of the 72 exported game
assemblies. Pairing GUID to type name remains a hypothesis (both GUIDs are
removed). No replacement script/behaviour is invented; GameObjects 71/308 and
all sibling components remain.

### Integrity cross-check (fresh NEW baseline -> after)

- 1690 YAML files scanned: unresolved non-builtin GUIDs 2 -> 0 (the two GUIDs
  above only); 40 builtin-placeholder GUIDs (`e000…`/`f000…`) are expected and
  unchanged (28 + 12).
- 9 scenes + 34 prefabs scanned for `m_Script`: missing 3 -> 0 and unresolved
  2 -> 0 (all 5 were in `MassageRoom.unity`; no other scene/prefab issues).
- EditorBuildSettings: 9 scenes enabled in expected order, all 9
  `guid == scene .meta guid`, files/metas present (NEW export re-randomized all
  9 scene GUIDs vs old export; no stale-GUID overlay used).
- 386 Assembly-CSharp scripts, 24 plugin DLLs with `Editor: enabled: 1`,
  all 8 current dropped paths absent, Unity `6000.0.85f1`.
- Tree diff after Python `--apply` is exactly 67 added `.cs.meta` files and
  `Assets/Scenes/MassageRoom.unity`; no other file changed or removed
  (baseline 7190 files -> 7257 files). Legacy tree diff is exactly 11 added
  metas + the scene.

### Owner overlay `259a48c` cross-check on CI main `4fcdb10` (failure)

Owner branch `origin/agent-56/tam04` commit `259a48c` was built on the older
`prepare_project.py@8a37e22` baseline (`dropped=4`, 397 `.cs`, 68 missing
metas). Applying that overlay to a fresh project prepared with current CI main
`4fcdb10` copies 96 files and adds the now-orphan
`Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
(278 B, sha256 `14b79ed9eac7768a858f2d783b5ddb95cc27ac94bf1c841e24c24e653e7145d4`).
Observed on the fresh copy:

- `validate_taming_project.py` exits 1:
  `FAIL: duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
  plus the 6 upstream tam02 hard-marker files (59 tam05 shader warnings).
- Owner `verify_project.py` exits 1:
  `FAIL (95 checks, 1 failures, cs=396 plugin_dlls=24 scenes=9)`,
  failure `scripts.zero_byte_has_meta: None`.

This was reported to the owner in `#tam04`. The owner overlay should be rebased
on `4fcdb10` by dropping that single `.meta` (96 -> 95 overlay files; 67
generated metas) and updating its manifest/verifier expects from 397/68 to
396/67. That failure is in the owner overlay, not in this helper's outputs.

## Changes

All files are text (scripts/metas/json/patch/markdown); no original game
binaries, DLLs, media, archives or tokens are committed.

| File | Bytes | SHA256 | Purpose |
| --- | ---: | --- | --- |
| `taming/tam04/helpers/agent-34/fix_meta_scene.py` | 81079 | `3d3041476e5ef81964b513d02a3b158018fd29965577ee0f5966be5d60b9408f` | Stdlib-only audit/apply/check/manifest/metas/selftest tool; supports NEW 67-meta and legacy 11-meta profiles; 8-path CI drop contract; partial tam05 state supported |
| `taming/tam04/helpers/agent-34/manifest.json` | 25633 | `0967a39f7d6d3af56353adea4be279797a54940135faf09cb268c452bec3c389` | Canonical NEW export manifest: 67 metas, 5 removed components, before/after hashes, evidence, CI contract |
| `taming/tam04/helpers/agent-34/MassageRoom.unity.patch` | 3722 | `298e27db402d5f85549e7f7bfd35a87c13547b319142b96793b24a32decbd38b` | NEW baseline `e0e3670c…` -> `21fa84cb…` unified diff (139 lines) |
| `taming/tam04/helpers/agent-34/metas/` | 67 files, 18626 | manifest-checked 67/67 | Literal NEW `.cs.meta` files mirroring project paths |
| `taming/tam04/helpers/agent-34/manifest-old-export.json` | 11223 | `673af406ef4ddc227c17b0f792dd7e833901ce6e47333b9c0e98aed9ec8a2c29` | Legacy export run 52746669712 manifest (11 metas) |
| `taming/tam04/helpers/agent-34/MassageRoom.old-export.unity.patch` | 3722 | `439ccd2cd929078adcf2694142b907fec325c78bda736ac6f033586f0c7c1ec8` | Legacy baseline `68637c62…` -> `9f6ce057…` unified diff |
| `taming/tam04/helpers/agent-34/metas-old-export/` | 11 files, 3058 | manifest-checked 11/11 | Literal legacy `.cs.meta` files |
| `taming/tam04/helpers/agent-34/README.md` | 10947 | `3fc2f4a19a5e55936b01ad19abeeb4a85f838c18c27a102fb5db5c76635e3be6` | Usage, counts reconciliation, verification, owner-overlay note |
| `taming/tam04/helpers/agent-34/evidence/verification-summary.json` | 15571 | `ba2b7fff66f0ad039f67a3ba18a1a4537f9ce2aa9d6178942a710c943dd7aac3` | Machine-readable fresh-copy apply/check/reapply, literal patch, tree diff, template/manifest and owner-overlay evidence |
| `reports/helpers/tam04-agent-34.md` | this report | — | Required helper report |

Tool details: deterministic path-GUID derivation, refusal of unexpected missing
metas unless `--allow-any-missing`, corruption/partial-scene detection,
idempotent writes, LF preservation, `--selftest` fixture for both profiles.

## Verification

Environment: Windows RDP `a34`, Python 3.12.10, git 2.56.1.windows.2.
Committed artifacts: `taming/tam04/helpers/agent-34/` only; baseline projects
under `C:\taming\UnityProject-{new,old}` are local (not committed).

Commands and observed results:

1. Prepared NEW export (outer artifact zip had a nested export zip; extracting
   `taming-unity-export.zip` inside as `C:\taming\inner-export-new.zip`, sha256
   `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`,
   268,010,617 B):
   ```
   python C:\taming\ci-repo\scripts\taming\prepare_project.py C:\taming\inner-export-new.zip C:\taming\UnityProject-new
   Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
   prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False
   ```
   First attempt with the outer artifact zip failed with
   `ERROR: export zip has no 'taming/ExportedProject/' entries` (top-level
   entries are logs/json + `taming-unity-export.zip` + `taming-scripts.zip`);
   resolved by extracting the inner zip. Legacy `C:\taming\UnityProject-old` was
   prepared the same way from `inner-export-old.zip` (340 `.cs`, 331 ACS, 9
   scenes).

2. Self-test:
   ```
   python taming\tam04\helpers\agent-34\fix_meta_scene.py --selftest
   selftest OK [export-52746669712]: 11 deterministic metas written, 5 orphan components removed, 0 unresolved GUID / 0 missing m_Script, idempotent re-apply, corruption + unexpected-missing detected
   selftest OK [export-52768422933]: 67 deterministic metas written, 5 orphan components removed, 0 unresolved GUID / 0 missing m_Script, idempotent re-apply, corruption + unexpected-missing detected
   ```
   Initial self-test run failed with `selftest FAILED: 374` because the fixture
   assertion used the real project's total meta count instead of the fixture's
   363 existing metas; fixed the assertion to `363 + n_missing` and re-ran PASS
   for both profiles.

3. Fresh-copy NEW apply -> check -> re-apply:
   ```
   python fix_meta_scene.py --project C:\taming\work-new-final --apply --json-out ...\new_apply.json
   apply [export-52768422933]: metas_written=67 scene_changed=True removed_components=[1108, 1388, 1209, 1333, 1412]
   before: missing_meta=67 unresolved_guid=2 missing_m_script=3 docs=1506 MBs=483
   after:  missing_meta=0 unresolved_guid=0 missing_m_script=0 docs=1501 MBs=478 ok=True
   python fix_meta_scene.py --project C:\taming\work-new-final --check
   audit: C:\taming\work-new-final profile=export-52768422933 ok=True failures=0
     assets_cs=396 assets_meta=3619 unique_guids=3619 dup_guids=0 orphan_metas=0
     missing_cs_meta=0 [] yaml_scanned=1690 unresolved_non_builtin=0 builtin_placeholder=40
     missing_m_script=0 unresolved_m_script=0
     MassageRoom: docs=1501 MBs=478 sha256=21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c orphans_present=[] orphans_removed=[1108, 1209, 1333, 1388, 1412]
   python fix_meta_scene.py --project C:\taming\work-new-final --apply
   apply [export-52768422933]: metas_written=0 scene_changed=False removed_components=[]
   ```
   `work-new-final` scene before: 875343 B, 1506 docs, 483 MBs, sha256
   `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`.

4. Fresh-copy legacy apply -> check -> re-apply:
   ```
   apply [export-52746669712]: metas_written=11 scene_changed=True removed_components=[1108, 1388, 1209, 1333, 1412]
   before: missing_meta=11 unresolved_guid=2 missing_m_script=3 docs=1506 MBs=483
   after:  missing_meta=0 unresolved_guid=0 missing_m_script=0 docs=1501 MBs=478 ok=True
   audit: ... profile=export-52746669712 ok=True failures=0
     assets_cs=340 assets_meta=3563 unique_guids=3563 dup_guids=0 orphan_metas=0
     MassageRoom: docs=1501 MBs=478 sha256=9f6ce057e242dc8354ae307b68420eb4ee2c792684ac3312c4c38cb8fce80e25 ...
   re-apply: metas_written=0 scene_changed=False
   ```
   Legacy scene before: 875343 B, 1506 docs, 483 MBs, sha256
   `68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0`.

5. Literal overlay path (fresh copies, `cp` `metas*/Assets`, `git -C <work>
   -c core.autocrlf=false apply --check` then `apply`):
   - NEW: `git apply --check` rc=0, `git apply` rc=0, `--check` rc=0
     `ok=True failures=0`; scene sha256 equals Python apply
     `21fa84cb…`.
   - Legacy: both `git apply` steps rc=0, `--check` rc=0 `ok=True failures=0`;
     scene sha256 equals Python apply `9f6ce057…`.
   - Patches are 139 lines, 3722 B each; format check passed.

6. Manifest / template / tree checks:
   - `metas/` 67/67 match `manifest.json` listed sha256 (0 mismatches, 0
     missing); `metas-old-export/` 11/11 match `manifest-old-export.json`.
   - Existing `.cs.meta` template check: 328/329 exact, sole exception
     `LangManager.cs.meta` (`executionOrder: -100`) untouched; generated metas
     67 (or 11) all 278 B, 0 CRLF, 0 GUID collisions.
   - Tree diff baseline -> after Python apply: NEW `+67 metas, changed [
     Assets/Scenes/MassageRoom.unity], removed [], other_changed_or_added []`;
     legacy `+11 metas, changed [same scene], removed []`.
   - Owner-overlay failure on `4fcdb10` reproduced as described in Findings;
     summary saved in `evidence/verification-summary.json`.

## Handoff / Next steps

- **Owner `agent-56`:** rebase overlay `259a48c` on `4fcdb10`, remove
  `taming/project/Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`,
  update the overlay manifest/verifier from 397 scripts / 68 missing metas to
  396 / 67, and re-run fresh-copy apply + `validate_taming_project.py`.
- **Pick one meta-GUID convention:** the owner overlay generates script GUIDs
  with `.NET Guid(md5(assembly+namespace+type))`, while this helper uses the
  path-derived namespace `taming-tam04-csmeta-v1:` (collision-free in both
  exports). Do **not** mix the literal `metas/` here with the owner overlay's
  metas for the same files; choose one formula as canonical. This helper's
  `--check` validates its own path-derived manifest content and flags
  mismatches otherwise.
- **Applies cleanly:** our canonical NEW `metas/` + `MassageRoom.unity.patch`
  apply to a fresh `4fcdb10` prepared NEW project (validated via Python and
  `git apply`). `MassageRoom.unity.patch` can be consumed independently of the
  metas; it is safe after a tam05 prune that already removed `&1108`/`&1388`.
- **Not verified on Unity:** batch-mode Unity 6000.0.85f1 import/iOS build and
  on-console/CI compile were not run here (no Unity editor/license on this RDP);
  the remaining 6 hard-marker C# files and 59 dummy shaders are upstream
  tam02/tam05 scope and were not touched. Console/CI Unity results remain
  PENDING.
