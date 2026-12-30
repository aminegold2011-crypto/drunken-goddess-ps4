# Release notes and artifact reconciliation

**Snapshot:** 2026-12-30T13:52Z, `origin/main` at
`b4cdd43c996259a14821763893b747446bc8d85f`.
**Canonical status:** [`docs/project_status.md`](project_status.md).
**Hardware sign-off:** [`docs/ps4/release_signoff.md`](ps4/release_signoff.md)
(all 12 gates **PENDING**).
**Machine-readable evidence:** [`analysis/release/release_snapshot.json`](../analysis/release/release_snapshot.json)
and [`analysis/release/wave5_branch_inventory.json`](../analysis/release/wave5_branch_inventory.json).

## 0. Bottom line: no wave-5 final release exists yet

At this snapshot the GitHub Releases API reports exactly four releases:
`originals`, `bundle-uniform720-v1`, `ps4-fake-pkg-v1.0`, and the internal
fleet-checkpoint release `agent-state`. **There is no `bundle-uniform720-v2`
and no `ps4-fake-pkg-v2.0` (or equivalent wave-5 final release).** No v2
bundle, v2 PKG, v2 split part, or v2 release hash is asserted here.

The published game artifacts are **historical wave-4 artifacts**:

- `ps4-fake-pkg-v1.0` packages the old clean-room prototype service shell that
  steps black frames; it is **not** the final faithful port and was **never
  validated on PS4 hardware**.
- `bundle-uniform720-v1` is the historical converted x12 payload bundle that
  v1 packages. It is real converted original content, but it predates the
  wave-5 bundle-v2 delta (font atlas pages, config updates, audio loop metadata
  patches) and predates the wave-5 runtime/GNM entry wiring.
- Wave-5 tasks are branch-only at snapshot (74 done `p*` task branches, none
  merged to `main`), and the final gates `p28`/`p29`/`p30`/`p31`/`p32`/`p85`
  are still in progress. See section 4 for exact blockers.

## 1. Published releases (verified via GitHub Releases API)

API query performed 2026-12-30T13:51:50Z with repository auth (token not stored
in this repo or in the snapshot). Full per-asset lists for all 102
`bundle-uniform720-v1` assets and all other release assets are recorded in
[`analysis/release/release_snapshot.json`](../analysis/release/release_snapshot.json).

### 1.1 `originals` (2026-12-29T09:35:22Z)

Original UE5 core input archive; not a port binary.

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `original-ue5-core.zip` | 1,195,412,703 | `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7` |

Release: <https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/originals>.
Contents: 107 original PC files excluding `_Bonus`; cache fetch command is
`python bin\ps4-fetch.py ensure`.

### 1.2 `bundle-uniform720-v1` (2026-12-29T22:31:25Z)

Historical wave-4 converted bundle: **102 assets** = 10 `*.dgpack` packs + 85
loose `movie_00.mp4`..`movie_84.mp4` + 7 metadata files. Total asset bytes
**2,544,510,426** (payload 2,543,275,823 B = 2,424,889,454 pack + 118,386,369
loose video; metadata 1,234,603 B). Release:
<https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/bundle-uniform720-v1>.

Packs (payload bytes; listed `*.dgpack` assets sit flat at the release root):

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `audio.dgpack` | 5,059,540 | `cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6` |
| `audio_bgm.dgpack` | 566,989,288 | `c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378` |
| `audio_se.dgpack` | 59,436,256 | `c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48` |
| `audio_voice.dgpack` | 358,782,048 | `fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db` |
| `core.dgpack` | 915,955 | `135f795c2a424ddd481f0112b17ff8bbb12eba48b8952f9dde9684c41a872f69` |
| `data.dgpack` | 2,321,633 | `781c47e4fd890ecb09d5dae7c3986fc3d180277cdf7dbffe47d50d16f1a25cde` |
| `fonts.dgpack` | 41,789,450 | `fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e` |
| `misc.dgpack` | 251,166,996 | `a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a` |
| `textures.dgpack` | 1,064,824,576 | `7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94` |
| `ui.dgpack` | 73,603,712 | `cd13831cfc9902cf9383c89086c4ef50b50a8d3c1a2666efcef4783916fc9aab` |

Metadata assets:

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `manifest.json` | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `bundle_lock.json` | 21,241 | `21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5` |
| `sha256_index.json` | 15,061 | `7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a` |
| `SHA256SUMS` | 8,165 | `25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e` |
| `budget_report.json` | 22,405 | `e229e323ef39deda68d12e86ded0f22a62fd41dd00ab76b5147434e5b56858db` |
| `budget_report.md` | 12,939 | `1d54afa8cd36f13a70783ec2f3b2e612288c587d2279a54f110a5d321525e2f0` |
| `bundle_report.json` | 43,167 | `fcc753ec3bdbd3a6f73a711d13dd5c985423c5aa02761725b748311752e9a35a` |

The 85 loose MP4 assets (`movie_00.mp4`..`movie_84.mp4`, 118,386,369 B total)
are enumerated with sizes and SHA-256 in `release_snapshot.json` and in the
release's `SHA256SUMS`. Reconstruct a local bundle by matching release basenames
to `manifest.json`, `packs/`, and `video/` as documented in the release body,
then verify every file against `SHA256SUMS`.

### 1.3 `ps4-fake-pkg-v1.0` (2026-12-29T22:36:33Z)

Historical full-mode unsigned fake PKG release (**5 assets**, **5 total
assets bytes 2,554,215,341**). Release:
<https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/tag/ps4-fake-pkg-v1.0>.

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa` | 1,992,294,400 | `5e4c492b8fc1825a054a94c7119ccb220260c1bbef39c79fdbbafca32ac2b58a` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab` | 561,840,128 | `1402f61f7eb8dcfdd8910d27bbd87dbea814f2a767b9197cb41149ce4c093ef1` |
| `SHA256SUMS.txt` | 509 | `9460805fbc5ef81cceff4c6ddae18112498e0911e8407339430979c8669f369a` |
| `package-report.json` | 78,199 | `7fc720a6e945f2bd2d09f494d073f4e7946b938187b7b34ae20004449749f2aa` |
| `build-info.txt` | 2,105 | `d855422e76711f2fc5f4b6faddb8d1c33ff239e3434d8f36e343fe85c08f59e4` |

Full PKG reconstructed by joining the two parts: 2,554,134,528 bytes, SHA-256
`976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467` (the
full-PKG hash is recorded in the release's `SHA256SUMS.txt`). The release body
records `pkg_validate` 28 `[OK]` / 0 `[FAIL]` and `pkg_extract` all staged
inner-PFS file hashes verified on the host, but **no PS4 hardware install or
launch was performed**. This v1 PKG is historical and must not be described as
a wave-5 real-port release.

To verify the published v1 assets:

```powershell
$tag = "https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/download/ps4-fake-pkg-v1.0"
Invoke-WebRequest "$tag/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa" -OutFile part-aa
Invoke-WebRequest "$tag/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab" -OutFile part-ab
Invoke-WebRequest "$tag/SHA256SUMS.txt" -OutFile SHA256SUMS.txt
cmd /c copy /b part-aa+part-ab IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
Get-FileHash IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg -Algorithm SHA256
# Expected: 976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467
```

### 1.4 Internal release `agent-state`

`agent-state` contains 617 fleet checkpoint assets (9,715,397,804 bytes) at the
13:51:50Z snapshot (internal checkpoints change continuously; it was 613 assets /
9,393,569,061 bytes at 13:45:31Z). It is internal fleet state, **not** a game
release, and is not part of the port's release artifacts.

## 2. Wave-5 final release: NOT PUBLISHED

The planned wave-5 release is owned by `p30` (claimed by agent-4 at snapshot;
no owner branch pushed on origin) and depends on `p28` (PS4 entry wiring) and
`p29` (markers/telemetry wiring), both also claimed with no pushed owner branch
at snapshot.
Expected release labels such as `bundle-uniform720-v2` and
`ps4-fake-pkg-v2.0` are planning names only; **no such tag, asset, size, hash,
or part count exists today**.

### 2.1 Bundle v2 plan (projection only, from branch `agent-46/p84`)

Verified on branch `agent-46/p84` at
`9d7bd1046979198cdb2e4686ef6be3710148953b` (not merged to `main`):

- Plan tool: `tools/assets/bundle_v2_plan.py`; plan JSON
  `analysis/bundle/bundle_v2_plan.json` (117,860 B, SHA-256
  `06f64f63963a9d0bfd77cb6f24a0fc4b9fefc2c0acc018b3b79ea8ba17089023`);
  human plan `docs/assets/bundle_v2_plan.md` (40,642 B, SHA-256
  `2f5ebcd50a40b5a8f457936c5f5df53108f0c363f7bb4d94abda50a2c7bcdef1`).
- Projected v2 manifest: **2,681 entries** (2,596 packed + 85 loose), 10 packs;
  delta from v1: 48 font-atlas additions (47 R8 texture pages + 1 metrics data
  entry), 4 config updates, 4 audio loop metadata patches, 0 removals.
- Anchored total projection: **2,563,189,791 B** (pack 2,444,803,422 B +
  loose 118,386,369 B; +19,913,968 B over v1), with rule-only bounds
  **[2,544,399,391, 2,588,753,951] B** against the 2,684,354,560 B (2.5 GiB)
  budget. Anchored headroom is 121,164,769 B. These are projections, **not**
  built-artifact hashes.
- Excluded/blocked from v1 delta at plan time: MediaTexture
  `MP_MainGame_Runskill_Video`, 32 non-widget packages without converted
  payloads, 4 MediaPlayer runtime bindings, 235 DataAssets (analysis JSON only),
  and no new 3D payloads beyond the v1 inventory; do not synthesize entries.
- `p84` has no payload cache on its VM (`status:
  PLAN_ONLY_NO_PAYLOAD_BUILD_ON_THIS_VM`); the real bundle build requires a
  cache VM with the original files plus `C:\dgps4-cache\analysis` payloads.

### 2.2 Packaging tooling pre-v2 verification (branch `agent-31/p66`)

Verified on branch `agent-31/p66` at
`3cef87212ba3789496efa2f8ed0afff81c927991` (not merged to `main`):

- Added `scripts/ps4/bundle_reference.py` and `scripts/ps4/release_split.py`
  (splits any verified PKG into parts strictly `< 2 GiB`, default chunk
  1,992,294,400 B = 1,900 MiB; verify/join support) plus versioned-reference
  support in `scripts/ps4/package_full.py` and docs section 9.6 in
  `docs/ps4/packaging.md`.
- Unit tests: `test_release_split.py` 17/17 OK; `test_bundle_reference.py`
  15/15 OK; workflow validator OK.
- Full-mode **tooling validation with the real v1 bundle and a fixture ELF**
  (explicitly not a v2 release): PKG
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2,554,134,528 B, SHA-256
  `a0ce314e32255980152813a228645da619176614c3a12f7070d8673d0b3e3dc7`;
  `pkg_validate` 28 `[OK]` / 0 `[FAIL]`; `pkg_extract` verified 100/100 staged
  files; 2 release parts (`part-aa` 1,992,294,400 B SHA-256
  `566cf77ac93075736099ea6bc99e61dce39a42e87a8cbc43fcfa9b74c1132b2f`,
  `part-ab` 561,840,128 B SHA-256
  `1402f61f7eb8dcfdd8910d27bbd87dbea814f2a767b9197cb41149ce4c093ef1`);
  independent verify/join reproduced the original PKG SHA-256 exactly.
- Synthetic fixture pipeline test also passed (synthetic 9-pack/18-entry
  fixture, PKG 6,619,136 B, 28/0 validate, 19/19 extract, 3 test split parts,
  reproduce replay OK, tamper rejected) and is test evidence only, not a release.

### 2.3 Wave-5 final build and reproduction commands (pending `p30`)

These commands are the handoff recorded by p84/p66; they require the original
and analysis caches, a merged/integrated wave-5 tree, and merging or checking
out `agent-46/p84` + `agent-31/p66` (the plan tool, bundle reference and split
tool are not on `main` at snapshot). They are **not** a published release and
have not produced v2 artifacts yet.

```powershell
# 1. Build/verify bundle v2 on a cache VM (p84 plan; 2,681 entries projected)
python tools\assets\bake_font_atlas.py --check --json
python tools\assets\bundle_v2_plan.py --emit-overlay build\assets\v2_overlay
python tools\assets\build_game_bundle.py --out build\assets\bundle_uniform720 `
  --build-id game-bundle-v2 --generated-utc 2026-01-01T00:00:00Z `
  --video-variant uniform720 --fragment-overlay build\assets\v2_overlay `
  --extra-fragment analysis\fonts\font_atlas_fragment.json --check-determinism --json
python tools\ps4\validate_asset_manifest.py build\assets\bundle_uniform720\manifest.json `
  --root build\assets\bundle_uniform720 --verify-payloads

# 2. Record a versioned metadata reference (p66 tool; never commit payloads)
python scripts\ps4\bundle_reference.py create --bundle-dir build\assets\bundle_uniform720 `
  --out analysis\bundle_v2 --label bundle-uniform720-v2 --generated-utc 2026-01-01T00:00:00Z
python scripts\ps4\bundle_reference.py verify --reference-dir analysis\bundle_v2

# 3. Build the full-mode wave-5 fake PKG with the final runtime ELF and GNM shaders
python scripts\ps4\package_full.py --mode full --bundle-dir build\assets\bundle_uniform720 `
  --reference-dir analysis\bundle_v2 --elf out\drunken_goddess.elf --out out `
  --shader-dir build\assets\shaders --prepared-movies-manifest build\assets\prepared_movies_manifest.json

# 4. Split and independently verify/join (parts must be < 2 GiB)
python scripts\ps4\release_split.py split --pkg out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --report out\package-report.json --build-info out\build-info.txt `
  --reproduce out\reproduce.sh --out out\release
python scripts\ps4\release_split.py verify --release-dir out\release `
  --full-pkg out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --json
python scripts\ps4\release_split.py join --release-dir out\release --out scratch\joined.pkg --json
```

Checks required before publishing `p30`: built candidate totals match the plan
(2,681 entries, 2,596 packed, 85 loose, 10 packs; anchored 2,563,189,791 B
within rule bounds); `package-report.json` confirms `status=ok`,
`reference_verified=true` (`reference_kind=versioned-reference-json`, expected
label), `pkg_validate` 28/0, and `pkg_extract` matched == checked;
independent `release_split.py verify` and `join` reproduce every size/hash;
only then publish `<2 GiB` parts + `SHA256SUMS` + report/build-info/reproduce
and record exact hashes in the p30 report.

## 3. Verification commands that work on the current branch

Observed on 2026-12-30 on agent-30 (Windows Server 2022 RDP, Python 3.12.10,
CMake 3.31.6, MinGW g++ 14.2.0, C++20):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20
python scripts\ps4\device\selftest.py
python tools\ps4\selftest_validate_asset_manifest.py
python tools\assets\make_fixture.py --check tests\fixtures\dgpack
python tools\ci\check_release_gaps.py
```

Results: host build and CTest **141/141 passed** (`EXIT=0`); device helper
selftest **90/90**; asset manifest selftest **RESULT: ALL PASS**; dgpack
fixture check **FIXTURE CHECK OK**; historical q08 gap checker **RESULT: PASS**
(6/6 checks). These validate the existing host code/helpers only. They do not
validate a wave-5 PS4 release, GNM rendering, or any hardware gate.

### 3.1 Wave-5 branch-only verification pointers

Every command below must be run on the named task branch (or a merge that
includes it), not on `main` at snapshot:

| Task | Branch head | Key verified result / command |
| --- | --- | --- |
| p01 | `agent-5/p01` | Ghidra pipeline; indexes 292,539 functions, 106,930 strings/xrefs, 13,801 reflection rows, 132 decompiled targets; `python tools\rev\verify_indexes.py` per report. |
| p02 | `agent-6/p02` | WARP capture: 32 curated 960x540 screenshots, 1,292 trace records; 8 golden categories captured. |
| p09/p17 | `agent-4/p09`, `agent-3/p17` | EventScript recovery 126/126 scripts, 481 vectors, 134/134 checks; p17 173 command classes + 53 condition classes (branch-only). |
| p21 | `agent-4/p21` | 5 GNM `.sb` valid (manifest SHA-256 `604c4ca8...`); deterministic PSBC binary; 3 sample ELFs + 3 fake PKGs (28/0 each), runtime ELF with GNM on; `hardware_run=pending`. |
| p66 | `agent-31/p66` | `python tests\ps4\test_release_split.py` 17/17; `python tests\ps4\test_bundle_reference.py` 15/15; full-mode tooling run at v1 scale (section 2.2). |
| p67 | `agent-56/p67` | 37 GNM `.sb` validated, manifest SHA-256 `3a1a8564...`; console execution PENDING. |
| p68 | `agent-57/p68` | `python scripts\ps4\device\selftest.py` 90/90; `harness_selftest.py` 31/31; emulator probe 16/16; fpPS4/shadPS4 attempts logged and failed as documented; hardware harness offline-only. |
| p31 | `agent-7/p31` | `python tools\ps4\p31_console_reachability.py --out . --json` exit 0 (`hosts=8186 attempts=32744 open=0`); 4/4 unit tests; attempt run manifest verify exit 0, evaluate/signoff exit 3 PENDING; 0 PASS / 12 PENDING / 0 FAIL. |
| p77 | `agent-9/p77` | `python tools\qa\placeholder_scan.py --gate --strict-stale --baseline analysis\placeholder_scan.json` PASS (no new/stale) with baseline still **716 genuine findings** (137 blocker/525 high/54 medium) + 136 suppressed benign. |
| p78 | `agent-53/p78` | `python tools\ci\wave5_gates.py run --root .` on branch: `PASS gates=6 passed=5 failed=0 skipped=1` (placeholder scan SKIP); on merged branch worktree report records `6/6 PASS`. |
| p82 | `agent-32/p82` | `python scripts\ps4\device\device_markers.py validate-spec` 16/16; `marker_selftest.py` 118/118; `selftest.py` 90/90; 12 gates / 48 markers contract, **all 12 hardware gates PENDING**. |
| p84 | `agent-46/p84` | `python tools\assets\bundle_v2_plan.py --check` OK; projected 2,681 entries / 2,563,189,791 B; plan-only, no payload build. |

## 4. Exact blockers for the final release

| Task | Owner at snapshot | State at snapshot | What blocks final completion |
| --- | --- | --- | --- |
| p16 | agent-60 | Claimed, progress 86; owner branch `agent-60/p16` at `cebe54f9...`; no task report | Final host search/scoring/Fam recovered-logic integration; wave-5 host flow still not complete/merged. |
| p20 | agent-44 | Claimed, progress 10; no pushed owner branch | Full host playthrough parity without placeholders must consume p15/p16/p17/p18/p19; p18 branch itself reports PS4/console PENDING and pipeline parity residuals. |
| p28 | agent-13 | Claimed, progress 10; no pushed owner branch | Wire real runtime into PS4 entry replacing service shell; no wave-5 entry ELF/PKG exists. |
| p29 | agent-18 | Claimed, progress 10; no pushed owner branch | Wire device markers/telemetry/evaluator to wave-5 real ELF; p82 contract documents stale wave-4 marker namespaces/missing emitters. |
| p30 | agent-4 | Claimed, progress 0; no pushed owner branch | Build validated real bundle v2 + full-mode PKG v2 + split release and publish exact hashes; depends on p28/p29. |
| p31 | agent-7 | Claimed, progress 0; owner branch `agent-7/p31` at `58e74e59...` with blocked report (`reports/tasks/p31.md`, 19,262 B, SHA-256 `0fdf631c...`) | PS4 hardware validation attempt on GoldHEN console: **no console reachable** (8,186 hosts x 4 ports = 32,744 connect attempts, 0 open), attempt run evaluated exit 3 / `overall=pending` (0 pass / 0 fail / 10 pending), strict signoff exit 3 / PENDING. 0 PASS / 12 PENDING / 0 FAIL; fpPS4 host-only attempts are not hardware evidence. |
| p32 | agent-51 | Claimed, progress 0; no pushed owner branch | Independent parity + no-placeholder audit (q08 successor) has not delivered a register; `docs/RELEASE_GAPS.md` is the historical q08 wave-4 audit only. |
| p34 | agent-5 | Claimed, progress 10; no pushed owner branch | PS4 performance/memory tuning; p81 harness exists branch-only and has 3/18 host software-renderer budget failures; console budgets unmeasured. |
| p36 | agent-54 | Claimed, progress 0; no pushed owner branch | Hardware bugfix follow-up wave; depends on p31 hardware findings. |
| p85 | agent-2 | Claimed, progress 0; no pushed owner branch | Final wave-5 release gate/signoff verifier; no hardware => hardware gates must stay PENDING, never faked. |
| p33 | agent-30 | This branch `agent-30/p33` | Documentation/release-notes/signoff reconciliation; records the above truthfully and does not assert a release. |

The separate `tam01`-`tam06` workstream (Taming Massage Parlor recompile:
tam01=agent-33, tam02=agent-59, tam03=agent-36, tam04=agent-56, tam05=agent-52,
tam06=agent-9) is claimed on the same board but is outside the Drunken Goddess
wave-5 release gate at snapshot.

**Sign-off conclusion:** this documentation pass is complete for the current
snapshot, but the final wave-5 faithful port release is **BLOCKED**. Publishing
v2, passing hardware gates, or claiming no placeholders remain would contradict
the evidence above.
