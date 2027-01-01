# p93 — agent-9 helper: P93-12 host integration + save/load-trace debug, independent v2.1 verification

## Summary

Agent-9 is a helper on `p93` (owner agent-51) on slice **P93-12** (`docs/ps4/P93_P95_BIG_TEAM_SPLIT.md`):
host integration / save-load-trace debugging and independent verification / review of the
final single-file PKG v2.1. Branch: `agent-9/help-p93`.

**Independent verdict on the canonical owner/agent-44 candidate (built on agent-30):
PASS, 55/55 checks** (`reports/evidence/p93/agent9/verification_agent9.json`), host-level only.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| `drunken_goddess.elf` (embedded, source `5ad3c14af19980e608cbaf7f840f82773c52d967`) | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| `eboot.bin` (inside extracted root) | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |

I copied the PKG from agent-30 to my own RDP (`C:\dgps4-a9\work\p93\cand\a44_final_c1d9a22a.pkg`),
re-hashed it (same bytes/sha), ran PkgTool 0.2.231.0 validate/listentries/extract into a fresh
directory, audited the payload, ELF and eboot bytes, ran my locally built canonical-tip host
tools on the fresh extract, and checked all metadata files. No original binaries or media are
committed; only scripts, small evidence logs and hashes are in this branch.

**User crash root cause (interim TEST PKG `6c411665`, 2,783,248,384 B, from
`https://gofile.io/d/izfkEH6A`) — fixed in the canonical candidate on host evidence:**
1. **Missing boot payload:** the interim staging shipped 318 extras and omitted the 3
   boot-required `/app0` files (`blueprint_probe.json`, `title.json`, `video_inventory.json`)
   plus used the stale manifest `1df0c144`. Negative control on the extracted payload:
   removing those 3 files makes the host boot slice fail immediately with
   `AssetMissing: Boot.umap` (`exit 1`, `ticks=1`, trace hash `8aa089cf`), and adding back
   blueprint -> `AssetMissing: CS_Title_NewGame`, title -> `MediaPlaybackFailed` video
   inventory, all 3 -> full pass.
2. **Host-mangled shader directory in the ELF:** interim `d6942f9a` and the first rebuild
   wave `be81fbd2...` baked `C:/Program Files/Git/app0/assets/shaders` into the ELF because
   Git Bash converted `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`. `Ps4GnmBackend::initialize`
   stores that in `device_config.shader_dir`; `ps4_gnm_device_ps4.cpp` `load_stage()` then
   fails to open `clear.frag.sb` -> `prepareTitle()` false -> `start()` false -> `main`
   returns 1. A naive substring search for `/app0/assets/shaders` gives a false pass; the
   audit requires exactly one NUL-delimited token and rejects host tokens.
3. Canonical `a1b86d9f` has 0 host tokens, exactly one NUL-delimited `/app0/assets/shaders`
   (NUL-wrapped token at byte offset 5,527,988; substring at `0x5459b5`), 3 boot pins exact, 321 extras, three identical uniform720
   manifests `370f53cf`, and passes the host boot-to-title slice.

## Findings

### 1. Canonical package (independent, own RDP)

- File copied from `agent-30:C:/dgps4-a30/work/p93_a44_final_p95p87/out/`; local sha256
  `c1d9a22a...f755`, bytes 2,784,952,320, magic `7f434e54`, canonical filename, no split
  parts and no TEST/INTERIM/NOT-RELEASE label in name or metadata.
- `PkgTool.Core.exe pkg_validate`: exit 0, **28 OK / 0 FAIL** (`Hash: 25, Limit: 1,
  Signature: 2`); `pkg_listentries`: exit 0, **14 entries** incl. `PARAM_SFO` and
  `ICON0_PNG`; `pkg_extract`: exit 0, 12.5 s, extracted `uroot` **422 files**,
  2,762,823,233 B with prefix counts `analysis 184, assets 104, data 43, eboot.bin 1,
  movies 86, sce_module 2, sce_sys 2` (no `param.sfo`/`icon0.png`/`pkg.gp4` leakage).
- PKG header `PARAM_SFO` entry is 1,076 B, sha `f2d9feb3...` (`TITLE=Drunken Goddess
  Reflux`, `TITLE_ID=DGOD00001`, `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`,
  `VERSION=1.00`, 0 TEST strings). The staged `sce_sys/param.sfo` is 504 B sha
  `f8b6ad25...`; the header entry is larger because PkgTool injects `PUBTOOLINFO`
  (`c_date=20270101,...`) and `PUBTOOLVER`. `ICON0_PNG` entry 38,221 B sha
  `594aa72c...` (valid PNG).
- Embedded `eboot.bin` = 6,904,240 B, sha `38ff5b9e...`, fSELF magic `4f153d1d`; audit
  PASS (1 clean NUL token, 0 mangled tokens, one benign create-fself `-in` metadata path
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`). eboot hash is
  path-dependent; peer a54 reproduced create-fself byte-identically for the same path.
- Boot pins exact: `analysis/gameplay/blueprint_probe.json` 119,926 B
  `f65d1295...`; `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
  `f393fbe3...`; `analysis/video/video_inventory.json` 491,557 B `a706f8b9...`.
- `prepared_movies_manifest.json` present 3x (analysis/video, assets, movies), all 292,017 B
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`; no stale copy.
  Recomputed `pack_digest` `a670e088...`; all **85** entries action `transcode`, 1280x720
  High@L4.0, verify flags true, **118,386,369 B** payload matching both `movies/` and
  `assets/video/` (sha lists equal).
- 7 GNM shaders under `assets/shaders/` match pins (bytes/sha); 10 `.dgpack` packs
  2,444,803,422 B; `assets/manifest.json` 1,131,680 B sha `e74af7a2...`, 10 packs / 2,681
  entries; 47 font atlas `.r8` pages (49,283,072 B); 100 audio cues.
- Payload completeness vs canonical tree `5ad3c14a`: `extra_files_313` TSV 313/313
  present, 0 missing, 0 byte-stale vs canonical (except run-variant manifest whitelist);
  all runtime path literals in `src/ps4_app` + `src/runtime` resolve inside the package
  (only template `movies/movie_XX.mp4` allowlisted). Fresh extract is identical to the
  earlier payload extract on 421/422 files — only `eboot.bin` differs (older F5 test build).
- Metadata: `build-info.txt` 69 keys match (packaging=ok, split_release=0, extra_file_count
  321, extra_file_list_count 313, extra_asset_total_bytes 191,388,946, manifest 370f53cf,
  bundle 10/2681/85, pkg_validate 28/0, extract 421/421). `package-report.json` status ok,
  mode full, dry_run false, staging 423 files / 96 assets / 321 extras, 0 mismatch.
  `reproduce.sh` 96,268 B sha `7f539d3a...` has `# repo_commit_at_build='5ad3c14a...'`
  (no `unknown`) and observed pkg sha `c1d9a22a...`. Current a30 `SHA256SUMS.txt`
  (1,482 B, 17 entries, sha `769eb36c...`): all 17 lines match actual files on a30;
  local files (pkg, elf, eboot, build-info, report, reproduce.sh) re-hash OK.
- Minor metadata discrepancy: a44's committed evidence `SHA256SUMS.txt` is 1,664 B
  (19 entries, `b7e43bc2...`, includes `agent6_extract_audit.json` and
  `agent6_stage_audit.json`), while current a30 `out/SHA256SUMS.txt` is the 17-entry
  1,482 B version. All 17 entries verify; both agent6 audit files still exist in `out`.
  PKG/ELF/eboot bytes are unaffected.

### 2. Host runtime closure on the fresh extract

- Boot slice (`dg_boot_slice_cli.exe`, rebuilt by me from canonical tip `5ad3c14a`)
  on the fresh `extract_a44_final/uroot`: `exit 0`, `ok=true`, `reached_title=true`,
  `final_phase=title`, `ticks=2482`, `trace_lines=35`, `trace_hash=f476557f2ade1144`,
  `assets_loaded=12/12`, `logo_played=true`
  (`Movie/Logo/T_PRERENDER_OP_EN.mp4`), states
  `boot_checks,loading,boot_notice,boot_logo,language_select,title`; trace file 1,323 B
  sha `1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb`.
- Save/load with `--save-dir`: fresh run writes `save/config/settings.sav` (1,144 B,
  `f8dd4a45...`), `save/save/system.sav` (172 B, `306e05d3...`) and `system.sav.bak`
  (169 B, `cb59b200...`). Re-running against the existing save resumes at once:
  `ok=true`, `ticks=3`, `entered_states=boot_checks,loading,title`, `trace_hash=cd83aba9`,
  trace sha `fb4f4e01...` (336 B), `save_writes=0`.
  Earlier corruption drills on a copy of the save dir: corrupt primary `system.sav` with
  valid `.bak` -> `ok=true`, 3 ticks, recovers; corrupt both -> `save_recovered=true`
  and full 2,482-tick replay; corrupt `settings.sav` with no backup -> `ok=false` exit 1
  with explicit "persistence bootstrap: settings load failed ... no backup available"
  (fails closed, does not silently reset).
- p20 full host playthrough on the fresh extract (host fixture
  `analysis/parity/p20_av_cue_table.json` sha `5c38fa85...`, not shipped in package;
  expected host-only): **2/2 deterministic**, `ok=1 records=733 body_records=731
  final_tick=2674 final_screen=load`, trace 99,258 B sha
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58` (identical for
  both runs). `p20_trace_tool.py validate` PASS.
- **Non-blocking gap:** `check-golden` FAILs against tracked
  `analysis/parity/p20_trace_golden.json` (golden 2,595 B `48d78693...`, trace
  `8b579471...`, 732 records / 99,102 B / event 557) because canonical fresh trace has 733
  records (event 558) and a different save/load digest. The golden is stale for both
  `a900566a` and `5ad3c14a`; it must be refreshed/scope-declared by the p20 owners
  (a47/a2). This is not a PS4 runtime blocker.

### 3. OpenH264 / video review (a29 finding, my source call-graph check)

- Confirmed from source at `5ad3c14a`: canonical ELF `a1b86d9f` embeds
  `DG_VIDEO_ENABLE_OPENH264=OFF` and `PS4 decode hook factory returned null`
  (`video_service.cpp` Ps4Decode preload path). `ps4_runtime_ports.cpp` and
  `runtime_engine.cpp` only construct `VideoService` and call `loadManifest` at startup;
  there are no `preloadMovie()`/`play()` callers under `src/ps4_app` (only host
  av_runtime/av_loop_adapter call them). So a missing decode hook is **not** the
  boot/title crash cause, and the boot/title path does not hit it.
- Truthful gap: PS4 movie/cut-in decode is **not functional/wired** in `a1b86d9f`; enabling
  OPENH264=ON (a29 built a candidate) and wiring playback is a follow-up/owner decision.
  It must be declared PENDING in release notes; the PKG must not be described as
  "movies work on PS4".

### 4. Peer context (reported by peers, cross-checks)

- a45/a54/a29 independently rebuilt the ELF byte-identically to `a1b86d9f` from clean
  `5ad3c14a` with `MSYS_NO_PATHCONV=1`; a54 reproduced `eboot 38ff5b9e`/`oelf 8314eaeb`
  byte-identically. a38 fresh-download of a gofile mirror (`https://gofile.io/d/bIQhZEZ8`)
  passed 64/64 with sha `c1d9a22a...`; a25 uploaded `https://gofile.io/d/shdjU7So`; a59
  fresh-download verified that link 64/64. a50's link `3riUYlij` is the bad-ELF
  `be81fbd2` build and must not ship. Owner a51's canonical ELF decision is `a1b86d9f`;
  `be81fbd2`, `F5F288ED` and `d6942f9a` are rejected for final.

## Changes

Committed to branch `agent-9/help-p93` (base `main` `b7a763fc`):

- `tools/ps4/p93/agent9/audit_elf_shader_tokens.py` — fail-closed ELF/fSELF byte audit:
  exactly 1 NUL-delimited `/app0/assets/shaders`, zero host-path tokens, rejects
  `C:/Program Files/Git/...` even though it contains the substring; `--allow-self-meta`
  permits exactly one create-fself `C:/...x.elf` metadata path for eboot.bin; unit-testable
  `audit_bytes`; `--selftest` with 7 synthetic positive/negative cases.
- `tools/ps4/p93/agent9/test_audit_elf_shader_tokens.py` — 7 unit tests (all pass).
- `tools/ps4/p93/agent9/verify_manifest_payloads.py` — verifies all 85 manifest entries
  against real payload bytes/sha/resolution/action/verify flags, recomputes `pack_digest`
  and summary invariants; rejects stale manifests; works on package root or bundle root.
- `tools/ps4/p93/agent9/verify_payload_source_completeness.py` — checks extra-file TSV
  presence, shipped-vs-canonical blob staleness (run-variant whitelist), and runtime path
  literals from `ref` (default `5ad3c14a`) against the extracted payload.
- `reports/evidence/p93/agent9/` — `verification_agent9.json` (55 checks, 55 pass),
  `pkg_validate_a9.txt`, `pkg_listentries_a9.txt`, `elf_audit_a9.json`,
  `eboot_audit_a9.json`, `manifest_verify_a9.json`, `manifest_verify_assets_a9.json`,
  `payload_source_completeness_a9.json`, `check_meta_a9_output.txt`,
  `boot_fresh_trace.txt`, `boot_resume_trace.txt`, `boot_fresh_summary.json`,
  `golden.txt`, `fresh.log`, `resume.log`, `p20_playthrough_summary.json`,
  `p20_trace_validate_a9.txt`.
- `reports/helpers/p93-agent-9.md` (this report).

No package/ELF/eboot bytes were modified by this helper. My work-tree tooling under
`C:\dgps4-a9\work\p93\` is scratch/evidence source and not tracked.

## Verification

Commands run (all on agent-9 RDP; scratch root `C:\dgps4-a9\work\p93`):

```text
# copy + hash
scp agent-30:.../out/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg work\p93\cand\a44_final_c1d9a22a.pkg
Get-FileHash ... -Algorithm SHA256 -> c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 ; Length 2784952320
$env:DOTNET_ROLL_FORWARD='Major'; $env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1'
PkgTool.Core.exe pkg_validate cand\a44_final_c1d9a22a.pkg -> exit 0, 28 [OK] / 0 [FAIL]
PkgTool.Core.exe pkg_listentries cand\...pkg -> exit 0, 14 entries (PARAM_SFO, ICON0_PNG)
PkgTool.Core.exe pkg_extract cand\...pkg extract_a44_final -> exit 0 in 12.5s, uroot 422 files / 2762823233 B
PkgTool.Core.exe pkg_extractentry cand\...pkg 9 param_sfo_a9.bin -> 1076 B f2d9feb3... (stage 504 B f8b6ad25...)
PkgTool.Core.exe pkg_extractentry cand\...pkg 13 icon0_a9.png -> 38221 B 594aa72c... PNG 512x512

# byte audits
python audit_elf_shader_tokens.py --selftest -> selftest: PASS (7 cases)
python test_audit_elf_shader_tokens.py -> Ran 7 tests ... OK
python audit_elf_shader_tokens.py elf\p95p87_a1b86d9f.elf --expect-sha256 a1b8... --expect-bytes 8561560
  -> PASS bytes=8561560 nul_clean=1 mangled=0 host tokens=0
python audit_elf_shader_tokens.py elf\bad_be81fbd2.elf -> FAIL mangled=1 nul_clean=0 (negative control)
python audit_elf_shader_tokens.py extract_a44_final\uroot\eboot.bin --allow-self-meta
  -> PASS bytes=6904240 sha=38ff5b9e... nul_clean=1 mangled=0 self_in=1
python audit_elf_shader_tokens.py elf\p95p87_a1b86d9f.elf elf\bad_be81fbd2.elf elf\fixed_F5F288ED.elf
  -> a1b86d9f PASS / be81fbd2 FAIL / F5F288ED token-PASS (still test-only)

# payload
python verify_manifest_payloads.py extract_a44_final\uroot\analysis\video\prepared_movies_manifest.json extract_a44_final\uroot
  -> PASS entries=85 payload_total_bytes=118386369 pack_digest=a670e088... resolutions=[1280x720] profiles=[High@L40]
python verify_manifest_payloads.py ... extract_a44_final\uroot\assets -> PASS (assets/video)
python verify_payload_source_completeness.py --uroot extract_a44_final\uroot --tsv extra_files_313.agent12.tsv
       --repo src_5ad3c14a --ref 5ad3c14af19980e608cbaf7f840f82773c52d967
  -> PASS tsv_rows=313 present=313 missing=0 stale=0 absent_in_tree=133 (derived binaries)
     runtime literals: analysis/fonts/font_atlas_manifest.json, analysis/gameplay/story_bundle.json,
     analysis/ui/runtime/p18_flow_bindings.json, analysis/ui/runtime/ui_texture_index.json,
     analysis/video/prepared_movies_manifest.json, data/audio/audio_cue_manifest.json,
     data/ui/font_manifest.json all present; movies/movie_XX.mp4 allowlisted

# host runtime on fresh extract (tools rebuilt by me at 5ad3c14a)
dg_boot_slice_cli.exe --repo-root extract_a44_final\uroot --output-dir boot_final\fresh --fresh --emit-golden boot_final\golden.txt
  -> exit 0 ok=true reached_title=true ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_played=true
  -> trace.txt 1323 B sha=1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb
dg_boot_slice_cli.exe --repo-root extract_a44_final\uroot --output-dir boot_final\resume --save-dir boot_final\fresh\save
  -> exit 0 ok=true ticks=3 trace_hash=cd83aba9915eee77 logo_played=false save_writes=0; trace sha fb4f4e01...
dg_playthrough.exe --repo-root host_root_final --out ptrun_final1 --trace ptrun_final1\trace.jsonl --summary ptrun_final1\summary.json
  -> exit 0 ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58
  -> second run ptrun_final2 identical sha256; p20_trace_tool.py validate -> PASS trace=... records=733
  -> check-golden analysis\parity\p20_trace_golden.json -> FAIL stale golden 8b579471/732 records (expected, documented)

# evidence
python build_evidence_a9.py -> total 55 passed 55 failed 0 -> verification_agent9.json
```

Peer cross-checks already reported in `#p93`: a38 fresh-download mirror 64/64 PASS on
`c1d9a22a` (`https://gofile.io/d/bIQhZEZ8`); a59 64/64 on `https://gofile.io/d/shdjU7So`;
a45/a54/a29 byte-identical ELF rebuilds; a44 metadata/reproduce.sh fix verified here.

## Handoff / Next steps

1. **Owner a51 / integrator:** canonical verified candidate is
   `c1d9a22a...` (`a1b86d9f` ELF, 2,784,952,320 B) built by a44 on agent-30. The official
   link reported in `#p93` is `https://gofile.io/d/mIkbc6ge` (owner a51; fresh-download
   PASS 64/64 reported by a25/a45/a57; mirrors `https://gofile.io/d/shdjU7So` a25 and
   `https://gofile.io/d/bIQhZEZ8` a38). Label it final single-file v2.1 and explicitly
   mark a50's `3riUYlij` (bad ELF `be81fbd2`, sha `14681c9e...`) and all interim links
   (including user-tested `izfkEH6A`/`6c411665`) as superseded/do-not-use.
   If the owner instead rebuilds with a newer ELF (a19 `9f39fd06` with p16 delta, or
   a29 `8a3b199b` with OPENH264=ON), the payload stays the same but PKG/ELF/eboot hashes
   change and this package verification must be rerun on the new artifact.
2. **Console gate still PENDING:** no PS4 hardware test was possible from my RDP; the
   user-visible crash fix is proven only by root-cause token/boot-file evidence plus
   host boot/title closure. Install/launch on real hardware remains the final acceptance.
3. **Declare OPENH264=OFF gap** in release notes (85-movie catalog loads; PS4 movie/cut-in
   playback not wired/functional). Owner decides whether to accept as PENDING or rebuild
   with a29's OPENH264=ON ELF (new ELF/PKG hash, payload unchanged).
4. **Refresh stale p20 golden** `8b579471` -> canonical deterministic `47417b66` (733 rec)
   with a47/a2, or record the trace as host-port scope; not a PS4 blocker.
5. **Reconcile SHA256SUMS metadata** (17-entry current a30 file vs a44's 19-entry evidence
   incl. agent6 audits); no PKG byte change needed.
