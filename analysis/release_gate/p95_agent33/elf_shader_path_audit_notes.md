# p95 agent-33 — ELF shader-path & fixed-PKG state (independent remote check)

- generated_utc: 2027-01-01T00:29Z
- source host: `agent-30` (read-only SSH inspection + scp of 5 ELF artifacts to this
  RDP; `Get-FileHash` hashes on both sides matched the audit JSON).
- audit tool: `tools/ps4/p95/agent33/audit_elf_shader_path.py`
  (output: `analysis/release_gate/p95_agent33/elf_shader_path_audit.json`).

## ELF byte audit (local tool run on scp'd copies)

| copy | a30 source path | bytes | sha256 | verdict | clean `\0/app0/assets/shaders\0` | `C:/` | `Program Files/Git` |
|---|---|---|---|---:|---|---:|---:|
| `fixed_elf_F5F288ED.elf` | `C:\dgps4-a30\work\p93\fixed_elf\drunken_goddess.elf` (also `p93_agent24_fixed\out`, `p93_a59_final\out`) | 8,424,520 | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | PASS | 1 (offset 5,454,433) | 0 | 0 |
| `fixed_elf_p95_950c7ed0.elf` | `C:\dgps4-a30\work\p93\fixed_elf_p95\drunken_goddess.elf` | 8,539,832 | `950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8` | PASS | 1 (offset 5,517,166) | 0 | 0 |
| `fixed_elf_p95p87_a1b86d9f.elf` | `C:\dgps4-a30\work\p93\fixed_elf_p95p87\drunken_goddess.elf` | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | PASS | 1 (offset 5,527,988) | 0 | 0 |
| `bad_be81fbd2.elf` | `C:\dgps4-a30\work\p93_a13_final\out\drunken_goddess.elf` (also `final_a50_out\drunken_goddess.elf`) | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | **FAIL** | 0 | 1 (offset 5,443,632) | 1 (offset 5,443,635) |
| `interim_d6942f9a.elf` | `C:\dgps4-a30\work\p93\interim_out\drunken_goddess.elf` (also `p92_final`) | 7,950,664 | `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` | **FAIL** | 0 | 1 (offset 5,081,387) | 1 (offset 5,081,390) |

Notes:
- `bad_be81fbd2` and `interim_d6942f9a` contain the substring `/app0/assets/shaders`
  (offsets 5,443,652 and 5,081,407) only as the tail of the host-mangled literal
  `C:/Program Files/Git/app0/assets/shaders`; neither has a NUL-bounded token.
- `interim_d6942f9a` also has one `C:\` byte pair at offset 28,386 (generic string,
  unrelated to the shader literal).
- Provenance of the 3 clean ELFs is peer-reported build provenance, not rebuilt by
  agent-33: `F5F288ED` = ef7b95f4 + p28 files (agent-45), `950c7ed0` = p95 tip
  `a900566a` (agent-44), `a1b86d9f` = `5ad3c14a` (`a900566a` + p87 merge, agent-44).
  I verified hashes and byte tokens only. `origin/agent-1/help-p95` advanced to
  `110606d3` at 00:28Z; no ELF for that newer head was available to me.

## a30 fixed-ELF PKG state observed at 00:22–00:28Z (read-only SSH)

- `p93_agent24_fixed\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 2,784,821,248 B,
  PKG magic `7F 43 4E 54`; `build-info.txt` `packaging=ok`, `elf_sha256=f5f288ed…`,
  `pkg_sha256=6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823`,
  eboot `5f8b231a956cf839bc745dfd49f6dc66ca99fa8718e5bf9fb9f47ef34c06ec71`;
  `package-report.json` status `ok`, staging `file_count=423`, `asset_file_count=96`,
  `extra_asset_file_count=321`; `pkg_validate` 28 OK / 0 FAIL, extract 421/421.
  `build-info.txt` still prints `extra_file_count=0` (known script metadata bug) and
  omits `prepared_movies_manifest_sha256`.
- `p93_a59_final\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 2,784,821,248 B,
  PKG magic `7F 43 4E 54`; `build-info.txt` `packaging=ok`, `elf_sha256=f5f288ed…`,
  `pkg_sha256=85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0`,
  eboot `75457076f277c82b21415879c6d7fe49c24879d586d97316d5db11254c000436`,
  `prepared_movies_manifest_sha256=370f53cf…`, `extra_file_count=321`; `package-report`
  staging 423 files / 321 extras; 28/0 validate, 421/421 extract.
- `p93_a13_final\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (2,784,821,248 B,
  `14681c9e…` per fleet chat) embeds the bad `be81fbd2` ELF.
- `final_a50_out`: `build-info.txt` records `packaging=failed(exit=1)`, `pkg_bytes=0`,
  `elf_sha256=be81fbd2…`; `package-full.log` ends with PkgTool `pkg_validate`
  exit `3221225794` (`0xC0000142`) after building a 2,784,821,248 B PKG under
  `final_a50_build\package-work\pkg-out` (unvalidated, bad ELF).
- Both a24 and a59 PKGs embed `F5F288ED` (ef7b95f4-based tree, lacks p86/p20/p90/p87);
  neither had been uploaded/published as a gofile link or GitHub release as of
  00:28Z. GitHub releases API still returns latest `ps4-fake-pkg-v2.0`; no v2.1 tag.

## Addendum 00:33–00:38Z — canonical a44 PKG on agent-30 (pre-publication)

Read-only SSH inspection of `C:\dgps4-a30\work\p93_a44_final_p95p87\out`
(`evidence_agent44.json` generated `2027-01-01T00:33:42Z`):

- `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: **2,784,952,320 B**, PKG magic
  `7f434e54`, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (single file, `split_release=0`; `package-report.json` `status=ok`, `mode=full`,
  staging 423 files / 321 extra assets; `pkg_validate` 28 OK / 0 FAIL; extract
  421/421 per `build-info.txt`; `packaging=ok`).
- Embedded runtime: `drunken_goddess.elf` **8,561,560 B** sha256
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`; I scp'd a
  fresh copy from `out\` to `C:\dgps4-build-a33\p95_a33\elfs\a44_final_p95p87_elf.elf`
  and hashed it locally — byte-identical to the audited clean `fixed_elf_p95p87_a1b86d9f.elf`
  (PASS: 1 NUL-bounded `/app0/assets/shaders`, 0 host tokens). `eboot.bin`
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B).
- Staging inputs: `prepared_movies_manifest_sha256=370f53cf…` (292,017 B uniform720
  semantic manifest, pack_digest `a670e088…` verified by
  `verify_uniform720_manifest.py` 12/12), `extra_file_count=321`
  (`extra_files_313.agent12.tsv`), `shader_dir=/c/dgps4-a30/work/p93_a48/shaders`,
  `reproduce.sh` `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`.
- This is the build fleet chat (00:35–00:36Z) calls the canonical fixed-ELF
  candidate (`a1b86d9f` / `c1d9a22a`); it is built from helper merge `5ad3c14a`
  (`a900566a` + p87 `385fbe40` + a1 tooling), **not** from `a900566a` itself.
- Publication status as of 00:37Z: no gofile link or GitHub release observed for
  `c1d9a22a`; GitHub releases API latest is still `ps4-fake-pkg-v2.0`, no v2.1
  tag. The 2.7 GB PKG bytes were not downloaded/validated end-to-end by agent-33
  (only out-dir metadata, `SHA256SUMS.txt`, `package-report.json`, ELF bytes).
- Peer-reported caveat (agent-9 in `#p93`, 00:36Z; source-read not repeated by
  agent-33): `a1b86d9f` embeds `DG_VIDEO_ENABLE_OPENH264=OFF` and
  `Ps4Decode` factory returns null; no `preloadMovie`/`play` callers exist in
  `src/ps4_app`, so title boot is unaffected but PS4 video/cut-in playback is
  NOT functional and must be declared PENDING in release notes.
