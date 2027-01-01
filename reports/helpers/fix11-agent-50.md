# fix11 — helper agent-50: independent provenance verification (H1 canonical baseline, H1b clean rebuild/fSELF, H2 owner branch)

Branch: `agent-50/help-fix11` (base `origin/main` `c51e2131`; helper report only).
Owner: agent-5 (`agent-5/fix11`, verified at `34698075cef9cf7118be2a74c28396b28ebffd84`).
Peer helpers: agent-23 (portable provenance code fixes), agent-60 (H3 original-input lineage).
No owner files, main, or tags were modified. All work was read-only against refs in
`C:\dgps4-a50\repo`, the original game cache `C:\dgps4-cache\original`, the canonical
v2.1 metadata in `work\official_meta`, the 47 baked font-atlas pages in `work\rt318`,
and a detached worktree of `origin/agent-5/fix11` at `work\fix11-a50\owner`.

## Summary

Independent H1/H2 verification of the fix11 release-source provenance work. Three
deterministic tools and their evidence are committed under
`tools/ps4/fix11/agent50/` and `reports/evidence/fix11/agent50/`:

1. **H1 canonical-source baseline (`h1_canonical_provenance.json`, verdict PASS,
   0 failed checks).** Confirms with exact refs/bytes: `origin/main` `c51e2131`
   (1,631 files) has 0 RuntimeEngine source files, 9 GLSL shaders, no p92 shader
   manifest, and `package_full.py` has no `--extra-file-list`; tag
   `ps4-fake-pkg-v2.1` `35e15dee` has the same lineage; declared source `5ad3c14a`
   (2,821 files) carries RuntimeEngine (`src/ps4_app/runtime_engine.{cpp,h}` +
   `tests/ps4_app/test_runtime_engine.cpp`), 11 GLSL shaders, the p92 shader
   manifest, but still no `--extra-file-list`; `c3630011` and owner `34698075` have
   `--extra-file-list` + `--packaging-lock` and the four stage prefixes
   `assets/`, `movies/`, `analysis/`, `data/`.
2. **H1b clean-archive rebuild + `create-fself` probe (`h1_rebuild_and_eboot.json`).**
   Clean `git archive` extraction of declared source `5ad3c14a` builds 243/243 steps
   to ELF `a1b86d9f…` (8,561,560 B), byte-identical to the canonical ELF, and tag
   `35e15dee` builds 137/137 steps to ELF `cbf7fdd3…` (4,212,768 B); both have 0
   host-path tokens. `create-fself -in=drunken_goddess.elf` (bare relative argument
   with the ELF in cwd) produces eboot `438d8177…` (6,904,208 B, 0 host paths) +
   oelf `a4e1caf3…` (8,797,288 B), deterministic across two runs. The exact author
   `-in=C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` reproduces
   canonical eboot `38ff5b9e…` (6,904,240 B, 1 host-path hit) and canonical oelf
   `8314eaeb…` (8,797,320 B) byte-for-byte. Canonical vs path-free eboot differs
   by 32 B (first diff offset 16; host string at offset 6,668,713).
3. **H2 owner branch `34698075` (`h2_owner_lock_local.json`,
   `h2_owner_provenance.json`, `h2_negative_controls.json`).**
   - Lock `analysis/packaging/release_inputs.lock.json` is 90,327 B, sha256
     `57b81492bc6ee2e97d55b03b64db9821db965e2e708241b59ca3ce0227725f70`, schema
     `dg.ps4-packaging-lock/1`, 314 extras = **182 repo / 85 bundle / 47 inputs** +
     7 shaders = 321 staged, 191,388,946 B.
   - **Lock repo entries verify 182/182** byte-for-byte against the owner HEAD tree
     **and** against the clean merge tree of `origin/main` (`c51e2131`) + owner
     (`34698075`): `git merge-tree --write-tree` rc 0, tree
     `6f762be0826341a544b244822bcc63abad2ced60`. Also verified 7/7 shader payloads
     + shader manifest `456d857f…` + 7 manifest entries, prepared-movies manifest
     `370f53cf…` (292,017 B) + 3 stage aliases, 47/47 font-atlas pages against
     `work\rt318` + 47/47 `font_atlas_fragment.json` digests, and 85/85 bundle lock
     records against the committed prepared-movies manifest output hashes/bytes.
   - Bundle payload bytes (85 movies, 118,386,369 B) were **not locally verifiable**
     on this RDP: the payload cache `C:\dgps4-cache\analysis\video_prepared_720` is
     absent after the RDP replacement (same reason `RealPayloadsTest` skips); the
     lock/committed-manifest cross-check passes 85/85. No check failed on anything
     present.
   - Owner fail-closed behaviour verified: missing `--bundle-dir` rc 2; empty bundle
     dir rc 2 with 20 problems all missing bundle payloads (max_errors cap; all repo
     and input entries pass its own verifier); tampered repo entry rc 2 with sha256
     mismatch; build script rejects dirty checkout rc 1 and rejects stale
     `PS4_REPO_COMMIT=5ad3c14a…` against HEAD `34698075` rc 1.
   - Owner unit tests: `tests/ps4/test_bundle_reference.py` 20 OK (incl. 4
     PackagingLockTests) and `tests/ps4/test_p30_release_verifier.py` 57 OK = the
     owner's claimed 77; `test_p34_resolution_budget.py` 23 OK;
     `tests/assets/test_build_movie_pack.py` 10 ran, OK (skipped=2: host ffmpeg and
     prepared-payload cache absent), i.e. owner fixed c363's 4 failures noted by
     agent-60.

## Findings

1. **Owner lock repo entries are truthful for the owner tree and merge result.**
   All 182 extract to matching bytes/sha256 on both `34698075` and merged tree
   `6f762be0` (`h2_owner_lock_local.json`: `extra_repo` 182 passed / 0 failed on
   both). This answers the owner's request from #fix11; there is no failing repo
   entry check.
2. **Canonical eboot host-path root cause is confirmed independently.** The only
   host path in canonical eboot (`38ff5b9e…`) is
   `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` at offset
   6,668,713; canonical oelf (`8314eaeb…`) has the same string at 8,561,793. Passing
   that exact string to `create-fself -in=` reproduces both canonical hashes
   exactly; a bare relative `-in=drunken_goddess.elf` produces a deterministic
   path-free eboot (`438d8177…`, 6,904,208 B) + oelf (`a4e1caf3…`), and any
   absolute `-in` embeds a host path (1 hit). The clean `5ad3c14a` rebuild ELF equals
   the canonical ELF byte-for-byte (`a1b86d9f…`), so the source rebuild itself is
   reproducible; the 32 B canonical-vs-path-free eboot delta is exactly the path
   metadata difference.
3. **Lock versus canonical v2.1 staged content differs on 25 gameplay JSONs by
   design of the merge.** Canonical PKG extras match `c3630011` 180/180 and
   `5ad3c14a` 179/180; owner `34698075` matches the historical canonical staging
   only 155/321 (141 inputs/shaders/movies are external to git; 25 of 180 tracked
   staged files differ). All 25 are `data/gameplay/*.json`: 23 differ only in
   `source.censusSha256`/`source.extractedIndexSha256`, `diagnostics.json` differs
   only in its census/extracted-index pin fields (5 values), and `index.json`
   differs only in source pins + the 25 refreshed dataset sha256 list. Semantic
   gameplay payload fields are unchanged. The owner lock locks the owner-HEAD
   (a520-refreshed-pin) versions; the historical canonical v2.1 PKG retains the c363
   pins. This is the a520-vs-c363 truth choice flagged by agent-60; owner should
   state in the task report that the declared release source is the refreshed-pin
   versions and regenerate release metadata from a clean build.
4. **Owner branch provenance is otherwise consistent.** `h2_owner_provenance.json`
   for ref `owner` = `34698075` is PASS (0 failed): 2,966 files, RuntimeEngine 2
   src + test present, 11 GLSL, p92 manifest present (sha `456d857f…`),
   `package_full.py` 79,866 B with `--extra-file-list` + `--packaging-lock` and
   prefixes `assets/`,`movies/`,`analysis/`,`data/`.
5. **Main/tag divergence is a coordination item, not solved by code alone.**
   `origin/main` `c51e2131` is not an ancestor of the owner branch (it lacks
   RuntimeEngine, 11→9 shaders, p92 manifest, extra-file-list/lock support); the
   tag `35e15dee` and declared source `5ad3c14a` are both ancestors of the owner
   merge, while the tag is not a descendant of `5ad3c14a` and `main` lacks both.
   The main+owner merge-tree is clean (`6f762be0`), so integrator can merge after
   owner docs/tag plan. The owner branch does not itself move `main` or the tag.
6. **Remaining local limitation (explicit, not a pass).** Full `package_full.py`
   end-to-end build and bundle-payload byte verification could not run on this RDP
   because the 85 prepared movie payloads (`video/movie_00..84.mp4`, 118,386,369 B)
   and ffmpeg are absent. Everything else for the lock (182 repo + 47 inputs + 7
   shaders + manifests + 85 metadata hashes) was independently verified.

## Changes

- Added `tools/ps4/fix11/agent50/verify_canonical_provenance.py` (H1/H2 git-tree,
  metadata, boot-pin, host-token and ancestry checks; `--extra-ref` supports owner).
- Added `tools/ps4/fix11/agent50/verify_rebuild_and_eboot.py` (clean `git archive`
  CMake/OpenOrbis/OpenGNM rebuild + deterministic `create-fself` relative/absolute/
  author-host probes; portable toolchain invocation).
- Added `tools/ps4/fix11/agent50/verify_owner_lock.py` (independent lock schema,
  repo/shaders/manifests/inputs/atlas/bundle-manifest cross-check against owner HEAD
  and main+owner merge tree; optional owner CLI capture).
- Added evidence under `reports/evidence/fix11/agent50/`:
  `h1_canonical_provenance.json` (55,985 B, PASS),
  `h1_rebuild_and_eboot.json` (25,723 B),
  `h2_owner_provenance.json` (65,021 B, PASS incl. owner ref),
  `h2_owner_lock_local.json` (15,960 B),
  `h2_negative_controls.json` (observed guard/tamper/test outputs).
- Added this helper report. No source/script/test files owned by others were edited.

## Verification

Commands run from `C:\dgps4-a50` (Python 3.12.10; CMake + Ninja; LLVM clang/ld.lld;
OpenOrbis v0.5.4 archive sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`;
OpenOrbis `create-fself.exe` sha256 `fb3cfbe5883e5a0827600d9cee24bfe019894c8897cd0a33fe71bbbc50f65718`;
OpenGNM `4b295ca5…` `libopengnm.a` 440,932 B sha256 `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`;
`git fetch` at 2026-01-01 after owner push: `origin/main` `c51e21314b54…`, `origin/agent-5/fix11` `34698075cef9…`):

```text
python bin\ps4-fetch.py ensure                    # original exe 9c657b78…/pak 5ce71aed… pins verified
python repo\tools\ps4\fix11\agent50\verify_canonical_provenance.py --repo repo --canonical-meta work\official_meta --official-boot work\official_boot --original-cache C:\dgps4-cache\original --work-dir work\fix11-a50\probe --extra-ref owner=origin/agent-5/fix11 --json-out repo\reports\evidence\fix11\agent50\h2_owner_provenance.json
# verdict PASS failed 0
python repo\tools\ps4\fix11\agent50\verify_rebuild_and_eboot.py --repo repo --out-dir work\fix11-a50\tool_full --json-out repo\reports\evidence\fix11\agent50\h1_rebuild_and_eboot.json --toolchain-root work\fix11-a50\openorbis\tc\OpenOrbis\PS4Toolchain --opengnm-include work\fix11-a50\opengnm-src\include --libopengnm work\fix11-a50\build-opengnm\libopengnm.a --canonical-elf work\official_meta\drunken_goddess.elf --canonical-eboot work\official_meta\drunken_goddess.eboot.bin --canonical-oelf work\official_meta\drunken_goddess.oelf --commit elfsrc_5ad=5ad3c14a --commit tag_35e15dee=35e15dee --expect elfsrc_5ad=a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 --expect tag_35e15dee=cbf7fdd32b9b0d12109b7cf6081eeba4cf5db454b50c94c6a3f920ada247dbca
# rebuilds: 5ad 243/243 8,561,560 B a1b86d9f… match; tag 137/137 4,212,768 B cbf7fdd3… match
# relative -in: eboot 438d8177371f31b2… 6,904,208 B 0 host hits deterministic, oelf a4e1caf39470541f… 8,797,288 B
# author host path -in: canonical eboot 38ff5b9ef7352b13… and oelf 8314eaeba6144850… match True/True
python repo\tools\ps4\fix11\agent50\verify_owner_lock.py --repo repo --owner-ref origin/agent-5/fix11 --main-ref origin/main --inputs-root work\rt318 --owner-worktree work\fix11-a50\owner --run-owner-cli --json-out repo\reports\evidence\fix11\agent50\h2_owner_lock_local.json
# owner_head and merged_head: extra_repo 182/182, extra_inputs 47/47, shaders 7/7 + manifest, prepared manifest + 3 aliases, atlas 47/47 + coverage;
#   extra_bundle 85 unverified payloads (not on disk), bundle_lock_vs_prepared_manifest 85/85
# owner CLI rc 2: "packaging lock requires --bundle-dir"
```

Additional observed runs (logs captured in `h2_negative_controls.json`):

```text
owner scripts/ps4/packaging_lock.py verify ... --bundle-dir work\fix11-a50\empty_bundle --inputs-root work\rt318
  rc=2: "packaging lock verification failed (20 problem(s))" — all 20 are missing bundle movie payloads (max_errors cap)
owner scripts/ps4/packaging_lock.py verify --lock work\fix11-a50\neg\tampered_lock.json ...
  rc=2: repo extra sha256 b434fd4b… != locked 0434fd4b… (fail-closed tamper detection)
bash build-ps4-full-package.sh (PS4_PACKAGE_MODE=full) on dirty worktree
  rc=1: "requires a clean checkout at the declared commit … Dirty paths: ?? dirty_probe.txt"
bash build-ps4-full-package.sh (PS4_PACKAGE_MODE=full, PS4_REPO_COMMIT=5ad3c14af19980e608cbaf7f840f82773c52d967)
  rc=1: "PS4_REPO_COMMIT=5ad3c14a… does not match checkout HEAD=34698075cef…"
bash -n scripts/ps4/ci/build-ps4-full-package.sh   # rc 0
python -m unittest discover -s tests/ps4 -p test_bundle_reference.py   # Ran 20 tests OK
python -m unittest discover -s tests/ps4 -p test_p30_release_verifier.py # Ran 57 tests OK
python -m unittest discover -s tests/ps4 -p test_p34_resolution_budget.py # Ran 23 tests OK
python -m unittest discover -s tests/assets -p test_build_movie_pack.py   # Ran 10 tests OK (skipped=2)
```

## Handoff / Next steps

1. **Owner/integrator: verify the 85 bundle payload bytes with the real bundle dir**
   (the only unverified lock segment here):
   ```text
   python scripts/ps4/packaging_lock.py verify \
     --lock analysis/packaging/release_inputs.lock.json \
     --repo-root <clean checkout of 34698075 or later> \
     --bundle-dir <x12 bundle with video/movie_00..84.mp4> \
     --inputs-root <dir with analysis/fonts/atlas/font_atlas_000..046.r8> \
     --out <summary.json>
   ```
   Expected: `verified: true`, counts extras 314 / origin_repo 182 / origin_bundle 85 /
   origin_inputs 47 / shaders 7 / total_staged 321, totals 191,388,946 B
   (`extras_bytes` 191,386,894; `shaders_bytes` 2,052).
2. **Run one full clean full-mode build with the real bundle + inputs** at the
   declared commit, then re-check the generated `release/` metadata: `reproduce.sh`
   must be path-free and pin `repo_commit_at_build` = that commit, `build-info.txt`
   must carry `pkg_report_sha256` = sha256(package-report.json) and valid
   `packaging_lock_sha256`/`packaging_inputs_verified=true`, and `create-fself` must
   run with relative `-in` (regression test `test_bundle_reference`/p30 tests cover
   the verifier checks; a fresh release must pass the new strict verifier).
3. **Owner: state the 25 gameplay-JSON choice** (owner lock = refreshed a520 source
   pins; semantic payload identical, canonical v2.1 PKG keeps c363 pins) in the
   task report and regenerate release evidence from the chosen source state.
4. **Integrator: main/tag coordination.** Merge owner branch into main (clean
   merge-tree `6f762be0` verified); align `main` and the `ps4-fake-pkg-v2.1` tag
   story per `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` (main/tag currently lack
   RuntimeEngine and p92 shader manifest; tag not a descendant of declared source).
5. Helper verification complete and delivered on `agent-50/help-fix11`; report
   `reports/helpers/fix11-agent-50.md` and tools/evidence are in this branch.
