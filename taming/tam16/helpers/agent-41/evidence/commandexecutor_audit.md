# CommandExecutor.cs independent IL-loss / Roslyn-error audit (tam16, helper agent-41)

- target: `Reception/Controllers/CommandExecutor.cs` (527872 bytes, 18671 lines)
- baseline sha256: `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d`
- raw388 sha256: `138680243cb1a96b60ce116cdc4eeb8d2abaf5c90cff8f5e97b32914af451a7e` (identical to baseline: False)
- baseline vs raw388: 4 hunks; markers raw388 {"//IL_": 890, "NoteDecompilerIssue": 414, "Method not found @": 176} vs baseline {"//IL_": 890, "NoteDecompilerIssue": 410, "Method not found @": 176}. baseline_wave3 already carries the tam12 partial CommandExecutor fix (<StartOutfitChangeFlow>b__2/b__3 lambdas became onOutfitChange(); onFinish(); with IL-evidence comments), removing 4 NoteDecompilerIssue calls and 2 /*Error ...*/ hard markers versus raw388.
- whole-tree baseline compile: 12849 errors / 111 files with errors / 388 sources / 271 refs
- target baseline: **422 Roslyn errors**, **1476 harness markers** (//IL_=890, NDI calls=410, MNF strings=176), hard markers=0

## Error codes
| code | count |
|---|---:|
| CS0030 | 227 |
| CS0019 | 131 |
| CS0266 | 21 |
| CS0104 | 14 |
| CS1061 | 13 |
| CS0023 | 8 |
| CS0122 | 5 |
| CS1510 | 3 |

## NoteDecompilerIssue calls (410) by category
| category | count |
|---|---:|
| unmanaged_memory_load | 181 |
| method_not_found | 176 |
| unknown_call_target_operand | 30 |
| not_implemented_instruction | 9 |
| indirect_jump | 7 |
| invalid_instruction | 4 |
| indirect_call | 2 |
| invalid_numeric_operand | 1 |

## Method buckets (parsed 450 methods; 252 clean; 198 touched)
| bucket | methods | errors | NDI calls | hard NDI | //IL_ |
|---|---:|---:|---:|---:|---:|
| il_loss_plus_errors | 70 | 273 | 257 | 198 | 542 |
| errors_without_hard_ndi | 47 | 149 | 13 | 0 | 336 |
| il_loss_hard_markers_only | 23 | 0 | 37 | 36 | 5 |
| mnf_or_il_comments_only | 58 | 0 | 103 | 0 | 7 |
| clean | 252 | 0 | 0 | 0 | 0 |

## Top error methods
| errors | lines | hard NDI | //IL_ | signature |
|---:|---|---:|---:|---|
| 36 | 13163-13453 | 0 | 42 | `private unsafe ExpressionTokens GetRefusalWarningTokens(GameState state, int tier, bool isRage)` |
| 27 | 11371-11947 | 22 | 34 | `public Reaction ExecuteOrder(string commandId)` |
| 19 | 14272-14528 | 13 | 25 | `public unsafe void ExecuteTouch(string commandId)` |
| 16 | 10688-11038 | 1 | 39 | `public unsafe void ApplyAutoRedressTurn()` |
| 13 | 3054-3172 | 0 | 18 | `private unsafe bool MoveNext()` |
| 10 | 8405-8701 | 2 | 17 | `private unsafe bool MoveNext()` |
| 10 | 10537-10672 | 2 | 5 | `private void StartOutfitChangeFlow(string commandId, OutfitState targetState, CommandDefinition cmd, GameState` |
| 10 | 15392-15647 | 4 | 21 | `private void OnSexTick()` |
| 8 | 1210-1348 | 0 | 15 | `private unsafe bool MoveNext()` |
| 8 | 13061-13161 | 9 | 13 | `private unsafe ExpressionTokens? GetRageQuitTokens(DanaController dana, GameState state)` |
| 7 | 1816-1942 | 2 | 8 | `private bool MoveNext()` |
| 7 | 5184-5336 | 1 | 10 | `private bool MoveNext()` |
| 6 | 586-736 | 1 | 14 | `private unsafe bool MoveNext()` |
| 6 | 11351-11369 | 0 | 1 | `private bool IsUndressing(OutfitState from, OutfitState to)` |
| 6 | 13581-13726 | 5 | 13 | `private unsafe void TriggerOrderExpression(CommandDefinition cmd, GameState state, Reaction reaction, bool for` |
| 6 | 16419-16573 | 4 | 14 | `private void TickProgressLog(GameState state)` |
| 6 | 17682-17762 | 1 | 6 | `public void TryRunFellatioCompanionRound(string commandId)` |
| 5 | 3814-3952 | 2 | 9 | `private unsafe bool MoveNext()` |
| 5 | 6315-6417 | 0 | 11 | `private unsafe bool MoveNext()` |
| 5 | 11971-12065 | 5 | 8 | `private unsafe void OnStrainChoice(int selected, string commandId, CommandDefinition cmd, GameState state)` |
| 5 | 14797-15043 | 6 | 15 | `private void ApplyTouchEffects(CommandDefinition cmd, GameState state, TouchCategory cat, int tier, bool allow` |
| 5 | 15902-15999 | 5 | 8 | `private unsafe void OnStrainMasturbationChoice(int selected, string commandId, CommandDefinition cmd, GameStat` |
| 5 | 17815-17867 | 0 | 6 | `private GuestGameState FindBlowjobTargetGuest(GameState state)` |
| 4 | 5711-5922 | 0 | 12 | `private unsafe bool MoveNext()` |
| 4 | 6182-6248 | 1 | 6 | `private unsafe bool MoveNext()` |

## Method-not-found addresses (15 unique, 176 calls)
| address | CE calls | raw files | baseline files | resolved files |
|---|---:|---:|---:|---:|
| 18032C750 | 102 | 108 | 61 | 47 |
| 1804332D0 | 12 | 2 | 1 | 1 |
| 180427E70 | 10 | 2 | 1 | 1 |
| 1803EDE40 | 7 | 24 | 14 | 10 |
| 18041E250 | 7 | 2 | 1 | 1 |
| 18032B9C0 | 7 | 89 | 64 | 25 |
| 18032C370 | 7 | 80 | 59 | 21 |
| 180482B60 | 6 | 2 | 1 | 1 |
| 180433420 | 5 | 3 | 2 | 1 |
| 180405B20 | 4 | 5 | 3 | 2 |
| 180433BF0 | 3 | 1 | 1 | 0 |
| 1804333E0 | 2 | 1 | 1 | 0 |
| 180552BE0 | 2 | 6 | 4 | 2 |
| 18041E330 | 1 | 2 | 1 | 1 |
| 18101C140 | 1 | 51 | 28 | 23 |

## IEnumerator.Reset methods
- explicit `void IEnumerator.Reset()` methods in C#: 51, carrying 102 `Method not found @18032C750` calls
- methods whose body is exactly those two notes + `throw new NotSupportedException()`: 51

## IL dump (`ilspycmd -il -t Reception.Controllers.CommandExecutor`)
- sha256 `5f782c9bc6242f04748d7850b905902130bbe29509918eb1c6cc9e9a4437b3ac`, 63335 lines, 569 IL methods, 583 NoteDecompilerIssue note calls
- IL note categories: {"unmanaged_memory_load": 179, "method_not_found": 177, "warning_non_empty_stack": 113, "warning_this_local_not_found": 57, "unknown_call_target_operand": 30, "indirect_jump": 9, "not_implemented_instruction": 9, "indirect_call": 4, "invalid_instruction": 4, "invalid_numeric_operand": 1}
- IL `IEnumerator.Reset` methods: 51; bodies with 2 live-path `Method not found @18032C750` notes + newobj NotSupportedException + throw: 51. Each also carries 2 Cpp2IL warning notes in the unreachable tail after `ret` (total 4 note calls per Reset body).
- C# active NDI calls vs IL note calls: 410 vs 583 (IL counts include the unreachable-tail warning notes and notes Cpp2IL emitted directly only in IL)
- IL method-not-found address counts: `{"18032C750": 102, "1804332D0": 12, "180427E70": 10, "18032B9C0": 8, "1803EDE40": 7, "18041E250": 7, "18032C370": 7, "180482B60": 6, "180433420": 5, "180405B20": 4, "180433BF0": 3, "1804333E0": 2, "180552BE0": 2, "18041E330": 1, "18101C140": 1}`

## Verdict
CommandExecutor.cs is NOT cleanly recoverable from the recovered Assembly-CSharp IL alone: 198 of 450 parsed methods are touched (422 Roslyn errors; 410 active NoteDecompilerIssue calls = 176 method-not-found + 234 hard IL-loss notes: unmanaged-memory-load 181, unknown-call-target 30, not-implemented-instruction 9, indirect-jump 7, invalid-instruction 4, indirect-call 2, invalid-numeric 1). Only the 51 iterator `IEnumerator.Reset` stubs (102 `Method not found @18032C750` calls) are an exact mechanical resolution (`throw new NotSupportedException();`, confirmed in the IL dump and by 47 already-resolved raw388 files). A further 69 method-not-found calls belong to 12 addresses that have at least one resolved precedent file in baseline_wave3 (HYPOTHESIS per precedent; see address_resolution.json: resolved_delta_samples + comment_precedents + ce_call_sites). 5 method-not-found calls (180433BF0 x3, 1804333E0 x2) have no resolved precedent in the 388-source tree. The 234 hard notes reference lost native loads/indirect targets; no native GameAssembly.dll/il2cpp binary exists on the fleet to recover them, so these methods need semantic HYPOTHESIS reconstruction or remain explicit blockers. No clean 0/0 full-file override is claimed by agent-41; this audit + tooling are the evidence base for the CE blocker/owner reconstruction and the inputs for independent verification.
