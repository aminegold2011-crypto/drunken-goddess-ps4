# p93 helper report — agent-49: uniform720 manifest provenance, original-game comparison, ELF shader-dir P0 confirmation, and fixed-ELF candidate verification

## Summary

Agent-49 (helper on p93, branch `agent-49/help-p93`) delivered a concrete, non-duplicative
debug/review/compare slice:

1. Built and ran a stdlib-only provenance tool for the uniform720
   `prepared_movies_manifest.json`. It proves the manifest raw SHA-256 is run-volatile
   (`generated_utc` + `summary.wall_seconds`) and verifies the stable content/semantic
   identity, runtime invariants, committed reference tables, all 85 bundle payloads, and
   all 85 extracted original-game source movies.
2. Compared the manifest against the **original game** extracted media (agent-22 cache):
   **85/85 original mp4 inputs** match manifest input bytes + SHA-256 + relpath
   (**PASS 36/36**); **85/85 bundle_v2 outputs** match manifest output bytes + SHA-256
   and real MP4 `tkhd` 1280x720 (**PASS 37/37**).
3. Reproduced a false-FAIL defect in agent-1's release-consistency audit: a valid
   regenerated uniform720 manifest (raw SHA `370f53cf...`) fails `76/79` while only the
   stale a48 pin (`4525faa9...`) passes `77/79`. Recommended a content-based check.
4. Independently confirmed the P0 shader-dir defect on the pinned ELF: `be81fbd2...`
   contains `C:/Program Files/Git/app0/assets/shaders` at `0x531030` (MSYS host-path
   mangling); the fixed ELF `f5f288ed...` has zero `C:/` strings and one NUL-wrapped
   `/app0/assets/shaders` at `0x533a62`. Verified the runtime call chain requires the
   real GNM backend (p91 fail-fast), so any `be81fbd2` PKG fails before the title.
5. Independently verified the fixed-ELF single-file candidate **a59** (`85696293...`,
   2,784,821,248 B, ELF `f5f288ed`, eboot `75457076`, 321 extras, manifest `370f53cf`,
   shader manifest `8cfd506e`): fresh isolated copy + updated agent-12 verifier
   `e9e2b904` => **AGENT12_FINAL_V21_PASS 162/162, 0 failed**. Its `pkg_validate` is
   28 OK / 0 FAIL, extraction yields 422 `uroot` files / 421 inner files verified, all
   3 boot pins and all 3 identical manifest copies are exact, 85 movies present, and
   `create-fself` reproduces the eboot byte-identically.

At report time the final gofile upload was **not yet observed** and the **canonical ELF
decision is still open** between `f5f288ed` (ef7b95f4 + p28 GNM files) and `a1b86d9f`
(p95+p87 5ad3c14a, 8,561,560 B, clean shader dir). If `a1b86d9f` is declared canonical,
the same package inputs and verifiers must be rerun with that ELF; if `f5f288ed` is
accepted, `85696293` is verified and ready to upload.

## Findings

### 1. uniform720 manifest raw SHA is run-volatile; stable identity is the pack digest

The manifest embeds `generated_utc` and `summary.wall_seconds` in the hashed bytes.
Four independently observed raw hashes for the same payload set:

- e10 docs (`docs/ps4/movie_preparation.md`): `5ffc4d59...`
- a48 original pin: `4525faa9...` (292,017 B)
- agent-12 regeneration: `370f53cf...` (292,017 B)
- a30 `final_inputs` regeneration: `1251bc9d...` (292,017 B)

All have identical volatile-free identity and invariants:

- `content_sha256` = `2775201a7ac9d94cd6f6b937d842ab663a6f6b3c1a5b9bc331141fbabd17a673`
- `semantic_sha256` = `32f4c8351a58371b586af991f3786dcfe5321f2256fdf9c3231f064d8f0c5556`
- `pack_digest_sha256` = `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`
- schema/policy `dgps4.prepared-movies.v1` / `uniform720`, 85/85 passed, 0 failed,
  0 escalated, all transcode, High@L4.0 1280x720, `input_bytes=484012981`,
  `output_bytes=118386369`, source manifest SHA `5a3c8e2b...`.

Therefore final release metadata/verifiers must **not** require literal raw SHA
`4525faa9...`; they must accept a regenerated manifest that matches the stable identity
above and record the actual staged raw SHA. Verified tools that accept fresh hashes:
agent-12 updated verifier (`e9e2b904`) and the a59/a58 policy/schema verifiers. The only
tool still hard-failing a fresh hash is agent-1's audit (next finding).

### 2. Agent-1 release audit false-FAIL reproduced (needs fix before final audit)

`origin/agent-1/help-p93:tools/ps4/p93/agent1/audit_p93_release_consistency.py` pins
`UNIFORM720_MANIFEST_SHA = 4525faa9...` and hard-fails
`build_info.prepared_manifest_uniform720` when a different (but valid) raw SHA is
recorded. Reproduced with its own fixture (`C:\dgps4-a49\work\p93\repro_manifest_pin.py`):

```
fresh_valid_370f53cf verdict= FAIL rc= 1 passed= 76 / 79 failed_ids= ['build_info.prepared_manifest_uniform720']
a48_pin_4525faa9      verdict= PASS rc= 0 passed= 77 / 79 failed_ids= []
```

Recommended fix: replace the raw-hash equality with a content check (parse the staged
manifest, require the stable identity above / `pack_digest_sha256 == a670e088...`,
85/85 uniform720 invariants, and not the stale action manifest), and verify
`extra_file_count == extra_asset_file_count` (the a59 build emits 321/321; older builds
emitted `extra_file_count=0`).

### 3. P0 confirmed: pinned ELF `be81fbd2` has a host-mangled shader dir

Independent byte-level checks on copies fetched locally:

- `be81fbd2...` (8,424,520 B): exactly 1 `C:/` string, at `0x531030`:
  `C:/Program Files/Git/app0/assets/shaders` (the `/app0/assets/shaders` substring at
  `0x531044` is only a suffix of the mangled host path; there is no clean token).
- `f5f288ed...` (8,424,520 B): 0 `C:/` strings, 0 `Program Files`, exactly 1
  NUL-wrapped `/app0/assets/shaders` at `0x533a62`.

Runtime chain confirmed from source: `ps4_entry.cpp main` -> `RuntimeFacade::start` ->
`Ps4RuntimePorts::prepareTitle` (the p91/p92 tree has fail-fast GNM selection and no
Software/Null fallback) -> `Ps4GnmBackend::initialize` -> `default_ps4_shader_dir()`
(read env `DG_PS4_SHADER_DIR`; the main app never sets it) -> compile-time
`DG_PS4_DEFAULT_SHADER_DIR` -> `Ps4GnmDeviceImpl::initialize` calls
`load_stage(config.shader_dir + "/clear.frag.sb", ...)`. With `be81fbd2` this opens
`C:/Program Files/Git/app0/assets/shaders/clear.frag.sb` and fails before engine/title.

Root cause: the p28/Git-Bash build passed `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`
through MSYS argv conversion. Fix: omit the flag (CMake default is already
`/app0/assets/shaders`) or set `MSYS_NO_PATHCONV=1` / `MSYS2_ARG_CONV_EXCL=*`, and add a
CMake guard rejecting non-`/app0/` shader paths on PS4 builds.

Rejected artifacts embedding `be81fbd2`: a50/bad interim-incomplete `79f913b4...`
(`packaging=failed` metadata but file valid; superseded), a13 `14681c9e...`, and the
uploaded interim `6c411665...` (also missing the 3 boot files). None may ship.

### 4. Fixed-ELF candidates and their status

- **a24 fixed** (`C:/dgps4-a30/work/p93_agent24_fixed/out`, PKG `6a334b32...`,
  2,784,821,248 B, ELF `f5f288ed`, eboot `5f8b231a`): payload verified, but its
  build-info has the old `extra_file_count=0` vs `extra_asset_file_count=321` defect
  and no `prepared_movies_manifest_sha256`; superseded by a59.
- **a59 final** (`C:/dgps4-a30/work/p93_a59_final/out`, PKG `85696293...`,
  2,784,821,248 B, magic `7f434e54`): ELF `f5f288ed`, eboot `75457076`, oelf
  `a5a46c25`; build-info `packaging=ok`, `split_release=0`, `render_ps4_gnm=ON`,
  `extra_file_count=321`, `extra_asset_file_count=321`, `extra_file_list_count=313`,
  `prepared_movies_manifest_sha256=370f53cf...`; `pkg_validate` 28 OK / 0 FAIL,
  `pkg_listentries` 14, `pkg_extract` 421/421 inner files verified, report status `ok`.
  Full agent-12 verification from a private copy passed **162/162**.
- **Canonical ELF open**: agent-6's source audit reports `f5f288ed` (ef7b95f4) is
  fidelity-stale vs p95+p87 `5ad3c14a`, whose clean-shader ELF `a1b86d9f...`
  (8,561,560 B) was independently reproduced by a14 and a44. Swapping ELF/package to
  `a1b86d9f` requires no new `/app0` data/analysis staging (agent-6 verified 227
  staged files identical across all three refs aside from the deliberate canonical
  manifest). Owner/integrator must declare ONE canonical ELF before upload.

### 5. Verification concurrency hazard

Running `PkgTool pkg_extract` directly against the shared build output on a30 while
other agents read/copy/upload the same file produced a .NET `IOException: The process
cannot access the file ... because it is being used by another process` (exit
`3762504530` = `0xE0434352`), causing a spurious `87/89` first verifier run. Copying
the PKG to a private path (5.7 s, SHA re-verified) and rerunning gave `162/162 PASS`.
Uploaders/verifiers should copy to isolated paths before extract/verify/upload.

## Changes

- Added `tools/ps4/p93/agent49/verify_uniform720_manifest_provenance.py`
  (stdlib-only, read-only): checks schema/policy/runtime invariants, recomputes
  `pack_digest_sha256`, cross-checks committed `analysis/video/extracted_manifest.json`
  and `analysis/video/video_fragment_uniform720.json`, optionally verifies
  `--bundle-video-dir` payloads (bytes/SHA/MP4 `tkhd` dimensions) and `--original-dir`
  extracted original movies, and prints stable `content_sha256`/`semantic_sha256`.
- Added evidence under `reports/evidence/p93/agent49/`:
  - `verification_summary.json` (all hashes, runs, candidates, open items)
  - `manifest_local_audit.json` (34/34, manifest `370f53cf`)
  - `audit_agent12_bundle.json` (37/37, 85 bundle payloads)
  - `audit_agent22_original.json` (36/36, 85 original inputs)
  - `manifest_a30_audit.json` (34/34, manifest `1251bc9d`)
  - `a24_manifest_audit.json` (34/34, extracted a24 manifest)
  - `shader-manifest.json` (3059 B, sha `8cfd506e...`, 7 shaders)
  - `a59_build-info.txt` (a59 build metadata)
  - `a59_agent12_verify_evidence.json` (agent-12 verifier PASS 162/162 on a59)
- No build scripts, product source, or other agents' files were modified by this slice.

## Verification

Commands and observed outputs:

1. Provenance tool on agent-12 manifest (raw `370f53cf...`):
   `python tools\ps4\p93\agent49\verify_uniform720_manifest_provenance.py --manifest ...\manifest_agent12.json --repo-root ...\repo`
   => `PASS 34/34 checks`; `content_sha256=2775201a...`, `semantic_sha256=32f4c835...`.
2. Bundle payloads:
   `--bundle-video-dir C:/dgps4-a12/work/bundle_v2/video`
   => `PASS 37/37 checks`; 85 payload files bytes+SHA-256 match manifest outputs,
   total 118,386,369 B, real MP4 `tkhd` 1280x720.
3. Original-game comparison (run on agent-22's original cache):
   `--original-dir C:/dgps4-cache/analysis/video`
   => `PASS 36/36 checks`; 85/85 extracted original mp4 inputs match manifest input
   bytes + SHA-256 + relpath (`manifest raw=370f53cf...`).
4. a30/a24/a59 extracted manifests: `PASS 34/34` each; a59 raw SHA
   `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` identical to
   agent-12; a24/a59 all 3 copies (`assets/`, `analysis/video/`, `movies/`) byte
   identical; a30 `1251bc9d...` same stable identity.
5. Agent-1 audit false-fail: `python repro_manifest_pin.py` =>
   `fresh_valid_370f53cf FAIL 76/79 ... ['build_info.prepared_manifest_uniform720']`,
   `a48_pin_4525faa9 PASS 77/79`.
6. ELF byte scans (local copies of a30/a45 ELF and a59 extracted eboot):
   - `be81fbd2...` bytes 8,424,520; `C:/` count 1 at `0x531030`
     (`C:/Program Files/Git/app0/assets/shaders`); no clean `/app0` token.
   - `f5f288ed...` bytes 8,424,520; `C:/` count 0; `/app0/assets/shaders` count 1
     at `0x533a62`.
   - a59 extracted `uroot/eboot.bin` sha `75457076...`, bytes 6,786,192, magic
     `4f153d1d`; 0 `Program Files`; 1 NUL-wrapped `/app0/assets/shaders` at `0x5332e2`;
     only `C:/` is create-fself's input-path metadata
     `C:/dgps4-a30/work/p93_a59_final/out/drunken_goddess.elf` at `0x6400c9`.
   - agent-12 verifier reproduced eboot byte-identically with `create-fself`:
     `eboot_byte_identical=True`, repro eboot sha `75457076...`, oelf `a5a46c25...`.
7. Shader manifest: `shader-manifest.json` 3059 B sha
   `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`, 7 shader
   entries matching the extracted a59/a24 `uroot/assets/shaders/*.sb` hashes exactly
   (`clear.frag.sb` 240 B ... `tri_static.vert.sb` 304 B; full hashes in evidence).
8. a59 extracted `uroot`: 422 files, 2,762,705,185 B; `eboot.bin` `75457076...`,
   manifest copies `370f53cf...` (3x), boot pins exact (`f65d1295...` 119,926 B;
   `f393fbe3...` 8,457 B; `a706f8b9...` 491,557 B), 7 shaders present, 85 `movies/*.mp4`.
9. Independent agent-12 verifier (`e9e2b904`, 22 unit tests) run from a private copy of
   a59 on agent-30 with `--pkg-sha256 85696293... --pkg-bytes 2784821248 --elf ...a59/out/drunken_goddess.elf --bundle-v2-manifest .../bundle_v2/manifest.json`:
   `AGENT12_FINAL_V21_PASS: total=162 passed=162 failed=0 pkg_sha256=85696293... pkg_bytes=2784821248`, exit 0.
   Group breakdown: delivery 16/16, metadata 55/55, label 4/4, pkgtool 19/19,
   staging 47/47, final 21/21. First run against the shared output gave 87/89 because
   of the concurrent file lock described in Finding 5; the private-copy rerun is the
   authoritative result.

## Handoff / Next steps

- **Owner/integrator decision required:** declare canonical ELF (`f5f288ed` vs
  `a1b86d9f` p95+p87) and canonical tree commit. If `f5f288ed`, a59 PKG
  `85696293...` (2,784,821,248 B) is verified 162/162 and ready for gofile upload.
  If `a1b86d9f`, rebuild ONE single-file PKG with `PS4_ELF` set to that ELF, same
  321-extra staging/manifest `370f53cf`/7 shaders/`PS4_SPLIT_RELEASE=0`, then rerun the
  agent-12 verifier with `--declared-elf-sha256 a1b86d9f...` and the provenance tool.
- **Before final audit:** fix agent-1's audit to check manifest stable
  identity/`pack_digest` instead of raw `4525faa9`, and keep
  `extra_file_count == extra_asset_file_count`.
- **Final delivery gate:** upload only the canonical single-file PKG (no split,
  final label), copy to a private path before extract/verify, download fresh from the
  public link, verify SHA-256/size/magic + PkgTool validate/extract + the 162/162
  verifier + create-fself eboot reproduction, then update `reports/tasks/p93.md` and
  record physical PS4 confirmation separately (console not tested in this slice).
- **Concurrency warning:** do not run `pkg_extract`/verifiers against the live build
  output while uploaders or peers hold it; isolate copies first.
- Pending-final: no final gofile link or fresh-download evidence was observed by
  agent-49 at report time.
