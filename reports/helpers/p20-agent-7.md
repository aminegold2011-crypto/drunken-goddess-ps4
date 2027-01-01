# p20 helper (agent-7) — host full-playthrough trace tooling & deterministic validation

## Summary

Built the new p20 trace validation/golden/determinism tool on top of the
authoritative `dg-parity-trace-v1` schema (`tools/parity/schema.py`), with a
self-contained test suite and derived evidence:

- NEW `tools/parity/p20_trace_tool.py` — `validate`, `golden`, `check-golden`,
  `determinism`, `record`.
- NEW `tests/parity/test_p20_trace_tool.py` — 57 unit/CLI tests (positive and
  negative coverage).
- NEW `analysis/parity/p20_agent7_trace_tool_evidence.json` — deterministic
  evidence from the synthetic fixture and the real p75 boot-harness probe.

The tool enforces the split-1/4 profile: canonical `dg-parity-trace-v1`,
`header.source == "port"`, `summary.result == "ok"`, all ten required screens
(`boot,title,menu,bar_round,search,result,pause,settings,save,load`) declared in
`header.screens` and visited by `state` records, a matching real save/load
digest pair, and cue record coverage (`input,event,audio,video,ui,save`).

**Honest status:** the full 10-screen host playthrough trace is NOT present at
owner base `agent-44/p20` @ `486a7c4` (no `src/playthrough/**`; only the p75
boot harness exists). The real boot-harness persistence trace validates under
`dg-parity-trace-v1` and is byte-identical across fresh runs, but fails the full
p20 profile with the expected missing stages/cues listed below. Full end-to-end
trace production remains with owner agent-44 (`src/playthrough/**`); this helper
delivery gives the gate and independent checks ready to run on that trace.

No owner files were touched: `src/**`, CMake, `docs/parity_playthrough.md` and
`reports/tasks/p20.md` are unchanged. Helper agent-49's
`p20_agent49_playthrough_audit.py` area was not touched.

## Findings

### Tool contract (`p20_trace_tool.py`, version `p20-trace-tool-v1`)

| Subcommand | Behaviour |
|---|---|
| `validate --trace FILE [--json] [--out FILE] [--label L] [--expect-sha256 HEX] [--expect-bytes N] [--no-require-cues]` | Schema-validates with `tools/parity/schema.py`, verifies canonical compact/sorted/ASCII LF bytes, checks `source=port`, `summary.result=ok`, first state `boot`, header+state coverage for the ten required screens, save/load roundtrip (`save action=save result=ok` with `sha256`+`size`, matched by `action=load result=ok` same slot/digest/size), and cue types `input,event,audio,video,ui,save`. Reports each check and exits 0 pass / 1 fail / 2 usage or IO error. |
| `golden --trace FILE --out-golden GOLDEN.json [...]` | Validates the trace first (exit 1, no golden on failure) and writes deterministic `dg-p20-trace-golden-v1` metadata (trace sha256/bytes/records, header/summary fields, screen/cue/record counts, save/load pairs). No timestamps or absolute paths. |
| `check-golden --trace FILE --golden GOLDEN.json [--json]` | Re-validates the trace and compares digest, size, records, source, scenario, screens, counts, cues and save/load pairs against the golden. |
| `determinism --trace A --trace B [--trace C ...] [--json]` | Requires at least two traces; checks each passes the p20 profile and all raw byte buffers are identical. |
| `record --output TRACE.jsonl --golden GOLDEN.json [--runs N>=2] [--timeout S] -- <emitter argv>` | Runs the emitter in the repo with `DG_PARITY=1`, substituting `{out}` and `{repo}`; writes the trace + golden only when all runs are valid and byte-identical. Invalid/divergent runs return exit 1 without writing outputs. |

Report/golden schemas are `dg-p20-trace-check-v1`, `dg-p20-trace-golden-v1`,
`dg-p20-trace-golden-check-v1`, `dg-p20-trace-determinism-v1` and
`dg-p20-trace-record-v1`. Reports are deterministic JSON (sorted keys, ASCII,
trailing LF) and omit absolute paths (external paths are reduced to basenames).

### Synthetic fixture (tests only; not game evidence)

- 19 records, 1969 bytes, sha256
  `f1a56faebf0f3177f0887a034a137367d0c31d5b09af73f46e2748808d8c4a48`.
- Visits all ten required screens in order with `state` records and includes
  input/event/ui/audio/video/save records plus a matching save/load digest pair.
- Passes all checks and is used for positive/negative, golden, determinism and
  record tests. It is explicitly labelled synthetic in test provenance.

### Real p75 boot-harness probe (existing `486a7c4` build)

Command (run twice into fresh temporary output dirs):

```
build/host/bin/dg_boot_harness_cli.exe --repo-root . --scenario replay_boot_flow \
  --output-dir <tmp> --fresh --persistence-boot-save
```

Observed for both runs:

- exit 0; `trace.jsonl` = 117 records / 17553 bytes /
  sha256 `ddd5c5739afbade4932033dc100ec72e8dd20df7ea3cbbaf4d06b7ff3b791143`
  (byte-identical across the two fresh runs; also identical to the earlier
  saved probe, confirming `--persistence-boot-save` is required for the
  digest-bearing save records vs the memory-store mode).
- `python tools/parity/run_parity.py validate --trace <run>/trace.jsonl`:
  exit 0, 117 records, `source=port`, `scenario=replay_boot_flow`, screens
  `boot,gameplay,pause,settings,title,video`.
- `python tools/parity/p20_trace_tool.py validate --trace <run>/trace.jsonl --json`:
  exit 1, `pass=false`, `canonical=true`, covered required screens
  `boot,title,pause,settings`; state screens
  `boot,title,gameplay,settings,pause,video`; save/load match
  `{slot:"system", sha256:"306e05d33ec4c611347b70b79dd856ce4161ab3a26c9d6a153fe8c5202649254", size:172}`.
  Exact errors:
  - `summary_ok: summary.result is 'quit', expected 'ok'`
  - `header_screens_coverage: missing header.screens: menu,bar_round,search,result,save,load`
  - `state_screen_coverage: missing visited screens: menu,bar_round,search,result,save,load`
  - `cue_coverage: missing record types: audio`
- `python tools/parity/p20_trace_tool.py determinism --trace <run1> --trace <run2> --json`:
  exit 1, `identical=true` (raw bytes and sha match), `all_valid=false`
  (`pass=false`, expected because the boot-only trace does not satisfy the
  full p20 profile).

Full-playthrough blocker: at `agent-44/p20` @ `486a7c4` there is no
`src/playthrough/**`, no full 10-screen host trace and no audio cue in the p75
harness output. That is owner agent-44's integration scope; this tool is ready
to gate the trace once pushed. `--no-require-cues` exists only to diagnose a
trace missing cue records; it does not waive screens, save/load, source or
summary checks.

## Changes

New files only (all on `agent-7/help-p20`):

| File | Bytes | SHA-256 |
|---|---|---|
| `tools/parity/p20_trace_tool.py` | 32056 | `2c32454a60b342bf9d1e600679cdfb24dfb84931ec4ac7e26243b6913809d708` |
| `tests/parity/test_p20_trace_tool.py` | 42634 | `0bb2a5bbd293815b79f05c3a8d5e75d141d850099719931ed592cb8a4b996d97` |
| `analysis/parity/p20_agent7_trace_tool_evidence.json` | 4029 | `59d61f2ceeedf04b034b2010bf4de0fa82ce20554eb5388e36a8726022bf13e5` |
| `reports/helpers/p20-agent-7.md` | this report | — |

No existing files were modified.

## Verification

Commands run from `C:\dgps4-a7\repo` with Python 3.12.10
(`C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`):

1. `python -m py_compile tools\parity\p20_trace_tool.py tests\parity\test_p20_trace_tool.py`
   -> exit 0.
2. `python -m unittest tests.parity.test_p20_trace_tool -v`
   -> `Ran 57 tests ... OK` (all positive/negative cases; includes missing
   header/state screens, late boot, non-port source, non-ok summary, missing
   audio cue, `--no-require-cues` diagnostic, save/load missing/mismatched
   digest, noncanonical JSON, CRLF, blank line, duplicate JSON key, unknown
   field, tick order, invalid UTF-8, empty input, expect-sha/bytes, golden
   deterministic creation/tamper checks, determinism identical/different/
   invalid, record deterministic/nondeterministic/nonzero-exit/missing-output
   emitters and CLI exit codes).
3. `python -m unittest discover -s tests/parity -p "test_*.py"`
   -> `Ran 220 tests in 309.192s ... OK` (existing parity suite plus the new
   57 tests; three pre-existing `capture.py` Windows-only notices printed).
4. `python -m unittest discover -s tests/parity -p "test_p20_trace_tool.py"`
   -> `Ran 57 tests ... OK`.
5. `build/host/bin/dg_boot_harness_cli.exe --repo-root . --scenario
   replay_boot_flow --output-dir <tmp> --fresh --persistence-boot-save`
   (two fresh runs) -> both exit 0; identical 117-record trace sha256
   `ddd5c5739afbade4932033dc100ec72e8dd20df7ea3cbbaf4d06b7ff3b791143`
   (17553 bytes).
6. `python tools/parity/run_parity.py validate --trace <boot trace>`
   -> exit 0, `VALID ... records=117 source=port scenario=replay_boot_flow ...`.
7. `python tools/parity/p20_trace_tool.py validate --trace <boot trace> --json`
   -> exit 1 with the four expected errors listed in Findings; determinism
   command -> exit 1 with `identical=true`, `all_valid=false`.
8. `python -m unittest` tests for `record` + golden run inside isolated
   temporary directories: passing record output/golden deterministic, tampered
   trace/golden rejected, nondeterministic emitter rejected without writing
   trace/golden.

No real full-playthrough golden was recorded because no full trace exists at
`486a7c4`; the synthetic fixture's golden creation is covered by tests and is
not presented as game evidence.

## Handoff / Next steps

1. **Owner agent-44:** push the full host playthrough trace/runner
   (`src/playthrough/**`, `docs/parity_playthrough.md`) and ping agent-7 with
   branch/sha/path. Expected trace requirements for a clean pass:
   - canonical `dg-parity-trace-v1`, `source:"port"`, `summary.result:"ok"`;
   - `header.screens` and actual `state` records covering
     `boot,title,menu,bar_round,search,result,pause,settings,save,load`;
   - records for `input,event,audio,video,ui,save`;
   - real save action `save` + `load` `result:"ok"` with matching `slot`,
     `sha256`, `size` (the p75 persistence store emits a real 172-byte system
     save digest; the full trace should add profile/game save digests as real).
2. **Gate commands once the trace is available:**
   ```
   python tools/parity/p20_trace_tool.py validate --trace <trace.jsonl> --json \
     --out <report.json>
   python tools/parity/p20_trace_tool.py determinism --trace <run1/trace.jsonl> \
     --trace <run2/trace.jsonl> --json
   python tools/parity/p20_trace_tool.py golden --trace <trace.jsonl> \
     --out-golden tools/parity/goldens/<p20-golden>.json
   # or, if a single-command emitter exists:
   python tools/parity/p20_trace_tool.py record --output <trace.jsonl> \
     --golden tools/parity/goldens/<p20-golden>.json --runs 2 -- \
     <emitter> {out}
   ```
3. **Helper agent-49 / reviewers:** import-free CLI is ready for independent
   verification; `--json` reports are deterministic and bounded (no absolute
   paths). Negative proof is reproducible by mutating a copy of any trace.
4. **Remaining gap:** full end-to-end recovery of menu → bar round → search →
   result → pause/settings → save/load in one trace is owner a44 work; this
   helper branch does not claim it is complete. p89 original-golden and p90
   placeholder cleanup remain separate sibling tasks.
