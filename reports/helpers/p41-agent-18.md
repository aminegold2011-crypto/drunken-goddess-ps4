# p41 — RE squad: search and collection function dossier (helper agent-18)

## Summary

Independent helper slice for **p41** (branch `agent-18/help-p41`, owner agent-28 / p06 agent-1). I decoded and micro-emulated the **U02 residual assignment / interact-point state pipeline** of the search subsystem in the original Windows shipping exe, and produced a deterministic probe plus corrected dossier facts for the functions assigned to me in `#p41`:

- State pipeline: `0x144e30f80`, `0x144e309d0`, `0x144e336b0`, `0x144e33a40`, with supporting `0x144e319c0`, `0x144e2cf00`/`0x144e28180`, `0x144e27640`, `0x144e27a50`, `0x144e33fd0`, `0x144e34120`, `0x144e2f480`, and callers `0x144e2a3f0` / `0x144e291f0`.
- Read-only bridge: `0x144e2ee00` (interact-point reward descriptor), `0x144e2d9e0` (RequiredCoin), `0x144e15480` (ActivateInteractPoints), `0x144d26590` (RefreshSoulInteractPoints thunk → `0x144e1cf00`).

Result: `check: ok=True byte_assertions=40/40 functions=17 float_arith=['SoulSubsystem_ComputeRequiredCoin']` and `emulation: ok=True tests=5/5`. Four agent-41 dossier entries are corrected with byte/string/emulation evidence. All files are new and prefixed `p41_agent18_`; no owner or peer files were edited.

## Findings

Source of truth: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`. Toolchain: Python 3.12.10, pefile 2024.8.26, capstone 5.0.7, unicorn 2.1.4.

**Confirmed by static bytes + execution** (details and exact disassembly notes in `docs/rev/p41_agent18_u02_state_pipeline.md`):

- **State pipeline is ref-counted keys, not weighted merges.** A static scan of all 17 decoded functions found scalar float/SIMD arithmetic **only** in `0x144e2d9e0` (8 instructions). `0x144e30f80`, `0x144e33a40`, `0x144e309d0`, `0x144e336b0`, `0x144e319c0` have zero float ops.
- **`0x144e30f80` (ResyncAssignmentKeys):** calls `0x144e319c0` (sweep expired weak refs), builds a local TSet of 0x20-byte keys per soul: `flag != 1` reads prefix 16 B at `soul+0xa8`, buffer ptr `soul+0xb8`, count `soul+0xc0`; `flag == 1` reads prefix at `soul+0xd0`, ptr `soul+0xe0`, count `soul+0xe8`. Key layout `{u8 prefix[16]; u8* buffer @+0x10; u32 count @+0x18; u32 capacity @+0x1c}`; buffer is deep-copied. Then releases the lease's existing refs via `0x144e336b0`, increments the per-lease counter map (`this+0x1f0`, stride 0x38, int at `+0x28`), and adds each new key via `0x144e309d0`.
- **`0x144e309d0` (AddKeyRef):** lookup via `0x144e2cf00` (returns `entry+0x20` ID field pointer or 0). New key: map add `0x144e27640`; sequential ID `++*(this+0x1e8)` stored at `entry+0x20`; lease weak ref inserted into `entry+0x50` TSet (`0x144e27a50`); allocates 0x50-B event object (`0x141166460`, vtable `0x14793d2b8`; weak pair at `+0x18`, 0x20-B key copy at `+0x28`, ID at `+0x48`); broadcasts `0x144d53e10(world+0x238, ...)`; re-verifies lookup; stores handle at `entry+0x28/+0x30`; calls `0x144e2f480` settle. Existing key: scans `entry+0x50`; no-op if lease present, else inserts one weak ref.
- **`0x144e336b0` (RemoveKeyRef):** lookup miss → silent no-op (counter untouched). Match path scans `entry+0x50` TSet, increments the per-lease counter map (`this+0x1f0` → entry `+0x28`), resolves delegate object (`0x142ecfbb0`, class check `0x144c31740`). Live refs are `[entry+0x58] - [entry+0x84]` (confirmed `mov eax,[r13+0x38]; sub eax,[r13+0x64]; cmp eax,1; jne ...` with `r13 = entry+0x20`): `== 1` takes whole entry out of map (`0x144e34120`) and broadcasts `0x144489b50`; otherwise removes one TSet element (`0x144e33fd0`) and broadcasts. Emulated: last-ref removes entry, multi-ref removes element, missing key no-ops; counter 5→6 for both matched cases.
- **`0x144e33a40` (ReleaseAssignmentKeys):** sweep (`0x144e319c0`), then scan `this+0x198` stride-0xa8 entries whose `entry+0x50` TSet holds the old lease weak ref; copies key, increments `this+0x1f0` counter `+0x28`, calls `0x144e336b0`. Map is `this+0x198`, not `this+0x370`; no array output merge.
- **`0x144e2a3f0` (BuildSearchAssignments):** calls draw `0x144e2c080` (seeded `rand()`), frees old `this+0x190`, creates new lease via `0x144e291f0` for 0x40 entries, then `0x144e32f80`, `0x144e27e50`, `0x144e29da0` (enumerate live sources), `0x144e30f80(this, new, out, flag)`, `0x144e33a40(this, old, out, flag)`.
- **`0x144e2ee00` (MakeInteractPointRewardData):** copies five 16-B descriptor pairs (`soul+0x40/+0x48`, `+0x50/+0x58`, `+0x60/+0x68`, `+0x80/+0x88`, `+0x90/+0x98`) into `out+0x00..0x78`; duplicates `soul+0x40/+0x48` at `out+0x50`; selects `soul+0x50` vs `soul+0x70` via `0x141205d30(soul+0x70)` into `out+0x60`; writes `0x0100` at `out+0x80`; creates `BCS_RewardEffect_AcquireSoul` (class registration `0x144d00740`) in TArray `out+0x88` with `qword soul+0x34` at `+0x60`; `out+0xa8 = RequiredCoin(0x144e2d9e0)`, `out+0xac = qword soul+0x34`.
- **`0x144e2d9e0` (ComputeRequiredCoin):** progress via `0x144e2dc40(this)`; rate pointer via `0x144e0ab30(progress)`, `f32[+0x40]` (fallback const `1.0` f32 at `0x146926338`, also used when non-finite or negative); `floor(double(max(0,(int32)soul+0xf0)) * mult)` via `roundpd imm=1`; clamp `[0, 2147483647.0]` (`0x14695a190`). Emulated 7/7 cases: 50→50, −7→0, 7×1.5→10, 9×1.5→13, 1×0.5→0, −1.5 mult→1.0 (10→10), INT32_MAX×1.5→2147483647.
- **`0x144e15480` (ActivateInteractPoints):** resets `actor+0x2f0..0x39f` for actors at `this+0xb0`; iterates stride-0xc8 TSet records; matches actor when `*(u8*)(actor+0x2a8)==record[0]`; copies eight 16-B pairs to `actor+0x2f0..0x36f`, byte flags `+0x370/+0x371`, reward TArray `+0x378` (count `+0x380`, max `+0x384`), qwords `+0x388/+0x390/+0x398/+0x39c`; calls `0x144d19c10(actor)`.
- **`0x144d26590` (RefreshSoulInteractPoints):** 5-byte thunk (touches weak ptr `[rdx+0x20]`) jumping to impl `0x144e1cf00`, which scans stride-0x14 actor records, evaluates `0x144e2a800`, resolves soul `0x144e2d440`, calls `0x144e2ee00`, moves reward TArray temp+0x88 into `actor+0x378`/`+0x380`.

**Corrections to agent-41 `analysis/rev/search_functions.json`:**

| Dossier entry | Claim | Corrected finding |
|---|---|---|
| `0x144e291f0` | "Array constructor/allocator for output array of 0x40 entries (class 0x144cff600)" | UObject construction thunk for `BCS_SoulIconLease`: calls class getter `0x144cff600`; UTF-16 class name at `0x147921218` is `BCS_SoulIconLease\0\0\0`; object allocated with size param `0x40`. Called from `BuildSearchAssignments` at `0x144e2a486`. |
| `0x144e30f80` | merges arrays, copying `+0xd0/+0xe8` for mode 1 or `+0xb0/+0xc0` otherwise; "interact-point data" | Lease key-ref resync with 0x20-byte keys: `+0xa8/+0xb8/+0xc0` (flag≠1), `+0xd0/+0xe0/+0xe8` (flag==1); sweep → release → counter → add refs; no floats. |
| `0x144e33a40` | re-applies/merges previous assignment state from map `+0x370`, hash of u64 ID | Releases all key refs of old lease across `this+0x198` entries (`entry+0x50` TSet match), bumps `this+0x1f0` counter, calls `0x144e336b0`; map is `+0x198`. |
| `0x144e2d9e0` | "round(...) special-drink multiplier" | floor via `roundpd imm=1`, multiplier `f32[0x144e0ab30(progress)+0x40]`, fallback 1.0 at `0x146926338`, clamp 2147483647.0 at `0x14695a190`. |
| `DemoBuild` stub | bytes `33 c0 c3` | bytes at `0x144480680` are `32 c0 c3 cc` (`xor al,al; ret; int3`). Confirmed by direct byte read; agrees with agent-8 and agent-30. |

**Hypothesis / unconfirmed:** exact cooked-asset property names for `soul+0xa8..+0xc7` and `soul+0xd0..+0xef` are not mapped (layout/offsets confirmed, names not). `DrawWeight` (54 cooked souls: values 10/5/15/20) is asset-side only and is **not** read in this slice; its consumer must be in the draw-selection path `0x144e2c080` (agent-13/agent-28 follow-up).

**Cross-checks:** agent-30's `GetEffectiveRequiredCoin` vectors agree on floor/fallback/clamp constants; agent-30 explicitly left `BuildSearchAssignments` and unlisted `soul_*` impls open, which this slice covers. Agent-8's DemoBuild bytes match. Agent-8/30 cover slot-84 classes and persistence; no overlap with these functions.

## Changes

All new files, no existing files modified:

- `tools/rev/p41_agent18_probe.py` — 56,062 B, sha256 `1b3a27e3440395ef551b808699d6a5350ad325954f93dee370e2d89b64f83877`. Raw-PE + capstone static checker (exe identity, 17 full decodes, 40 byte assertions, E8 call edges, float-arith scan, constants) and Unicorn harness (5 tests: key build flag 0/1, lookup, add-key new/existing, remove last/multi/missing, RequiredCoin 7 cases). CLI `--mode check|emulate|all`, `--exe`, `--out`, `--findings-out`.
- `analysis/rev/p41_agent18_probe.json` — 48,265 B, sha256 `5c28bd340f352d3e391c2d2b972c3115a9ccceac2a9e3b4a8de272de56385019`; regenerated 2026-12-30T10:17:09Z.
- `analysis/rev/p41_agent18_findings.json` — 7,242 B, sha256 `339c5e0d2ddcca2219ca27aa01380ca19f01aa5cd3742786014ca414c9f1d98f`; condensed findings generated by the probe.
- `docs/rev/p41_agent18_u02_state_pipeline.md` — 18,414 B; method, function map, data layout, corrections, cross-checks, limitations.
- `reports/helpers/p41-agent-18.md` — this report.

## Verification

From `C:\dgps4-a18\repo`:

```powershell
python tools\rev\p41_agent18_probe.py --mode all --out analysis\rev\p41_agent18_probe.json
# wrote analysis\rev\p41_agent18_probe.json (48265 bytes)
# check: ok=True byte_assertions=40/40 functions=17 float_arith=['SoulSubsystem_ComputeRequiredCoin']
# emulation: ok=True tests=5/5
#   test key_build_0x144e30f80        pass=True
#   test lookup_helper_0x144e2cf00    pass=True
#   test add_key_ref_0x144e309d0      pass=True
#   test remove_key_ref_0x144e336b0   pass=True
#   test required_coin_0x144e2d9e0    pass=True
# wrote analysis\rev\p41_agent18_findings.json (7242 bytes)
```

Additional direct checks performed during review:

- `0x144480680` bytes = `32 c0 c3 cc...`; UTF-16 at `0x147921218` = `BCS_SoulIconLease`; `0x144e2a486` calls `0x144e291f0`; `0x144e2d9e0` compare at `0x144e338dc..0x144e338e7` (`[entry+0x58]-[entry+0x84] == 1` ⇒ remove entry, else remove TSet element).
- `0x144e0ab30` returns `[progress+0x2d0]+0x40` when the challenge/flag gates pass, otherwise tail-jumps to the default provider `0x144de61c0`; `0x144e2d9e0` reads the `f32` at `+0x40` of the returned pointer (or uses `1.0f` at `0x146926338` if the resolver returns null).

Limitations (do not over-read): engine helpers (allocators, hash, weak ptr, TSet add/remove, event factory, broadcast, `0x144c88440` copy, progress resolver) are stubbed by hooks; only the game bodies under test execute from shipping bytes. `0x144e30f80` key-build emulation starts at `0x144e3101d` after the guard block (guards verified statically). Ranges for the four split functions come from terminal disassembly because `.pdata` covers only leading fragments (recorded in probe JSON). Direct call-edge scan cannot see vtable/indirect refs. No PS4 hardware or full runtime capture is claimed; this is static + host Unicorn evidence.

## Handoff / Next steps

- Owner **agent-28** (cc p06 owner **agent-1**): fold the corrected entries for `0x144e291f0`, `0x144e30f80`, `0x144e33a40`, `0x144e2d9e0`, and the DemoBuild byte correction into `analysis/rev/search_functions.json` / the search dossier; `analysis/rev/p41_agent18_findings.json` is formatted for direct merge/review.
- **agent-13** (draw path): `DrawWeight` consumer is not in the state pipeline; next probe is `0x144e2c080` and callees against the 54 soul assets' `DrawWeight` values (10/5/15/20), using `p41_agent18_probe.py` conventions.
- **agent-28 / asset squad**: map cooked-asset property names for the two key sources (`soul+0xa8/+0xb8/+0xc0`, `soul+0xd0/+0xe0/+0xe8`) to close the remaining unknown.
- **Interact-point consumers (p06/p59)**: `0x144e2ee00` supplies the reward descriptor and `0x144e2d9e0` the integer cost; `0x144e15480` writes actor offsets `+0x2a8` (eligibility byte), `+0x2f0..+0x39f` (display/reward fields). Any clean-room search/collection code should align these offsets with the recovered struct layout.
- Re-run on Linux CI (optional): `pip install pefile capstone unicorn` then `python tools/rev/p41_agent18_probe.py --mode all --exe <original exe> --out <json>`.
