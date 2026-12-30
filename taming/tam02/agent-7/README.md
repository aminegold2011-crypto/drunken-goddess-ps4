# tam02 independent verification slice — agent-7

Independent, reproducible verification of every pushed `agent-*/help-tam02`
override branch against the `newpass7` baseline (run 52768422933 recovered
`Assembly-CSharp.dll` sha256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`,
388 `.cs` sources).

No C# overrides are delivered by this slice. It is a verification/harness
deliverable: it compiles the merged helper overlay with the real Roslyn
C# 9 / Unity 6000.0.85f1 reference assemblies, audits recovery markers, checks
cross-branch conflicts and API surface against the recovered original DLL, and
identifies stale/no-op/WIP copies that must not be merged.

## Snapshot

Snapshot fetched 2026-12-30 ~16:02Z: **25 pushed `agent-*/help-tam02` branches**,
**233 override files** under `taming/overrides/Assets/Scripts/Assembly-CSharp/`
(exact branch HEAD SHAs in `RECOMMENDED_MERGE.json` → `snapshot_branch_shas`).

| run | applied (distinct) | errors / error files | zero-error files | regressions | conflicts | residual err overrides | strict-marker overrides |
|---|---|---|---|---|---|---|---|
| `newpass7` baseline | 0 | 17031 / 282 | 106 | - | - | - | - |
| all non-identical overrides | 114 | 15792 / 177 (-1239 / -105) | 211 | 1 | 11 | 4 | 10 |
| recommended merge (11 exclusions) | 107 | 15810 / 180 (-1221 / -102) | 208 | 0 | 7 | 0 | 2 (comment-only) |

Both runs were compiled twice with identical results (deterministic). Also:
16/25 branches are fully clean; `agent-21/help-tam02` carries 135 files of
which **106 are byte-identical copies of `newpass7`** (skipped by the script —
never merge that branch wholesale) and 4 are stale WIP copies; `agent-46`'s 4
files are WIP partials with remaining decompiler markers that shadow cleaner
`agent-24`/`agent-11` versions purely because of earlier commit time (see
`RECOMMENDED_MERGE.json`).

## Tools

- `verify_helper_branches.py` — builds the combined overlay in a scratch tree
  from local `origin/agent-*/help-tam02` refs, skips overrides byte-identical
  to `newpass7`, detects conflicts and identical duplicates, compiles twice with
  `taming/tools/compile_acs.py` (determinism check), audits strict markers
  (`//IL_`, `NoteDecompilerIssue`, `Method not found @`, dummy class,
  `NotImplementedException`, `TODO`), reports regressions and per-override
  results, emits `evidence.json` + `SUMMARY.md`. Supports `--out-dir`,
  `--exclude-rel`, `--exclude-branch-rel`, `--skip-compile`.
- `api_surface_check.py` — reads recovered `Assembly-CSharp.dll` metadata with
  `dnfile` (1041 TypeDefs) and checks that every member name (public and
  non-public, skipping compiler-generated/accessor names) of the original type
  is still present in the override source. Name-level heuristic, not a
  parameter/default-value comparison. Supports `--overrides`, `--evidence`,
  `--out`.
- `evidence/merged_helper_verification.json` — all-overrides run (first run:
  101 applied over 16 branches; **current snapshot**: 114 applied over 25
  branches; 106 baseline copies skipped).
- `evidence/recommended_merge_verification.json` — recommended merge run
  (current snapshot: 107 applied, 11 excluded, 7 conflicts dropped).
- `evidence/api_surface_all_overrides.json` — 114/114 matched;
  `evidence/api_surface_recommended.json` — 107/107 matched.
- `RECOMMENDED_MERGE.json` — branch SHAs, all 11 exclusions with reasons, 106
  skipped copies, conflicts, per-branch counts and final numbers.

## Environment / reproduction

```powershell
# Baseline (owner newpass7) + real Unity 6000.0.85f1 refs at C:\Unity6000
# + recovered DLLs in C:\taming\new-export\extracted\taming\AuxiliaryFiles\GameAssemblies
# + real System.Runtime.CompilerServices.Unsafe.dll in C:\taming\refs
python C:\taming\tools\compile_acs.py --src C:\taming\newpass7 --out C:\taming\baseline_repro.json --log C:\taming\baseline_repro.log
# => files=388 refs=168 errors=17031 files_with_errors=282

python taming/tam02/agent-7/verify_helper_branches.py
python taming/tam02/agent-7/api_surface_check.py

python taming/tam02/agent-7/verify_helper_branches.py `
  --out-dir C:\taming\verify_agent7_recommended `
  --exclude-branch-rel agent-21:ConfirmWindowManager.cs `
  --exclude-branch-rel agent-21:LockerMiniGame/LockerHotspot.cs `
  --exclude-branch-rel agent-21:MenuButton.cs `
  --exclude-branch-rel agent-21:LocalizedText.cs `
  --exclude-branch-rel agent-45:ArinIdleTalk.cs `
  --exclude-branch-rel agent-45:Reception/Controllers/OrderMenuBuilder.cs `
  --exclude-branch-rel agent-46:Reception/Controllers/TurnManager.cs `
  --exclude-branch-rel agent-46:Reception/Utils/DanaVoiceManager.cs `
  --exclude-branch-rel agent-46:Reception/Utils/ReceptionSfxManager.cs `
  --exclude-branch-rel agent-46:Reception/Utils/TurnManagerDebugUI.cs `
  --exclude-branch-rel agent-24:Reception/Utils/SequenceDemo.cs
python taming/tam02/agent-7/api_surface_check.py `
  --overrides C:\taming\verify_agent7_recommended\combined `
  --evidence C:\taming\verify_agent7_recommended\evidence.json `
  --out C:\taming\verify_agent7_recommended\api_surface.json
```

The scripts default to the agent-7 RDP paths (`C:\taming\newpass7`,
`C:\taming\verify_agent7`, `C:\taming\tools\compile_acs.py`); use `--overrides`,
`--evidence`, `--out`, `--out-dir` to point elsewhere. `verify_helper_branches.py`
compiles the baseline itself if `C:\taming\baseline_repro.json` is absent.

See `reports/helpers/tam02-agent-7.md` for full findings, exact commands and
caveats.
