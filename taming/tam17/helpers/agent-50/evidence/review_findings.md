# tam17 helper review findings — agent-50

Independent verification of the cluster C artifacts integrated on
`origin/agent-58/tam17` (`34908707`), against fresh IL dumps from the recovered
`Assembly-CSharp.dll` and fresh Roslyn compiles of the canonical wave-3 baseline.
No owner file was edited in place; the OSS fix candidate lives in
`Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`.

## Source authenticity

| Artifact | Bytes | sha256 |
|---|---:|---|
| `C:\taming\GameAssemblies\Assembly-CSharp.dll` (recovered) | 3,726,848 | `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` |
| fresh IL `WRMY.Lobby.OpeningStageScript` | 534,789 | `0810f6e7d80ab82501381dd124c0abc9d6c7c7827cee504c4d3b8ed5bd125471` |
| fresh IL `WRMY.Opening.PlayerNameEntry` | 194,358 | `e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da` |
| fresh IL `ArinRequest` | 744,547 | `ca0eed7e23c216d9ffa4eccea7bfeb985793facc57bb73a44dbf78bbb293e8d9` |
| fresh IL `Reception.Controllers.ExpressionResolver` | 227,425 | `4021b1e1763b34511b44fad78e36172767c46548b05e82228727ad5f1b71f4e8` |
| raw388 wave-3 baseline OSS | 173,458 | `a1f6890d8e8384e3927ce78c2d30869fb356d77f05aae1e9e69e960878e9a1dd` |
| raw388 wave-3 baseline PNE | 115,894 | `8e85bbb68412facc965207bc33a4d06449029c87cab5e4fa9d67894b973790f4` |
| raw388 wave-3 baseline AR | 224,111 | `1f58c3e76ca3ac2f130774bb41a388539e4ee635d0050dc105ef7dce852b4bb4` |
| raw388 wave-3 baseline ER | 118,755 | `3f6e91ed24bf85b9f41f016461a78ce8ecefe35b2ee3e2ebb786337bf0e75d3c` |
| a58 accepted OSS override | 76,762 | `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71` |
| a58 accepted PNE override | 21,112 | `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50` |
| OSS fix candidate (this branch) | 78,859 | `c671ba3a16fa76c0c95bf0fb586989f02ffe220ef6361b02ccf8b1edafe20ffa` |

IL dumps were produced with `ilspycmd 11.3.0.10298` (`-il -t <type>`); dumps,
not binaries, are committed as text excerpts/excerpts only.

## OpeningStageScript.cs (OSS) — 5 findings

The accepted a42 override compiles cleanly (302 → 0 errors, 627 → 0 markers) and
carries 35 `HYPOTHESIS` lines, but five behavioral sites are wrong or
unannotated when compared with the fresh IL. All five were fixed in the helper
candidate (`evidence/oss_fix.diff`, +38/-14 lines).

### 1. `Switch` — boxed bool null test is never true (HIGH, IL-confirmed)

* Override (a58 lines 2111–2115):
  ```csharp
  object obj = sway & on;
  if (obj == null) { return; }
  ```
* IL: `OpeningStageScript::Switch`, RVA `0x1629d8`, IL lines 11449–11569
  (`evidence/il/il_Switch.txt`):
  ```
  IL_005e: ldarg sway
  IL_0062: ldarg on
  IL_0066: and
  IL_0067: stloc 9
  IL_006b: ldloc 9
  IL_006f: ldc.i4 0
  IL_0074: ceq
  IL_0076: stloc 10
  IL_007a: ldloc 10
  IL_007e: brtrue IL_010e   ; return
  ```
* Defect: no boxing and no null check exist in the IL; it tests the integer
  result == 0. `(object)(sway & on)` is a boxed `bool` and never null, so `Switch`
  always starts `Sway(go, …)` even when `sway & on` is false. The baseline's
  `//IL_006b: Expected Obj, but got I4` marker was dropped without fixing the
  condition.
* Fix: `if ((sway & on) == false) { return; }` (a58 baseline had these markers on
  the old `(object)` shape; the fixed C# compiles to the equivalent `and`/`ceq`).
* Confidence: definite.

### 2. `_003CJolt_003Ed__9.MoveNext` — unused random offset, uninitialized Nudge args (HIGH, IL-confirmed defect; lost scale is HYPOTHESIS)

* Override (a58 lines 1338–1353):
  ```csharp
  Vector2 vector = default;
  ...
  Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
  Nudge(rt, vector, vector, _003Cvia_003E5__2);
  ...
  Nudge(rt, vector, vector, _003Cvia_003E5__2);
  ```
  Not annotated.
* IL: `'<Jolt>d__9'::MoveNext`, RVA `0x227800`, IL lines 7271–7476
  (`evidence/il/il_Jolt_MoveNext.txt`, factory `evidence/il/il_Jolt_factory.txt`):
  * `IL_0088` stores `rt.anchoredPosition` into `<basePos>5__3`; the field is
    never loaded anywhere in `MoveNext`.
  * `IL_011c: call Random::get_insideUnitCircle()`, `IL_0121: stloc 12`; `ldloc 12`
    never appears.
  * Both `Nudge` calls (`IL_013e`, `IL_017d`) pass `ldloc 15` twice; `stloc 15`
    never appears (4 `ldloc 15`, 0 `stloc 15`).
  * The `px` field exists (`.field public float32 px`) and is initialized by the
    `Jolt` factory (`RVA 0x162d6c`, `IL_001a: stfld <Jolt>d__9::px`), but is never
    loaded in `MoveNext`.
* Defect: the override supplies `(0,0)` for basePos and offset at every frame and
  leaves the stored base position/random draw unused. `Nudge` (RVA `0x162b7c`,
  `evidence/il/il_Nudge.txt`) sets `anchoredPosition` for non-viaFocus; the
  override's own HYPOTHESIS reading computes `basePos + offset`, so the shaken
  element is teleported to `(0,0)` and stays there after the coroutine ends.
  With viaFocus, `SpeakerFocus.SetNudge(rt, (0,0))` also loses the jitter.
* Fix (HYPOTHESIS for the scale only): `offset = Random.insideUnitCircle * px`
  in the loop and `Nudge(rt, _003CbasePos_003E5__3, offset, via)`; final call
  `Nudge(rt, _003CbasePos_003E5__3, Vector2.zero, via)`. The IL proves the
  arguments/basePos/insideUnitCircle/px losses; the multiplication by `px` is the
  minimal reconstruction because `px` is a parameter never otherwise read.
* Confidence: defect definite; exact scaling factor open (IL loss).

### 3. `_003CWhoosh_003Ed__4.MoveNext` — default Nudge args teleport rect to origin (HIGH, IL-confirmed defect; lost offset is HYPOTHESIS)

* Override (a58 lines 1749–1750, 1827, 1846):
  ```csharp
  Vector2 vector = default;
  Vector2 vector2 = default;
  ...
  vector = anchoredPosition;   // stored to _003CbasePos_003E5__5, never read
  ...
  Nudge(_003Crt_003E5__2, vector2, vector2, _003Cvia_003E5__4);  // line 1827
  Nudge(_003Crt_003E5__2, vector2, vector2, _003Cvia_003E5__4);  // line 1846
  ```
  Not annotated.
* IL: `'<Whoosh>d__4'::MoveNext`, RVA `0x228ca8`, IL lines 9664–10101
  (`evidence/il/il_Whoosh_MoveNext.txt`):
  * State 0 stores `rt.anchoredPosition` through `loc34 → loc23`; `IL_042e`
    writes `loc23` into `<basePos>5__5`, which is never loaded again. On the
    `rt == null` branch `IL_0448: ldloc 29; stloc 23` stores the unassigned
    `loc29` into the same field.
  * Nudge call sites `IL_02a0` and `IL_0393` each pass `ldloc 29` twice and
    `<via>5__4`; across the whole method `ldloc 29` occurs 5 times (twice per
    Nudge call plus `IL_0448`) and `stloc 29` occurs 0 times.
  * `loc35` is loaded once and popped at `IL_0433: ldloc 35; pop`; `stloc 35`
    occurs 0 times.
* Defect: override passes `vector2 = default` (0,0) for basePos and offset to
  `Nudge`, so on the non-viaFocus path `anchoredPosition` is forced to `(0,0)`
  (teleport), while viaFocus calls `SetNudge(rt, (0,0))`. Callers: OSS line 533
  `trigger.StartCoroutine(Whoosh(go, 0.3f))` and EventScript display/cast paths
  (e.g. lines 514–560).
* Fix (HYPOTHESIS for the lost offset only): pass
  `Nudge(_003Crt_003E5__2, _003CbasePos_003E5__5, Vector2.zero, _003Cvia_003E5__4)`
  at both call sites. This preserves the base position without inventing an
  offset/fade formula; the original offset math (likely involving the popped
  `loc35`) remains an open IL-loss item.
* Confidence: defect definite; original offset formula open.

### 4. `ApplyEffect` — unknown-effect warning prints an empty line number (MEDIUM, IL-confirmed)

* Override (a58 lines 2585–2586, 2638, 2642):
  ```csharp
  string text2 = default;
  string text = text2;
  ...
  text = text2;   // two assignment paths
  ```
* IL: `OpeningStageScript::ApplyEffect`, RVA `0x164918`, IL lines 14405–15064
  (`evidence/il/il_ApplyEffect.txt`):
  * `IL_0025: ldloc 27; IL_0029: stloc 30`
  * `IL_020a: ldloc 27; IL_020e: stloc 30`
  * `IL_0319: ldloc 27; IL_031d: stloc 30`
  * `stloc 27` never occurs (`loc27` unassigned); `ldarg line` never occurs in
    the method body.
  * `IL_07b2: ldstr "[OpeningStage] Unknown Effect \""` … `IL_07c9: ldloc 30`
    (the warning concatenates text = local 30 after `" on line "`).
* Defect: warning logs `"... on line "` with empty text instead of the dialogue
  line argument.
* Fix: initialize `string text = line;` and assign `text = line;` in both paths.
* Confidence: high (only unassigned local of string type copied three times;
  `line` is the method's sole line string parameter).

### 5. `ShakesOnEntry` — always returns true (MEDIUM, IL artifact; semantic fix HYPOTHESIS)

* Override (a58 lines 2822–2823):
  ```csharp
  int num = text.IndexOf(value2, StringComparison.OrdinalIgnoreCase);
  int num2 = num >> 31;
  return (byte)(num2 ^ 1) != 0;
  ```
  Unannotated (baseline artifact retained).
* IL: `OpeningStageScript::ShakesOnEntry`, RVA `0x165608`, IL lines 15606–15716
  (`evidence/il/il_ShakesOnEntry.txt`):
  ```
  IL_00ce: call String::IndexOf(string, StringComparison)  ; 5 = OrdinalIgnoreCase
  IL_00d3: stloc 13
  IL_00d7: ldloc 13
  IL_00db: ldc.i4 31
  IL_00e0: shr
  IL_00e1: stloc 14
  IL_00e5: ldloc 14
  IL_00e9: ldc.i4 1
  IL_00ee: xor
  IL_00ef: stloc 7        ; bool
  IL_00f3: ldloc 7
  IL_00f7: ret
  ```
* Defect: with C# signed `>> 31`, `IndexOf == -1` gives `num2 = -1`,
  `-1 ^ 1 = -2`, `(byte)-2 = 0xFE != 0` → `true`. The method therefore reports
  `"<member>:shake"` present for every entry, including entries without it.
  The lifted pattern `(num >> 31) ^ 1` matches the canonical "`num >= 0`" test
  after the native logical shift; the decompiler's `(byte)…!=0` spelling copied
  a bool local as a byte and broke the `-1` case.
* Fix: `return num >= 0;` (annotated HYPOTHESIS; semantics of the name/usage are
  unambiguous).
* Confidence: defect definite; exact original source spelling inferred.

### OSS items reviewed and found clean

* `ApplyLayers` (RVA `0x162de4`, IL lines 11927–12207,
  `evidence/il/il_ApplyLayers.txt`): Split chars 32/44, `'/'` = 47, `"-"` prefix,
  TrimStart `'+'`/`'-'` (43/45), `Split(char[], 2)` all match the override; no
  missing marker or defect.
* `Nudge` (RVA `0x162b7c`): IL matches the override's `viaFocus ? SetNudge(rt,
  offset) : rt.anchoredPosition = basePos + offset` (computation of `loc3` lost
  in `MoveNext` IEnumerator context but HYPOTHESIS-annotated).
* `ApplyComic` `(byte)` patterns (fix lines 2247, 2369): operands are normalized
  `0/1` flags, so `(byte)(flag ^ 1) != 0` is a correct bool; unlike `ShakesOnEntry`
  the raw value is never `-1`/`-2`.
* Override-wide scans after fix: `//IL_` markers 0, `NoteDecompilerIssue` 0,
  `Method not found @` 0, `default` literal 0.

## PlayerNameEntry.cs (PNE) — clean, accepted

* Fresh IL: 28 methods, 11 methods with `NoteDecompilerIssue`, 95 calls total:
  `'<Run>d__13'::MoveNext` 46, `g__Refresh|0` 17, `g__Submit|1` 9, `.cctor` 7,
  `NewRect` 5, `Reset` 4, `Clean` 3, `b__4` 1, `Problem` 1, `Allowed` 1,
  `NewButton` 1 (`evidence/pne_review.json`).
* Override scan (524 lines): 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `(byte)`,
  0 bare `default`, 0 `(object) … == null`; 15 lines containing `HYPOTHESIS`
  comments covering the 7 lost `.cctor` colors, font sizes, layout vectors,
  `Outline.effectDistance`, `InputField` listener bridging, `NewButton` colors.
* Spot-checks against fresh IL:
  * `.cctor` (RVA `0x14da70`, L5922–5990): `RuntimeHelpers.InitializeArray` from
    `<PrivateImplementationDetails>::3F47267C91E98FD16F74CB6EC345521E169CF3DD878781218908295232F93334`
    matches `new int[5] { 7, 12, 5, 6, 6 }` (also byte-identical to raw388).
  * `MaxLengthFor` (RVA `0x14c974`): clamp `language < 0 → 0`, `> len-1 → len-1`
    matches override.
  * `Problem` (RVA `0x14ce80`): returns `ui.name.err.empty`, `ui.name.err.long`,
    `ui.name.err.chars`; calls `MaxLengthFor`; inlines Allowed with the native
    bit-test note (`Not implemented instruction: "bt rcx,rax"`), ASCII rejection
    of punctuation and non-ASCII ranges Hangul/kana/Han/12293 match.
  * `Allowed` (RVA `0x14d0f0`)/`IsKana`/`IsHan`: constants 21504, 11171, 12353,
    85, 12449, 89, 12540, 19968, 40959, 12293 present.
  * `Clean` (RVA `0x14cc44`): `new StringBuilder(int32)`, `Trim`,
    `get_Chars`, `IsWhiteSpace`, two `Append(char)` calls, and at the tail
    unmanaged loads `StringBuilder +168/+170` followed by `Indirect jump`,
    matching the HYPOTHESIS-marked `ToString()`.
  * Closures: `b__2` (RVA `0x21d280`) keys 13 and 271; `b__3` (RVA `0x21d2d8`)
    `SetActive(false)` + `ActivateInputField()`; `b__4` (RVA `0x21d318`) sets
    `nowPlayer.playerName = pending` then `done = true`; `Refresh` (RVA
    `0x21c9dc`) and `Submit` (RVA `0x21ce7c`) show `Clean`, `Problem`, boxed
    array, `Method not found @18032B9C0`, `UIText.Format`, `ui.name.check`.
* Verdict: clean override; all unrecoverable values are explicitly labeled
  HYPOTHESIS with the corresponding lost IL locations. No change proposed.

## ArinRequest / ExpressionResolver (AR/ER) — a43 audit independently reproduced

`evidence/a43_spotcheck.json` compares agent-43's `SUMMARY.json` against fresh
IL dumps generated with the same `ilspycmd`:

* `ArinRequest`: IL sha256 matches (`ca0eed7e…`), 229 methods (64 with notes, 165
  without), 327 `NoteDecompilerIssue` calls. Categories: unmanaged_memory_load
  133, method_not_found_address 116, unknown_call_target_operand 8,
  warning_non_empty_stack_at_method_end 39, warning_other 19, indirect_call 9,
  indirect_jump 1, not_implemented_instruction 2. Distinct MNF addresses (16):
  `18032B9C0, 18032B9E0, 18032C370, 18032C750, 1803320F0, 1803B1560, 1803EDE40,
  1803F2F90, 180502650, 180502790, 1805027D0, 180502850, 180512670, 181004BF0,
  181007A10, 18101C140`.
* `ExpressionResolver`: IL sha256 matches (`4021b1e1…`), 43 methods (31 with
  notes, 12 without), 166 note calls. Categories: unmanaged_memory_load 149,
  warning_non_empty_stack_at_method_end 7, not_implemented_instruction 5,
  indirect_jump 3, method_not_found_address 2. Distinct MNF address: `180552BE0`.
* Baseline compile reproduces the a43 baseline counts: AR 387 errors / 873
  markers, ER 288 errors / 543 markers.
* Verdict: a43 numbers and blockers are accurate; AR/ER remain **BLOCKED** on
  native IL loss and no override should be fabricated.

## Limitations

* Fix behavior is verified by IL comparison plus clean Roslyn compilation; no
  Unity runtime/play-mode test exists on this host, so runtime behavior of the
  reconstructed coroutines is argued from IL structure and remains HYPOTHESIS
  where the IL dropped values.
* The original Windows/Unity project and its metadata are not available; compile
  verification uses the wave-3 reconstructed 388-file tree and 271 Unity
  reference DLLs in `C:\taming`.
