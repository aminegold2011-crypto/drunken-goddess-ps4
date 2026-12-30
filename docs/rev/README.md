# Reverse-engineering pipeline and derived indexes (task p01)

This document describes the reproducible decompilation pipeline for the original
shipping executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`) and the
committed derived indexes under `analysis/rev/`.

**No original game files are committed.** The exe (151,393,064 bytes) is read
from `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
only to regenerate the derived artifacts. Raw Ghidra project files, raw JSONL
exports and full logs stay under `C:\dgps4-cache\rev-work\` (never committed).

- Input exe SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Image base: `0x140000000`; PE entry point: `0x1467cb628` (RVA `0x67cb628`)
- All addresses in indexes are lowercase `0x`-prefixed absolute virtual addresses.

## Pinned toolchain and host

Installed with `pwsh -NoProfile -File tools/rev/install_tools.ps1` into
`C:\dgps4-cache\rev-tools\` (manifest: `C:\dgps4-cache\rev-tools\rev_tools.json`,
recorded in `analysis/rev/pipeline_run.json` under `tools`):

| Tool | Version | SHA-256 of archive |
|---|---|---|
| Ghidra | Ghidra 12.2 PUBLIC build 20261016 | `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67` |
| Temurin JDK | 25.0.5.1+2 LTS (`OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2`) | `849d380ab0a64d9098e7d3a2de28beb73841c3b255c8284f019ccd8748c5eb5b` |
| Python | 3.12.10 (stdlib only for all `tools/rev/*.py`) | n/a |
| PowerShell | 7.6.11 (`pwsh`) | n/a |
| llvm-objdump | LLVM 20.1.8 (`C:\Program Files\LLVM\bin\llvm-objdump.exe`), optional manual disassembly checks | n/a |

Host used for the recorded run: Windows RDP VM, 16 GB RAM, 4 logical CPUs.
Ghidra runs with `-max-cpu 4`, `-analysisTimeoutPerFile 7200`, and
`GHIDRA_HEADLESS_MAXMEM=12G`. The default `java` on PATH (JDK 8) is not used;
the pipeline sets `JAVA_HOME` to the pinned JDK 25.

## Commands

Full run (installs/verifies toolchain, imports the exe into Ghidra, runs full
auto-analysis and export, decompiles targets, builds/verifies indexes):

```powershell
cd C:\dgps4-a5\repo
pwsh -NoProfile -File tools\rev\run_pipeline.ps1
```

Reuse the completed Ghidra analysis/export in `C:\dgps4-cache\rev-work` (skips
the ~56 minute analysis; runs PE metadata, reflection extraction, targeted
decompilation, index building, key-function map, verification):

```powershell
pwsh -NoProfile -File tools\rev\run_pipeline.ps1 -SkipAnalyze -SkipInstall
```

Options: `-SkipInstall`, `-SkipAnalyze`, `-ForceAnalyze` (deletes the cached
Ghidra project and raw export), `-SkipDecompile`, `-TimeoutSeconds`,
`-MaxCpu`, `-GhidraMaxMem`, `-WorkRoot`, `-ToolsRoot`, `-OutDir`.
`-SkipAnalyze` fails unless `raw\export_summary.json` already exists.

### Pipeline stages and measured runtimes

| Stage | What it does | Outputs | Full run | Reuse run (`-SkipAnalyze`) |
|---|---|---|---|---|
| `pe_meta` | stdlib PE parser: sections, imports, exports, `.pdata` unwind ranges, MSVC RTTI/vtables | `pe_meta.json`, `imports.json`, `exports.json`, `vtables_rtti.json` | 2.33 s | 2.41 s |
| `native_reflection` | extracts UE5 native UFunction metadata/tables and joins with `analysis/gameplay/classes.json` | `native_functions.jsonl` (raw, work dir), `ue_reflection_tables.json`, `native_reflection_summary.json` | 19.42 s | 19.73 s |
| `ghidra_analyze_export` | full Ghidra auto-analysis (`PreAnalyzeConfig.java`) + `ExportDerived.java` raw export | work-dir `raw/{functions,call_edges,strings}.jsonl`, `raw/export_summary.json` (not committed) | 3358.66 s | skipped (cached) |
| `ghidra_decompile_targets` | `DecompileTargets.java` decompiles the 132 targets in `analysis/rev/decompile_targets.tsv` | `analysis/rev/decompiled/*.c` + `decompile_manifest.jsonl` | 70.13 s | 27.79 s |
| `build_indexes` | compacts raw extracts, splits large JSONL, writes manifest/summaries | `functions_index`, `strings_xrefs`, `native_functions`, `reflection_callgraph`, summaries, `index_manifest.json` | 8.86 s | 6.25 s |
| `build_key_functions` | validates the 77-entry spec against indexes/decompiled files | `key_functions.json` | 0.87 s | 0.88 s |
| `verify_indexes` | verifies every hash/part/schema/key-function/decompile reference | exit 0 or errors | 0.70 s | 0.71 s |
| **total** | | | **3529.63 s** | **58.04 s** |

Recorded timestamps:

- Full run: 2026-12-30T02:53:22Z → 2026-12-30T03:51:04Z (analysis start
  `2026-12-30T02:53:44.6274772Z`, analysis end `2026-12-30T03:49:43.4688648Z`,
  3358.84 s by timestamps; stage timer reported 3358.66 s; export took 32.81 s
  of that stage).
- Final reuse run: 2026-12-30T04:02:38Z → 2026-12-30T04:03:36Z, `58.04 s`
  (`pipeline_run.json.generated_utc = 2026-12-30T04:03:35Z`). It regenerated
  the decompiled outputs after the blueprint spec/target fix and the LF
  line-ending normalization (`DecompileTargets.java` normalizes Ghidra's
  CRLF pseudo-C to LF; `run_pipeline.ps1` writes `pipeline_run.json` with LF)
  so committed hashes match bytes on every checkout. The committed
  `pipeline_run.json` has `analysis_reused: true`, `analysis_cache` records
  the full analysis start/end above, and it hashes all 12 tool files (scripts,
  Ghidra Java scripts and `key_functions_spec.json`) under `tools/rev/` and
  `tools/rev/ghidra_scripts/` (list `script_sha256`). `repo_commit` inside it
  is `f0a1cc2...` (HEAD at run time; the docs commit that adds this README
  follows it).

### Analyzer configuration

`tools/rev/ghidra_scripts/PreAnalyzeConfig.java` (Ghidra `-preScript`) disables
three default analyzers before auto-analysis:

| Disabled analyzer | Reason |
|---|---|
| `Create Address Tables` | scans the whole address space; exhausted the 12 GB heap in `AddressTableAnalyzer` (OOM) on this 151 MB exe |
| `x86 Constant Reference Analyzer` (`ConstantPropagationAnalyzer`) | filled the full 12 GB heap and spent >9 minutes GC-thrashing over ~110 MB of `.text` without finishing |
| `Decompiler Parameter ID` | documented by Ghidra as taking a significant amount of time; normally off for large programs |

Everything else remains at Ghidra defaults, including **Decompiler Switch
Analysis** (kept enabled for better switch recovery in targeted pseudo-C).
None of the disabled analyzers is required for the deliverables: function
inventory/call edges come from disassembly + `.pdata` + UE reflection tables,
string xrefs come from direct references created during disassembly, and key
functions are decompiled on demand after analysis.

## Committed outputs (`analysis/rev/`)

Total: 28,070,401 bytes across all files (largest single file is a split part
at 4,128,754 bytes; all < 5 MiB). Manifest: `analysis/rev/index_manifest.json`
(6,351 bytes, SHA-256 `ddfdab4b002115c4ff4756861c399446929c3dc8e1716f5868fae4f08c73ee76`).

### Large JSONL datasets (split policy applies)

| Logical file | Bytes | Lines | Parts | SHA-256 (logical) |
|---|---|---|---|---|
| `functions_index.jsonl` | 8,264,076 | 292,539 | 3 (`part-001` 4,128,749 B, `part-002` 4,128,749 B, `part-003` 6,578 B) | `3722bc53e3150d53061b73244c9ce609c9b9619873654a6e96fdcd4b2f305e3f` |
| `strings_xrefs.jsonl` | 10,746,224 | 106,930 | 3 (`part-001` 4,128,754 B, `part-002` 4,128,744 B, `part-003` 2,488,726 B) | `b238eca2a2db5c95ff9c6edf3da192a6bb952e8bbfd8cf02133c32b7aec02f56` |
| `native_functions.jsonl` | 3,208,580 | 13,801 | 1 (not split) | `26c823bf9a4d48dadbcba41cf4c0a1cb1402953cb54c1be0a4637183294096a4` |
| `reflection_callgraph.jsonl` | 3,267,179 | 12,971 | 1 (not split) | `6a0c4f147d23e9564dd05da19b65d6020dbbed59f6d9316a96261abb57177510` |

Part SHA-256 values are in `index_manifest.json` (`datasets[].parts[]`).

#### Split / concat policy

- A logical JSONL is split when it exceeds 4 MiB (4,194,304 bytes).
- Parts target 4,128,768 bytes and must stay below 5 MiB (5,242,880 bytes).
- Splits occur only at LF line boundaries; encoding UTF-8 with LF endings.
- Concatenating `part-001`, `part-002`, ... in order reproduces the logical
  file byte-for-byte.
- Verify all parts and hashes:

```powershell
python tools\rev\concat_index.py --verify-all
```

- Reconstruct a logical file to a temp path (or stdout):

```powershell
python tools\rev\concat_index.py functions_index.jsonl --out C:\Users\RDP\AppData\Local\Temp\functions_index.jsonl
python tools\rev\concat_index.py strings_xrefs.jsonl --out C:\Users\RDP\AppData\Local\Temp\strings_xrefs.jsonl
```

#### JSONL schemas

- `functions_index.jsonl` (schema `dgps4.rev.functions_index/1`): one row per
  function. Fields: `a` = entry VA, `s` = size in bytes (0 unknown), `n` =
  custom name (if absent, synthesize `FUN_` + hex address without `0x`; records
  omit `n` for Ghidra auto names), `ns` = namespace/module (e.g. imported DLL),
  `t` = 1 thunk, `nr` = 1 no-return, `p` = 1 primary `.pdata` function start
  missing from Ghidra (contiguous chained-unwind fragments merged), `r` = 1
  UE reflection-only thunk missing from both (its `n` is `Class::Func`).
  Counts: 292,539 total = 291,499 Ghidra functions + 9 `.pdata`-only + 1,031
  reflection-only; 712 thunks; 38 no-return; 4,442 custom named; 600 with
  namespace. Built from Ghidra export 291,499 functions with 975,587 internal
  call edges (265,382 functions with outgoing edges) and 0 external function
  rows.
- `strings_xrefs.jsonl`: one row per *referenced* string. Fields: `a` = string
  VA, `e` = encoding (`a` narrow/ASCII, `w` wide UTF-16), `v` = value, `r` =
  list of code xref from-VAs (inside `.text`), `d` = list of data/other xref
  from-VAs, `tr` = 1 if truncated at source (0 rows truncated). Only strings
  with ≥1 direct xref are indexed: 106,930 rows (166,713 code xrefs, 31,389
  data xrefs); 56,083 defined strings without xrefs are omitted (Ghidra
  defined 163,013 strings; 84,753 ASCII + 78,260 wide).
- `native_functions.jsonl`: one row per UFunction metadata/exec-table entry.
  Fields: `c` = class, `n` = function, `e` = exec thunk VA, `g` = getter thunk
  VA, `t` = exec table VA, `gt` = getter table VA, `nv` = UFunction name string
  VA, `m` = metadata record VA, `ctor` = class registration function VA,
  `f1`/`f2` = UFunction flags, `p` = parameter struct VA. Rows with no metadata
  record (extra exec-table entries) have `nv/m/ctor/f1/f2/p` null. Counts:
  13,307 metadata entries + 494 extra exec rows = 13,801 rows; 1,253 unique
  class ctors (557 named, 696 unresolved), 977 exec tables, 801 getter tables,
  10,698 rows with exec thunk, 11,215 with getter thunk, 1,125 game rows (944
  with exec, 762 with getter — joins `analysis/gameplay/classes.json`).
- `reflection_callgraph.jsonl`: 12,971 rows for 1,183 reflection classes.
  Fields: same `c/n/e/g/m/t/nv` keys plus `callees` (callees of exec thunks,
  47,319 edges), `callers` (direct callers of exec thunks, 0 edges found),
  `getter_callers` (direct callers of getter thunks, 11 edges), `name_refs`
  (xrefs to the UFunction name string at `nv`, 21,165 refs in 12,353 rows),
  `ext` (external imports, if any). Pairs are `[va]` or `[va, name_record]`.

### Auxiliary JSON and TSV

| File | Bytes | Purpose |
|---|---|---|
| `pe_meta.json` | 3,571 | PE header, 8 sections, `.pdata`: 458,666 entries → 458,625 valid `.text` ranges / 275,393 primary starts / 183,232 chained-unwind fragments, 95.52% `.text` coverage |
| `imports.json` | 136,534 | 41 DLLs, 963 imported functions |
| `exports.json` | 11,146 | 94 exports (ordinal base 1) |
| `vtables_rtti.json` | 441,236 | 577 type descriptors, 541 complete object locators/vtables (MSVC RTTI; UE classes compile without RTTI and are indexed via reflection) |
| `ue_reflection_tables.json` | 862,238 | extracted UFunction metadata/table records joined to classes |
| `native_reflection_summary.json` | 2,530 | method description + counts for `native_functions.jsonl` |
| `ue_classes_index.json` | 387,465 | 533 game classes with 1,125 functions (944 exec, 762 getter) |
| `ue_classes_summary.json` | 540 | counts/notes for the above |
| `functions_summary.json` | 1,412 | function inventory counts and Ghidra export summary |
| `strings_summary.json` | 526 | string/xref counts |
| `call_graph_summary.json` | 8,390 | call-edge counts and top callees/callers |
| `reflection_callgraph_summary.json` | 5,384 | reflection graph counts and top rows |
| `decompile_targets.tsv` | 14,050 | 132 targeted decompilation rows (4 comment lines + 132 data rows) |
| `decompiled/*.c` | 436,934 (132 files) | targeted Ghidra pseudo-C, LF line endings |
| `decompiled/decompile_manifest.jsonl` | 35,963 | per-target result: key, name, requested/entry VA, Ghidra name, namespace, size, `created_on_demand`, `ok`, file, chars, ms |
| `key_functions.json` | 220,336 | curated 77-function map with observed evidence |
| `index_manifest.json` | 6,351 | dataset/part/aux hashes and split policy |
| `pipeline_run.json` | 9,736 | commands, tool versions, script SHA-256 list, stage runtimes, analysis cache timestamps |

## Key-function map (`analysis/rev/key_functions.json`)

Schema `dgps4.rev.key_functions/1`; spec `tools/rev/key_functions_spec.json`
(SHA-256 `f81adb679852919fb1a8784f8c3f42b958d703e185d27a36d82549ceb21bb5f0`),
builder `tools/rev/build_key_functions.py`. Every entry contains the curated
spec fields plus observed evidence appended by the builder: PE section check,
`function_inventory` row from `functions_index.jsonl` (or
`in_functions_index: false` for the on-demand stub), `ue_reflection_row` from
`native_functions.jsonl` when matched, `reflection_callgraph` summary, and
`decompile` reference (`file`, `bytes`, `sha256`, `created_on_demand`).

Summary: **77 functions**, all 8 required categories present; confidence:
19 `confirmed`, 49 `high`, 8 `medium`, 1 `low`; 58 have native UE reflection
rows; 3 have duplicate reflection mappings (shared exec-thunk addresses);
77/77 decompiled; 14 of the key functions' decompile files were created on
demand (16 exec thunks have no auto-analysis function because they are
indirect-call targets; 14 of those are key functions). One key function
(`p01_bp_string_wrapper` `0x140f9cbc0`) is absent from `functions_index.jsonl`
and marked `function_inventory.in_functions_index=false` (see below).

Confidence levels: `confirmed` (direct PE/reflection/string evidence at the
exact address + corroborated call chain/body), `high` (direct
disassembly/reflection + clear role), `medium` (observed but inferred/shared
attribution), `low` (supporting/accessor only), `hypothesis` (candidate by
nearby string; not confirmed). No entry currently uses `inferred`/`hypothesis`.

### Blueprint dispatch anchors and corrected supporting evidence

- **ProcessEvent = `0x1414cf160`** (high): UObject vtable `0x146978150` slot 74
  (`0x1469783a0`) holds `0x1414cf160`; body tests `[UFunction+0xb0] & 0x400`
  (FUNC_Native), makes object vtable `+0x258/+0x260` calls, reads
  `UFunction+0xc8/+0xd8`, and calls `UFunction::Invoke` `0x1413ee620` at
  `0x1414cf496`. Independent p37 cross-check (agent-8) agrees. The literal
  strings `ProcessEvent`, `ProcessInternal`, `ProcessLocalScriptFunction` do
  **not** occur in the stripped exe, so attribution rests on the fixed vtable
  slot and dispatch body.
- **UFunction::Invoke = `0x1413ee620`** (high): resolves the script function,
  stores the UFunction at `FFrame+0x90`, loads `[UFunction+0xd8]` and executes
  `callq *%rax` (`rcx`=func ptr/code, `rdx`=FFrame, `r8`=result buffer), then
  restores `FFrame+0x90`. Called by ProcessEvent at `0x1414cf496`.
- **`0x141304920` (`p01_bp_ubergraph_dispatch`)** is *not* a BP dispatcher.
  It is an `UnrealNames.cpp` hardcoded-FName registration block containing the
  ASCII `ExecuteUbergraph` literal (`0x146963e80`, code xref `0x1413069c0`);
  it references the wide strings `D:\build\++UE5\Sync\Engine\Source\Runtime\Core\Private\UObject\UnrealNames.cpp`
  and `FNamePool.DuplicateHardcodedName` (code xref `0x141307e0e`). p37
  (agent-8) identified this; kept as supporting evidence only (`cross_refs`:
  `p37`).
- **`0x14130dd90` (`p01_bp_property_name_switch`)** replaces the old
  `p01_bp_ubergraph_accessor` entry (`0x14130e261`). `0x14130e261` is a
  mid-function jump-table case inside `FUN_14130dd90` (`0x14130dd90..0x14130e5e5`,
  body 2,037 addresses): `lea rax,[0x146962dc0]; ret` returning the wide
  `ExecuteUbergraph` string, one case among property type-name returns (`None`,
  `ByteProperty`, `IntProperty`, `ObjectProperty`, ...). Kept as supporting
  evidence only.
- **`0x140f9cbc0` (`p01_bp_string_wrapper`)** is a 19-byte tail-jump stub:
  `lea rdx,[0x146962dc0]` (wide `ExecuteUbergraph`), `lea rcx,[0x1488f5aa0]`,
  `jmp 0x141304720`, followed by `int3` padding. The call to `0x1414d0060`
  belongs to the separate next function `0x140f9cbe0` after the padding, not to
  this stub. It is unreferenced by direct code and was created on demand by
  `DecompileTargets`.
- **`0x141304720` (`p01_bp_static_string_helper`)** is called by
  `0x140f9cbc0` with the wide `ExecuteUbergraph` string; it scans the wide
  string / static-string bookkeeping. Supporting evidence only.

### Full map

### entry (5)

| id | address | confidence | role |
|---|---|---|---|
| `p01_entry_engine_loop_alt` | `0x1444639e0` | high | Engine-loop wrapper called by guarded main; tail-calls the loop runner 0x1444636c0 |
| `p01_entry_guarded_main_call` | `0x144464d10` | high | Guarded main/launch routine: parses crash/affinity command-line switches and invokes the engine loop wrapper |
| `p01_entry_winmain_wrapper` | `0x14446c5c0` | high | UE WinMain wrapper; forwards to guarded main and runs post-main cleanup |
| `p01_entry_crt_main` | `0x1467cb4b4` | high | CRT main trampoline that builds WinMain arguments and calls the UE WinMain wrapper |
| `p01_entry_pe_entry` | `0x1467cb628` | confirmed | PE AddressOfEntryPoint (CRT/security init and jump to CRT main) |

### engine_loop (6)

| id | address | confidence | role |
|---|---|---|---|
| `p01_engine_exit` | `0x144462f70` | high | Engine loop exit/cleanup stage called after the tick loop terminates |
| `p01_entry_engine_loop_runner` | `0x1444636c0` | confirmed | UE engine loop runner (GuardedMain-equivalent): PreInit, Init, tick loop, Exit |
| `p01_engine_init` | `0x144463a20` | high | Engine loop initialization stage (FEngineLoop::Init candidate) |
| `p01_engine_preinit_poststartup` | `0x144465c70` | medium | Candidate PostInit/PreInitPostStartupScreen stage in engine startup (single-helper body) |
| `p01_engine_preinit_prestartup` | `0x1444679b0` | high | Engine pre-initialization (pre-startup-screen) stage called by the loop runner |
| `p01_engine_tick` | `0x14446b0a0` | high | Engine frame/tick routine called repeatedly by loop runner |

### blueprint_dispatch (6)

| id | address | confidence | role |
|---|---|---|---|
| `p01_bp_string_wrapper` | `0x140f9cbc0` | medium | 19-byte tail-jump stub loading the wide ExecuteUbergraph string (rdx) and destination buffer 0x1488f5aa0 (rcx), then jumping to 0x141304720 (supporting evidence only) |
| `p01_bp_static_string_helper` | `0x141304720` | medium | Helper that processes the wide ExecuteUbergraph string (length/high-bit flag, static string bookkeeping) |
| `p01_bp_ubergraph_dispatch` | `0x141304920` | medium | UnrealNames.cpp hardcoded-FName registration block containing the ASCII ExecuteUbergraph literal (supporting evidence only; not a BP dispatcher) |
| `p01_bp_property_name_switch` | `0x14130dd90` | low | Property/type-name switch function whose case block at 0x14130e261 returns the wide ExecuteUbergraph string (supporting evidence only; not a BP dispatcher) |
| `p01_bp_u_function_invoke` | `0x1413ee620` | high | UFunction::Invoke - dispatches through the UFunction exec-thunk pointer at UFunction+0xd8 |
| `p01_bp_process_event` | `0x1414cf160` | high | UObject::ProcessEvent - Blueprint/UFunction execution dispatcher (UObject vtable slot 74) |

### event_script (14)

| id | address | confidence | role |
|---|---|---|---|
| `p01_event_script_abort` | `0x144480ec0` | high | CBS_ScriptInstance::Abort UE reflection exec thunk |
| `p01_event_command_execute` | `0x144481480` | medium | Shared reflection exec thunk mapped to CBS_Command::Execute (also mapped to BCS_DrinkResultEffect::PostApply) |
| `p01_event_command_finish` | `0x1444817c0` | high | CBS_Command::FinishExecute UE reflection exec thunk |
| `p01_event_exec_context_init` | `0x144482090` | high | CBS_ExecutionContext::Initialize UE reflection exec thunk |
| `p01_event_script_start` | `0x144484090` | confirmed | CBS_ScriptInstance::Start UE reflection exec thunk |
| `p01_event_script_start_impl` | `0x14448af30` | high | CBS_ScriptInstance::Start implementation body called by the reflection thunk |
| `p01_event_command_execute_thunk` | `0x144c55110` | medium | Shared vtable/reflection exec thunk mapped to BCS_EventScriptCommand::Execute (also mapped to PaperZDAnimInstance::OnInit) |
| `p01_event_dialogue_text_revealed` | `0x144ccf3e0` | high | BCS_ChobiCommand_Dialogue::HandleTextRevealed event callback (exec thunk) |
| `p01_event_play_movie` | `0x144cdbcd0` | high | BCS_ChobiCommand_PlayMovie::HandlePlayMovie event callback (exec thunk) |
| `p01_event_select_glass_selected` | `0x144ce3cc0` | high | BCS_ChobiCommand_WaitSelectGlass::HandleGlassSelected event callback (exec thunk) |
| `p01_event_pick_key_confirmed` | `0x144ce3e40` | high | BCS_ChobiCommand_WaitPickKeyItems::HandleSelectionConfirmed event callback (exec thunk) |
| `p01_event_execute_event_script` | `0x144cf7320` | confirmed | BCS_EventScriptSubsystem::ExecuteEventScript UE reflection exec thunk |
| `p01_event_command_finish_execute` | `0x144cf74d0` | high | BCS_EventScriptCommand::FinishExecute UE reflection exec thunk |
| `p01_event_execute_event_script_impl` | `0x144db09c0` | high | Implementation body reached from BCS_EventScriptSubsystem::ExecuteEventScript |

### bar_drink_skill (11)

| id | address | confidence | role |
|---|---|---|---|
| `p01_skill_component_activate` | `0x144cf6440` | confirmed | BCS_DrinkerSkillComponent::ActivateSkillItem UE reflection exec thunk |
| `p01_drink_status_can_drink` | `0x144cf6d30` | high | BCS_DrinkerStatusComponent::CanDrink UE reflection exec thunk |
| `p01_drink_status_drink` | `0x144cf70e0` | confirmed | BCS_DrinkerStatusComponent::Drink UE reflection exec thunk |
| `p01_drink_status_init` | `0x144cf8b00` | high | BCS_DrinkerStatusComponent::Init UE reflection exec thunk |
| `p01_drink_status_would_bust` | `0x144cfb360` | confirmed | BCS_DrinkerStatusComponent::WouldBustOnDrink UE reflection exec thunk |
| `p01_bar_calc_drink_deck_bonus` | `0x144d1c8c0` | confirmed | BCS_MainGameSubsystem::CalcDrinkDeckBonus UE reflection exec thunk |
| `p01_bar_calc_victory_coin_reward` | `0x144d1ca70` | confirmed | BCS_MainGameSubsystem::CalcVictoryCoinReward UE reflection exec thunk |
| `p01_maingame_can_use_trick` | `0x144d1ceb0` | high | BCS_MainGameSubsystem::CanUseTrick UE reflection exec thunk |
| `p01_maingame_init_drink_deck` | `0x144d232e0` | high | BCS_MainGameSubsystem::InitDrinkDeck UE reflection exec thunk |
| `p01_maingame_setup_drink_deck` | `0x144d29d40` | high | BCS_MainGameSubsystem::SetupDrinkDeck UE reflection exec thunk |
| `p01_maingame_take_drink_deck` | `0x144d2a7d0` | high | BCS_MainGameSubsystem::TakeDrinkFromDeck UE reflection exec thunk |

### search_scoring_fam (15)

| id | address | confidence | role |
|---|---|---|---|
| `p01_maingame_add_fam_rule_gauge` | `0x144d1b7f0` | confirmed | BCS_MainGameSubsystem::AddFamRuleGauge UE reflection exec thunk |
| `p01_maingame_apply_fam_skill` | `0x144d1bf50` | confirmed | BCS_MainGameSubsystem::ApplyFamSkill UE reflection exec thunk |
| `p01_search_build_assignments` | `0x144d1c7e0` | confirmed | BCS_SoulSubsystem::BuildSearchAssignments UE reflection exec thunk |
| `p01_soul_effective_required_coin` | `0x144d1f4b0` | high | BCS_SoulSubsystem::GetEffectiveRequiredCoin UE reflection exec thunk |
| `p01_soul_round_coin_multiplier` | `0x144d20980` | high | BCS_SoulSubsystem::GetRoundCoinGainedMultiplier UE reflection exec thunk |
| `p01_soul_special_drink_multiplier` | `0x144d218a0` | confirmed | BCS_SoulSubsystem::GetSpecialDrinkRateMultiplier UE reflection exec thunk |
| `p01_maingame_fam_gauge_full` | `0x144d239a0` | high | BCS_MainGameSubsystem::IsFamRuleGaugeFull UE reflection exec thunk |
| `p01_maingame_bartender_fam_gauge` | `0x144d24f40` | high | BCS_MainGameSubsystem::OnBartenderDrinkedForFamRuleGauge UE reflection exec thunk |
| `p01_search_update_alcohol` | `0x144d25a00` | high | BCS_SearchModeSubsystem::OnUpdateAlcohol UE reflection exec thunk |
| `p01_maingame_pay_fam_rule_cost` | `0x144d26100` | high | BCS_MainGameSubsystem::PayFamRuleChangeCost UE reflection exec thunk |
| `p01_maingame_reset_fam_gauge` | `0x144d273a0` | high | BCS_MainGameSubsystem::ResetFamRuleGauge UE reflection exec thunk |
| `p01_search_resume_from_save` | `0x144d27630` | high | BCS_SearchModeSubsystem::ResumeFromSave UE reflection exec thunk |
| `p01_maingame_select_random_fam_skill` | `0x144d279a0` | confirmed | BCS_MainGameSubsystem::SelectRandomFamSkillItem UE reflection exec thunk |
| `p01_search_start` | `0x144d2a550` | high | BCS_SearchModeSubsystem::Start UE reflection exec thunk |
| `p01_game_phase_start_thunk` | `0x144d2a620` | high | BCS_GamePhaseSubsystem::StartGamePhase UE reflection exec thunk |

### umg_ui (7)

| id | address | confidence | role |
|---|---|---|---|
| `p01_ui_settings_decide` | `0x144d1d860` | high | BCS_SettingMenuWidget::Decide UE reflection exec thunk |
| `p01_ui_choice_dialog_result` | `0x144d220c0` | confirmed | BCS_MenuRootWidget::HandleChoiceDialogResult UE reflection exec thunk |
| `p01_ui_open_choice_dialog` | `0x144d25a90` | confirmed | BCS_MenuRootWidget::OpenChoiceDialog UE reflection exec thunk |
| `p01_ui_open_confirm_dialog` | `0x144d25c30` | confirmed | BCS_MenuRootWidget::OpenConfirmDialog UE reflection exec thunk |
| `p01_ui_run_skill_set_item` | `0x144d29880` | high | BCS_RunSkillWidget::SetSkillScriptFromItem UE reflection exec thunk |
| `p01_ui_run_skill_start` | `0x144d2a6e0` | high | BCS_RunSkillWidget::StartSkillScript UE reflection exec thunk |
| `p01_ui_skill_card_init` | `0x144d356d0` | high | BCS_ViewModel_SkillItemCard::Initialize UE reflection exec thunk |

### save_profile (13)

| id | address | confidence | role |
|---|---|---|---|
| `p01_progress_add_battle_xp` | `0x144d1b220` | high | BCS_PlayerProgressSubsystem::AddBattleXP UE reflection exec thunk |
| `p01_progress_add_coin` | `0x144d1b310` | high | BCS_PlayerProgressSubsystem::AddCoin UE reflection exec thunk |
| `p01_save_async_save_data` | `0x144d1c540` | confirmed | BCS_PlayerProgressSubsystem::AsyncSaveData UE reflection exec thunk |
| `p01_save_delete_save_data` | `0x144d1d8a0` | high | BCS_PlayerProgressSubsystem::DeleteSaveData UE reflection exec thunk |
| `p01_save_does_save_exist` | `0x144d1d9e0` | confirmed | BCS_PlayerProgressSubsystem::DoesSaveDataExist UE reflection exec thunk |
| `p01_progress_cumulative_xp_table` | `0x144d1eac0` | high | BCS_PlayerProgressSubsystem::GetCumulativeXPTable UE reflection exec thunk |
| `p01_progress_effective_total_xp` | `0x144d1f550` | medium | BCS_PlayerProgressSubsystem::GetEffectiveTotalXP exec thunk (shared with GetTotalXP row) |
| `p01_progress_level_params` | `0x144d1fd10` | high | BCS_PlayerProgressSubsystem::GetLevelParams UE reflection exec thunk |
| `p01_soul_read_save` | `0x144d26460` | high | BCS_SoulSubsystem::ReadFromSaveData UE reflection exec thunk |
| `p01_save_request_initial` | `0x144d27160` | high | BCS_PlayerProgressSubsystem::RequestCreateInitialSaveData UE reflection exec thunk |
| `p01_save_restore_skill_items` | `0x144d275f0` | high | BCS_PlayerProgressSubsystem::RestoreCurrentSkillItemsFromSaveData UE reflection exec thunk |
| `p01_save_skill_items` | `0x144d277e0` | medium | BCS_MainGameSubsystem::SaveSkillItemsToSaveData UE reflection exec thunk |
| `p01_soul_write_save` | `0x144d2ad20` | high | BCS_SoulSubsystem::WriteToSaveData UE reflection exec thunk |

## Targeted decompiled pseudo-C

- Targets: `analysis/rev/decompile_targets.tsv` (4 comment lines + 132 data
  rows; target-key prefixes: `bp` 6, `entry` 6, `engine` 5, `event` 13,
  `bar` 3, `drink` 4, `skill` 1, `search` 5, `game` 3, `ui` 8, `save` 6,
  `progress` 6, `soul` 5, `maingame` 11, `impl` 50; exact keys in the TSV and
  `decompiled/decompile_manifest.jsonl`).
- Output: `analysis/rev/decompiled/<name>.c` for each target (132 files,
  436,934 bytes, LF line endings; 396,185 chars after line-ending
  normalization) plus `decompiled/decompile_manifest.jsonl` (132 rows,
  `ok=132`, `fail=0`).
- 17 targets were created on demand by `DecompileTargets.java`
  (`created_on_demand: true`): 16 short reflection exec thunks that Ghidra
  auto-analysis did not create as functions (indirect-call targets) plus the
  19-byte stub `0x140f9cbc0`. 16 of those thunks are present in
  `functions_index.jsonl` via the reflection fill (`r:1`); `0x140f9cbc0` is not,
  and `build_key_functions.py` records `in_functions_index=false` for it only
  when the decompile manifest has `ok=true` at the exact entry address and the
  `.c` file exists. Decompiling a target whose address falls inside an existing
  function (e.g. `0x14130dd90` target now used for `p01_bp_property_name_switch`)
  decompiles that containing function.
- Full run: `DecompileTargets ok=132 fail=0` in 70.13 s (first pass included
  creating on-demand functions); final reuse run: 27.79 s.
- Pseudo-C is Ghidra decompiler output for analysis, **not buildable source**.
  Some bodies contain `unaff_*`, `in()`, `WARNING: Bad instruction` or
  odd-looking register patterns where Ghidra's recovery failed; always
  correlate with disassembly (`llvm-objdump --start-address=... --stop-address=... -d --x86-asm-syntax=intel <exe>`)
  and `key_functions.json` evidence before acting on a claim.

## Peer access recipes

The indexes live on branch `agent-5/p01` (merged to `main` via the integrator
later). From any clone:

```powershell
# read a file straight from the branch without merging
git fetch origin agent-5/p01
git show origin/agent-5/p01:analysis/rev/key_functions.json > $env:TEMP\key_functions.json
git show origin/agent-5/p01:docs/rev/README.md > $env:TEMP\rev_readme.md

# verify committed indexes
cd repo
python tools\rev\verify_indexes.py --dir analysis\rev
python tools\rev\concat_index.py --verify-all
```

Query examples (stdlib Python; split files must be concatenated first or read
part-by-part):

```python
import json, glob, subprocess, sys

# 1) key function by id / address / category
kf = json.load(open(r'analysis\rev\key_functions.json', encoding='utf-8'))
by_id = {f['id']: f for f in kf['functions']}
print(by_id['p01_bp_process_event']['address'], by_id['p01_bp_process_event']['decompile']['file'])
for f in kf['functions']:
    if f['category'] == 'search_scoring_fam':
        print(f['address'], f['id'], f['confidence'])

# 2) stream function inventory across split parts
for p in sorted(glob.glob(r'analysis\rev\functions_index.part-*.jsonl')):
    for line in open(p, encoding='utf-8'):
        r = json.loads(line)
        if r['a'] == '0x1414cf160':
            print(r)   # {'a': '0x1414cf160', 's': 1030, 'n': '...'} (n absent => FUN_...)

# 3) search referenced strings
for p in sorted(glob.glob(r'analysis\rev\strings_xrefs.part-*.jsonl')):
    for line in open(p, encoding='utf-8'):
        r = json.loads(line)
        if 'Drink' in r.get('v', '') and len(r.get('r', [])) >= 1:
            print(r['a'], r.get('e'), r['v'], r.get('r')[:3])

# 4) reflection row by Class::Function
for line in open(r'analysis\rev\native_functions.jsonl', encoding='utf-8'):
    r = json.loads(line)
    if r['c'] == 'BCS_MainGameSubsystem' and r['n'] == 'CalcDrinkDeckBonus':
        print(r)
```

- To reconstruct full JSONL files for grep/jq:
  `python tools\rev\concat_index.py functions_index.jsonl --out $env:TEMP\functions_index.jsonl`
  (the script prints the output path / verification status).
- `analysis\rev\decompiled\p01_bp_process_event.c` etc. are directly readable.
- The raw Ghidra project and raw JSONL exports exist only on agent-5's VM at
  `C:\dgps4-cache\rev-work\` (not committed). To get additional functions
  decompiled, either add a row to `decompile_targets.tsv` and coordinate with
  agent-5 / run `analyzeHeadless ... -process ... -noanalysis -postScript DecompileTargets.java`,
  or run `tools/rev/run_pipeline.ps1` on another VM (full analysis ~56 min;
  copy `rev-work\ghidra_proj` + `rev-work\raw` if reusing).
- `analysis/rev/ue_classes_index.json` maps game classes/functions to
  exec/getter thunks; `analysis/gameplay/classes.json` is the upstream
  registration map from the gameplay/cooked-export workstream.

## Verification performed

```powershell
cd C:\dgps4-a5\repo
python tools\rev\verify_indexes.py --dir analysis\rev
# ALL CHECKS PASSED (exit 0)

python tools\rev\concat_index.py --verify-all
# OK functions_index.jsonl: 8264076 bytes, 292539 lines, split=True
# OK strings_xrefs.jsonl: 10746224 bytes, 106930 lines, split=True
# OK native_functions.jsonl: 3208580 bytes, 13801 lines, split=False
# OK reflection_callgraph.jsonl: 3267179 bytes, 12971 lines, split=False

python tools\rev\build_key_functions.py --dir analysis\rev --spec tools\rev\key_functions_spec.json --strict
# functions=77 categories={...8 categories...} decompiled=77 warnings=0
```

`verify_indexes.py` checks manifest schema/split limits, logical dataset sizes,
line counts and SHA-256 against parts, each part's size/lines/SHA-256 and
`max_part_bytes`, auxiliary JSON hashes, `key_functions` count ≥15 / schema /
all 8 categories / decompiled file existence and hashes, and decompile
manifest `ok`/failure counts.

Hashes of key committed files (SHA-256):

| File | SHA-256 |
|---|---|
| `analysis/rev/key_functions.json` | `f181c2d7fbc6f2b2b1f8ca7ab55e8ef3e4bbf1fb2fa1cbcc0d3d7ff65afae2bf` |
| `analysis/rev/index_manifest.json` | `ddfdab4b002115c4ff4756861c399446929c3dc8e1716f5868fae4f08c73ee76` |
| `analysis/rev/pipeline_run.json` | `b63a55a55048a4f0b480f733811c019834525771ff28deb57cfd2d43aa5b8ef7` |
| `tools/rev/key_functions_spec.json` | `f81adb679852919fb1a8784f8c3f42b958d703e185d27a36d82549ceb21bb5f0` |
| `tools/rev/build_key_functions.py` | `2bf955f8ad9806309006637142d2725925cb28c6146f0f3f31103c6f30312363` |
| `tools/rev/run_pipeline.ps1` | `2bce8f5dede8aa8896b120d50145dfe57f287dc3b0663109b6962ef78c9b6c3b` |
| `tools/rev/ghidra_scripts/PreAnalyzeConfig.java` | `7cdfbce71ff7b3e8fd7f0990f95e2136234dda09924d4f8897ec88564903b20f` |
| `tools/rev/ghidra_scripts/DecompileTargets.java` | `fa0fc256490f519e339005987b42ec84a6b3f788bb326b63040f72a7df0936fa` |
| `analysis/rev/decompile_targets.tsv` | `8cc0f37ef7a9f970fa0f1452a01fa6d46d58406536419e54e549c334e54d7592` |
| `analysis/rev/decompiled/p01_bp_process_event.c` | `6521fda3893cc65ba4925b6d3606297028d60d67479f254e0e9403ff254696a1` |

## Honest limitations and gotchas

- **Stripped exe:** no PDB/public symbols. Function names come from UE
  reflection metadata (`Class::Function`) and curated evidence; the rest are
  Ghidra auto names (`FUN_<addr>` synthesized when `n` is absent).
- **ProcessEvent has no literal string:** attribution rests on the UObject
  vtable slot 74 (`0x1469783a0` → `0x1414cf160`) and dispatch body calling
  `UFunction::Invoke` (`0x1413ee620`). `ExecuteUbergraph` string xrefs are
  FName/static-string supporting evidence only (see corrected entries above).
- **Disabled analyzers change coverage:** Create Address Tables, x86 Constant
  Reference Analyzer and Decompiler Parameter ID are off. Unreferenced code
  pointer stubs (like `0x140f9cbc0`) may be absent from
  `functions_index.jsonl`; `DecompileTargets` creates them on demand at the
  exact target address, and `build_key_functions.py` accepts such an entry only
  with an `ok` decompile-manifest row + existing `.c`. Do not treat
  `functions_index.jsonl` as exhaustive for unreferenced/unwind-less code.
- **First analysis attempt failed:** with only Create Address Tables disabled,
  the full pipeline failed at the analysis stage after 2140.91 s (exit -1)
  because the x86 Constant Reference Analyzer saturated the 12 GB heap and
  thrashed GC. Disabling it (plus Decompiler Parameter ID) let the rerun finish
  in 3358.66 s. See `tools/rev/ghidra_scripts/PreAnalyzeConfig.java`.
- **Reflection mapping uncertainty:** 696 of 1,253 class ctors are unresolved
  when joining to `classes.json`; rows with shared exec thunks (e.g.
  `0x144c55110`, `0x144481480`, `0x144d1f550`) have duplicate mappings and
  lower confidence. `native_functions.jsonl` includes 494 extra exec-table
  entries without metadata (null metadata fields).
- **Reflection call graph is sparse for exec callers:** 0 direct exec-thunk
  callers and 11 getter-thunk callers were found; exec thunks are normally
  reached indirectly through vtable/reflection dispatch, so use `name_refs`
  and reflection metadata rather than expecting direct call edges.
- **String index is referenced-only:** 56,083 defined strings without xrefs are
  omitted; 0 strings were truncated at source.
- **RTTI:** only 541 vtables/577 type descriptors (MSVC RTTI for C++/std/
  third-party classes); UE classes are compiled without RTTI and must be found
  via the reflection indexes.
- **Pseudo-C caveats:** Ghidra output is analysis-only and occasionally
  degrades on unusual code (`unaff_*`, bad-instruction warnings); decompiled
  files can be large (e.g. `p01_engine_preinit_prestartup.c` 68,604 bytes).
- **`index_manifest.json` / `pipeline_run.json` freshness:** they describe the
  final reuse run (`-SkipAnalyze`); the analysis timestamps are recorded in
  `pipeline_run.json.analysis_cache` (from `logs/analyze_time.txt`), not in the
  step list (the analyze step is intentionally absent in reuse mode).
- Raw logs, the Ghidra project database and raw JSONL exports are intentionally
  not committed and remain on agent-5's VM.

## Related reports and cross-references

The spec cross-references the CUE4Parse cooked export (`a14`, 3,672 packages;
manifest `analysis/gameplay/cooked_export_manifest.json` SHA-256
`4a392d361dc54a8931a6fc8c46e0abcf8b801024ddc5e13398e4895f23373bf0`) and
existing reports: `a14`, `b01`, `b05`, `b08`, `b09`, `b14`, `b15`, `b18`,
`g01`, `g02`, `g03`, `b10`, `d09` (sizes/hashes embedded in
`key_functions.json.cross_references`), plus p37 (agent-8) cross-check for
ProcessEvent/UnrealNames. Task report: `reports/tasks/p01.md`.
