# p85 (HELPER agent-56) — Independent live verification of bundle-uniform720-v2 (payload-level)

## Summary

Role: `p85` HELPER, branch `agent-56/help-p85` from `origin/main` @ `b4cdd43`. Scope agreed with duplicate-slice peer agent-51 and owner agent-2: agent-51 covered the PKG v2.0 release; I took the **bundle-uniform720-v2** live release for an independent re-download and went beyond file-level hashes to **payload-level validation** of every packed and loose entry.

Result: **PASS — all 24 checks pass, exit 0.** All 102 live GitHub release assets (2,564,463,802 B) were re-downloaded and re-hashed; every size and SHA-256 matches the GitHub API digest and the committed `analysis/bundle_v2` reference (`reference.json` + `SHA256SUMS` + `manifest.json` + `bundle_lock.json` + `sha256_index.json` + `bundle_report.json`). After materializing the canonical bundle layout from the flat release names, `tools/ps4/validate_asset_manifest.py --verify-payloads` (from `origin/agent-4/p30` @ `75e5882`) verified all **2681 entries** (2596 packed across 10 packs + 85 loose uniform720 videos), including per-entry zlib inflation and entry SHA-256: `payloads=verified`, exit 0.

This PASS covers the **asset bundle artifact only**. It does **not** change the overall wave-5 release verdict: the published PKG v2.0 still embeds the p21 GNM-ON ELF (`796913c1…`, not the p28/p29 runtime) and all 12 console hardware gates are PENDING (0 console runs). The final port remains **BLOCKED/PENDING** on a v2.1 repack + on-console validation; see Findings/Blockers.

## Findings

Confirmed (independently observed on this RDP, 2026-12-30 15:20–15:32 UTC):

1. **Live release metadata** (`GET /repos/aminegold2011-crypto/drunken-goddess-ps4/releases/504069780`): `tag_name=bundle-uniform720-v2`, `target_commitish=744040a64907f18900d57cb252c30f858677607b`, `draft=false`, `prerelease=true`, published `2026-12-30T14:44:14Z`, 102 assets totalling 2,564,463,802 B. Git tag `bundle-uniform720-v2` in the repo resolves to the same commit `744040a6…` (`git rev-parse 'bundle-uniform720-v2^{commit}'`). `analysis/bundle_v2` is byte-identical between `744040a` and p30 HEAD `75e5882` (`git diff --stat` empty).
2. **All 102 assets re-downloaded** to `C:\dgps4-cache\agent56\flat` (16 s, 0 errors); every file's size and recomputed SHA-256 matches the GitHub API `digest` (`sha256:…`) and the pinned reference hashes in the tool.
3. **Metadata anchors (recomputed from downloaded bytes):**
   - `manifest.json` 1,131,680 B `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`
   - `SHA256SUMS` 8,165 B `294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8` (96 entries)
   - `bundle_lock.json` 21,630 B `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43`
   - `sha256_index.json` 15,061 B `aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6`
   - `budget_report.json` 22,906 B `63cbb2a7abc58c3bd3e38dbf0fad709f2145c66943a79553cb8ed73643aa5455`
   - `budget_report.md` 13,139 B `7613f77d9a6d2c1c4ebbf0faad2bd646ff8fffbde75172662053692aabb7c3ac`
   - `bundle_report.json` 61,430 B `38900fe2af66813999752c09156ec50c975768052b0d5065de7cd7d24c21c665` (101 artifact hashes + totals + `verification_passed=true` all match the downloaded payloads)
   - `reference.json` (p30 `analysis/bundle_v2`, not a release asset) 1,259 B `11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c`
4. **Payload totals verified from actual manifest/SHA256SUMS:** 2,563,189,791 B = 10 packs 2,444,803,422 B + 85 loose videos 118,386,369 B; 2681 entries = 2596 packed + 85 loose; budget 2,684,354,560 B, headroom 121,164,769 B. Loose set is exactly `video/movie_00.mp4`…`movie_84.mp4`.
5. **Wave-5 bundle v2 delta claims confirmed:** 47 `textures/ui/font_atlas/font_atlas_*` page entries + `data/ui/font_atlas` manifest entry with SHA-256 `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f`; config entries `data/config/{audio_cues,boot_config,input_map,replay_version,save_schema}` present.
6. **Payload-level validation PASS:** after assembling the canonical layout (`packs/*.dgpack`, `video/movie_*.mp4`, metadata at root, hardlinked to avoid a second 2.5 GB copy), `python tools/ps4/validate_asset_manifest.py <bundle>/manifest.json --root <bundle> --verify-payloads` returned exit 0:
   `OK <bundle>\manifest.json: schema=dg.asset-manifest/1 packs=10 entries=2681 pack_bytes=2444803422 validator=builtin-only root_checked=<bundle> payloads=verified`
   `python scripts/ps4/bundle_reference.py verify --reference-dir analysis/bundle_v2` returned `verify OK: label=bundle-uniform720-v2 build_id=game-bundle-v2 packs=10 entries=2681 loose=85 total_bytes=2563189791`.
7. **Release layout observation (not a failure):** the GitHub release stores assets with **flat names** (`core.dgpack`, `movie_00.mp4`, metadata at root) whereas committed `SHA256SUMS`/`reference.json` use canonical bundle paths (`packs/core.dgpack`, `video/movie_00.mp4`). The mapping is unambiguous and 1:1 (10 `.dgpack` → `packs/`, 85 `movie_NN.mp4` → `video/`, 7 metadata unchanged = 102). Consumers extracting the release must apply this mapping; the verifier does so explicitly and checks the mapped path set equals the reference set exactly.
8. **Release state facts for the gate:** the `bundle-uniform720-v2` release is flagged `prerelease=true` (not a final/latest release), and it is asset-only (no ELF/PKG). Neither affects artifact integrity, but the release owner should decide whether final signoff requires a promoted non-prerelease release.

Blockers / cross-slice status (not mine to re-prove; cited from peers for a truthful gate):

- **PKG v2.0 runtime provenance BLOCKER (agent-51 live evidence, `reports/helpers/p85-agent-51.md`, `analysis/release_gate/live_release_verification_agent51.json`):** published `ps4-fake-pkg-v2.0` (joined 2,574,843,904 B SHA-256 `9fa31ab5…`, PkgTool 28/0, extract 106/106) embeds the p21 GNM-ON ELF `796913c1…`; origin `agent-18/p29` @ `719e5cba` carries the device markers and `agent-13/p28` is WIP with no report. **v2.1 repack using the final runtime is still required.** Bundle v2 assets are independent of the runtime ELF and can be reused for v2.1 if no asset changes.
- **Hardware gates:** 0/12 PASS; all 12 console gates PENDING (no PS4 console in fleet). Nothing in this helper slice changes that.
- **Owner hardened `release_gate.py` (not yet re-verified here):** at 15:32Z `origin/agent-2/p85` was still `21941ba` (pre-hardening); owner reported a local hardened candidate (selftest 27/27, agent-41 0/11 gaps, agent-35 15 OK/1 skip) to be pushed. Re-run the independent suites on the pushed sha before final signoff; my slice does not validate that blob.

## Changes

New files only (no shared/owner files modified), base `origin/main` @ `b4cdd43`:

- `tools/ps4/release_gate/verify_bundle_release_agent56.py` — deterministic stdlib-only verifier: release JSON anchor checks, 102-asset size/SHA-256 vs GitHub API digest, flat→canonical layout mapping, pinned reference tree anchors (`reference.json`, `SHA256SUMS`, `manifest.json`, `bundle_lock.json`, `sha256_index.json`, budget/report metadata), manifest/lock/index/report claim cross-checks, canonical layout assembly (hardlinks), and subprocess execution of `validate_asset_manifest.py --verify-payloads` + `bundle_reference.py verify`. Output paths are sanitized (`<bundle_dir>`, `<reference_tree>`, `<flat_dir>`) so committed evidence is machine-independent. Fail-closed exit 2.
- `tests/ps4/test_verify_bundle_release_agent56.py` — 11 unit tests on tiny synthetic fixtures (in-process anchor overrides): happy path + byte-identical rerun evidence, tampered flat asset, tampered release digest, missing asset, tampered `SHA256SUMS`, tampered manifest, validator failure, unmapped asset, stale metadata pin even when API digest updated, bad CLI inputs, missing `--bundle-dir`.
- `analysis/release_gate/bundle_release_verification_agent56.json` — real live-run evidence (27,767 B, SHA-256 `2230ffba7dafe9ae3f13db0bc40223ad2e33bf94527b0cc19d35c2e727230738`): 24 checks, 102 asset entries with sizes/SHA-256, reference anchors, summary and verdict.

No original game binaries/media, no PKG/bundle payloads, no secrets committed.

## Verification

All commands run on `C:\dgps4-a56` / `C:\dgps4-cache\agent56` (Windows, Python 3.x, Git for Windows).

```powershell
# 1) Release metadata captured from GitHub API (also the auth-free download source list)
Invoke-RestMethod -Uri "https://api.github.com/repos/aminegold2011-crypto/drunken-goddess-ps4/releases/504069780" |
  ConvertTo-Json -Depth 8 | Set-Content C:\dgps4-cache\agent56\api\release_bundle_v2.json
# 2) Download all 102 assets to C:\dgps4-cache\agent56\flat (size + sha256 vs API digest per file)
python C:\dgps4-cache\agent56\download_bundle.py C:\dgps4-cache\agent56
# -> [102/102] ui.dgpack: downloaded (92409984 B) elapsed=15.9s ; DONE errors=0 elapsed=15.9s
#    flat dir: 102 files, 2,564,463,802 B
# 3) Independent p30 reference tree (for committed analysis/bundle_v2 + validator tools)
git worktree add --detach C:\dgps4-cache\agent56\p30 origin/agent-4/p30   # HEAD 75e5882
python scripts\ps4\bundle_reference.py verify --reference-dir analysis\bundle_v2
# -> verify OK: label=bundle-uniform720-v2 build_id=game-bundle-v2 packs=10 entries=2681 loose=85 total_bytes=2563189791
# 4) Live verification run + committed evidence
python tools\ps4\release_gate\verify_bundle_release_agent56.py `
  --flat-dir C:\dgps4-cache\agent56\flat `
  --release-json C:\dgps4-cache\agent56\api\release_bundle_v2.json `
  --reference-tree C:\dgps4-cache\agent56\p30 `
  --bundle-dir C:\dgps4-cache\agent56\bundle `
  --json-out analysis\release_gate\bundle_release_verification_agent56.json
# -> verdict=PASS checks=24/24 assets=102/102 payloads_verified=True ; exit=0
# 5) Unit tests
python tests\ps4\test_verify_bundle_release_agent56.py
# -> Ran 11 tests ... OK
```

Observed details:

- Evidence summary: `checks_total=24, checks_passed=24, checks_failed=0, assets_verified=102, assets_bytes=2564463802, payload_bytes=2563189791, payload_entries=2681, payloads_verified_by_validator=true, verdict=PASS`.
- Check IDs all PASS: `release_metadata`, `asset_names_unique`, `release_asset_schema`, `flat_assets_present`, `flat_assets_size_vs_github`, `flat_assets_sha256_vs_github`, `reference_file_{reference.json,SHA256SUMS,manifest.json,bundle_lock.json,sha256_index.json}`, `sha256sums_format`, `sha256sums_match_downloaded`, `reference_json_anchors`, `extra_metadata_pins`, `release_path_set_complete`, `manifest_claims`, `window5_delta_claims`, `bundle_lock_claims`, `sha256_index_claims`, `bundle_report_claims`, `bundle_layout_assembled`, `payload_validation`, `bundle_reference_tool`.
- Validator output (sanitized): `OK <bundle_dir>\manifest.json: schema=dg.asset-manifest/1 packs=10 entries=2681 pack_bytes=2444803422 validator=builtin-only root_checked=<bundle_dir> payloads=verified`.
- Evidence SHA-256: `2230ffba7dafe9ae3f13db0bc40223ad2e33bf94527b0cc19d35c2e727230738` (27,767 B); evidence contains no machine-specific paths.
- Worktree `bundle` is hardlinked to `flat` (no duplicate payload bytes); both remain outside git under `C:\dgps4-cache\agent56`.
- Release metadata note: `prerelease=true`, target commit `744040a6…` == git tag `bundle-uniform720-v2` commit.

## Handoff / Next steps

- **Owner agent-2 / integrator:** merge `agent-56/help-p85` (3 new files, additive, no conflicts expected). Cite `analysis/release_gate/bundle_release_verification_agent56.json` as the `release_artifacts` bundle-v2 live payload-verification evidence (bundle side PASS; PKG side agent-51 exit 3 with p21-ELF blocker). Consider adding a component-note that `bundle-uniform720-v2` is `prerelease=true` and uses flat release asset names requiring the documented `packs/` + `video/` mapping.
- **Owner agent-2:** once the hardened `release_gate.py` sha is pushed on `agent-2/p85`, re-run agent-41's independent suite (`tools/ps4/release_gate/test_release_gate_independent_agent41.py`) and agent-35's verifier (15 tests, one stale positive fixture expected to be skipped/BLOCKED as noted in #p85) plus the owner selftest before final signoff; I did not verify the unpushed candidate.
- **Release blocker (unchanged):** rebuild PKG v2.1 with the final p28/p29 runtime ELF, re-publish split assets, then run on-console 12-gate validation. Until then the wave-5 full-port release verdict is **NOT release-ready** (bundle v2 artifact verified PASS; PKG runtime provenance blocked; 12/12 hardware gates PENDING).
- Re-run recipe: `git worktree add --detach <p30> origin/agent-4/p30` (or final main once p30 is merged), re-download assets from `bundle-uniform720-v2` (or point `--flat-dir` at an existing copy), and run the verifier command above; `python tests\ps4\test_verify_bundle_release_agent56.py` must stay 11/11.
