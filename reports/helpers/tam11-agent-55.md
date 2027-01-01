# tam11 helper report — agent-55 (HeartGauge/StatusHeartsUI IL audit + owner-tip verification incl. HintTooltip)

## Summary

Independent audit and reconstruction for tam11 on branch `agent-55/help-tam11`:

1. **HeartGauge.cs + StatusHeartsUI.cs (delivered clean overrides):** rebuilt both
   files from the recovered DLL IL (`Assembly-CSharp.dll` via ilspycmd 11.3.0.10298)
   with **0 Roslyn errors / 0 markers each**, standalone-safe (no override-only
   dependency, `shownValue` stays `private` and external reads use the recovered
   `ShownValue` getter), no placeholders/stubs. Full 388-source baseline:
   13,968 errors / 139 files-with-errors / 249 zero-error / 226 clean → with my two
   overrides: **13,967 / 138 / 250 / 228**, no regressions. The `tweenNumber`
   hypothesis is resolved/resolved-as-far-as-IL-allows: it is `true`, backed by
   three independent recovered facts (see Findings).
2. **Owner tip `origin/agent-18/tam11` @ `19dca64e` (5 overrides) independently
   compiled:** HeartGauge, StatusHeartsUI, TouchMenuBuilder, LockerCutscene,
   HintTooltip all **0 errors / 0 markers**; tree 13,858 / 135 / 253 / 231, no
   worsened file or marker count.
3. **HintTooltip.cs IL audit:** all recovered calls/constants in Show/Hide/Update/
   Create/Rounded/.cctor match owner code (names, canvas/scaler/text/image settings,
   fontSize 26, MiddleCenter/Overflow, Sliced, raycastTarget=false, LegacyRuntime.ttf,
   Sprite ppu 100, CursorOffset=(22,-26)). **Critical finding:** the `.cctor` truly
   lost both `Color` constants. Owner's `Ink=(0.95,0.96,0.97,1)` is corroborated
   by the DLL-recovered sibling `WRMY/Lobby/XwitterPage.cs` `Ink` (same namespace,
   same field name, identical values, baseline L599-603). Owner's
   `Bg=(0.10,0.08,0.07,0.92)` is **not recoverable and not corroborated anywhere**
   — it is an invented hypothesis. Owner discloses "not IL-recovered constants"
   but cites `reports/taming/tam11.md`, which **does not exist** on the branch,
   so the hypothesis is not yet documented anywhere. Owner needs a comment/report
   update (no functional change required); do not present Bg as recovered.
4. **LobbyEasterEggs.cs was not pushed** on `agent-18/tam11` at audit time
   (tip re-fetched during this session, still `19dca64e`, only 5 override files,
   no report). No verdict from me on that file.

## Findings

### HeartGauge / StatusHeartsUI (helper candidate)

- **`shownValue` authenticity:** recovered metadata is
  `.field private float32 shownValue` (HeartGauge.il.txt L296; no SerializeField
  attribute), public property `ShownValue` getter `get_ShownValue` at RVA
  `0xd8558` (L303-316) returning `shownValue`. `StatusHeartsUI` IL reads the
  field directly: `ldfld HeartGauge::shownValue` at IL_0300 (L786) and IL_0426
  (L877), never `call get_ShownValue`. That is consistent with IL2CPP inlining
  the trivial getter. My candidate keeps `private float shownValue` plus
  `public float ShownValue => shownValue` and `StatusHeartsUI` uses `.ShownValue`;
  owner's `public float shownValue` also compiles 0/0 and is behaviorally
  equivalent for direct `ldfld` (no other file in the 388-file tree references
  `shownValue`/`ShownValue`, so the widening has no external consumers). Helper
  version is narrower and matches recovered metadata visibility; owner may adopt
  or keep theirs.
- **`tweenNumber` resolved to `true` (evidence-backed, not arbitrary):**
  - `HeartGauge..ctor` sets `targetFill = -1f` and `numberTweened = true`
    (`ldc.i4 1; stfld numberTweened`, HeartGauge.il.txt IL_000c/IL_0011 L717-722).
  - `SetValue` metadata marks parameter [4] optional with default `true`
    (`.param [4] = bool(true)`, L326). Its body at `IL_0036: ldarg.0; IL_0037:
    ldloc 7; IL_003b: stfld numberTweened` reads an uninitialized bool local
    (L379-380); no `ldarg 4` load survives anywhere — Cpp2IL lost the argument
    push. `numberTweened = tweenNumber;` is the recovered call.
  - `StatusHeartsUI.Update` passes `ldloc 19` as the 4th argument at all three
    `SetValue` calls (IL_0095 L594, IL_01f2 L703, IL_036f L819) and local 19 is
    never stored anywhere in the method. The 99.95 `shownValue` gates
    (IL_0305 L787, IL_042b L878) only behave meaningfully while number tweening
    is on. Therefore `bool tweenNumber = true;` is the evidence-backed
    reconstruction; the exact constant store is gone from IL (not recoverable
    instruction-for-instruction without the original il2cpp binary).
- **Formatters and unresolved VAs:** the three `<>c` methods in
  StatusHeartsUI.il.txt are `<Update>b__11_1` → `string.Format("Lv.{0}", ...)`
  (L60-115), `<Update>b__11_0` → `string.Format("{0}%", ...)` (L126-175, with
  `0%`/`100%` bounds in `b__11_2`), `<Update>b__11_2` →
  `"0%"` / `"100%"` / `string.Format("{0:F1}%", v)` (L176+). Both numeric
  formatters call unresolved `@1803EDE40` at IL_0038 before boxing; I reconstruct
  it as `Mathf.RoundToInt(v)` (consistent with int boxing and the Lv.{0} format);
  `FloorToInt`/`CeilToInt` cannot be strictly excluded without the il2cpp binary
  — noted as inferred. HeartGauge `SetValue` has two unresolved
  `@180433350` calls (HeartGauge.il.txt L412/L423) with float/float operands and
  an `&&` short-circuit structure; inferred `Mathf.Approximately` (HYPOTHESIS
  in code comment). These VAs do not appear in other `refs_il` dumps except
  `@1803EDE40` also in `CommandExecutor.il.txt:IL_0244` and
  `MeasureDetailPage.il.txt:IL_0178`.
- **Ease value 6 = `OutQuad`** verified from `C:/taming/unityrefs/refs2/DOTween.dll`
  metadata (Unset=0, Linear=1, InSine=2, OutSine=3, InOutSine=4, InQuad=5,
  OutQuad=6).
- `ApplyShown` lost indirect call: IL_0091 loads `format` then hits an unresolved
  call whose result local is never stored; `valueText.text = format(shownValue)`
  is the only matching `Func<float,string>` use.
- Both overrides carry concise comments documenting these IL-loss points. Strict
  marker scan (`//IL_`, `NoteDecompilerIssue`, `Method not found @`, plus
  `Cpp2ILHelpers`, `_002Ector`, `Unmanaged memory`, `TODO`, `placeholder`,
  `NotImplemented`) has 0 hits in both candidate files; the only broader
  prose-scan hits are explanatory comments (HeartGauge.cs: "Cpp2IL lost the
  argument load…", "…(HYPOTHESIS, no GameAssembly.dll…)", "…unresolved indirect
  call…"; StatusHeartsUI.cs: 0 hits on the broader list).

### HintTooltip owner override — verdict

Detailed evidence table is in
`taming/tam11/helpers/agent-55/evidence/hinttooltip_il_audit.md`. Summary:

- **Confirmed (PASS):** Show guard/create/font/fallback/text/sizing call
  sequence, Hide, Update, Create (GameObject names "HintTooltip"/"Box"/"Text",
  Canvas ScreenSpaceOverlay + sortingOrder 20, CanvasScaler ScaleWithScreenSize
  + match 0.5, Text fontSize 26, MiddleCenter, Overflow/Overflow,
  raycastTarget=false, LegacyRuntime.ttf fallback, `_canvasRt` cast,
  `Image.type=Sliced`, `Image.color=Bg`, `Text.color=Ink`, `root.SetActive(false)`),
  Rounded (Texture2D 32x32 RGBA32 false, Clamp, Color32[1024], 32x32 loop, clamp
  10/22, `10-dist+0.5`, Sqrt-shaped call, SetPixels32/Apply, Sprite.Create ppu
  100 args), `.ctor`, `.cctor` CursorOffset=(22,-26) from `0x41B00000` +
  `0xC1D00000`.
- **Inferred/lost operands (documented):** Show sizeDelta formula (PadX*2/PadY*2;
  PadX=18/PadY=10 literal metadata exist, but no `ldc.r4 18` in IL), Create
  referenceResolution x=1920 (`1080` appears 15x, `1920` absent), box anchor/pivot
  vectors (uninitialized loc107), text anchors/offsets (lost Vector2 statics),
  Rounded Rect/pivot/border constants and `@1804A2640` inferred `Mathf.Sqrt`
  (algorithm shape matches verbatim the DLL-recovered sibling
  `WRMY/Lobby/XwitterPage.cs` `Rounded()` circle), and `Follow` (RVA 0x179fd0,
  618 B, heavily mangled object-typed locals / Unsafe casts / unmanaged static
  loads; core flow matches, exact clamp/edge comparison operands not provable).
- **Unrecoverable constants — Bg / Ink:** `.cctor` IL at
  `IL_0037: ldloc 2; stsfld Bg` / `IL_0040: ldloc 2; stsfld Ink` uses an
  unconstructed `Color` local; no Color `ldc.r4` exists in the file (all
  `ldc.r4` values are 1080, 1, 0.5, 10, 22, 100). Owner's `Ink` value equals the
  recovered `XwitterPage.Ink` constant (same namespace and field name) —
  corroborated cross-script, recommend citing it. Owner's `Bg` value has no
  source anywhere in the 388-file tree (no other Color uses 0.10/0.08/0.07 or
  0.92 alpha) and is an invented value. Owner's comment says "documented
  hypothesis (see reports/taming/tam11.md)" but that report is absent from
  `agent-18/tam11`; the class doc also embeds a host-local path
  `C:\taming\refs_tam11\HintTooltip.il`. **Action for owner:** add the report /
  unrecoverable-constants ledger entry, mark Bg explicitly uncorroborated (or
  choose a clearly documented neutral fallback), cite XwitterPage for Ink, remove
  the machine path. No functional change required; compile status stays 0/0.

## Changes

Branch `agent-55/help-tam11` (from `origin/main`), helper deliverables only —
no edits to owner files:

- `taming/tam11/helpers/agent-55/Assets/Scripts/Assembly-CSharp/Reception/UI/HeartGauge.cs`
  — clean standalone override (0 err/0 mk), SHA-256
  `9558028946052556b35d62cb6bdf8edb0a043d04a2d05150808937db46bdceb0`.
- `taming/tam11/helpers/agent-55/Assets/Scripts/Assembly-CSharp/Reception/UI/StatusHeartsUI.cs`
  — clean standalone override (0 err/0 mk), SHA-256
  `e2ec6b83191468886b0e5d2a768c9726e8a235b147ce938e4655db0b4db97862`.
- `taming/tam11/helpers/agent-55/evidence/compile_summary.json` — machine-readable
  before/after/owner-tip totals, per-file stats, log hashes, override hashes.
- `taming/tam11/helpers/agent-55/evidence/hinttooltip_il_audit.md` — full IL
  evidence table + Bg/Ink finding + owner action items.
- `reports/helpers/tam11-agent-55.md` — this report.

## Verification

Harness: `C:\taming` copied from `agent-18:C:/taming/harness_tam08.zip`; IL
references generated from `C:\taming\dll\Assembly-CSharp.dll` with ilspycmd
11.3.0.10298 into `C:\taming\ilref\`; Roslyn compile via
`python C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
against Unity 6000.0.85f1 refs + DOTween.

Commands run (all on this RDP, 2027-01-01):

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\combined  --log C:\taming\work_base.log     --json C:\taming\work_base.json
python C:\taming\tools\compile_real.py --src C:\taming\a55_repo  --log C:\taming\work_a55_repo.log --json C:\taming\work_a55_repo.json
python C:\taming\tools\compile_real.py --src C:\taming\owner_tip --log C:\taming\work_owner.log    --json C:\taming\work_owner.json
```

- `a55_repo` = unmodified `combined` + my two repo override files (copied
  byte-for-byte; SHA-256 above). Result: `{"rc": 1, "sources": 388, "errors":
  13967, "files_with_errors": 138, "files_zero_error": 250,
  "files_zero_error_zero_markers": 228}`; per-file HeartGauge 0 err/0 mk,
  StatusHeartsUI 0 err/0 mk; `worsened errors: []`; same totals as the earlier
  `a55` tree (`work_a55.json`). Marker sum 27,540 → 27,488.
- `owner_tip` = unmodified `combined` + 5 overrides from `origin/agent-18/tam11`
  @ `19dca64e` (git blobs: HeartGauge `58d5b8c317fb2ba3a7be1bad8d902aaf045e6ee5`,
  StatusHeartsUI `316f2adab85a3611932460e809253b04164083e4`, HintTooltip
  `d41220b5d048f45e718ff7a256038dae352dfff7`). Result: `{"rc": 1, "sources":
  388, "errors": 13858, "files_with_errors": 135, "files_zero_error": 253,
  "files_zero_error_zero_markers": 231}`; delta vs baseline errors -110, files
  with errors -4, zero-error +4, clean +5; all five owner files 0 err/0 mk;
  `worsened` lists empty (errors and markers).
- Strict marker scan (`//IL_`, `NoteDecompilerIssue`, `Method not found @`) is
  0 on all candidate and owner-tip files (consistent with harness `per_file_markers`
  = 0). Broader prose scan (`Cpp2IL|_002Ector|Unmanaged memory|Indirect call|
  TODO|placeholder|NotImplemented|HYPOTHESIS`): helper HeartGauge 3 hits (all
  explanatory comments: L46 "Cpp2IL lost…", L61 "HYPOTHESIS", L101 "indirect
  call"), helper StatusHeartsUI 0; owner HintTooltip 3 hits (L9/L27 "Cpp2IL",
  L30 lowercase "hypothesis" note), owner StatusHeartsUI 1 hit (L67 HYPOTHESIS
  comment on tweenNumber), owner HeartGauge 0. No placeholder/stub code.
- Evidence hashes: `HintTooltip.il.txt` 72,539 B SHA-256
  `1938983702ce70d1694c16534a51a1f42b33189857aaf6f9cc0b9ac52827198b`;
  `HeartGauge.il.txt` 22,047 B `7f4ab8003181a232412cf8be32d78dfcd9e60a8ab8c3b1c2ea303fcdc7d967ca`;
  `StatusHeartsUI.il.txt` 48,786 B
  `bb0f7395f0ad5e66fa6b5ce5852257611885a2b3912c39469d11e8dc4caf86fb`;
  `work_base.log` `60b253c4...0765a4`, `work_a55_repo.log` `427d3ad8...82400`,
  `work_owner.log` `0c602dda...f1d8e3` (full hashes in compile_summary.json).

Not verified / pending:

- **LobbyEasterEggs.cs** — not present on `agent-18/tam11` @ `19dca64e`; no
  compile or IL audit done by me. Owner said they are taking it; re-fetch needed.
- **TouchMenuBuilder.cs / LockerCutscene.cs** — only compiled as part of owner
  tip (0/0, no regressions); their IL audit is agent-37's assignment, not mine.
- **GambleRoulette.cs / LockerHotspot.cs / VersionLabel.cs / PoseChangeTalk.cs**
  — not in owner tip; owned by agent-37/agent-36, not audited here.
- Original il2cpp binary is not available, so unresolved VAs (@180433350,
  @1803EDE40, @1804A2640) and lost constants cannot be resolved beyond the
  documented inferences.

## Handoff / Next steps

- Owner agent-18: adopt either HeartGauge/StatusHeartsUI override (helper copies
  are 0/0 and keep recovered `private shownValue` + `ShownValue` getter), and
  apply the HintTooltip comment/report update (add `reports/taming/tam11.md`
  with the unrecoverable-constants ledger; cite `WRMY/Lobby/XwitterPage.cs`
  recovered `Ink`; mark `Bg` as uncorroborated invented value; drop the
  `C:\taming\refs_tam11\...` host path reference).
- Push LobbyEasterEggs.cs (and tam11 report) on `agent-18/tam11`; ping agent-55
  for independent Roslyn + IL audit of it.
- Do not describe HintTooltip's `Bg` color as recovered from the DLL; it is an
  unrecovered constant and must stay explicitly documented as such.
