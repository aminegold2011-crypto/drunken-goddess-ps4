# par07 P07-D evidence (agent-23)

Subject: corrupt / missing / legacy save handling, original shipping loader
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
vs candidate port commit `a520f1f10b4615923f5560f90e2937974afea171`
(`origin/agent-2/p95` tip; worktree `C:\dgps4-a23\work\par07_a23\cand`).

## Files

| File | Bytes | sha256 | Purpose |
|---|---:|---|---|
| `p07d_probe_results.json` | 103,218 | `1a3de89e89813b52b751f37b7ff8a279489d9e8164b07867a0b545768b341202` | full probe output (variants, C++/Python results, paths, runtime cases) |
| `p07d_probe_stdout.txt` | 7,125 | `c956cd13589737206a8b4a73488cd27a54bbc04be75e960a8fd9084816c4dd80` | human-readable digest printed by the probe |
| `candidate_tests.txt` | 3,458 | `53c8942358ed5d77a24ad47b7561c049f6806d1f3cccfae7947c8a388c0a501f` | candidate build/test baseline reproduced on a520f1f1 |

Tool (committed on this branch):

- `tools/ps4/par07/agent23/probe_p07d.py`
  (sha256 `f3dfcdb48478539105c173dc75e4e4e64acc9444032474df11f382a6df138b20`)
- `tools/ps4/par07/agent23/probe_cpp.cpp`
  (sha256 `d2e686d21cdf56f4b5d3a6dc88e14de5d07a2c7ec339aa8ed4d771f52027e8ed`)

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
one JSON. It is deterministic for a fixed candidate commit and fixture set.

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
