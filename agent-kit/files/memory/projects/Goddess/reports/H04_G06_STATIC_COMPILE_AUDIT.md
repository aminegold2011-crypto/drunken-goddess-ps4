# H04 — G06 static compile-hardening + save round-trip audit + debug-screen readiness

**Status: static audit + read-only evidence complete on the Windows RDP workspace; ZERO source edits were required (no definite compile/type error found in the 11 editable G06 files). `xcrun swiftc -parse`, `sh build.sh simulator`, simulator screenshots and device runs are PENDING MAC.**

| Item | Value |
|---|---|
| Task | Unit H04 — follow-up to G06 (NOT a G package; **does not count in task4 X/20**) |
| Host | Windows RDP `C:\agent-kit`; no Swift toolchain, no Xcode, no simulator |
| Canonical source base | `ccb606a` (G06 files already merged; line refs below are against this workspace) |
| Editable scope (11) | `ChoiceUI.swift`, `DialogueUI.swift`, `HelpUI.swift`, `ItemRewardUI.swift`, `RewardAcceptUI.swift`, `SearchHudUI.swift`, `SoulResultUI.swift`, `TipsUI.swift`, `ToastUI.swift`, `TrickListUI.swift`, `SaveSystem.swift` |
| Read-only references | `WBView.swift`, `WB.swift`, `Core.swift`, `Rules.swift`, `MatchUI.swift`, `Flow.swift`, `FrontEnd.swift`, `Progression.swift`, `PlatformLifecycle.swift` |
| Source changes made by H04 | **None** (all 11 editable files audited clean; read-only findings for H08 / Flow owner below) |
| Task-progress files | Not touched (`set-progress.sh` not called; H04 is not tracked by this agent) |

---

## 1. Static verification executed on Windows

| Check | Command | Result |
|---|---|---|
| Swift parse (tree-sitter) all Sources | `python _g06_swiftparse.py` | `files with parse errors: 0/49` |
| Combined static audit (parse, delimiters, WB member usage) | `python _h04_static_audit.py` | parse `0/49`; see below |
| Identifier scan (G06 files) | `python _h04_ident_scan.py` | all 11 files `OK` (no unknown top-level identifier) |
| WB node names | `python _g06_nodes_check.py` | `total node names 655`; only two pre-existing non-G06 `MatchUI.swift` findings (`657 find "RoundUp"`, `2827 find "In"`); **no G06 finding** |
| Swift compiler / simulator | `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator` | **PENDING MAC** (tools absent on Windows; `Get-Command swiftc` fails) |

Delimiter balance (outside strings/comments) from `_h04_static_audit.py` — all 11 files balanced:

| File | `()` | `{}` | `[]` | ok |
|---|---|---|---|---|
| ChoiceUI.swift | 44/44 | 24/24 | 26/26 | yes |
| DialogueUI.swift | 88/88 | 49/49 | 7/7 | yes |
| HelpUI.swift | 82/82 | 34/34 | 22/22 | yes |
| ItemRewardUI.swift | 65/65 | 32/32 | 19/19 | yes |
| RewardAcceptUI.swift | 21/21 | 14/14 | 2/2 | yes |
| SearchHudUI.swift | 148/148 | 90/90 | 22/22 | yes |
| SoulResultUI.swift | 121/121 | 57/57 | 43/43 | yes |
| TipsUI.swift | 152/152 | 67/67 | 26/26 | yes |
| ToastUI.swift | 27/27 | 18/18 | 3/3 | yes |
| TrickListUI.swift | 148/148 | 59/59 | 51/51 | yes |
| SaveSystem.swift | 44/44 | 29/29 | 3/3 | yes |

The duplicate top-level declaration scan found only pre-existing pairs outside G06 (`FrameU`/`LightU`/`ObjectU`/`PostU`/`VIn` in `BarShaders.swift` + `SearchShaders.swift` — different generic/type context, compiled by the existing baseline); **no duplicate declaration involving any G06 file**.

`_h04_static_audit.py` §4/§5 raw output contains only regex false positives, each resolved by reading the declaration:
- `nodeview.dropFirst`, `nodeview.uppercased` — `Array.dropFirst` / `String.uppercased` (`SoulResultUI.swift`), not `WBNodeView` members.
- `nodeview.hd`, `nodeview.name`, `nodeview.props` — the script's variable-name whitelist matched identifiers named `node`/`body` that are `WBNode` values or locals: `WBNode.name` (`WB.swift:4`), `WBNode.props` (`WB.swift:6`) via `WBNodeView.node` (`WBView.swift:10`) (`TipsUI:168`, `HelpUI:105`, `TrickListUI:48,65,172,175`, `SoulResultUI:150,206,210`, `SearchHudUI:293,304,305`); `hd` is the tuple element of `soul_bonus()` (`Rules.swift:706`).
- §5 `ChoiceUI.swift -> escaping, private`, `HelpUI -> where`, `SearchHudUI -> cb` — Swift declaration keywords / a closure parameter, not function calls.

> Note: tree-sitter is a parser, not a Swift typechecker. "0 parse errors" + the manual typecheck review below is the strongest evidence obtainable on Windows; the compiler remains the authority (PENDING MAC checklist §6).

---

## 2. Per-file compile-hardening review (11 editable files)

**Outcome: 0 definite compile/type errors found; 0 edits applied (behavior-identical trivially, because nothing changed).** Every stale-risk pattern called out in the H04 brief was checked against the real declaration; results below with `file:line`.

| File (lines) | Risk points checked (`file:line`) | Finding | Change |
|---|---|---|---|
| `ChoiceUI.swift` (129) | Nested `JObj` literals `52`, `66-67`; `tree.button` `69`, `81`; `tree.focus` `94`; `tree.find` `39` | Heterogeneous literals contextualize to `JObj = [String: Any]` (`Core.swift:6`); all `tree.*` members exist (see §3). | none |
| `DialogueUI.swift` (206) | `animDef` `63`, `73`; `play` `63`, `74`; trailing-closure calls `181`, `186`; write-only stored `guide` `151` | Trailing closures bind to `done:` / `onClose:` defaulted params; `animDef`/`play` signatures verified; a never-read private stored `var` emits no Swift warning and no error. | none |
| `HelpUI.swift` (161) | Nested `JObj` literals `100`, `102`; `min(1.25, …)` `96`, `116`; `tree.setProp` `97`; `tree.button` `82` | `min` result is contextualized to `CGFloat` by the `setOpacity(…)` parameter; `setProp` takes `Any`. | none |
| `ItemRewardUI.swift` (149) | Nested `JObj` literal `66-75`; `tree.setImage` `34`; `tree.onClick` `40` | `setImage(_ name: String, _ image: String)` — resolved against `Core.swift`/`WBView.swift`; literal is `JObj`. | none |
| `RewardAcceptUI.swift` (68) | Failable `init?` with `guard … else { return nil }` before stored props `27-32`; `tree.show` `35/40/45`; `onBackSwipe` `49` | Modern Swift permits early `return nil` in a class failable init before initializing stored properties (same pattern as baseline `SettingsUI.swift:51-52`). `show(_:_:_ onVis:)` default arg verified. | none |
| `SearchHudUI.swift` (368) | Nested `JObj` literals `291-305`; trailing closure `100`; static path calling private `softHide` `317-320`, `325`; `play` `92`, `100` | Same-file `private` members are visible across the containing type's static helpers; trailing closure binds to `play(_:_:done:)`. | none |
| `SoulResultUI.swift` (236) | `Res.shared.dataJSON(rel) as? JObj` `45`; `dataJSON("data/Seq.json") as? JObj` + `as? [Any]` `60-63`; `image(asset:)` optional `63`; `tree.age` `198` + `Int(age * 10)` `202`; optional-chaining assignment `155` | `dataJSON(_:) -> Any?` (`Core.swift:154`) is correctly bridged with `as?`; `image(asset:) -> UIImage?` (`Core.swift:109`) is `if let`-bound; `WBTreeView.age: CFTimeInterval` (`WBView.swift:1084`) supports `* 10` and `Int(...)`; `btn?.onPress = {}` is valid optional-chaining assignment. | none |
| `TipsUI.swift` (277) | `dataJSON("…DA_Tips.json") as? JObj` `13`; `tree.age >= 0.2` `78`; `CGFloat(tree.age)` `84`; nested `JObj` `197`; optional-chained stored prop write `168` | `CFTimeInterval` → `CGFloat` explicit conversion; `grid?.node.props["_cols"] = 3` mutates through optional chaining (valid); `_cols` stays `Any?` inside `JObj`. | none |
| `ToastUI.swift` (93) | Identity compare `cur.host === host` `26`; `tree.setVis(tree.rootView, 4)` `56` | `host` is `UIView` class instance, `===` valid; 2-argument `setVis(_ v: WBNodeView?, _ vis: Int)` overload at `WBView.swift:1615` (no name arg). | none |
| `TrickListUI.swift` (246) | Multiline ternary `54-55`; `for (i, g0) in grow where …` `105`; optional-chained struct array writes `97-99`; `CGFloat(tree.age)` `104`; `dataJSON(String(format:…)) as? JObj` `134`; `image(asset:)` `169`; nested `JObj` `49`, `140` | Tuple destructuring with `where` clause valid; `grow[i-1]?.from = …` is valid optional-chaining write to a mutable array element; ternary wrapped in parens parses per tree-sitter; `String(format:)` is Foundation (`import UIKit`/Foundation transitively). | none |
| `SaveSystem.swift` (96) | Top-level helpers `9-35`; globals `41-44`; `TextDB.shared.text(table:key:)` `9`; `PlatformLifecycle.shared.register*Hook(id:_:)` `73`, `79`; `sync_progress()`/`progress_save()` calls `75-76` | `TextDB.shared.text(table:key:) -> String` (`Localization.swift:71`) non-optional; hook signature `(id: String, _ fn: @escaping () -> Void)` (`PlatformLifecycle.swift:65-66`) matches trailing closure; `g06SaveSystemInstalled` is file-private state accessed only in this file. | none |

**Cleared-but-nuanced items** (kept as notes for the Mac compile run, no edit needed):

- `DGProgressData` (`Rules.swift:486-530`, read-only/H08): declares stored properties + custom `init(from:)` using `CodingKeys`, and no explicit `CodingKeys`/`encode(to:)`. Swift synthesizes `CodingKeys` and `encode(to:)` because the type conforms to `Codable`, declares no `CodingKeys`, and all 17 stored properties are `Codable`; the custom `init(from:)` only suppresses synthesis of `init(from:)`. **Confirm with `swiftc` on Mac**; if a compiler version objects, the one-line hardening is an explicit `private enum CodingKeys: String, CodingKey { … }` — see §4.4 (H08 patch, not applied).
- `HelpUI.swift` line 96/116 `min(1.25, …)`: relies on contextual `CGFloat` inference for the literal; standard Swift.
- `DialogueUI.swift:151` `private var guide: WBNodeView?` is assigned but never read (dead state, harmless; left untouched to obey minimal edits).

---

## 3. API evidence citations used for the typecheck review

All declarations read directly from the canonical `ccb606a` workspace:

| Symbol | Declaration evidence | Used by G06 at |
|---|---|---|
| `JObj` / `asDict` / `num` / `intv` / `boolv` / `strv` | `Core.swift:6`, `8`, `18`, `26`, `27`, `35` | literal/parse helpers across all UI files |
| `Res.shared.image(asset:) -> UIImage?` / `dataJSON(_:) -> Any?` | `Core.swift:109`, `Core.swift:154` | `SoulResultUI:63`, `TrickListUI:134,169`, `TipsUI:13`, `SoulResultUI:45,60` |
| `TextDB.shared.text(table:key:) -> String`, `format(_:_:)` | `Localization.swift:71`, `102` | `SaveSystem.swift:9`, `matchFormat` callers |
| `WBTreeView.age: CFTimeInterval` | `WBView.swift:1084` | `TipsUI:78,84`, `TrickListUI:104`, `SoulResultUI:198` |
| `WBTreeView.rootView: WBNodeView!` | `WBView.swift:1077` | `TipsUI:84,88`, `TrickListUI:104` |
| `WBTreeView.screenName` | `WBView.swift:1076` | `TrickListUI:87` |
| `WBTreeView.onFocusChange: ((WBNodeView?) -> Void)?` | `WBView.swift:1083` | focus spring handlers |
| `WBTreeView.tickHandlers: [(CGFloat) -> Void]`, `onBackSwipe: (() -> Void)?`, `tickPaused` | `WBView.swift:1097`, `1098`, `1100` | controllers' tick/back registration |
| `WBTreeView.init(screen:)` | `WBView.swift:1121` | controller inits |
| `WBNodeView.onPress`, `soundClick`, `soundFocus`, `dynamicText`, `animOpacity`, `rt`, `visibility`, `addDynamicChild`, `removeDynamicFromTree`, `applyVisual` | `WBView.swift:23`, `25`, `26`, `29`, `18`, `19`, `92`, `107`, `130`, `145` | button/pulse/text overrides |
| `WBTreeView.find(_:)`, `findAll`, `button(named:)`, `findDesc`, `onClick`, `setText(_:_:)`, `setImage(_:_:)`, `show(_:_:_ onVis=3)`, `setProp`, `setOpacity`, `setEnabled`, `focus`, `removeScope`, `find(_:_:)`, `button(in:named:)`, `setText(_:_:_:)`, `setImage(_:_:_:)`, `setVis(_:_:_:)`, `setVis(_:_:)`, `setTransform`, `applyTransform`, `setProp(scope…)`, `setOpacity(v,o)`, `animDef`, `play`, `stop`, `pose` | `WBView.swift:1243`, `1252`, `1259`, `1272`, `1277`, `1281`, `1290`, `1298`, `1310`, `1327`, `1339/1344`, `1354`, `1560`, `1583`, `1588`, `1593`, `1602`, `1610`, `1615`, `1634`, `1644`, `1651`, `1659`, `1671`, `1677`, `1685`, `1688` | all 10 UI files; `_h04_static_audit.py` §4 found no genuinely unresolved member (only regex false positives resolved in §1) |
| `WBNode(name:cls:props:slot:)`, `WBStore.shared.screen(_:)`, `component(_:overrides:)` | `WB.swift:14`, `162`, `1556` (`WBView`) | `RewardAcceptUI:28`, `Flow.swift:264` etc. |
| `GameData.shared.cardIcon(type:rank:faceDown:) -> String` | `GameData.swift:384` | card images |
| `matchFormat(_:_:)` | `MatchUI.swift:31` | round/level labels |
| `uiT(_:)` | `Flow.swift:6` | `Flow.swift:295,303` |
| `card_need(_:_:)`, `start_hand()`, `hand_limit_calc()`, `soul_bonus()`, `level_max_alc()`, `SoulT.rmask`, `G.rule`, `G.nr_max`, `G.round_max` | `Rules.swift:369`, `717`, `718`, `706`, `707`, `1182`, `121`, `141`, `171` | TrickList / Help / SoulResult |
| `K_SILVER=1`, `K_GOLD=2`, `K_FRAGMENT=4`, `D.ASTAQUILA=11` | `Rules.swift:26`, `11` | `Flow.swift:278,280` |
| `PlatformLifecycle.registerSuspendHook/ResumeHook(id:_:)` | `PlatformLifecycle.swift:65-66` | `SaveSystem.swift:73,79` |
| `presentConfirm(message:onYes:onNo:) -> WBTreeView?` (`@discardableResult`) | `FrontEnd.swift:506-507` | `Flow.swift:295` (unused result allowed) |
| Controller definitions invoked by debug flow | `G06TrickListController(screenName:)` `TrickListUI.swift:10`; `G06SoulResultController(host:)` `SoulResultUI.swift:103`; `G06SoulTrickHelpController(host:cards:)` `HelpUI.swift:46`; `G06TipsController(host:)` `TipsUI.swift:128`; `g06ShowTutorial(host:table:titleKey:bodyKey:…)` `TipsUI.swift:122` (the `host:title:body:onDone:` overload at `116` is used by in-game callers); `G06ItemGetController(host:title:text:imageAsset:)` `ItemRewardUI.swift:14`; `g06ShowKeyItemInfo(host:bit:)` `ItemRewardUI.swift:147`; `G06ChoiceSimpleController(host:options:onPick:)` `ChoiceUI.swift:13`; `G06SearchHudController(host:)` `SearchHudUI.swift:16`; `G06SearchBannerController.show(host:level:round:)` `SearchHudUI.swift:176`; `G06BlackBeltController.showBlackBelt/showDeathCall(host:text:)` `SearchHudUI.swift:237`; `G06AutoSaveToastController.show(host:notSaved:)` `ToastUI.swift:12`; `G06RewardAcceptController(host:heading:mainText:subText:onClose:)` `RewardAcceptUI.swift:27`; `titleChallengePressed()` `FrontEnd.swift:866`; `progressionChallengeContinueLabel/NewGameLabel` `Progression.swift:90,97` | `Flow.swift:263-303` — all signatures match the call sites |

Additional API signatures verified for non-debug callers: `AudioEngine.playSE(_ rawName: String, volume: Float = 1, loop: Bool = false, fadeIn: Float = 0, named: String? = nil, ui: Bool = false)` (`AudioEngine.swift:490`); `dgLog(_ s: String)` (`BarRenderer.swift:8`).

---

## 4. Save / continue round-trip audit

### 4.1 Storage envelope

| Item | Evidence | Status |
|---|---|---|
| Progress key (must stay `dg.progress.v12`) | `Rules.swift:532` `let dgProgressKey = "dg.progress.v12"` | unchanged; settings keys `dg.settings.v` / `dg.settings.lang` untouched |
| Persist format | `JSONEncoder().encode(dgProgress)` → `UserDefaults.standard.set(_:forKey:)` (`Rules.swift:546`); load `JSONDecoder().decode(DGProgressData.self, from:)` (`Rules.swift:541`) | symmetric JSON |
| Run snapshot (`run` / `runChallenge`) | `snap_states()` = `JSONEncoder().encode(G)` (`Rules.swift:557`), stored as `Data?` in the progress JSON; `load_run(_:)` decodes `GameState` (`Rules.swift:613-621`) | symmetric |
| `DG_RESET_PROGRESS` | `Rules.swift:535-539` resets `dgProgress`, removes key, clears `EndingGalleryStore` | ok |
| `DG_NOPERSIST` | `Rules.swift:545` suppresses writes | ok |
| `progress_clear` | `Rules.swift:549-553` resets model + removes key + clears ending gallery | ok |
| Startup order | `Flow.swift:192` `progress_load()` → `Flow.swift:193` `g06SaveSystemInstall()` → `PlatformLifecycle.shared.noteProgressLoaded()` (`Flow.swift:194`) | hooks installed after load, before any save |
| Suspend/resume hook | `SaveSystem.swift:70-84`, id `"g06.save"`, once-only guard `private var g06SaveSystemInstalled` (`44`, `71-72`). Suspend: `guard g06RunInProgress`, `sync_progress()`, `progress_save()`, log; **does not write `run`/`runChallenge`** (original has no app-level suspend save; last `SaveRun` snapshot must stay intact). Resume: log only. | matches disclosure & C++ model (§4.3) |

### 4.2 `DGProgressData` 17 stored fields — decode / encode table (`Rules.swift:486-530`)

Every stored property is `Codable`; `init(from:)` decodes **all 17** with `decodeIfPresent(...) ?? default` (`509-529`); `encode(to:)` is compiler-synthesized from the same 17 stored properties (custom `init(from:)` does not suppress `encode(to:)`/`CodingKeys` synthesis). Therefore round-trip `decode → encode → decode` is identity for every field present, and a save missing any field falls back to the default instead of failing the whole profile decode.

| # | Field (`Rules.swift`) | Type | Default in Swift (`init()`) | Decoded at | C++ `UDGProgress` (`DGUI.h:42-60`) | Written (Swift) | Read (Swift) | Round-trip |
|---|---|---|---|---|---|---|---|---|
| 1 | `bStarted` | Bool | `false` | `512` | `bStarted = false` | `save_run()` `604`; cleared reset | `progress_has_save()` `555`; `g06ClassifyResumePoint` `SaveSystem.swift:61`; `Title Continue` gate | symmetric |
| 2 | `difficulty` | Int | `0` | `513` | `Difficulty = 0` | `sync_progress()` `584` | `FrontEnd.swift:391,1143,1170`; `g06SaveSummaryLine` | symmetric |
| 3 | `level` | Int | `1` | `514` | `Level = 1` | `sync_progress()` `579` (`G.p_level`) | `g06SaveSummaryLine` only (actual level recomputed from XP via `level_at`, matching C++ `NewGame`) | persisted, informational |
| 4 | `totalXP` | Int | `0` | `515` | `TotalXP = 0` | `sync_progress()` `580` | `FrontEnd.swift:391,395,407`; `native_new_game/challenge` `634,654` | symmetric |
| 5 | `coins` | Int | **`100`** | `516` | `Coins = 0` | `sync_progress()` `581` | `g06SaveSummaryLine`; `native_new_game` `635` | **fidelity disclosure §4.4** |
| 6 | `gameLevel` | Int | `1` | `517` | `GameLevel = 1` | `sync_progress()` `582` | `g06SaveSummaryLine` | symmetric |
| 7 | `round` | Int | `1` | `518` | `Round = 1` | `sync_progress()` `583` | `g06SaveSummaryLine` | symmetric |
| 8 | `challengeUnlocked` | Bool | `false` | `519` | `bChallengeUnlocked = false` | `Progression.swift:126`, `EventScene.swift:767` | `FrontEnd.swift:796-800,867`; `Progression.swift:68,79` | symmetric |
| 9 | `challengeSeen` | Bool | `false` | `520` | `bChallengeSeen = false` | `FrontEnd.swift:869`, `Rules.swift:661`, `Progression.swift:74` (each followed by `progress_save`) | `FrontEnd.swift:797,868`; `Progression.swift:70,79` | symmetric |
| 10 | `seenRanks` | `[Int: Int]` | `[:]` | `521` | `TMap<int32,int32> SeenRanks` | `TrickListUI.swift:41,153,154` (each followed by `progress_save()` `42,155`) | `SaveSystem.swift:25,32`; `Rules.swift:672,674`; `TrickListUI.swift:87` | symmetric (JSON object keys are stringified ints; Foundation round-trips `[Int:Int]` via `JSONEncoder`/`JSONDecoder`; Mac to confirm non-empty dict) |
| 11 | `firstHelp` | Bool | `false` | `522` | `bFirstHelp = false` | `MatchUI.swift:1082` + immediate `progress_save()` `1083` | `MatchUI.swift:1079` | symmetric |
| 12 | `tips` | `[String]` | `[]` | `523` | `TArray<FString> Tips` | `sync_progress()` `595-598` appends `SYS_MEMO_%03d` | `TipsUI.swift:34,37`; `ScriptRuntime.swift:492` | symmetric |
| 13 | `readTips` | `[String]` | `[]` | `524` | `TArray<FString> ReadTips` | `TipsUI.swift:221` + immediate `progress_save()` `224` | `TipsUI.swift:205` | symmetric |
| 14 | `souls` | `[String]` | `[]` | `525` | `TArray<FString> Souls` | `sync_progress()` `586-589` | only `g06SaveSummaryLine` count | round-trips; port-only consumer is the summary log (C++ `Sync` fills it, C++ gameplay reads `G.soul_n`, same as Swift) |
| 15 | `endings` | `[Int]` | `[]` | `526` | `TArray<int32> Endings` | `sync_progress()` `591-593`; `progressionAchieveEnding` (`Progression.swift:120`) | `Rules.swift:617,646,660`; `FrontEnd.swift:2216`; Ending gallery | symmetric |
| 16 | `run` | `Data?` | `nil` | `527` (`decodeIfPresent`, no `??` needed) | `TArray<uint8> Run` | `save_run()` `606` when `!G.challenge` | `load_run(false)` `614`; `FrontEnd.swift:1141`; `native_new_game` `631` | symmetric (`Data?` JSON base64) |
| 17 | `runChallenge` | `Data?` | `nil` | `528` | `TArray<uint8> RunChallenge` | `save_run()` `606` when `G.challenge`; cleared `FrontEnd.swift:938`, `Progression.swift:104` | `load_run(true)` `614`; `FrontEnd.swift:874,1120`; `Progression.swift:83`; `g06SaveSummaryLine` | symmetric |

**Old/partial profile tolerance:** a JSON object missing any subset of the 17 keys decodes (missing Bool/Int/String-array/Data fall to defaults; `run`/`runChallenge` to `nil`); unknown extra keys are ignored by `JSONDecoder`. A type-mismatched value (e.g. string where Int expected) still throws and `try?` in `progress_load()` (`541`) keeps the current in-memory default — same as before G06, acceptable.

### 4.3 `GameState` run snapshot (`Rules.swift:101-175`)

- **105 stored properties**, all `Int`, `Bool`, `UInt32` (`tip_bits` `170`), `[Int]`, `[GlassT]` (`114`), `[HCardT]` (`115`); `GlassT` (`85-92`) and `HCardT` (`94-99`) are `Codable` with 6 and 4 `Int`/`Bool` fields. No custom `CodingKeys`/`init(from:)` on `GameState`, so both `encode(to:)` and `init(from:)` are synthesized and fully symmetric. `where_` (`167`) safely encodes under key `"where_"`.
- **`restore_state(_:)` (`560-574`)** mirrors C++ `UDGDirector::Restore` (`DGMatch.cpp:538-541`): `xp = max`, `p_level = max`, `endings |=`, `endings_run |=`, `memos |=`, `tip_lust ||`, `tips |=`, `seen_opening ||`, `run_xp = 0`, `hand_limit = hand_limit_calc()`. It is currently **not called from any source file** (grep: only its definition). That matches the current Flow: Continue loads the snapshot directly and does not expose the mid-match `Result` restore menus yet; keep as callable API, no compile impact.
- **`load_run(_:)` (`613-621`)** vs C++ `LoadRun` (`DGMatch.cpp:562`): C++ requires `R.Num() >= 64` and applies a pre-0.2.5 `fam_won` compatibility rule; Swift uses `JSONDecoder` so any valid JSON snapshot decodes and corrupt data returns `false` (caller falls back to `native_new_game` / `native_new_challenge`). Swift clamps `doping_rank` to `>= -1` (`618`); C++ initialises `G.doping_rank = -1` before memcpy. Byte encoding differs (C++ raw `game_t` struct vs Swift JSON) — inherent, not cross-compatible; same-version round-trip is symmetric. Additional Swift fields stored in the snapshot are the full `GameState`.
- **`save_run()` (`602-610`)** = `sync_progress()` + `bStarted = true` + `snap_states()` into `run`/`runChallenge` + `progress_save()` + `g06NotifySaveRun()`. Matches C++ `SaveRun` (`DGMatch.cpp:553`) including the Match/Search-only toast: Swift toasts only when `g06RunInProgress` is true, set in `MatchUI.beginMatch()` (`MatchUI.swift:513-518` together with `g06ActiveSaveToast`) and cleared in `MatchUI` teardown (`MatchUI.swift:256-261`, also resetting `g06RunInProgress = false` and dismissing any live toast).
- **Autosave call sites in the live match path** (all inside `MatchUI`, while `beginMatch()` has set `g06RunInProgress = true`): `setupRound` `493`; game-over/growth `2201`, `2217`; search setup after win `2298`; after loss `2313`; growth XP `2413`, growth end `2514`. All use `save_run()`, so every one persists `sync_progress()` + `bStarted` + snapshot.
- **Continue path** (`FrontEnd.swift:858-862`, `1116-1157`): title Continue gate `progress_has_save()` (`859`) → `startTitleGame(bNew:false, challenge:false)` (title line plays, then `playTitleResult`) → `load_run(false)` (`1141`); failure falls back to `native_new_game(dgProgress.difficulty)` (`1143`) → `g06LogResume("continue")` (`1150`) → `g06ClassifyResumePoint()` (`1151`) → `.search` writes an explicit stand-in disclosure (`1153`) and resumes the match level; otherwise `startMatch(tutorial:false)` (`1157`). Challenge path `load_run(true)` → fallback `native_new_challenge()` (`1120`). New game `DifficultyController.yesPressed` (`418`) → `native_new_game(d)` → `game_new` + carry-over + `p_level = level_at(xp,D)` + `save_run()`; title New Game with an existing save confirms first (`850-851`), Challenge first press sets `challengeSeen` + `progress_save()` (`868-871`).
- **`native_new_game` / `native_new_challenge` (`629-663`)** vs C++ `NewGame` (`DGUI.cpp:490-495`) / `DGMatch.cpp:574` / `NewChallenge`: carry over XP/endings/memos/tip_lust/tips/paintings/seen_opening, reset run state, recompute `p_level/lives/hand_limit`, re-OR `dgProgress.endings`, then `save_run()`. Differences are the `coins` default/floor below (and `native_new_challenge` reading `was` only for `tip_lust`, same as required by the original carry-over fields).

### 4.4 Findings / disclosures for H08 (`Rules.swift`, owner agent-8 — NOT edited here)

| # | Finding | Severity | Exact ref | Proposed H08 handling |
|---|---|---|---|---|
| F1 | **Fidelity: default coins 100 instead of 0.** `DGProgressData.coins = 100` differs from C++ `int32 Coins = 0` (`DGUI.h:46`). For a fresh profile `g06SaveSummaryLine()` and any pre-run coin display would report 100 before the first `NewGame`. | disclosure / fidelity | `Rules.swift:491`; `Rules.swift:451` already sets `G.coins = 100` in `game_new`; `sync_progress()` overwrites `dgProgress.coins` on first save | For exact parity: change `var coins = 100` → `var coins = 0` at `Rules.swift:491`. No compile risk. Note `game_new` coin grant 100 stays (it is C++ `DGUI.cpp`/`NewGame` starting coins). If the 100 default is kept intentionally as a head-start UX tweak, record it as a deviation. |
| F2 | **`native_new_game` coin floor `max(100, …)`.** `G.coins = max(100, max(was.coins, dgProgress.coins))` (`Rules.swift:635`) mirrors C++ `FMath::Max(100, FMath::Max(Was.coins, P->Coins))` (`DGMatch.cpp:574`) — **faithful**, but combined with F1 means coins can never drop below 100 across runs. | disclosure (coupled to F1) | `Rules.swift:635` | Keep `635` as-is (matches C++). Resolve via F1 only if the 100 default was unintended. |
| F3 | **Explicit `CodingKeys` hardening (optional).** `DGProgressData` relies on compiler synthesis of `CodingKeys` + `encode(to:)` alongside the custom `init(from:)` that names `CodingKeys`. Expected to compile on current Swift; adding an explicit enum removes any toolchain-version ambiguity and pins the wire names. | defensive (compile-risk low) | `Rules.swift:486-530` | If the Mac `swiftc` run reports any `CodingKeys`/`Encodable` synthesis diagnostic, insert before `init()` at `Rules.swift:505`: `private enum CodingKeys: String, CodingKey { case bStarted, difficulty, level, totalXP, coins, gameLevel, round, challengeUnlocked, challengeSeen, seenRanks, firstHelp, tips, readTips, souls, endings, run, runChallenge }`. Wire names equal property names today, so persisted data is unchanged. |
| F4 | `load_run` uses JSON decode instead of C++ `R.Num() < 64` size check; corrupt/legacy raw-binary snapshots fail decode and return `false` (fallback to `native_new_game/challenge`). `restore_state` has no live caller. | expected port difference / note | `Rules.swift:613-621`, `560-574` | No action for H04; keep fallback callers (`FrontEnd.swift:1120,1143`) intact. |
| F5 | `dgProgress.souls` is written by `sync_progress()` but only consumed by `g06SaveSummaryLine()` (C++ also only fills `P->Souls` in `Sync`; gameplay uses `G.soul_n`). | none (parity) | `Rules.swift:586-589`; `SaveSystem.swift:90` | No action. |
| F6 | `saved profile` type mismatch on a single field fails the whole decode (`try?` at `Rules.swift:541` keeps defaults). `decodeIfPresent` only tolerates missing keys, not wrong-typed values. | accepted tolerance limit | `Rules.swift:541`, `512-528` | No change proposed; document that missing keys are tolerated, wrong types are not (full field-level `try?` decode would be a behavior change beyond H04). |

Read-only files were **not modified** by H04. All save/continue call sites share the single key `dg.progress.v12`; no second/alias key was introduced.

---

## 5. Debug-screen readiness (`DG_SCREEN`, 17 G06 cases)

Harness: `Flow.viewDidLoad` reads `DG_SCREEN`/`DG_STEP` (`Flow.swift:208-213`) and dispatches on the main queue via the outer switch (`Flow.swift:215-251`); only `default:` enters `g06DebugScreen(_:step:)` (`Flow.swift:250`, body `260-307`). `debugTitle = true` when `DG_SCREEN != nil` so `showTitle()` runs first (`Flow.swift:198-200`). `g06DebugHold: [AnyObject]` (`Flow.swift:181`) retains the controllers so the overlays stay alive for screenshots.

| # | `DG_SCREEN` | Route | Controller / symbol (definition) | Tree / asset | Status |
|---|---|---|---|---|---|
| 1 | `tricklist` | default → `g06DebugScreen` `263-268` | `G06TrickListController(screenName: "WB_TrickList")` (`TrickListUI.swift:10`) | `WB_TrickList.json` + components + `DA_SkillItemV2_*.json` | reachable (static) |
| 2 | `soultrickresult` | default → `g06DebugScreen` `263-268` | `G06TrickListController(screenName: "WB_SoulTrickResult")` (`TrickListUI.swift:10`) | `WB_SoulTrickResult.json` | reachable (static) |
| 3 | `soulresult` | default → `g06DebugScreen` `269-270` | `G06SoulResultController(host:)` (`SoulResultUI.swift:103`) | `WB_SoulResult.json`, `DA_Soul_*.json`, `Seq.json` | reachable (static) |
| 4 | `soultrickhelp` | default → `g06DebugScreen` `271-272` | `G06SoulTrickHelpController(host:cards:)` (`HelpUI.swift:46`); `DG_STEP>0` → 2 cards, else 3 | `WB_SoulTrickHelpDialog.json` + `WB_TrickList_RankPanel` | reachable (static) |
| 5 | `tips` | default → `g06DebugScreen` `273-274` | `G06TipsController(host:)` (`TipsUI.swift:128`) | `WB_TipsList.json`, `WB_TipsList_Entry.json`, `DA_Tips.json` | reachable (static) |
| 6 | `tutorial` | **outer switch `Flow.swift:233`** `case "tutorial": self.startMatch(tutorial: true)` | G06 branch `Flow.swift:275-276` (`g06ShowTutorial(host:table:"Help", titleKey:"HELP_000_TITLE", bodyKey:"HELP_000_TEXT")`, `TipsUI.swift:122`) is **unreachable** through `DG_SCREEN` | `WB_TutorialDialog.json` | **SHADOWED** (see proposal P1) — live match tutorial path still runs the same dialog |
| 7 | `itemget` | default → `g06DebugScreen` `277-278` | `G06ItemGetController(host:title:text:imageAsset:)` (`ItemRewardUI.swift:14`) with `g06KeyItemTitle/Text/Asset(K_GOLD)` | `WB_ItemGet.json`, `Item` keys, `T_KEY_I_01_GoldKey` | reachable (static) |
| 8 | `keyitem` | default → `g06DebugScreen` `279-280` | `g06ShowKeyItemInfo(host:bit: K_GOLD)` (`ItemRewardUI.swift:147`) | `WB_ItemGet.json` (info-only mode) | reachable (static) |
| 9 | `choicesimple` | default → `g06DebugScreen` `281-283` | `G06ChoiceSimpleController(host:options:onPick:)` (`ChoiceUI.swift:13`) with `progressionChallengeContinueLabel(wins:2)` / `progressionChallengeNewGameLabel()` (`Progression.swift:90,97`) | `WB_ChoiseSimple.json`, `WB_ChoiseSimpleButton.json` | reachable (static) |
| 10 | `searchhud` | default → `g06DebugScreen` `284-285` | `G06SearchHudController(host:)` (`SearchHudUI.swift:16`) | `WB_SearchMode.json`, `WB_Coin.json` | reachable (static) |
| 11 | `banner` | default → `g06DebugScreen` `286-287` | `G06SearchBannerController.show(host:level:2, round:1)` (`SearchHudUI.swift:176`) | `WB_SearchLevelRoundBanner.json` | reachable (static) |
| 12 | `blackbelt` | default → `g06DebugScreen` `288-289` | `G06BlackBeltController.showBlackBelt(host:text: g06UI("SYS_05BTN_TTL_010"))` (`SearchHudUI.swift:237`) | `WB_MessageBlackBelt.json` | reachable (static) |
| 13 | `deathcall` | default → `g06DebugScreen` `290-291` | `G06BlackBeltController.showDeathCall(host:text: g06UI("SYS_AUTOSAVE_000"))` (`SearchHudUI.swift:237`) | `WB_MessageBlackBelt.json` | reachable (static) |
| 14 | `toast` | default → `g06DebugScreen` `292-293` | `G06AutoSaveToastController.show(host:notSaved: step > 0)` (`ToastUI.swift:12`) | `WB_AutoSaveToast.json` | reachable (static) |
| 15 | `titleconfirm` | default → `g06DebugScreen` `294-297` | `presentConfirm(message: uiT("SYS_05BTN_TTL_080"), onYes:onNo:)` (`FrontEnd.swift:507`) | `WB_Setting_Confirm` component (`WB_Setting_Confirm` JSON) | reachable (static) |
| 16 | `challenge` | **outer switch `Flow.swift:239-245`** `case "challenge": challengeRun = true; native_new_challenge(); runPrepared = true; level = max(1, G.level); startMatch(tutorial: false)` | G06 branch `Flow.swift:298-299` (`titleChallengePressed()`, `FrontEnd.swift:866`) is **unreachable** through `DG_SCREEN` | live Match / Title | **SHADOWED** (see proposal P1) — outer route runs a real challenge match and is itself a valid check; the G06 title-challenge ChoiceSimple dialog is not reached |
| 17 | `rewardaccept` | default → `g06DebugScreen` `300-303` | `G06RewardAcceptController(host:heading: uiT("SYS_05BTN_TTL_080"), mainText: uiT("SYS_05BTN_TTL_081"), subText: uiT("SYS_AUTOSAVE_000"))` (`RewardAcceptUI.swift:27`); dormant/unattested tree, sample strings are existing UI strings only | `WB_RewardAcceptDialogue.json` | reachable (static; render check only) |

**Summary:** 17/17 names have a controller/symbol that exists and type-matches its call site; **15/17 route to `g06DebugScreen`**, 2 (`tutorial`, `challenge`) are intercepted by earlier outer-switch cases and never reach their G06 branches. No compile blocker in any case.

### Proposal P1 — `Flow.swift` (read-only; NOT applied; owner of `Flow.swift` to decide)

Because `DG_SCREEN=tutorial` (live tutorial match) and `DG_SCREEN=challenge` (live challenge match) are pre-existing debug routes used by earlier units, do **not** remove the outer cases. Add unambiguous G06 aliases instead so the two G06 branches become reachable:

```diff
--- a/Sources/Flow.swift
+++ b/Sources/Flow.swift
@@ -255,9 +255,12 @@
     /// G06 debug entry points for Mac simulator screenshots (`DG_SCREEN=...`, optional `DG_STEP`):
-    /// tricklist, soultrickresult, soulresult, soultrickhelp, tips, tutorial, itemget, keyitem,
-    /// choicesimple, searchhud, banner, blackbelt, deathcall, toast, titleconfirm, challenge,
+    /// tricklist, soultrickresult, soulresult, soultrickhelp, tips, tutorialdialog, itemget, keyitem,
+    /// choicesimple, searchhud, banner, blackbelt, deathcall, toast, titleconfirm, titlechallenge,
     /// rewardaccept (unattested WB_RewardAcceptDialogue render check).
+    /// `DG_SCREEN=tutorial` and `DG_SCREEN=challenge` are handled by viewDidLoad's outer switch as
+    /// the live Match tutorial / Challenge run; the G06 dialogs are reached via tutorialdialog /
+    /// titlechallenge so both routes stay available.
     /// These only mount the real WB screen controllers on the stage; no gameplay state is faked.
     private func g06DebugScreen(_ scr: String, step: Int) {
@@ -272,7 +275,7 @@
-        case "tutorial":
+        case "tutorial", "tutorialdialog":
             if let c = g06ShowTutorial(host: stage, table: "Help", titleKey: "HELP_000_TITLE", bodyKey: "HELP_000_TEXT") { g06DebugHold.append(c) }
@@ -295,7 +298,7 @@
-        case "challenge":
+        case "challenge", "titlechallenge":
             titleChallengePressed()
```

After P1, 17/17 G06 names have a reachable route (15 original + `tutorialdialog` + `titlechallenge`); the original `tutorial`/`challenge` live-match routes remain intact. Until applied, Mac verification of the G06 tutorial dialog can use the live route (first match with `DG_SCREEN=match`, or Play → new game and wait for `HELP_000`), and the title Challenge dialog can be reached via Title → `Button_Challenge` once `dgProgress.challengeUnlocked` is true. `titlechallenge`/`titleChallengePressed()` also silently returns unless `dgProgress.challengeUnlocked` is true (`FrontEnd.swift:867`) — a check must seed a profile where endings `>= 10` were achieved or set the key before launch.

### Per-screen Mac check steps (all PENDING MAC)

Build once (`sh build.sh simulator` or full-host build), install on a booted simulator, then launch with `SIMCTL_CHILD_DG_SCREEN=<name>` (simctl forwards `SIMCTL_CHILD_*` as app env); capture `dg.log` (`G06 debug screen=… step=… save={…}` from `Flow.swift:261`) and a screenshot 1–3 s after launch. Bundle id from `Info.plist:10`: `com.pukey.drunkengoddessreflux`.

```sh
xcrun simctl boot "iPhone 15"   # or any booted device
xcrun simctl install booted /path/to/DrunkenGoddess.app
xcrun simctl launch --console-pty booted com.pukey.drunkengoddessreflux \
  ;# with SIMCTL_CHILD_DG_SCREEN / SIMCTL_CHILD_DG_STEP / SIMCTL_CHILD_DG_RESET_PROGRESS / SIMCTL_CHILD_DG_NOPERSIST
# Example: SIMCTL_CHILD_DG_SCREEN=tricklist xcrun simctl launch --terminate-running-process --console-pty booted com.pukey.drunkengoddessreflux
```

| Screen | Launch env | Expected (visual + log) |
|---|---|---|
| `tricklist` | `DG_SCREEN=tricklist` (+ optional `DG_STEP=1`, `DG_NOPERSIST=1`) | `WB_TrickList` over Title; 10 card rows populated from `DA_SkillItemV2_*.json`; `G06 TrickList ready screen=WB_TrickList …`; `G06 debug screen=tricklist`; no crash; back/ok closes |
| `soultrickresult` | `DG_SCREEN=soultrickresult` | `WB_SoulTrickResult` fades in over `.2 s`; ok/back bars; `screen=WB_SoulTrickResult` log |
| `soulresult` | `DG_SCREEN=soulresult` | `WB_SoulResult` panel, soul bonuses, flipbook ticks ~10 fps; no missing `Seq.json` crash (guard logs) |
| `soultrickhelp` | `DG_SCREEN=soultrickhelp`, then `DG_STEP=1` | Rank columns with 3 cards, then 2 cards; fade in/out `.2 s`; back closes |
| `tips` | `DG_SCREEN=tips` | `WB_TipsList`, 17 entries from `DA_Tips.json`, locked entries show `?????`; press an unlocked entry → `readTips` grows, `NewBadge` hides, `WB_TutorialDialog` opens; `progress_save()` called (`DG_NOPERSIST` off, relaunch keeps read state) |
| `tutorial` (live) / `tutorialdialog` (after P1) | `DG_SCREEN=match` (or new game) and wait for first help; after P1: `DG_SCREEN=tutorialdialog` | `WB_TutorialDialog` `HELP_000_TITLE/_TEXT`; back works after `.2 s`; log `Match: first help tutorial HELP_000 shown=1` (live) or `G06 debug screen=tutorialdialog` (after P1) |
| `itemget` | `DG_SCREEN=itemget` | `WB_ItemGet` with gold key title/text/image; ok closes |
| `keyitem` | `DG_SCREEN=keyitem` | Info-only hover card (no ok/backdrop); back swipe closes |
| `choicesimple` | `DG_SCREEN=choicesimple` | `WB_ChoiseSimple` panel with “Continue Round 3” / “New Game”; focus first; picking logs `G06 debug choicesimple pick=0/1` and closes |
| `searchhud` | `DG_SCREEN=searchhud` | `WB_SearchMode` HUD + coin panel; fade-in; help button opens `HELP_030` tutorial; back closes |
| `banner` | `DG_SCREEN=banner` | `WB_SearchLevelRoundBanner` “Level 2 / Round 1” In → hold → Out → drop (~3.5 s) |
| `blackbelt` | `DG_SCREEN=blackbelt` | `WB_MessageBlackBelt` black band with `SYS_05BTN_TTL_010`; drops after ~2.3 s |
| `deathcall` | `DG_SCREEN=deathcall` | `WB_MessageBlackBelt` red death call (`SYS_AUTOSAVE_000` in debug sample), opacity/scale animation, hides |
| `toast` | `DG_SCREEN=toast`; `DG_STEP=1` | `WB_AutoSaveToast` In → 2.65 s → Out; `DG_STEP=1` shows the `notSaved` text; auto-dismisses |
| `titleconfirm` | `DG_SCREEN=titleconfirm` | `WB_Setting_Confirm` over Title with `SYS_05BTN_TTL_080`; Yes/No logs `G06 debug titleconfirm answer=1/0`, dismisses, back swipe = No |
| `challenge` (live) | `DG_SCREEN=challenge` (`DG_RESET_PROGRESS` optional) | live Challenge Match at level 5; `native_new_challenge()` + `save_run()`; `G06 debug screen=challenge` is **not** expected (outer route); title-challenge dialog after P1 via `titlechallenge` with `challengeUnlocked=true` profile → `WB_ChoiseSimple` Continue/New Game labels |
| `rewardaccept` | `DG_SCREEN=rewardaccept` | Dormant `WB_RewardAcceptDialogue` renders with the three sample UI strings (`heading`/`mainText`/`subText`); back swipe closes; log notes `(unattested/dormant)` |

Save/continue Mac checks (also PENDING MAC):

1. Fresh install → Title: `Button_Continue` disabled (no `bStarted`); play a new game → `dg.log` shows `G06 debug screen`/`G06 SaveSystem: installed suspend/resume hooks id=g06.save key=dg.progress.v12` and autosave toast on match `save_run()`.
2. Kill and relaunch → Title shows Continue; press Continue → log `G06 LoadRun challenge=0 bytes=…` (from `builtinG06LogLoad`, `Rules.swift:624-626`), `FE: Continue loaded run …`, `G06 Resume continue: point=match|search …` with `save={started=1 …}` summary matching prior state.
3. Background/foreground during a match → log `G06 SaveSystem: suspend kept last SaveRun snapshot (run=…B challenge=…B started=1)` then `resume in-place`; Continue after a second kill resumes from the last `SaveRun` snapshot (not from a mid-round position).
4. Corrupt/partial profile test: write a JSON with only `{"bStarted":true}` at `dg.progress.v12` (simctl `defaults`/container plist) → relaunch: profile decodes with defaults, `g06SaveSummaryLine` shows `started=1 diff=0 level=1 totalXP=0 coins=100 gameLevel=1 round=1 … run=0B runChallenge=0B`, Continue falls back to `Continue fallback NewGame diff=0` since `run` is nil.
5. Challenge flow: with `challengeUnlocked=true`, title Challenge → first press sets `challengeSeen` + badge hides; dialog Continue/New Game; New Game confirm clears `runChallenge`; `Play(true)` logs `FE: Play(challenge) -> Match (level=…)`.

---

## 6. PENDING MAC checklist (not runnable on Windows)

- [ ] `xcrun swiftc -parse Sources/*.swift` — must exit 0 with no errors; capture any warnings mentioning the 11 G06 files.
- [ ] `xcrun -sdk iphonesimulator swiftc -target arm64-apple-ios16.0-simulator -parse-as-library -O Sources/*.swift` (the `build.sh simulator` compile step) — full typecheck; expected clean.
- [ ] Confirm `DGProgressData` (`Rules.swift:509-529`) compiles without an explicit `CodingKeys` (synthesized alongside `encode(to:)`); if not, apply H08 patch F3 (`Rules.swift:505`).
- [ ] Confirm `[Int: Int]` `seenRanks` survives a non-empty `progress_save()` → relaunch `progress_load()` round-trip.
- [ ] Run the 17 `DG_SCREEN` checks in §5 (15 existing + `tutorial`/`challenge` outer routes; after Flow P1 also `tutorialdialog`/`titlechallenge`).
- [ ] Run the 5 save/continue checks in §5 (Continue, suspend/resume, corrupt/partial profile, challenge flow).
- [ ] Device build + install smoke (TrollStore IPA path) — out of scope for this static audit.

---

## 7. Disclosures / limitations

1. **Windows static-only:** no Swift compiler, parser is tree-sitter (`0/49` parse errors), manual typecheck against canonical declarations only. Every "compiles/works" statement is **PENDING MAC**.
2. **No source changes by H04:** all 11 editable files were clean; therefore no behavior could change. Read-only findings F1–F6 (Rules.swift / H08) and P1 (Flow.swift debug aliases) are reports/diffs only, not applied.
3. **Carried G06 disclosures (unchanged):** `WB_RewardAcceptDialogue` stays dormant (no attested trigger or localized sample strings); `WB_CardBurnFX` PENDING ASSET (no burn assets in workspace); `WB_SoulResult_SoulIcon` indirect; search/script-triggered screens are callable controllers pending G02/G03 wiring; search resume point `.search` resumes the match as a logged stand-in (`FrontEnd.swift:1152-1154`).
4. **Untracked by task-progress:** H04 is not a G package and does not count toward task4 X/20; no `task*.txt`, `fuction.txt`, `overall.txt`, `.agent/queue.json`, or `.agent/current-task.json` touched.
5. Static audit helper scripts `_h04_static_audit.py` and `_h04_ident_scan.py` were added to the workspace for reproducibility (alongside existing `_g06_swiftparse.py` / `_g06_nodes_check.py`); they do not modify `Sources/`.
