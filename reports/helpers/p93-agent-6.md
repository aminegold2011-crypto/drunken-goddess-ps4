# p93-agent-6 — P93-07 merged-runtime provenance + `/app0` staging verifier

## Summary

Delivered a standalone, fail-closed, stdlib-only verifier for the merged PS4
runtime and the v2.1 `/app0` package tree
(`tools/ps4/p93/agent6/verify_runtime_merge_agent6.py`, 62,850 B, sha256
`7172d7aef99046d2d33ffcee64c8036c72d990b4acb426045fc8d52f1e6e45ed`) with 25
synthetic unit tests (`tests/ps4/p93/agent6/test_verify_runtime_merge_agent6.py`)
and a README. It has three independent modes (`source`, `elf`, `artifact`),
exit 0 = PASS, 2 = blocking failure, 1 = usage/IO error, `--json` evidence.

Result on the canonical p95+p87 candidate PKG built by agent-44 on agent-30
(`C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`):

- `artifact` on the stage root with `--build-info` + `--elf`: **PASS 43/43**
- `artifact` on the extracted `uroot` (422 files, 2,762,823,233 B) with
  `--build-info` + `--elf`: **PASS 43/43**
- `elf` on the embedded payload ELF `a1b86d9f…` (8,561,560 B): **PASS 10/10**
- `source` on `origin/agent-1/help-p95 @ 5ad3c14a` (p95 a900566a + p87):
  **PASS 39/39**; on `origin/agent-2/p95 @ a900566a`: **PASS 29/29**;
  on stale `ef7b95f4`: **FAIL 23/29** (6 stale/synthetic checks).

Independent evidence files committed beside this report:
`reports/evidence/p93_agent6/a44_canonical_stage_audit.json`,
`a44_canonical_extract_audit.json`, `a44_canonical_build-info.txt`.

## Findings

### F1 — P0 crash cause confirmed in ELF audit (host-mangled shader default)

- `be81fbd2…` (8,424,520 B; the ELF inside interim/test PKGs a50 79f913b4,
  a13 14681c9e, a14 2f3fd939, a48) contains exactly one
  `C:/Program Files/Git/app0/assets/shaders` token (MSYS path mangling of
  `-DDG_SHADER_DIR=/app0/assets/shaders`), so `Ps4GnmBackend::initialize`
  cannot load `clear.frag.sb` on PS4. Verifier: 6/9, failures
  `elf.not_known_bad_sha256`, `elf.shader_dir.no_host_mangled_path`,
  `elf.no_host_drive_paths`.
- The eboot in a13's stage (extracted from `be81` via create-fself) carries the
  same host path: eboot checks fail (`eboot.shader_dir.no_host_mangled_path`,
  `eboot.no_host_drive_paths`); a13 stage = 27/30 with the build-info bad-ELF
  anchor.
- Fixed-shader ELFs (`a1b86d9f…` 8,561,560 B; `950c7ed0…` 8,539,832 B) have 0
  `C:/` tokens, exactly 1 `/app0/assets/shaders`, and pass 10/10. `eboot.bin`
  `38ff5b9e…` (6,904,240 B) is clean (0 host paths; markers RuntimeEngine x4,
  prepared_movies_manifest x6, clear.frag.sb x1).

### F2 — Source provenance: `ef7b95f4` is stale and must not be labeled final

`source` mode on `ef7b95f4` fails 6 checks:
`src/gameplay/scoring.cpp` (114,586 B vs final 112,331 B,
`80140c59…`), `scoring.h` (37,219 vs 37,127 B, `c1fb02af…`),
`scoring_ui.cpp` (31,871 vs 30,738 B, `c25bc12b…`), `scoring_ui.h`
(13,185 vs 13,728 B, `a9cff3e5…`), `source.main_game_session.pin_final_variant`
(145,684 B pre-p20 session), and `source.main_game_session.no_synthetic_victory_coin_hook`
(still installs `deps.scoring_hooks.victory_coin_reward = [...] { return 100; }`,
removed by p86 `3249452b`). Final scoring/session/UI blobs pin to p86 owner
`3249452b` + p20 `48388701` + p90 cleanup (identical in `a900566a` and
`5ad3c14a`); session variants accepted are `p95_a900566a`
(main_game_session.cpp 145,981 B `78f87996…`) and `p95_p87_5ad3c14a`
(150,847 B `86fca414…`). p87 merged tree additionally pins 10 files
(bar_rules.cpp/h, fam_skill_runtime.cpp, p16_agent37_fam_session.cpp/h,
p87_agent43_fam_level_state.cpp/h, gameplay/CMakeLists.txt,
fam_skill_runtime_data.inc, p16_agent12_fam_levels_data.inc).

### F3 — ELF stale-source classification

`f5f288ed…` (8,424,520 B) is shader-clean but built from `ef7b95f4`; the `elf`
mode rejects it via `elf.not_known_stale_source_sha256` (9/10). Any PKG built
from F5F288ED fails `build_info.elf_sha_not_stale_source` (a24 stage/extract =
29/32 with the old metadata control, 3 failures: stale ELF + old build-info).
`a1b86d9f…` (p95+p87 5ad3c14a) is the preferred canonical candidate;
`950c7ed0…` (p95 a900566a, no p87) is the accepted alternate. Both were
independently rebuilt byte-identically by agent-44 and agent-29; agent-46 and
agent-54 confirmed byte hygiene.

### F4 — Canonical PKG `c1d9a22a` payload/staging audit: complete

43/43 checks pass on both stage (423 files excluding `pkg.gp4`: analysis 184,
movies 86, data 43, assets 104, sce_sys 3, sce_module 2) and extract (422 files
incl. `sce_sys/keystone`):

- 3/3 `/app0` boot files exact: `analysis/gameplay/blueprint_probe.json`
  f65d1295/119,926 B, `analysis/gameplay/event_scripts/title.json`
  f393fbe3/8,457 B, `analysis/video/video_inventory.json`
  a706f8b9/491,557 B.
- 3 identical `prepared_movies_manifest.json` copies (assets/, analysis/video/,
  movies/) sha256 `370f53cf…`, 292,017 B; semantics uniform720, 85/85
  transcode 1280x720 High@L4.0, output_bytes 118,386,369, pack_digest
  `a670e088…`, source_manifest `5a3c8e2b…`; 85/85 movie bytes+sha match;
  stale action-policy manifest `1df0c144…` is rejected by default.
- 7/7 GNM shaders exact bytes+sha; `assets/shaders/manifest.json` =
  `8cfd506e…`; exactly 8 files under assets/shaders (the shader manifest anchor
  is recorded in build-info/reports, not staged as a file).
- 21/21 p86 inputs read from `assets/manifest.json` + `assets/packs`
  (zlib inflate): 19 source-pinned exact + 2 generated aggregates
  manifest-verified; scoring anchor `gameplay/scoring` = pack `data` offset
  2,836,320 size 951 → 4,235 B sha `5a9e1baa…`, schema
  `dgps4.gameplay.scoring/1`, counts characters 2 / levels 1..20 (20 rows) /
  totalXp hard 1934 / normal 1372; bundle manifest 2,681 entries.
- eboot `38ff5b9e…` 6,904,240 B clean; build-info anchors match
  (`elf_sha256=a1b86d9f…`, `elf_bytes=8561560`, `eboot_sha256=38ff5b9e…`,
  `eboot_bytes=6904240`, render_ps4_gnm=ON, split_release=0, packaging=ok,
  extra_file_count=321, prepared_movies_manifest_sha256=370f53cf…).
- PKG hash verified directly on agent-30 with `Get-FileHash`: 2,784,952,320 B,
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`;
  package report status=ok, extra_asset_file_count=321.

### F5 — Staging provenance vs git (agent-17 swap-ELF question)

Hashed all 184 `analysis/` + 43 `data/` files staged in a24's tree on a30 (227
files, 72,416,491 B) and compared to git blobs at `ef7b95f4`, `a900566a` and
`5ad3c14a`: identical results for all three refs — 179 byte-identical, 1
deliberate diff (`analysis/video/prepared_movies_manifest.json` staged canonical
370f53cf vs git-tracked stale 1df0c144), 47 untracked generated font raster
files (`analysis/fonts/atlas/*.r8`). All 43/43 `data/*` files match `5ad3c14a`
byte-for-byte. Swapping from an ef7-era stage to the `5ad3c14a` ELF requires no
new `/app0` data or analysis files.

### F6 — Old build-info metadata defect (control)

a24's fixed-shader F5 PKG `6a334b32` build-info had `extra_file_count=0` and
no `prepared_movies_manifest_sha256`; the verifier now fails those two
(`build_info.extra_file_count`, `build_info.prepared_movies_manifest_pin`) on
top of the stale ELF (a24 stage = 29/32). agent-44's canonical build-info has
both (`extra_file_count=321`, manifest sha 370f53cf) and passes.

### F7 — Open items reported by peers after the c1d9a22a audit (not in this PKG)

- agent-19 reported (not pushed at time of writing; blob ids verified by me)
  that `5ad3c14a` lacks the p16 post-closure delta: `search_collection.cpp` is
  `92c5a480…` in `5ad3c14a` vs `5227ec73…` in `origin/agent-28/help-p16 @
  b713d4ef`, and `src/gameplay/search_native_rules.{h,cpp}` are absent
  (`b713d4ef`: 5227ec73 / f8ed0e67 / 15a6d819). If the p16-merged tree becomes
  canonical, add its pins to `FINAL_GAMEPLAY_BASE_PINS`/`P87_EXTRA_PINS` and
  rebuild the ELF/PKG.
- agent-29 reported the canonical ELF was built with `DG_VIDEO_ENABLE_OPENH264=OFF`;
  owner decision whether a rebuild with the decode hook is required before final.
- agent-59 reported `reproduce.sh` line 12 `# repo_commit_at_build=unknown`
  (metadata defect; PKG bytes unaffected).

## Changes

All under `repo/` on branch `agent-6/help-p93`:

- `tools/ps4/p93/agent6/verify_runtime_merge_agent6.py` — new verifier
  (62,850 B, sha256 `7172d7ae…`): `source`, `elf`, `artifact` modes; pinned
  runtime/GNM/final gameplay/session-variant/p87/entry variants; bad + stale ELF
  denylists and canonical candidates; boot/movie/shader/p86/eboot/build-info/
  shape artifact audit; JSON evidence + `--quiet`.
- `tools/ps4/p93/agent6/README.md` — usage, canonical identities, limitations.
- `tests/ps4/p93/agent6/test_verify_runtime_merge_agent6.py` — 25 synthetic
  unit tests (source pins, hook regex, entry wiring, stale diagnosis, ELF
  classification, eboot/ELF host paths, pack zlib/blocks, stage/extract
  fixtures, missing boot file, corrupt movie/shader, manifest pin override,
  build-info anchors + required v2.1 metadata, scoring anchor).
- `reports/evidence/p93_agent6/a44_canonical_{stage,extract}_audit.json`
  (full 43-check evidence for c1d9a22a) and `a44_canonical_build-info.txt`.
- `reports/helpers/p93-agent-6.md` — this report.

## Verification

Commands (run on agent-6 RDP unless noted; verifier copied to agent-30 at
`C:\dgps4-a30\work\agent6_verify.py`):

```powershell
python -m unittest discover -s tests/ps4/p93/agent6 -p "test_*.py" -v
# Ran 25 tests in 1.941s — OK

python tools/ps4/p93/agent6/verify_runtime_merge_agent6.py source --git-repo repo --git-ref origin/agent-1/help-p95 --quiet
# VERDICT PASS: 39/39 checks passed, 0 failed  (session_variant=p95_p87_5ad3c14a, entry=p95_tip_presenter_overlay)
python ... source --git-repo repo --git-ref origin/agent-2/p95 --quiet
# VERDICT PASS: 29/29 checks passed, 0 failed  (p95_a900566a, no p87)
python ... source --git-repo repo --git-ref ef7b95f4 --quiet
# VERDICT FAIL: 23/29 checks passed, 6 failed (scoring.cpp/h, scoring_ui.cpp/h, session variant, synthetic hook)

python ... elf --elf work\elf_a1b86d9f.elf --quiet   # PASS 10/10
python ... elf --elf work\elf_950c7ed0.elf --quiet   # PASS 10/10
python ... elf --elf work\elf_F5F288ED.elf --quiet   # FAIL 9/10 (not_known_stale_source)
python ... elf --elf work\elf_be81fbd2.elf --quiet   # FAIL 6/9 (bad sha, host shader path, host drive path)

# On agent-30 (PowerShell script a30_art_final3.ps1):
python agent6_verify.py artifact --root C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\stage --build-info ...\out\build-info.txt --elf C:\dgps4-a30\work\p93\fixed_elf_p95p87\drunken_goddess.elf --json ...\out\agent6_stage_audit.json --quiet
# VERDICT PASS: 43/43 checks passed, 0 failed
python agent6_verify.py artifact --root ...\build\package-work\extract\uroot --build-info ... --elf ... --json ...\out\agent6_extract_audit.json --quiet
# VERDICT PASS: 43/43 checks passed, 0 failed
python agent6_verify.py artifact --root C:\dgps4-a30\work\p93_agent24_fixed\build\package-work\stage --build-info C:\dgps4-a30\work\p93_agent24_fixed\out\build-info.txt --quiet
# VERDICT FAIL: 29/32 (extra_file_count=0, missing manifest sha, stale-source ELF F5)
```

Other observed results (earlier verifier iterations, same check set modulo the
later build-info metadata checks): canonical PKG `c1d9a22a` = 2,784,952,320 B
sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(Get-FileHash on agent-30); build-info `packaging=ok`, `render_ps4_gnm=ON`,
`split_release=0`, `elf_bytes=8561560`, `extra_file_count=321`,
`extra_file_list_count=313`, `bundle_entries=2681`, `bundle_packs=10`,
`bundle_loose_bytes=118386369`, `bundle_budget_compliant=true`; package-report
status=ok, extra_asset_file_count=321, pkg_validate 28 OK/0 FAIL, pkg_extract
421/421. a13 PKG stage (be81fbd2) = 27/30: eboot host shader path + eboot host
drive path + build_info bad ELF anchor.

## Handoff / Next steps

- Canonical candidate as of this report: source `origin/agent-1/help-p95 @
  5ad3c14a` (p95 a900566a + p87), ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, PKG
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`. It
  passes every source/ELF/staging check in this verifier; F5F288ED/ef7b95f4
  packages (a24 6a334b32, a59 85696293) are crash-fixed but stale-source and
  must not be labeled final; be81fbd2 packages must not ship.
- Owner/integrator decisions still open before declaring the release final:
  (1) whether to include the p16 post-closure delta (agent-19 merge, tree
  `7fbce423`) and/or an OPENH264=ON ELF rebuild (agent-29); if the source tree
  changes, update the source pins in `verify_runtime_merge_agent6.py`
  (`FINAL_GAMEPLAY_BASE_PINS` / new p16 pins / canonical ELF map), rebuild the
  PKG and re-run `artifact` 43/43 + `elf` 10/10 on the new package; (2) fix
  `reproduce.sh` `repo_commit_at_build` metadata (agent-59) and re-sign
  SHA256SUMS; (3) upload/fresh-download verification and PS4 console smoke test
  remain with the release owners.
- Re-running the verifier on any new stage/extract tree:
  `python tools/ps4/p93/agent6/verify_runtime_merge_agent6.py artifact --root
  <stage|uroot> --build-info <build-info.txt> --elf <elf> --json out.json`.
