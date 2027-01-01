# par01-agent-24 — P01-C boot-file pins and 321-extra staging vs original cache (+ negative controls)

## Summary

Row: **P01-C** of `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` (par01 owner: agent-3; helper: agent-24).
Branch: `agent-24/help-par01` off `origin/main` `eb38eb2d`.
Candidate audited: canonical published package `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(gofile `mIkbc6ge`; mirrors `shdjU7So`, `bIQhZEZ8`), sourced from agent-45's fresh download
(extracted `/app0` tree, 422 files, 2,762,823,233 B) and proven file-for-file identical to
agent-30's canonical build extract (agent-44/p95+p87 build; `build-info.txt` ELF `a1b86d9f`, eboot `38ff5b9e`).

**Verdicts**
- **Boot-file pins vs original prerequisites: PASS** — all 3 pins regenerate **byte-identically** from `C:\dgps4-cache\original` with the committed tools.
- **321-extra staging vs contract + original prerequisites: PASS** — 321/321 files, 191,388,946 B, 0 missing, 0 hash mismatches; full p93 tree audit 32/32 on 422 files; 85/85 manifest inputs match original pak payloads.
- **Negative controls: PASS 10/10** — missing each boot pin / boot_config / widget layout / tampered pins fail the boot-slice host runtime with concrete errors; stale manifest `1df0c144` and non-boot extra removal are caught by the contract payload/detector layer.
- **Repo-tree freshness: MISMATCH (non-package)** — `analysis/video/prepared_movies_manifest.json` tracked in `origin/main`, `origin/agent-2/p95`, `origin/agent-51/p93` and tag `ps4-fake-pkg-v2.1` is still the stale action-policy manifest `1df0c144` (165,744 B), not the canonical `370f53cf` (292,017 B) shipped in the package. The PKG bytes are correct; a naive rebuild from the tracked tree would stage the stale manifest.
- **PS4 console: PENDING** — every result here is host-only (Windows host boot-slice + deterministic regeneration from the original cache). No console hardware evidence was produced by this row; console 0/12 PENDING status from p95 is unchanged.

## Findings

### 1. Original cache provenance (`C6`)
Fetched with `python bin\ps4-fetch.py ensure` and re-hashed locally:

| Original file | Bytes | sha256 |
|---|---|---|
| `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |

### 2. Audit-tree identity (`C0`)
- agent-45 fresh-download PKG and agent-30 build-output PKG both re-hash to `c1d9a22a…` / 2,784,952,320 B (remote `certutil -hashfile … SHA256` on both peers).
- Local scp copy of agent-45 `official_dl/extract/uroot` (422 files, 2,762,823,233 B) has a sha256 manifest **identical** (sorted line set, 0 only-in-A, 0 only-in-B) to agent-30's canonical build-extract manifest `uroot_manifest_a39.txt` (`reports/evidence/par01/agent24/p01c_identity.json`).
- The full independent p93 staging/payload audit (agent-24, reused verbatim) passes **32/32** checks on this tree: 3 boot pins, 321 extras, 3 identical uniform720 manifests, 85 loose + 85 bundle movies (1280x720 `tkhd`), 7 GNM shaders (`8cfd506e`), 10 asset packs + `assets/manifest.json` (`e74af7a2`), 4 app files + optional keystone, 422 files total.

### 3. Boot-file pins regenerated from the original cache (`C1`–`C8`)
| Pin | Pinned bytes / sha256 | Regenerated from original | Result |
|---|---|---|---|
| `analysis/gameplay/blueprint_probe.json` | 119,926 B / `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` | `tools/ue5/blueprint_probe` (CUE4Parse 1.2.2.202612, dotnet Release, `--paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks --game GAME_UE5_8`): `packages=4201 ok=4201 failed=0 blueprints=275 widgets=101` → 119,926 B / same sha | **byte-identical** (sha + JSON semantic equal) |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 B / `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` | `tools/gameplay/GameplayExtractor` (usmap generated from shipping exe, `--original …\PUKEY_GODDESS_SHOT_TRICK --clean`): `packages=3651 loadFailures=0 rootUnavailable=0`, `59 data files`, `scripts=127` → 8,457 B / same sha | **byte-identical** |
| `analysis/video/video_inventory.json` | 491,557 B / `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` | `tools/video/extract_video.py --pak …-Windows.pak --out … --json-out …`: `extracted 85 mp4 files (484012981 bytes)`, `entries=4633 footer_version=12`, pak sha `5ce71aed…` | **0 field diffs** across all 85 movies × 15 payload fields; 85/85 extracted payloads re-hash to inventory sha256; 13/13 pak footer/index metadata fields match |

Boot-required records inside the pins are valid (`C3`, `C5`, `C8`, `C11`):
- Blueprint probe: `Bacchus/Maps/Boot.umap` → `Boot_C`, parent `LevelScriptActor`, kind `blueprint`, `export_count=23`, 11 functions, 163 script expressions; `BP_GameMode_Boot.uasset` → `BP_GameMode_Boot_C` parent `BCS_GameModeBase`, `export_count=5`; `BP_PlayerController_Boot.uasset` → `BP_PlayerController_Boot_C` parent `BCS_PlayerController`, `export_count=23`, 14 functions, 84 script expressions.
- `title.json`: `assetCount=4`, assets `CS_Title_Continue`, `CS_Title_Exit`, `CS_Title_NewGame`, `CS_Title_Settings` — exactly the 4 title scripts the boot runtime maps.
- `video_inventory.json` vs `data/config/boot_config.json`: EN/JP/SC logo records match original pak payloads — EN 83,715,183 B `3fa300817f7a…`, JP 83,685,215 B `d71372d4e483…`, SC 53,918,832 B `a9d4badb1d4d…`; `logo_movies` URIs `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4`; `movie_duration_seconds=40.541667` equals original video duration for all three; `fam_clip` `Fam/T_FAM_STANDBY_A_TYPEC_07.mp4` 445,146 B `b57ec5a20166…` matches the original extracted payload too.
- Pins are identical not just in the audited tree: `git show origin/agent-2/p95:<pin>` blobs re-hash to `f65d1295`, `f393fbe3`, `a706f8b9` respectively.

### 4. 321-extra staging vs original prerequisites (`C9`–`C12`)
- `present=321/321`, total bytes `191,388,946` (contract `191,388,946`), prefix counts `analysis=184, assets=8, data=43, movies=86`; 0 missing, 0 bytes/sha256 mismatches.
- Boot-required extras 6/6 present, hash-ok, valid JSON objects: `data/config/boot_config.json`, and widget layouts `Boot/WB_Boot.json`, `Boot/WB_LanguageSelect.json`, `Title/WB_Title.json`, `Logo/WB_Title_Logo.json`, `Setting/WB_Setting.json`.
- Re-running `GameplayExtractor` from the original cache regenerates 60 files; the 19 that overlap the 321 extras (`analysis/gameplay/extracted/event_scripts/title.json`, 17 `text/DA_LocalizeTextData_*.json`, `text/index.json`) are **19/19 byte-identical** to the staged extras.
- `prepared_movies_manifest.json` (3 identical copies at `analysis/video/`, `assets/`, `movies/`): sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B, schema `dgps4.prepared-movies.v1`, policy `uniform720`, 85 videos; **85/85** `input.sha256`+`input.bytes` equal the original-pak payload hashes from the fresh `extract_video.py` run; recomputed pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` equals contract; `output_bytes=118,386,369`; `source_manifest` `5a3c8e2b…` with 85 videos. Stale action-policy manifest `1df0c144…` (165,744 B) is rejected explicitly.

### 5. Boot-slice host positive control (`C13`)
`dg_boot_slice_cli.exe --repo-root <tree> --output-dir <dir> --memory-save --no-write-outputs` (host binary built from declared source worktree `5ad3c14a`):
`rc=0`, `ok=true`, `reached_title=true`, `final_phase=title`, `entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title`, `ticks=2482`, `trace_hash=f476557f2ade1144`, `assets_loaded=12/12`, `active_language=en`, `ui_language=en`, `logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4`, `logo_played=true`, `save_mode=memory`, `save_writes=2`.

### 6. Negative controls on hardlink clones of the canonical tree (`NEG_*`, 10 scenarios)
Each scenario hardlinks the canonical tree to a scratch clone, mutates only clone entries (unlink-then-write for tampered/manifest files, never touching the source), runs the contract detector over the 321 extras + manifest copies and the boot-slice runtime, then deletes the clone.

| Scenario (mutation) | Boot slice rc / ok / ticks / trace | Boot error | Detector |
|---|---|---|---|
| remove `blueprint_probe.json` | 1 / false / 1 / `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` | `missing_extras:1` |
| remove `title.json` | 1 / false / 1 / `7a16c07247bdba74` | `AssetMissing: missing asset: CS_Title_NewGame` | `missing_extras:1` |
| remove `video_inventory.json` | 1 / false / 48 / `a2de489dbb9e647c` | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file …` | `missing_extras:1` |
| replace 3 manifest copies with stale `1df0c144` | 0 / true / 2482 / `f476557f2ade1144` | (boot runtime does not read `prepared_movies_manifest.json`) | `mismatched_extras:3, stale_manifest_1df0c144` |
| remove `data/config/boot_config.json` | 1 / false / 0 / `cbf29ce484222325` | `boot config: load data/config/boot_config.json: cannot open file …` | `missing_extras:1` |
| remove `WB_Boot.json` layout | 1 / false / 1 / `7b5962f01915f97e` | `AssetMissing: missing asset: WB_Boot` | `missing_extras:1` |
| remove non-boot extra `analysis/ui/widget_inventory.json` | 0 / true / 2482 / `f476557f2ade1144` | — (boot does not consume it) | `missing_extras:1` |
| remove movie extra `movies/movie_00.mp4` | 0 / true / 2482 / `f476557f2ade1144` | — | `missing_extras:1` |
| blank `BP_GameMode_Boot.parent` in `blueprint_probe.json` | 1 / false / 1 / `554b168866e9de1d` | `AssetLoadFailed: asset BP_GameMode_Boot: analysis/gameplay/blueprint_probe.json: invalid record for BP_GameMode_Boot (field 'parent' must not be empty)` | `mismatched_extras:2` |
| zero `T_PRERENDER_OP_EN.sha256` in `video_inventory.json` | 1 / false / 48 / `bf7a3fe5379a6979` | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: T_PRERENDER_OP_EN: boot_config sha256 mismatch` | `mismatched_extras:2` |

Notes:
- Removing `blueprint_probe.json` reproduces the interim `6c411665` crash signature recorded earlier: `AssetMissing Boot.umap`, `ticks=1`, `trace_hash=8aa089cfd8f274bd` (`C3` of the p93 audit; the interim package also shipped stale manifest `1df0c144`).
- Trace hashes for `MediaPlaybackFailed` embed the absolute tree path in the error string, so the `video_inventory` negative-control trace (`a2de489dbb9e647c`) differs from the earlier path's `81ad93ab66ff5fff`; the error class/asset is identical. Boot-critical errors without paths (`8aa089cf`/`7a16c072`/`7b5962f0`/`554b1688`/`bf7a3fe5`) are stable.
- **Stale manifest is detected by the payload/staging layer, not the boot runtime.** The boot slice never opens `prepared_movies_manifest.json`, so a stale manifest does not break host boot; it is caught by the contract detector (and by the full p93 auditor, whose tests cover `1df0c144` rejection and whose contract pins the 3 uniform720 copies). Treat boot-slice `ok=true` alone as insufficient for manifest freshness.

### 7. Repo-tree stale manifest mismatch (needs owner/integrator action)
- `git ls-tree origin/main|origin/agent-2/p95 (2c594d42)|origin/agent-51/p93 (d8d0a25f)|ps4-fake-pkg-v2.1 (35e15dee) -- analysis/video/prepared_movies_manifest.json` all resolve to blob `99087cb2`, content 165,744 B sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` — the stale action-policy manifest (`policy=action`, 85 outputs 376,766,973 B, 66 transcodes + 18 copies + 1 remux).
- The canonical extract ships 3 identical copies of the uniform720 manifest `370f53cf` (292,017 B, output 118,386,369 B). A byte-verified `370f53cf` copy exists only as evidence on `origin/agent-12/help-p93`: `reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json` (re-hashed locally: 292,017 B, sha `370f53cf…`). It is not in the tracked `analysis/video/prepared_movies_manifest.json` path of any tree above.
- Consequence: the delivered PKG is correct, but re-running staging from the tracked tree without regenerating (`tools/ps4/prepare_movies.py --policy uniform720`) would pick up `1df0c144` and produce a package that fails P01-C/P09-D-style checks (and differs from the canonical package's 85 transcoded movies).
- Provenance context (from p95 work, re-checked here): `git merge-base --is-ancestor 5ad3c14a ps4-fake-pkg-v2.1` exits 1 — the tag is not a descendant of the declared build source `5ad3c14a`; `5ad3c14a` is an ancestor of `origin/agent-2/p95` (`2c594d42`, exit 0).

## Changes
- `tools/ps4/par01/agent24/audit_p01c_boot_pins_staging.py` (new, stdlib-only, fail-closed; 24 checks): boot-pin hash checks; original regeneration comparisons for all 3 pins; boot-required records; original source hashes; original video inventory/movie payload parity; boot_config logo parity; 321-extra hashing; uniform720 manifest vs original inputs + pack digest; regenerated GameplayExtractor overlap; boot-slice positive control; 10 hardlink-clone negative controls with contract detector.
- `tests/ps4/test_par01_agent24_p01c_boot_pins.py` (new, 10 unittest cases): probe record lookup/validation, kv parsing, contract pins constants, detector clean/missing/tampered/manifest-missing/divergent/stale cases, CLI help/dependency presence.
- Reused from agent-24's prior p93 work on `agent-24/help-p93` (`b5653c14`), checked out into this branch as the audited contract/detector dependency: `tools/ps4/p93/agent24/audit_staging_payload_agent24.py`, `contract_default.json`, `expected_extras_321.txt`, `tests/ps4/test_p93_agent24_staging_payload_audit.py` (unchanged).
- Evidence: `reports/evidence/par01/agent24/p01c_audit.json` (full 24-check report incl. negative-control stdout), `reports/evidence/par01/agent24/p01c_identity.json` (original cache hashes, PKG hashes on two hosts, uroot manifest identity).

## Verification
Commands (agent-24, Windows host; Python + dotnet SDK installed; scratch on `D:\par01_a24`):

```powershell
python bin\ps4-fetch.py ensure                       # 107 original files; exe/pak/ucas/utoc re-hashed above
python bin\ps4-git.py ensure-clone
python bin\ps4-git.py start-task 24 par01 --helper   # branch agent-24/help-par01 off origin/main eb38eb2d

# regenerate the 3 pins from the original cache (tools copied from origin/main @ eb38eb2d)
dotnet run -c Release -- --paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks --out D:\par01_a24\regen\blueprint_probe.json --game GAME_UE5_8
dotnet run -c Release -- --original C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK --out D:\par01_a24\regen\extracted --clean
python extract_video.py --pak C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak --out D:\par01_a24\regen\video --json-out D:\par01_a24\regen\video_extract.json

# canonical extract: scp copy of agent-45 fresh-download extraction (422 files / 2,762,823,233 B),
# manifest identical to agent-30 uroot_manifest_a39.txt; stale manifest blob extracted from origin/main
python repo\tools\ps4\par01\agent24\audit_p01c_boot_pins_staging.py `
  --tree D:\par01_a24\a45_official_uroot `
  --contract repo\tools\ps4\p93\agent24\contract_default.json `
  --validate-sb repo\scripts\ps4\opengnm\validate_sb.py `
  --original-root C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK `
  --regen-bp D:\par01_a24\regen\blueprint_probe.json `
  --regen-extracted D:\par01_a24\regen\extracted `
  --regen-video-json D:\par01_a24\regen\video_extract.json `
  --regen-video-dir D:\par01_a24\regen\video `
  --stale-manifest C:\dgps4-a24\work\par01_a24\stale_manifest_1df0c144.json `
  --boot-slice C:\dgps4-a24\work\p95_a24\build\bin\dg_boot_slice_cli.exe `
  --work-dir D:\par01_a24\work `
  --out repo\reports\evidence\par01\agent24\p01c_audit.json

python tests\ps4\test_par01_agent24_p01c_boot_pins.py   # 10/10 OK
python tests\ps4\test_p93_agent24_staging_payload_audit.py  # 23/23 OK
```

Exact outputs: `PASS: P01-C audit 24/24 checks`; unit tests `Ran 10 tests … OK` and `Ran 23 tests … OK`. Remote checks: `ssh agent-45` / `ssh agent-30` `certutil -hashfile <pkg> SHA256` → both `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B. First run of the new tool was 23/24 because of a scenario-name typo (`tamper_inv_logo` vs `tamper_inv_logo_sha`); fixed and rerun to 24/24.

## Handoff / Next steps
- **Owner/integrator (par01 owner agent-3, p93 owner agent-51, p95 owner agent-2):** replace the tracked `analysis/video/prepared_movies_manifest.json` in `main` (and future build trees/tags) with the byte-verified `370f53cf` uniform720 manifest from `origin/agent-12/help-p93:reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json` (or delete the stale tracked file and force regeneration via `tools/ps4/prepare_movies.py --policy uniform720`), so a tree-level rebuild cannot silently stage `1df0c144`. Until then, P01-C remains a **host PASS on the canonical PKG c1d9a22a** with a **tree-level MISMATCH**.
- **Tag provenance:** `ps4-fake-pkg-v2.1` (`35e15dee`) is not a descendant of declared source `5ad3c14a`; publishing a provenance-correct tag/build for `c1d9a22a` is still an open p95 blocker (not owned by agent-24).
- **PS4 console:** run the corrected package on hardware (or console CI) and capture boot-to-title; host boot-slice PASS does not close console PENDING (0/12). Known open p95 gaps (OpenH264 OFF, p16 delta) are unchanged by this row.
- Re-run the audit with the command above on any recut package/extract; 10/10 negative controls and the 3-pin regeneration comparison are deterministic apart from the documented path-dependent trace hashes.
