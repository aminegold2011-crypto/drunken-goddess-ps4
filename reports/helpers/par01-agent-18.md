# par01-agent-18 — P01-C: Boot-file pins, 321-extra staging, and negative controls

## Summary

Scope: audit row **P01-C** — verify the 3 boot-file pins (`blueprint_probe.json`
`f65d1295`, `title.json` `f393fbe3`, `video_inventory.json` `a706f8b9`), the
321-extra staging and original prerequisites against real hashes, and run
negative controls (remove each boot file / stale manifest) confirming failures
are detected.

**Verdict: host-side PASS_WITH_CAVEATS** — 22 PASS, **2 documented MISMATCH**
(repo-tracked stale manifest drift), 1 INFO (boot slice does not read the
prepared manifest). **PS4 console verification remains PENDING** (no console
attached; all evidence is host-side plus final/interim PKG payload bytes).

| Area | Result |
|---|---|
| 3 boot pins + `boot_config.json` in repo and final payload | PASS (exact sha256/bytes) |
| 3 boot pins absent from interim crash payload | PASS (all 3 missing; reproduces crash trace) |
| 321 extras vs `package-report.json` / `reproduce.sh` / final payload | PASS 321/321, 191,388,946 B |
| 423 staged files vs extracted payload | PASS 421 present + hash-clean; 2 FPKG header-only files absent |
| Per-pin + all-three negative controls (clean `5ad3c14a` boot slice) | PASS (each failure detected) |
| Stale manifest negative control | PASS via manifest/payload verifier (19/85 mismatches); boot slice is blind to it (INFO) |
| Original cache + original pak/iostore prerequisites | PASS (85/85 movie payloads, 4201 pkgs, byte-identical reruns) |
| Repo stale prepared manifest (`1df0c144` vs final `370f53cf`) | **MISMATCH — still tracked on origin/main** |

## Findings

### 1. Boot-file pins (real hashes, not prefixes)

Verified in repo, extracted final PKG payload (`D:\work\a18_p93\final_uroot\uroot`,
422 files), and extracted interim PKG payload (`D:\work\a18_p93\interim_uroot\uroot`,
419 files):

| Pin | Path in payload | Bytes | sha256 | Repo | Final | Interim |
|---|---|---|---|---|---|---|
| blueprint_probe | `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` | match | match | **absent** |
| title | `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` | match | match | **absent** |
| video_inventory | `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` | match | match | **absent** |
| boot_config (bonus) | `data/config/boot_config.json` | 43,321 | `79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2` | match | match | match |

Final vs interim diff: final has exactly the 3 pins extra (`only_final` = the
3 pins, `only_interim` = none); 415 common files are byte-identical; 4 common
files changed = `eboot.bin` + the 3 prepared-manifest copies. Final
`eboot.bin` = 6,904,240 B `38ff5b9e…`, interim `eboot.bin` = 6,372,928 B
`7922a2a2…`.

### 2. 321-extra staging

Source of truth: `origin/agent-51/p93` commit `d8d0a25f`:
- `reports/evidence/p93/release_metadata/package-report.json` (sha256 `1f03071c31054e4cf3c2ea9739d679c62ef2a405cb20122cfdcd7f7ca3db71d3`)
- `reports/evidence/p93/release_metadata/reproduce.sh` (sha256 `039981ee4411f912691e560c9e4c15c480ddaec6b841808a679382afdf2b8fbc`)

Results:
- **321/321 extras verified** against package-report sha256/bytes and the
  extracted final payload: **0 mismatches**, total **191,388,946 B**
  (matches `extra_asset_file_count=321`, `extra_asset_total_bytes=191388946`).
  Kinds: 314 `extra` + 7 `shader`; by prefix: `assets` 8, `analysis` 184,
  `data` 43, `movies` 86.
- **423 staged files** (`file_count=423`): 421 present in extracted payload
  with matching size and sha256; absent only `sce_sys/icon0.png` and
  `sce_sys/param.sfo` (FPKG header metadata not emitted by extraction).
  Extracted tree has one file not in staging: `sce_sys/keystone`.
- **`reproduce.sh`**: 313 unique `# extra_file_at_build=` destinations, all in
  the extras set, none extra. The remaining **8** extras are build overrides:
  7 `assets/shaders/*.sb` from `PS4_SHADER_DIR` (line 381) and
  `assets/prepared_movies_manifest.json` from `PS4_PREPARED_MOVIES_MANIFEST`
  (line 382; uniform720 manifest `…agent12-370f53cf.json`, also line 18).
- **Repo consistency**: 176 extras exist as repo files — 175 byte-identical,
  **1 differs**: `analysis/video/prepared_movies_manifest.json` is stale
  `1df0c144…`/165,744 B in repo vs `370f53cf…`/292,017 B in final payload.
  145 derived extras are not tracked in repo (86 `movies/*`, 47
  `analysis/fonts/atlas/*.r8`, 7 shaders, 3 UI, 1 `data/config`, 1 `assets`
  manifest copy); their hashes are verified against package-report,
  reproduce.sh and the final PKG payload extraction.

### 3. Prepared manifest: final consistent, repo/interim stale (MISMATCH)

| Manifest | sha256 / bytes | Policy | Actions | Declared output bytes | Payload verification |
|---|---|---|---|---|---|
| Final payload (3 copies: `movies/`, `assets/`, `analysis/video/`) | `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` / 292,017 | `uniform720` | transcode 85 | 118,386,369 | **85/85 output files match** bytes+sha256; pack digest declared `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` = recomputed from packaged payloads |
| Interim payload + repo `analysis/video/prepared_movies_manifest.json` | `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` / 165,744 | `action` | copy 18, remux_faststart 1, transcode 66 | 376,766,973 | **19/85 output mismatches** (copy/remux indices 0,2–13,51,68–70,83,84); declared resolutions 1280x720×66, 1320x600×1, 1920x1080×18; declared digest `0ad3fad8…` ≠ recomputed `33e3454c…` |

All 85 final manifest inputs match `video_inventory.json` sha256/bytes; both
final and interim packaged `movies/*.mp4` are byte-identical (85 files,
118,386,369 B), so the interim package already carried uniform720 movies with
a stale action manifest, and **origin/main still tracks the stale 1df0c144
manifest** — this is the flagged MISMATCH. It is corrected only by the p93
staging override, not in `main`.

### 4. Negative controls (boot slice)

Tool: clean canonical `5ad3c14a` host CLI
`C:\dgps4-a18\work\build-a1\bin\dg_boot_slice_cli.exe`
(2,819,645 B, sha256 `847066a464722c59baec0e131717a3bd08cc39b8dcf05985822ab3d784189105`);
golden `tests/bootslice/golden/boot_slice_golden.txt` (11,761 B, sha256
`1f09f5741bde71fd57808d56f97a117dde9b5980a3602e9b94fb7f364c3467de`).
Each case used a hardlink clone of the final payload on `D:` with the named
file(s) removed; fresh output dir per case.

| Case | Exit | ok | Result | ticks | Trace | Assets |
|---|---|---|---|---|---|---|
| baseline final payload | 0 | true | `title`, golden **319 keys** verified | 2482 | 35 lines / hash `f476557f2ade1144` | 12/12, logo played=true, save_writes=2 |
| remove `blueprint_probe.json` | 1 | false | `AssetMissing: missing asset: Boot.umap` | 1 | 9 lines / `8aa089cfd8f274bd` | 0/12 |
| remove `title.json` | 1 | false | `AssetMissing: missing asset: CS_Title_NewGame` | 1 | 9 lines / `7a16c07247bdba74` | 0/12 |
| remove `video_inventory.json` | 1 | false | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file: …` | 48 | 26 lines / 17 entries / hash `7f2b9c82065f8870` (work-dir path dependent — error embeds absolute tree path) | 12/12, logo `played=true`, save_writes=0 |
| remove all 3 pins | 1 | false | `AssetMissing: missing asset: Boot.umap` (same fingerprint as interim crash) | 1 | 9 lines / `8aa089cfd8f274bd` | 0/12 |
| swap all 3 manifest copies to stale `1df0c144` | 0 | true | `title`, unchanged trace `f476557f2ade1144` | 2482 | 35 lines | 12/12 |

Interpretation: each of the 3 boot pins is load-bearing and its removal is
detected by the boot slice. The stale manifest swap is **not** detected by
the boot slice because the boot slice never reads
`prepared_movies_manifest.json` (recorded as INFO); the stale manifest is
instead detected by the manifest/payload verifier above (19/85 mismatches,
policy/summary/digest errors). Removing all 3 pins reproduces the interim
user-crash package's fingerprint (`AssetMissing Boot.umap`, trace
`8aa089cfd8f274bd`), confirming the missing-pin failure mechanism.

### 5. Original prerequisites (`C:\dgps4-cache\original`)

- **6 original cache files** match expected sha256/bytes and all repo
  metadata pins (`pak_manifest.json`, `iostore/summary.json`,
  `cooked_export_manifest.json`, `video_inventory.json`):
  - exe 151,393,064 B `9c657b7870bdf0cb…`
  - pak 592,471,391 B `5ce71aed856d5d41…`
  - ucas 390,163,568 B `03a5b87ed0fb7629…`
  - utoc 849,459 B `6a4290fe24af158d…`
  - global.ucas 3,485,872 B `40c9c3bb050cf4ea…`
  - global.utoc 842 B `df13f8e852adcf1d…`
- **Original pak movies**: 85 `.mp4` entries totaling 484,012,981 B; all 85
  payloads read at their recorded offsets and matched
  `video_inventory.json` sha256/size, with valid 53-byte `FPakEntry` local
  headers (compressed=uncompressed=size, method 0, flags 0, block_size 0,
  no encryption) and agreement with `pak_manifest.json` offsets/sizes/SHA-1.
  Primary index SHA-1 `09ba62b5289b7ac4907090467b4700026bd48fb8` matches
  the footer, magic `0x5A6F12E1`; footer 204 B at EOF.
- **Original IoStore**: 4201 packages indexed; UTOC/UCAS hashes match. All 12
  `boot_config.json required_assets` packages exist in the original iostore
  (`/Game/Bacchus/Maps/Boot`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`,
  `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting`,
  `CS_Title_NewGame/Continue/Settings/Exit`); the 5 widget layout JSONs are
  byte-identical between repo and final payload.
- **`blueprint_probe.json`** (`f65d1295…`, 119,926 B): schema
  `dgps4.blueprint_probe/1`, 4201 scanned / 4201 ok / 0 failed, 275 entries
  including `Bacchus/Maps/Boot.umap`, `BP_GameMode_Boot`,
  `BP_PlayerController_Boot`. Fresh rerun of `tools/ue5/blueprint_probe`
  against the original paks reproduced the file **byte-for-byte**
  (`f65d1295…`, 119,926 B).
- **`title.json`** (`f393fbe3…`, 8,457 B): matches `extracted/index.json`
  record; 4 `CBS_ScriptAsset` entries (`CS_Title_Continue/Exit/NewGame/
  Settings`), all 4 original packages present. Fresh `GameplayExtractor` rerun
  reproduced `title.json` and 58 other files byte-for-byte (59/60; only
  `index.json` differs in CRLF vs LF and is identical after newline
  normalization). `tools/gameplay/validate_extracted.py --root
  analysis/gameplay/extracted` passed **11,778 checks** (exit 0).
- **`video_inventory.json`** (`a706f8b9…`, 491,557 B): 85 movies, source pak
  hash matches original pak; all 85 payload hashes verified from the original
  pak and all 85 prepared-manifest inputs map to the original inventory.
- **Artifact anchors**: final PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  2,784,952,320 B sha256 `c1d9a22a…` md5 `2ff15c6578807a96f54cb398f18ca41a`;
  interim PKG `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` 2,783,248,384 B
  sha256 `6c411665…` md5 `b969116a7c79717b5c768f4bb501d628`; final ELF
  `a1b86d9f…`/8,561,560 B; final eboot `38ff5b9e…`/6,904,240 B — all match pins.

### Caveats / not verified here

- **PS4 console boot/playback is PENDING** — fleet has no console; vendor
  firmware and real hardware behavior were not exercised.
- **`DG_VIDEO_ENABLE_OPENH264=OFF`**: per `origin/agent-51/p93:reports/tasks/p93.md`
  the final ELF `a1b86d9f` was built with OpenH264 OFF; movie catalog/manifest
  load only, and hardware playback needs an OpenH264-ON follow-up. Not
  re-probed in this helper run.
- `tools/ps4/build_movie_pack.py --verify-only` was **not** run because its
  pinned ffmpeg/ffprobe binaries are not installed on this RDP; all
  payload/summary/pack-digest/source-manifest consistency checks were
  independently recomputed by the verifier script instead.
- Boot-slice test runs are host executions of the canonical `5ad3c14a` CLI
  (not the final ELF on PS4); the missing-video-inventory trace hash is a
  function of the absolute scratch-tree path embedded in the error string.

## Changes

Added on branch `agent-18/help-par01` (base `origin/main` `eb38eb2d`):

- `tools/ps4/par01/agent18/verify_p01c_agent18.py` — reproducible, read-only
  verifier for P01-C: pin hashes, final/interim diff, 321 extras + 423 staged
  files + reproduce.sh override split, hardlink-tree negative controls with
  the canonical boot-slice CLI, final/stale manifest vs payload validation,
  original pak movie payload/header reading, original cache/iostore checks,
  and artifact PIN checks. Emits JSON + Markdown evidence.
- `reports/evidence/par01/agent18/p01c_verification.json` (96,589 B) —
  machine-readable evidence for all 25 checks including per-case boot-slice
  results, manifest mismatch details (19 indices), original hashes and
  metadata cross-checks.
- `reports/evidence/par01/agent18/p01c_verification.md` — check summary table.
- `reports/helpers/par01-agent-18.md` — this report.

No game binaries/media, original assets or secrets were committed; only the
script, small evidence files and report.

## Verification

Rerun command (host, from repo root):

```powershell
python tools\ps4\par01\agent18\verify_p01c_agent18.py `
  --package-report C:\dgps4-a18\work\a18_par01\p93_meta\package-report.json `
  --reproduce C:\dgps4-a18\work\a18_par01\p93_meta\reproduce.sh `
  --blueprint-probe-rerun C:\dgps4-a18\work\a18_par01\blueprint_probe_rerun.json `
  --extracted-rerun C:\dgps4-a18\work\a18_par01\extracted_rerun `
  --work-dir D:\work\a18_par01\verify_run `
  --json-out reports\evidence\par01\agent18\p01c_verification.json `
  --md-out reports\evidence\par01\agent18\p01c_verification.md
```

Observed output: `OVERALL=PASS_WITH_CAVEATS checks=25
by_status={'PASS': 22, 'MISMATCH': 2, 'INFO': 1} fail=0`, exit code 0.
`p01c_verification.md` lists all 25 check IDs and statuses.

Auxiliary commands run and observed:
- `dotnet run --project BlueprintProbe.csproj -c Release -- --paks
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks --out … --game
  GAME_UE5_8` → `packages=4201 ok=4201 failed=0 blueprints=275 widgets=101`;
  output sha256 `f65d1295…` identical to repo pin.
- `dotnet run --project GameplayExtractor.csproj -c Release -- --original
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK --out … --clean` →
  `packages=3651 loadFailures=0 rootUnavailable=0`, 59 data files + index.json;
  `title.json` sha256 `f393fbe3…` identical; compare 59/60 identical, only
  `index.json` CRLF difference (newline-normalized identical).
- `python tools\gameplay\validate_extracted.py --root analysis\gameplay\extracted`
  → `OK: … passed 11778 checks`, exit 0.
- Hardlink negative-control boot-slice runs on final payload (baseline,
  missing each pin, missing all 3, stale-manifest swap) produced the exit
  codes and fingerprints in the table above; `--verify-golden` verified 319
  keys on baseline.

## Handoff / Next steps

1. **Integrator/main fix for stale manifest drift (MISMATCH):** update or
   remove the tracked stale `analysis/video/prepared_movies_manifest.json`
   (`1df0c144…`, action policy) on `main` so it matches the final uniform720
   manifest (`370f53cf…`, 292,017 B, pack digest `a670e088…`) carried in the
   final PKG. The final package payload itself is internally consistent
   (3/3 copies `370f53cf…`), but `main` and the interim PKG still carry the
   stale manifest; any consumer reading the repo manifest will see 19/85
   output mismatches.
2. **PS4 console gate:** boot/playback of the final PKG remains PENDING on
   real hardware; host boot-slice evidence cannot close console status.
3. **OpenH264:** final ELF `a1b86d9f` is built with OpenH264 OFF; the
   OpenH264-ON build follow-up is still required for real movie playback on
   console (carried from p93 report).
4. Optional: install the manifest-pinned ffmpeg/ffprobe and run
   `tools/ps4/build_movie_pack.py --verify-only` as an extra cross-check; the
   independent manifest/payload check here already confirms 85/85 final
   payload matches and pack digest `a670e088…`.
