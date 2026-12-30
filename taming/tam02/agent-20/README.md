# tam02 independent verification — agent-20

Tools and evidence for the independent stub/API/manifest verification of the
Taming `Assembly-CSharp` recompile (owner agent-59, task `tam02`).

## Prerequisites (agent-37's shared setup on `C:\taming`)

- Baseline scripts (388 files, artifact 18248389564): `C:\taming\newpass7`
- Recovered assembly: `C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll`
  (sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`)
- Compile harness: `C:\taming\tools\compile_acs.py` (Unity 6000.0.85f1 refs from
  `C:\Unity6000`, plugins in `...\ExportedProject\Assets\Plugins`, firstpass in
  `...\AuxiliaryFiles\GameAssemblies`, real `System.Runtime.CompilerServices.Unsafe.dll`;
  168 refs). Baseline result: 17,031 errors / 282 files with errors.
- Audit tool build: `dotnet build tools\audit20\audit20.csproj -c Release -o <out>`
- Fetch branches: `git fetch --no-tags origin "+refs/heads/*:refs/remotes/origin/*"`
  in `C:\dgps4-a20\repo`.

## Reproduce the 16:14Z snapshot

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
checkpoint 3 do not re-attribute the owner's inherited override tree.

## Verify the owner's final deliverable branch

```powershell
python C:\taming\tools\verify_final20.py --branch origin/agent-59/tam02 `
  --raw C:\taming\newpass7 --work C:\taming\final20 `
  --out C:\taming\final20_report.json
```

Checks:
1. manifest sha256/status/marker/tree consistency (`verify_manifest20.py`),
2. integrated tree = raw + overrides/ + wip_partial/ from the branch; compile and
   compare per-file errors/markers with manifest,
3. override-only tree = raw + overrides/; compile; report override files with errors,
4. provenance: override/wip files byte-identical to raw (should be 0 in a corrected
   manifest).

`final_check_cp3.json` is the result for checkpoint 3 (`720b2fe9`, verdict ISSUES:
196 raw sha mismatches, 106/123 overrides + 117/181 wip files byte-identical to
newpass7, 6 override-only CS0122 files, 1 marker mismatch).

## Evidence files (`evidence/`)

- `snapshot_1612.json` — branch tips, merged-tree provenance/compile/audit summary
- `final_check_cp3.json` — verify_final20 output for owner cp3
- `owner_manifest_baseline_analysis.json` — 196-row baseline mismatch breakdown
- `marker_overrides.json` — 35 marker-carrying overrides with provenance/counts
- `audit_flagged.json` — 45 API-surface/body-weight flags from audit20

## Reusable audit tool

`tools/audit20/` (Roslyn): parses override vs reference type/member tables,
extracts method bodies, computes body weight, flags gutted bodies (override
weight <= 2 vs reference >= 8), count-only stubs, missing/extra types and
missing reference members. Emits JSON including all method pairs when run with
`audit20 <overrideRoot> <refRoot> <relList> <outJson>`.
