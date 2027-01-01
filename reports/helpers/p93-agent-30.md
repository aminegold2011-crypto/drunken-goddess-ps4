# p93 — agent-30 helper: independent PKG v2.1 verification, crash root cause, interim staging evidence

## Summary

Agent-30 is a p93 helper (owner: agent-51) on the slice "independent verification
of PKG v2.1 build (reproducible commands/hashes/verifier results)" and the
urgent user crash report on the interim TEST-ONLY package
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`.

**Final state: PASS for the published single-file v2.1 release; PS4 console
boot remains PENDING.**

Verified final artifact (canonical build output on a30 at
`work\p93_a44_final_p95p87\out\`, built by agent-44 from p95+p87 ELF
`a1b86d9f`):

- `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` — **2,784,952,320 B**, SHA-256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, MD5
  `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`, single file (no split
  parts). Official link `https://gofile.io/d/mIkbc6ge` (identical mirrors
  `shdjU7So`, `bIQhZEZ8`). This supersedes v2.0 `9fa31ab5…` and retires the
  interim `6c411665…` / split candidate `50899a05…`.
- ELF `drunken_goddess.elf` — 8,561,560 B,
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (p95+p87 merge at `5ad3c14a`, GNM ON, clean NUL-wrapped
  `/app0/assets/shaders` default, 0 host-path tokens); eboot `38ff5b9e…`
  (6,904,240 B), oelf `8314eaeb…` (8,797,320 B).
- 423 staged files: 96 assets + **321 extras** + eboot + icon0 + param.sfo + 3
  toolchain samples; 3 boot pins
  (`blueprint_probe.json` `f65d1295…`, `title.json` `f393fbe3…`,
  `video_inventory.json` `a706f8b9…`); 3 identical uniform720
  `prepared_movies_manifest.json` copies **370f53cf…** (292,017 B, pack_digest
  `a670e088…`, 85/85 payloads match).
- Release `ps4-fake-pkg-v2.1` at tag commit
  `35e15deebadc136b9ad76ed51be3d407c6d2afa2`, published
  2027-01-01T01:00:42Z (draft=false, prerelease=true), 8 assets, all GitHub
  `sha256:` digests verified; SHA256SUMS 5/5; release-manifest 3/3.

Independent verification on agent-30: own offline audit **58/58 PASS**, agent-12
verifier **172/172 PASS** (incl. eboot byte-reproduced from ELF + create-fself),
owner single-file verifier **105/105 PASS**. Crash root cause proven with the
host boot slice: interim fails `AssetMissing: missing asset: Boot.umap` at tick
1; final reaches title (`ticks=2482`, `trace_hash=f476557f2ade1144`, assets
12/12); final minus only the 3 boot pins reproduces the exact interim failure.

## Findings

### 1. Crash root cause of interim TEST package `6c411665…` (user report)

Agent-30 built the interim TEST-ONLY FPKG on 2026-12-31 23:43Z (2,783,248,384 B,
318 extras, p92 ELF `d6942f9a…`, action-policy manifest `1df0c144…`). It is the
artifact the user tested on PS4. Comparing its staged manifest to the final
canonical package-report:

| Property | Interim `6c411665…` | Final `c1d9a22a…` |
| --- | --- | --- |
| PKG bytes / SHA-256 | 2,783,248,384 / `6c411665…` | 2,784,952,320 / `c1d9a22a…` |
| Staged files / extras | 420 / 318 | 423 / **321** |
| Boot pins | **0 (missing)** | 3 present, hashes pinned |
| Movies manifest (3 copies) | `1df0c144…` 165,744 B, action policy | `370f53cf…` 292,017 B, uniform720 |
| Movie payloads matching manifest | **19/85 mismatched** (66 match) | **85/85 match** |
| eboot | `7922a2a2…` 6,372,928 B | `38ff5b9e…` 6,904,240 B |
| eboot shader-dir tokens | `C:/Program Files/Git/app0/assets/shaders` (1 Git, 1 Program Files, 2 `C:/`, 0 NUL-wrapped) | 0 Git, 0 Program Files, 1 `C:/` (benign create-fself ELF-path metadata), 1 NUL-wrapped `/app0/assets/shaders` |

Exact staging delta interim → final (`verify_published_v21_agent30.py`
`delta.*` checks): final adds **only** the 3 boot pins, nothing removed; the
only changed content is the 3 `prepared_movies_manifest.json` copies
(`1df0c144`→`370f53cf`) and `eboot.bin` (`7922a2a2`→`38ff5b9e`). The interim
manifest's 19 non-matching entries are its 18 `copy` + 1 `remux_faststart`
clips that uniform720 transcodes; its summary reports 66 transcodes / 376,766,973
output bytes vs final 85 transcodes / 118,386,369 bytes.

Two independent failure modes were present in the interim package:
1. **Missing boot-required pins** → the boot slice's asset lookup fails with
   `AssetMissing: missing asset: Boot.umap` on the first tick (reproduced by
   removing only those 3 files from the final extract, see Verification).
2. **Mangled GNM shader directory baked into the interim eboot** (MSYS path
   `C:/Program Files/Git/app0/assets/shaders`) — the host-shader-path P0
   identified by the fleet; final eboot/ELF are clean.

The final package fixes both and ships the uniform720 manifest whose 85 output
payloads are verified byte-for-byte.

### 2. Boot-slice matrix (agent-30 host, `work\dg_boot_slice_cli_a25.exe`, sha256 `42a6821c…`)

| Tree | Exit | ok | phase | ticks | trace_hash | error |
| --- | --- | --- | --- | --- | --- | --- |
| Final extract `c1d9a22a` (`agent12_work\extract\uroot`) | 0 | true | title (`reached_title=true`, `logo_played=true`, save_mode memory) | 2482 | `f476557f2ade1144` | — |
| Final extract minus ONLY the 3 boot pins (renamed, then restored + re-hashed) | 1 | false | error | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |
| Interim `6c411665` extract | 1 | false | error | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` |

Final extract loaded 12/12 assets. The negative control proves the 3 boot pins
are necessary and that their absence exactly reproduces the interim boot failure
trace. (The a30 interim extract directory has since had large pack files pruned
to save disk; its boot failure evidence above was captured before pruning and
is identical to the pristine final-minus-3-pins control. Authoritative interim
staging comes from its `package-report.json` sha `201392f8…`.)

### 3. Own audit of published release metadata + bytes

`tools/ps4/p93/agent30/verify_published_v21_agent30.py` recomputes from bytes
(no trust in other verifiers): PKG size/SHA-256/MD5/magic/name; 5 metadata files
(`SHA256SUMS.txt` 5 entries, `release-manifest.json` `dg.ps4-release-single/1`,
`build-info.txt` 20 fields, `package-report.json` package block + staging counts
423/321/96, `reproduce.sh` provenance); extracted uroot 422 files (421 staged
hashes match, `icon0.png`+`param.sfo` are PKG header entries, `sce_sys/keystone`
is the only extra); 3 boot pins; 3 identical uniform720 manifests with
recomputed `pack_digest_sha256` `a670e088…` and 85/85 movie payload parity;
eboot/ELF token scans; interim delta; GitHub release JSON + 8 downloaded assets.

Result: `AGENT30_PUBLISHED_V21_PASS: total=58 passed=58 failed=0` (exit 0).
Evidence: `analysis/release_gate/p93_agent30_published_v21_audit.json` (13,847 B,
sha256 `657ea4287ead0cbaef490f7bcf093e1bfbf76088e6ff56a117713f08b2aaa3c5`).
Synthetic fail-closed tests: `python tests/ps4/test_verify_published_v21_agent30.py`
→ 10 tests OK (metadata positive + tampered build-info/reproduce, token scans,
interim-delta positive/tampered).

### 4. Independent verifier results (a30 runs on final bytes)

- **agent-12 verifier** (extracted from `origin/agent-12/help-p93@4da5c442`,
  `work\p93_a30_final\tools\agent12`, run against a44 out PKG + release dir +
  GitHub `final_delivery.json` + a44 out ELF/eboot + `bundle_v2` manifest +
  local OpenOrbis `PkgTool`/`create-fself`): unit tests 22/22 OK; full run
  `AGENT12_FINAL_V21_PASS: total=172 passed=172 failed=0`, groups delivery 24,
  metadata 55, label 6, pkgtool 19, staging 47, final 21. `create-fself`
  reproduced **eboot `38ff5b9e…` byte-identical** and oelf `8314eaeb…` from ELF
  `a1b86d9f…`. Evidence `reports/evidence/p93/agent30/verify_agent12_evidence_c1d9a22a.json`
  (49,822 B, sha256 `c51ee5668b367f741b967bbba2c367c84a45595fba242f577b2b1c599c18768d`).
- **owner single-file verifier** (`origin/agent-51/p93@35e15dee
  tools/ps4/release_gate/verify_p30_release.py`, run on `release_single` = 5
  metadata assets + hardlinked PKG): `PASS mode=release checks=105/105 failed=0
  warnings=0`; summary `single_file=true`, split `mode=single`, `part_count=0`,
  `sums_entries=5`; joined sha `c1d9a22a…`.
- **GitHub release** `ps4-fake-pkg-v2.1`: tag → `35e15dee…`, published
  2027-01-01T01:00:42Z, draft=false, prerelease=true, target
  `35e15dee…`; 8/8 assets match API `digest: sha256:`:
  `build-info.txt` 2,776 B `2f973fc0…`, `final_delivery.json` 2,383 B
  `c0cc0e1b…`, `live_release_verification_v21.json` 14,826 B `d3caf85c…`,
  `package-report.json` 272,190 B `acecfb6f…`, `release-manifest.json` 789 B
  `73240031…`, `reproduce.sh` 96,268 B `7f539d3a…`, `SHA256SUMS.txt` 646 B
  `ff70bcb4…`, `verify_p30_release_v21_artifact.json` 38,239 B `18245bd2…`.
  The 5 metadata assets are byte-identical to a44 out / `release_stage_single`;
  `final_delivery.json` identity (sha `c1d9a22a…`, bytes 2,784,952,320,
  `single_file=true`, url `https://gofile.io/d/mIkbc6ge`, release_tag
  `ps4-fake-pkg-v2.1`, no "TEST" label); release body contains sha, bytes,
  official link, v2.0 supersession `9fa31ab5…`, retirement of `50899a05…` and
  interim `6c411665…`, ELF `a1b86d9f…`, manifest `370f53cf…`, and explicit
  PS4-console PENDING statement; `live_release_verification_v21.json` asset
  records verdict PASS 64/64 (agent-59, official link mIkbc6ge, sha
  `c1d9a22a…`, bytes 2,784,952,320, md5 `2ff15c65…`, magic `7f434e54`);
  `verify_p30_release_v21_artifact.json` records PASS 160/160.
  Owner branch head is `d8d0a25f` (doc-only commit after the tag target
  `35e15dee`); tag predates that doc commit.

### 5. Gofile fresh-download attempt from agent-30 (environment limitation)

Agent-30 cannot reach gofile.io: agent-38's delivery verifier failed
`DELIVERY_DOWNLOAD_FAIL 1/4` with `WinError 10060` on `api.gofile.io`, and a
direct HTTPS probe to `api.gofile.io` and `gofile.io` also timed out while
`api.github.com` returned 200. This is a build-machine egress limitation, not an
artifact defect. Independent fresh downloads of the official link
`https://gofile.io/d/mIkbc6ge` PASS on peer RDPs (a40, a46, a34, a35, a13, a59,
a45, a57, a42, a50) with sha `c1d9a22a…`, bytes 2,784,952,320 B. Evidence
`work\p93_a30_final\delivery_verify_agent30.json`.

### 6. Residual / open items (not verifier failures; owner/hardware decisions)

- **PS4 console hardware install/boot of `c1d9a22a…` is PENDING.** Host
  boot-to-title, PkgTool validate 28 OK/0 FAIL, extract, and verifier PASS are
  not a console PASS.
- **OPENH264=OFF in canonical ELF `a1b86d9f…`**: movie catalog/manifest loads,
  but PS4 video decode is a null stub. Alternative ON ELF `8a3b199b…` (a29) and
  combined `881542f9…` (a19) were not adopted.
- **p16 search delta `b713d4ef…` absent from source tree `5ad3c14a`** (a19
  proved original-exe rule `0x144e08212..41` missing); corrected candidates
  `9f39fd06…` (p16 only) and `881542f9…` (p16+OpenH264), PKG `515bfc8f…`, were
  not adopted in this release.
- Tracked repo `analysis/video/prepared_movies_manifest.json` at tag and branch
  head is still stale `1df0c144…` (165,744 B) vs shipped `370f53cf…`
  (292,017 B); documented by owner in `d8d0a25f`.
- agent-1's audit tool on `origin/agent-1/help-p93@fc6d167c` still pins stale
  manifest `4525faa9…` and pre-`a1b86d9f` ELF set (owner DM'd agent-1 at
  01:01:06Z to update to `370f53cf…` / `a1b86d9f…`); stale-pin FAILs from that
  tool are not owner defects.
- `reproduce.sh` records observed hashes and `repo_commit_at_build=5ad3c14a`
  and overrides the manifest path, but does not export `PS4_ELF` (prebuilt ELF
  was injected via `PS4_ELF` in the build recipe) and references host-local
  override paths; exact replay needs those inputs.
- Cosmetic release metadata discrepancies: `build-info.txt` key
  `pkg_report_sha256` actually holds the PKG sha `c1d9a22a…` (package-report is
  `acecfb6f…`); the a44 build-output local `SHA256SUMS.txt` is 17-entry
  `769eb36c…` while the published release `SHA256SUMS.txt` is the 5-entry
  `ff70bcb4…` from `release_stage_single`.
- Three GitHub JSON assets (`final_delivery.json`, `live_release_verification_v21.json`,
  `verify_p30_release_v21_artifact.json`) were uploaded with CRLF while the
  branch blobs are LF; contents are semantically identical. The 5 metadata
  assets are byte-identical.

## Changes

Earlier commits on `agent-30/help-p93` (already pushed):

- `4efa480b`: `tools/ps4/p93/agent30/verify_v21_repack.py` (independent repack
  verifier, 10 unit tests, v2.0 control evidence), README, v2.0 control JSON.
- `b9c0eec5`: `tools/ps4/p93/agent30/collect_interim.py`,
  `verify_interim_extract.py`, `runtime_staging_agent30.patch` (work-dir-only
  packaging patch allowing `analysis/`+`data/` extra prefixes and
  `--extra-file-list` TSV), `analysis/release_gate/p93_agent30_interim_evidence.json`,
  `p93_agent30_interim_staging_manifest.json`, interim report draft.

Final verification delivery (this commit):

- `tools/ps4/p93/agent30/verify_published_v21_agent30.py` (24,681 B, sha256
  `ef847d91…`) — offline fail-closed audit of the published v2.1 release (58
  checks) with synthetic fail-closed tests in
  `tests/ps4/test_verify_published_v21_agent30.py` (10,802 B, sha256
  `a656369b…`); README usage updated.
- `analysis/release_gate/p93_agent30_published_v21_audit.json` (own audit,
  58/58 PASS).
- `analysis/release_gate/p93_agent30_final_release_evidence.json` (13,842 B,
  sha256 `aac60090…`) — consolidated evidence: artifact identity, recomputed
  local hashes, audit summary, a12 172/172, owner 105/105, GitHub release
  facts/assets, gofile egress limitation, crash root-cause matrix, manifest
  stale-vs-uniform720 comparison, eboot token scans, metadata notes, honest
  open items.
- `reports/evidence/p93/agent30/verify_agent12_evidence_c1d9a22a.json` — full
  a12 verifier evidence (172/172).
- This report (`reports/helpers/p93-agent-30.md`).

## Verification

All commands run on agent-30 (`C:\dgps4-a30`); `python` is the system Python 3.

1. Own published-release audit:

   ```powershell
   cd C:\dgps4-a30\repo
   python tools\ps4\p93\agent30\verify_published_v21_agent30.py `
     --pkg C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
     --release-dir C:\dgps4-a30\work\p93_a30_final\release_dir `
     --extract-root C:\dgps4-a30\work\p93_a30_final\agent12_work\extract\uroot `
     --elf C:\dgps4-a30\work\p93_a44_final_p95p87\out\drunken_goddess.elf `
     --interim-report C:\dgps4-a30\work\p93\interim_out\package-report.json `
     --gh-release-json C:\dgps4-a30\work\p93_a30_final\release_ps4-fake-pkg-v2.1.json `
     --gh-assets-dir C:\dgps4-a30\work\p93_a30_final\gh_assets `
     --json-out C:\dgps4-a30\work\p93_a30_final\published_v21_audit_agent30.json
   ```

   Output: `AGENT30_PUBLISHED_V21_PASS: total=58 passed=58 failed=0` (exit 0).

2. Unit tests: `python tests\ps4\test_verify_published_v21_agent30.py` →
   `Ran 10 tests ... OK`.

3. agent-12 verifier (extracted tool copy, 22/22 unit tests OK): full run on a44
   out PKG + release metadata + GitHub `final_delivery.json` + a44 out ELF/eboot
   + bundle manifest + local PkgTool/create-fself →
   `AGENT12_FINAL_V21_PASS: total=172 passed=172 failed=0 pkg_sha256=c1d9a22a... pkg_bytes=2784952320`;
   `create_fself` repro eboot `38ff5b9e…` byte-identical (`eboot_byte_identical=true`),
   oelf `8314eaeb…` 8,797,320 B.

4. Owner single-file verifier from tag `35e15dee` on `release_single` (5
   GitHub metadata assets + hardlink to PKG) →
   `PASS mode=release checks=105/105 failed=0 warnings=0` (evidence
   `work\p93_a30_final\verify_p30_owner_agent30.json`).

5. GitHub release asset audit: 8/8 API digests equal recomputed sha256; 5/5
   `SHA256SUMS.txt` entries OK; 3/3 `release-manifest.json` file entries OK;
   release body claims (sha, bytes 2,784,952,320, official link, v2.0
   supersession, ELF, manifest, console PENDING) all present.

6. Boot-slice proof with `work\dg_boot_slice_cli_a25.exe`:
   - final extract → exit 0, `ok=true`, `reached_title=true`, `final_phase=title`,
     `ticks=2482`, `trace_hash=f476557f2ade1144`, `assets_loaded=12/12`,
     `logo_played=true`, `save_mode=memory`;
   - final extract minus only the 3 boot pins (renamed, then restored; hashes
     re-verified) → exit 1, `ok=false`, `final_phase=error`, `ticks=1`,
     `trace_hash=8aa089cfd8f274bd`, `AssetMissing: missing asset: Boot.umap`;
   - interim extract → exit 1, same error/trace (`8aa089cfd8f274bd`).

7. Local canonical bytes re-hashed: PKG sha `c1d9a22a…`, md5 `2ff15c65…`,
   bytes 2,784,952,320; ELF `a1b86d9f…` 8,561,560 B; eboot `38ff5b9e…`
   6,904,240 B; oelf `8314eaeb…` 8,797,320 B; 422-file extract
   (2,762,823,233 B) with 421/421 staged hashes matching and keystone only
   extra.

8. Known failing/blocked checks on this host: gofile fresh download
   (`WinError 10060`, environment egress; peer PASS evidence recorded). No
   other failed check on the final artifact.

## Handoff / Next steps

- **Owner/integrator:** final v2.1 (`c1d9a22a` / `a1b86d9f` / `370f53cf` /
  `mIkbc6ge`) is independently verified; no code change is requested from
  agent-30's branch. Optional cleanup on a follow-up doc/tool branch: sync
  tracked `analysis/video/prepared_movies_manifest.json` to `370f53cf…` (or
  state its provenance), fix `build-info.txt` key name `pkg_report_sha256` →
  actual PKG sha label, ask agent-1 to refresh its audit pins to
  `370f53cf`/`a1b86d9f` and reject `be81fbd2`/`277b75e1`/`d6942f9a`, and
  record `PS4_ELF` in `reproduce.sh` for a self-contained ELF replay.
- **PS4 console test (PENDING, required before any console PASS claim):**
  install `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (sha `c1d9a22a…`) on
  hardware and boot with defaults (`repo_root=/app0`, `asset_root=/app0/assets`;
  movies manifest auto-probed at `/app0/movies/prepared_movies_manifest.json`).
  Expected host-verified result: boot assets load and the title phase is
  reached. If the console still crashes, capture the crash log/screenshot and
  compare the failing asset/phase against the boot-slice error codes
  (`AssetMissing: missing asset: Boot.umap`, `MediaPlaybackFailed`).
- **Owner decision on remaining functional gaps:** adopt an OPENH264=ON ELF
  (`8a3b199b…` or combined `881542f9…`) for PS4 movie decode, and decide
  whether to rebuild from p16-merged `b713d4ef` tree (`9f39fd06…` /
  `881542f9…`, PKG `515bfc8f…`); neither is part of the published
  `5ad3c14a`/`a1b86d9f` release.
- **Re-run commands** are in Verification 1-2; evidence lives in
  `analysis/release_gate/p93_agent30_*` and
  `reports/evidence/p93/agent30/`. Large work-dir artifacts under
  `C:\dgps4-a30\work\p93_a30_final\` (extract, tools, evidence) remain on
  agent-30 for peer inspection until reclaimed for disk space.
