# P93-07 — runtime merge provenance + staging verifier (agent-6 helper)

`verify_runtime_merge_agent6.py` is a stdlib-only, fail-closed verifier for the
merged PS4 runtime and the v2.1 `/app0` package staging. It answers three
independent questions; each mode can be run alone and prints a deterministic
JSON report plus a PASS/FAIL verdict.

| Mode | Question | Exit 0 | Exit 2 |
|---|---|---|---|
| `source` | Is this merged source tree the canonical post-p86/p20/p87 state? | exact pins + structural checks pass | any stale blob, synthetic hook, bad entry wiring, host shader path |
| `elf` | Is this PS4 ELF payload crash-free and current? | clean shader default + runtime markers + not stale/bad | known-bad or stale-source sha, host path, missing markers |
| `artifact` | Is this stage/extracted `/app0` tree a complete v2.1 package? | all boot/movie/shader/p86/shape/eboot/build-info checks pass | any missing/tampered file, unpinned manifest, bad ELF anchor |

Exit code `1` is reserved for usage/IO errors.

## Canonical identity (2027-01-01)

- **Source tree**: `origin/agent-1/help-p95 @ 5ad3c14a` = p95 tip `a900566a`
  (p86 `3249452b` scoring + p20 `48388701` session + p90 scoring_ui cleanup)
  plus p87 level/cost/rule-0002 wiring. `source` also accepts `origin/agent-2/p95`
  (`a900566a`, without p87) as the alternate, and **fails** `ef7b95f4`
  (stale pre-p86 scoring/UI + synthetic `victory_coin_reward = 100` hook).
- **ELF**: `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B, built from `5ad3c14a`, clean `/app0/assets/shaders` default).
  Alternate `950c7ed0...` (from `a900566a`, no p87, 8,539,832 B) passes.
  `f5f288ed...` (crash-fixed but built from stale `ef7b95f4`) is
  rejected as stale-source; `be81fbd2...`/`d6942f9a...` (MSYS-mangled
  `C:/Program Files/Git/app0/assets/shaders`) are rejected as known-bad.
- **Manifest**: canonical uniform720 prepared-movies manifest
  `370f53cf...` (292,017 B, 85 movies, 118,386,369 B output, pack digest
  `a670e088`, source manifest `5a3c8e2b`). The regenerated `1251bc9d...` has
  identical semantics but is not the pinned artifact; pass
  `--allow-manifest-sha <sha>` to accept it explicitly (semantic checks still
  run).
- **Staging**: 3 boot files, 7 GNM shaders (`shader-manifest.json` =
  `8cfd506e...`), 21 p86 data inputs (scoring anchor `5a9e1baa...`), stage 423
  files (extract 422 incl. `sce_sys/keystone`).

## Usage

```powershell
# merged source tree from git (no checkout needed)
python tools/ps4/p93/agent6/verify_runtime_merge_agent6.py source `
    --git-repo repo --git-ref origin/agent-1/help-p95 --json out/source.json

# or from a work tree
python tools/ps4/p93/agent6/verify_runtime_merge_agent6.py source --source-dir C:\tree

# ELF payload
python tools/ps4/p93/agent6/verify_runtime_merge_agent6.py elf --elf drunken_goddess.elf

# package stage / extracted uroot (optionally with build-info and ELF)
python tools/ps4/p93/agent6/verify_runtime_merge_agent6.py artifact `
    --root ...\extract\uroot --build-info ...\build-info.txt --elf ...\drunken_goddess.elf
```

`--json <file>` writes the full check list + evidence dict; `--quiet` suppresses
the PASS summary line (failures and `--json` remain). The `artifact` mode
auto-detects stage (`sce_sys/param.sfo` + `pkg.gp4`) vs extract
(`sce_sys/keystone`).

## Notes / limitations

- The `artifact` mode reads `assets/manifest.json` + `assets/packs/*.pack`
  (zlib inflate) to verify the 21 p86 inputs and re-extract `gameplay/scoring`;
  it does not run the PKG tool or parse `.pkg` containers — audit a mounted
  stage or an extracted `uroot`.
- `build_info.elf_sha_not_stale_source` fails any package built from
  `f5f288ed` (stale `ef7b95f4` source); `elf` mode does the same for the ELF
  itself. With `--build-info`, the v2.1 metadata lines `extra_file_count=321`
  and `prepared_movies_manifest_sha256=370f53cf...` are required, and the
  build-info ELF/eboot anchors must match the audited files.
- A canonical package passes 43/43 checks on both the stage root and the
  extracted `uroot` (with `--build-info` and `--elf`); `elf` mode passes 10/10.
- No original game files are embedded or required: all pins are hashes of
  derived source/data blobs, and the unit tests use synthetic fixtures.

## Tests

```powershell
python -m unittest discover -s tests/ps4/p93/agent6 -p "test_*.py" -v
```

25 tests cover: clean source pass, re-hashed synthetic hook rejection, hook
regex, entry wiring, stale scoring diagnosis, bad shader default, git blob
getter, CLI JSON source evidence, synthetic ELF classification
(bad/stale/canonical/size/sha/markers), eboot host path, pack zlib/block
extraction, stage + extract fixtures, missing boot file, corrupt movie/shader,
manifest pin override, build-info ELF anchors, required v2.1 build-info
metadata, and scoring anchor mismatch.
