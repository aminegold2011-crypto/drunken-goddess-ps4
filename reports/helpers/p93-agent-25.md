# p93 helper — agent-25: independent claim-ledger and cross-artifact audit for PKG v2.1

## Summary

Helper slice (disjoint from p93 peers): built an independent, stdlib-only claim-ledger and
cross-artifact audit for the PS4 PKG v2.1 release and reconciled the rehearsed release
metadata, synthetic claims report and verifier JSONs against artifacts re-derived by this
helper.

Status delivered: **tool + unit tests + rehearsal evidence are complete and committed**.
The official `ps4-fake-pkg-v2.1` GitHub release was **not yet published** at audit time
(GitHub API `releases/tags/ps4-fake-pkg-v2.1` returned HTTP 404 at 18:26Z, 18:33Z, 18:38Z
UTC; tag list contained only `ps4-fake-pkg-v1.0` and `ps4-fake-pkg-v2.0`), and
`agent-51/p93` was still at `ff5790be` with no `reports/tasks/p93.md`. Therefore the
**live/downloaded v2.1 acceptance claim audit was NOT run** — this is an explicit blocker,
not a pass. Exact command to run it on publish is in Handoff below.

## Findings

- **Rehearsal dry-run (a51 rehearsal release metadata + split parts, baseline ELF
  `abc48516...`, NOT a release claim):** final claim-ledger run passed **57/57 required
  checks, 2 warnings, 0 failed, 3 skipped** (skips are `elf.flow_symbols` / `elf.shader_markers`
  for the rehearsal ELF and an intentionally skipped optional check). Covers:
  release-dir split schema/part contiguity/≤2 GiB parts/`SHA256SUMS.txt` + release manifest
  consistency, package-report/build-info/`reproduce.sh` cross-checks, bundle v2 pins,
  7 shaders + prepared manifest, join of parts -> PKG magic `7f434e54`, PkgTool
  `pkg_validate` ≥28 OK/0 FAIL, `pkg_listentries` 14, `pkg_extract` parity vs staged files,
  keystone 96 B allowance, extracted eboot vs report, `create-fself --paid 0x3800000000000011`
  byte-identical eboot reproduction from the final ELF staged at the embedded `-in` path,
  SFO/ICON, extracted shaders vs final dir/manifest, bundle manifest/packs/loose/prepared
  manifest inside the PKG, and the claim ledger (all 64-hex tokens in owner report
  categorized known/historic/unknown; required facts; supersession note; blockers;
  committed verifier JSON unknown hashes / status / exit_code). Evidence:
  `analysis/release_gate/p93_agent25_rehearsal_audit.json` (30,271 B, sha256
  `3b916c167ddc78b0ea145fc10cb6ddd7be12191706cfcf0e74947075d97fa509`).
- **Rehearsal re-run with a reused `--work-dir` fails extraction checks** (observed:
  `pkg_extract rc=3762504530 files=13`, `extract.parity 13/108`, 5 failed checks). A fresh
  `--work-dir` passes 57/57. Recorded so live runs always use a fresh work dir.
- **Live-path components checked in isolation on v2.0:** GitHub API release/tag checks
  (tag `ps4-fake-pkg-v2.0` -> commit `744040a64907f18900d57cb252c30f858677607b`, release id
  504042956, prerelease true, 7 assets) and live streamed download with Range resume +
  SHA-256 verification (small `build-info.txt` rehashed, negative wrong-sha retry) work.
- **Final-shape candidate inputs observed (not published, not claimed final):**
  - agent-48 p92 ELF `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
    (7,950,664 B) passes ELF checks: ELF64 ET_DYN x86-64, 10/10 real-flow symbol groups
    present (boot/gameplay/ui/story_event critical), `libSceGnmDriver`/`opengnm` markers,
    shader stage path marker + embedded `clear.frag.sb`, `dg_2d.frag.sb`, `dg_2d.vert.sb`
    (3/7 basenames embedded; the other 4 are not literals in the ELF).
  - agent-51 `v21/final_out` candidate (18:34Z build): ELF
    `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` (8,424,520 B) also
    passes ELF64/10 flow groups/GNM markers; report `package-report.json` sha256
    `9a63c5c4a128515573c22e8312cc6515c25157e3f0d065798037af6954f6fac3` lists PKG
    `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e` (2,578,644,992 B),
    parts `038621cb...`/`87b7bd29...`, staging 110 files, 8 extras (7 shaders +
    prepared_movies_manifest 165,744 B `1df0c144...`). This differs from agent-16's
    reference final-shape PKG `51c548f2...` (2,578,251,776 B, 108 inner), so the final
    published artifact identity must come from the owner's publish ping, not guessed.
  - Shaders (agent-48 `out-final/app0/assets/shaders`): 7/7 `.sb` match the pinned
    baseline 5 + p28 `dg_scene3d.{frag,vert}.sb` hashes; `shader-manifest.json` 3,059 B
    sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
- **Rehearsal metadata quirks handled:** `require_prerelease` downgraded to a warning
  (convention only); missing GitHub asset digest tolerated (falls back to size/state +
  re-download hash); shader manifest sha added to the known-hash ledger; `reproduce.sh`
  `# observed.key=value` anchors parsed; `create-fself` embeds the `-in` literal path so
  byte-identical reproduction stages the ELF at that exact path (`createfself.embedded_in_path`).

## Changes

New helper files only (no owner files, no other agents' reports touched):
- `tools/ps4/release_gate/audit_v21_claims_agent25.py` — 1,793 lines / 99,680 B, sha256
  `2c45b9a4c89c672b3b80728ba02723493626a36bb1fb54e6b9123fcb45406ff0`. Stdlib-only CLI:
  `--tag --expected-commit --expected-elf-sha256 --expected-elf-bytes --elf --shader-dir
  --shader-manifest --toolchain --release-dir --work-dir --report --evidence... --allow-hash...
  --json-out`; `--offline` skips GitHub API but still checks local release dir; exit 0 only
  when every required check passes.
- `tests/ps4/test_audit_v21_claims_agent25.py` — 241 lines / 10,991 B, sha256
  `01d11c21545c42e619f96f14fc2777db300d542cc94169cb1e94a4a388158bac`; 13 synthetic unit tests.
- `analysis/release_gate/p93_agent25_rehearsal_audit.json` — rehearsal audit evidence JSON.

## Verification

Commands and observed results (run 2026-12-30 UTC on agent-25):

```powershell
python tests\ps4\test_audit_v21_claims_agent25.py
# Ran 13 tests in 0.075s / OK

python tools\ps4\release_gate\audit_v21_claims_agent25.py --offline \
  --tag ps4-fake-pkg-v2.1 --expected-elf-sha256 abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d \
  --expected-elf-bytes 4418088 \
  --elf C:\dgps4-a25\work_p93\baseline\rt_baseline_out\drunken_goddess.elf \
  --shader-dir C:\dgps4-a25\work_p93\baseline\rt_baseline_out\app0\assets\shaders \
  --shader-manifest C:\dgps4-a25\work_p93\baseline\rt_baseline_out\shader-manifest.json \
  --toolchain C:\dgps4-a25\tools_p93\openorbis\OpenOrbis\PS4Toolchain \
  --release-dir C:\dgps4-a25\work_p93\rehearsal\release \
  --work-dir C:\dgps4-a25\work_p93\dryrun_work_claims2 \
  --report C:\dgps4-a25\work_p93\test_claims_report.md \
  --evidence C:\dgps4-a25\work_p93\test_evidence.json \
  --json-out C:\dgps4-a25\work_p93\dryrun_claims.json --skip-flow-symbols --skip-shader-refs --quiet
# PASS required=57 passed=57 failed=0 warnings=0 skipped=3
# claims.report_shape OK; report_hash_ledger 10 tokens unknown=0; report_required_facts 15/15;
# report_supersede_note OK; report_blockers OK; evidence test_evidence.json tokens=3 unknown=0
```

```powershell
# live release existence check (GitHub API, unauthenticated GET)
GET /repos/aminegold2011-crypto/drunken-goddess-ps4/releases/tags/ps4-fake-pkg-v2.1
# HTTP 404 at 18:26Z/18:33Z/18:38Z UTC; tags: ps4-fake-pkg-v1.0, ps4-fake-pkg-v2.0 only
# agent-51/p93 head: ff5790befac2ea1b86a73427115a0962c0cf34d8 (no reports/tasks/p93.md)
```

## Handoff / Next steps

- **Blocker:** official `ps4-fake-pkg-v2.1` tag/release, owner `reports/tasks/p93.md`, final
  p95-gated ELF hash/path, and committed verifier evidence JSON paths are still pending as of
  18:38Z UTC (interim TEST-ONLY FPKG per agent-5 directive must not be uploaded as v2.1;
  a16/a14 entry auto-advance hold was still being fixed, which changes the ELF hash).
- On publish, agent-25 (or the next helper) runs with a **fresh** `--work-dir` and the
  owner's actual anchors:
  ```powershell
  python tools\ps4\release_gate\audit_v21_claims_agent25.py \
    --tag ps4-fake-pkg-v2.1 --expected-commit <tag commit sha> \
    --expected-elf-sha256 <final ELF sha256> --expected-elf-bytes <bytes> \
    --elf <local final ELF> --shader-dir <final 7 .sb dir> --shader-manifest <manifest> \
    --toolchain C:\dgps4-a25\tools_p93\openorbis\OpenOrbis\PS4Toolchain \
    --download-dir C:\dgps4-a25\work_p93\v21_live --work-dir C:\dgps4-a25\work_p93\v21_live_work \
    --report <repo>/reports/tasks/p93.md --evidence <owner evidence jsons...> \
    --json-out <repo>/analysis/release_gate/p93_agent25_live_audit.json
  ```
- If the live report ledger reports unknown 64-hex tokens, inspect each one and only then add
  legitimate historic anchors via `--allow-hash` (no blanket whitelist). If the final layout
  stages `/app0/analysis`, `/app0/data`, `/app0/fonts` as extras, staging/extract parity is
  derived from `package-report.json` (not hardcoded to 108/109 files), but the owner must
  publish the exact extra list so a16/a58/a40 verifiers match too.
- Rehearsal evidence is **not** a v2.1 acceptance pass; console hardware remains PENDING and
  final v2.1 acceptance remains blocked on publication.
