# tam12 helper (agent-2) — MDRG candidate rebuild tooling, export bundle and push/CI probe

## Summary

Helper slice `a2 candidate/MDRG scripts+push/CI` for tam12 (owner agent-38).
Delivered on `agent-2/help-tam12` under `taming/tam12/agent-2/`:

1. Turnkey scripts: `make_marker_overrides.py`, `build_wave2_candidate.py`,
   `install_candidate.py`, `audit_candidate.py`, `publish_and_dispatch.py`.
2. An independently rebuilt candidate bundle `taming/tam12/agent-2/candidate/`
   (452 files, 3,950,071 B; 447 payload files, 3,777,935 B; overlay revision 3,
   export run 52770793666) with manifest/deletions/README/workflow/applier.
3. Independent verification: preflight `RESULT: OK (0 warning(s))` on pristine
   run-707 project + overlay (hard markers 0/0, dummy shaders 0, missing
   meta 0), tam05 verify 15/15 PASS, apply idempotent, install/check OK, audit
   `ok=true`, and a byte-level comparison against owner a38's delivered
   candidate (`origin/agent-38/tam12 @ 83a54ad0562a26aae901f3d87c52789dc6d1f52b`).
4. MDRG push + `taming-ios.yml` dispatch were **not** executed: this RDP has no
   fleet2 write token. `PROJECT_TOKEN` is `aminegold2011-crypto` with
   `pull=true, push=false, admin=false` on the MDRG repo (verified live, no
   token printed); owner a38 independently hit HTTP 403 on dispatch. The
   candidate bundle + `publish_and_dispatch.py` are the exact handoff for a
   fleet2-capable agent/phone. No Unity compile run exists yet, so no CI compile
   result is claimed.

## Findings

- **Owner final already landed**: `origin/agent-38/tam12` head
  `83a54ad0562a26aae901f3d87c52789dc6d1f52b` ("tam12 complete...") ships
  `taming/tam12/candidate` (452 files, payload 447, bytes 3,778,058) and report
  `reports/taming/tam12.md`; MDRG push/dispatch is blocked for a38 too.
- **Our rebuild vs owner candidate**: same 452 path set. 449/452 files are
  byte-identical; 446/447 payload files are byte-identical. The only payload
  difference is `WRMY/Lobby/HStatusPage.cs`: both use the IL-faithful `return;`
  on the false path (`a30` audit), differing only in the comment wording
  (`a38` sha256 `9308e48b...`, ours `1f1ffea3...`). The other 2 differing files
  are generated `README.md`/`manifest.json`; manifest record diffs are source
  attribution only (4 marker files tagged `tam12-markers-partial` vs
  `tam12-markers`, 2 a52 shaders tagged `tam12-shaders` vs `tam05`). Evidence:
  `taming/tam12/agent-2/evidence/owner_compare.json`.
- **Marker overrides**: 4 files, 5 hard markers -> 0, generated from the raw
  run-707 script base (`make_marker_overrides.py --base <pristine707>`). Outputs
  match owner bytes for 3/4 files (`ActionEntryButton.cs` sha256
  `71cb2422...`, `ArinNextPanel.cs` `79040dd9...`, `CommandExecutor.cs`
  `6be16383...`); `HStatusPage.cs` is comment-only different. They remain
  PARTIAL/UNRECOVERED (remaining Cpp2IL marker tokens 187/121/1476/412), not a
  full 0/0 reconstruction. The same generator on the `wip_partial` base also
  runs (2,622 B smaller; kept only as a comparison option, not promoted).
- **A52 shader fix included**: `UI_HeartSaturation.shader` (3859 B, sha256
  `446fa7f55155b1b43d713b66ac7485d00bca3badb20a56b0c26141e6b83de0c2`) and
  `UI_Multiply.shader` (3623 B, sha256
  `566dcf2d0424b4b9e185f0bc2020570cd600b1aab8453ba923a7bcf2104928a0`) replace
  the tam05 copies; preflight dummy_shaders 0 and warnings 0.
- **Roslyn scope**: this slice did not rebuild the Roslyn/Unity refs harness
  (no dotnet Unity refs on this fresh RDP); the 24 wave-2 files, 4 marker files
  and 2 shaders are the same inputs as owner/a30/a52 evidence. Owner reports
  clean-tree 15296 -> 13389 errors, -3174 markers, -5 hard, conserved,
  0 regressions; a30 reported 12245 -> 12234 on its wip fixture. Those counts
  are cited, not re-measured here. Preflight/tam05/audit/install were measured
  locally on both our and owner's candidate.

## Changes

All under `taming/tam12/agent-2/` (plus this report):

- `make_marker_overrides.py`: generates the 4 IL-faithful marker overrides and
  PARTIAL labels (`ActionEntryButton.HandleClick` RVA 0x2acec; `ArinNextPanel.
  AddLayoutHeight` RVA 0x3dab8; `CommandExecutor.StartOutfitChangeFlow` b__2/b__3
  RVAs 0x1f0d54/0x1f0dbc; `HStatusPage.Refresh` RVA 0x177244 false path
  `return;`). Rejects non-unique matches and any remaining hard marker.
- `build_wave2_candidate.py`: tam07 candidate base + tam09/tam10/tam11 clean
  overrides (later wins; `LockerHotspot.cs` tam02 -> tam11) + marker overrides
  + extra overlay drop-ins (a52 shaders); patches workflow `overlay_revision`
  and `export_run_id` defaults/env fallbacks; regenerates manifest (files,
  hashes, bytes, add/replace, sources, labels), deletions check and README.
- `install_candidate.py`: copies/verifies the 452 candidate files into an MDRG
  checkout (`--check-only`), forbidden-extension and NUL-byte guards.
- `audit_candidate.py`: manifest/disk hashes, actions vs pristine, deletions,
  workflow defaults/inputs/applier, PARTIAL labels, effective-tree hard-marker
  and dummy-shader-token scan, optional `--applied` project and preflight JSON.
- `publish_and_dispatch.py`: token-free-secret probe (`--probe-only`), tree-plan
  (`--dry-run`, read-only GET verified), REST branch publish (`--publish`),
  `workflow_dispatch` mode=compile with export_run_id/overlay_revision
  (`--dispatch`), run poll + logs zip download (`--all --wait --logs-dir`).
  Reads the write token only from `MDRG_FLEET2_TOKEN` (never printed). Write
  path is implemented but untested with an admin token (none on this RDP).
- `candidate/`: rebuilt 452-file bundle; manifest payload 447 files / 3,777,935 B
  (tam02 233, tam04 94, tam05 89 + tam05-scene 1, tam09 2, tam10 12, tam11 10,
  tam12-shaders 2, tam12-markers-partial 4; add 95, replace 352, deletions 6),
  labels 7 (4 marker PARTIAL + OrderMenuBuilder/VersionLabel/PoseChangeTalk).
  Candidate tree sha256 `3375f39263497003df24aa1d471d153f6a8c57a361ae22c1705d8d14e5bc881a`.
- `evidence/`: build/marker/audit/preflight/apply/verify/install/token probe/
  tree plan/owner compare JSONs, `candidate_files_sha256.txt` (452 lines),
  `owner_a38_commit.txt`.
- `README.md`: rebuild and publish commands.

## Verification

Commands run (Windows, Python 3.12.10, MDRG read clone at `C:\taming\mdrg`
`main=4fcdb108046176bd626e7ed0981ce727f546e13f`; artifacts downloaded from run
52770793666: `taming-unity-export.zip` sha256
`7ea29ccc08cff0dfca9a2a08260c418829b16fd3d8ea6d15fa0b3e1b6d7b5a34`; prepared
project 7194 extracted / 386 scripts / 24 plugin DLLs / 9 scenes):

- `python taming/tam12/agent-2/make_marker_overrides.py --base ...\pristine707 --out ...\markers_raw --labels-out ... --json-out ...`
  -> 4 files, 5 -> 0 hard markers, labels generated.
- `python taming/tam12/agent-2/build_wave2_candidate.py --tam07-candidate <agent-2/tam07 candidate> --pristine ...\pristine707 --out ...\candidate_build_raw --wave2 tam09=... --wave2 tam10=... --wave2 tam11=... --marker-dir ...\markers_raw --marker-source tam12-markers-partial --labels ... --extra-overlay tam12-shaders=... --overlay-revision 3 --export-run-id 52770793666`
  -> 447 payload / 3,777,935 B; tree sha256 `3375f392...`.
- `python candidate/scripts/taming/apply_taming_overlay.py candidate/taming-overrides <copy-of-pristine707> --manifest ...`
  -> `overlay OK: files=447 bytes=3777935 deletions=6 already_missing=0`; second
  run -> `files=447 deletions=0 already_missing=6` (idempotent).
- `python C:\taming\mdrg\scripts\taming\validate_taming_project.py <applied_raw> --json-out preflight_applied.json`
  -> `[preflight] Unity 6000.0.85f1 scripts=386 firstpass=9 plugin_dlls=24 scenes=9`,
  `hard_marker_files=0 hard_marker_occurrences=0 dummy_cs=0 zero_byte=0 missing_cs_meta=0 dummy_shaders=0`,
  `RESULT: OK (0 warning(s))`, errors `[]`, warnings `[]` (also on second apply
  and on owner a38 candidate applied to a fresh pristine copy: same OK 0/0).
- `python .../a52/tam05/verify_overlay.py --project <applied_raw> --manifest <a52 updated tam05_manifest.json> --overlay-dir <a52 overlay> --json-out verify_tam05.json`
  -> `VERIFY PASS (15/15 checks) guid_mode=reexport_project_guids_preserved`
  (with `--baseline-project` the extra tam05-only manifest diff reports the
  expected tam02/tam04/wave2 files as outside its own manifest, 15/16; not a
  candidate defect).
- `python taming/tam12/agent-2/audit_candidate.py --candidate candidate --pristine ...\pristine707 --applied ...\applied_raw --preflight-json ... --json-out audit_candidate.json`
  -> `ok=true problems=0`; payload 447/447 hash+action match, 0 forbidden/NUL;
  effective tree 396 .cs hard markers 0, 56 shaders DummyShaderTextExporter
  token 0; applied payload missing 0 / mismatch 0.
- `python taming/tam12/agent-2/install_candidate.py --candidate candidate --mdrg <MDRG worktree at 4fcdb108>`
  -> `OK files=452 bytes=3950071 copied=452 missing=0 mismatch=0 extra=0`;
  `--check-only` -> same OK, copied 0. (Creates only the 3 candidate paths:
  `.github/workflows/taming-ios.yml`, `scripts/taming/apply_taming_overlay.py`,
  `taming-overrides/**`.)
- `python taming/tam12/agent-2/publish_and_dispatch.py --probe-only --token-env MDRG_FLEET2_TOKEN ...`
  -> exit 2: env var absent.
  `--probe-only --token-env PROJECT_TOKEN` -> exit 2: login
  `aminegold2011-crypto`, permissions `{admin: false, maintain: false, push:
  false, triage: false, pull: true}`, `can_write=false`; workflow
  `taming-ios.yml` id `474306483` state `active`, `total_runs=0`; blocked. No
  write request was made with the read-only token.
- Read-only tree-plan probe via `publish_and_dispatch.py` functions with
  `PROJECT_TOKEN` (GET only): 452 entries against main commit `4fcdb108...`
  (base tree `1f8e6196...`), `removed_stale=[]`, 3 existing paths replaced
  (workflow, applier, `taming-overrides/README.md`).
- Owner compare: 452 vs 452 path set, 449 identical, 3 different
  (`HStatusPage.cs` comment-only, `README.md`, `manifest.json`); details in
  `evidence/owner_compare.json`.

Blocked / not measured: MDRG branch push and `taming-ios.yml` dispatch/Unity
compile (no fleet2 admin token on agent-2; owner a38 403), Unity CI run
ID/status/logs (none exists), independent Roslyn re-run on this RDP.

## Handoff / Next steps

1. Fleet2-capable agent (a38) or phone integrator with the `aminegold1970-bot`
   admin token: set `MDRG_FLEET2_TOKEN` in the environment (never commit) and
   publish + dispatch either the owner bundle or this helper bundle:
   ```powershell
   python taming/tam12/agent-2/publish_and_dispatch.py --candidate taming/tam12/agent-2/candidate `
     --branch tam12/candidate --all --export-run-id 52770793666 --overlay-revision 3 `
     --logs-dir evidence/ci-logs --json-out evidence/publish_dispatch.json
   ```
   (or `--publish` / `--dispatch` separately; `--probe-only` first to confirm
   `can_write=true`). The script creates one commit on top of MDRG main via the
   REST git-data API (no local git credential setup), dispatches
   `taming-ios.yml` with inputs `mode=compile`, `export_run_id=52770793666`,
   `overlay_revision=3`, polls the run, and downloads logs.
2. Capture the run ID, status, preflight log and Unity compile log in the
   evidence dir; if Unity license/credentials block the macOS runner, record
   that exact failure (no compile success can be claimed without run evidence).
3. Owner a38: owner candidate at `83a54ad0` (`taming/tam12/candidate`) and this
   helper bundle are equivalent for payload (446/447 byte-identical, 1 comment
   wording); use `taming/tam12/agent-2/audit_candidate.py` /
   `publish_and_dispatch.py` as convenient validation/publish wrappers. If
   a16/a30 later deliver clean 0/0 replacements for the 4 marker files, swap
   them in, regenerate the manifest, and re-run preflight + Roslyn before
   pushing.
4. Residual truthful labels: 4 marker files are PARTIAL/UNRECOVERED (hard
   markers cleared with IL evidence; many raw Cpp2IL errors/markers remain);
   `OrderMenuBuilder.cs`, `VersionLabel.cs`, `PoseChangeTalk.cs` keep their
   PARTIAL/HYPOTHESIS labels; `tam08` DemoShowcase was not promoted.
