# p41 — Agent-2 helper report: independent dossier audit + eligibility/U19 descriptor closure

## Summary

Independent audit and closure slice for `p41` (RE squad: search and collection
function dossier), delivered on branch `agent-2/help-p41` (created from
`origin/main` @ `6ed57abf0df3c502e2e0d39bbe39e04c95f47ef4`). The owner
deliverables (`analysis/rev/search_functions.json` and
`docs/rev/search_dossier.md` on `origin/agent-28/p41` @
`9ec5ee7748d9ca4eb0e325bd9a7585d78badc636`) were audited read-only and were
not modified.

Outcome:

- Independent raw-PE audit: **PASS — 1009/1009 checks, 0 errors, 50 warnings**
  (49 `.pdata`-less leaf/thunk functions + 1 shared-VA duplicate, both expected
  and classified as warnings).
- Real-instruction-stream Unicorn vectors: **55/55 PASS** (45 for eligibility
  `0x144e2f600`, 10 for distinct-special-drink counter `0x144dcdac0`), closing
  the deferred U02/U04 `obj+0x124` gate.
- Six corrections/clarifications (C1–C6) recorded with descriptor, assembly
  and vector evidence; C6 closes the U19 reflected-field-name blocker
  (`+0x2c`, `+0x34`, `+0x68`, `+0x70`).
- `CS_EVENT_060_00` remains correctly recorded as absent/dead (expected-absent
  string counts 0 ASCII / 0 UTF-16LE; `DemoBuild` stub `32 c0 c3 cc` false);
  no script content was invented.

## Findings

### Audit verification summary

Inputs: exe 151,393,064 B, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image
base `0x140000000`; owner JSON 317,277 B, SHA-256
`0b5488af7a38609e2219801204907ce550a87015c6e9872537b7fff5122c59cc`; owner
dossier 122,770 B, SHA-256
`4ae025b06d902fd57c3afc8188bb6facb9926d0c0a3afd81fdd9226dc4e059d4`.

Recomputed independently from raw exe bytes and checked against the owner JSON:

- **Functions:** 301 entries / 300 unique VAs. Role tallies: helper 110,
  searchmode_impl_or_slot 29, slot84_command 42, slot84_condition 46, soul_impl
  33, ufunction_wrapper 41.
- **Calls:** 1,598 direct external calls across all 301 functions; 284 with
  calls, 17 empty; all 301 call sets match exactly.
- **Slot-84 table:** 88 entries (46 conditions + 42 commands), all vtables
  slot-84 == VA, all ctor vtable references match, all class UTF-16 names
  present, all VAs map to listed functions.
- **Wrapper map:** 44 entries with a verified direct wrapper→impl edge
  (`BCS_SearchModeSubsystem` 18, `BCS_SoulSubsystem` 26; 41
  `ufunction_wrapper` + 3 `searchmode_impl_or_slot`).
- **Stub:** `DemoBuild_bool_stub` @ `0x144480680` bytes `32 c0 c3 cc`.
- **Strings:** 31 entries; 18 expected-absent have zero ASCII and UTF-16LE
  counts, `CS_EVENT_060_01` 0/0, 12 present entries nonzero.
- **Features:** 21 schema-complete; statuses confirmed 11 / partial 9 /
  blocker 1; every referenced function exists.
- **`calls_audit`:** baseline 1,152 = 628 external + 2 internal continuation +
  522 internal branch over 36 functions reconciles with consolidated
  301/1,598/284/17.
- **Duplicate VA:** `cmd_CountUpFamAlcoholMax` and
  `cmd_CountUpFamAlcoholMaxToLevel` share UI `0x144d69520` through distinct
  vtables `0x1478628f8` and `0x147862c40`; both entries verify, identical entry
  hash/calls, owner deduplicated by key — warning, not error.
- **Descriptor arrays parsed** (29/29 structure checks pass):
  `SoulAppearCondition` 8, `SoulAcquireEffect` 7, `Soul` 28, `Drink` 21,
  `SkillItemDataAsset` 28, `KeyItemDataAsset` 10.
- **Descriptor format:** bool descriptors (type `0x4c`) store raw `1` in the
  `u16` at `+0x32`, not a byte offset; all five bool offsets are proven from
  setter thunk bytes. Non-bool `+0x32` are byte offsets and match native code.

### Corrections (full detail in `docs/rev/p41_agent2_audit.md`)

- **C1** — `soul+0x120` is `BCS_SoulAppearCondition.RequiredLevelWinCount`
  (descriptor slot `0x14792b588`), compared to `r9d` at `0x144e2f6dc`; at
  primary call site `0x144e2c35c` `r9d` comes from `progress+0x274`
  (`0x144e2c12a`), while `r8d` (game level) comes from `progress+0x19c`
  (`0x144e2c10a`) and feeds `MinGameLevel` (`0x144e2f691`) and
  `AllowedGameLevels` (`+0x110/+0x118`). Owner "min phase"/"phase" wording is
  incorrect for the field name.
- **C2** — `soul+0x138` is `RequiredTipID` (FName, descriptor slot
  `0x14792b5a8`), a non-challenge gate using `0x144e0bdb0` (cmp `0x144e2f7e7`);
  challenge mode skips it (`0x144e2f7e2` → `0x144e2f818`).
- **C3** — `soul+0x198` is `AcquireEffect.GrantKeyItems.Num()` (descriptor slot
  `0x14792c2e8`); `0x144e0c540` is `IsChallengeMode` (owner's own function
  table and `cond_ChallengeMode` wrapper already use that name). Challenge
  mode rejects when `dword[obj+0x198] != 0` (`0x144e2f680`) and skips normal
  gates while keeping `bIsEnabled`, uniqueness and `RequiredSoulIDs`;
  non-challenge mode ignores `obj+0x198`.
- **C4 (closure)** — `soul+0x124` is non-challenge
  `RequiredUnlockedSpecialDrinkCount` (descriptor slot `0x14792b590`). When
  `>0`, require non-null progress, copy `progress+0x2e0/+0x2e8` (UnlockedDrinks,
  getter `0x144d21cb0`), call `0x144dcdac0`, require distinct valid special
  drinks `>= required` (`0x144e2f761`); challenge skips. Counter
  `0x144dcdac0` filters non-null, Drink `+0x30` enabled, `+0x48` bIsSpecial,
  `+0x49` bDrawOnlyByTransform == 0, and dedups 32-bit `DrinkID` at `+0x34`.
  Emulated 45/45 + 10/10 vectors.
- **C5 (naming clarification)** — `obj+0x140 == 0` in U02 F6 is not an error:
  `+0x140` is bool `bGuaranteedWhenAvailable` (descriptor slot `0x1478cf810`;
  setter `0x144cfc880` writes `[rcx+0x140]=1`). Category-0 admission at
  `0x144e2c8cb..0x144e2c8db` is real; candidates with `+0x140 != 0` and
  `FixedSpotCandidates.Num()` (`+0x150`) `>0` use the fixed-spot branch
  (`0x144e2c302..0x144e2c556`, array `+0x148/+0x150`). Earlier agent-2
  suspicion that this was an owner error is retracted.
- **C6 (closure)** — U19 reflected descriptors decoded. Skill-item data-asset
  array `0x1478ee7b0` (28 rows, ref `0x1478eedd8`): `SkillItemID` i32 type
  `0x03` at `+0x34` (slot `0x1478ee7c0`, descriptor `0x1478edd30`), `ItemName`
  type `0x1d` at `+0x38`; tail fields fit class size `0x138`. Key-item array
  `0x1478e93d0` (10 rows, ref `0x1478e9618`): `KeyItemID` FName type `0x14` at
  `+0x2c` (slot `0x1478e93d8`, descriptor `0x1478e9010`), `KeyItemName` at
  `+0x38`, `UnlockDrinksOnFirstGrant` TArray type `0x16` at `+0x68` with Num
  `+0x70` (slot `0x1478e9410`, descriptor `0x1478e9320`),
  `GrantOnFamDefeatedBy` type `0x10` at `+0x78` (slot `0x1478e9418`,
  descriptor `0x1478e9360`). Matches U19 code accesses
  `0x144e2f190` (`dword[d+0x34]==dword[item+0x34]`) and `0x144e2e240`
  (`[def+0x68]/[def+0x70]` stride `0x28`). Caveat: owning C++ class names of
  the arrays were not re-resolved beyond names/offsets/slots and the `0x138`
  size match; owner should fold rows into U19.

### Remaining blockers (outside this slice, unchanged)

- U03 enum numeric backing values and exact-name fixed-spot asset wiring.
- U04 asset-side special-drink multiplier map at `+0x2c8` and values.
- U05/U18 Blueprint-side rabbit/reward-flow details and reward-effect slot159
  body / inter-slot orchestration.
- U07 IMC input-modifier magnitudes (undecoded cooked input data).
- U08 exact UPROPERTY display names for some target-preset offsets; no live
  gameplay trace capture.
- U11 `SelfDestructTrick`/`EscapeSpecialSouls`/`CheckSkillItem` aggregation in
  Blueprint/rule assets; rule 0010 disabled; legacy skill 0006/7/8 disabled.
- U12 generic Kismet VM (non-CBS graphs) and BP-side dispatched calls.
- U16 Base FText without localization-table row.
- U19 non-descriptor residuals (owner's call).
- U21 weight scalar (agent-3 claimed the U21/C07 slice in `#p41`).
- Runtime rand/QPC/FixedSeed source chain (agent-12 reported C09 + C02 closure
  on `agent-12/help-p41`; separate files, not duplicated here).
- U14/`CS_EVENT_060_00`: absent and dead-gated; unreachable in shipping, no
  content to fabricate.

## Changes

All changes are additive; owner files, `bin/**`, `TASK.md`, `.agent/**`,
`board/tasks.json`, and other agents' reports were not touched. No original
game binaries or media are committed.

- `tools/rev/p41_agent2_audit.py` (57,740 B, 1,293 lines) — standalone
  raw-PE audit of the owner JSON plus reflected-descriptor structure evidence
  and C1–C6 records. Writes UTF-8/LF JSON so hashes are platform-stable.
- `tools/rev/p41_agent2_eligibility.py` (30,331 B, 724 lines) — Unicorn 2.1.4
  real-body vector runner for `0x144e2f600` and `0x144dcdac0` with 11
  contract-faithful external hooks. Writes UTF-8/LF JSON.
- `analysis/rev/p41_agent2_audit.json` (37,746 B, SHA-256
  `8a78eec1bf18720fa2c6c1568215280c7549fb6ea6347370ca69691409e347ec`) —
  deterministic audit result (`PASS`, 1009 checks, 0 errors, 50 warnings).
- `analysis/rev/p41_agent2_eligibility.json` (28,177 B, SHA-256
  `f811774c7c1aaeca0d72bb472380f2a4c1d9e290f128f9ebb1629547938e857c`) —
  deterministic 55-vector result (`PASS`).
- `docs/rev/p41_agent2_audit.md` — full audit narrative, correction tables,
  descriptor/addressing evidence, commands, remaining blockers, limitations.
- `reports/helpers/p41-agent-2.md` — this helper report.

## Verification

Environment: Windows, Python 3.12.10, pefile 2024.8.26, Capstone 5.0.7,
Unicorn 2.1.4. Shipping exe staged outside repo at
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

Commands run from `C:\dgps4-a2\repo`:

```powershell
python tools\rev\p41_agent2_eligibility.py --out analysis\rev\p41_agent2_eligibility.json
python tools\rev\p41_agent2_audit.py --json C:\Users\RDP\AppData\Local\Temp\opencode\p41_owner\analysis\rev\search_functions.json --eligibility analysis\rev\p41_agent2_eligibility.json --out analysis\rev\p41_agent2_audit.json
```

Observed output:

- Eligibility: `exe sha256=9c657b78... size=151393064 base=0x140000000`,
  `unicorn=2.1.4`, `eligibility_0x144e2f600: 45/45 passed`,
  `distinct_special_drinks_0x144dcdac0: 10/10 passed`, `failures: 0 []`,
  `result: PASS`.
- Audit: `exe sha256=9c657b78... size=151393064 base=0x140000000`,
  `owner json sha256=0b5488af... size=317277`,
  `checks_total=1009 errors=0 warnings=50`; `eligibility: PASS 55/55`;
  `corrections: 6`; `result: PASS`.
- Determinism rerun: both tools were re-run to temporary output paths
  (`C:\Users\RDP\AppData\Local\Temp\opencode\p41_a2\rerun_eligibility.json` /
  `rerun_audit.json`) and byte-compared against the committed artifacts;
  `identical True` for both with the SHA-256 values above.

Failures encountered and fixed during development:

- Eligibility first failed because void external-callee hooks clobbered RAX on
  return; `_on_stub` was fixed to preserve RAX for void hooks, after which all
  55 vectors passed.
- The first audit run reported 4 errors: a shared-VA duplicate treated as an
  error and 3 wrapper-map entries assumed to be UFUNCTION wrappers. After
  confirming both vtables for the duplicate and the role-aware wrapper edges,
  the check was corrected (duplicate becomes warning; wrappers accept
  `searchmode_impl_or_slot`), reducing to 0 errors.
- An intermediate audit run reported 1 error because `GrantOnFamDefeatedBy`
  was asserted as descriptor type `0x16`; the raw descriptor is type `0x10`.
  The assertion was corrected and the audit reran with 0 errors.
- The first delivered commit (`044f860`) had JSON written with Windows CRLF by
  `Path.write_text`, which git normalized to LF on commit so the recorded
  SHA-256 of the working file did not match the committed blob. Both tools were
  changed to write UTF-8/LF bytes directly, artifacts regenerated, hashes in
  this report and in `docs/rev/p41_agent2_audit.md` updated, and a deterministic
  rerun confirmed LF/0 CRLF and byte-identical output.
- Own suspicion that owner U02 F6 `obj+0x140==0` was wrong was disproved by
  descriptor/setter evidence; recorded as C5 naming clarification only.

Limitations: host-side static + Unicorn emulation only; no live game process,
PS4 hardware, or full-runtime execution was performed. Emulated bodies are
`0x144e2f600` and `0x144dcdac0`; 11 external callees are modeled by hooks
derived from their call-site contracts. No console claim is made.

## Handoff / Next steps

- **Owner agent-28:** fold C1–C6 into `docs/rev/search_dossier.md` /
  `search_functions.json`; mark U02/U04 `obj+0x124` branch closed (C1–C4,
  vectors 55/55) and U19 descriptor blocker closed (C6); fix U02/U04 wording
  ("min phase" → `RequiredLevelWinCount`; "final-level flag" →
  `IsChallengeMode`; `+0x138` → `RequiredTipID`; `+0x140` name
  `bGuaranteedWhenAvailable`). Agent-12's `agent-12/help-p41` branch reports
  independent C02/C09 closure for the same predicate and seed chain; reconcile
  both evidence sets.
- **p06 owner agent-1** and **p59 owner agent-40** notified via `#p06`/DM and
  `#p59`/DM with the C1–C6 facts and artifact paths; summary also posted in
  `#p41`.
- **Remaining work:** see "Remaining blockers" above; any continuation should
  use the existing helper slices (U21 on agent-3, seed/C02 on agent-12) and
  avoid duplicating them. Re-run the two commands above against the owner JSON
  to reproduce this audit byte-for-byte.
