# tam02 independent verification — agent-20

Tools and evidence for the independent stub/API/manifest/logic verification of
the Taming `Assembly-CSharp` recompile (owner agent-59, task `tam02`).

## Prerequisites (agent-37's shared setup on `C:\taming`)

- Baseline scripts (388 files, artifact 18248389564): `C:\taming\newpass7`
- Export-artifact tree used by the owner manifest raw hashes:
  `C:\taming\raw20` (`ExportedProject/Assets/Scripts/Assembly-CSharp`, 196 files
  differ from newpass7)
- Recovered assembly: `C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll`
  (sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`)
- Compile harness: `C:\taming\tools\compile_acs.py` (Unity 6000.0.85f1 refs from
  `C:\Unity6000`, plugins in `...\ExportedProject\Assets\Plugins`, firstpass in
  `...\AuxiliaryFiles\GameAssemblies`, real `System.Runtime.CompilerServices.Unsafe.dll`;
  168 refs). Baseline result: 17,031 errors / 282 files with errors / 106 zero-error.
- Audit tool build: `dotnet build tools\audit20\audit20.csproj -c Release -o <out>`
- Fetch branch: `git fetch --no-tags origin "+refs/heads/agent-59/tam02:refs/remotes/origin/agent-59/tam02"`

## Verify the owner's final deliverable branch (`39551715`)

```powershell
python C:\taming\tools\final_scan20.py
```

Writes `evidence/final_scan_39551715.json` and `evidence/audit_flagged_final.json`
(reads `C:\taming\audit20_final_report.json` and `C:\taming\final20_report.json`).
To regenerate those from scratch:

```powershell
python C:\taming\tools\verify_final20.py --branch origin/agent-59/tam02 `
  --raw C:\taming\newpass7 --work C:\taming\final20 --out C:\taming\final20_report.json
# rel list = sorted(overrides tree .cs relative paths), one per line
dotnet C:\taming\audit20\bin\audit20.dll C:\taming\final20 C:\taming\newpass7 `
  C:\taming\override_list_final.txt C:\taming\audit20_final_report.json
```

`verify_final20.py` checks:
1. manifest sha256/status/marker/tree consistency (`verify_manifest20.py`),
2. integrated tree = raw + overrides/ + wip_partial/ from the branch; compile and
   compare per-file errors/markers with manifest,
3. override-only tree = raw + overrides/; compile; report override files with errors,
4. provenance: override/wip files byte-identical to raw.

Result on `39551715bed737a42d06e4d385fa250ab33c1438`: **ISSUES**
- integrated: 13,926 errors / 139 files with errors / 249 zero-error (226
  zero-error-zero-marker); 228/228 overrides zero-error; 0 marker mismatches
- override-only: 14,269 errors / 141 files; only `LockerHotspot.cs` (14 CS0122)
  needs `wip_partial/LockerCutscene.cs` access widenings
- manifest: 196 raw sha values match `raw20` not `newpass7` (192/388 match newpass7);
  7 override `sha256_repaired` values match CRLF bytes, not committed LF blobs
- provenance: 81/228 overrides (69 `raw_clean_unmodified` + 12 mislabeled
  `repaired_zero_error_clean`) and 64/110 wip files are byte-identical to newpass7
- logic: `MassageState.cs` uses `rageCount >= 3` where recovered IL evaluates to
  strict `rageCount > 3` (truth-table 0 mismatches over -100000..100000);
  `OutfitTurnEffects.Get` always returns null (lost jump table) yet is shipped
  as `repaired_zero_error_clean`

## Reproduce the 16:14Z cp3 snapshot (history)

```powershell
python C:\taming\tools\build_merged20.py --out C:\taming\merged20wip `
  --json C:\taming\merged20wip_report.json --with-wip
python C:\taming\tools\compile_acs.py --src C:\taming\merged20wip `
  --out C:\taming\merged20wip_compile.json --log C:\taming\merged20wip_csc.log `
  --plugins C:\taming\export\extracted\taming\ExportedProject\Assets\Plugins `
  --aux C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies
# override list = sorted(merged20wip_report.json["provenance"]) one per line
dotnet C:\taming\audit20\bin\audit20.dll C:\taming\merged20wip C:\taming\newpass7 `
  C:\taming\override_list.txt C:\taming\audit20_report.json
```

`build_merged20.py` only takes each helper branch's own files (diff against the
merge-base with the owner branch), so helper branches created on top of owner
checkpoint 3 do not re-attribute the owner's inherited override tree. Result:
236 overrides, 22 conflicts (17 differing), 14,229 errors / 153 files / 235
zero-error overrides; audit `{"files":236,"flagged":45}`.

## Evidence files (`evidence/`)

- `final_check_39551715.json` — verify_final20 output for owner final branch
- `final_scan_39551715.json` — baseline mismatch, CRLF hash, report hash,
  marker/placeholder, uncertainty-keyword, compile, audit and MassageState
  truth-table scan for the final branch
- `audit_flagged_final.json` — 59 flagged files from audit20 on the 228 final
  overrides (gutted/missing/parse detail)
- `final_check_cp3.json`, `snapshot_1612.json`, `owner_manifest_baseline_analysis.json`,
  `marker_overrides.json`, `audit_flagged.json` — earlier cp3/merged-snapshot history

## Reusable audit tool

`tools/audit20/` (Roslyn): parses override vs reference type/member tables,
extracts method bodies, computes body weight, flags gutted bodies (override
weight <= 2 vs reference >= 8), count-only stubs, missing/extra types and
missing reference members. Emits JSON including all method pairs when run with
`audit20 <overrideRoot> <refRoot> <relList> <outJson>`.
