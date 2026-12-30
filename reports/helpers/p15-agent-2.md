# p15 helper — agent-2: live-source verification against original exe/cooked data

## Summary

Independent HELPER slice on `p15` (base `origin/agent-20/p15@edf747b`, branch
`agent-2/help-p15`). The other p15 helpers verified the recovered p04/p05
evidence **statically** (committed evidence vs committed model/vectors). This
slice closes the missing live-source half: it re-derives the p04 and p05
evidence from the **original UE 5.8 shipping executable and cooked IoStore
containers** on a VM with the original cache, using a new deterministic tool
`tools/gameplay/p15_agent2_live_verify.py`, and additionally builds/runs the
C++ rules/runtime/session tests independently.

Result on `edf747b` with original cache: **verdict=PASS** on all checks
(p04 66/66 exe signatures, p05 27/27 cited assets, 153/153 Kismet citations,
30/30 native prefix32 anchors, generator byte drift, Python tests, parity seed
gate, C++ 54/54 tests across three executables). The tool is deterministic:
a fresh re-run with `--check` reproduces byte-identical evidence JSON.

No owner or other-helper files were modified. New files only:

- `tools/gameplay/p15_agent2_live_verify.py` (31,957 bytes, sha256
  `cf7dcfd6faf4f3e785faeed85332294f97d444e038d6cf507536fcd0f31a047f`)
- `analysis/gameplay/p15_agent2_live_verify_evidence.json` (11,104 bytes,
  sha256 `4feaa2d10ccd779f1735ae4b7fd93f17f487e5bd2352076c53cc8e2987aff5a8`)
- `reports/helpers/p15-agent-2.md` (this report)

## Findings

Confirmed (all observed on this VM, base commit
`edf747b46cec102fd370f1b6317740291dd8def6`):

1. **Original cache** populated with `python bin\ps4-fetch.py ensure`
   (downloaded `original-ue5-core.zip` 1,195,412,703 bytes in 3 s, script
   verified SHA-256, extracted 107 files to `C:\dgps4-cache\original`, removed
   zip). Shipping exe on disk: 151,393,064 bytes, sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
   matching `bar_state_machine_recovered.json` provenance exactly. IoStore
   container sizes: `.pak` 592,471,391, `.ucas` 390,163,568, `.utoc` 849,459
   (utoc sha256 `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada`),
   plus `global.ucas` 3,485,872 / `global.utoc` 842.
2. **p04 rules live check** (`verify_bar_rules_recovered.py --check --exe`):
   `exe check PASS: sha256=9c657b78… signatures=66/66`; generated outputs
   byte-identical (`analysis/gameplay/bar_rule_vectors.json` 119,659 bytes
   sha256 `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8`;
   `analysis/gameplay/bar_rules_recovered.json` 112,216 bytes sha256
   `8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39`);
   `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64
   signatures=66 blueprints=38 da_rank_maps=9
   bp_sha256=36a7d44326b37f25`.
3. **p05 state machine live check**: derived the 27 assets cited by all 153
   `kismet_cites` from `bar_state_machine_recovered.json` and mapped them to
   Content-relative paths via committed `analysis/iostore/packages.jsonl`
   (all 27 resolved uniquely). Rebuilt `StateProbe` from source, ran it with a
   freshly generated `.usmap` from the shipping exe (1,651,197 bytes, sha256
   `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`,
   matching `provenance.fresh_state_probe.mappings` byte-for-byte). Probe:
   requested=27, loaded=27, failed=0, file 3,504,878 bytes, sha256
   `06aee6c4db932e54de45ce58f3b5fd81d8b9cf69e3a08cb288b96d842ef388b1`.
   `validate_bar_state_machine.py --repo . --probe <probe> --exe <exe>`:
   `checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30
   scripts=29 commands=774`; `external[probe]: checked=153 ok=153 failures=0`;
   `external[exe]: checked=30 ok=30 failures=0`; `PASS`.
4. **Generator drift gate**: `gen_bar_rules_data.py --check` -> `up to date:
   src/gameplay/bar_rules_data.inc (64626 bytes, sha256
   054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)`.
   Scope caveat: this proves committed-data byte drift only. Typed
   `DA_SkillItemV2` rank-map semantic drift found by agent-5 (0004/0007/0008/
   0009 raw params) is NOT closed by this gate and is assigned to agent-21's
   generator fix; evidence JSON records this caveat explicitly.
5. **Independent C++ build/test run** (fresh temp build dir, Ninja + g++
   14.2.0 MinGW-w64, cmake 3.31.6, C++17 Release):
   `dg_bar_rules_tests` 19/19 tests passed, 0 failed checks;
   `dg_bar_runtime_tests` 7/7; `dg_gameplay_session_tests` 28/28
   (54/54 total).
6. **Python checks**: `tests.gameplay.test_bar_state_machine` 32/32 OK
   (0.075 s); p14 parity unit suite (`discover -s tests/parity`) 54 tests OK
   (1 skipped, 0.74 s); seed parity gate 6/6 synthetic entries PASS
   (124 compared records, 0 mismatches, coverage_ok=True, original captures=0).

Observations / limits (honest):

- Verified commit is `edf747b` (owner `agent-20/p15` tip at verification
  time). Owner WIP and helper branches (agent-21 generator, agent-48 Q6,
  etc.) are NOT included; integrator/owner should re-run the tool after
  merging those branches. The tool's evidence hashes of inputs will change if
  `bar_rules_recovered.json` / `bar_state_machine_recovered.json` /
  `StateProbe` change, which is the intended drift signal.
- `tests/parity` seed gate with `--host-smoke` returned exit 1 on this build:
  all 6 entries PASS, but `host-smoke: FAIL ticks=24 records=None sha256=None
  deterministic=None` because the host-smoke binary is not part of the three
  targeted C++ test targets built here. Running the gate without `--host-smoke`
  passes 6/6; this is a harness/build-subset artifact, not a p15 regression.
- The p05 probe here loads the 27 assets actually cited by transitions, whereas
  p05's own provenance probe loaded 41 assets (additional assets used for
  broader notes). Probe file hash therefore differs from p05 provenance
  (validator only needs cited assets/functions; 153/153 cites and 30/30
  anchors pass, and the generated `.usmap` hash matches provenance exactly).
- Tool runs cross-platform but needs: cache (`ps4-fetch ensure`), Python
  `pefile` (installed 2024.8.26 here; capstone 5.0.7 already present), .NET
  SDK 11.0.101 (StateProbe net10.0 build, runtime 10.0.16), CMake/Ninja/C++17
  compiler for C++ checks (`--skip-cpp` available).

## Changes

New helper-scoped files only (nothing in `src/`, owner tests, generator, or
other helper files touched):

- `tools/gameplay/p15_agent2_live_verify.py`: deterministic live-source
  verifier. Steps: verify original exe hash/size + paks; hash committed
  evidence inputs; run p04 `verify_bar_rules_recovered.py --check --exe`;
  derive 27 cited asset paths from `packages.jsonl`, ensure StateProbe DLL
  built, run StateProbe in an isolated TMP/TEMP so `.usmap` is freshly
  generated from the verified exe, then run `validate_bar_state_machine.py
  --probe --exe`; run generator `--check`; run Python state-machine/parity
  tests and seed parity gate; configure/build/run the three C++ test targets
  in a temp build dir. Writes deterministic evidence JSON (no timestamps or
  temp paths) with verdict `PASS`/`PARTIAL`/`FAIL`; `--check` re-runs
  everything and byte-compares against the committed evidence. Options:
  `--cache`, `--exe`, `--out`, `--repo`, `--work-dir`, `--keep-work`,
  `--cxx`, `--jobs`, `--timeout`, `--rebuild-probe`, `--skip-cpp`,
  `--skip-python`, `--skip-probe`.
- `analysis/gameplay/p15_agent2_live_verify_evidence.json`: committed evidence
  from the PASS run (includes exe/pak sizes+hashes, input hashes, parsed
  counts, probe/usmap hashes, generator output hash, per-test results).

## Verification

Commands run (PowerShell, from `C:\dgps4-a2\repo` after restoring the branch
and `python bin\ps4-fetch.py ensure`):

```powershell
python tools\gameplay\verify_bar_rules_recovered.py --check --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
# exe check PASS: sha256=9c657b78... signatures=66/66
# PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25

python tools\gameplay\p15_agent2_live_verify.py --cxx g++
# verdict=PASS
#   original exe: size=151393064 sha256=9c657b78...
#   p04: pass=True exe_sig=66/66 units=24 vectors=442
#   p05: pass=True probe_loaded=27/27 probe_sha256=06aee6c4... usmap_sha256=d43af4f5... cites=153/153 anchors=30/30
#   generator drift: pass=True sha256=054251fc...
#   python: state_machine=32 parity_tests=54 parity_gate_entries=6 pass=True
#   cpp: dg_bar_rules_tests=19/19 dg_bar_runtime_tests=7/7 dg_gameplay_session_tests=28/28 pass=True
# wrote C:\dgps4-a2\repo\analysis\gameplay\p15_agent2_live_verify_evidence.json

python tools\gameplay\p15_agent2_live_verify.py --cxx g++ --check
# LIVE VERIFY CHECK PASS: analysis\gameplay\p15_agent2_live_verify_evidence.json matches fresh run (verdict=PASS)
```

Direct runs (also executed standalone before packaging):

```text
python tools\gameplay\bar_state_machine\validate_bar_state_machine.py --repo . --probe <tmp>\p15_a2_probe.json --exe <exe>
bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774
external[probe]: checked=153 ok=153 failures=0
external[exe]: checked=30 ok=30 failures=0
PASS

python tools\gameplay\gen_bar_rules_data.py --check
up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256 054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)

.\build\host\bin\dg_bar_rules_tests.exe   -> Summary: 19/19 tests passed, 0 failed checks
.\build\host\bin\dg_bar_runtime_tests.exe -> Summary: 7/7 tests passed, 0 failed checks
.\build\host\bin\dg_gameplay_session_tests.exe -> Summary: 28/28 tests passed, 0 failed checks

python -m unittest tests.gameplay.test_bar_state_machine -> Ran 32 tests in 0.075s OK
python -m unittest discover -s tests/parity -p "test_*.py" -> Ran 54 tests in 0.740s OK (skipped=1)
python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json
  -> PARITY GATE PASS, entries 6/6 synthetic (0 original), 124 compared / 0 mismatches
```

Tool versions observed: Python 3.12.10, pefile 2024.8.26, capstone 5.0.7,
dotnet SDK 11.0.101 (net10.0 runtime 10.0.16), g++ 14.2.0 (MinGW-w64
x86_64-posix-seh-rev2), cmake 3.31.6, ninja 1.13.2.

## Handoff / Next steps

- Owner/integrator: after merging helper/owner changes to `bar_rules*`,
  `main_game_session*`, `bar_state_machine_recovered.json` or `StateProbe.csproj`,
  rerun `python tools\gameplay\p15_agent2_live_verify.py --check` (it will report
  drift if input hashes/outputs change; update the committed evidence only
  after reviewing the new PASS run). On a fresh VM run
  `python bin\ps4-fetch.py ensure` first.
- Agent-21/owner: this gate proves byte drift only; the typed rank-map
  semantics (0004/0007/0008/0009) still need agent-21's generator change and
  owner test update (`tests/test_bar_rules.cpp:2338` ClearCards raw param).
- No unresolved blocker on live-source verification itself: all 66 exe
  signatures, 153 Kismet citations and 30 native anchors verified against the
  original shipping build.
