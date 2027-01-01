# p93 helper agent-14 tools — final single-file v2.1 build, ELF review, original-game comparison

This directory holds the reproducible inputs/scripts for agent-14's p93 work:

| File | Purpose |
| --- | --- |
| `build_elf_clean.sh` | Rebuild a clean-shader-default PS4 GNM ELF from any checked-out tree (`MSYS2_ARG_CONV_EXCL=*`; validates zero `C:/` strings and one `/app0/assets/shaders` in the output). |
| `run_build_final.sh` | Exact environment used for the fixed-ELF single-file v2.1 PKG build (`final_out3`). Adapt the a14-local `C:/dgps4-a14/...` paths to rerun elsewhere. |
| `make_evidence.py` | Recomputes `reports/evidence/p93/agent14/{original_comparison,uniform720_verification,elf_review}.json` from local originals/cache. |
| `patch_buildinfo.py` | Patch applied to the a14 build tree's `scripts/ps4/ci/build-ps4-full-package.sh` so `build-info.txt` reports `extra_file_count` from `staging.extra_asset_file_count` (321) and `prepared_movies_manifest_sha256` from the staged manifest. |
| `extra_files_313.tsv` | 313 `HOST<TAB>STAGE_REL` lines used with the a30 `--extra-file-list` patch to stage the analysis/data/atlas extras (321 total extras incl. 8 bundle-side extras). |

## Clean ELF builds (agent-14, LLVM 20.1.8, OpenOrbis v0.5.4, libopengnm.a `fd82adff…`)

| Tree | ELF sha256 | Bytes |
| --- | --- | --- |
| `origin/agent-2/p95@a900566a` | `950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8` | 8,539,832 |
| `origin/agent-1/help-p95@5ad3c14a` (a900566a + p87) | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | 8,561,560 |
| copied from a30 `p93_fix_agent45` (`ef7b95f4` + 5 p28 files) | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | 8,424,520 |
| PRE-FIX `ef7b95f4` build (unshippable) | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | 8,424,520 |

Both a900566a and 5ad3c14a clean rebuilds are byte-identical to agent-44's
independent a45 builds. The pre-fix ELF is rejected because its compile-time
shader default is the MSYS-mangled host path
`C:/Program Files/Git/app0/assets/shaders` (ELF offset 0x531030) which makes
`prepareTitle()` → `load_stage("clear.frag.sb")` fail on PS4.

## Final candidate produced by agent-14

`C:\dgps4-a14\work\p93\final_out3` (withdrawn-for-delivery-by-owner; a clean
independent candidate):

- `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` — 2,784,821,248 B
  sha256 `3cdf79617d25a2f960d1e42796fdcca5feacee533e43753ae51cc642956f98cf`
- embedded ELF `f5f288ed…` (clean shader dir), eboot `09f24398…`, oelf `1782b8aa…`
- 321 extras (`extra_asset_file_count=321`, `extra_file_count=321`),
  manifest `370f53cf…` (prepared_movies_manifest.uniform720.json), 7 shaders
  `8cfd506e…`, 3 boot pins exact, `pkg_validate` 28 OK / 0 FAIL,
  `pkg_extract` 421/421, `split_release=0`.
- Host boot slice on the extracted tree: `ok=true`, `reached_title=true`,
  `trace_hash=f476557f2ade1144`; simulated interim 318-extra shape (stale
  manifest `1df0c144…`, no boot pins): `AssetMissing: missing asset: Boot.umap`.

Evidence: `reports/evidence/p93/agent14/` and
`reports/helpers/p93-agent-14.md`.

## Canonical selected artifact verified by agent-14

Owner-selected canonical `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(2,784,952,320 B, p95+p87 tree `5ad3c14a`, clean ELF `a1b86d9f…`) was copied
from a30 to `work/p93/canonical_c1d9a22a` and verified on agent-14:

- agent-12 verifier `e9e2b904` with `--declared-elf-sha256 a1b86d9f…`:
  157/157 PASS (`reports/evidence/p93/agent14/agent12_verify_canonical_evidence.json`);
- host boot slice on the verifier-extracted tree: `ok=true reached_title=true
  final_phase=title ticks=2482 trace_hash=f476557f2ade1144`
  (`boot_canonical_summary.json`, `boot_canonical_trace.txt`);
- canonical eboot/oelf provenance reproduced from my independent `5ad3c14a`
  ELF build (`canonical_eboot_provenance.json`).

Verifier note: `e9e2b904` hard-pins `f5f288ed` for the default ELF; for the
canonical `a1b86d9f` artifact pass `--declared-elf-sha256 a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`.
