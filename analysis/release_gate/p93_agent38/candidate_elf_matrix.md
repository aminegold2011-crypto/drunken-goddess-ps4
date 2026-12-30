# p93 candidate ELF verification matrix (agent-38, 2026-12-30 UTC)

All four ELFs are real GNM-ON PS4 runtime ELFs, checked with
`tools/ps4/p93/agent38/verify_elf_wiring.py` (llvm-nm/llvm-objdump direct-call
xrefs + symbol groups), and be81fbd2 additionally with a16 `entry_audit.py elf`
(7/7). Raw JSON/MD per ELF in this directory.

| Candidate | bytes | sha256 | entry flow | wiring checks | scoring::recovered fns | p29 / device markers | Verdict |
|---|---:|---|---|---:|---:|---|---|
| a38 p92 final | 8,422,760 | `277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478` | input-driven `RuntimeEntryBridge`; `dispatchEntryFlowInput` <- `main::$_3` present-callback, all 7 transitions <- router | **26/26** | 146 | 13/13 | **VALID final** (p95+a15+a23+p29/p86+p28 GNM, 7 shaders, 28/28 pkg_validate; staged on a51 at `C:\dgps4-a51\p92_final_a38\`) |
| a30/a48-final (be81fbd2) | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | input-driven; `dispatchEntryFlowInput` <- `main::$_5` frame-observer (`RecoveredFlowDriver::advance(*input_state)`), all 7 transitions <- router; class name `RecoveredFlowDriver` is only a wrapper | **25/26** (only missing `Ps4RuntimePorts::inputError()` replay-error surface) | 146 | 13/13 | **VALID input-driven final** (embedded in a30 candidate PKG `625189d9`); a16 elf 7/7 |
| a54/a51 final_out (931aa31a) | 8,424,032 | `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db` | **AUTO-FLOW**: no `dispatchEntryFlowInput`; 7 transitions <- `main::$_5` auto loop; string `recovered flow complete: frames=`; `RecoveredFlowDriver::fail` only | **16/26** | 146 | 13/13 | **REJECT** — a51 `C:\dgps4-a51\v21\final_out` at 19:12Z embeds this (PKG `e68992e0`, 8 extras) |
| a48 p92 / a51 a48_probe (d6942f9a) | 7,950,664 | `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` | input-driven `dispatchEntryFlowInput` <- `main::$_4` | **21/26** | **0** | **0/13** | **REJECT as final** (p28 lineage: no p86 scoring_recovered, no p29 hooks/device markers; a49 `--p95` fails 6; interim TEST only) |

## Staging audit (same directory)

`tools/ps4/p93/agent38/audit_staging_report.py` against each candidate's
`package-report.json` + committed manifest `1df0c144…` (action policy) +
`build-info.txt`:

| Candidate PKG | bytes | sha256 | staged files / extras | audit | Blockers |
|---|---:|---|---:|---|---|
| a30 candidate (`work/p93_a48/out`, ELF be81fbd2, report generated 19:02:18Z) | 2,783,641,600 | `625189d9f1deed1180e04c18b4ae684c0de5368728853e67f56df96e5ad1e12b` | 420 / 318 | **5/7** | (1) 3 hard-required boot inputs absent from all 420 staged files: `analysis/gameplay/blueprint_probe.json` (119,926 B sha `f65d1295…`), `analysis/gameplay/extracted/event_scripts/title.json` (8,457 B sha `f393fbe3…`), `analysis/video/video_inventory.json` (491,557 B sha `a706f8b9…`); (2) staged `prepared_movies_manifest.json` is `1df0c144…` (`policy=action`): 19/85 output bytes+sha mismatch (and dimensions non-1280x720) against the staged uniform720 payloads. PASS: 7/7 GNM `.sb` shaders exact; ELF be81fbd2 allowed; report full/ok. |
| a51 `v21/final_out` (ELF 931aa31a, report generated 18:17:21Z; files restored 19:12:31Z) | 2,578,644,992 | `e68992e05c0b95a3ca3de0af6e5371b7cebc229b7ce2dd889c88f848557f7bf6` | 110 / 8 | **2/7** | ELF `931aa31a` auto-flow (rejected); 3 boot inputs missing; manifest staged only at `movies/` (1/3), 85 movie payloads absent; only 8 extras (no /app0 runtime staging). |

Note: `assets/shaders/shader-manifest.json` is not staged in either PKG; it is
a build artifact only (runtime source has no reader), so not counted as a
blocker. The 7 `.sb` files themselves match `8cfd506e…` in both.

## Source of these files

- `elf_wiring_*.json/.md`: `verify_elf_wiring.py --elf <elf> --out ... --md ...`
- `a16_elf_audit_be81fbd2.json`: a16 `entry_audit.py elf --elf be81fbd2`
- `staging_*.json/.md`: `audit_staging_report.py --package-report ... --manifest prepared_movies_manifest_1df0c144.json --build-info ...`
- ELF copies used for the audit were downloaded from a30 (`work/p93_a48/elf/drunken_goddess.elf`, be81fbd2), a51 (`v21/final_out/drunken_goddess.elf` 931aa31a; `v21/a48_probe/a48_final_candidate.elf` d6942f9a) and a38's own GNM-ON build (`p92-work/gnm-out/drunken_goddess.elf`, 277b75e1).
