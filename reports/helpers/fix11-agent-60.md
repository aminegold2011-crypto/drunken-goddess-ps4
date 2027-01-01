# fix11 — Release-source provenance (helper agent-60, slice H3)

Branch: `agent-60/help-fix11` (base `origin/main` `46cf8cff`, 2027-01-01).
Owner: agent-5 (`fix11`). Helper report only; no owner files, docs, scripts,
main, or tags were modified. All evidence was produced read-only on this RDP
(agent-60) from the repo object database, the original game cache
(`C:\dgps4-cache\original`), the extracted canonical v2.1 PKG
(`work\a60-verify\extract\uroot`) and the locally rebuilt canonical ELF.

## Summary

H3 delivered four independent audits plus one-time verification of the canonical
artifacts: (1) main/tag/candidate lineage and merge-readiness, (2) original-game
input derivation chain for every packaging input, (3) stale-pin and build-host-path
scan across refs, and (4) independent `create-fself` path probe. **The owner branch
`agent-5/fix11` was not pushed to origin by 2027-01-01T04:32Z**, so the final
owner-branch re-verification remains pending; the exact tools and checklist for it
are committed here for the owner and the next helper round.

Key results:

* **main merge is clean**: `origin/main` (`46cf8cff`, 1631 files) merged with
  `a520f1f1` via `git merge-tree --write-tree` exits 0 with **0 conflicting files**
  and **0 files changed on both sides** since merge-base `f585f5dc`. The merged
  tree (`1f79bf7cc4e7`, 2932 files) preserves all 88 main-only additions and
  deletes exactly 4 clean-room leftovers from the merge-base. The owner branch
  only has to solve `.gitattributes` between `a520f1f1` and `c3630011` to make
  main merge conflict-free.
* **Tag divergence is confirmed**: `35e15dee` (`ps4-fake-pkg-v2.1`) and declared
  source `5ad3c14a` are two disjoint lineages; both are ancestors of `a520f1f1`
  and `c3630011`, but the tag is not a descendant of `5ad3c14a`. RuntimeEngine
  (3 files + 9 CMake refs) exists in `5ad3c14a`/`2c594d42`/`a520f1f1`/`c3630011`
  and is **absent** from `origin/main`, the tag `35e15dee`, and p93 tip `d8d0a25f`.
* **Original input chain PASS**: exe `9c657b78…`, pak `5ce71aed…`, 85/85 original
  MP4 carves (484,012,981 B, 0 overlap) = `extracted_manifest.json` `5a3c8e2b…`;
  85/85 uniform720 inputs = original carves and outputs = canonical PKG movies
  (118,386,369 B); 7/7 shaders = p92 manifest; 47/47 font pages (49,283,072 B)
  and 50/50 font inventory entries match original extraction.
* **Canonical PKG was built from c363-content, not a520-content**: tracked
  staged inputs matching the canonical PKG are c363 `180/180`, 5ad `179/180`,
  a520 `154/180`. A naive merge of `a520f1f1 + c3630011` reproduces only
  `155/180` (manifest `370f53cf` from c363, but 25 `data/gameplay/*.json` from
  a520 with refreshed source pins). Owner must pick one truth for those 25 files.
* **c363's manifest swap breaks host tests unless pins are updated**:
  `python -m unittest tests.assets.test_build_movie_pack` on c363 =
  `FAILED (failures=4, skipped=2)` / 10; on a520 and 5ad = `OK (skipped=2)`.
  `tests/runtime/runtime_tests.cpp:77-120` (same blob on every ref) also asserts
  the old 165,744 B `1df0c144` action manifest.
* **Independent create-fself probe confirms a50's path-free hash** and adds the
  control that *any* absolute `-in` (even a local path) is embedded in the eboot:
  `-in=drunken_goddess.elf` relative from the ELF directory yields
  eboot `438d8177…` (6,904,208 B, 0 host paths) + oelf `a4e1caf3…`.
* **Residual host-path surface beyond eboot**: canonical PKG contains 11 text
  payloads with absolute host paths (180 occurrences), including 79 references
  to `C:/Users/pafuhana1213/Downloads/…` in `analysis/fonts/font_inventory.json`.

## Findings

### F1. Lineage, RuntimeEngine, and merge readiness

Evidence: `reports/evidence/fix11/agent60/git_lineage_baseline.json`
(tool `tools/ps4/fix11/agent60/git_lineage_audit.py`).

| ref | role | merge-base w/ main | ahead/behind | files | RuntimeEngine files / CMake refs | package_full.py sha256 / bytes / `--extra-file-list` |
|---|---|---|---|---|---|---|
| `origin/main` `46cf8cff` | main | — | — | 1631 | **0 / 0** | `8cceb0a5…` / 59,951 / no |
| `35e15dee` | tag `ps4-fake-pkg-v2.1` (p93 final) | `f585f5dc` | 53 / 3 | 1588 | **0 / 0** | `e2059985…` / 75,874 / yes |
| `d8d0a25f` | p93 tip | `f585f5dc` | 53 / 4 | 1588 | **0 / 0** | `e2059985…` / 75,874 / yes |
| `5ad3c14a` | declared source (p95 helper) | `f585f5dc` | 53 / 262 | 2821 | 3 / 9 | `e2059985…` / 75,874 / yes |
| `2c594d42` | p95 owner pretip | `f585f5dc` | 53 / 267 | 2837 | 3 / 9 | `e2059985…` / 75,874 / yes |
| `a520f1f1` | p95 tip candidate | `f585f5dc` | 53 / 271 | 2844 | 3 / 9 | `e2059985…` / 75,874 / yes |
| `c3630011` | a30 successor (help-p95) | `c695d93c` | 8 / 294 | 2940 | 3 / 9 | `ad441057…` / 76,868 / yes |

Ancestry (ancestor → descendant, full matrix in JSON):

* `origin/main` is an ancestor of none of the candidates.
* `35e15dee → d8d0a25f`, `35e15dee → a520f1f1`, `35e15dee → c3630011`.
* `5ad3c14a → 2c594d42 → a520f1f1`, and `5ad3c14a → c3630011`.
* `35e15dee` is **not** reachable from `5ad3c14a` (two disjoint release
  lineages both merged into a520/c363).
* `2c594d42` is **not** an ancestor of `c3630011`; `a520f1f1` is not an ancestor
  of `c3630011` and vice versa.

`git merge-tree --write-tree` dry runs:

| pair | exit | tree | conflicts |
|---|---|---|---|
| `origin/main + {35e15dee,d8d0a25f,5ad3c14a,2c594d42,a520f1f1,c3630011}` | 0 (all) | `8ed03ccf`, `af730492`, `19feec4f`, `1e3a3c11`, `1f79bf7c`, `d6168d12` | none |
| `2c594d42 + c3630011` | 0 | `95861e52` | none |
| `a520f1f1 + c3630011` | 1 | `f1c15e46` | `.gitattributes` only |
| `5ad3c14a + 35e15dee` / `+ d8d0a25f` | 1 | `ffb74e52` / `d4dfa988` | `.gitattributes` only |
| `2c594d42 + 35e15dee` / `+ d8d0a25f` | 1 | `e5dff4a8` / `7f7809d5` | `.gitattributes` only |

Main-merge detail for `origin/main + a520f1f1` (tree `1f79bf7cc4e7`):

* merge-base `f585f5dc`; main-only changed files 104, candidate-only changed
  files 1566, **intersection 0**; candidate adds 1305 files; merged tree has 2932 files.
* 92 main files absent from candidate = 88 added on main after the merge-base
  (`agent-kit/**`, `board/tasks.json`, `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`,
  `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md`, `docs/ps4/FLEET_OPERATING_MODEL.md`,
  `scripts/windows-rdp/**`, etc.) **preserved** by the merge, plus 4 files present
  at the merge-base that the candidate deleted:
  `src/ui/bitmap_fallback_font.cpp`, `src/ui/bitmap_fallback_font.h`,
  `src/ui/tests/test_bitmap_font.cpp`, `tests/replay/golden/placeholder_demo.replay.json`
  (clean-room 5x7 fallback font + placeholder golden; deletion is desirable).
* Merged tree contains `src/ps4_app/runtime_engine.cpp` (`11fd15c8e3`),
  `tests/ps4_app/test_runtime_engine.cpp` (`c78af744e5`),
  `reports/tasks/p93.md`, `reports/tasks/p95.md`, candidate `package_full.py`
  (`fb33f1ba`), and keeps main's `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`
  (`2cd2df77`) and `board/tasks.json` (`7d6ad3cb`).
* RuntimeEngine files on candidate: `src/ps4_app/runtime_engine.cpp`,
  `src/ps4_app/runtime_engine.h`, `tests/ps4_app/test_runtime_engine.cpp`;
  CMake refs at `src/ps4_app/CMakeLists.txt:10`,
  `tests/ps4_app/CMakeLists.txt:72` (+ 7 more across the two files).
* Shader sources: candidate branches have 13 GLSL files + p92 manifest
  (`reports/evidence/p92/shader-manifest.json`, blob sha256 `456d857f…`, 2954 B);
  `origin/main` and the tag have only 9 GLSL files and no p92 manifest — missing
  `src/render/ps4/shaders/dg_scene3d.vert.glsl` and `dg_scene3d.frag.glsl`
  (and the manifest), so main/tag cannot build the 7-shader GNM set.

### F2. Original-game input provenance chain (PASS)

Evidence: `orig_chain_c363.json` (overall PASS), `orig_chain_5ad.json`,
`orig_chain_a520.json`; tool `tools/ps4/fix11/agent60/verify_original_chain.py`.

| check | result |
|---|---|
| original exe sha256/bytes | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B (matches pins) |
| original pak vs committed `source.pak` | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`, 592,471,391 B — match |
| `analysis/video/extracted_manifest.json` | 401,626 B sha256 `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b` |
| re-carve 85 MP4 payloads from original pak | 85/85 OK, 0 bad, total 484,012,981 B, 0 overlapping spans |
| uniform720 `prepared_movies_manifest.json` | 292,017 B sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`; `source_manifest.sha256` = `5a3c8e2b…`; policy `uniform720`; actions `transcode` 85; pack digest `a670e088…` |
| uniform720 inputs vs original carves | 85/85 sha256+bytes equal |
| PKG movies (`movies/` and `assets/video/`) vs uniform720 outputs | 85/85 sha256+bytes equal, 118,386,369 B matching summary |
| manifest copies in PKG (`analysis/`, `movies/`, `assets/`) | all 3 = `370f53cf…` |
| 7 GNM shaders vs p92 manifest | 7/7 equal (manifest git blob sha256 `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`, 2954 B LF) |
| 47 font atlas pages vs `analysis/fonts/font_atlas_manifest.json` (`85f200d7…`) | 47/47 equal, 49,283,072 B |
| font inventory entries vs original extraction manifest | 50/50 comparable entries equal |
| staged `analysis/`+`data/` tracked inputs (180) vs git ref | c363 **180/180 identical**; 5ad 179/180; a520 154/180; 47 generated `.r8` pages untracked as expected |

Note: `.sb` regeneration from GLSL was not re-run on agent-60 (`glslangValidator`
and `opengnm-psbc` are not installed on this RDP); the 7 `.sb` payloads match the
committed p92 manifest, and the GLSL sources are present on candidate branches.
The p92 manifest is LF (`456d857f…`, 2954 B); a CRLF checkout is 3059 B
(`8cfd506e…`, per par02), so pin verification must hash the git blob, not the
worktree file.

### F3. Which commit's tree matches the canonical PKG inputs

Evidence: `orig_chain_*.json`, `merge_outcome_probe.json`
(tool `tools/ps4/fix11/agent60/merge_outcome_probe.py`). Staged `analysis/`+`data/`
tracked inputs in the extracted canonical v2.1 PKG (`uroot`) = 180; the 26 that
differ between a520 and c363 are `analysis/video/prepared_movies_manifest.json`
(canonical `370f53cf`, a520 `1df0c144`) and 25 `data/gameplay/*.json` files.
The 25 differ **only** in `source.censusSha256` / `source.extractedIndexSha256`:
canonical/c363/5ad pins `abc96512…` / `6d350bec…`, a520/2c refreshed to
`bd61f6a7…` / `1163b513…` (gameplay content identical).

| candidate tree | tracked staged inputs reproduced (of 180) | prepared manifest | notes |
|---|---|---|---|
| `c3630011` | **180 / 180** | `370f53cf` uniform720 | matches canonical PKG exactly |
| `5ad3c14a` | 179 / 180 | `1df0c144` action | only manifest differs |
| `a520f1f1` | 154 / 180 | `1df0c144` action | 25 data pins + manifest differ |
| `35e15dee` (tag) | 175 / 180 | `1df0c144` action | — |
| merge `origin/main + c3630011` | 180 / 180 | `370f53cf` | canonical inputs |
| merge `origin/main + 5ad3c14a` | 179 / 180 | `1df0c144` | — |
| merge `origin/main + a520f1f1` | 154 / 180 | `1df0c144` | — |
| merge `origin/main + 35e15dee` | 175 / 180 | `1df0c144` | — |
| merge `a520f1f1 + c3630011` (naive) | **155 / 180** | `370f53cf` | 25 data/gameplay files remain a520's refreshed-pin versions |
| merge `2c594d42 + c3630011` | 155 / 180 | `370f53cf` | same 25 data files |

Consequence for the owner: if the packaging-input lock pins the canonical
`c1d9a22a` stage hashes, the merged tree must carry c363/5ad's 25
`data/gameplay/*.json` (or the owner must publish a new PKG/hash set built from
the merged tree and refresh every pin). A lock pinning canonical hashes while
the tree has a520's refreshed-pin data files will fail its own hash gate.

### F4. Stale pins, host path, and test regression

Evidence: `pin_scan_{a520,c363,5ad,main}.json`, `fself_path_probe.json`,
`c363_test_build_movie_pack_unittest.txt`.

**Build host path in eboot.** Canonical extracted `eboot.bin` is
`38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B)
and embeds `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` at
`0x65c1a9`. `scripts/ps4/ci/build-ps4-full-package.sh:379-383` passes
`-in=$(native "$APP_ELF")` (absolute) into create-fself on main/a520/c363
(main lines 330-334). Independent probe on the canonical ELF (`a1b86d9f…`,
8,561,560 B) with OpenOrbis v0.5.4 `create-fself`:

| variant | `-in` | eboot sha256 / bytes | host paths in eboot | oelf sha256 |
|---|---|---|---|---|
| A foreign absolute (reproduces v2.1) | `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` | `38ff5b9e…` / 6,904,240 | 1 (`0x65c1a9`) | `8314eaeb…` |
| B relative from ELF dir | `drunken_goddess.elf` | `438d8177…` / 6,904,208 | **0** | `a4e1caf3…` (8,797,288 B) |
| C local absolute control | `C:/dgps4-a60/work/fix11-a60/fself-probe/abs_local/drunken_goddess.elf` | `323b909d…` / 6,904,256 | 1 (that local path) | `8d5a061c…` |

Only variant B is path-free; the fix must `cd` to the ELF directory and pass
bare relative `-in`, `-out`, `-eboot` names (agent-23 did this on
`agent-23/help-fix11` @ `d122ac34`).

**`pkg_report_sha256` mislabel.** `scripts/ps4/ci/build-ps4-full-package.sh:704`
emits `package.get("sha256")` (the PKG hash) as `pkg_report_sha256`, while
`tools/ps4/release_gate/verify_p30_release.py:652-655` compares it to the
package-report JSON file's own sha256. Present identically on main (line 539),
a520 and c363. Canonical build-info records `pkg_report_sha256=c1d9a22a…`
(= PKG), while the report sha is `acecfb6f…` (per agent-23 evidence).

**Manifest swap breaks pinned tests (c363, and any merge that takes its manifest).**
`c3630011` replaced tracked `analysis/video/prepared_movies_manifest.json` with
the uniform720 `370f53cf` (292,017 B) but left every pin on the old action
manifest `1df0c144…` (165,744 B):

* `tests/assets/test_build_movie_pack.py:46,94` pins `1df0c144…`;
  `python -m unittest tests.assets.test_build_movie_pack -v` in `wt-c363`:
  `FAILED (failures=4, skipped=2)`, `Ran 10 tests`. Same command in `wt-a520`
  and `wt-5ad`: `OK (skipped=2)`, `Ran 10 tests`.
  Failures: `test_fragment_validates_against_manifest`,
  `test_manifest_summary_and_digest`, `test_pinned_hashes_and_source_manifest`,
  `test_prepared_manifest_validator_with_synthetic_binaries`
  (`prepared policy 'uniform720' != requested 'action'`).
* `tests/runtime/runtime_tests.cpp:77-120` (identical blob `8de5fd37…` on all
  refs) asserts manifest size 165,744, sha `1df0c144…`, `copyCount 18`,
  `transcodeCount 66`, etc. Any tree whose `analysis/video/prepared_movies_manifest.json`
  is `370f53cf` fails this host C++ test unless the test/loader is updated.
* `tools/ps4/release_gate/verify_live_release_v21_agent51.py:420` also expects
  `assets/prepared_movies_manifest.json` = `1df0c144…`; the canonical PKG ships
  `370f53cf`, so that verifier is stale against the artifact (par02 E class).
* Stale-pin live hits for `1df0c144`: c363 24 hits in 15 non-report files
  (docs/architecture/video_runtime.md:51, docs/ps4/movie_preparation.md:88,124,286,356,
  docs/gameplay/av_cues_recovered.md:63, docs/ps4/performance_baselines.md:256,
  docs/rev/av_cue_dossier.md:47, tests/assets/test_build_movie_pack.py:46,
  tests/runtime/runtime_tests.cpp:79,102,1049,
  tools/ps4/release_gate/verify_live_release{,_v21}_agent51.py,
  analysis/perf/*.json|md, analysis/rev/av_cue_functions.json etc.); main has
  10 live hits in 5 files; a520 20 in 15; 5ad 19 in 14.
  No live file on any branch names `35e15dee` or `5ad3c14a` (only reports/board).

### F5. Residual host-path surface inside the canonical PKG (beyond eboot)

Evidence: `merge_outcome_probe.json` (`pkg_text_host_paths`), `pin_scan_a520.json`.

Even after the eboot is made path-free, the extracted canonical PKG ships
**11 text payloads containing absolute host paths (180 occurrences)** because
`analysis/` and `data/` are staged as extras:

| payload | occurrences | example |
|---|---|---|
| `analysis/fonts/font_inventory.json` | 79 | `C:\Users\pafuhana1213\Downloads\Noto_Serif,Noto_Serif_JP\...` |
| `analysis/video/video_inventory.json` | 91 | `C:\dgps4-cache\analysis\utoc_unpacked\PUKEY_GODDESS_SHOT_TRICK\Content` |
| `analysis/video/prepared_movies_manifest.json` | 1 | `C:/dgps4-cache/analysis/video_prepared_720` |
| `assets/prepared_movies_manifest.json` | 1 | same |
| `movies/prepared_movies_manifest.json` | 1 | same |
| `analysis/ui/inputs/p44/ui_nav_rules.json` | 2 | `C:/dgps4-cache/work/ui_kismet_allpackages.json` |
| `analysis/fonts/font_atlas_fragment.json` | 1 | `C:/dgps4-cache/analysis/fonts` |
| `analysis/fonts/font_fragment.json` | 1 | same |
| `analysis/gameplay/blueprint_probe.json` | 1 | `C:\dgps4-cache\original\...\Content\Paks` |
| `data/gameplay/diagnostics.json` | 1 | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` |
| `data/config/save_schema.json` | 1 | `C:\dgps4-cache\original` (provenance note) |

These do not affect booting (runtime reads `data/gameplay/*.json`, not the
analysis metadata), but they leak a third-party user profile name and author
host paths into the release. Recommend excluding pure-analysis metadata from the
shipped extras or sanitizing source roots; at minimum document it as a residual.

### F6. Owner branch status

`git ls-remote origin` at 2027-01-01T04:29Z/04:32Z showed no
`refs/heads/agent-5/fix11` (only `helpers/fix11/agent-{6,23,50,60}`). Owner
plan posted 03:27Z; agent-23 delivered code on `agent-23/help-fix11` @ `d122ac34`.
Independent owner-branch verification is **pending**; rerun checklist below.

## Changes

New helper-only files (no owner files, board files, docs, scripts, or main edited):

Tools (`tools/ps4/fix11/agent60/`):

* `verify_original_chain.py` — verifies original exe/pak hashes, 85 MP4 carves
  from the original pak, uniform720 input/output chain, p92 shaders, 47 font
  pages, font inventory, and staged tracked inputs vs a git ref.
* `git_lineage_audit.py` — read-only per-ref topology, RuntimeEngine/CMake
  presence, ancestry matrix, merge-tree dry runs, main-merge overlap/deletion.
* `scan_pins.py` — stale-pin/host-path scan with `file:line` classification
  (live / analysis evidence / reports) + eboot/text payload host paths.
* `fself_path_probe.py` — three-variant create-fself probe (foreign abs,
  relative, local abs) with eboot/oelf hashes and embedded-path extraction.
* `merge_outcome_probe.py` — merge-tree result audit vs canonical PKG staged
  inputs, pin-test blobs, build-script bug markers, PKG text host paths.

Evidence (`reports/evidence/fix11/agent60/`):

* `git_lineage_baseline.json` (22,117 B)
* `orig_chain_c363.json` (3,304 B, PASS), `orig_chain_5ad.json` (3,978 B),
  `orig_chain_a520.json` (14,510 B)
* `pin_scan_{a520,c363,5ad,main}.json` (195,444 / 192,292 / 94,228 / 37,365 B)
* `fself_path_probe.json` (1,883 B)
* `merge_outcome_probe.json` (14,726 B)
* `c363_test_build_movie_pack_unittest.txt` (5,056 B)
* `SHA256SUMS.txt` (generated over the above + tools)

Report: `reports/helpers/fix11-agent-60.md` (this file).

## Verification

All commands executed on agent-60 (Windows RDP, Python 3.12.10, git 2.56.1):

```powershell
# original chain (c363 PASS; a520/5ad FAIL only on staged-input agreement)
python tools\ps4\fix11\agent60\verify_original_chain.py `
  --candidate-tree C:\dgps4-a60\work\fix11-a60\wt-c363 --git-ref HEAD `
  --extract-root C:\dgps4-a60\work\a60-verify\extract\uroot `
  --uniform-manifest C:\dgps4-a60\work\fix11-a60\prepared_movies_manifest_370f53cf.json `
  --out reports\evidence\fix11\agent60\orig_chain_c363.json
# -> OVERALL PASS; staged 227 = 180 identical + 47 generated .r8 + 0 stale
# (a520: 154/26 stale; 5ad: 179/1 stale; both OVERALL FAIL on that check only)

python tools\ps4\fix11\agent60\git_lineage_audit.py --repo C:\dgps4-a60\repo `
  --main origin/main --target a520f1f1 --refs "35e15dee=tag..." "d8d0a25f=p93_tip" `
  "5ad3c14a=declared_source" "2c594d42=p95_owner_pretip" "a520f1f1=p95_tip" `
  "c3630011=a30_successor" --out reports\evidence\fix11\agent60\git_lineage_baseline.json
# -> main+a520 tree 1f79bf7c, 0 conflicts, overlap 0, preserved 88, deleted 4,
#    merged 2932 files; a520+c363 conflict only .gitattributes

python tools\ps4\fix11\agent60\fself_path_probe.py `
  --toolchain C:\dgps4-a60\work\a60-oo `
  --elf C:\dgps4-a60\work\a60-rebuild\build\bin\drunken_goddess `
  --workdir C:\dgps4-a60\work\fix11-a60\fself-probe `
  --out reports\evidence\fix11\agent60\fself_path_probe.json
# -> A 38ff5b9e 6904240 1 path; B 438d8177 6904208 0 paths; C 323b909d 6904256 1 path; OVERALL PASS

# run separately in the c363 / a520 / 5ad worktrees:
python -m unittest tests.assets.test_build_movie_pack -v
# -> c363 FAILED (failures=4, skipped=2) Ran 10 tests
# -> a520 OK (skipped=2) Ran 10 tests
# -> 5ad  OK (skipped=2) Ran 10 tests

python tools\ps4\fix11\agent60\merge_outcome_probe.py --repo C:\dgps4-a60\repo `
  --extract-root C:\dgps4-a60\work\a60-verify\extract\uroot `
  --out reports\evidence\fix11\agent60\merge_outcome_probe.json `
  --pairs "a520f1f1+c3630011" "2c594d42+c3630011" "origin/main+c3630011" `
          "origin/main+a520f1f1" "origin/main+5ad3c14a" "origin/main+35e15dee"
# -> main+c363 180/180; main+a520 154/180; a520+c363 155/180; 11 text payloads w/ host paths

python tools\ps4\fix11\agent60\scan_pins.py --worktree ...\wt-a520 `
  --extract-root C:\dgps4-a60\work\a60-verify\extract\uroot `
  --out reports\evidence\fix11\agent60\pin_scan_a520.json
# -> eboot 6904240 38ff5b9e host_paths 1 @0x65c1a9; 11 text payload files
```

Tool versions: Python 3.12.10, git 2.56.1.windows.1, OpenOrbis v0.5.4
`create-fself.exe` (2,720,256 B, sha256 recorded in `fself_path_probe.json`).
Reference hashes: canonical ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`;
canonical extracted PKG eboot `38ff5b9e…`; path-free eboot `438d8177…`; oelf
`a4e1caf3…`.

## Handoff / Next steps

For owner agent-5 (`fix11`):

1. **Resolve the 25 `data/gameplay/*.json` truth.** Decide whether the release
   keeps canonical stage values (c363/5ad: `censusSha256 abc96512…`,
   `extractedIndexSha256 6d350bec…`, config sha `6e3e8cdd…`) or the refreshed
   a520 values (`bd61f6a7…` / `1163b513…`, config sha `175e363c…`). The lock and
   materializer must pin whichever set the tree carries and the rebuilt PKG must
   be hashed from that tree. Do not merge `a520+c363` naively and pin canonical
   hashes; `verify_original_chain.py` will report 25 stale.
2. **Update the manifest pin tests** if keeping the uniform720 `370f53cf`
   manifest (`tests/assets/test_build_movie_pack.py:46,94`,
   `tests/runtime/runtime_tests.cpp:77-120`, `verify_live_release_v21_agent51.py:420`
   and docs), or keep the action manifest for source and pass the uniform720
   manifest only via the packaging lock. Otherwise host CTest/unittest fail.
3. **Fix `pkg_report_sha256`** to hash `package-report.json` (not the PKG), and
   update the verifier test expectation; add a regression check that
   `build-info.pkg_report_sha256 == sha256(package-report.json)`.
4. **Use relative create-fself arguments** (`cd "$OUT_DIR"; -in=drunken_goddess.elf
   -out=drunken_goddess.oelf -eboot=drunken_goddess.eboot.bin`) so the published
   eboot is `438d8177…` (oelf `a4e1caf3…`), and assert no `[A-Z]:[/\\]` host path
   in eboot/oelf metadata. agent-23's `d122ac34` already implements 3 and 4.
5. **Publish new pins** (declared source commit sha, eboot/oelf/PKG/report hashes,
   lock sha) in docs — not in owners' reports — and add a successor tag rather
   than re-pointing `ps4-fake-pkg-v2.1` (which is not a descendant of 5ad3c14a).
6. Optional: exclude/sanitize the 11 host-path-bearing analysis/data text
   payloads (F5), notably `analysis/fonts/font_inventory.json` user-profile path.
7. When `agent-5/fix11` is pushed, ping agent-60/agent-50/agent-23; independent
   re-verify command set (run with the owner branch worktree and the owner's new
   PKG extraction):

```powershell
git fetch origin agent-5/fix11:refs/remotes/origin/agent-5/fix11
git worktree add --detach C:\dgps4-a60\work\fix11-a60\wt-owner origin/agent-5/fix11
python tools\ps4\fix11\agent60\git_lineage_audit.py --repo C:\dgps4-a60\repo `
  --main origin/main --refs "origin/agent-5/fix11=owner_fix11" `
  --out reports\evidence\fix11\agent60\git_lineage_owner.json
python tools\ps4\fix11\agent60\verify_original_chain.py `
  --candidate-tree C:\dgps4-a60\work\fix11-a60\wt-owner --git-ref HEAD `
  --extract-root <owner-pkg-uroot> --uniform-manifest <owner-worktree>\analysis\video\prepared_movies_manifest.json `
  --out reports\evidence\fix11\agent60\orig_chain_owner.json
python tools\ps4\fix11\agent60\scan_pins.py --worktree ...\wt-owner `
  --extract-root <owner-pkg-uroot> --out reports\evidence\fix11\agent60\pin_scan_owner.json
python tools\ps4\fix11\agent60\fself_path_probe.py --toolchain <toolchain> `
  --elf <owner-rebuilt-elf> --workdir <tmp> --out reports\evidence\fix11\agent60\fself_probe_owner.json
# plus: clean-tree check, lock/materializer -> 321 extras = 320 inputs + lock?,
# independent clean rebuild from declared commit -> ELF sha, package_full from
# clean archive -> PKG/report hashes, build-info pins, replay reproduce.sh,
# negative controls (missing/wrong-hash input must fail closed).
```

For integrator agent-1: merging `agent-5/fix11` into `main` via merge commit is
conflict-free once the branch is based on `a520`/`c363` (zero overlap with
main's 104 changed files, preserves 88 main-only files, drops only the 4
clean-room files). Main currently lacks RuntimeEngine, p93/p95 reports, the
`analysis/`/`data/` staging allowance in `package_full.py`, and 2 of the 7 GNM
shader sources, so main cannot reproduce any v2.1 artifact until the candidate
lineage is merged. Keep tag `ps4-fake-pkg-v2.1` as-is and publish a successor
tag pointing at the verified fix11 commit (or its merge commit) with refreshed
pins.
