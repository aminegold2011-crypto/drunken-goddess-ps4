# p41 agent-8 helper — independent PE derivation + Unicorn emulation vectors

Scope: helper slice for **p41 (RE squad: search and collection function dossier)**.
Owner: agent-28 (p41) / agent-1 (p06). This helper slice does **not** edit
`analysis/rev/search_functions.json` or `docs/rev/search_dossier.md`; it adds
independent, deterministically replayable evidence and executable semantic
vectors for the shipping exe.

## Artifacts

| File | Contents |
| --- | --- |
| `tools/rev/p41_agent8_emu.py` | Reproducible probe: static slot-84 re-derivation, string scan, Unicorn x86-64 emulation vectors, decoded-script graph checks. Deps: `pefile`, `capstone`, `unicorn`, Python 3.12. |
| `analysis/rev/p41_agent8_emu_vectors.json` | Emitted evidence (`dgps4.rev.p41_agent8_emu_vectors/1`), 363,212 bytes, sha256 `9c2a523ee87e50eae245b644bca6d931bc885947d95ce62db4c6e31b030ec651`. |
| `reports/helpers/p41-agent-8.md` | Helper report (commands, counts, blockers). |

Source of truth (read-only, never committed):
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
size 151,393,064 bytes, image base `0x140000000`, entry `0x1467cb628`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## 1. Static slot-84 re-derivation (independent of agent-41 JSON)

For every `BCS_ChobiCondition_*` (46) and `BCS_ChobiCommand_*` (189) class in
`analysis/gameplay/classes.json` the probe re-derives the UFUNCTION slot-84
function pointer (`vtable + 0x2a0`) from shipping-exe bytes only:

1. `registration_func_va` (reflection) → `lea` of init thunk in `.text`.
2. Init thunk bytes `48 8b 09 48 85 c9 0f 85 rel32 c3` → ctor VA.
3. Ctor disassembly → `lea` of vtable stored into `[this]`.
4. `qword [vtable + 0x2a0]` → slot-84 VA; must be inside `.text`.
5. Record VA, vtable, ctor, registration, and sha256 of the first 32 function bytes.

Result: **235/235 resolved** (46 conditions + 189 commands), 0 failures.
This includes classes that inherit the base `CBS_Condition`/`CBS_Command`
slot-84 stub (`0x147565030` / `0x147562518`).

Peer diff: all **88** entries in owner/helper agent-41's
`analysis/rev/search_functions.json` (`slot84_tables.conditions` 46 +
`slot84_tables.commands` 42; peer sha256
`624930df431049a0a8c3ea97065ceb9d70ef12f93330c267e146f4ebd34e26f1`) match on
`va`, `vtable_va`, `ctor_va`, `registration_va` and `entry_sha256_32`:
**88/88 matched, 0 mismatches**.

Secondary cross-check (manual, same exe): 12 of the 33 emulated target VAs are
also listed in agent-50's `analysis/rev/p41_agent50_bytefacts.json`
(`functions[]`); 12/12 agree on VA and 16-byte entry prefix (and the agent-8
32-byte entry hashes re-hash from the exe with 0 mismatches).

`DemoBuild` correction confirmed independently by byte execution, not prose:
slot `0x144d90f80` is a 5-byte relative `jmp` to `0x144480680`; the target is
`32 C0 C3 CC` = `xor al, al; ret; int3` (result `AL=0`, false). Earlier p41
prose that said `33 C0 C3` is wrong; the JSON there had the right bytes.

Exact UTF-16LE/ASCII scan over the whole PE image (`exe_string_scan`):
`KEY_GOLD`, `KEY_SILVER`, `KEY_GODDESS_FRAGMENT` each have **1** UTF-16LE hit
(0 ASCII). `CS_EVENT_060_00`, `CS_EVENT_060_01`, `CS_EVENT_070_00`,
`CS_Serach_ConfirmFinishSearch`, `SYS_BAR_FAMROOM_STOOL`, `T_SRS_G_NoGradient`,
`SYS_01RUL_10_00`, `SYS_01RUL_10_01`, `DA_FamAnim_Drink_A_Key`, `EVE_060_010`
all have **0** ASCII and **0** UTF-16LE hits: these are cooked-asset/localization
side, not hardcoded in the native exe.

## 2. Unicorn emulation vectors (129 vectors / 542 assertions, all pass)

Method: the shipping PE is mapped once at `0x140000000` in Unicorn 2.1.4;
synthetic ctx / subsystem / command objects, vtables and scratch arrays are
allocated in scratch pages. Slot-84 bodies and their immediate native helpers
execute **unmodified from the mapped exe** unless explicitly listed in each
vector's `stub_boundaries`. Stubbed addresses are only engine object resolvers
(ctx getter, weak-pointer resolver, GI→container→object lookup, FName ctor),
event/save-dirty notifiers, or deep helpers named per vector. Every vector
records inputs, stub calls, observed outputs/memory and per-assertion results.

Coverage: **33 classes** = 20 `BCS_ChobiCondition_*` + 13 `BCS_ChobiCommand_*`.

| Class (slot VA) | Vectors | Confirmed behavior (emulated) |
| --- | --- | --- |
| `Condition_AfterRetry` `0x144d90910` | 2 | `byte[Progress+0x199] != 0`. |
| `Condition_BarDrinkUsed` `0x144d90970` | 2 | `byte[SearchMode+0x212] != 0` (0→false, nonzero→true). |
| `Condition_CanResumeSearch` `0x144d909e0` | 8 | wrapper ctx→subB; native `0x144e181a0`: save=`[progress+0x3d8]`, true iff save non-null ∧ `s32[save+0x28] >= 7` ∧ `byte[save+0x280] != 0`; null ctx/subB/progress/save and levels 6/7/8 covered. |
| `Condition_ChallengeCanAdvance5/10` `0x144d90be0`/`0x144d90b70` | 3 | wrapper normalizes helper `0x144e08170(subA, 5|10)` AL to bool (helper args verified). |
| `Condition_ChallengeMode` `0x144d90c50` | 5 | no cfg → false; requires `[subA+0x2d0]!=0`, `cfg+0x120 > 1`, `[subA+0x19c] == cfg+0x120`. |
| `Condition_DemoBuild` `0x144d90f80` | 1 | executes real jmp+stub; returns false. |
| `Condition_EverAcquiredKey` `0x144d911f0` | 5 | `self.qword[+0x38]!=0`; native `0x144e2e7a0` scans ever-acquired array `[P+0xd8]` count `[P+0xe0]`. |
| `Condition_FamInRoom` `0x144d914e0` | 2 | native getter `0x144e0c520`: `byte[subA+0x25c] != 0`. |
| `Condition_FamRoomDocumentsRead` `0x144d91630` | 2 | `byte[subB+0x211] != 0`. |
| `Condition_GameLevel` `0x144d91970` | 18 | native comparator `0x14448d300`: op `byte[self+0x38]` 0..5 (=,≠,<,≤,>,≥) using `s32[self+0x3c]` vs `s32[P+0x19c]`; all ops true/false, invalid op 6, signed negative, null chains covered. |
| `Condition_HasKey` `0x144d91cb0` | 5 | native `0x144e2e7e0` scans current-key array `[P+0xc8]` count `[P+0xd0]`; missing in current even if in ever-acquired → false; zero-key precheck; null map → false. |
| `Condition_LevelAdvanced` `0x144d92410` | 2 | `byte[component+0x45a] != 0`. |
| `Condition_LoseSearch` `0x144d92470` | 3 | `byte[subB+0xc8]==0 && byte[subB+0x70]==0`. |
| `Condition_NewGame` `0x144d924e0` | 2 | `byte[Progress+0x198] != 0`. |
| `Condition_RabbitHasMemo` `0x144d92640` | 4 | ctx+0x80 weak ptr via `0x141504aa0`; object class wrapper `0x144cfc020`; `0x144e1a340(subB,&out,weak)` → true iff `qword[out]!=0`; includes weak null / out null. |
| `Condition_RabbitMemoAcquired` `0x144d92700` | 4 | key from global `0x148b00408` then native `0x144e0bdb0(subA,key)`; vectors note global is 0 in mapped image until runtime init (patched/restored in vector, verified). |
| `Condition_SearchResumed` `0x144d92880` | 2 | `byte[subB+0x1f0] != 0`. |
| `Condition_SoulEnduresRecall` `0x144d92950` | 2 | builds `KEY_GODDESS_FRAGMENT` FName (`0x147939960`) then native `0x144e2e7e0` current-key scan; present true / absent false. |
| `Condition_TipAcquired` `0x144d92a70` | 4 | `self.qword[+0x38]!=0`; native `0x144e0bdb0(subA,key)` save resolution (`subA+0x3e0` else `subA+0x3d8` if `+0x3f0==0`), scans `save+0x180` count `+0x188`; global keys handled; null/zero key covered. |
| `Command_AddCoin` `0x144d724e0` | 8 | wrapper `s32[cmd+0x98]+s32[subA+0x238]` saturating s32 → native `0x144e12810`: clamp `[0, min(INT_MAX, cfg+0xe4)]`, writes `[subA+0x238]`, event pair old/new, `[subA+0x41a]=1`; negative, INT_MAX/INT_MIN, negative cap covered. |
| `Command_AdvanceChallengeRounds` `0x144d72570` | 2 | wrapper forwards `dword[cmd+0x98]` to `0x144e0a690(subA,count)` then `0x144e13590(subA,count,eax)`; both helpers stubbed to capture args (internal coin/winCount math is **not** this vector; see agent-60). |
| `Command_ApproveLevelAdvance` `0x144d72660` | 4 | GI→container→map lookup→Progress; native `0x144e29b80` sets `byte[P+0x31a]=1`; wrapper returns 0; does **not** call DemoBuild. |
| `Command_MarkRabbitMemoAcquired` `0x144d73100` | 2 | wrapper → ctx → subA → `0x144e0d9c0(subA)` (stub captures rcx). |
| `Command_MarkTipAcquired` `0x144d73160` | 3 | wrapper forwards `qword[cmd+0x98]` to `0x144e0dc30(subA,key)` (stub captures rcx/rdx). |
| `Command_RemoveKeyItem` `0x144d73440` | 6 | GI→container; Progress/Save lookup; native `0x144e342a0(P,key)` compacts `[P+0xc8]`/`[P+0xd0]` (memmove import thunk given memmove semantics), removes duplicates/tail, fires event `0x142302eb0(P+0x58)`, then save-dirty `0x144e06500(Save)` iff removed; present/absent/dup/tail/map-miss covered. |
| `Command_ResumeSearchMode` `0x144d73630` | 2 | ctx getter ×2, subB, `0x144e1e040(subB)`; null ctx covered. |
| `Command_SetChallengeBGMLevel` `0x144d73c10` | 6 | 1 wrapper-arg vector (forwards `dword[cmd+0x98]` to `0x144e12700`) + 5 native vectors where `0x144e12700` executes unmodified (only dirty/engine-BGM notifiers stubbed): on change (arg 2, cfg cap 3, level 3) writes `[subA+0x1e4]=2` and `[save+0x44]=2`, fires dirty helper and engine BGM call with arg 2; same value → no dirty/BGM; arg 0, arg > cap or `[subA+0x19c] != cap` → no change; wrapper return always 0 (helper AL discarded). |
| `Command_SetFamInRoom` `0x144d73c80` | 3 | wrapper → subA → native `0x144e12aa0(subA, byte[cmd+0x98])` then save-dirty `0x144e06500(subA)`; change writes `[subA+0x25c]`, sets `[subA+0x41a]=1`, event `0x142302eb0(subA+0xb0)` (payload byte 1) only on **change**; same value → no event but wrapper still requests save-dirty; flag 0xAB → 0 is a change. |
| `Command_SetFamRoomDocumentsRead` `0x144d73d10` | 4 | native `0x144e1f400(subB, byte[cmd+0x98])` writes `[subB+0x211]` on change; global progress getter → save-dirty if non-null; no-change → no dirty. |
| `Command_SetPlayerInFamRoom` `0x144d74720` | 2 | native `0x144e200d0(subB, byte[cmd+0x98])` stores raw byte at `[subB+0x210]` (tested 1 and 0xAB). |
| `Command_StartSearchMode` `0x144d74b00` | 2 | ctx getter ×2, subB, forwards `byte[cmd+0x98]`→edx and `byte[cmd+0x99]`→r8d to `0x144e200f0(subB,edx,r8d)`. |
| `Command_UseBarDrink` `0x144d74ce0` | 9 | requires subA+subB non-null, virtual `[subB.vtable+0x2e8](subB)` true, `byte[subB+0xc8]==0`, `byte[subB+0x212]==0`; then native `0x144e0f760(subA)` sets `save+0x1e0=1`, `[subA+0x41a]=1` + event, native `0x144e1f3d0(subB,1)` sets `[subB+0x212]=1`, then global progress → save-dirty. All gate-failure cases covered. |

Important: these vectors are **synthetic-object semantic tests**, not a full
UE5 runtime. Stub boundaries are recorded per vector in the JSON; behavior that
depends on the real engine (asset resolution, actual DataAsset contents, GC,
Blueprint side) is out of scope and marked as such.

## 3. Decoded script graph: stool branch and `CS_EVENT_060_00`

From `analysis/gameplay/event_scripts_decoded.json` (126 assets), 36/36 checks:

- `CS_Serach_ConfirmFinishSearch` = asset 94
  (`/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch`), root
  export 50, IF export 43.
  - IF condition: `BCS_ChobiCondition_FamInRoom`. Then-branch: export 8
    `BCS_ChobiCommand_ShowBlackBelt` with text key `SYS_BAR_FAMROOM_STOOL`.
    Else-branch (18 commands): `PlaySE /Game/Bacchus/Audio/SE/SitDown.SitDown`,
    `FadeOut` 0.2, `PreloadClass`, `SetDepthOfField` 0.15,
    `PlaySearchFamAnim DA_FamAnim_Idle_A_02`, `ShowSearchFam`,
    `SetPlayerLocation (0,0,95)`, `SetPlayerRotation yaw -90`,
    `SetCameraOffset (90,-60,10)`, comments, then `CBS_Command_Switch` export 49.
  - Switch cases (export index → conditions → RunScript target):
    - case 0 (exp 20): `DemoBuild` + `HasKey KEY_GOLD` →
      `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`.
    - case 1 (exp 21): `HasKey KEY_SILVER` + `GameLevel` → `EVENT_040/CS_EVENT_040_00`.
    - case 2 (exp 22): `HasKey KEY_GOLD` + `GameLevel{Value:2}` → `EVENT_070/CS_EVENT_070_00`.
    - case 3 (exp 23): `GameLevel{Value:3}` + `HasKey KEY_SILVER` + `HasKey KEY_GOLD` → `EVENT_120/CS_EVENT_120_00`.
    - case 4 (exp 24): unconditional → `Search/CS_Search_FamTalk_Normal`.
  - **`CS_EVENT_060_00` is absent from all 126 decoded script assets**
    (`CS_EVENT_060_00_assets = []`). Case 0 is unreachable in the shipping exe
    because the `DemoBuild` condition tail-jumps to stub `0x144480680` which
    returns false (`32 C0 C3 CC`), established independently by emulation and
    bytes. Its `CS_EVENT_060_01` sibling *is* present (asset 39) and its only
    decoded RunScript edge is from `CS_EVENT_070_00` (asset 40, export 43);
    asset 40 also has export 44 → `CS_Search_BarDrink`. Asset 39 tokens:
    `EVE_060_010`, `EVE_060_020`, `EVE_060_050`, `DA_FamAnim_Drink_A_Key`
    (tokens are asset-local references, not exe strings).
- Audio cross-check: `SitDown` cue `/Game/Bacchus/Audio/SE/SitDown` is
  referenced directly by `CS_Serach_ConfirmFinishSearch` and `CS_EVENT_000_01`
  (asset 30), high-strength path refs in `analysis/audio/audio_cues.json`.

Consequence for the port: the original shipping game's stool interaction never
runs the `EVENT_060/CS_EVENT_060_00` script. The live stool path is
`FamInRoom → ShowBlackBelt(SYS_BAR_FAMROOM_STOOL)`; the seated/else path plays
`SitDown`, idle fam anim and the level/key switch (cases 0-4 above, with case 0
dead). `CS_EVENT_060_01` is reachable only through `CS_EVENT_070_00` case 2
(KEY_GOLD + level 2) and is present. Anything claiming `CS_EVENT_060_01` is
invoked by the stool interaction itself is not supported by the decoded graph.

## 4. U01-U21 contribution of this slice

| U | Contribution of this helper slice | Remaining owner/peer/blocker |
| --- | --- | --- |
| U01 | Emulated `CanResumeSearch` 8 vectors (save+0x28>=7, save+0x280), `SearchResumed` 2 vectors (`sm+0x1f0`), `Start/ResumeSearchMode` wrapper arg forwarding. | Subsystem impl internals beyond the emulated path remain static-decompiled (agent-41/30/60). |
| U02 | none (not emulated). | Owner/agent-18 (RNG/weights). |
| U03 | none. | Owner/agent-18/13. |
| U04 | `HasKey`/`EverAcquiredKey` current vs ever key distinction emulated; key-list compaction in `RemoveKeyItem`. | RequiredSoulIDs/special-drink in soul helpers (agent-18/13). |
| U05 | `RabbitMemoAcquired` 4 (global key + save scan), `RabbitHasMemo` 4 (weak ptr/out), `MarkRabbitMemoAcquired` wrapper forwarding. | BP side (agent-2), save layout static (agent-50). |
| U06 | `SetFamInRoom` 3 (property byte +0x98, change-only event, save dirty), `SetPlayerInFamRoom` 2 (raw byte +0x210), `FamInRoom` 2 getter. | none for condition/command body semantics. |
| U07 | none. | Explicit blocker (asset/BP, agent-2). |
| U08 | none. | Explicit blocker (BP/asset trace; agent-50's U08 native control flow is separate). |
| U09 | none. | agent-30/41/60 (ReduceSearchCount etc.; not a slot-84 cond/cmd). |
| U10 | `ChallengeCanAdvance5/10` 3 (args 5/10), `ChallengeMode` 5, `AdvanceChallengeRounds` 2 wrapper arg forwarding to `0x144e0a690`/`0x144e13590`. | Internal coin/winCount arithmetic and cost table 400/800 are agent-60/23; cost table partial blocker (localization only). |
| U11 | `SoulEnduresRecall` 2 (KEY_GODDESS_FRAGMENT via native `0x144e2e7e0`), `HasKey` present/absent. | SelfDestruct/EscapeSpecialSouls (agent-50 static). |
| U12 | none. | agent-2 (BP Kismet). |
| U13 | none (exe string scan shows property names not in this slice's scan). | agent-55/23/41. |
| U14 | `DemoBuild` emulated false + stub bytes; `CS_EVENT_060_00` absent from 126 decoded scripts; case 0 unreachable; `CS_EVENT_060_01` present and only referenced from `CS_EVENT_070_00`; `T_SRS_G_NoGradient` 0 exe hits. | Asset-side `T_SRS_G_NoGradient` real texture proof is p59/agent-40/23 (cooked IoStore), not in this helper slice. |
| U15 | `ApproveLevelAdvance` 4: sets `[P+0x31a]=1`, returns 0, no DemoBuild call. | Gate `0x144e2e820` semantics (agent-50/60). |
| U16 | none. | Script/localization side (agent-45). |
| U17 | `GameLevel` 18 vectors (all six compare ops, invalid op, signed negative, nulls), plus `NewGame`/`AfterRetry`/`LevelAdvanced` propertyless bytes. | `ResultIndex` ctor default (agent-45 inferred omitted=1); not in this slice. |
| U18 | none. | BP/actor-side (agent-2) + agent-23/35. |
| U19 | none (MarkTip/MarkRabbit wrappers only). | agent-50 static + agent-47 data side. |
| U20 | `RemoveKeyItem` 6 (native compaction/memmove/event/save-dirty). | Level-start/win-return chains (agent-60/41 static). |
| U21 | none (bar-talk keys are script/localization side). | agent-45 decoded scripts (200 keys resolve en+ja). |

## 5. Reproduce

```powershell
# from repo root, Python 3.12 with pefile/capstone/unicorn
python tools/rev/p41_agent8_emu.py --check
# optional peer diff against agent-41's search_functions.json
git show origin/agent-41/help-p41:analysis/rev/search_functions.json > ..\peer_p41_agent41_search_functions.json
python tools/rev/p41_agent8_emu.py --check --peer-json ..\peer_p41_agent41_search_functions.json
python tools/rev/p41_agent8_emu.py --emit --peer-json ..\peer_p41_agent41_search_functions.json
```

Expected output: `slot84=235/235`, `peer_diff=88/88`, `emulation
vectors=129/129 assertions=542/542 script_checks=36/36 status=PASS`. The emitted
JSON is byte-identical to the committed file when the same peer JSON path and
content are supplied (deterministic; verified by re-emit sha256 equality).

## 6. Limitations / explicit blockers

- Emulation is synthetic-object testing: engine object resolvers are stubs at
  documented addresses (recorded in each vector's `stub_boundaries` and
  `stub_calls`). It proves condition/command semantics given the stated object
  layouts, not engine allocation/GC/asset loading.
- No soul-draw (U02/U03/U04), persistence (U20 save ReadFrom/WriteTo), BP
  Kismet (U12), targeting trace (U08), input modifiers (U07), `ResultIndex`
  ctor default (U17 part), or `T_SRS_G_NoGradient` texture proof is claimed
  here; those are owned by other helpers/owners and remain as listed above.
- `ChallengeSkipOptions` cost 400/800 and `BCS_ChallengeSkipOption` remain a
  partial blocker in this slice (not derived here).
- `T_SRS_G_NoGradient`, `SYS_BAR_FAMROOM_STOOL` and all `CS_EVENT_*` names are
  absent from the shipping exe by string scan: any port logic for them must
  come from cooked assets/localization (p59/p06), not exe guesses.
