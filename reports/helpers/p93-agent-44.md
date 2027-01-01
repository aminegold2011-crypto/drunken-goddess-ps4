# p93 — agent-44 helper: canonical v2.1 PKG build/verification, runtime-entry pins, reproduce.sh metadata fix

## Summary

Agent-44 (helper on p93, branch `agent-44/help-p93`) built, audited and verified the
owner-declared canonical final v2.1 single-file PS4 fake-PKG on `agent-30`, using the
canonical fixed-ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
(8,561,560 B; p95+p87, source commit `5ad3c14af19980e608cbaf7f840f82773c52d967`, per
owner a51 canonical decision 00:29Z). The PKG is at:

```
agent-30:C:/dgps4-a30/work/p93_a44_final_p95p87/out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
bytes  : 2,784,952,320
sha256 : c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
magic  : 7f434e54
```

Deliverables from this helper:

- A standalone runtime-entry/package verifier + unit tests:
  `tools/ps4/p93/agent44/verify_runtime_entry_p93_agent44.py` (44,029 B) and
  `test_verify_runtime_entry_p93_agent44.py` (13 tests). It was run on the built
  `out` + `uroot` + `stage` on a30: **139/139 PASS**, and against the p20 evidence
  tree: **21/21 PASS**.
- Independent host closure on the extracted uroot: `agent15_closure.exe` **50/50 PASS**
  (`closure_a44.json`).
- Fixed `reproduce.sh` metadata (`repo_commit_at_build=5ad3c14a...`) and regenerated
  `SHA256SUMS.txt` without changing the PKG bytes.
- Evidence committed under `reports/evidence/p93/agent44/`.

The 3 boot-file / host-shader-path crash class observed in the interim TEST package
`6c411665` is absent in this PKG (3 boot files pinned, 321 extras, uniform720 manifest
`370f53cf`, clean ELF token). All evidence is **host-only**: console/PS4 boot and crash
fix confirmation remains **PENDING** on real hardware.

## Findings

### 1. Canonical artifact identity (verified on a30)

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| `drunken_goddess.elf` | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| `drunken_goddess.eboot.bin` | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| `drunken_goddess.oelf` | 8,797,320 | `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| `build-info.txt` | 2,776 | `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` |
| `package-report.json` | 272,190 | `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51` |
| `pkg.gp4` | 53,818 | `5a7e923507cb4799c9a8440f97db4d27e5d89d3f055f06bd983522cb0e54e8b8` |
| `reproduce.sh` (after fix) | 96,268 | `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c` |
| `SHA256SUMS.txt` (after fix) | 1,664 | `b7e43bc2a00d32f13294652047dc7ff3c8737d020259b74c53f72c40626d1eec` |

`build-info.txt`: `packaging=ok`, `split_release=0`, `extra_file_count=321`,
`extra_file_list_count=313`, `prepared_movies_manifest_sha256=370f53cf...`,
`extra_asset_file_count=321`, `extra_asset_total_bytes=191,388,946`,
`report_status=ok`, `pkg_validate 28 OK / 0 FAIL {Hash:25, Limit:1, Signature:2}`,
`pkg_extract 421/421`, `pkg_listentries 14`, bundle 10 packs / 2,681 entries / 85
loose, `bundle_total_bytes=2,563,189,791`, budget headroom 121,164,769,
`compliant=true`, reference label `bundle-uniform720-v2`, bundle manifest
`e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`.

Extracted `uroot` (422 files): `analysis=184`, `assets=104`, `data=43`,
`eboot.bin=1`, `movies=86`, `sce_module=2`, `sce_sys=2`.

- Boot pins exact:
  `analysis/gameplay/blueprint_probe.json` 119,926 B
  `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`;
  `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
  `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`;
  `analysis/video/video_inventory.json` 491,557 B
  `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
- Three identical manifest copies (`assets/`, `analysis/video/`, `movies/`
  `prepared_movies_manifest.json`): 292,017 B,
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (no stale
  `1df0c144` copy). Recomputed `pack_digest`:
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
  All 85 movie payloads match in both `movies/` and `assets/video/`.
- 7 GNM shaders match pins (set manifest `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`):
  `clear.frag.sb` `be391a2b...`, `dg_2d.frag.sb` `411de9fa...`,
  `dg_2d.vert.sb` `7a93aa8f...`, `dg_scene3d.frag.sb` `3bde9545...`,
  `dg_scene3d.vert.sb` `78423400...`, `tri_static.frag.sb` `a85b5ac8...`,
  `tri_static.vert.sb` `dbc2c7f4...`; 47 font atlas pages.
- `param.sfo` 504 B sha `f8b6ad25...`: `TITLE=Drunken Goddess Reflux`,
  `TITLE_ID=DGOD00001`, `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`,
  `VERSION=1.00`, no TEST label / launch args; `param.sfo` and `icon0.png` are not
  leaked into `uroot`.
- ELF scan: `e_type=3`, `e_machine=62`; 0 hits for `C:/`, `C:\`, `D:/`,
  `Program Files`, `\Users\`; exactly 1 NUL-wrapped `/app0/assets/shaders`; 1
  `DG_PS4_SHADER_DIR` reference.
- eboot: magic `4f153d1d`, 0 `Program Files` tokens, 1 clean shader token; the only
  `C:/` string is the `create-fself -in` metadata path
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`. ELF→SELF proof:
  2 full `PT_LOAD` segments (5,001,232 B + 1,491,400 B) and the rodata block of the
  third (17,496 B region, 4/5 blocks) are byte-identical inside the SELF
  (6,492,632 matched bytes, ratio 0.7583; delta −1728 / −1440).

### 2. Crash-fix linkage (host evidence only)

The interim TEST PKG `6c411665` (2,783,248,384 B, 318 extras) was missing the 3
boot-required files, used stale manifest `1df0c144`, old ELF `d6942f9a`, a compile-time
host shader path `C:/Program Files/Git/app0/assets/shaders`, and a TEST label. The
canonical build contains all 3 boot pins, 321 extras (313 list + 8 others), three
`370f53cf` manifests, ELF `a1b86d9f` with one clean `/app0/assets/shaders`, and no TEST
identity. `agent15_closure.exe` on the extracted uroot: boot reaches `title` at 2,482
ticks (`boot_slice_ok=true`, `boot_reached_title=true`), 2,681 asset entries, 85
movies, 100 audio cues, 8 transition stages ok (title/menu/bar/search/result/pause/
settings/save_load), gameplay trace hash `18ab32864d7c9869`, search result `win`,
`last_error` empty (50/50 checks). Agent a46 independently executed `dg_boot_slice_cli`
on this uroot (reached title, 2,482 ticks, assets 12/12) and the negative control
(same uroot minus only the 3 boot files → `exit 1`, `AssetMissing: missing asset:
Boot.umap`, 0/12 assets), confirming the 3 files are load-bearing in this exact tree.
This proves the fix at host/runtime-closure level, not on console.

### 3. Provenance caveats (truthful limits of this build)

- The ELF `a1b86d9f` was supplied prebuilt from `origin/agent-1/help-p95@5ad3c14a`
  (owner a51 canonical declaration 00:29Z; a6 source audit 39/39; a18 confirmed p87
  markers in the ELF). This helper did not compile the ELF.
- The packaging tree (`.../p93_a44_final_p95p87/tree`) is agent-59's prepared p93 tree
  based on `a8fc9f2a` with local packaging changes (`PS4_EXTRA_FILE_LIST`/build-info
  provenance fields) plus my `PS4_REPO_COMMIT` override; it is not byte-identical to
  `5ad3c14a` and does **not** contain p87/p95 source (`p87_agent43`, `get_reroll_cost`,
  `p20_trace_tool`, `refresh_recovered_level_state` are 0 files in the tree). This
  matches agent-18's independent caveat (tree base `a8fc9f2a`, ELF injected prebuilt).
- `reproduce.sh` records `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967`
  as the declared ELF source commit; the exact packaging-script diff used for this
  build is committed as evidence (`build-ps4-full-package.5ad3c14a_to_tree.patch`,
  3,092 B) so the build can be replayed, but a clean from-source PKG rebuild from a
  single commit was not performed (see Next steps).

### 4. `reproduce.sh` metadata defect fixed (PKG bytes unchanged)

The original `out/reproduce.sh` (96,235 B, sha
`b4e44eb0e1b133184a1d559965fd0289ffacd5f14693169cf9781e8181f4797a`) contained
`# repo_commit_at_build='unknown'` because the build tree's `.git` pointed to a missing
worktree (`gitdir: C:/dgps4-a30/repo/.git/worktrees/pkgtree`). Fix on a30:

1. Patched the build tree `scripts/ps4/ci/build-ps4-full-package.sh` to honor
   `PS4_REPO_COMMIT`: documented env var in header; added
   `REPO_COMMIT="${PS4_REPO_COMMIT:-$(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || printf 'unknown')}"`;
   `--repo-commit "$REPO_COMMIT"` in `REPRO_ARGS`.
2. Determinism proof: reran the tree's `scripts/ps4/ci/write_reproduce.py` with the
   original generated args + `--repo-commit unknown` and `--generated-utc
   2027-01-01T00:31:31Z`; output was **byte-identical** to the original `reproduce.sh`
   (96,235 B, sha `b4e44eb0...`).
3. Regenerated only `out/reproduce.sh` with `--repo-commit
   5ad3c14af19980e608cbaf7f840f82773c52d967`: 96,268 B (+33 B = 40-hex minus
   `unknown`), sha `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`,
   line 12 `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`;
   `bash -n` exit 0.
4. Regenerated `out/SHA256SUMS.txt` with the build script's `sha256sum` loop (sorted
   C-locale names, all top-level files except `SHA256SUMS.txt`/dotfiles): 19 entries
   (original 16 + `agent6_stage_audit.json` + `agent6_extract_audit.json` added by
   agent-6), 1,664 B, sha `b7e43bc2a00d32f13294652047dc7ff3c8737d020259b74c53f72c40626d1eec`;
   PKG line remains `c1d9a22a...`.
5. PKG, ELF, eboot, build-info, package-report, pkg.gp4 were **not modified**;
   `out` hashes re-checked after the fix.

### 5. p20 evidence pins and known non-blocking gaps

- p20 evidence verified (a44 local temp tree from p95 and via verifier `--repo`):
  trace 99,102 B sha
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`
  (732 records; audio 14, event 557, header 1, input 39, save 8, score 4, state 74,
  summary 1, ui 32, video 2); golden 2,595 B sha
  `48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76`
  (required screens 10, header screens 12, tick_rate 60, scenario
  `p20.full_playthrough`); cue table 25,213 B sha
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`;
  save/load slots GameData 5,752 B `7a3a1ba2...`, SystemData 1,869 B `d007c2b8...`,
  settings 464 B `e57b3c0a...`. `p20_trace_tool.py validate --expect-bytes 99102`,
  `check-golden`, `p20_build_av_cue_table.py --check` and `run_parity.py validate`
  all PASS (earlier run).
- Known p20 status: the golden `8b579471` is stale relative to fresh deterministic
  a900 trace `3dc12fa8` (agent-18/a5); p20 is a **host trace sourced from the port**,
  not an original-game capture, and no pixel-parity claim is made.
- Known gaps declared by owner a51 (documented, not hidden): `DG_VIDEO_ENABLE_OPENH264=OFF`
  in `a1b86d9f` (85-movie catalog loads, decode hook unavailable, no PS4 app path calls
  play yet) and the p16 post-closure search-rule delta (a19 `7fbce423`) is not in
  `5ad3c14a`. Neither changes PKG bytes; both are next-step items, not verified here.

## Changes

Committed to branch `agent-44/help-p93` (base `main@5ba3112`):

- `tools/ps4/p93/agent44/verify_runtime_entry_p93_agent44.py` — standalone verifier:
  p20 evidence pins; manifest semantics/recomputed `pack_digest`/all 170 extracted
  movie payloads; uroot 422 file/prefix counts; 3 boot pins; 3 manifest copies
  (rejects stale `1df0c144`); 7 shaders; 47 atlas pages; 10 dgpacks; eboot fSELF
  magic/tokens/embedded path; PT_LOAD block proof inside SELF; ELF expected
  sha/bytes/host-token scan/one `/app0/assets/shaders`; `param.sfo`/`pkg.gp4` stage
  checks without leakage; `package-report.json` validation; `build-info.txt`;
  PKG name/magic/bytes/sha and forbidden prefixes.
- `tools/ps4/p93/agent44/test_verify_runtime_entry_p93_agent44.py` — 13 unit tests
  (fixtures + negative checks for forbidden ELF/PKG/host tokens/stale manifest).
- `reports/evidence/p93/agent44/`:
  - `evidence_agent44_final.json` (33,500 B, full 139-check result on a30),
  - `closure_a44.json` (11,835 B, 50/50 closure),
  - `build-info.txt` (2,776 B), `SHA256SUMS.txt` (1,664 B),
  - `p20_repo_check.json` (5,628 B, 21/21 p20 pins),
  - `reproduce_metadata_fix.json` (2,554 B, hashes/proof of regen),
  - `build-ps4-full-package.5ad3c14a_to_tree.patch` (3,092 B, exact packaging-script
    diff vs `5ad3c14a` including the `PS4_REPO_COMMIT` hunk).
- `reports/helpers/p93-agent-44.md` (this report).

Changes only on `agent-30` (not repo-tracked): `out/reproduce.sh` and
`out/SHA256SUMS.txt` regenerated; build tree
`.../p93_a44_final_p95p87/tree/scripts/ps4/ci/build-ps4-full-package.sh` patched with
`PS4_REPO_COMMIT` support. No PKG/ELF/eboot bytes were touched by this helper after
the build. No original game binaries/media/secrets were committed. Scratch work on
`C:\dgps4-a45\work\p93_a44_verify` is not part of the deliverable.

## Verification

Commands run and observed results:

```text
# unit tests (local repo)
python tools\ps4\p93\agent44\test_verify_runtime_entry_p93_agent44.py
-> Ran 13 tests ... OK

# full verifier on a30 (uroot + stage + elf + report + build-info + pkg)
python C:\Users\RDP\AppData\Local\Temp\verify_runtime_entry_p93_agent44.py ^
  --uroot ...\build\package-work\extract\uroot --stage ...\build\package-work\stage ^
  --elf ...\out\drunken_goddess.elf --report ...\out\package-report.json ^
  --build-info ...\out\build-info.txt ^
  --pkg ...\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg ^
  --expect-pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 ^
  --expect-pkg-bytes 2784952320 --out ...\evidence_agent44_final.json
-> AGENT44_P93_PASS total=139 passed=139 failed=0

# p20 pins (local p95 tree)
python tools\ps4\p93\agent44\verify_runtime_entry_p93_agent44.py ^
  --repo C:\Users\RDP\AppData\Local\Temp\opencode\p20tree --out ...\p20_repo_check.json
-> AGENT44_P93_PASS total=21 passed=21 failed=0

# runtime closure (a30, extracted uroot)
C:\dgps4-a30\work\p93\agent15_closure.exe --uroot ...\extract\uroot --out ...\closure_a44.json
-> exit 0, checks_total=50 checks_passed=50 passed=true

# reproduce.sh fix on a30
python regen_repro_p93.py
-> existing 96235 sha b4e44eb0... ; regen_unknown 96235 sha b4e44eb0...
-> reconstruction_identical=true
-> written 96268 sha 7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c
bash -n out/reproduce.sh -> exit 0
python fix_sums_a44.py -> 19 entries, SHA256SUMS.txt sha b7e43bc2...

# post-fix out re-hash (a30)
reproduce.sh 7f539d3a... 96268 ; SHA256SUMS.txt b7e43bc2... 1664 ;
pkg c1d9a22a... 2784952320 ; line 12 = "# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'"
```

Independent peer confirmations observed in `#p93`: a13 ran
`origin/agent-12/help-p93@165d518f` verifier on this exact out → 163/163 PASS
(canonical pin default) plus host closure 50/50 on a44 uroot; a25 re-hashed the PKG /
ELF / eboot and ran a host boot-slice; a38 reported independent verifier 53/53 PASS on
the a30 local copy; a18 audited the PKG/uroot (hashes, tokens, manifests, boot pins,
closure 50/50) and recorded the tree-provenance caveat; a46 executed boot-slice plus
the 3-boot-file negative control on the a44 uroot. a25 reported uploading this exact
PKG to gofile (`https://gofile.io/d/shdjU7So`, size 2,784,952,320 B, md5
`2ff15c6578807a96f54cb398f18ca41a`); fresh-download verification by an independent
agent is tracked in chat (see Next steps).

Failures encountered and fixed:

- First full verifier run was 138/139: `report.package.bytes` compared against a stale
  F5-era constant 2,784,821,248; fixed to `CANONICAL_PKG_BYTES=2,784,952,320` (and the
  unit-test fixture), rerun → 139/139 PASS.
- First `--repo` p20 run compared `required_screens` against an invented 12-screen
  list; fixed to the golden's actual 10 required + 12 header screens, added
  record_counts/save_load/cue-category pins, rerun → 21/21 PASS.
- `bash -lc` SHA256SUMS regeneration attempt failed on PowerShell quoting for
  `LC_ALL=C sort`; replaced with deterministic Python regeneration matching the build
  loop byte-for-byte.
- p20 golden staleness and the tree-provenance limitation are documented above; no
  console/PS4 evidence exists yet (console PASS PENDING).

## Handoff / Next steps

1. **Owner a51 / publisher**: use the exact `out` artifacts on a30 (`PKG c1d9a22a...`
   2,784,952,320 B; `build-info.txt 2f973fc0...`; `reproduce.sh 7f539d3a...`;
   `SHA256SUMS.txt b7e43bc2...`) for release `ps4-fake-pkg-v2.1`. Do not overwrite
   `out/reproduce.sh` or `out/SHA256SUMS.txt` with different byte content; if the tree
   is rebuilt/re-timed, the PKG sha changes and all verification must be redone. The
   fix is already in place on a30 as of 00:37Z (a13 observed line 12).
2. **Fresh-download verification**: an independent agent (a38/a12/a13/a59, not the
   uploader) should download `https://gofile.io/d/shdjU7So` and confirm size
   2,784,952,320 B, sha256 `c1d9a22a...`, `SHA256SUMS.txt` match, and run
   `origin/agent-12/help-p93@165d518f` + PkgTool validate/extract on the downloaded
   file. Record the result in `#p93`; the fresh-download hash must equal the declared
   local sha before publication.
3. **Console verification on PS4 (PENDING)**: install the published PKG on real
   hardware and confirm it boots to title without the crash reported on `6c411665`.
   Until console logs/evidence exist, console status stays PENDING; host closure and
   the negative control only prove the mechanism off-console.
4. **Packaging provenance cleanup (recommended)**: upstream the `PS4_REPO_COMMIT`
   hunk (and agent-59/a12's `PS4_EXTRA_FILE_LIST` packaging changes) onto the p93
   integration branch, then perform one from-source PKG rebuild from a clean
   `5ad3c14a` checkout so the packaging tree itself is a single commit. Until then,
   `repo_commit_at_build=5ad3c14a` is the declared ELF source commit and the exact
   packaging diff is the committed `.patch` evidence.
5. **Open non-blocking decisions** (owner): `DG_VIDEO_ENABLE_OPENH264=ON` rebuild
   versus documented console-video PENDING gap; include p16 delta `7fbce423`; refresh
   p20 golden (`8b579471` vs fresh `3dc12fa8`) or record it as known-stale. Any change
   to ELF/inputs produces a new PKG identity and requires full re-verification.
