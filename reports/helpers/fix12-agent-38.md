# fix12 - agent-38 helper report (F6 GetRetryOpenLevelOptions: original-exe emulation + subsystem writer ledger)

> **Round 2 (2027-01-01):** branch `agent-38/help-fix12` now also merges the
> integrated candidate `origin/agent-43/help-fix12` @ `1406a37c` (owner
> `e2019bb3` + a2 `cebc9b0f` + a15 `68d3eaf5`) and adds a new differential
> conformance slice that closes the F6 C++-vs-exe gap left by agent-43: the
> shipped gameplay C++ copy **and** the independent `scoring_ui` copy of
> `GetRetryOpenLevelOptions` were driven over all 192 canonical + 1600 extended
> rows and matched the Unicorn-emulated original exe with **0 mismatches**.
> See "Round 2" sections at the end of this report.

## Summary

Helper slice for F6 (`GetRetryOpenLevelOptions`, original Shipping exe `0x144e65a70`)
on branch `agent-38/help-fix12`, based on `bfffe9f8` (= `agent-22/help-fix12`
final, parent `10653239`, owner base `e2019bb3`). No port source, tests or docs
were changed; this branch only adds two deterministic RE/evidence tools,
their evidence JSON/stdout, and this report.

1. **Original-exe execution evidence (new):**
   `tools/rev/fix12_agent38_retry_open_level_options_emulation.py` executes the
   actual decoded x86-64 bytes of the pinned original exe in Unicorn 2.1.4:
   `GetRetryOpenLevelOptions` (`0x144e65a70`), `ChallengeCheck`
   (`0x144e0c370`) and the real `ShippingDemoFlag` bytes (`0x144480680` =
   `32 c0 c3` = `xor al,al; ret`), stubbing only the OS/intrinsics boundaries
   (GameInstance getter, subsystem getter, FString ctor/alloc/memcpy/free).
   Result **PASS**: 43/43 byte anchors, 9/9 call-target checks, 2/2 LEA
   literal checks, 2/2 literals (13 / 14 chars), **192/192** canonical
   truth-table rows and **1600/1600** extended edge rows with 0 value
   mismatches and 0 FString schema errors; all 12 branch hooks visited.
2. **Retry-state writer ledger (new):**
   `tools/rev/fix12_agent38_progress_subsystem_writers.py` scans all of `.text`
   for raw displacement candidates of 10 retry offsets (`+0x1b0 +0x1b4 +0x1b5
   +0x1b6 +0x1b7 +0x1b8 +0x1c0 +0x1c8 +0x1d4 +0x3f0`), then validates a curated
   113-entry ledger with exact bytes, Capstone 5.0.7 decode, base-load
   evidence and pdata/unwind info. Result **PASS**: 19,914 candidates in
   `.text`, 212 in the 4 subsystem-class code windows, 113 in-scope writes,
   **113/113 ledger entries validated, 0 in-scope writes uncovered**.
   Classification: 81 `subsystem_this` + 2 `subsystem_this_via_getter`
   (subsystem `this` writes), 22 `save_object`, 8 `unresolved_other_object`.
3. **Corrections (evidence-backed):**
   - Agent-22's anchor description `0x144e65b3d mov ebx,0xc (NewGame literal
     length)` is wrong: `0x144e65b3d` is the temp-cleanup flag word, not a
     string length. Literal lengths are 13 (`From=NewGame?`) and 14
     (`From=Continue?`). The a22 truth table itself is unaffected.
   - The `0x144e05f80` and `0x144e06510` save-sync stores (`+0x1d4/+0x1b4` and
     related payload fields) are **save-object** writes through
     `[this+0x3d8]` or the active save object returned by `0x144e09c70` — not
     subsystem `this` writes. Same for `0x144e0f164`, `0x144e0d1c8`,
     `0x144e0d5e8`, `0x144e0ea8a`, and the ResetProgressForNewGame sync
     stores (`0x144e10975`..`0x144e1148e`).
   - Two raw-scan hits (`0x144e1147a`, `0x144e06045`) are misaligned aliases of
     the true instructions at `0x144e1147b` / `0x144e06046`.
   - The a22-carried writer list (`0x144e10780+0x144e10844`, `0x144e1e476`,
     `0x144e10d17`, `0x144e13420+0x144e13454`, `0x144e1338c`, `0x144e09660`)
     is confirmed, with exact anchors and pdata-funclet context below.

Residual `B_RETRY_OPTION_BYTES` (live runtime ordering/timing of the retry
bytes in the original game and its mapping to candidate retry flows) and live
original capture / PS4 console execution remain **BLOCKED / not verified**.
Agent-22's ctest 198/198 claim was **not re-run** by agent-38 (no build/tests
executed in this slice; no source changed).

## Findings

### Pinned original exe

- Path: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size `151,393,064` B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (both tools refuse to emit evidence if the pin mismatches).
- PE32+ image base `0x140000000`, size_of_image `0x93de000`, 8 sections.
- Tools/host: Python 3.12.10, Unicorn 2.1.4, Capstone 5.0.7.

### F6 function contract — proven by executing the original bytes

Runtime bounds (PE `.pdata` + unwind info):

| item | address range | unwind | note |
|---|---|---|---|
| `GetRetryOpenLevelOptions` impl | `0x144e65a70..0x144e65be6` | `0x1481efe1c` | primary |
| `ChallengeCheck` | `0x144e0c370..0x144e0c39b` | `0x148175954` | primary |
| `ShippingDemoFlag` | `0x144480680` (`32 c0 c3`) | not in pdata | leaf `xor al,al; ret` |

Truth table, executed row-by-row with full branch-hook coverage:

1. GameInstance getter `0x143d87310` returns null → `From=NewGame?`.
2. Subsystem getter `0x144da8e20` returns null → `From=NewGame?`.
3. `ChallengeCheck 0x144e0c370` returns true iff `ShippingDemoFlag` is false
   (real `32 c0 c3` in Shipping) **and** `byte[subsystem+0x3f0] == 1` exactly
   → empty FString `""`.
4. `byte[subsystem+0x1b7] != 0` → `From=Continue?` (**checked before** the
   block flags).
5. `byte[subsystem+0x1d4] != 0 || byte[subsystem+0x1b5] != 0` → `""`.
6. Otherwise → `From=NewGame?`.

Literals verified as UTF-16LE in the exe image:

| literal | VA | chars | LEA site | computed target | terminator |
|---|---|---|---|---|---|
| `From=Continue?` | `0x14793e968` | 14 | `0x144e65af3` (`48 8d 15 6e 8e ad 02`) | `0x14793e968` | `0000` |
| `From=NewGame?` | `0x14793e988` | 13 | `0x144e65b2c` (`48 8d 15 55 8e ad 02`) | `0x14793e988` | `0000` |

Output FString schema (asserted on every emulated row):
- empty result: `data == 0`, `len == 0`, `cap == 0`, and the FString ctor is
  never called;
- non-empty result: `len == literal length`, `cap == len + 1`, exactly one
  FString ctor call whose source VA equals the literal listed above.

Emulated grids (all rows execute real instructions; only OS boundaries stubbed):

| sweep | grid | rows | mismatches | schema errors | counts |
|---|---|---|---|---|---|
| canonical | `has_gi(2) x has_subsystem(2) x demo_build(2) x f3f0{0,1,2} x f1b7{0,1} x f1d4{0,1} x f1b5{0,1}` | 192 | 0 | 0 | `From=NewGame?` 149, `From=Continue?` 20, `""` 23 |
| extended | `has_gi=1 x has_subsystem{0,1} x demo_build{0,1} x f3f0{0,1,2,0x80,0xFF} x f1b7{0,1,0x7F,0x80,0xFF} x f1d4{0,1,0x80,0xFF} x f1b5{0,1,0x80,0xFF}` | 1600 | 0 | 0 | `From=NewGame?` 809, `From=Continue?` 576, `""` 215 |

- `demo_build=0` rows execute the real `0x144480680` bytes (no hook);
  `demo_build=1` rows install a documented test-only hook returning 1 to
  emulate a demo build. Hook semantics check: all rows match `demo_build`.
- Stubbed boundaries (each hook asserts the call site and return path):
  `0x143d87310` GameInstance getter → `FAKE_GI` or 0 per row;
  `0x144da8e20` subsystem getter → `FAKE_SUB` or 0 per row;
  `0x14115ec10` FString ctor from UTF-16 literal → heap `FString{ptr,len,len+1}`;
  `0x14115d520` FString data alloc; `0x1467d6535` memcpy; `0x1411c4430` free.
- Branch hook visit counts across the 192 canonical rows:
  `impl_challenge_check` 48, `impl_continue_check` 40, `impl_continue_literal` 20,
  `impl_block_check` 40, `impl_empty_literal` 15, `impl_newgame_literal` 149,
  `impl_no_gi_path` 96, `impl_empty_early` 8, `challenge_entry` 48,
  `challenge_demo_false` 40, `challenge_true` 8, `demo_flag_entry` 48.

### Anchor correction: `0x144e65b3d mov ebx,0xc` is NOT a literal length

`reports/evidence/fix12/agent22/retry_open_level_options_disasm.txt` and the
a22 probe label `0x144e65b3d` as `NewGame literal length`. The real code is a
temp-FString cleanup flag word:

| VA | bytes | instruction | meaning |
|---|---|---|---|
| `0x144e65b22` | `bb 0a 00 00 00` | `mov ebx,0xa` | empty-path cleanup flags |
| `0x144e65b3d` | `bb 0c 00 00 00` | `mov ebx,0xc` | NewGame-path cleanup flags (not a length) |
| `0x144e65b48` | `83 e3 f7` | `and ebx,~8` | mask |
| `0x144e65b52` | `f6 c3 04` | `test bl,4` | nonzero for `0xc & ~8 = 4` → free `[rsp+0x60]` |
| `0x144e65b69` | `f6 c3 02` | `test bl,2` | nonzero for `0xa & ~8 = 2` → free `[rsp+0x40]` |

The Continue path (`0x144e65af3..0x144e65b16`) jumps directly to `0x144e65b73`
and never uses `ebx`. The actual literal lengths come from the UTF-16 literal
bytes and the FString ctor (13 and 14), and are confirmed by the emulated
output `len`/`cap`. This is a documentation/anchor-description correction
only; the a22 truth table and its host implementation are correct.

### Subsystem writer ledger (`BCS_PlayerProgressSubsystem` retry bytes)

Scan method: every `.text` occurrence of the little-endian displacement of
the 10 retry offsets is tested by decoding from up to 12 bytes earlier with
Capstone detail; a hit is kept if an operand has `mem.disp == field` and a
non-stack base (`rsp`/`rbp`/`rip` excluded). Scope windows:
`0x144d11460..0x144d11d00` (subsystem class region/ctor),
`0x144df8240..0x144df8c00` (reset/tick family),
`0x144e04b00..0x144e23000` (subsystem methods),
`0x144e65000..0x144e67000` (retry impl region).

Results: **19,914** raw candidates across `.text`, **212** in the scope
windows, **113** in-scope writes. Every in-scope write is covered by the
validated ledger (**113/113 ok, 0 uncovered**). Each ledger entry is checked
for: pinned exe hash, exact raw bytes, single Capstone instruction of the
expected width, operand 0 is `[base+field]` with non-stack base, the
base-load evidence bytes (e.g. `mov rbx,rcx`, `mov rcx,[rbx+0x3d8]`, getter
call), raw-scan presence (including documented misaligned aliases), and
pdata/unwind info (primary vs chained funclet).

Ledger composition by object:

| base classification | entries | meaning |
|---|---|---|
| `subsystem_this` | 81 | store base register proved to be subsystem `this` |
| `subsystem_this_via_getter` | 2 | base from subsystem getter `0x144e1a2a0` / `0x144df17e0` |
| `save_object` | 22 | base is save object `[subsystem+0x3d8]` or active save from `0x144e09c70` / `[+0x3e0]` |
| `unresolved_other_object` | 8 | same offsets on objects not provably the subsystem |

#### Truth-field writers attributed to the subsystem `this` (verified entries)

| field | writer VA | function / funclet | value written |
|---|---|---|---|
| `+0x1b7` (continue) | `0x144d1160c` | ctor `0x144d11460` | qword `+0x1b0=0` (covers `+0x1b0..+0x1b7`) |
| | `0x144e08b02` | state init/reset `0x144e08ae0` | qword `+0x1b0=0` |
| | `0x144e0c840` | `0x144e0c790` | dword `+0x1b4=0` (covers `+0x1b4..+0x1b7`) |
| | `0x144e0966f` | `DeleteSaveData 0x144e09660` | qword `+0x1b0=0` |
| | `0x144e10750` | `ResetProgressForNewGame 0x144e106f0` (path C) | word `+0x1b6=si` (0) → clears `+0x1b7` |
| | `0x144e107f5` | `ResetProgressForNewGame` (path D) | word `+0x1b6=0x100` → `+0x1b6=0, +0x1b7=1` (**only subsystem setter to 1**) |
| | `0x144e1084b` | `ResetProgressForNewGame` (boundary `0x144e10844`) | byte `+0x1b7=sil` (0) |
| | `0x144e1e476` | `0x144e1e040` retry consume, chained funclet `0x144e1e386` | byte `+0x1b7=0` via getter `r15=0x144e1a2a0(rdi)` |
| `+0x1b5` (block 2) | `0x144d1160c` | ctor | qword `+0x1b0=0` |
| | `0x144e08b02` | `0x144e08ae0` | qword `+0x1b0=0` |
| | `0x144e0c840` | `0x144e0c790` | dword `+0x1b4=0` |
| | `0x144e0966f` | `DeleteSaveData` | qword `+0x1b0=0` |
| | `0x144e10805` | `ResetProgressForNewGame` (path D) | byte `+0x1b5=sil` (0) |
| | `0x144e10866` | `ResetProgressForNewGame` (path E, gate `byte[+0x1b4]!=0`) | word `+0x1b4=0x100` → `+0x1b4=0, +0x1b5=1` (**only subsystem setter to 1**) |
| | `0x144e10d17` | `ResetProgressForNewGame`, chained funclet `0x144e10d07` | word `+0x1b5=si` (0) → clears `+0x1b5`/`+0x1b6` |
| | `0x144df886e` | `0x144df8240` chained funclet `0x144df841a` | byte `+0x1b5=r13b` (0), after `rbx=0x144df17e0(rdi)` getter |
| `+0x1d4` (block 1) | `0x144d11624` | ctor | byte `+0x1d4=0` |
| | `0x144e08b28` | `0x144e08ae0` | byte `+0x1d4=0` |
| | `0x144e0968b` | `DeleteSaveData` | byte `+0x1d4=0` |
| | `0x144e09337` | leaf `0x144e09330` | atomic read-and-clear: returns old byte, sets `+0x1d4=0` |
| | `0x144e0e2a7` | `0x144e0e090` (called only from `0x144e1076e` with `rcx=rdi=this`) | byte `+0x1d4=1` |
| | `0x144e0eaf5` | `0x144e0e970` challenge retry reset (entry gate `byte[+0x3f0]==1`, `byte[+0x419]==0`) | byte `+0x1d4=1` |
| | `0x144e107fe` | `ResetProgressForNewGame` (path D) | byte `+0x1d4=sil` (0) |
| | `0x144e10844` | `ResetProgressForNewGame` (boundary `0x144e10844`) | byte `+0x1d4=sil` (0) |
| | `0x144e133a5` | `StartNewGameWithDifficulty 0x144e13350`, chained funclet `0x144e1338c` | byte `+0x1d4=bpl` (0) |
| `+0x3f0` (challenge) | `0x144d11822` | ctor | byte `+0x3f0=0` |
| | `0x144e134b7` | `0x144e13420`, chained funclet `0x144e13454` | byte `+0x3f0=bpl` where `ebp=movzx dl` at `0x144e13432` (**only subsystem setter in these windows**) |

Notes on the truth fields:
- `+0x1b5` and `+0x1b7` share wide stores: the qword `+0x1b0=0` clears at ctor,
  `0x144e08ae0`, `DeleteSaveData`; the dword `+0x1b4=0` clears at
  `0x144e0c790`; word stores at `0x144e10750`/`0x144e107f5`/`0x144e10866`/
  `0x144e10d17` split the adjacent bytes. The ledger resolves all overlaps
  via `width`.
- The only subsystem writes that set a truth byte nonzero are:
  `0x144e107f5` (sets `+0x1b7=1`), `0x144e10866` (sets `+0x1b5=1`),
  `0x144e0e2a7`/`0x144e0eaf5` (set `+0x1d4=1`), and `0x144e134b7`
  (sets `+0x3f0=dl`). Everything else attributed to the subsystem clears to 0.
- `0x144e0c790` clears subsystem `+0x1c0` (`0x144e0c835`), `+0x1b4..+0x1b7`
  (`0x144e0c840`), `+0x1c8` (`0x144e0c84a`), `+0x1b8` (`0x144e0c855`), and
  calls `0x144e08ae0`; it also stores save objects into `+0x3d8`/`+0x3e0`.
- `0x144e0bd20` leaf clears only `+0x1b0` (dword), `+0x1b4` (byte), `+0x1b6`
  (byte), `+0x1b8` (byte), `+0x1c8` (qword) — it does **not** clear `+0x1b5`,
  `+0x1b7` or `+0x1d4`.
- `0x144e0f840` leaf sets `+0x1b4=1`, `+0x1c8=rax`, `+0x1b0=eax`, `+0x1b6=0`,
  `+0x1b8=0`; it does not touch `+0x1b5/+0x1b7/+0x1d4`.
- `0x144e0f870` success path (`0x144e0f96b`) sets `+0x1b6=1` but leaves
  `+0x1b7` untouched, so it does not by itself trigger `From=Continue?`.
- `0x144e0ffa0` root (`0x144e0ffa0..0x144e10682`) has no retry-byte writes
  (only `+0x41a`/`+0x41c` flags).
- `0x144e0e970` requires `byte[+0x3f0]==1`; it sets subsystem `+0x1d4=1`
  (`0x144e0eaf5`) while its `+0x1b8=cl` write at `0x144e0ea8a` goes through
  `rax=[rbx+0x3d8]` (save object).

#### Save-object writes NOT attributed to the subsystem (corrections)

All of these were previously at risk of being reported as subsystem writers
(the a22/agent-36 writer list did not separate objects). Every store below is
preceded by an explicit save-object base load; the exact load bytes are in
the ledger `base_evidence`.

| primary function (funclets) | store VA | field | base evidence |
|---|---|---|---|
| `0x144e05f80` (`0x144e05f98`, `0x144e0608a`) | `0x144e06046` | `+0x1c8` | `mov rcx,[rbx+0x3d8]` at `0x144e06034`; raw-scan alias `0x144e06045` is misaligned (byte `0x40` belongs to `mov rsi,[rsp+0x40]` at `0x144e06041`) |
| | `0x144e0606c` | `+0x1c0` | `mov rcx,[rbx+0x3d8]` at `0x144e0605f` |
| | `0x144e061f2` | `+0x1d4` | `mov rcx,[rbx+0x3d8]` at `0x144e061eb` |
| | `0x144e06219` | `+0x1b4` | `mov rcx,[rbx+0x3d8]` at `0x144e0620c` |
| `0x144e06510` (funclet `0x144e06618`) | `0x144e066b1` | `+0x1c0` | `mov rcx,[rbx+0x3d8]` at `0x144e066a4` |
| | `0x144e066d7` | `+0x1c8` | `mov rcx,[rbx+0x3d8]` at `0x144e066ca` |
| | `0x144e06789` | `+0x1b4` | `rax = 0x144e09c70(this)` (active save object) at `0x144e06779` |
| | `0x144e0687d` | `+0x1d4` | `mov rcx,[rbx+0x3d8]` at `0x144e06876` |
| `0x144e0f100` | `0x144e0f164` | `+0x1b4` | `rax = 0x144e09c70(this)` at `0x144e0f154` |
| `0x144e0d150` | `0x144e0d1c8` | `+0x1b0` | `rax=[rbx+0x3e0]` at `0x144e0d1a0`, fallback `rax=[rbx+0x3d8]` at `0x144e0d1b8` |
| `0x144e0d530` | `0x144e0d5e8` | `+0x1b8` | `mov rbx,[rcx+0x3d8]` at `0x144e0d53a` |
| `0x144e0e970` | `0x144e0ea8a` | `+0x1b8` | `mov rax,[rbx+0x3d8]` at `0x144e0ea78` |
| `0x144e0f870` (funclets `0x144e0f912`, `0x144e0fcd0`) | `0x144e0fa33`, `0x144e0fa59`, `0x144e0fbcb`, `0x144e0fbf2` | `+0x1c8`, `+0x1c0`, `+0x1d4`, `+0x1b4` | `mov rcx,[rbx+0x3d8]` at `0x144e0fa1f`, `0x144e0fa4c`, `0x144e0fbc4`, `0x144e0fbe5` |
| `0x144e106f0` (`0x144e10844`, `0x144e10d07`) | `0x144e10975`, `0x144e109a9`, `0x144e10b63`, `0x144e10b8a` | `+0x1c8`, `+0x1c0`, `+0x1d4`, `+0x1b4` | `mov rcx,[rdi+0x3d8]` at `0x144e10968`, `0x144e1099c`, `0x144e10b5c`, `0x144e10b7d` |
| | `0x144e1147b` | `+0x1b0` | `mov rax,[rdi+0x3d8]` at `0x144e1146f`; value from `[rsp+0x42]`; raw-scan alias `0x144e1147a` is misaligned (true start `0x144e1147b`) |
| | `0x144e1148e` | `+0x1b4` | `mov rcx,[rdi+0x3d8]` at `0x144e11481` |

`0x144e09c70` (active save object resolver) head: `[rcx+0x3e0]` non-null →
returns that; else `byte[+0x3f0]==0` and `[rcx+0x3d8]!=0` → returns
`[rcx+0x3d8]`; else `0x144e04b30()`.

#### Unresolved same-offset objects (not attributed)

- `0x144df8730`: `mov dword [rdi+0x3f0], r13d` (0) in chained funclet
  `0x144df841a` of primary `0x144df8240`; the actual subsystem is resolved
  later in the same funclet via `call 0x144df17e0; mov rbx,rax`, so the
  `[rdi+0x3f0]` store is on an unresolved outer object (also touches
  `+0x460/+0x634/+0x638/+0x63c`), **not** the subsystem challenge byte.
- `0x144d11930` (pdata `0x144d11930..0x144d11b9f`, `rbx=rcx`): ctor-like init
  writes `0x144d11a84` (`+0x1b0` word `ax`), `0x144d11a91` (`+0x1b4` dword
  `eax`), `0x144d11a97` (`+0x1b8` byte `al`).
- `0x144d11ba0` (pdata `0x144d11ba0..0x144d11e6a`, `rbx=rcx`, `xor ecx,ecx`):
  ctor-like zero init writes `0x144d11cc3` (`+0x1b0` qword), `0x144d11cca`
  (`+0x1b8`), `0x144d11cd1` (`+0x1c0`), `0x144d11cd8` (`+0x1c8`).
- Both sibling constructors write only related fields, touch **no** truth
  field (`+0x1b5/+0x1b7/+0x1d4/+0x3f0`), and are not provably
  `BCS_PlayerProgressSubsystem`. They sit adjacent to the subsystem ctor
  `0x144d11460..0x144d11922` and may be the save object or a sibling class
  using the same offsets; classified `unresolved_other_object`, confidence low.

#### Re-check of the writer list carried in agent-22's report (from agent-36)

| carried address | what the ledger verified | exact anchors |
|---|---|---|
| `0x144e10780+0x144e10844` | both are chained pdata funclets of primary `0x144e106f0` (`ResetProgressForNewGame`) | subsystem writes `0x144e10750/0x144e107f5/0x144e107fe/0x144e10805/0x144e1080c/0x144e10828/0x144e10844/0x144e1084b/0x144e10866/0x144e10ca9/0x144e10cb0`; save-object syncs `0x144e10975/0x144e109a9/0x144e10b63/0x144e10b8a` (NOT subsystem) |
| `0x144e1e476` | inside chained funclet `0x144e1e386` of primary `0x144e1e040`; subsystem `+0x1b7=0` via `r15` from getter `0x144e1a2a0` (`call` at `0x144e1e0c6`, `mov r15,rax` at `0x144e1e0cd`) | `0x144e1e476` |
| `0x144e10d17` | inside chained funclet `0x144e10d07` (chain primary `0x144e10cf1` → `0x144e106f0` family); subsystem word `+0x1b5=si` (0) | `0x144e10d17` |
| `0x144e13420+0x144e13454` | primary `0x144e13420` with chained funclet `0x144e13454..0x144e1353f`; subsystem `+0x3f0=bpl` (`movzx ebp,dl` at `0x144e13432`) in the funclet | `0x144e134b7` |
| `0x144e1338c` | chained funclet `0x144e1338c..0x144e133cf` of primary `0x144e13350` (`StartNewGameWithDifficulty`); subsystem `+0x1b0=ebp(0)` and `+0x1d4=bpl(0)` | `0x144e1339f`, `0x144e133a5` |
| `0x144e09660` | primary `DeleteSaveData 0x144e09660`; subsystem clears `+0x1b0..+0x1b7` (qword), `+0x1b8`, `+0x1c0`, `+0x1c8`, `+0x1d4` | `0x144e0966f/0x144e09676/0x144e0967d/0x144e09684/0x144e0968b` |

### Residual wiring status (F6 / `B_RETRY_OPTION_BYTES`)

- Proven (a22 + this slice): the pure predicate `GetRetryOpenLevelOptions` and
  `ChallengeCheck`, the exact literals, and the static set/clear sites for
  `+0x1b7/+0x1b5/+0x1d4/+0x3f0` on the subsystem `this` vs the save object.
- Not proven here (BLOCKED/PENDING): the live original-game ordering/timing
  that reaches `ResetProgressForNewGame` path D (`+0x1b7=1`) or path E
  (`+0x1b5=1`) during the GameOver retry flow, the runtime value passed to
  the challenge setter `0x144e13420` (argument comes from its caller), and
  any candidate-port wiring for those flows. The candidate's host mirror
  fields `SessionContext::retry_*` and `rec_scoring::get_retry_open_level_options`
  remain as delivered by a22 on this branch base; agent-38 did not edit them.
- Live original runtime capture and PS4 console verification remain
  **BLOCKED** (not attempted in this slice; never claim console PASS).

## Changes

All changes are additive on `agent-38/help-fix12` (based on `bfffe9f8`); no
existing file was modified.

| file | size (B) | sha256 | purpose |
|---|---|---|---|
| `tools/rev/fix12_agent38_retry_open_level_options_emulation.py` | 31,284 | `3ea370d51b7e834fd46b682b2368f9cec0ed0f41109b61697dbd058c065786c2` | deterministic Unicorn emulation probe of `0x144e65a70` + anchors/calls/LEAs/literals/truth-table sweeps |
| `tools/rev/fix12_agent38_progress_subsystem_writers.py` | 49,970 | `c794fb114c9c877d61831d681e356218f361310ef8ee94d550f6789779145eb1` | deterministic `.text` scan + 113-entry validated writer ledger for 10 retry offsets |
| `reports/evidence/fix12/agent38/retry_open_level_options_emulation.json` | 6,667 | `204659cf3012060dfac0e097bfb5bfe283315b3d12c8f4d0d64a363e7e0a43fe` | emulation evidence (anchors, calls, LEAs, literals, 192+1600 rows summary, branch coverage, samples) |
| `reports/evidence/fix12/agent38/retry_open_level_options_emulation_stdout.txt` | 1,265 | `d2609a0d0b5bf61617ff2c9d558d988f742a1d164d9c42fb339e14f916a83fff` | captured run output |
| `reports/evidence/fix12/agent38/progress_subsystem_writers.json` | 165,679 | `1d734c814a8a787f32b7def802a3eb3527de42843337fb0f9bb4ab4a3d02196c` | writer ledger + scan hits + coverage + corrections |
| `reports/evidence/fix12/agent38/progress_subsystem_writers_stdout.txt` | 1,073 | `75568530d62ef6d649957b0900c75e62102b163a269d89297a114a0e2a956685` | captured run output |
| `reports/helpers/fix12-agent-38.md` | this file | — | helper report |

No original game binaries/media are committed; only hex anchor bytes,
addresses and derived JSON/stdout evidence.

## Verification

Environment: Windows host (`C:\dgps4-a38`), Python 3.12.10, Unicorn 2.1.4,
Capstone 5.0.7. All commands run from `C:\dgps4-a38\repo` with
`$env:PYTHONIOENCODING='utf-8'`.

1. **Syntax check**
   - `python -m py_compile tools\rev\fix12_agent38_retry_open_level_options_emulation.py tools\rev\fix12_agent38_progress_subsystem_writers.py`
   - exit 0, no output.

2. **Emulation probe**
   - `python tools\rev\fix12_agent38_retry_open_level_options_emulation.py --out reports\evidence\fix12\agent38`
   - exit 0; stdout (`retry_open_level_options_emulation_stdout.txt`):
     - `exe ... size 151393064 sha256 9c657b78...aa082 pin_ok True`
     - `image_base 0x140000000 size_of_image 0x93de000 sections 8`
     - `anchors 43 failed 0; calls 9 failed 0; leas 2 failed 0; literals_ok True`
     - `literal continue 0x14793e968 'From=Continue?' chars 14`
     - `literal newgame 0x14793e988 'From=NewGame?' chars 13`
     - `pdata impl ('0x144e65a70', '0x144e65be6', '0x1481efe1c')`
     - `pdata challenge ('0x144e0c370', '0x144e0c39b', '0x148175954')`
     - `canonical rows 192 mismatches 0 schema_errors 0 counts {"": 23, "From=Continue?": 20, "From=NewGame?": 149}`
     - `extended rows 1600 mismatches 0 schema_errors 0 counts {"": 215, "From=Continue?": 576, "From=NewGame?": 809}`
     - `branch row coverage: {...}` (all 12 hooks non-zero; listed above)
     - `verdict PASS`
   - JSON checks: `pin_ok true`, `anchors_failed 0`, `calls_failed 0`,
     `leas_failed 0`, `literals_ok true`, `canonical_rows 192`,
     `canonical_mismatches 0`, `canonical_schema_errors 0`, `extended_rows 1600`,
     `extended_mismatches 0`, `extended_schema_errors 0`,
     `branch_hooks_uncovered []`, `demo_hook_semantics_ok true`.
   - Initial run caught one wrong call-check address (`0x144e65afe` vs the real
     `0x144e65aff`) and failed verdict; fixed to the disaggregated bytes and
     re-ran to PASS (recorded here for honesty; final evidence is the PASS run).

3. **Writer ledger**
   - `python tools\rev\fix12_agent38_progress_subsystem_writers.py --out reports\evidence\fix12\agent38`
   - exit 0; stdout (`progress_subsystem_writers_stdout.txt`):
     - `exe ... size 151393064 sha256 9c657b78...aa082 pin_ok True`
     - `scan: total candidates 19914, in-scope 212, in-scope writes 113`
     - `ledger entries 113 ok 113 errors 0`
     - `uncovered in-scope writes: 0 (truth fields: 0)`
     - `truth field 0x1b5: scan_writes 3 ledger_entries 16 uncovered 0`
     - `truth field 0x1b7: scan_writes 2 ledger_entries 16 uncovered 0`
     - `truth field 0x1d4: scan_writes 13 ledger_entries 13 uncovered 0`
     - `truth field 0x3f0: scan_writes 3 ledger_entries 3 uncovered 0`
     - `by base: {"save_object": 22, "subsystem_this": 81, "subsystem_this_via_getter": 2, "unresolved_other_object": 8}`
     - `truth +0x1b5 attributed subsystem writers: 8, non-subsystem: 8`
     - `truth +0x1b7 attributed subsystem writers: 8, non-subsystem: 8`
     - `truth +0x1d4 attributed subsystem writers: 9, non-subsystem: 4`
     - `truth +0x3f0 attributed subsystem writers: 2, non-subsystem: 1`
     - `verdict PASS`
   - Iterative validation caught and fixed: one ledger entry keyed to
     function `0x144e05f80` instead of its store `0x144e061f2`; two misaligned
     raw-scan aliases (`0x144e1147a`→`0x144e1147b`,
     `0x144e06045`→`0x144e06046`); 9 missing in-scope anchors (added and
     classified); and function-primary labels for chained funclets
     (`0x144e1e386`→primary `0x144e1e040`; `0x144df841a`→primary
     `0x144df8240`). Final run: 0 errors, 0 uncovered.

4. **Determinism**
   - Re-ran both tools with `--out ..\work\a38_det`; compared JSON bytes to
     the committed evidence: both `equal True`
     (`204659cf3012060dfac0e097bfb5bfe283315b3d12c8f4d0d64a363e7e0a43fe`,
     `1d734c814a8a787f32b7def802a3eb3527de42843337fb0f9bb4ab4a3d02196c`).
   - The emulation stdout includes a wall-clock `elapsed ...` line, so only
     the JSON is byte-deterministic; the stdout capture is the final PASS run.

5. **Not run / not verified**
   - Host build / ctest: not run in this slice (no source/test changes); a22's
     `198/198` ctest result on `bfffe9f8` is not independently re-verified
     here.
   - Live original runtime capture and PS4 console execution: BLOCKED / not
     attempted.
   - Caller-side semantics of `0x144e13420` (`+0x3f0` setter argument) and the
     live retry flow ordering: not proven by the static ledger; listed as
     residual wiring/open questions.

## Handoff / Next steps

- Owner agent-31: `agent-38/help-fix12` is additive on top of
  `bfffe9f8` (a22 final). Cherry-pick the two tools + evidence + report, or
  take just the evidence/corrections if the owner branch already carries a22.
  No conflicts expected with source/test files.
- Agent-22 / agent-36 / docs owner: apply these corrections to the F6
  write-up:
  - `0x144e65b3d mov ebx,0xc` is a temp-cleanup flag word, not the NewGame
    literal length (keep the truth table; lengths are 13/14).
  - Separate subsystem `this` writes from save-object `[this+0x3d8]` /
    `0x144e09c70()` writes in any writer list (see the two tables above);
    do not cite `0x144e05f80`/`0x144e06510` sync stores as subsystem writes.
  - If citing funclet addresses, note the primary functions:
    `0x144e106f0`, `0x144e1e040`, `0x144e13420`, `0x144e13350`,
    `0x144e09660`, `0x144df8240` (see re-check table).
- Residual F6 / `B_RETRY_OPTION_BYTES`: wire/prove the live GameOver retry
  flow that sets `+0x1b7=1` (ResetProgress path D) and `+0x1b5=1` (path E)
  and the challenge setter's runtime argument; capture original runtime
  traces or PS4 console evidence before marking those PASS. The
  emulator/ledger tools can be re-run against the pinned exe any time and
  are safe to include in CI as deterministic evidence generators.

---

# Round 2 - agent-38 (integrated candidate a43 `1406a37c`): direct C++ vs original-exe conformance for F6

## Round 2 Summary

Base: merged `origin/agent-43/help-fix12` @ `1406a37c` (a2 `cebc9b0f` + a15
`68d3eaf5`, on owner `e2019bb3`) into `agent-38/help-fix12` (merge commit
`423a6a95`; round-1 `798bb3f8` is preserved in history). One new, additive
slice on top: **differential conformance of both shipped C++ copies of
`GetRetryOpenLevelOptions` against the Unicorn-emulated original exe over the
full 192-row canonical grid and 1600-row extended edge grid (1792 rows).**
Result: **PASS - 0 mismatches for the gameplay C++ copy, 0 for the
scoring_ui C++ copy, 0 for the Python model against the original exe bytes.**

## Round 2 Findings

- **Coverage gap found in agent-43's direct C++-vs-exe probe:**
  `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py` maps 14 scoring
  groups (193/193 cases) and its evidence
  `reports/evidence/fix12/agent43/cpp_probe43_results.json` contains neither
  `get_retry_open_level_options` nor `challenge_check` (grep: 0 hits for both).
  Before this slice the F6 C++ code was only checked by 10 committed corpus
  vectors, a 32-row truth table (a22) and the round-1 Python truth table
  emulation - never by running the shipped C++ against the emulated original
  exe over the full grid.
- **Two independent C++ implementations of the F6 contract exist** and both
  had to be checked: `src/gameplay/scoring_recovered.cpp:1425` (used by
  `main_game_session.cpp:580` session policy and the scoring vector runner) and
  `src/scoring_ui/recovered_result_composition.cpp:475` (r17 result UI copy).
  Static inspection shows both use the corrected F6 precedence
  (has_gi/has_subsystem -> `From=NewGame?`; challenge (+0x3f0 & 0xFF)==1 ->
  empty; (+0x1b7 & 0xFF)!=0 -> `From=Continue?`; (+0x1d4|+0x1b5)&0xFF ->
  empty; else `From=NewGame?`); this slice proves it dynamically row-by-row.
- **Result counts (identical for exe emulation, gameplay C++, scoring_ui C++,
  Python model):**
  - canonical 192 rows: `{"": 23, "From=Continue?": 20, "From=NewGame?": 149}`
  - extended 1600 rows: `{"": 215, "From=Continue?": 576, "From=NewGame?": 809}`
  - total 1792 rows, 0 mismatches, 0 parse/schema issues, both harnesses
    returned rc=0 and emitted 1792 records each.
- **Residuals unchanged / BLOCKED (not claimed as PASS):** live original
  runtime capture and PS4 console execution of the GameOver retry flow remain
  BLOCKED; `B_RETRY_OPTION_BYTES` (live writer ordering and runtime values of
  +0x1b7/+0x1b5/+0x3f0) still needs runtime/console evidence. This slice proves
  the recovered C++ function matches the emulated original exe instruction
  stream for all 1792 grid rows, not the live actor wiring.

## Round 2 Changes

New files only (plus one CMake target and this report):
- `tests/scoring_ui/fix12_agent38_retry_ui_harness.cpp` - stdin-driven harness
  exposing `dg::scoring_ui::recovered::get_retry_open_level_options`
  (`<id> <has_gi> <has_sub> <f3f0> <f1b7> <f1d4> <f1b5> <demo>` in,
  `<id>\t<result>` out).
- `tests/scoring_ui/CMakeLists.txt` - additive target
  `dg_fix12_agent38_retry_ui_harness` linking `dg_scoring_ui` + `dg_warnings`.
- `tools/parity/fix12_agent38_retry_cpp_vs_exe.py` - pin-checks the original
  exe (size 151,393,064; sha256 `9c657b78...aa082`), re-emulates
  `0x144e65a70` through the round-1 Unicorn module over the same 192 + 1600
  grid, builds the vectors JSON, runs the gameplay harness
  (`dg_p16_agent5_scoring_conformance --vectors`) and the scoring_ui harness,
  and compares every row's exact output string against the emulated exe.
  Emits `retry_cpp_vs_exe.json` + stdout capture, exits 1 on any mismatch.
- `tests/parity/test_fix12_agent38_retry_cpp_vs_exe.py` - 15 pure-Python tests
  (grid sizes/order/input types, gameplay/UI output parsers incl. malformed and
  duplicate records, row comparison incl. divergence/missing/errored/python
  model mismatch, committed evidence pins, cross-check against round-1
  evidence counts, harness/CMake wiring).
- `reports/evidence/fix12/agent38/retry_cpp_vs_exe.json` and
  `retry_cpp_vs_exe_stdout.txt` - committed evidence from the PASS run.

## Round 2 Verification

Commands run on the merged tree at `423a6a95` + this slice (MinGW g++ via
C:/mingw64/bin/g++.exe, CMake Release, Ninja, `-DDG_BUILD_TESTS=ON`):

1. **Build:** `cmake --build work\a38_r2_build --target
   dg_fix12_agent38_retry_ui_harness dg_p16_agent5_scoring_conformance -j 8`
   -> rc 0; full build of the merged tree earlier in this round: 662/662
   targets, exit 0.
2. **ctest:** `ctest --test-dir work\a38_r2_build --output-on-failure -j 8`
   -> `100% tests passed, 0 tests failed out of 201` (14.36 s).
3. **Differential conformance:**
   `python tools\parity\fix12_agent38_retry_cpp_vs_exe.py --gameplay-harness
   work\a38_r2_build\bin\dg_p16_agent5_scoring_conformance.exe --ui-harness
   work\a38_r2_build\bin\dg_fix12_agent38_retry_ui_harness.exe --out
   reports\evidence\fix12\agent38`
   -> `pin_ok True`; canonical 192 rows (0 mismatch), extended 1600 rows
   (0 mismatch), totals rows 1792 / 0 mismatch; gameplay harness sha256
   `5d1b7b7cfd547aa9b6a6a40c7c51b09ceee96a158561be3ff538057b0f883539`,
   scoring_ui harness sha256
   `12ecff692433fa9a40265b662315660b0c2d6d7ec2a75df334cd7d1eb4ec0642`;
   elapsed emulation 0.43 s, harnesses 0.03 s; `verdict PASS`.
4. **New tests:** `python -m pytest
   tests/parity/test_fix12_agent38_retry_cpp_vs_exe.py -q` -> `15 passed`.
5. **Existing F1-F8 / boundary gates on the merged candidate** (real runs,
   tools/parity from the merged tree):
   - `par03_boundary_audit.py --harness <dg_p16_agent5_scoring_conformance>`
     -> `vectors=171 checks=178 boundary=171/171 pass (0 fail)
     defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`.
   - `par03_independent_exe_audit.py --exe <pinned exe> --candidate-root .
     --data-dir analysis\gameplay\extracted\data` -> `checks=216 passed=216
     failed=0 verdict=PASS` (all 7 groups: exe_identity 5/5, instruction_anchor
     32/32, rodata 31/31, cooked_data 93/93, fresh_data_hash 24/24,
     source_of_truth 10/10, defect_anchor 4/4).
   - `p07_validate.py --exe ...` -> `OVERALL PASS` (476/476 vectors, 111/111
     constants, exe 88/88 fingerprints + 14/14 data checks, sha256
     `9c657b78...aa082`, size 151393064, image_base 0x140000000).
6. **Other test slices on the same merged tree:**
   - `python -m pytest tests\parity\test_fix12_*.py -q` (5 files including the
     new 15-test file) -> `45 passed in 4.39s`.
   - `tests/gameplay/test_p17_agent36_bcs_state_handlers.py` standalone ->
     `8 passed`. Note: an earlier combined `tests/parity tests/gameplay` run on
     the merged `1406a37c` tree hit one failure in
     `P17Agent36BcsStateTest.test_probe_check_regenerates_byte_exact` which did
     not reproduce standalone (8/8 passed); it is unrelated to this slice
     (a36 probe/artifact hashes, untouched here) and is flagged for the owner.
   - `ctest` re-run after adding the harness target ->
     `100% tests passed, 0 tests failed out of 201` (count unchanged; the new
     target is a stdin-driven harness, not a ctest test).
   - Combined `python -m pytest tests\parity tests\gameplay -q` on the merged
     tree -> `4 failed, 888 passed, 21 skipped, 725 subtests passed in 158.71s`.
     The 4 failures are the already-reported p16_agent38 parity-corpus drift
     claimed by agent-36 (`test_p16_agent38_parity.py`: byte-exact replay
     goldens, separate manifest gate, write_corpus byte-exact regeneration;
     `test_p16_agent38_host.py`: fam binding when recovered runtime merged) -
     not introduced by this slice and not touched here. The earlier P17
     agent-36 `--check` failure did not recur in this run.

## Round 2 Handoff / Next steps

- Owner agent-31 / integrator: the new files are additive on top of
  `1406a37c`; the only shared-file edit is one target appended to
  `tests/scoring_ui/CMakeLists.txt` (merge conflict only if another branch edits
  the same tail region). The tool is deterministic (only elapsed-time fields
  differ between runs) and can be added to CI as a fast (<1 s) F6 gate given the
  pinned original exe + built harnesses.
- If the owner's final superset branch (e.g. a2's or a20's combined F1/F2
  candidate) changes either `get_retry_open_level_options` implementation,
  re-run the tool on that build; it takes under a second after build.
- Remaining F6 residual is unchanged: live retry-flow writer ordering and
  runtime values (`B_RETRY_OPTION_BYTES`) need original runtime capture or PS4
  console evidence; do not upgrade those to PASS from this static/emulation
  evidence alone.
