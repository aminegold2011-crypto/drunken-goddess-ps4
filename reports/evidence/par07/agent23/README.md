# par07 P07-D evidence (agent-23)

Subject: corrupt / missing / legacy save handling, original shipping loader
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
vs candidate port commit `a520f1f10b4615923f5560f90e2937974afea171`
(`origin/agent-2/p95` tip; worktree `C:\dgps4-a23\work\par07_a23\cand`).

All files under this directory are pinned byte-exact by the local
`.gitattributes` (`* -text`): the sha256 values below are the SHA-256 of the
committed/checked-out bytes (LF line endings). The first helper commit quoted
the pre-commit Windows CRLF working-copy hashes for the three `.txt/.json`
evidence files (`103,218`/`1a3de89e…`, `7,125`/`c956cd13…`,
`3,458`/`53c89423…`); those files were normalized to LF on commit, so those
old numbers did not match the committed blobs. Corrected here and in the
report, and `.gitattributes` now prevents any future EOL rewrite.

## Files

| File | Bytes | sha256 | Purpose |
|---|---:|---|---|
| `p07d_probe_results.json` | 100,372 | `ae8e8458b7f221b171bb34dcb8caba0c03f84d18cd2534c96e8a88abc0fa1f12` | full probe output (variants, C++/Python results, paths, runtime cases) |
| `p07d_probe_stdout.txt` | 7,076 | `00bdb28cc642dd4c44d003cb9c038d91b43913cbd26205c332e40512c33de6b1` | human-readable digest printed by the probe |
| `candidate_tests.txt` | 3,387 | `9d2fbd23a0588c9b17bbeeb6213a2edb9a9c2440b8e0a56a8f62eb99ac4f56d9` | candidate build/test baseline reproduced on a520f1f1 |
| `rerun_20270101/p07d_probe_results.json` | 98,267 | `9b714c5a312ea4774d352861c16e090fff9dbb40448ac2cb784bd87721d3c9b0` | fresh-RDP re-run on 2027-01-01 (clean worktree `cand_fresh` @ a520f1f1, preserved `build-par07` artifacts) |
| `rerun_20270101/stdout.txt` | 7,046 | `4c647f2c43a9f0de060bf2cb386634c25595f6b0b4428b281c2d30f5d4814c28` | stdout of the fresh-RDP re-run |
| `rerun_20270101/compare.py` | 1,177 | `ee8e5b9671849b0a584a1294f9eabf4f96c0831be146b18de798d84a848720bc` | semantic diff script: committed JSON vs re-run JSON |

Tool (committed on this branch):

- `tools/ps4/par07/agent23/probe_p07d.py`
  (sha256 `f3dfcdb48478539105c173dc75e4e4e64acc9444032474df11f382a6df138b20`)
- `tools/ps4/par07/agent23/probe_cpp.cpp`
  (sha256 `d2e686d21cdf56f4b5d3a6dc88e14de5d07a2c7ec339aa8ed4d771f52027e8ed`)

## Fresh-RDP reproduction (2027-01-01 resume)

The first session delivered commit `0c24f5cb` and then hit the provider free
limit before board validate/helper-done. The resumed session created a clean
worktree `work\par07_a23\cand_fresh` at `a520f1f1` and re-ran the probe against
the preserved candidate build artifacts:

- `build-par07\bin\dg_runtime.exe` 4,442,516 B sha256 `0a19393ec774974a032323021886d67131f7282098f7c041a55e461fbb7ae887`
- `libdg_save.a` 1,366,348 B `dd832cc9864647106550c3ceb4644d362cdffb6681423bf9b381edacebcdc3d0`
- `libdg_persistence.a` 411,558 B `3e41bb3b6e99ae3b49dfdcb2ab4ed119d2599c3946a83dd476de7061a728ae0d`
- `libdg_platform.a` 223,384 B `10f592d41eb5c987a0597ab1adc93088e8ba4644a5f17a5046c0497e1f92b7ff`
- `libdg_core.a` 290,564 B `5fd7bb6116c2d1aa7e5a5545e433f97fc7e87de4ab71cd5594e27778b6144b23`

Command (rc=0):

```powershell
python repo\tools\ps4\par07\agent23\probe_p07d.py `
  --candidate work\par07_a23\cand_fresh `
  --build-dir work\par07_a23\cand\build-par07 `
  --runtime-exe work\par07_a23\cand\build-par07\bin\dg_runtime.exe `
  --out work\par07_a23\rerun\p07d_probe_results.json `
  --work work\par07_a23\rerun\run
python -X utf8 work\par07_a23\rerun\cmp2.py `
  repo\reports\evidence\par07\agent23\p07d_probe_results.json `
  work\par07_a23\rerun\p07d_probe_results.json
# -> all diffs 115 semantic diffs 0
```

All 115 raw diffs are absolute path strings (`cand` vs `cand_fresh`, temp vs
work scratch dir, relative vs absolute `dg_runtime.exe` argument) or the
`python -m unittest` elapsed-time line; no protocol/verdict/hash field
differs. The five host test executables re-run on the restored build gave the
same counts (693 checks, 31 tests/1186 checks, 25/25, 26/26, PASS).

## Reproduce

```powershell
# candidate worktree at a520f1f1, configured + built (tests ON):
#   cmake -S . -B build-par07 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++
#   cmake --build build-par07
cd C:\dgps4-a23\work\par07_a23\cand
python C:\dgps4-a23\repo\tools\ps4\par07\agent23\probe_p07d.py `
    --candidate . `
    --out C:\Users\RDP\AppData\Local\Temp\opencode\par07_a23\p07d_probe_results.json `
    --work C:\Users\RDP\AppData\Local\Temp\opencode\par07_a23\run
```

The script compiles `probe_cpp.cpp` against the candidate's
`build-par07/lib/libdg_{save,persistence,platform,core}.a`, creates derived
fixtures under `--work\variants` (never inside the candidate worktree), runs
`build-par07/bin/dg_runtime.exe` in isolated temp save/config trees, and writes
one JSON. Note: the probe opens output files in Python text mode on Windows, so
on Windows the freshly written JSON/text has CRLF; normalize to LF before
hashing against the committed values (or compare semantically with
`rerun_20270101/compare.py`).

## Original-behaviour provenance

- Static disassembly facts are quoted with VAs from the shipping exe above:
  loader core `0x142890130..0x1428905a1`, legacy scan/migration `0x1461b0cf0`,
  slot path builder + lazy legacy call `0x1461b1090` / `0x1461b1246`.
- Live original-loader observations (`c_ver4` accepted, `d_ver2` rejected,
  `g_badmagic` rejected, `h_badclass` rejected, etc.) are **owner (agent-34)
  probe31 observations**, inherited from `reports/tasks/par07.md`; raw probe31
  logs on agent-51 could not be retrieved from this RDP (`ssh agent-51`
  timed out). They are labelled `owner-probe31` in the JSON.
- Original *game-level* behaviour (what `BCS_UserSettingsSubsystem` does after a
  corrupt/newer `SystemData.sav`, INI corruption handling) was not
  disassembled or live-probed here and is marked UNPROVEN, not claimed as a
  mismatch.
