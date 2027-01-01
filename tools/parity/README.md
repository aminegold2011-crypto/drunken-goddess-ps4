# tools/parity — golden trace parity harness (p14)

Standard-library Python 3 tooling shared by the original-game capture tasks
(p02/p49/p50), the port replay emitters (p51/p20), the p15–p20 implementation
tasks, p52 screenshot diff and CI. Normative documentation:
[`docs/parity.md`](../../docs/parity.md).

## Layout

| path | role |
|---|---|
| `schema.py` | `dg-parity-trace-v1` JSONL schema, strict parser/validator, canonical writer |
| `diff.py` | deterministic trace diff + tolerance profiles (`exact`, `numeric`, `runtime`) → `dg-parity-diff-v1` |
| `goldens.py` | golden corpus manifest (`dg-parity-golden-index` v1) loader/validator/add/remove |
| `runner.py` | replay specs (`dg-parity-replay-v1`) and producers: `synthetic-vector`, `dg-runtime` (real host runtime adapter), `command` (external JSONL emitter) |
| `run_parity.py` | CLI (`schema`, `validate`, `validate-manifest`, `add-golden`, `diff`, `replay`, `host-smoke`, `gate`) |
| `make_synthetic_goldens.py` | deterministic generator for the synthetic unit-vector seed corpus |
| `fix12_script_command_spec.py` | fix12/agent-49 independent decoded script-command spec + original-exe PE/VA anchor cross-check for the six result/session scripts (`dgps4.fix12.script_command_spec/1`; evidence `reports/evidence/fix12/agent-49/fix12_script_command_spec.json`; tests `tests/parity/test_fix12_script_command_spec.py`) |
| `fix12_condition_default_probe.py` | fix12/agent-49 original-exe ctor byte proof that omitted `Value` on Op/Value conditions (`BCS_ChobiCondition_RemainLife` 0x144d92740, `GameLevel` 0x144d91930, `ChallengeBGMLevel` 0x144d90a20, `CurrentPhase` 0x144d90c90, `FamTableLevel` 0x144d916e0, `CBS_Condition_ResultIndex` 0x14448f6f0) defaults to 1 (`Op=0` Equal), plus decoded propertyless-usage table (`dgps4.fix12.condition_default_probe/1`; evidence `reports/evidence/fix12/agent-49/fix12_condition_default_probe.json`; tests `tests/parity/test_fix12_condition_default_probe.py`) |
| `fix12_agent40_retry_writers_probe.py` | fix12/agent-40 F6 producer-side original-exe probe: `.rdata` name/thunk entries for `AsyncSaveData`/`DeleteSaveData`/`Prepare*FromTitle`/`ResetProgressForNewGame`, 115 byte anchors + 19 rel call-target checks + `.pdata` chains + rel32 xrefs, subsystem flag writer sites (`+0x3f0` only writer `0x144e134b7`) vs progress-object decoys, optional Capstone writer audit, and 16-case post-`ResetProgressForNewGame` → `GetRetryOpenLevelOptions` outcome table (`dgps4.fix12.retry_writers_probe/1`; evidence `reports/evidence/fix12/agent-40/retry_writers_probe.json` + disasm; tests `tests/parity/test_fix12_agent40_retry_writers_probe.py`) |
| `fix12_agent40_isfamoverkill_exe_probe.py` | fix12/agent-40 independent original-exe probe for the IsFamOverkill player-busted gate: Capstone disassembly of `IsFamOverkill` `0x144df26b0` (20 anchors incl. `byte ptr [rdx+0x120]` at `0x144df273c` and `test dl,dl; jne` at `0x144df2763`), `IsBusted` `0x144cf8d30`, `CalcVictoryCoinReward` `0x144ded2b0` (`call 0x144df26b0` @`0x144ded350`, `+0xf0` default 5 bonus), and all 4 direct call sites in `.text` (`dgps4.fix12_agent40.isfamoverkill_exe_probe/1`, 32/32 checks; evidence `reports/evidence/fix12/agent-40/isfamoverkill_exe_probe.json`; tests `tests/parity/test_fix12_agent40_isfamoverkill_probe.py`) |
| `fix12_agent49_retry_branch_progress_audit.py` | fix12/agent-49 original-exe audit of `ResetProgressForNewGame` 0x144e106f0 retry branches vs `MemoryProgressService` baseline reset: early-return branches (Blocked/PendingToken1b0/ConsumedContinue/RestoredLastBattle) and the rejected Challenge guard (+0x419) never rebuild progress or clear `bHasWonAgainstFam` (save+0x1b8); ClearedToNewGame resets fam_won only by discarding the save (`DeleteOldSave` 0x144e11540 drops `[subsystem+0x3d8]`), Challenge tail 0x144e0e970 sets save+0x1b8=1 at 0x144e0ea8a; also refutes the a9 `0x144e1075a` save+0x1b8 attribution (`dgps4.fix12-agent49-retry-branch-progress-audit/1`; evidence `reports/evidence/fix12/agent-49/retry_branch_progress_audit.json`) |
| `goldens/manifest.json` | committed golden index: 3 original reference captures (`gate: false`) + 6 synthetic unit vectors (`gate: true`), 9 entries / 446 records; sha256 `accc66b5...f3f8400` |
| `goldens/originals/*/*.jsonl` | real original reference traces transcribed from committed raw capture evidence (p02.full_flow, p49.boot_title, p49.late_flow); shipping exe SHA-256 pinned |
| `goldens/synthetic/*.jsonl` | clearly labelled synthetic unit vectors — harness fixtures, **not** game evidence |
| `goldens/replays/*.replay.json` | replay specs for the synthetic seed (and future port/original replay specs) |

## Quick start

Run from the repository root:

```powershell
python tools/parity/run_parity.py schema
python tools/parity/run_parity.py validate --trace tools/parity/goldens/synthetic/synthetic.settings.jsonl
python tools/parity/run_parity.py validate-manifest --manifest tools/parity/goldens/manifest.json
python tools/parity/run_parity.py diff --golden G.jsonl --actual A.jsonl --profile runtime --json
python tools/parity/run_parity.py replay --replay tools/parity/goldens/replays/synthetic.settings.replay.json --out out.jsonl
python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json
python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json --require-original --host-smoke   # needs built dg_runtime
python -m unittest discover -s tests/parity -p "test_*.py" -v
```

Exit codes: `0` pass, `1` validation/parity failure, `2` usage/harness error.
`gate` writes a deterministic JSON report with `--report FILE`.

## Synthetic seed corpus

`make_synthetic_goldens.py` deterministically generates
`goldens/replays/synthetic.*.replay.json`, `goldens/synthetic/*.jsonl` and
`goldens/manifest.json` covering boot/title/menu, bar_round, search, result,
save_load and settings. All entries are `source: "synthetic"`,
`provenance: "synthetic-unit-vector"` — never cite them as original-game
behaviour. Regenerate with:

```powershell
python tools/parity/make_synthetic_goldens.py
```

## Adding real goldens and port replays

See [`docs/parity.md`](../../docs/parity.md) §7 for the full workflow. In short:

```powershell
# Original capture (must carry original_exe_sha256 = shipping exe sha256)
python tools/parity/run_parity.py add-golden `
  --manifest tools/parity/goldens/manifest.json `
  --trace <capture.jsonl> --id p02.<scenario> --expect-source original `
  --capture session=<id> --description "<what/where captured>" --added-by <agent/task>

# Attach a real port replay spec and gate it once parity is achievable
python tools/parity/run_parity.py add-golden --manifest tools/parity/goldens/manifest.json `
  --trace <same capture.jsonl> --id p02.<scenario> --replace `
  --replay replays/p02.<scenario>.replay.json --gate --profile runtime
python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json --require-original
```

Replay producers:

- `synthetic-vector` — synthetic fixtures only.
- `dg-runtime` — runs a built `dg_runtime` host binary with a generated input
  script and transcribes `dg_runtime_trace_v1` into `dg-parity-trace-v1`
  (`source: "port"`); host binary auto-discovered from `build/host/bin/...`.
- `command` — runs an external JSONL emitter (`argv` with `{replay}`, `{out}`,
  `{repo}` placeholders); integration point for p51/p20.

## CI

`tools/ci/validate_repo.py` runs `parity-harness-tests` and `parity-gate`.
`.github/workflows/build-host.yml` runs the unit tests and
`gate --host-smoke` on both Linux GCC and Windows MSVC after building the host
runtime.
