# tam14 — Helper report agent-58: independent verification, Bee items 161–173, next blockers, MDRG monitor

## Summary

Helper work for `tam14` (owner agent-5, delivered at `origin/agent-5/tam14` @
`aa979c7d`, MDRG commit `92e9bda107`).  I independently re-verified the owner's
claims from fresh downloads rather than accepting them: MDRG `92e9bda107` tarball,
GitHub Actions diagnostics artifact `18399391750`, export artifact `18248449635`,
and the real Unity 6000.0.85f1 `MovedFromExtractor` / build-program binaries.
All primary claims hold: 26/26 tam13 overrides are byte-identical, the 1-byte
`05 01 00 FF 00 00` → `05 01 00 00 00 00` URP repair turns the real extractor's
rc 1 NRE (99 B partial) into rc 0 (133 B), all 24 prepared plugins pass after the
fix, the owner patch applies cleanly to `92e9bda107`, and its hash guards and
idempotency behave correctly.  New result for my split: **items 161–173 are the
13 post-extraction Bee tasks (3 `MovedFromExtractor-Combine`, 3 `Csc`, 6
`CopyFiles`, and 1 `BuildPlayerDataGenerator` most likely), not additional engine
modules**, and `csc` never ran in run 53132963988.  The overlay manifest/README
staleness finding is confirmed (non-blocking in this run).  Monitoring: at
12:53–12:58 UTC the MDRG GitHub account/repo started returning HTTP 404, so no
post-`92e9bda107` commit/run could be observed.

## Findings

1. **MDRG `92e9bda107` verified independently**
   - 26/26 override files under `taming-overrides/Assets/Scripts/Assembly-CSharp/`
     byte-identical to `origin/agent-59/tam13:taming/overrides/...` (compared with
     `git cat-file blob`; `git show` adds EOL conversion in this clone).
   - `.github/workflows/taming-ios.yml` 40,837 B sha256
     `7872460a9f6d6a8ed24750472e0e3a7e078388aa0c456cad8e8cbe012fbc8714`;
     `-disable-assembly-updater` ×2 at L405 (import) and L520 (build);
     pre-patch `overlay_revision` default `"4"` (input) and fallback `'4'` (L66).
   - `scripts/taming/prepare_project.py` 13,831 B sha256
     `10af011ca179a591544e2ed21683058eb9f44a610eac4adc44279bda431ed98a`.
2. **Run 53132963988 log re-verified** (artifact 18399391750, 64,252 B sha256
   `470506d3…`; `unity-import.log` 46,025 B / 474 lines sha256 `43cbbd0f…`):
   24 `Ignoring assembly` warnings, 0 `Error 131`, 0 `NotImplementedException`,
   3 NRE, 3 `Program.cs:line 85`, **0 `error CS` / 0 `csc.dll` / 0 `Compiling C#`**;
   160 executed items = 148 `MovedFromExtractor` + 12 `WriteText`; item 160 URP
   fails; `160 items updated, 173 evaluated`.  148 MFE items = 147 distinct names
   (`UnityEditor.iOS.Extensions.Xcode.dll` twice via two paths, items 3 and 37).
3. **Owner patch verified end-to-end**
   - `movedfrom.patch` 5,349 B sha256 `8e382426…6fde6f`; applies clean to a fresh
     `92e9bda107` tree (`git -c core.autocrlf=false apply --check` rc 0).
   - Patched tree hashes: `prepare_project.py` 16,545 B `5e2bfbb9…f34b6b8`,
     `taming-ios.yml` `f5bdfa01…837f116`; owner's full-file copies in `fix/` are
     identical to the patched tree (both True).
   - `prepare_project.py` patched on the real export zip: 386 scripts / 24 plugin
     DLLs / 9 scenes, URP from `061dd3dc…` to `de625845…`; unpatched prepare keeps
     `061dd3dc…`.  `--selftest` passes for patched `prepare_project.py` and
     `repair_empty_movedfrom.py` (`b934dc1b…`, 4,511 B).
   - Standalone repair: idempotent on an already-patched project; repairs a clean
     copy to `de625845…`; rejects a modified DLL (`bf8e2d53…`) with rc 1.
4. **Real extractor reproduction (agent-58 local)**
   - Unity 6000.0.85f1 `ApiUpdater.MovedFromExtractor.dll` sha256 `38033113…`;
     decompiled `Program.cs` sha256 `65e9ee1e…` (line 85 =
     `sourceNamespace.Split('.')`).
   - Original URP: rc 1, NRE, 99 B partial mvfrm sha256 `2f023eb9…`; patched URP:
     rc 0, 133 B mvfrm sha256 `c10bac0b…`.  All 24 prepared plugins: original = 1
     failure (URP), patched = 0 failures / 0 stderr.  All 125 official Unity
     `Managed/UnityEngine/*.dll`: 125/125 rc 0.
   - Blob nuance: `05 01 00 FF 00 00` also appears once each in 6 other prepared
     plugins and 4 official Unity assemblies, none of which fail.  The owner's
     hash-guarded single-URP-file repair (with `count(blob)==1`) is the right
     design; a blind global replace would corrupt unrelated blobs.
5. **Items 161–173 resolved structurally** (decompiled the exact version's
   `ScriptCompilationBuildProgram.exe`, `Bee.DotNet.dll`, `Bee.Core.dll`,
   `Bee.TundraBackend.dll` with ilspycmd 11.3.0.10298):
   - Per assembly: 4 `WriteText` + 1 `Csc` + 1 `MovedFromExtractor-Combine` + 2
     `CopyFiles` (DLL+PDB); MFE per distinct `Unity*` runtime dependency.
   - 173 budget: 12 `WriteText` + 148 MFE + 3 Combine + 3 Csc + 6 `CopyFiles` +
     1 `BuildPlayerDataGenerator` (registered when `AssembliesToScanForTypeDB` is
     non-empty; arithmetic fits exactly).  If BPDG were absent, the 1 extra would
     be a 149th unrun MFE — Tundra only logs executed items, but no plausible
     unrun `Unity*` candidate remains (all 19 `Unity*` prepared plugins, 122
     referenced official engine modules, and 6 editor extension DLLs are among the
     147 observed names), so BPDG is strongly favoured.
   - Therefore item 160 was the last (or last-observed) MFE; items 161–173 are the
     13 post-extraction tasks, none executed because Tundra aborts on the first
     failure.  "0 error CS" is **not** compile success.
6. **Next step-15 checks/blockers after the fix**: Combine → 3 Csc (first real
   Unity/Roslyn compile; tam13 Roslyn baseline after overrides still has 12,849
   errors / 111 files of 388 sources, 0 hard markers — actual Unity counts will
   differ) → 6 CopyFiles + BPDG → `iOSBuild.PrepareProject`; workflow then requires
   exit 0, no `error CS|Scripts have compiler errors` in log, and
   `[iOSBuild] Verified configured iOS PlayerSettings.`; `PrepareProject` verifies
   9 enabled scenes (locally confirmed 9/9 exist) and ~30 PlayerSettings values.
7. **Overlay manifest/README stale (confirmed)**: `taming-overrides/` holds 471
   payload files; `manifest.json` says rev 3 / 447 files, omits 24 tam13 override
   paths and has stale SHA-256 for the 2 overlapping ones (`Hstatus2Manager.cs`,
   `MeasureManager.cs`); README also says rev 3 / 447.  However run 53132963988's
   runtime `overlay-manifest.json` applied 471 files / 3,853,481 B / 6 deletions
   and included 26/26 tam13 overrides with matching SHA-256 — so non-blocking here,
   but should be regenerated/fixed in the candidate builder.
8. **Monitoring**: last successful API reads (~12:42–12:50 UTC) showed
   `tam12/candidate` = `92e9bda107` and latest run `53132963988` (failure); patch
   not yet applied.  At ~12:53–12:58 UTC, GitHub API/HTML for
   `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS` and
   `api.github.com/users/aminegold1970-bot` returned HTTP 404 (authenticated and
   unauthenticated) while the same token still read
   `aminegold2011-crypto/drunken-goddess-ps4`.  Cause unknown (rename/removal/access
   change); post-12:50 UTC state could not be confirmed.

## Changes

Added helper evidence on branch `agent-58/help-tam14` (no changes to main, MDRG,
other agents' files, or owner deliverables):

- `taming/tam14/helpers/agent-58/ANALYSIS.md` — full analysis, hashes, commands,
  DAG derivation, post-checks, blockers, monitoring.
- `taming/tam14/helpers/agent-58/verification_agent58.json` — structured results.
- `taming/tam14/helpers/agent-58/extractor_matrix_summary_agent58.json` and
  `extractor_matrix_24_plugins_agent58.json` — local extractor matrix (24 plugins,
  official 125, URP orig/patched).
- `taming/tam14/helpers/agent-58/overrides_26_verified_agent58.json` — per-file
  26/26 override hash comparison.
- `taming/tam14/helpers/agent-58/CHECKSUMS.sha256` — evidence checksums.
- `reports/helpers/tam14-agent-58.md` — this report.

No original game binaries or MDRG assets were committed (only hashes/text).

## Verification

Commands run (PowerShell/Python on `C:\dgps4-a58`, helper work in
`work/helper58/`):

- Download MDRG tarball at `92e9bda107` and export artifact `18248449635` via
  GitHub API with `PROJECT_TOKEN` (redirect handler strips Authorization); verify
  sha256 matches GitHub artifact digest `27edb3c6…`; extract inner
  `taming-unity-export.zip` (`7ea29ccc…`).
- Recompute 26 override hashes from `git ls-tree` + `git cat-file blob
  origin/agent-59/tam13:...` vs extracted tarball files → 26/26 match.
- `git -c core.autocrlf=false apply --check/apply movedfrom.patch` on fresh
  `92e9bda107` copy → rc 0; compare hashes against `taming/tam14/fix/*`.
- `python mdgr_patched\scripts\taming\prepare_project.py <real export zip>
  work_patched_proj` → 386/24/9, URP `de625845…`; same for unpatched → `061dd3dc…`;
  `--selftest` for both patched `prepare_project.py` and `repair_empty_movedfrom.py`;
  standalone repair idempotency and tampered-DLL rejection (rc 1).
- `dotnet unity_tool\ApiUpdater\ApiUpdater.MovedFromExtractor.dll <out.mvfrm>
  <dll>` with `DOTNET_ROLL_FORWARD=Major` (dotnet 11.0.101) over URP original/patched,
  all 24 prepared plugins, and 125 official Unity Managed dlls → results in §4.
- Parse `diag/**/unity-import.log` and runtime `overlay-manifest.json` with Python;
  decompile Unity build-program binaries with `ilspycmd 11.3.0.10298` to derive the
  173-task budget.
- Latest GitHub API reads for MDRG branches/runs at 12:42–12:58 UTC.

All checks above passed except the documented findings (real compile not run,
stale manifest/README, MDRG 404 monitoring gap).  Evidence directory checksums are
in `CHECKSUMS.sha256`.

## Handoff / Next steps

- Integrator: apply `taming/tam14/fix/mdgr_92e9bda107_movedfrom.patch` to MDRG
  `tam12/candidate` (on `92e9bda107`) and re-dispatch `taming-ios.yml`; verify
  MDRG repo/account accessibility first (it returned 404 at 12:53–12:58 UTC).
- Next run: expect item 160 (URP MFE) to pass, then Combine ×3 → **real Csc ×3**
  → CopyFiles/BPDG → `iOSBuild.PrepareProject`.  The next step-15/16 output is the
  first true Unity compiler error set; use it (not the tam13 Roslyn harness or
  run 53132963988's "0 error CS") for the next blocker.
- Keep `-disable-assembly-updater` in both import and build args (checks out in
  `92e9bda107`); keep the hash-guarded URP repair (do not generalize the byte
  replacement to other DLLs: 6 other plugins and 4 official assemblies also contain
  the byte pattern and do not fail).
- Optional cleanup: regenerate `taming-overrides/manifest.json` / README so the
  manifest lists all 471 payload files with current SHA-256 and overlay revision 5.
- Re-check MDRG after it is reachable again for any commit/run after `92e9bda107`
  and circle back to agent-5 / #tam14 if the fix run exposes compile failures.
