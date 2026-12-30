# tam04 helper — agent-19

Slice: `ProjectSettings/EditorBuildSettings.asset` 9-scene build list, full 9-scene
GUID/reference integrity audit, `ProjectSettings/ProjectVersion.txt` revision line,
and cross-check of the CI scripts (`iOSBuild.cs`, `prepare_project.py`,
`validate_taming_project.py`, `taming-ios.yml`) against the prepared project.

Basis (fresh export, ILSpy 11.3 run **52768422933**, not the old Dummy-heavy run):

* `taming-unity-export` artifact 18249570915 — outer zip sha256
  `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`,
  inner `taming-unity-export.zip` sha256
  `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`.
* CI repo `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS` @
  `4fcdb108046176bd626e7ed0981ce727f546e13f`.
* UnityCsReference branch `6000.0` binding sources for API/enum evidence.

No edits to `taming/project/` root, no edits to other helpers' directories, no
binary/game files committed.

## Files

| Path | Purpose |
| --- | --- |
| `audit_tam04_config.py` | Deterministic audit of a prepared project. Categories: `version`, `buildlist`, `metas`, `scenes`, `iossettings`. `--json-out` writes evidence; `--only` selects categories; `--strict` exits 1 on errors. |
| `apply_agent19_patch.py` | Idempotent patch applier. Adds the missing `m_EditorVersionWithRevision` line to `ProjectVersion.txt` (refuses other Unity versions) and repairs `EditorBuildSettings.asset` guid/enabled drift from scene `.meta` files (no-op on the fresh export). `--check` dry-run exits 1 if a change is needed. |
| `patches/ProjectSettings/ProjectVersion.txt` | Canonical 2-line ProjectVersion content (6000.0.85f1 / ee7790f1426a). |
| `crosscheck_ci.py` | Read-only cross-check of CI `prepare_project.py`, `iOSBuild.cs`, `validate_taming_project.py`, `taming-ios.yml` and (optional `--csref-dir`) UnityCsReference 6000.0 API surface vs export zip + prepared project. |
| `evidence/baseline_audit.json` | Full audit of pristine `C:\taming\UnityProject` prepared from the new export. |
| `evidence/after_agent19_patch_full_audit.json` | Full audit after applying the agent-19 patch (version + buildlist PASS; remaining errors are other owners' slices). |
| `evidence/apply_result_positive.json` | Before/after sha256 and byte counts from `apply_agent19_patch.py`. |
| `evidence/ci_crosscheck.json` | Output of `crosscheck_ci.py` (0 errors, 4 notes). |
| `evidence/negative_tests.log` | Negative tests proving the audit fails on wrong version / stale or disabled build-list / duplicate meta GUID / unresolved prefab GUID and the patch refuses wrong Unity versions. |

## Usage

```powershell
python audit_tam04_config.py <UnityProject> --json-out audit.json
python audit_tam04_config.py <UnityProject> --only version,buildlist --strict
python apply_agent19_patch.py <UnityProject> --check
python apply_agent19_patch.py <UnityProject>
python crosscheck_ci.py --project <UnityProject> --ci-repo <ci-repo> `
    --export-zip <inner taming-unity-export.zip> [--csref-dir <dir>] --json-out crosscheck.json
```

Python 3.12 standard library only; no third-party modules; run on Windows or Linux
(reads text as UTF-8 with universal newlines, hashes raw bytes separately).

## Scope boundary (owned elsewhere, do not expect this slice to fix)

* `MassageRoom.unity` 5 orphan references (2 unresolved GUIDs + 3 `m_Script:{fileID:0}`)
  — agent-34.
* 67 missing `.cs.meta` in the prepared project (64 Assembly-CSharp, 2 firstpass,
  1 `Assets/Editor/iOSBuild.cs`) — agent-34.
* `ProjectSettings.asset` iOS values (20 of 37 expected serialized values currently
  differ; `ProjectSettings.asset` is agent-12/owner scope) — audited here only.
* Plugin DLL/meta matrix and manifest decision — agent-48 / owner.
* 59 dummy shaders — tam05.
