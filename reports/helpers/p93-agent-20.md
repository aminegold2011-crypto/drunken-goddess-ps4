# p93 — Agent-20 helper (P93-30): independent clean-worktree rebuild and verification of the p95 successor candidate

## Summary

Agent-20 served as a p93 helper on row P93-30 ("Active board helper"). The
published p93 v2.1 package (`c1d9a22a…`, ELF `a1b86d9f…`) is valid but carries two
tracked residual gaps: OpenH264 is OFF and the p16 `search_native_rules` source
delta is absent from the build commit. I chose a non-duplicative, high-value
helper job: take the committed p95 successor source
(`origin/agent-30/help-p95` @ `327885d2`), rebuild it **independently from a
clean git worktree**, rebuild OpenH264 for Orbis from source, package a
single-file v2.1 full PKG, and verify it against the original game and against
the documented interim crash (`6c411665`) and negative controls.

Result: **PASS (host-side), unpublished candidate; PS4 console PENDING.**

- Independent ELF `881542f9…` (9,092,056 B), byte-identical to agent-30/agent-19.
- D2 full-package build: PKG `bd6198e5…` (2,785,411,072 B), eboot `d2c4e5d8…`,
  oelf `0eb12e27…`; 423 staged files / 321 extras (191,388,946 B), **423/423
  staging entries identical to agent-30's package-report**, and ELF/eboot
  identical. PKG hash differs from agent-30's `284a21a2…` only because
  `create-gp4` writes the wall-clock `<volume_ts>` (proven below).
- p30 owner verifier: **PASS 160/160** (FAIL 159/160 in the D1 control where
  `MSYS_NO_PATHCONV=1` leaked into `reproduce.sh` and recorded
  `repo_commit_at_build='unknown'`; fixed in D2, repo commit `327885d2…`).
- Independent successor audit (agent-30's `verify_successor_a30.py` run on my
  artifacts): **PASS 20/20**, failed_checks `[]`.
- PkgTool: validate **28 OK / 0 FAIL** (Hash 25, Limit 1, Signature 2);
  extract **421/421 matched**, 0 mismatches, 422 uroot files.
- Host boot-slice: successor reaches title, **ticks=2482**, trace
  **`f476557f2ade1144`**, assets 12/12, logo_played=true, rc 0. Final minus the
  3 boot pins (`negctl_c`) and the real interim `6c411665` extract both fail
  with `AssetMissing: missing asset: Boot.umap`, **ticks=1**, trace
  **`8aa089cfd8f274bd`**, rc 1.
- Original-game comparison: PASS. Original exe `9c657b78…` + 10 U10 byte
  anchors; all **85/85** movie payloads read directly from the original `.pak`
  (484,012,981 B) hash to `video_inventory.json`; prepared manifest `370f53cf…`
  inputs 85/85 match original bytes and outputs 85/85 match the rebuilt extract;
  3 boot pins exact.

## Findings

1. **`327885d2` closes the clean-checkout fail-open.** The clean worktree
   packages 321 extras and all 3 boot pins with `PS4_PACKAGE_MODE=full`; a30's
   committed `package_full.py --extra-file-list` + analysis/data prefixes work
   without ad-hoc patches (agent-22 showed `5ad3c14a` silently drops extras and
   yields a green-28/0 crash-class PKG). In-tree
   `prepared_movies_manifest.json` is `370f53cf…` (292,017 B), not the stale
   `1df0c144…` carried by `main`/the published tag tree.
2. **OpenH264 v2.6.0 (`652bdb77`) Orbis build is reproducible.** Tarball
   60,304,787 B sha256 `7a060916…`; `libdg_openh264.a` 680,894 B sha256
   `b6b52ad1…` = agent-19/agent-30. The enabled ELF contains
   `OpenH264 v2.6.0`, `WelsCreateDecoder` ×2, the decode-hook symbols, and only
   one clean NUL-wrapped `/app0/assets/shaders` token at file offset 5935621
   (0 host-token hits). `libopengnm.a` is `fd82adff…` (440,932 B).
3. **PKG sha256 is not deterministic; payload is.** `create-gp4` embeds local
   time in `pkg.gp4`. Fresh recheck: `out_artifacts/pkg.gp4` (`04:29:49`, sha
   `d5ff08ea…`) vs `evidence_d/pkg.gp4` (`04:35:07`, sha `fc5ced4f…`) differ in
   exactly 4 bytes (offsets 271, 272, 274, 275), all inside `<volume_ts>`, and
   are identical after masking. D2's recorded `pkg.gp4` is `a08f8625…`, 53,818 B.
   D2 packages the same 423 files as a30 but has a different PKG sha256.
4. **`eboot.bin` depends on the `create-fself -in` path.** Only the declared
   `D:/dg30_p95_successor/out/drunken_goddess.elf` path reproduces a30's eboot
   `d2c4e5d8…`/oelf `0eb12e27…`; the C: build produced different self bytes
   (`7b44212b…` / `f348caf9…`). Those C-path files are **not** the final
   artifacts and are not cited as such.
5. **Exported `MSYS_NO_PATHCONV=1` breaks commit recording (fail-closed).**
   With caller-wide `MSYS_NO_PATHCONV=1`/`MSYS2_ARG_CONV_EXCL='*'`, the build
   script's git lookup records `repo_commit_at_build='unknown'`, and
   `verify_p30_release.py` fails `reproduce.repo_commit_recorded` (D1: 159/160).
   Removing the override at only the tool invocation gives D2: 160/160.
6. **Local metadata limitations.** `build-info.txt` says
   `openorbis_version=unknown` / `openorbis_sha256=unknown` because my local
   OpenOrbis copy lacks the CI metadata marker (a30 recorded v0.5.4 /
   `3c7cd5bb…`). The `pkg_report_sha256` key actually carries the PKG sha256
   (also flagged by agent-1/agent-56). `reproduce.sh` embeds host paths
   (`C:/dgps4-a20/work/succ/...`), so it is replayable on this RDP, not
   self-contained in a fresh checkout.
7. **Scope limits of the successor.** Per agent-5/agent-33/agent-55, the PS4
   app still has 0 VideoService preload/play call sites and the OpenH264 hook
   does not handle AAC (84/85 prepared movies are AAC); `search_native_rules`
   (U11/U18/U19) is not linked. OpenH264=ON closes the ELF capability gap, not
   end-to-end PS4 movie playback. This candidate is **not merged, tagged, or
   published**.

## Changes

Branch `agent-20/help-p93`, report + evidence + helper tools only (no production
source changes):

- `reports/helpers/p93-agent-20.md` — this report.
- `reports/evidence/p93/agent20/` — `agent20_summary.json` (index/metadata),
  `build_variation_recheck.json`, `p30_verify_final.json`,
  `successor_audit_final.json`, `orig_compare_final.json`,
  `orig_compare_recheck.json`, `elf_token_scan_final.json`,
  `elf_token_scan_recheck.json`, `boot_slice_recheck.txt`,
  `pkg_build_final.log`, 3 unit-test logs, `a19_u10_probe.json`, and exact
  copies of D2 release metadata (`release_final_*`).
- `tools/ps4/p93/agent20/` — replay recipes and audit tools used:
  `build_openh264_orbis.sh`, `build_successor_elf.sh`,
  `prepare_successor_inputs.py`, `run_full_pkg_build_final.sh`,
  `run_full_pkg_build_d1_with_overrides.sh`, `orig_compare_local.py`,
  `elf_token_scan_agent19.py`, `verify_successor_a30.py`, `dl_bundle_packs.py`.
  These scripts contain this RDP's work paths and are evidence/replay aids, not
  portable CI.

## Verification

### Build-season runs (same RDP, 2027-01-01 ~04:20–04:45Z; artifacts `D:` not restored after restart)

```text
python bin\ps4-fetch.py ensure                                   # original UE5 core cache; original-ue5-core.zip sha256 221beba2…
bash work/succ/build_oh264.sh                                    # OpenH264 Orbis lib b6b52ad1…
bash work/succ/build_elf_succ.sh                                 # 243 targets, OpenH264 ON, GNM ON; ELF 881542f9… 9,092,056 B
python work/succ/prepare_succ.py                                 # 313 extras TSV, bundle_ready, 7 shaders
bash work/succ/run_pkg_build_d2.sh                               # D2 full PKG bd6198e5… 2,785,411,072 B
```

- `verify_p30_release.py` (release/single-file staged, exact D2 files):
  `PASS 160/160`, failed 0, errors `[]`, warnings `[]`; expected PKG sha
  `bd6198e5…`, bytes 2,785,411,072.
- `verify_successor_a30.py`: `PASS 20/20`; checks include `uroot_422_files`,
  `three_boot_pins_exact`, `three_manifests_370f53cf_292017`,
  `seven_shaders_exact`, `extra_total_321`, `tsv_313_extras_hash_exact`,
  `video_inventory_85_matched`, `movies_85_outputs_verified`,
  `movies_pack_digest_a670e088`, `elf_scan_pass`, `eboot_scan_pass`,
  `release_pkg_matches_manifest`, interim/negctl signatures,
  `boot_successor_reaches_title`.
- PkgTool on D2: validate 28 OK / 0 FAIL, listentries 14, extract 422 files,
  421/421 matched, mismatches `[]`. Bundle manifest `e74af7a2…`, 10 packs /
  2,681 pack entries / 85 loose entries, 2,563,189,791 B total, reference
  `bundle-uniform720-v2`.
- Unit tests: `test_bundle_reference` 16 OK, `test_p30_release_verifier` 50 OK,
  `test_release_split` 17 OK (83/83).
- `orig_compare_local.py` on D2 extract: `all_ok=true`; exe 151,393,064 B
  `9c657b78…`; containers `.pak` 592,471,391 B `5ce71aed…`, `.ucas`
  390,163,568 B `03a5b87e…`, `.utoc` 849,459 B `6a4290fe…`; original exe U10
  anchors ok; 85/85 movie payloads (484,012,981 B) match inventory; manifest
  `370f53cf…` inputs 85/85 and extract outputs 170/170 movie copies; 3 pins ok.
- ELF token scan: PASS; bytes 9,092,056, sha `881542f9…`, checks all true,
  clean shader offsets `[5935621]`, `host_token_hits={}`.

### Delivery-season fresh rechecks (this session, after free-limit restart)

- `python bin\ps4-fetch.py ensure` re-fetched `C:\dgps4-cache\original`
  (107 files, rc 0; log `fetch_original_recheck.log`). Original cache now
  present; originals were not committed.
- Restored ELF re-hashed: `out/drunken_goddess.elf` 9,092,056 B
  `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d`.
  `elf_token_scan_agent19.py` rerun -> `PASS`, `elf_token_scan_recheck.json`
  identical to final except input path.
- D2 vs agent-30 `package-report` fresh compare (`build_variation_recheck.json`):
  423/423 staged entries equal; extras equal 321 / 191,388,946 B; ELF and
  eboot equal; PKG sha differs (`284a21a2…` vs `bd6198e5…`) at equal bytes.
- Restored `release_final` SHA256SUMS entries: `package-report.json`
  `dc98af8a…` OK, `build-info.txt` `88a19656…` OK, `reproduce.sh` `2834ee1d…`
  OK, `release-manifest.json` `37b6bd77…` OK; PKG entry not present on restored
  disk (reported MISSING, not claimed OK). Reproduce header confirms
  `repo_commit_at_build='327885d25d1b2cb16d2cc2852abacc0d2c242a04'`,
  `PS4_PACKAGE_MODE='full'`, `PS4_SPLIT_RELEASE='0'`.
- `orig_compare_local.py` rerun against the restored partial extract (418 files,
  521,538,549 B): `all_ok=true`, semantically identical to final JSON ignoring
  `extract_dir`; 85/85 original pak payloads, 170/170 movie copies, 3/3 pins.
- Fresh host boot-slice (`dg_boot_slice_cli.exe` sha `e4a50549…`,
  `--no-write-outputs --replay-boot-flow`, `boot_slice_recheck.txt`):
  - successor extract: rc 0, ok=true, reached_title=true, ticks=2482, trace
    `f476557f2ade1144`, assets 12/12, logo_played=true;
  - `negctl_c` (final minus 3 boot pins): rc 1, ticks=1, trace
    `8aa089cfd8f274bd`, `AssetMissing: missing asset: Boot.umap`;
  - `interim_src/uroot` (real interim 6c411665 extract, 415 files, manifest
    `1df0c144…`, 165,744 B, 3 pins missing): rc 1, same error/ticks/trace.
- Tool versions on this RDP: clang 20.1.8, cmake 3.31.6, ninja 1.13.2,
  Python 3.12.10.

### Evidence retention caveat

The fresh RDP did not restore `D:`; the D2 PKG bytes (`bd6198e5…`), D2
eboot/oelf files, full 422-file extract, and interim zip are gone from local
disk. What survives and was re-verified fresh: ELF `881542f9…`, all JSON/log
metadata, release metadata copies, 418-file successor extract, 415-file interim
extract, and `negctl_c`. Hashes of non-restored D2 files are cited from the
build-season records in this evidence bundle, not re-hashed in this session.

## Handoff / Next steps

- Owner a51 / a2 decision required: the successor candidate is built and
  host-verified but **not published**. If adopting it, push/merge `327885d2`
  lineage, rebuild from a clean committed worktree at a declared path, re-pin a
  new release tag/verifier, replace stale in-tree manifest `1df0c144` and add
  the 47 atlas pages/shaders/movies staging inputs to committed sources, then
  rerun p30 + successor audit + boot slice on the new PKG.
- **PS4 console boot of both published v2.1 (`c1d9a22a`) and this candidate
  remains PENDING** (0 hardware evidence). The user-reported crash fix is proven
  only at host boot-slice level plus independent peers' console-track work.
- Movie playback is still not end-to-end on PS4 even with OpenH264 linked:
  wire `VideoService` preload/play in the PS4 entry and add AAC handling (or
  document as explicit residual), and decide whether `search_native_rules` is
  meant to be linked.
- Make `pkg.gp4` `<volume_ts>` deterministic (`SOURCE_DATE_EPOCH` or pinned
  timestamp) and make `reproduce.sh` independent of build host path / clean
  `MSYS_NO_PATHCONV` leaking; populate OpenOrbis CI metadata so build-info is
  complete.
- Board: after this helper-done, take next open/helper/parity task via
  `python bin\fleet-board.py next --agent 20 --json`.
