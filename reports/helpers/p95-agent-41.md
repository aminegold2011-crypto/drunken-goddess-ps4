# p95 helper agent-41 — release-coherent rebuild fail-closed proof + original shipping-pak chain of custody

## Summary

Assignment: **HELPER on p95** (agent-41). My earlier P93-25 row (independent embedded ELF/shader/label/delivery audit of canonical v2.1 PKG `c1d9a22a`) is already delivered on `agent-41/help-p93` @ `f78116fd`. For p95 I took the non-overlapping slice **"release-coherent tree + fail-closed rebuild proof on the clean merged candidate, with original-game comparison"**.

**Truthful verdict: BLOCKED / NOT RELEASE_READY.** The host-level rebuild defects below are diagnosed and fixed on this helper branch; the release still cannot be signed off because PS4 console evidence is 0/12 PENDING (host checks only), the published canonical PKG `c1d9a22a` embeds ELF `a1b86d9f` built with `OpenH264=OFF`, the p16 delta is absent from `5ad3c14a`, the `ps4-fake-pkg-v2.1` tag (`35e15dee`) is not a descendant of its declared source, and the in-tree `analysis/video/prepared_movies_manifest.json` on this branch is still the stale `1df0c144` (165,744 B) while the release payload pins `370f53cf` (292,017 B).

Branch `agent-41/help-p95` merges the current tips `origin/agent-51/p93` (`d8d0a25f`) and `origin/agent-2/p95` (`2c594d42`) — `.gitattributes` conflict resolved as union — and then adds three fixes/evidence commits (`7851af79`, `9cbe01ee`, `454b8cdd`) plus this report/evidence commit.

### F1 — P0 packaging fail-open in the merged candidate rebuild (diagnosed, reproduced with real builds)

On the merged candidate (owner `4bf6eace`+`2c594d42` and p93 final `d8d0a25f`):

- `scripts/ps4/package_full.py` blob `fb33f1ba` is missing the staging hunks that p93's build script relies on: it has **no `--extra-file-list` option** and `ALLOWED_EXTRA_STAGE_PREFIXES = ("assets/", "movies/")` rejects `analysis/` and `data/`. Yet `scripts/ps4/ci/build-ps4-full-package.sh` (blob `f59d6afb`) passes `--extra-file-list` whenever `PS4_EXTRA_FILE_LIST` is set.
- **Probe 1 (canonical inputs, unfixed tree):** `package_full.py` exits **rc=2** with `package_full.py: error: unrecognized arguments: --extra-file-list C:/dgps4-a41/work/a41_p95/extras_313_local.tsv` (`logs/direct_probe1.log`). A canonical rebuild from the merged tree is therefore impossible.
- **Probe 2 (repo-default full build, unfixed tree):** the build script **succeeds rc=0**, `pkg_validate` reports **28 OK / 0 FAIL**, `reference_verified=true`, and emits `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` `sha256 84891400baed237c55b4368e1abc3a1beb1bf480e0c5c6a17fdb308f5e344c81` (2,578,055,168 B) — but staging has **102 files, extras=0, 0/3 boot pins, no prepared-movies manifest, 0 shaders**. The extracted payload is 101 files / 2,571,434,287 B vs the canonical 422 files / 2,762,823,233 B: **321 canonical files missing** (47 font atlases, 10 packs, 85 `assets/video`, 86 `movies`, 7 shaders, 137 other analysis, 43 data, eboot, 2 sce_module, 2 sce_sys, 2 assets). This is the same crash-class shape as the gofile interim TEST package `6c411665` (missing `/app0` boot files → `AssetMissing Boot.umap`). A green `pkg_validate` is **not** release evidence.
- **Probe 3 (only the missing `package_full.py` hunks + canonical inputs):** build exits 0 and the extracted payload is **422/422 files byte-identical to canonical `c1d9a22a`** (`2,762,823,233 B`); PKG `sha256 5a053a1f2489afb645623826118efb4385975a5a45a3efaab30579e8d3251ce1` (2,784,952,320 B) differs from canonical only in **21,028 bytes across 589 ranges** (eboot/create-fself path metadata + release metadata), payload identical.
- Tracked-tree vs canonical payload: 180 tracked payload paths, 154 byte-identical, 26 differ (25 `data/gameplay` pins + stale `analysis/video/prepared_movies_manifest.json` `1df0c144`), 242 canonical payload files exist only in the PKG (font atlas 47, packs 10, assets/video 85, movies 86, shaders 7, eboot 1, sce_module 2, sce_sys 2, assets other 2).

### F2 — Fix on this helper branch (fail-closed release payload guard)

- `7851af79`: `scripts/ps4/package_full.py` gains `--extra-file-list` TSV support and `analysis/`/`data/` extra staging prefixes; blob **`ecc0ec54d468e9efb32a1283e812dc52c1cfc011`** is byte-identical to agent-30's committed fix `327885d2` (`git show 327885d2:scripts/ps4/package_full.py | git hash-object --stdin`).
- `9cbe01ee`: new fail-closed guard `scripts/ps4/ci/verify_release_payload.py` (9,399 B, sha256 `5d088c9c…`), hooked into `scripts/ps4/ci/build-ps4-full-package.sh` (new blob `a7da7eec`) for every real full-mode build, plus `tests/ps4/test_release_payload_guard.py` (12 tests). The guard reads `package-report.json` and requires: 3 boot pins with exact SHA-256 (`f65d1295…`, `f393fbe3…`, `a706f8b9…`), all 3 copies of manifest `370f53cf…` (`assets/`, `analysis/video/`, `movies/`), all 7 canonical GNM shaders with exact SHA-256, and `extra_asset_file_count >= 321`. On failure the script sets `packaging_status=failed(release-payload-shape)` and exits non-zero. `PS4_ALLOW_INCOMPLETE_PAYLOAD=1` is the explicit escape hatch for non-release development builds only.
- **Probe 4 (guard + canonical env):** rc=0, guard **PASS** `extras=321 boot_pins=3/3 manifest_copies=3 shaders=7 checks=19`; PKG `sha256 ba33da5ebc60bf26dd50a1fe6ee89b0c4eee6fdf32489cc3629be4cba51a69c1` (2,784,952,320 B); build-info records `extra_file_count=321`, `extra_file_list_count=313`, manifest sha `370f53cf…`.
- **Probe 5 (guard + repo-default env):** **rc=1**, `failed(release-payload-shape)`, guard **FAIL: 14 failed check(s); extras=0**. The incomplete PKG (`2fe0cc93…`, 2,578,055,168 B) is still written as an artifact/log but the build exits non-zero and cannot be mistaken for a release build.

### F3 — Original-game comparison (fresh execution this session)

`python bin\ps4-fetch.py ensure` restored `C:\dgps4-cache\original` (108 files, 1,195,382,739 B), including the shipping `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B, `.ucas` 390,163,568 B and `.utoc` 849,459 B.

`python repo\tools\ps4\p95\agent41\audit_original_compare.py --original-cache C:\dgps4-cache\original --canonical-uroot work\p93_agent41\extract\uroot --out repo\reports\evidence\p95\agent41\audit_original_compare.json` → **ok=true, 16 checks, 0 failed, rc=0**:

- original pak sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`; UE pak footer at 592,471,187 has magic `0x5a6f12e1`, version 12, index offset 592,148,378, size 76,402, index sha1 `09ba62b5289b7ac4907090467b4700026bd48fb8` — matching the pinned `analysis/video/video_inventory.json` (one of the 3 boot pins).
- all **85/85** movie byte ranges read **directly from the original shipping pak** at the inventory's `data_offset`/`data_size` re-hash to the inventory movie SHA-256 and to the prepared-movies manifest `input.sha256`/`bytes` (484,012,981 original bytes).
- all **85/85** staged canonical `movies/movie_NN.mp4` match the manifest `output.sha256`/`bytes` (118,386,369 B, 1280x720 transcode outputs) and the 3 canonical manifest copies are identical `370f53cf…` (292,017 B).
- The 3 canonical boot-pin files hash exactly to `f65d1295f700…` (119,926 B), `f393fbe3eca5…` (8,457 B), `a706f8b9012a…` (491,557 B).

This is a direct original-artifact → boot-pinned inventory → staged payload chain of custody, with no reliance on other agents' summaries. The compare was also run before the RDP replacement and reproduced **byte-identical** JSON (`sha256 b0dcf85e692a79f24e734f5ac40dd2dc567def8c4ae06eb84f985ab6c7442343`, 6,011 B).

### F4 — Peer/owner state reviewed (as of 2027-01-01 ~02:20Z)

- Owner tip on `origin/agent-2/p95` is `2c594d42` (evidence refresh on top of `4bf6eace`); p93 final is `d8d0a25f`. Both are merged here (merge commits `85151f7a`, `4ad5c512`).
- Remaining release blockers/gaps verified or cross-checked from peer evidence: **0/12 PS4 console gates** (no hardware run; crash closure is host-only), canonical PKG `c1d9a22a` ELF `a1b86d9f` is `OpenH264=OFF` (no `WelsCreateDecoder`; movies cannot decode on PS4), p16 post-closure delta absent from `5ad3c14a`, tag `ps4-fake-pkg-v2.1` `35e15dee` not descendant of declared source `5ad3c14a`, stale tracked `1df0c144` manifest in all trees, and owner report/signoff inconsistencies reported by a12/a54/a25 (stale `final_verdict.json`, missing closure table). Agent-30's successor `284a21a2` (OpenH264-ON ELF `881542f9`, 2,785,411,072 B) is an unpublished, non-console-tested artifact; this guard branch is complementary (ensures a clean rebuild cannot silently emit a crash-class package).
- **Handoff to owner a2 / a30 / a51:** cherry-pick `7851af79` (package_full.py staging support) + `9cbe01ee` (fail-closed guard + tests) or merge this branch; additionally land agent-30's in-tree `370f53cf` manifest (`4b760064`) or pass canonical `PS4_EXTRA_FILE_LIST`/manifest/shaders, then rerun the final gate. Do not treat a green `pkg_validate` without the guard output as release evidence.

**Checkpoint-restore note (honesty):** this session resumed on a fresh RDP after the provider free limit; the previous local branch commits were lost in the restore, so the fixes were restored from the checkpoint snapshot object (`c5094c37`) and re-committed on current tips. Some large work artifacts were pruned by restore: canonical extracted uroot now has 418/422 files (521,060,325 B; missing the 4 large `assets/packs/*.dgpack`: audio_bgm, audio_voice, misc, textures) and the probe PKG files are absent. `audit_rebuild_failclosed.json` (18,269 B, sha256 `66ad8ed8…`) and the probe/guard logs are the archived outputs generated **before** the restore from the complete 422-file uroot; they are committed unchanged. The guard was re-executed fresh on the archived `package-report.json` files and the original compare was re-executed fresh against the re-fetched original cache.

## Changes

- `scripts/ps4/package_full.py` — `--extra-file-list` TSV input; `analysis/`/`data/` extra stage prefixes; aligned help text. Blob `ecc0ec54d468e9efb32a1283e812dc52c1cfc011` (same as agent-30 `327885d2`).
- `scripts/ps4/ci/verify_release_payload.py` — new fail-closed release payload-shape guard (9,399 B; sha256 `5d088c9c7ef03329…`).
- `scripts/ps4/ci/build-ps4-full-package.sh` — invoke the guard on real full-mode builds; fail `packaging_status=failed(release-payload-shape)` on guard rc≠0; explicit `PS4_ALLOW_INCOMPLETE_PAYLOAD=1` dev escape hatch (blob `a7da7eec`).
- `tests/ps4/test_release_payload_guard.py` — 12 unit tests (pass/fail/escape-hatch/missing-pin/wrong-hash/extra-count cases).
- `tools/ps4/p95/agent41/audit_rebuild_failclosed.py` (25,704 B) and `tools/ps4/p95/agent41/audit_original_compare.py` (13,627 B) — reproducible evidence generators.
- `reports/evidence/p95/agent41/` — 15 evidence files + `HASHES.sha256` (104,579 B total): `audit_rebuild_failclosed.json`, `audit_original_compare.json`, probe/guard/build-info logs, guard recheck outputs.
- `reports/helpers/p95-agent-41.md` — this report.

## Verification

| Command | Result |
|---|---|
| `git rev-parse 4ad5c512:scripts/ps4/package_full.py` / `git hash-object scripts/ps4/package_full.py` | base `fb33f1ba` → HEAD `ecc0ec54`; base contains 0 occurrences of `extra-file-list`, HEAD 3; equals `327885d2:scripts/ps4/package_full.py` blob `ecc0ec54` |
| `python tests\ps4\test_release_payload_guard.py` | **12 tests OK**, rc=0 (log `logs/guard_tests.txt`) |
| `python tests\ps4\test_bundle_reference.py` | **15 tests OK**, rc=0 (log `logs/bundle_reference_tests.txt`) |
| `bash -n scripts/ps4/ci/build-ps4-full-package.sh` | syntax OK |
| Probe 1 (`package_full.py` canonical inputs, unfixed tree) | rc=2, `unrecognized arguments: --extra-file-list …` |
| Probe 2 (default full build, unfixed tree) | rc=0 green `pkg_validate 28/0`; PKG `84891400…` 2,578,055,168 B; extras 0; boot pins 0/3; 321/422 canonical files missing → **FAIL_OPEN_CRASH_CLASS** |
| Probe 3 (`package_full.py` hunks only + canonical inputs) | rc=0; PKG `5a053a1f…`; extracted 422/422 identical to canonical; byte diff 21,028 B / 589 ranges |
| Probe 4 (guard + canonical env) | rc=0; guard `PASS: extras=321 boot_pins=3/3 manifest_copies=3 shaders=7 checks=19`; PKG `ba33da5e…` 2,784,952,320 B |
| Probe 5 (guard + repo-default env) | rc=1; `failed(release-payload-shape)`; guard `FAIL: 14 failed check(s); extras=0`; PKG `2fe0cc93…` |
| `python scripts\ps4\ci\verify_release_payload.py --report …out_script_canonical\package-report.json` (fresh recheck) | rc=0 PASS (output byte-identical to archived guard log, sha256 `237eaea7…`) |
| `python scripts\ps4\ci\verify_release_payload.py --report …out_script_default\package-report.json` (fresh recheck) | rc=1 FAIL 14 checks, `extras=0` (same as archived guard log) |
| `python scripts\ps4\ci\verify_release_payload.py --report …out_patched_full\package-report.json` | rc=0 PASS |
| `python bin\ps4-fetch.py ensure` | original cache restored: 108 files, 1,195,382,739 B; pak 592,471,391 B |
| `python tools\ps4\p95\agent41\audit_original_compare.py --original-cache C:\dgps4-cache\original --canonical-uroot work\p93_agent41\extract\uroot --out reports\evidence\p95\agent41\audit_original_compare.json` | **ok=true, 16 checks, 0 failed**, rc=0; 85/85 direct pak sha256 matches, 85/85 manifest inputs, 85/85 staged outputs; original pak `5ce71aed…` |
| Archived `audit_rebuild_failclosed.json` | 18,269 B, sha256 `66ad8ed8…`; verdict `BLOCKED` (console 0/12 PENDING, release_ready=false); generated pre-restore on HEAD `76cd65e1` from complete artifacts |

Evidence hashes are listed in `reports/evidence/p95/agent41/HASHES.sha256`. PS4 console/hardware boot of any package remains **PENDING (0/12)** — no console PASS is claimed.
