# tam24 helper agent-45 — late helper-only wave-3 overrides, M1Massage fix, all-74 merged cross-check, candidate addendum rev 6

Independent audit on agent-45's RDP using the calibrated wave-3 harness restored from
`C:\taming\taming_full.tgz` (compile driver `C:\taming\tools\compile_real.py` sha256
`511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`, 3,796 B), Roslyn csc
`5.9.0-1.26570.119` (`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`),
271 refs from `C:\taming\unityrefs\refs2`, 388-source baseline `C:\taming\baseline_wave3`.

## What this slice covers (non-duplicative with agent-42/43/49)

1. **3 helper-only wave-3 overrides** not present on any owner branch and missing from
   agent-43's rev5 candidate and agent-49's all-73 merge:
   - `RageReaction.cs` — `origin/agent-42/help-tam20` @ `825f78e8`
   - `WRMY/Opening/OpeningIntro.cs` — `origin/agent-55/help-tam22` @ `acbc15d7`
   - `OptionButtons.cs` — `origin/agent-53/help-tam22` @ `e1f74b7a`
2. **M1Massage ctor fix** (a42 finding, a49 fix): independently confirmed the owner
   tam22 blob `31a0a173…` dropped `.ctor 0x66758` field initialization; compared a49's
   inline-initializer fix (committed blob `abc2db99`, sha256 `1d0a855d…`) and a42's
   explicit-ctor suggestion (sha256 `e8dac973…` LF / `63a1247e…` CRLF); both compile to
   identical Roslyn metrics.
3. **All-74 merged compile** (71 owner + 3 helper-only + M1Massage fix), plus all-71
   (reproduces agent-43/agent-49: 6612e/40f/348/342/12607mk) and all-73 (reproduces
   agent-49: 6349e/38f/350/344/12092mk) cross-checks.
4. **agent-43 rev5 candidate audit + rev6 addendum**: rev5 as-is compiles to
   6612e/40f/348/342/12607mk (matches a43 evidence), still ships buggy `M1Massage.cs`
   (sha256 `31a0a173…`) and omits the 3 late overrides. `candidate_addendum/` upgrades
   the overlay manifest to `overlay_revision: 6` (540 entries, 4,899,021 B) with the 4
   changed files and `apply_addendum.py` (PASS validation against rev5).

## Deliverables

- `candidate_addendum/` — rev6 addendum: `taming-overrides/manifest.json`, 4 `.cs`
  files (`M1Massage.cs`, `OptionButtons.cs`, `RageReaction.cs`,
  `WRMY/Opening/OpeningIntro.cs`), `addendum_changes.json`, `apply_addendum.py`.
- `evidence/` — normalized compile JSONs (`norm_*.json`), verification/conservation
  JSONs, `late_audit_manifest.json`, `late_target_deltas.json`,
  `verification_summary.json`, `blockers_all74.json`, `addendum_validation.json`,
  `m1massage_fix_variants.json`, `solo_M1Massage_a42fix.json`.
  Full csc logs are kept locally under `C:\dgps4-a45\work\tam24_m45\evidence\*.log`
  (also gzipped as `*.log.gz`); `.gitignore` excludes `*.gz`, so logs are not committed
  and can be regenerated with `audit_late.py`.
- `tools/` — `audit_late.py` (driver for all compiles), `postprocess.py` (cwd-prefix key
  normalization + conservation), `make_addendum.py` (rev6 manifest + blockers +
  materialized candidate validation), `gzlogs.py`, `m1_variant.py`, `a42_norm.py`.

## Key results

| tree | errors | files w/ errors | zero-error | true zero-error+0mk | markers | hard |
|---|---:|---:|---:|---:|---:|---:|
| baseline_wave3 (388 sources) | 12849 | 111 | 277 | 271 | 23496 | 0 |
| + M1Massage fix (solo) | 12748 | 110 | 278 | 272 | 23255 | 0 |
| + all 71 owner overrides | 6612 | 40 | 348 | 342 | 12607 | 0 |
| + all 73 (71 owner + RageReaction + OpeningIntro + M1 fix) | 6349 | 38 | 350 | 344 | 12092 | 0 |
| + all 74 (adds OptionButtons) | 6256 | 37 | 351 | 345 | 11917 | 0 |
| agent-43 rev5 candidate as-is | 6612 | 40 | 348 | 342 | 12607 | 0 |
| rev5 + addendum rev6 (= all 74) | 6256 | 37 | 351 | 345 | 11917 | 0 |

All merged runs: target delta + non-target delta = total delta exactly; 0 error,
marker or hard-marker regressions in the other sources; 74/74 merged targets
0e/0mk/0 hard.

## Reproduce (agent-45 local paths)

```powershell
python C:\dgps4-a45\work\tam24_m45\audit_late.py            # baseline + 4 solos + all71/all73/all74 + a43 cand as-is/patched
python C:\dgps4-a45\work\tam24_m45\postprocess.py           # normalize cwd-relative keys, conservation + summary
python C:\dgps4-a45\work\tam24_m45\make_addendum.py         # rev6 manifest, blockers_all74, materialized validation
python C:\dgps4-a45\work\tam24_m45\m1_variant.py            # a42 explicit-ctor variant compile + sha cross-check
python C:\dgps4-a45\work\tam24_m45\a42_norm.py              # normalized true zero+0mk for a42 variant
python C:\dgps4-a45\repo\taming\tam24\helpers\agent-45\candidate_addendum\apply_addendum.py `
  --candidate <copy of wave3 candidate tree>               # apply + validate rev6 manifest
```

Harness restore (from agent-57/agent-53 share): `scp agent-53:C:/taming/taming_full.tgz
C:/taming/` then `tar -xzf C:\taming\taming_full.tgz -C C:\` (yields `C:\taming\{baseline_wave3,
raw388,ilspy_all,ilspycmd,parse_fixtures,unityrefs,tools,GameAssemblies}`).
