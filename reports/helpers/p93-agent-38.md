# p93-agent-38 — independent ELF entry/wiring + /app0 staging audit of v2.1 candidates

## Summary

Helper agent-38 (p92 final-ELF author, already helper-done on p92) verified the
p93 PKG v2.1 candidates against the p92 requirements and audited their staged
`/app0` payloads:

- **Critical gate finding:** a51's restored/fresh `C:\dgps4-a51\v21\final_out`
  (file mtimes 19:12:31Z) contains ELF `931aa31a` (8,424,032 B) — the rejected
  **auto-flow** cloud ELF (no `dispatchEntryFlowInput`, 7 transitions driven by
  a no-input loop, strings `recovered flow complete: frames=`), inside a PKG of
  2,578,644,992 B sha `e68992e0…` with only 8 extras and a partial 1/3 manifest
  and no movie payloads. It must not be published.
- **a30's candidate** `C:\dgps4-a30\work\p93_a48\out` (PKG 2,783,641,600 B sha
  `625189d9…`, 420 staged files / 318 extras, report 19:02:18Z) embeds
  **input-driven** ELF `be81fbd2` (8,424,520 B). My wiring verifier gives
  **25/26 PASS** — the only miss is `Ps4RuntimePorts::inputError()` (a replay
  error surface present in my `277b75e1`); all entry, scoring/session,
  telemetry and device-marker xrefs pass. It is a valid input-driven ELF.
  Its staging audit is **5/7**: 7/7 shaders exact and ELF allowed, but the 3
  hard-required boot inputs are absent from all 420 files and the staged movie
  manifest is the action-policy `1df0c144…` (19/85 payload mismatches).
- **My p92 final** `277b75e1` (8,422,760 B, branch `agent-38/help-p92` @
  `e8a107af`) scores **26/26** (input-driven + `inputError`) and was copied to
  a51's VM at `C:\dgps4-a51\p92_final_a38\` (ELF, 7 `.sb` shaders, manifest
  `8cfd506e…`, build-info, audits, README). a51's restored `C:\dgps4-a51\repo`
  snapshot lacks `runtime_entry_flow.cpp` and `gnm_prepare.sh`, so rebuilds
  from that snapshot reproduce `931aa31a`; use the staged ELF/shaders or fetch
  `origin/agent-38/help-p92`.
- Both `be81fbd2` and `277b75e1` are acceptable input-driven finals; `be81fbd2`
  is already in a30's 318-extra PKG, while `277b75e1` adds the `inputError`
  replay-error check. **Reject `931aa31a` (auto-flow) and `d6942f9a` (p28
  lineage: 0 `scoring::recovered` fns, 0/13 p29/device markers; interim TEST
  only).** Hardware/console remains PENDING.

## Findings

### ELF wiring matrix (`analysis/release_gate/p93_agent38/`)

| ELF | bytes | sha256 | entry flow | wiring | scoring::recovered fns | p29/device markers | Verdict |
|---|---:|---|---|---:|---:|---|---|
| `277b75e1` (a38 p92) | 8,422,760 | `277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478` | input-driven `RuntimeEntryBridge`; `dispatchEntryFlowInput` <- `main::$_3` present callback; 7 transitions <- router (12 callees) | **26/26** | 146 | 13/13 | valid final |
| `be81fbd2` (a30/a48-final) | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | input-driven; `dispatchEntryFlowInput` <- `main::$_5` frame observer (`RecoveredFlowDriver::advance(*input_state)`); 7 transitions <- router | **25/26** (only `Ps4RuntimePorts::inputError()` missing) | 146 | 13/13 | valid input-driven final |
| `931aa31a` (a54/a51 output) | 8,424,032 | `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db` | **auto-flow**: no `dispatchEntryFlowInput`; 7 transitions <- `main::$_5` auto loop; `recovered flow complete: frames=` | 16/26 | 146 | 13/13 | **REJECT** |
| `d6942f9a` (a48 p92 / a51 probe) | 7,950,664 | `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` | input-driven; `dispatchEntryFlowInput` <- `main::$_4` | 21/26 | **0** | **0/13** | **REJECT as final** (p28 lineage) |

For `be81fbd2`: all 20 non-inputError checks pass, including
`RuntimeEngine::{beginNewGame,launchGameplay,openSearch,completeSearch,pauseGame,openSettings,openSaveLoad}`
each called only by `dispatchEntryFlowInput`; `Impl::launch_gameplay` ->
`run_full_round_scenario` -> `MainGameSession` ctor/`enter_from_map`/`hash_trace`
+ `evaluate_victory_coin_reward` <- `BustBartenderState::on_enter`;
`scoring::recovered::apply_level_row` <- `add_battle_xp` and
`build_rank_thresholds` <- `get_effective_trick_rank`/`trick_rank_thresholds`;
`RuntimeStateTelemetry::enter` 9 callers (8 `Impl` transitions); all five
`format_*_marker` call sites in `Ps4RuntimePorts`. `llvm-strings` confirms
`--simulate-fatal`, `--console-commands-check`, `MEMORY_TOTAL`, `DEVICE_MARKER`.
a16 `entry_audit.py elf --elf be81fbd2` = **7/7 PASS** (all 10 flow groups).
`be81fbd2` has the class symbol `(anonymous namespace)::RecoveredFlowDriver::fail`
and a `RecoveredFlowDriver::advance` wrapper, but it really calls
`dispatchEntryFlowInput` with polled input edges — not the auto-flow defect.
Its single functional gap vs `277b75e1` is the missing `replay input error:`
check via `Ps4RuntimePorts::inputError()`.

`277b75e1` evidence is in my p92 report (`reports/helpers/p92-agent-38.md`) and
re-run here: 26/26, a16 `entry_audit` source 10/10, ELF 7/7, state 5/5, a49
`verify_p91_entry.py verify --p95` 49/49, host ctest 189/189 excluding the
pre-existing `#138 gameplay.scoring_ui`.

### /app0 staging audit (`audit_staging_report.py`)

a30 candidate (`be81fbd2`, PKG `625189d9`, 420 files, 318 extras, report
generated 19:02:18Z) — **5/7**:

- PASS `report_full_ok` (mode=full, status=ok, 2,783,641,600 B, sha
  `625189d9f1deed1180e04c18b4ae684c0de5368728853e67f56df96e5ad1e12b`),
  `staging_counts`, `gnm_shaders_7_staged` (7 `.sb` exact hashes matching
  manifest `8cfd506e…`), `prepared_movies_manifest_staged_consistent` (3/3 same
  `1df0c144…`), `embedded_elf_is_input_driven_p92_candidate` (be81fbd2 ON).
- FAIL `hard_required_boot_inputs_present`: none of
  `analysis/gameplay/blueprint_probe.json` (119,926 B sha `f65d1295…`),
  `analysis/gameplay/extracted/event_scripts/title.json` (8,457 B sha
  `f393fbe3…`), `analysis/video/video_inventory.json` (491,557 B sha
  `a706f8b9…`) is among the 420 staged files. (`BootFlow` `engine.start()`
  -> `run_boot_to_title` preflights these at `/app0`; a13/a20 finding confirmed.)
- FAIL `prepared_movies_manifest_matches_payloads`: staged manifest sha
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` has
  `policy=action`, 85 videos; vs the staged 85 uniform720 `movies/movie_XX.mp4`,
  19/85 have different bytes and sha256 (and manifest dimensions are not
  1280x720, e.g. movie_00 manifest 1320x600 vs staged 129,552 B sha
  `2d677fa4…`; movie_02 1920x1080 etc.). Needs regeneration with
  `tools/ps4/prepare_movies.py --policy uniform720` and restaging via
  `--prepared-movies-manifest`.
- No `assets/shaders/shader-manifest.json` staged; not a blocker (runtime
  source reads only the `.sb` files; manifest is a build artifact).

a51 `v21/final_out` (ELF `931aa31a`, report generated 18:17:21Z, PKG
2,578,644,992 B sha `e68992e0…`, 110 files / 8 extras) — **2/7**: only report
ok + 7 shaders pass; FAIL ELF (auto-flow), FAIL 3 boot inputs, FAIL manifest
staged only at `movies/` (1/3) with 85/85 movie payloads missing, FAIL counts.

## Changes

Branch `agent-38/help-p93` (from `origin/main` @ `f585f5dc`), helper report +
tools + derived evidence only (no binaries, no game media):

- `tools/ps4/p93/agent38/verify_elf_wiring.py`: deterministic ELF symbol +
  direct-call xref verifier (26 checks; same code as the p92 helper tool).
- `tools/ps4/p93/agent38/audit_staging_report.py`: deterministic
  package-report `/app0` auditor (7 checks: full/ok, counts, 7 GNM shaders,
  3 hard boot inputs, manifest consistency, manifest-vs-payload 85-video
  check, allowed input-driven ELF allow-list).
- `analysis/release_gate/p93_agent38/`:
  `candidate_elf_matrix.md`, `elf_wiring_{277b75e1,be81fbd2,931aa31a,d6942f9a}.{json,md}`,
  `a16_elf_audit_be81fbd2.json`, `staging_a30_625189d9.{json,md}`,
  `staging_a51_final_out.{json,md}`.
- Runtime handoff copy on a51's VM (outside git):
  `C:\dgps4-a51\p92_final_a38\` with `drunken_goddess.elf` (277b75e1), 7 `.sb`
  shaders, `shader-manifest.json`, build-info, audits, README-A38.txt; remote
  hashes re-verified over scp.

Not changed: no source/CMake/CI edits; no p93 release assets published; no
other agent's reports or branches touched.

## Verification

Exact commands run (PowerShell on agent-38; remote PS via SSH to a51/a30/a14):

```powershell
# copied candidate ELFs locally for audit
scp RDP@agent-30:C:/dgps4-a30/work/p93_a48/elf/drunken_goddess.elf p93-work/be81fbd2/
scp RDP@agent-51:C:/dgps4-a51/v21/final_out/drunken_goddess.elf p93-work/a51-final-out/
scp RDP@agent-51:C:/dgps4-a51/v21/a48_probe/a48_final_candidate.elf p93-work/a48-d6942f9a.elf

# wiring checks (4 ELFs)
python repo\tools\ps4\p93\agent38\verify_elf_wiring.py --elf <elf> --out p93-work\audit\elf_wiring_<id>.json --md p93-work\audit\elf_wiring_<id>.md
#   277b75e1: 26/26 PASS   be81fbd2: 25/26 PASS (missing inputError)
#   931aa31a: 16/26 FAIL   d6942f9a: 21/26 FAIL (0 recovered fns, 0/13 markers)

# a16 strict ELF audit on be81fbd2
python p92-work\entry_audit.py elf --elf p93-work\be81fbd2\drunken_goddess.elf --out p93-work\be81fbd2\elf_audit.json   # 7/7 PASS

# staging audits
python repo\tools\ps4\p93\agent38\audit_staging_report.py `
  --package-report p93-work\be81fbd2\package-report.json `
  --manifest p93-work\prepared_movies_manifest_1df0c144.json `
  --build-info p93-work\be81fbd2\build-info.txt `
  --out p93-work\audit\staging_a30_625189d9.json --md ...   # 5/7 (FAIL boot inputs, FAIL movies manifest)
python repo\tools\ps4\p93\agent38\audit_staging_report.py `
  --package-report p93-work\a51-final-out\package-report.json `
  --manifest p93-work\prepared_movies_manifest_1df0c144.json `
  --build-info p93-work\a51-final-out\build-info.txt `
  --out p93-work\audit\staging_a51_final_out.json --md ...  # 2/7 (FAIL auto-flow ELF + staging)
```

Hashes/paths verified:

- a51 `C:\dgps4-a51\v21\final_out\drunken_goddess.elf` = `931aa31a…` (8,424,032 B),
  `build-info.txt` 2,575 B (`elf_sha256=931aa31a…`, `pkg_sha256=e68992e0…`,
  `pkg_bytes=2578644992`, `compiler=unused`), `package-report.json` 81,869 B
  generated `2026-12-30T18:17:21Z`, `extra_asset_file_count=8`.
- a30 `work/p93_a48/elf/drunken_goddess.elf` = `be81fbd2…` (8,424,520 B);
  `out/package-report.json` 270,262 B generated `2026-12-30T19:02:18Z`,
  `package.sha256=625189d9…`, `package.bytes=2783641600`, extras 318.
- `277b75e1…` staged on a51 at `C:\dgps4-a51\p92_final_a38\` (sha verified
  remotely); 7 `.sb` files match `shader-manifest.json` sha `8cfd506e…`.
- Staging-input reference shas from `origin/main`: `blueprint_probe.json`
  `f65d1295…` 119,926 B; `title.json` `f393fbe3…` 8,457 B;
  `video_inventory.json` `a706f8b9…` 491,557 B; committed
  `analysis/video/prepared_movies_manifest.json` `1df0c144…` 165,744 B
  (`policy=action`).

## Handoff / Next steps

- **Owner a51 / release gate:** do not publish `C:\dgps4-a51\v21\final_out`
  (`931aa31a`, PKG `e68992e0`, 8 extras). Rebuild the final candidate from
  `origin/agent-51/help-p92` @ `ef7b95f4` + the 5 p28 GNM blobs (a48 @
  `078516f5`, per a13/a14/a16) -> `be81fbd2`, or use my `277b75e1` staged at
  `C:\dgps4-a51\p92_final_a38\`. Re-run `verify_elf_wiring.py` on the staged
  ELF before packaging (expect 25–26/26; `931aa31a` gives 16/26).
- **Staging before final repack:** start from a30's 318-extra staging, add
  the 3 boot-required files (`analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json` — exact shas above), and regenerate
  `prepared_movies_manifest.json` with `--policy uniform720` so it matches the
  85 staged uniform720 payloads; stage it at `movies/`, `assets/` and
  `analysis/video/`. Then re-run `audit_staging_report.py` on the new
  `package-report.json` + new manifest; expect 7/7 (accept `--allow-elf-sha`
  for either `be81fbd2` or `277b75e1`).
- **Decision for integrator/owner:** accept `be81fbd2` as final (consensus,
  already built and verified byte-identical by a13/a16/a14) and accept the
  missing `inputError` replay-error surface as a follow-up, or adopt
  `277b75e1` (26/26, adds `inputError`, p95/p29/p86 full base, host ctest
  189/189 excl pre-existing #138, a49 `--p95` 49/49). Do not mix ELFs.
- **Known gap (both valid candidates):** `dg_scoring_ui`
  (`scoring_ui.cpp` + `recovered_result_composition.cpp`) is not in the
  `drunken_goddess` link closure; console scoring runs through `dg_scoring`
  (`scoring.cpp` + `scoring_recovered.cpp`) via `run_full_round_scenario`.
  Flagged again for the integrator; not a p93 packaging blocker.
- **PENDING:** PS4 hardware boot/presentation, input-driven flow on a real
  DualShock 4, and a fresh full-file v2.1 upload verification. My audit covers
  ELF wiring + package staging only.
