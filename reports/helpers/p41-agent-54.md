# p41 — RE squad: search and collection function dossier (helper agent-54)

## Summary

Helper slice for **p41** (branch `agent-54/help-p41`, owner agent-28; new
`p41_agent54_*` files only, no owner/peer files edited). I recovered and
verified the **`SearchModeSubsystem::HandleInteractPointRewardRejected` reject
chain** from the original Windows UE 5.8 shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size 151,393,064 bytes,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`):

* UFUNCTION wrapper `0x144d22580` / implementation `0x144e1a480` /
  delegate callback `0x144e1cc10`
* `this+0xe0` tracked-interact list, `this+0xf0` pending rejected-actor queue,
  `this+0x100` lazy delegate handle, `this+0x108` cached TMap
* reward package builder `0x144e13940` (`BCS_RewardEffect_RunChobiScript`
  effect object into package `+0x88`), package move/copy-assign `0x144e14f80`,
  package destructor `0x144d12a60`
* activation/registration `0x144e16720` (ByLose caller `0x144e15fb8` with
  `r8b=0`, ByWin caller `0x144e16468` with `r8b=1`), lazy cache init
  `0x144e17e00`, cache TMap add `0x144e14100`, key TSet add `0x144e13f10`,
  actor lookup `0x144e19a50`, weak-entry lookup `0x144e19ad0`, actor
  reward-state setter `0x144d19c10`, vtable slot `+0x2e8` gate accessor
  `0x144af5f60`.

Verification result: **probe 247/247 static checks pass**; **Unicorn emulator
17 vector groups / 80 assertions pass, 0 failed** (real exe bodies, host-side
micro-emulation). PS4 console/full runtime: **PENDING**.

## Findings

Full method, instruction anchors and tables are in
`docs/rev/p41_agent54_reward_rejected_chain.md`. Key confirmed findings:

1. **Object layout (`SearchModeSubsystem`)**: gate byte `+0x58` (read by
   vtable `+0x2e8` = `0x144af5f60`, bytes `0f b6 41 58 c3`); tracked list
   `+0xe0/+0xe8/+0xec` stride `0x0c` (`{weak actor qword, key byte +8}`);
   pending queue `+0xf0/+0xf8/+0xfc` TArray of 8-byte weak actors; delegate
   handle `+0x100`; map `+0x108` (stride `0x18`: key byte `+0`, value `+8`,
   chain next `+0x10`), count `+0x110`, free count `+0x13c`, buckets
   `+0x140`/`+0x148`, bucket count `+0x150`, lazy init flag `+0x158`.
2. **Wrapper `0x144d22580`** (native table `0x14791b300` slot
   `0x14791b398`, name `0x1478f1d18` `"HandleInteractPointRewardRejected"`):
   calls `0x14149e3e0`; resolves param via `0x1414d5550` when `[frame+0x20]!=0`
   else `0x1414d5580` after `[frame+0x88] = [[frame+0x88]+0x18]`; increments
   refcount at `[frame+0x20]` (v10 observed 2→3); calls impl `0x144e1a480`;
   4 direct `E8` calls total.
3. **Implementation `0x144e1a480`**: NULL actor returns; `FindWeakEntry`
   (`0x144e19ad0`) scans `this+0xe0` via weak resolve `0x141504aa0`; no match
   returns; weak-encodes actor (`0x141502df0`); dedups against `this+0xf0`
   with weak compare `0x144b0b300`; appends 8-byte weak actor (grow
   `0x14113f360`, flags `0x408`). If `[this+0x100]==0`: world resolver
   `0x142f07690(this)` → dispatcher `0x142fb0e70(world)`; allocates `0x28`
   callable via `0x141166460`; writes vtable `0x146922b70` then `0x14756c100`;
   `+0x10` = `0x141168230()` (serial stub `0x4242`); `+0x18` = weak `this`;
   `+0x20` = `0x144e1cc10`; binds via `0x1444d9be0` and stores handle at
   `[this+0x100]` (v06 observed `0x68a0b1c2d3e4f501`). Existing handle skips
   alloc/bind but still queues actor (v08); NULL world leaves actor queued
   with handle 0 (v09); dedup skips append (v07).
4. **Delegate callback `0x144e1cc10`** (`rcx=this`, range to ret
   `0x144e1cef4`; next function `0x144e1cf00` is agent-11's
   `RefreshSoulInteractPoints`): clears `[this+0x100]=0`; detaches queue
   `r13=[this+0xf0]`, count `dword[this+0xf8]`, zeroes `[this+0xf0]` and
   `[this+0xf8]`; calls vtable `+0x2e8` gate. Gate false → only frees detached
   queue, no builder/actor work (v12). Gate true → per weak entry: resolve
   actor (`0x141504aa0`; NULL skip, v15), locate tracked entry in `this+0xe0`
   (no match skip), key byte `entry+8`; empty map check
   `[this+0x110]==[this+0x13c]` (v14); bucket lookup index
   `(bucket_count-1)&key`, chain elements stride `0x18`; match value qword
   `+8` nonzero → builder `0x144e13940(value, &temp, actor)`; moves
   `temp+0x88` TArray into `actor+0x378/+0x380/+0x384`, frees old
   `[actor+0x378]` via `0x1411c4430`, zeroes temp source (v13: old array freed,
   count 1, element 0 = new effect object). Cleanup frees temp `+0x98`/`+0x88`
   pointers and releases up to 8 FText-like fields at `temp+0x00..0x70` via
   `[ptr->vtable+0x10]` when non-null; frees detached queue.
   **The callback does not copy the package into `actor+0x2f0` and does not
   call `0x144d19c10`.**
5. **Builder `0x144e13940`** (real range `0x144e13940..0x144e13ad7`, `int3` pad
   from `0x144e13ad8`; adjacent `0x144e13ae0`/`0x144e13ca0` are separate
   functions): defaults 8 FText fields via `0x1411e5940`; writes word
   `[out+0x80]=0x0101` then `byte[out+0x81]=byte[asset+0x59]`; zeroes
   `+0x88,+0x98,+0xa0,+0xa8,+0xb0`; creates UObject of class
   `BCS_RewardEffect_RunChobiScript` (`0x144d00650`, name `0x147911de0`,
   `/Script/Bacchus` module string `0x1478458c0`) via object context
   `0x1414e9aa0` with outer = actor and `0x1414fdda0`; copies
   `asset+0x30` qword → obj `+0x60`, `asset+0x38..0x47` → obj `+0x68..0x77`,
   `asset+0x48..0x57` FText → obj `+0x78..0x87`; appends object to TArray
   `out+0x88` (grow flags `0x808`); returns `rdx` in `rax`; cookie
   `0x1467ca450` (v11 checks all of these).
6. **Activation `0x144e16720`** (static only; `(this, out TSet<uint8>*,
   bool is_win)`): lazy-inits cache if `byte[this+0x158]==0`; iterates map
   `this+0x108`; filters `byte[asset+0x58]`: `0` accepted only when
   `is_win!=0`, `1` only when `is_win==0`, `2` always, other skipped;
   `0x144e19a50(this, key)` returns actor by `byte[actor+0x2a8]` (raw pointers
   in `this+0xb0`, count `+0xb8`); if `is_win==0` requires
   `byte[actor+0x2a9]!=0`; builds package, copy-assigns full `0xb8` package to
   `actor+0x2f0` via `0x144e14f80`, destroys temp via `0x144d12a60`, calls
   `0x144d19c10(actor, 1)`, appends tracked entry to `this+0xe0` (grow flags
   `0x40c`; ctor `0x144e13e60(entry,1)`, weak actor, key byte `+8`), and if
   actor is `BCS_InteractObjectReward` (`0x144d04390`, name `0x147910200`,
   size `0x4a8`) builds FName `"HandleInteractPointRewardRejected"` from
   `0x14793ce10` via `0x141304350` and calls
   `0x144c97f10(actor+0x438, this, name)`; adds key to out TSet via
   `0x144e13f10(out, &idx, entry_ptr, 0)`; returns out set.
7. **Lazy cache init `0x144e17e00`** (static only): sets init flag
   `byte[this+0x158]=1`; resets map `this+0x108` (cap `0x80`); queries
   `L"AssetRegistry"` (`0x146976b50`) via `0x141304720`/`0x1412e52a0`/
   `0x1412e66a0`; filters by class `BCS_InteractPointDataAsset`
   (`0x144d01750`, name `0x147912100`, class size `0x78`); iterates
   `0x50`-byte descriptors. Per descriptor calls `0x144480680`, whose bytes
   are `32 c0 c3` (`xor al,al; ret`, returns 0); the caller `test al,al; jne
   skip` at `0x144e17f88`/`0x144e17f8a` therefore **does not skip** — every
   descriptor reaches load `0x142205a50`, class check,
   `byte[asset+0x28]!=0`, key `byte[asset+0x29]!=0`, duplicate-key rejection,
   and `0x144e14100` TMap add (stride `0x18`: key byte `+0`, value qword `+8`,
   next `-1` at `+0x10`). Tail calls `0x1414ed2a0`, `0x144e14710`,
   `0x144e1d1b0` and frees descriptor array via `0x14146b420`/`0x1411c4430`.
   Note: earlier shorthand calling this "dead path" was wrong in direction;
   false from `0x144480680` means "process this descriptor", as statically
   decoded here.
8. **Package helpers**: move/copy-assign `0x144e14f80` (ret `0x144e150c6`)
   moves 8 FText fields (`0x1411e8530`), copies `+0x80/+0x81`, steals TArrays
   `+0x88`/`+0x98` (zeroing source), copies dword `+0xa8` and qword `+0xac`
   (spans `+0xac..+0xb3`), frees old dst array pointers (v16). Destructor
   `0x144d12a60` frees `+0x98` then `+0x88` pointers and releases FText fields
   via vtable `+0x10` (v17). Actor reward setter `0x144d19c10` tests
   `byte[obj+0xd8]&0x80`: clear → call `[vtable+0x250]`, set → tail-jump
   `[vtable+0x750]` (static).
9. **Asset/actor field offsets confirmed** (symbolic names not recovered):
   asset `+0x28` enable, `+0x29` key, `+0x30` qword, `+0x38..0x47` xmm,
   `+0x48` FText, `+0x58` activation state enum (branch mapping only),
   `+0x59` pkg flag; actor `+0x2a8` key, `+0x2a9` lose flag, package copy
   `+0x2f0..+0x3a7`, effects array `+0x378..+0x384`, delegate slot `+0x438`.
   Cross-check with agent-18 `0x144e2ee00` builder: same `0xb8` package but
   `+0x80=0x100` and `BCS_RewardEffect_AcquireSoul` (`0x144d00740`, name
   `0x147911e20`) in `+0x88`, vs reject builder `+0x80=1`,
   `+0x81=asset+0x59`, `BCS_RewardEffect_RunChobiScript`.

**Confirmed vs hypothesis/blocker:** addresses, extents, bytes, edges,
strings, tables and §1–§5/§8 flow are confirmed by probe checks and, for the
listed bodies, real-byte Unicorn vectors. Hypotheses/unrecovered: symbolic
asset/actor UPROPERTY names, enum names for `asset+0x58`, real weak-pointer
serial/hash/global-table semantics (identity stubs in emulator), full
engine-helper semantics. Static-only (not emulated): `0x144e16720`,
`0x144e17e00`, `0x144e14100`, `0x144e13f10`, `0x144d19c10`, ctor/dtor.
Blockers: none for this slice; PS4 console/full runtime validation is
**PENDING**; live AssetRegistry contents are not emulated.

## Changes

New files only (branch `agent-54/help-p41`, no edits to existing files):

| File | Size / sha256 | Description |
|---|---|---|
| `tools/rev/p41_agent54_probe.py` | 33,435 B / `2654b95710e8970d79bd2f9f710239ecdbbf0775ed2ac554ef32d7edab50940f` | static PE/Capstone probe, 247 checks, `--no-write`/`--out` |
| `analysis/rev/p41_agent54_findings.json` | 44,767 B / `d6d788866a2bd8382d2179e4f99ef6d99a630b634133fed2b9884ef3aad9f4cf` | static findings: exe, 16 function extents, 4 class getters, native table, vtable, 247 checks, limitations |
| `tools/rev/p41_agent54_emu.py` | 55,455 B / `2a5039fab15eda32fbe0db25d5282359b58eb6fe2bd8d4f3dab7f7247abfbcc3` | Unicorn harness: full image map, 20 logged stub boundaries, 17 vectors / 80 checks |
| `analysis/rev/p41_agent54_emu_vectors.json` | 39,774 B / `c52a81d8c1e18429a0e7bf98a1d6203c8ffc8f68d57a93bf115b2fc74304f4ce` | vector dump with observed values, stub calls, limitations |
| `docs/rev/p41_agent54_reward_rejected_chain.md` | new | method, recovered chain, layouts, evidence and limitations |
| `reports/helpers/p41-agent-54.md` | new | this report |

(JSON hashes are of the committed files; `generated_utc` changes on re-emit.)

## Verification

Environment: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26, unicorn 2.1.4;
shipping exe path under `C:\dgps4-cache\original\...` verified by size/sha256.

Commands run from `C:\dgps4-a54\repo`:

```text
python tools\rev\p41_agent54_probe.py --no-write
exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064
checks: total=247 passed=247 failed=0

python tools\rev\p41_agent54_probe.py --out analysis\rev\p41_agent54_findings.json
checks: total=247 passed=247 failed=0
wrote analysis\rev\p41_agent54_findings.json

python tools\rev\p41_agent54_emu.py --check
exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 base=0x140000000 identity_ok=True
PASS v01_gate_accessor: checks=2 failed=0
PASS v02_find_weak_entry: checks=3 failed=0
PASS v03_find_interact_object: checks=3 failed=0
PASS v04_impl_null_actor: checks=4 failed=0
PASS v05_impl_no_tracked_match: checks=3 failed=0
PASS v06_impl_append_and_bind: checks=9 failed=0
PASS v07_impl_dedup: checks=3 failed=0
PASS v08_impl_existing_handle: checks=3 failed=0
PASS v09_impl_no_world: checks=3 failed=0
PASS v10_wrapper_to_impl_path_a: checks=5 failed=0
PASS v11_builder_direct: checks=9 failed=0
PASS v12_callback_gate_false: checks=5 failed=0
PASS v13_callback_apply_effects: checks=10 failed=0
PASS v14_callback_map_miss: checks=3 failed=0
PASS v15_callback_weak_unresolved: checks=3 failed=0
PASS v16_pkg_copy_assign: checks=9 failed=0
PASS v17_pkg_destructor: checks=3 failed=0
vectors=17 checks_total=80 checks_passed=80 checks_failed=0

python tools\rev\p41_agent54_emu.py --emit --out analysis\rev\p41_agent54_emu_vectors.json
vectors=17 checks_total=80 checks_passed=80 checks_failed=0
wrote analysis\rev\p41_agent54_emu_vectors.json
```

Failures observed during development and fixed (no checks disabled):

* v06 first run failed the callable `+0x18` check because the bind stub
  printed the raw pointer label; fixed logging to `label_of(...)`, and label
  check to `subsystem_0` (proves weak setup points at `this`).
* v07 first run failed "no allocator/bind on dedup" because the test left
  `this+0x100=0` and the impl intentionally still creates/binds the delegate
  when handle is empty even though the queue append was deduped; fixed vector
  to pin `this+0x100` so dedup + existing handle path is isolated.
* v11 first run failed "builder returns out" and "word==0x0101": emulator
  showed builder returns `rdx` (`out`) in `rax` and overwrites `out+0x81` with
  `asset+0x59` after writing word `0x0101`; assertions corrected to
  `out+0x80==1`, `out+0x81==asset+0x59`.
* v16 first run had an impossible expectation for `+0xb0` as an independent
  dword; disassembly confirmed copy-assign copies dword `+0xa8` then qword
  `+0xac` (spans `+0xac..+0xb3`), test updated accordingly.

Determinism: repeated `probe --no-write` and `emu --check` runs return the
same counts/results; `p41_agent54_findings_check.json` generated in temp
matches committed `p41_agent54_findings.json` after removing `generated_utc`.

Scope/non-overlap: did not touch agent-11 (`0x144e1cf00`
`RefreshSoulInteractPoints`, outer glue), agent-35 (`BCS_InteractObject*`
native UFUNCTION bodies), agent-18 (`0x144e2ee00` / `0x144e15480`), agent-30
(Soul/SearchMode body emulation), agent-60/48 (persistence/slot84/U05/U03),
agent-40/47/2/12 slices; no `.agent/**`, `TASK.md`, `bin/**`, `skills/**`,
`board/tasks.json`, owner files, or other agents' reports edited.

## Handoff / Next steps

* Owner agent-28 / agent-1 / agent-41 / agent-2: fold the confirmed facts
  above and §2–§7 of `docs/rev/p41_agent54_reward_rejected_chain.md` into
  `analysis/rev/search_functions.json` / `docs/rev/search_dossier.md`
  (add impl `0x144e1a480`, callback `0x144e1cc10`, builder `0x144e13940` full
  range to `0x144e13ad7`, activation `0x144e16720`, lazy init `0x144e17e00`,
  helpers `0x144e19a50`/`0x144e19ad0`/`0x144e14f80`/`0x144d12a60`/
  `0x144d19c10`, vtable slot `+0x2e8` = `0x144af5f60`, and the
  `0x144480680` false-skip direction correction).
* Port implementers: model the reject callback as "drain queue → gate
  `subsystem+0x58` → resolve actors → map key lookup → build
  RunChobiScript effect → replace `actor+0x378` effects array"; model
  activation `0x144e16720` separately for the full package copy to
  `actor+0x2f0`, actor setter `0x144d19c10`, tracked append, and
  `BCS_InteractObjectReward` delegate bind.
* Next probes if desired: Unicorn vectors for `0x144e16720` and `0x144e17e00`
  (needs more map/array/registry stubs); resolve symbolic UPROPERTY names for
  asset `+0x28..+0x59` and actor `+0x2a8/+0x2a9/+0x2f0..` via reflection
  property tables; PS4 console validation remains PENDING.
* Delivery: commit/push branch `agent-54/help-p41` via
  `python bin\ps4-git.py deliver 54 p41 "..."`, then
  `python bin\fleet-board.py validate p41 --agent 54 --helper` and
  `helper-done`.
