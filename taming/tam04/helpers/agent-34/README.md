# tam04 helper (agent-34): deterministic `.cs.meta` + MassageRoom orphan wiring

Disjoint slice agreed with tam04 owner `agent-56`: missing `.cs.meta` generation,
`Assets/Scenes/MassageRoom.unity` orphan-component repair, and meta/GUID/scene/build-list
cross-checks. Per the owner's 14:49 chat update this helper lives under
`taming/tam04/helpers/agent-34/` (not under the overlay root `taming/project/`);
nothing outside this directory and `reports/helpers/tam04-agent-34.md` is modified.

## Contents

| File | Purpose |
| --- | --- |
| `fix_meta_scene.py` | Stdlib-only deterministic audit / apply / check / manifest / metas / selftest tool (Python 3.11+). Supports both export profiles below. |
| `manifest.json` | Canonical NEW export (run 52768422933, prepared with CI main `4fcdb10`): 67 metas (path, GUID, sha256), 5 removed orphan components, before/after hashes, CI cross-check evidence. |
| `MassageRoom.unity.patch` | Reviewable unified diff for NEW export baseline `e0e3670c…` -> `21fa84cb…` (139 lines). |
| `metas/` | 67 literal `.cs.meta` files for the NEW export, mirroring project-relative paths. |
| `manifest-old-export.json` | Compatibility manifest for legacy export run 52746669712 (11 metas). |
| `MassageRoom.old-export.unity.patch` | Unified diff for legacy baseline `68637c62…` -> `9f6ce057…`. |
| `metas-old-export/` | 11 literal `.cs.meta` files for the legacy export. |
| `evidence/verification-summary.json` | Compact machine-readable results from fresh-copy apply/check/re-apply, literal `git apply`, tree diff, template and manifest checks, and owner-overlay cross-check. |

## What it fixes

### 1. Missing `.cs.meta` files

The prepared-project count depends on the exact `scripts/taming/prepare_project.py`:

| Baseline | `.cs` | Prepared missing `.cs.meta` | Breakdown |
| --- | ---: | ---: | --- |
| Raw NEW export zip | 398 | 69 | 66 ACS + 3 firstpass (includes 2 `AssemblyInfo.cs` and zero-byte `_PrivateImplementationDetails_.cs`) |
| NEW export + CI main `4fcdb10` (canonical here) | 396 | **67** | 64 ACS + 2 firstpass + 1 Editor (`Assets/Editor/iOSBuild.cs`); `prepare_project.py` drops 2 `AssemblyInfo.cs` + `_PrivateImplementationDetails_.cs` and installs `iOSBuild.cs` (`extracted=7194 dropped=5 plugin_metas_patched=24`) |
| NEW export + CI `8a37e22` (owner overlay 259a48c baseline) | 397 | 68 | 65 ACS + 2 firstpass + 1 Editor; kept zero-byte `_PrivateImplementationDetails_.cs` and needs a meta for it |
| Legacy export run 52746669712 + `4fcdb10` | 340 | **11** | 9 ACS + 1 firstpass + 1 Editor |

For the canonical NEW export (`metas/`, `manifest.json`) the 67 targets are:

- `Assets/Editor/iOSBuild.cs` (installed by `prepare_project.py`; overwritten on every run, so re-apply after it)
- `Assets/Plugins/Assembly-CSharp-firstpass/Cpp2ILInjected/Cpp2ILHelpers.cs`
- `Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs`
- 64 `Assets/Scripts/Assembly-CSharp/**/*.cs` files (the list is explicit in `NEW_EXPORT_MISSING_META` and in `manifest.json`; includes recovered enums/structs and `WRMY/Lobby/ChoiceRowHover.cs`)

Deterministic derivation: `guid = md5("taming-tam04-csmeta-v1:" + posix_relative_path)`,
32 lowercase hex. The 278-byte LF/trailing-newline template is byte-identical to
328/329 exported `.cs.meta` files; the sole pre-existing exception
`Reception/Controllers/LangManager.cs.meta` (`executionOrder: -100`) is untouched.
`timeCreated` is the modal value of existing `.cs.meta` files (`1798640797` for NEW,
`1798632873` for legacy). All generated GUIDs are unique and collision-free against
the 3552 existing GUIDs in each export. No existing meta or script is modified.

`_PrivateImplementationDetails_.cs` is a 0-byte generated stub. Current CI main
`4fcdb10` removes it (and `validate_taming_project.py` lists both the `.cs` and
`.cs.meta` as dropped files). Owner overlay `259a48c` still contains
`_PrivateImplementationDetails_.cs.meta` from the `8a37e22` baseline; see
"Owner overlay cross-check" below.

### 2. MassageRoom.unity orphan MonoBehaviours

Five unrecoverable orphan `MonoBehaviour` documents are removed together with their
single owning GameObject `m_Component` entry (no other references exist):

- `&1108` on GO `&71` `ActionOrder` — unresolved `m_Script` GUID `dbbf95a7d8276e45c738f588a71798c2`
- `&1388` on GO `&308` `Debug` — unresolved `m_Script` GUID `b59dea4edaf6998877c99268e575505e`
- `&1209` on GO `&157` `Text_Rage (1)`, `&1333` on GO `&268` `Text_Rage`, `&1412` on GO `&330` `Text_Rage (1)` — all `m_Script: {fileID: 0}`

Each YAML block has only the 10 base MonoBehaviour fields (0 serialized fields).
The two unresolved GUIDs are named in `export.log` as `MassageDebugTool` and
`LanguageDebugSwitcher` ("Could not read MonoBehaviour structure ... Script ID is
invalid"); `path_id_map.json` lists both as MonoScripts (PathID 1152/1843) in
`globalgamemanagers.assets`, while neither type exists in `Assembly-CSharp.dll`
(sha256 `2b28d301…` new, `7b7b0ce3…` legacy) or any of the 72 exported game
assemblies. The pairing of GUID to name is a hypothesis only (both are removed);
the removal invents no script or behavior, and GameObjects 71/308 plus all sibling
components remain present — only the 5 orphan MonoBehaviour docs and their
GameObject `m_Component` entries are removed.

## Usage (after `prepare_project.py`, before Unity import)

```bash
# audit only (prints failures; add --check to exit 1 when any check fails)
python3 taming/tam04/helpers/agent-34/fix_meta_scene.py --project <UnityProject>

# apply generated metas + scene patch, then re-audit (idempotent, refuses unexpected baselines)
python3 taming/tam04/helpers/agent-34/fix_meta_scene.py --project <UnityProject> --apply

# final gate: exit 0 only when every check passes
python3 taming/tam04/helpers/agent-34/fix_meta_scene.py --project <UnityProject> --check

# regenerate helper artifacts for the detected profile
python3 taming/tam04/helpers/agent-34/fix_meta_scene.py --project <UnityProject> --emit-manifest out.json
python3 taming/tam04/helpers/agent-34/fix_meta_scene.py --project <UnityProject> --emit-metas out/

# literal overlay path: copy metas/Assets into project, then apply the diff with LF preserved
cp -r taming/tam04/helpers/agent-34/metas/Assets/. <UnityProject>/Assets/
git -C <UnityProject> -c core.autocrlf=false apply --check <...>/MassageRoom.unity.patch
git -C <UnityProject> -c core.autocrlf=false apply <...>/MassageRoom.unity.patch

# self-contained fixture tests for BOTH profiles (no Unity project needed)
python3 taming/tam04/helpers/agent-34/fix_meta_scene.py --selftest
```

On Windows, always run `git apply` with `-c core.autocrlf=false` (or use `--apply`,
which always writes LF bytes); otherwise `core.autocrlf=true` rewrites the scene to
CRLF and changes its sha256. `--apply` verifies target scripts exist, existing metas
match deterministic content, derived GUIDs do not collide, and refuses unknown
missing-meta sets unless `--allow-any-missing` is explicitly passed. It is safe if
a tam05 overlay already pruned `&1108`/`&1388`: absent docs are verified to have no
remaining references, and the remaining orphans are removed.

## Expected baseline -> after

Canonical NEW export (run 52768422933, prepared with CI main `4fcdb10`):

- `.cs`: 396; metas 3552 -> 3619; unique GUIDs 3552 -> 3619; duplicate GUIDs 0;
  orphan metas 0; missing `.cs.meta` 67 -> 0; unresolved non-builtin YAML GUIDs 2 -> 0;
  `m_Script: {fileID: 0}` 3 -> 0; unresolved `m_Script` GUIDs 2 -> 0.
- `Assets/Scenes/MassageRoom.unity`: 1506 -> 1501 docs, 483 -> 478 MonoBehaviours,
  875343 B `sha256 e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`
  -> 873642 B `sha256 21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`.
- Unchanged: 9 enabled build scenes in `EXPECTED_SCENES` order with all GUIDs
  resolving to their scene `.meta`, 386 Assembly-CSharp scripts, 24 plugin DLLs
  (`Editor: enabled: 1`), 40 builtin-placeholder GUID refs, all non-scene files
  byte-identical; tree diff is exactly the scene + 67 added metas.
- Zero collision of generated GUIDs with existing 3552 GUIDs; `manifest.json`
  hashes match all 67 emitted `metas/` files (0 mismatches, 0 missing).

Legacy export (run 52746669712, prepared with CI main `4fcdb10`):

- `.cs`: 340 (331 ACS); metas 3552 -> 3563; unique GUIDs 3552 -> 3563;
  missing `.cs.meta` 11 -> 0; unresolved GUIDs 2 -> 0; missing/unresolved
  `m_Script` 3/2 -> 0/0.
- `MassageRoom.unity`: 875343 B `sha256 68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0`
  -> 873642 B `sha256 9f6ce057e242dc8354ae307b68420eb4ee2c792684ac3312c4c38cb8fce80e25`
  (1506 -> 1501 docs, 483 -> 478 MBs).
- `manifest-old-export.json` hashes match all 11 `metas-old-export/` files.

## Verification performed

- `--selftest`: both profiles PASS (`export-52746669712`: 11 metas, `export-52768422933`:
  67 metas; 5 orphan components removed; 0 unresolved GUID / 0 missing `m_Script`;
  idempotent re-apply; corrupted meta and unexpected extra missing meta detected).
- Fresh-copy NEW baseline -> `--apply` -> `--check` -> re-apply: `metas_written=67`,
  removed `[1108, 1388, 1209, 1333, 1412]`, `check` ok=True failures=0, re-apply
  `metas_written=0 scene_changed=False` with identical scene sha.
- Fresh-copy legacy baseline -> same sequence: `metas_written=11`, `check` ok=True,
  re-apply no-op.
- Literal overlay path on fresh copies of both baselines: copy `metas*/Assets`,
  `git -c core.autocrlf=false apply --check` rc=0, `git apply` rc=0, `--check`
  ok=True failures=0, scene sha identical to Python `--apply` result.
- `manifest.json` / `manifest-old-export.json` meta hashes checked against emitted
  files: 67/67 and 11/11 match; template shape 328/329 exact + LangManager exception;
  all generated metas 278 B, LF, no CRLF, GUID unique and collision-free.

## Owner overlay cross-check (CI main `4fcdb10` vs owner `259a48c`)

Owner overlay `origin/agent-56/tam04` @ `259a48c` was built with
`prepare_project.py@8a37e22` (kept zero-byte `_PrivateImplementationDetails_.cs`,
397 `.cs`, 68 missing metas). Applying that overlay to a fresh `4fcdb10`-prepared
NEW project copies 96 files and adds the now-orphan
`Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
(sha256 `14b79ed9eac7768a858f2d783b5ddb95cc27ac94bf1c841e24c24e653e7145d4`).
Observed on the fresh copy: `validate_taming_project.py` exits 1 with
`duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
(plus the 6 upstream tam02 hard-marker files and 59 tam05 shader warnings), and
owner `verify_project.py` exits 1 with `FAIL (95 checks, 1 failures)` at
`scripts.zero_byte_has_meta: None`. On the rebased `4fcdb10` baseline the owner
overlay should drop that one `.meta` (95 files, 67 generated metas) and update its
manifest/verifier expectation from 397/68 to 396/67 scripts/metas.
