# Release notes and artifact reconciliation

**Snapshot:** 2026-12-30T17:15Z, `origin/main` at
`1297c60f10b3fec65565cb0f0a762b38254ef6d9` (reconciliation branch
`agent-35/p94`, task `p94`).
**Canonical status:** [`docs/project_status.md`](project_status.md).
**Hardware sign-off:** [`docs/ps4/release_signoff.md`](ps4/release_signoff.md)
(all 12 gates **PENDING**).
**Final gate evidence:** [`analysis/release_gate/final_verdict.json`](../analysis/release_gate/final_verdict.json),
[`analysis/release_gate/final/live_release_verification_agent51.json`](../analysis/release_gate/final/live_release_verification_agent51.json),
[`analysis/release_gate/final/bundle_release_verification_agent56.json`](../analysis/release_gate/final/bundle_release_verification_agent56.json),
[`analysis/release_gate/final/branch_heads.json`](../analysis/release_gate/final/branch_heads.json),
[`analysis/release_gate/p94_p85_blocker_audit.json`](../analysis/release_gate/p94_p85_blocker_audit.json).

## 0. Bottom line: v2.0 prereleases exist and verify, but no final release exists

At this snapshot the GitHub Releases API lists six releases:

| Release tag | Kind | Wave-5 status |
| --- | --- | --- |
| `originals` | original input archive | Not a port binary |
| `bundle-uniform720-v1` | historical wave-4 bundle | Superseded history |
| `ps4-fake-pkg-v1.0` | historical wave-4 prototype PKG | Superseded history; never hardware-validated |
| `agent-state` | internal fleet checkpoints | Not a game release |
| `bundle-uniform720-v2` | **wave-5 v2.0 prerelease** | Published 2026-12-30T14:44:14Z; 102/102 assets verified |
| `ps4-fake-pkg-v2.0` | **wave-5 v2.0 prerelease** | Published 2026-12-30T14:24:03Z; 7/7 assets verified; **embeds p21 ELF -> v2.1 repack required** |

**No final wave-5 release exists.** The final gate `p85` (branch
`agent-2/p85` @ `f32138b4f01e1ce838db38ff289ba395c95d1103`) delivered verdict
**BLOCKED (exit 2, `release_ready=false`)** with **15 explicit blockers** and
**12/12 hardware gates PENDING** (0 PASS / 0 FAIL); see
[`final_verdict.json`](../analysis/release_gate/final_verdict.json) and
[project_status.md](project_status.md) section 3.

Why v2.0 is not the final runtime:

- **PKG v2.0** embeds the older p21 GNM-ON runtime ELF
  `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`
  (4,212,768 B, fSELF eboot `b4efa12f...`). It contains **zero p29 canonical
  device-marker emitters** and **no p28 runtime integration**, so it cannot
  emit the 12-gate markers. A **v2.1 repack** with the final p29+p28(+GNM)
  runtime ELF and 5 `.sb` shaders is required (`p92`/`p93`).
- **Strict no-placeholder gate FAIL:** 44 blockers + 41 warnings = 85 findings
  across 213 files and 10/10 rules (branch baseline `p77`: 716 findings in 520
  files). `p90` owns cleanup.
- **Parity with the original is not demonstrated:** 0 original golden traces,
  0 real original-vs-port screenshot pairs; only synthetic fixtures pass.
- **Tests 144/144 host CTest PASS** on the p85 candidate tree are host-only;
  no PS4 console/GoldHEN run exists (`p31` reached 0 open endpoints).

`docs/RELEASE_GAPS.md` remains the historical wave-4 `q08` audit (15
subsystems, 66 placeholder/unknown items, 12 PENDING gates), not a wave-5
audit; it is retained for validator provenance only.

## 1. Published releases (live-verified 2026-12-30T15:12:17Z)

Evidence: [`live_release_verification_agent51.json`](../analysis/release_gate/final/live_release_verification_agent51.json)
(agent-51: 109/109 live assets, 5,139,400,208 B re-downloaded and matched
GitHub size+SHA-256; 88/88 checks; exit 3 =
`ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING`) and
[`bundle_release_verification_agent56.json`](../analysis/release_gate/final/bundle_release_verification_agent56.json)
(agent-56: bundle v2 102/102 assets, 24/24 checks PASS). Full per-asset lists
are in those JSON files and the releases' `SHA256SUMS`.

### 1.1 `originals` (2026-12-29T09:35:22Z)

Original UE5 core input archive; not a port binary. 1 asset, 1,195,412,703 B.

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `original-ue5-core.zip` | 1,195,412,703 | `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7` |

Release: <https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/originals>.
Contents: 107 original PC files excluding `_Bonus`; cache fetch command is
`python bin\ps4-fetch.py ensure`.

### 1.2 `bundle-uniform720-v2` (2026-12-30T14:44:14Z, prerelease, id 504069780)

**Wave-5 bundle v2.0**: **102 assets**, total **2,564,463,802 B**
(10 packs + 85 loose movies + 7 metadata files). Build id `game-bundle-v2`.
Release:
<https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/bundle-uniform720-v2>.

Payload: **2,681 entries** (2,596 packed + 85 loose), 10 packs; **2,563,189,791 B**
(packs 2,444,803,422 B + loose video 118,386,369 B); budget 2,684,354,560 B
(2.5 GiB), headroom 121,164,769 B; delta vs v1 adds 47 font-atlas pages +
1 metrics data entry (48 font additions), 4 config updates, 4 audio loop
metadata patches, 0 removals. `manifest.json` `build_id=game-bundle-v2`,
`game_id=drunken-goddess-reflux`, `asset_root=/app0/assets`, payload verified
by `validate_asset_manifest.py` (agent-56 24/24 checks).

| Metadata asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `manifest.json` | 1,131,680 | `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` |
| `bundle_lock.json` | 21,630 | `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43` |
| `SHA256SUMS` | 8,165 | `294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8` |
| `sha256_index.json` | 15,061 | `aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6` |
| `budget_report.json` | 22,906 | `63cbb2a7abc58c3bd3e38dbf0fad709f2145c66943a79553cb8ed73643aa5455` |
| `budget_report.md` | 13,139 | `7613f77d9a6d2c1c4ebbf0faad2bd646ff8fffbde75172662053692aabb7c3ac` |
| `bundle_report.json` | 61,430 | `38900fe2af66813999752c09156ec50c975768052b0d5065de7cd7d24c21c665` |

Packs (payload bytes; SHA-256 values are the published v2 assets):

| Pack | Bytes | SHA-256 |
| --- | ---: | --- |
| `audio.dgpack` | 5,059,540 | `cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6` |
| `audio_bgm.dgpack` | 566,989,288 | `c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378` |
| `audio_se.dgpack` | 59,436,256 | `c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48` |
| `audio_voice.dgpack` | 358,782,048 | `fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db` |
| `core.dgpack` | 952,163 | `c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940` |
| `data.dgpack` | 3,393,121 | `504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89` |
| `fonts.dgpack` | 41,789,450 | `fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e` |
| `misc.dgpack` | 251,166,996 | `a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a` |
| `textures.dgpack` | 1,064,824,576 | `7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94` |
| `ui.dgpack` | 92,409,984 | `b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662` |

Loose movies: `movie_00.mp4`..`movie_84.mp4`, 85 assets, 118,386,369 B total
(sizes and SHA-256 in `live_release_verification_agent51.json` and the
release's `SHA256SUMS`). Versioned reference JSON SHA-256
`11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c`.

### 1.3 `ps4-fake-pkg-v2.0` (2026-12-30T14:24:03Z, prerelease, id 504042956)

**Wave-5 full-mode unsigned fake PKG v2.0**: **7 assets**, total
**2,574,936,406 B** (2 split parts + 5 metadata). Release:
<https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/ps4-fake-pkg-v2.0>.

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa` | 1,992,294,400 | `56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab` | 582,549,504 | `350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7` |
| `SHA256SUMS.txt` | 800 | `2f583690f22cd24525cc0c0f60b66e6cd889c9dc385aaca33ddb24109196d6ab` |
| `build-info.txt` | 2,614 | `be70f050a2b2e36d831d43dc3ab23559642fb3327057abe48584dd5db5fd793c` |
| `package-report.json` | 82,266 | `948fb418ab2d6b4c3d71688d4cf99a7bf9fa4ada912dc8185298f9799029b996` |
| `release-manifest.json` | 1,758 | `c1408dc7a789063d19b47a0977a3c145a8404d2e8b4e8977640359aff2358203` |
| `reproduce.sh` | 5,064 | `38c18d39a33616eb1bcb8e341b0b7341922d6253d25673aa694239a2591a5f33` |

Joined PKG: **2,574,843,904 B**, SHA-256
`9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`, magic
`7f434e54`; `PkgTool` v0.5.4 (OpenOrbis v0.5.4) `pkg_validate` **28 OK / 0
FAIL**, `pkg_extract` **106/106** staged files matched, `pkg_listentries`
14 entries (has `param.sfo` + `icon0.png`); `status=ok`, `mode=full`,
`reference_kind=versioned-reference-json`, `reference_label=bundle-uniform720-v2`,
`reference_verified=true`. Staging: 2,681 bundle entries + 3 app files
(`eboot.bin`, `drunken_goddess.elf`, `param.sfo`) + 5 shaders + 1 icon.

Runtime inside the PKG (the v2.1 gap):

- `eboot.bin`: 3,142,016 B, SHA-256
  `b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f`
  (fSELF created from the ELF).
- ELF: 4,212,768 B, SHA-256
  `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`.
  This is the **p21 GNM-ON runtime** (`render_ps4_gnm=ON`, build shader dir
  `C:/dgps4-cache/build/p21_runtime_out/app0/assets/shaders`); it has **no
  p29 device markers** (`device_markers.cpp`/`.h` absent) and **no p28
  runtime**. The 12-gate marker emitters cannot be produced by this binary.

To verify the published v2.0 PKG on a host:

```powershell
$tag = "https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/download/ps4-fake-pkg-v2.0"
Invoke-WebRequest "$tag/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa" -OutFile part-aa
Invoke-WebRequest "$tag/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab" -OutFile part-ab
Invoke-WebRequest "$tag/SHA256SUMS.txt" -OutFile SHA256SUMS.txt
cmd /c copy /b part-aa+part-ab IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
Get-FileHash IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg -Algorithm SHA256
# Expected: 9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866
```

### 1.4 Historical releases (superseded wave-4 artifacts)

- **`bundle-uniform720-v1`** (2026-12-29T22:31:25Z): 102 assets, 2,544,510,426 B
  (10 packs + 85 loose movies + 7 metadata; payload 2,543,275,823 B; 2,633
  entries). It predates the wave-5 bundle-v2 delta (font atlas pages, config
  updates, audio loop metadata patches). `<https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/bundle-uniform720-v1>`.
- **`ps4-fake-pkg-v1.0`** (2026-12-29T22:36:33Z): 5 assets, 2,554,215,341 B
  (parts `part-aa` 1,992,294,400 B SHA-256
  `5e4c492b8fc1825a054a94c7119ccb220260c1bbef39c79fdbbafca32ac2b58a`,
  `part-ab` 561,840,128 B SHA-256
  `1402f61f7eb8dcfdd8910d27bbd87dbea814f2a767b9197cb41149ce4c093ef1`,
  plus `SHA256SUMS.txt`, `package-report.json`, `build-info.txt`); joined PKG
  2,554,134,528 B SHA-256
  `976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467`. It
  packages the clean-room prototype service shell that steps black frames; it
  is historical and was never hardware-validated.
- **`agent-state`** (2026-12-29T10:18:58Z): 617 internal fleet checkpoint
  assets, 9,715,397,804 B; not a game release.

## 2. v2.1 repack and final release: PENDING

Final gate `p85` verdict on candidate tree
`df88f5dd0d5d06f03e421d0278679261cf76d727` (branch `agent-2/p85` @
`f32138b4f01e1ce838db38ff289ba395c95d1103`, generated 2026-12-30T15:41:38Z):
**status `BLOCKED`, exit 2, `release_ready=false`, `host_checks_passed=false`**,
14 components (8 PASS / 5 BLOCKED / 1 FAIL `no_placeholder`), 15 blockers,
12 console gates PENDING. Evidence bundle: 37 files in
`analysis/release_gate/final/` (35 evidence + `components.json` +
`evidence_manifest.json`) plus `analysis/release_gate/final_verdict.json`;
36 manifest files / 1,080,011 B verified; components evidence 1,080,011 B.

The 15 blockers (all `OPEN_BLOCKED` at p85; independent p94 audit
`PASS_15_OF_15_OPEN_BLOCKED_AT_P85`, 36/36 evidence files, 4/4 anchors,
44/44 checks, 19/19 tree-context observations via the frozen p85 snapshot):

| ID | Component | Blocker |
| --- | --- | --- |
| P85-B01 | release_artifacts | PKG v2.0 embeds p21 ELF `796913c1...` (no p29 markers / no p28 runtime) -> v2.1 repack needed |
| P85-B02 | release_artifacts | 0/12 console hardware gates PASS (all PENDING) |
| P85-B03 | parity_original | 0 original goldens / 0 real original-vs-port screenshot pairs |
| P85-B04 | parity_original | p14 parity tool not merged; original cache absent on p85 host |
| P85-B05 | no_placeholder | 85 strict placeholder/stub findings (44 blocker + 41 warning, 10/10 rules) |
| P85-B06 | p28_runtime | `agent-13/p28` @ `20ad5406c6` WIP, no `reports/tasks/p28.md` |
| P85-B07 | p28_runtime | PS4 entry does not wire RuntimeEngine / real-flow host driver (2/10 source symbols) |
| P85-B08 | p28_runtime | p28 runtime modules absent from p85 tree |
| P85-B09 | p28_runtime | No `runtime_engine.*` / `docs/ps4/runtime_entry_v2.md` on owner branch |
| P85-B10 | p30_release | v2.1 repack with final p29+p28 runtime required |
| P85-B11 | p30_release | `agent-4/p30` @ `75e5882` unmerged into `main` |
| P85-B12 | docs_claims | 0/12 console gates PASS; 12 PENDING with no hardware evidence |
| P85-B13 | docs_claims | Canonical docs reconciliation branch-local; `origin/main` retains stale wave-4 claims until merge |
| P85-B14 | docs_claims | Wave-5 gap reconciliation: 15 subsystems / 66 items / 8 top blockers; 37 partially addressed, 7 still open, 9 resolved-on-branch-only, 6 hardware pending, 7 verified documented limitation |
| P85-B15 | docs_claims | Parity and no-placeholder criteria unmet |

Per-blocker evidence files and SHA-256 prefixes are in
[`analysis/release_gate/p94_p85_blocker_audit.json`](../analysis/release_gate/p94_p85_blocker_audit.json)
(95,608 B, SHA-256
`f3b4a3286c36565d03a410e2b809d06eb3f403d22a7f8907b5877f5b636af604`) and
the p94 report. Anchors: `final_verdict.json` 25,856 B SHA-256
`8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`;
`components.json` 26,192 B SHA-256
`274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`;
`evidence_manifest.json` 5,933 B SHA-256
`e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`;
p85 `release_signoff.md` 16,466 B SHA-256
`636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`
(frozen copy at `analysis/release_gate/p94_p85_snapshot/docs/ps4/release_signoff.md`).

### 2.1 What v2.1 requires

1. **Final runtime ELF** (`p28` RuntimeEngine core + `p91` PS4 entry wiring +
   `p29` device markers + p21 GNM-ON shader path + `p92` strict entry audit):
   build with the final integrated tree and verify the 12-gate emitter
   contract (`docs/ps4/device_testing.md`, `analysis/ps4/device_markers.json`).
2. **Full-mode PKG v2.1 repack** (`p93`): rebuild with the final ELF and 5
   `.sb` shaders, bundle v2 reference, split into <2 GiB parts, verify/extract/
   join and publish as a new prerelease tag (do not overwrite v2.0). Do not
   reuse the v2.0 PKG hash `9fa31ab5...`; it embeds the p21 ELF.
3. **Final gate rerun** (`p95`): run `release_gate.py` on the integrated
   candidate tree, refresh signoff truthfully; hardware gates remain PENDING
   until a real PS4 console/GoldHEN run exists (`p31`).
4. **Parity, placeholders and host flow** (`p16`, `p20`, `p86`-`p90`): close
   the 85 strict placeholder findings, ingest real original goldens/screenshot
   pairs, finish host flow/scoring/Fam conformance.

Representative commands (from p30/p66/p84 tooling; run only on an integrated
candidate with the original/analysis caches, and never commit payloads):

```powershell
# Build/verify bundle v2 on a cache VM (already published as bundle-uniform720-v2)
python tools\assets\validate_asset_manifest.py build\assets\bundle_uniform720\manifest.json --verify-payloads

# Build the v2.1 full-mode wave-5 fake PKG with the final runtime ELF + GNM shaders
python scripts\ps4\package_full.py --mode full --bundle-dir build\assets\bundle_uniform720 `
  --reference-dir analysis\bundle_v2 --elf out\drunken_goddess.elf --out out `
  --shader-dir build\assets\shaders --prepared-movies-manifest build\assets\prepared_movies_manifest.json

# Split and independently verify/join (parts must be < 2 GiB)
python scripts\ps4\release_split.py split --pkg out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --report out\package-report.json --build-info out\build-info.txt `
  --reproduce out\reproduce.sh --out out\release
python scripts\ps4\release_split.py verify --release-dir out\release `
  --full-pkg out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --json
python scripts\ps4\release_split.py join --release-dir out\release --out scratch\joined.pkg --json

# Final gate rerun (p95)
python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --tree-label "<candidate>"
```

Checks required before publishing v2.1: built candidate totals match the
bundle-v2 manifest (2,681 entries, 2,596 packed, 85 loose, 10 packs;
2,563,189,791 B payload, 2,681-entry budget compliant); `package-report.json`
confirms `status=ok`, `reference_verified=true`, `pkg_validate` 28/0,
`pkg_extract` matched == checked; independent `release_split.py verify`/`join`
reproduce every size/hash; the packaged ELF matches the p28+p29+p91+p92 final
ELF and its 12-gate marker emitter audit passes; publish <2 GiB parts +
`SHA256SUMS` + report/build-info/reproduce under a new tag.

## 3. Verification commands

### 3.1 Run for this reconciliation (p94, on this branch tree)

```powershell
python -X utf8 tools\ci\check_release_gaps.py
python -X utf8 tools\ps4\release_gate\doc_claim_audit_agent8.py --out analysis\release_gate\p94_doc_audit_agent8.json
python -X utf8 tools\ps4\release_gate\audit_p85_blockers_agent25.py --p85-snapshot-root analysis\release_gate\p94_p85_snapshot --require-p85-tree --quiet
python -X utf8 tools\ps4\release_gate\test_audit_p85_blockers_agent25.py
python -X utf8 tools\ci\audit_repo.py --skip-history --json
python -X utf8 tools\ci\validate_repo.py --quick
```

Observed results are recorded in
[`docs/project_status.md`](project_status.md) section 6 and
[`reports/tasks/p94.md`](../reports/tasks/p94.md). These validate docs/register
consistency, the frozen p85 evidence audit and repo hygiene only; they do not
validate a wave-5 runtime, a v2.1 PKG, GNM rendering on PS4, or any hardware
gate.

### 3.2 p85 final gate evidence (reproduced facts, not rerun by p94)

- Host build + CTest **144/144 PASSED** on candidate tree (g++ 14.2.0,
  CMake 3.31.6, Ninja 1.13.2); see `host_build_tests.json` / `host_ctest_final.txt`.
- `release_truth_gate.py`: exit 3 PENDING, 12/12 gates PENDING, truth_errors=0.
- p29 merged in candidate tree; emitter contract 12/12; console PENDING.
- p31 truthful blocked hardware attempt: 32,744 connect attempts, 0 open
  endpoints; 0 PASS / 12 PENDING / 0 FAIL.
- p34 performance: 78/78 files identical, 47/47 tests OK; console metrics
  PENDING-HARDWARE.
- No-placeholder strict scan: 85 findings (44 blockers / 41 warnings, 10/10
  rules, 213 files); `wave5_no_placeholders.json` / `.txt`.
- Parity: `parity_placeholder_evidence.json` - 0 original goldens, 0 real
  pairs.
- p28 runtime audit: owner branch WIP, 2/10 entry symbols, no report.

### 3.3 Wave-5 branch-only pointers (not merged on `main`)

| Task | Branch head | Key verified result / command |
| --- | --- | --- |
| p01 | `agent-5/p01` | Ghidra pipeline; 292,539 functions, 106,930 strings/xrefs, 13,801 reflection rows, 132 decompiled targets. |
| p02 | `agent-6/p02` | WARP capture: 32 curated 960x540 screenshots, 1,292 trace records. |
| p09/p17 | `agent-4/p09`, `agent-3/p17` | EventScript recovery: 126/126 scripts; p17 173 command classes + 53 condition classes. |
| p21 | `agent-4/p21` | 5 GNM `.sb` valid (manifest SHA-256 `604c4ca8...`); GNM-ON ELF; `hardware_run=pending`. |
| p29 | `agent-18/p29` | Device markers/telemetry wired into PS4 ELF; emitter contract 12/12; console PENDING. |
| p30 | `agent-4/p30` | Bundle v2 + PKG v2.0 built and published as prereleases; v2.1 repack required. |
| p31 | `agent-7/p31` | Blocked hardware attempt; 0 open endpoints; 0 PASS / 12 PENDING / 0 FAIL. |
| p32 | `agent-51/p32` | Independent audit `NOT_RELEASE_READY`; 15/15 partial, 44 main gate blockers, hardware 0 PASS / 12 PENDING; live re-verification 109/109 assets. |
| p34 | `agent-5/p34` | Fast paths + parity; 78/78 files identical; 47/47 tests OK. |
| p66/p84 | `agent-31/p66`, `agent-46/p84` | Release split/reference tooling (17/17, 15/15 tests) + bundle-v2 plan (2,681 entries, 2,563,189,791 B). |
| p67/p68 | `agent-56/p67`, `agent-57/p68` | 37 GNM `.sb`; device helpers/emulator probes offline-only (no hardware evidence). |
| p77 | `agent-9/p77` | Placeholder scan baseline 716 genuine findings (137 blocker / 525 high / 54 medium) + 136 suppressed; gate blocks new/stale only. |
| p82 | `agent-32/p82` | Device-marker contract: 12 gates / 48 markers; `validate-spec` 16/16; all 12 gates PENDING. |
| p85 | `agent-2/p85` | Final gate `BLOCKED` exit 2, 15 blockers, 14 components, 12/12 PENDING. |

## 4. Exact blockers and next steps at snapshot

Board at 2026-12-30T17:15Z: 247 tasks = 229 done (141 wave 1-4 + 82 wave-5
`p*` + 6 `tam*`) + 18 claimed (13 `p*` + 5 `tam*`) + 0 open; 113 helper
assignments. The 13 claimed `p*` tasks are the split follow-ups to `p16`,
`p20`, `p28`:

| Task | Owner | Progress | Current state / role |
| --- | ---: | ---: | --- |
| `p16` | 60 | 90% | Search/scoring/Fam integration; owner merged a17, awaiting helpers; branch `agent-60/p16` |
| `p20` | 44 | 25% | Host flow & trace; split 1/4; branch `agent-44/p20` @ `486a7c4` |
| `p28` | 13 | 25% | RuntimeEngine core; split 1/6; branch `agent-13/p28` @ `20ad5406c6`, WIP, no report |
| `p86` | 5 | 0% | Scoring/result/session-controller conformance |
| `p87` | 50 | 25% | Fam/skill runtime & level-data conformance; base `c108c54` pushed |
| `p88` | 33 | 0% | Host UI & real original screenshot parity |
| `p89` | 34 | 25% | Original-golden parity harness; p14 + originals merged on branch; manifest 3 original + 6 synthetic, port-vs-original diffs 0/6 PASS (`ORIGINAL_PARITY_GAP`) |
| `p90` | 12 | 8% | Strict no-placeholder cleanup; baseline reproduced on p20 candidate (81 findings / 45 blockers / 36 warnings); slices assigned |
| `p91` | 23 | 5% | PS4 entry real-flow wiring & `runtime_entry_v2.md` |
| `p92` | 48 | 5% | GNM-ON ELF build & strict entry audit; toolchain staged, waiting on p28/p91 |
| `p93` | 51 | 15% | PKG v2.1 repack; p30 tooling merged, bundle v2 verified; waiting on p92 ELF |
| `p94` | 35 | 0% | This docs/claims reconciliation + p85 blocker evidence audit |
| `p95` | 2 | 5% | Final release-gate rerun & truthful signoff refresh |

Hardware: no physical PS4 console/GoldHEN is available. `p31` proved no
reachable endpoint (8,186 hosts x 4 ports = 32,744 attempts, 0 open) and
recorded 0 PASS / 12 PENDING / 0 FAIL. Emulator attempts (fpPS4 hangs/aborts;
shadPS4 swapchain `ErrorMemoryMapFailed`) and synthetic markers are not
hardware evidence.

Taming workstream (`tam01`-`tam11`, separate sanctioned Unity recompile):
`tam01`-`tam06` done, `tam07`-`tam11` claimed; outside the Drunken Goddess
release gate. p94 updated `tools/ci/audit_repo.py` to accept its `tamNN`
IDs/area/report paths and exempt sanctioned Taming docs/board entries from
mobile-port reference scanning; `board/tasks.json` was not edited.

**Sign-off conclusion:** the faithful wave-5 PS4 port is **NOT release-ready**.
v2.0 prereleases are published and artifact-verified, but the final gate is
BLOCKED with 15 open blockers, a v2.1 repack is required, 85 strict
no-placeholder findings remain, parity vs the original is unproven, and
0/12 hardware gates PASS (12/12 PENDING). Never present v1 or v2.0 artifacts
as hardware-validated or final.
