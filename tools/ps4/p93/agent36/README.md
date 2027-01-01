# p93 agent-36 release-delivery truth gate (v2.1 single-file)

`verify_release_delivery_agent36.py` is an independent, fail-closed, stdlib-only
auditor for the *release delivery* of the canonical Drunken Goddess Reflux PS4
fake PKG v2.1. It does not rebuild PKGs, extract payloads, download or upload
bytes, and it does not call other helpers' verifiers.

## Canonical pins

| item | value |
| --- | --- |
| PKG | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54` |
| ELF | sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B |
| eboot | sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, 6,904,240 B |
| source tree | `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967` (p95+p87) |
| metadata pins | build-info `2f973fc0…` (2,776 B), package-report `acecfb6f…` (272,190 B), reproduce.sh `7f539d3a…` (96,268 B) |
| staging | 321 extras / 423 staged / 96 assets / 191,388,946 extra B; uniform720 manifest `370f53cf…` (292,017 B) in 3 copies; 7 shaders set `8cfd506e…`; boot pins `f65d1295`/`f393fbe3`/`a706f8b9` |
| pkg_validate | 28 OK / 0 FAIL; listentries 14; pkg_extract 421/421; SFO `f8b6ad25…` |

Hard-denied identities (prefix): `9fa31ab5` (v2.0), `6c411665` (interim crash
TEST package), `50899a05` (stale split candidate), `14681c9e` (withdrawn bad-ELF
gofile), `625189d9`, `e68992e0`, `85696293`, `6a334b32`, `be81fbd2`,
`d6942f9a`, `277b75e1`, `f5f288ed`. Hard-denied delivery links: gofile pages
`3riUYlij`, `bVwEg0pt`, `izfkEH6A`. Hard-denied label tokens: `TEST-INCOMPLETE`,
`TEST-ONLY`, `NOT-RELEASE`, `INTERIM`, etc.

## What it checks

* **Metadata bundle** (`--metadata-dir`): exact file hashes/sizes of the a44
  build metadata; `package-report.json` structure (status/mode/dry-run, PKG/ELF/
  eboot identity, 321 extras, 3 boot pins, 3 manifest copies, 7 shader pins,
  stale manifest `1df0c144` absent, pkg_validate 28/0, listentries 14, extract
  421/421, bundle reference `bundle-uniform720-v2`); `build-info.txt` (all
  provenance pins, split_release=0, extra_file_count=321, prepare manifest
  `370f53cf`); `reproduce.sh` (`repo_commit_at_build=5ad3c14a…`, mode full,
  split disabled, observed.* equals pins, 313 `extra_file_at_build` lines equal
  the staged extras minus 7 shaders + `assets/prepared_movies_manifest.json`);
  `SHA256SUMS.txt` (format, duplicates, required entries, pinned hashes, local
  file match; warns on unlisted files present in the dir).
* **Optional ELF / eboot byte scans** (present in metadata dir or `--elf` /
  `--eboot`): hashes/bytes/magic, zero host tokens, exactly one NUL-wrapped
  `/app0/assets/shaders` token (defeats the `C:/Program Files/Git/app0/...`
  substring trap), eboot `4f153d1d` clean tokens.
* **Optional `--pkg`**: streaming sha256/bytes/magic, matches report + sums.
* **Delivery JSON** (`--delivery-json`, `dgps4.p93.final-delivery/1` shape or
  flexible aliases): single `.pkg` name (no `.part-*`), canonical bytes/sha256/
  md5, label/filename clean, https download page, no forbidden links/hashes,
  consistent mirrors, canonical embedded ELF and uniform720 manifest.
* **Owner report** (`--report`): full canonical PKG/ELF hashes, size, manifest,
  tree commit, no withdrawn artifacts/test label, OpenH264/movie-decode gap
  documented, console PENDING documented, no unchecked checkboxes.
* **GitHub release** (`--check-github-release`): public API tag
  `ps4-fake-pkg-v2.1`; missing (404) is PENDING, not PASS. When present: not
  draft, body cites canonical hashes and documents gaps, no withdrawn hashes or
  TEST labels, no split-part assets, single full `.pkg` asset (if any) must
  match bytes/digest, metadata asset sizes pinned.

## Modes / exit codes

* `--mode artifact` (default): metadata audit. `0` PASS, `1` FAIL, `5` PENDING.
* `--mode delivery`: also requires `--delivery-json`. Missing delivery JSON is
  PENDING (`5`), contradictions are FAIL (`1`).
* `--mode final`: requires `--delivery-json`, `--report`, and
  `--check-github-release`; any missing/unpublished requirement yields
  `PENDING_FINAL` exit `5` — never a fake PASS.

## Usage

```powershell
python tools\ps4\p93\agent36\verify_release_delivery_agent36.py `
  --metadata-dir analysis\release_gate\p93_agent36\snapshot_a30_a44_out `
  --out-json analysis\release_gate\p93_agent36\canonical_metadata_audit.json

python tools\ps4\p93\agent36\verify_release_delivery_agent36.py `
  --metadata-dir analysis\release_gate\p93_agent36\snapshot_a30_a44_out `
  --mode final --delivery-json <final_delivery.json> --report reports\tasks\p93.md `
  --check-github-release --out-json <audit.json>

python -m unittest tools.ps4.p93.agent36.test_verify_release_delivery_agent36 -v
```

The committed `snapshot_a30_a44_out/` holds the four metadata files copied from
agent-30 `work\p93_a44_final_p95p87\out` at 2027-01-01T00:43Z (no binaries,
no game files) and is also the positive fixture for the 63 unit/negative tests.
