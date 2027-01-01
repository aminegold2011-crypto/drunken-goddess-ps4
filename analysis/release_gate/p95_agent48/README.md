# p95 helper evidence — agent-48

Independent final release-gate rerun and user-crash closure verification for
Drunken Goddess PS4 wave 5 (helper task `p95`, branch `agent-48/help-p95`).

All files here are derived evidence (JSON/text only; no original game binaries
or raw media are committed). Tool: `tools/ps4/p95/agent48/crash_closure_agent48.py`
(sha256 `76d495b451fb0cde57a1e5c366d7cca45c227b9104094926c2853790611f9a1e`,
35,682 B).

## Pinned tips

- Newest checked `origin/agent-2/p95`: `2c594d427ecd8ce812937b0572227aa940326d69`
  (checked 2027-01-01T01:55Z). It only adds refreshed
  `analysis/release_gate/final/*` (from `4bf6eace`) plus
  `analysis/release_gate/p95_owner/*`; `src/`, `scripts/`, `cmake/`,
  `CMakeLists.txt`, `CMakePresets.json` are identical to `4bf6eace`.
- Deep-verified candidate: `4bf6eace09bed2e67c4a5e47717a58f98bb63a49`
  (fresh host build + CTest + full refreshed gate bundle).
- Prior candidate: `a900566a502579624460917ada274978ec62195b` (baseline
  rerun; 197/197 CTest, 19 blockers).
- Regression pin: `393df311...` (test pin regression, fixed by
  `ef073ce9` / `4bf6eace`).
- Canonical final PKG source tree: `5ad3c14af19980e608cbaf7f840f82773c52d967`
  (`reproduce.sh repo_commit_at_build`). Its `src/`, `scripts/`, `cmake/`
  tree hashes equal `4bf6eace`/`2c594d42` (0 changed files under those paths
  between `5ad3c14a` and `4bf6eace`).
- Canonical v2.1 tag `ps4-fake-pkg-v2.1` = `35e15dee...` (exists on origin;
  not an ancestor of the p95 candidate; separate p93 lineage from merge-base
  `a8fc9f2a`).

## Verdict (truthful): BLOCKED — NOT RELEASE_READY

On `2c594d42` using its committed refreshed bundle:

| Command | RC | Result |
| --- | --- | --- |
| `release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out ...` | 2 | **BLOCKED**, `release_ready=false`, `host_checks_passed=false`, **19 blockers**, 14 components (5 PASS / 4 FAIL / 5 BLOCKED); console gates **0 PASS / 12 PENDING / 0 FAIL** |
| `release_truth_gate.py --root . --with-device-selftest --json --out ... --md ...` | 3 | `pending` 12/12 rows, 0 verified PASS, 0 truth errors, device selftest 116/116 |
| `check_wave5_no_placeholders.py --root . --strict --json-out ...` | 0 | PASS, 0 findings / 0 blockers / 0 warnings, rules 0/10, 292 files |
| `verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out ...` | 0 | PASS mode=reference, 37/37 |
| `ctest --test-dir D:\p95_a48\build4bf -C Release --output-on-failure` | 0 | 198/198 passed (build of identical source tree at `4bf6eace`) |

My fresh independent refresh on `4bf6eace` (separate worktree/build, 44
evidence files) produced the same verdict with **18 blockers** (p31 PASS on
that run; the committed `2c594d42` bundle has `p31_hardware_attempt` FAIL
because `test:p31_added_tests` hit a 300 s timeout — `returncode 124`).
Blockers on `4bf6eace`/`2c594d42` include: `host_build_tests` (p34 python
46/47, `validate_repo --quick` 27 pass / 8 fail / 10 skip), `release_artifacts`
(console PENDING + no live re-download of published v2.1 in refresh),
`parity_original` (parity gate rc=1, `ORIGINAL_PARITY_GAP`), `p28_runtime`
(`entry_has_console_command_support`), `p29_device_markers` (`verify_p29`
rc=1, 5 PASS / 1 FAIL `docs_stale_contract`), `p30_release` (console +
published artifact not re-verified + v2.1 repack fail-closed),
`p31_hardware_attempt` (timeout in committed bundle), `p34_performance`
(p34 python failure), `docs_claims` (6 blockers incl. 0/12 console).

Truth defects observed at `2c594d42`:

- Committed top-level `analysis/release_gate/final_verdict.json` is still the
  p85 snapshot (`tree.head=df88f5dd...`, 15 blockers, generated
  `2026-12-30T15:41:38Z`) while committed `analysis/release_gate/final/*` is
  the refreshed `4bf6eace` bundle. Re-running `release_gate.py` on the
  committed bundle yields the refreshed verdict recorded in `2c594d42/`.
- Committed `reports/tasks/p95.md` is unchanged from `4bf6eace` (9,759 B).

## Crash closure (user-reported interim TEST crash vs canonical final)

- Interim TEST pkg `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`,
  2,783,248,384 B, sha256
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`:
  0/3 boot pins; stale action-policy manifest
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
  (165,744 B, 18 copy / 66 transcode / 1 remux; 19 sha+bytes mismatches vs
  payload); eboot `7922a2a2...` (6,372,928 B) carries mangled
  `Program Files/Git/app0/assets/shaders` (0 NUL-wrapped shader literal);
  ELF `d6942f9a...`; 318 extras; local copy 415 files (4 dgpacks pruned;
  package report 418 staged + 2 header-only = 420).
- Canonical final single-file PKG
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (md5 `2ff15c6578807a96f54cb398f18ca41a`), official link
  `https://gofile.io/d/mIkbc6ge`; ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B), eboot
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B); 3/3 boot pins; 3 identical uniform720 manifests
  `370f53cf...` (292,017 B, 85/85, recomputed pack digest `a670e088...`);
  eboot clean (0 `Program Files`, 1 NUL-wrapped shader literal, only benign
  metadata path); ELF clean (0 `C:/`, 1 NUL-wrapped shader literal, 17
  `/app0` refs).
- `crash_closure_a48.json`: **verdict PASS, 38/38 checks, 0 failed**
  (agent-30 run). Boot slice: final exit 0, `ok=true`,
  `reached_title=true`, `final_phase=title`, `ticks=2482`,
  `trace_hash=f476557f2ade1144`, assets 12/12; interim exit 1,
  `AssetMissing: missing asset: Boot.umap`, ticks=1.
- Stepwise host matrix: A (318 extras only) -> `AssetMissing: Boot.umap`;
  B (+blueprint_probe.json) -> `AssetMissing: CS_Title_NewGame`;
  C (+title.json) -> `MediaPlaybackFailed` (logo video cannot load
  `analysis/video/video_inventory.json`); D (+video_inventory.json) -> exit
  0, title reached, ticks=2482, trace `f476557f2ade1144`.
- `crash_closure_original_a48.json`: **verdict PASS, 6/6 checks** against
  `C:\dgps4-cache\original`: original pak 592,471,391 B sha256
  `5ce71aed...` (4,633 entries, footer v12); shipping exe 151,393,064 B
  sha256 `9c657b78...`; all 85 extracted original `.mp4` (484,012,981 B)
  match the prepared manifest inputs and `video_inventory.json`; title.json
  index record `f393fbe3...`/8,457 B; blueprint_probe schema
  `dgps4.blueprint_probe/1`, 4201/4201 packages.
- Limit: host boot-slice proof is **not** physical PS4 console verification.
  Console gates remain 0/12 PASS. Canonical ELF embeds
  `DG_VIDEO_ENABLE_OPENH264=OFF` (movie decode hook null; peer F7), so PS4
  movie playback still needs a console/decoder decision.

## Directory map

- `2c594d42/` — exact gate outputs run by agent-48 on the newest owner tip
  (`final_verdict.json` 19 blockers, `components.json`, `truth_gate.*`,
  `placeholders.*`, `p30_reference.*`, `host_build_ctest.json`).
- `4bf6eace/` — exact gate outputs of my independent refresh/reruns on
  `4bf6eace` (18 blockers; `ctest.txt` 198/198).
- `refreshed_final_4bf6eace/` — complete 44-file refreshed
  `analysis/release_gate/final` bundle generated by
  `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` in a clean
  detached worktree at `4bf6eace` (uncommitted to owner branch; owner later
  committed a separate refresh in `2c594d42`).
- `a900566a/` — baseline exact gate outputs on prior candidate `a900566a`
  (197/197 CTest, 19 blockers).
- `crash_closure_a48.json`, `crash_closure_a30_stdout.txt` — 38/38 check run.
- `crash_closure_original_a48.json` — 6/6 original-game check run.
- `orig_movies_extract.json` — metadata manifest from extracting 85 original
  `.mp4` from the original pak with candidate `tools/video/extract_video.py`
  (metadata only; no video bytes).
- `a30_out_hashes.json`, `a30_SHA256SUMS.txt` — hashes of the 21 files in
  agent-30 canonical `out/` and the 17-entry `SHA256SUMS.txt` transcription.
- `regression_393df311_unittest.txt`,
  `regression_393df311_static.txt` — `393df311` regression evidence
  (`test_compile_gameplay_data`: 22 tests, 4 failures; hardcoded
  `test_bar_runtime.cpp:496` census pin `abc96512...` vs data
  `bd61f6a7...`).

## Exact command shapes

```powershell
# fresh evidence refresh (in clean detached worktree at pinned tip)
python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . `
  --out-dir analysis\release_gate\final --build-dir D:\p95_a48\build4bf `
  --tree-label "..."

# exact gates
python tools\ps4\release_gate\release_gate.py --root . `
  --evidence-dir analysis\release_gate\final --json-out D:\p95_a48\exact2c5\final_verdict.json
python tools\ci\release_truth_gate.py --root . --with-device-selftest --json `
  --out D:\p95_a48\exact2c5\truth_gate.json --md D:\p95_a48\exact2c5\truth_gate.md
python tools\ci\check_wave5_no_placeholders.py --root . --strict `
  --json-out D:\p95_a48\exact2c5\placeholders.json
python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 `
  --json-out D:\p95_a48\exact2c5\p30_reference.json
ctest --test-dir D:\p95_a48\build4bf -C Release --output-on-failure

# crash closure on agent-30 (bytes + boot slices + stepwise matrix)
python D:\p95_a48\p95_crash_closure_agent48.py `
  --cli C:\dgps4-a30\work\dg_boot_slice_cli_a25.exe `
  --interim-uroot C:\dgps4-a30\work\p93\interim_indep_extract\uroot `
  --interim-report C:\dgps4-a30\work\p93\interim_out\package-report.json `
  --final-uroot C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract\uroot `
  --elf C:\dgps4-a30\work\p93_a44_final_p95p87\out\drunken_goddess.elf `
  --matrix --matrix-dir D:\p95_a48\matrix --out D:\p95_a48\crash_closure_a48.json
```

## Key SHA-256 anchors

- `crash_closure_a48.json`: `1ed60df49c773ff0c8e05b2ead8c4dac08f6f56650b897ae13cd4dc21f80e3b8`
- `crash_closure_original_a48.json`: `fcf37578b99d7d2df1c086264eb89e803b981c953321a31e90c3cc991ce80264`
- `4bf6eace/final_verdict.json`: `314c4e29d2ae57d8aa4d61443013804aa0b5474de7df6b1c85f78ffcdf16993a`
- `2c594d42/final_verdict.json`: `434c659a492ae39e...` (49,790 B)
- `2c594d42/components.json`: `4fda8ec01d2bcc67...` (50,792 B)
