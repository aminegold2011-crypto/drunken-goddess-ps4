# fix04 helper agent-26 — Wait / Jump / Random original-exe evidence and WIP review

Independent probe for the P02C-05 (Wait), P02C-06 (Jump), and P02C-07
(Random / Condition_Random) rows of `verify_par02_c_vm_original_vs_port.py`,
plus review of the owner's `agent-24/fix04` work-in-progress snapshots.

- Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size 151393064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Tooling: Python 3.12 + `capstone` 5.0.9 + `pefile` 2026.8.26 (pip)
- Reproduce: `python reports/evidence/fix04/agent26/probe_wait_jump_random.py --json reports/evidence/fix04/agent26/probe_result.json`
  → **SUMMARY checks=23 pass=23 fail=0** (result in `probe_result.json`).

Nothing here is copied from the game except short instruction hex/mnemonics used
as evidence; no game binaries are committed.

## P02C-05 — CBS_Command_Wait `0x14448f1f0` → `wait_helper` `0x144486710`

`0x14448f1f0` (24 B) bytes
`4883ec28f30f108980000000e80f75ffffb0014883c428c3`:

```
14448f1f0 sub rsp, 0x28
14448f1f4 movss xmm1, dword ptr [rcx + 0x80]   ; float32 Seconds (+0x80)
14448f1fc call 0x144486710                      ; wait_helper(cmd, xmm1)
14448f201 mov al, 1
14448f203 add rsp, 0x28
14448f207 ret
```

`wait_helper(rcx=cmd, xmm1=float delay)` at `0x144486710` (623 B):

| VA | Evidence |
| --- | --- |
| `0x14448672a` | `call 0x144486310` (cmd_init: clears transient fields incl. wait flag) |
| `0x144486733` | `mov byte ptr [rbx + 0x4d], 1` (wait flag) |
| `0x144486737` | `call 0x141504aa0` (resolve weak context from `cmd+0x30`) |
| `0x144486744` | `cmp byte ptr [rax + 0x135], 0` → `0x14448674d xorps xmm6, xmm6` (ctx aborting forces delay 0) |
| `0x144486750-75e` | `mov rax, [rbx]; mov rcx, rbx; call qword ptr [rax + 0x170]` (cmd vtable slot 0x170 returns timer/world manager) |
| `0x1444867a2-7ea` | manager path: `comiss xmm6, xmm7(0); ja` → `0x144485d00` (delayed, `lea r9` callback `0x144486980` at `0x1444867a5`, call at `0x1444867ea`), else `0x144485fc0` (call at `0x1444867bc`); handle stored `cmd+0x50` at `0x1444867c4` |
| `0x1444867f4-8b8` | manager-null path: `maxss xmm6, xmm7` (`0x144486820`), `mov ecx, 0x28` (`0x144486811`) + `call 0x141166460` (`0x144486827`), closure callback `0x144486cf0` stored at `[rdi+0x20]` (`0x144486890-897`), `call 0x141161720` (`0x1444868ab`), handle moved to `cmd+0x58` (`0x1444868b8`) |

Async callback `0x144486980`: rejects when `[cmd+0x4c] != 0`, weak ctx
null, `[ctx+0x114] != [cmd+0x40]` (generation), `[ctx+0x118] != [cmd+0x44]`
(sequence), `[ctx+0xc8] != cmd` (current command), or state byte
`[ctx+0x110]` not in `{1,2}`; on success sets `[cmd+0x4c] = 1` and tail-jumps
`0x14448a680` (resume). `0x1444869f0` is a thin `xorps xmm1,xmm1; jmp
0x144486710` wrapper (Wait(0)).

Implications for the port:
- `RuntimeCommand::wait_seconds` must be float32 (native field +0x80 is a
  4-byte float). Counterexample from probe: JSON `Seconds=0.1` stores
  `0.10000000149011612` (bits `0x3dcccccd`) in float32 vs
  `0.10000000000000001` as double; `16777217.0` rounds to `16777216.0f`.
- `wait_helper` must exist as a modeled helper: wait flag set, abort
  (`ctx+0x135`) forces delay 0, timer-manager vs null-manager branch, callback
  registration and handle slot, and the callback's gen/seq/current/state
  resumption gate.

### Review status (owner snapshots 05:16Z / 05:22Z)
- `recovered_vm.hpp`: `float wait_seconds = 0.0f;` plus
  `wait_delay_seconds`, `wait_aborted`, `wait_timer_allocated`,
  `wait_callback_registered`; `exec_wait` calls `wait_helper(cmd, seconds)`.
- `recovered_vm.cpp` `wait_helper` comments/values match the table above
  (cmd vtable slot 0x170, manager path callbacks/handles, null-manager
  `maxss` then 0x28 allocation with callback `0x144486cf0` at +0x20).
- Age35 verifier bug (historical, fixed by owner in 05:16Z verifier): line
  ~531 tested `if orig_wait_ok and (not port_wait_double or not
  port_wait_helper_modeled)` where `port_wait_double` meant *presence of the
  old double declaration*, so a fixed port (`double=False`, `helper=True`)
  always tripped MISMATCH. The current verifier checks float `wait_seconds`,
  all four fields, `exec_wait` -> `wait_helper` body tokens and reference
  tokens.
- Residual limitation (non-blocking, disclosed): the host has no timer-manager
  object, so the `wait_timer_manager_available` arm only sets
  `wait_callback_registered` (the `if/else` bodies are comments); the actual
  manager/timer scheduling (`0x144485d00`, `0x144485fc0`, `0x141161720`) is
  abstracted. The verifier PASS text says `wait_helper models
  cmd_init/flag/abort-zero/manager+fallback`; that is fair for the branch
  structure/flags but should stay disclosed as a host abstraction.

## P02C-06 — CBS_Command_Jump `0x14448e4d0` → `jump_register` `0x14448aa80`

`0x14448e4d0` (42 B):

```
14448e4d0 push rbx / sub rsp,0x20 / mov rbx,rcx
14448e4d9 add rcx, 0x30
14448e4dd call 0x141504aa0        ; weak context from cmd+0x30
14448e4e2 test rax, rax ; je 0x14448e4f2
14448e4e7 mov rdx, rbx ; mov rcx, rax
14448e4ed call 0x14448aa80        ; jump_register(ctx, cmd)
14448e4f2 xor al, al              ; always returns 0 -> pump runs post_exec
```

`jump_register(rcx=ctx, rdx=cmd)` at `0x14448aa80` (115 B) writes
`ctx+0xb8 = cmd` **only** when all guards hold:
1. `cmd != 0` and `[ctx+0xc8] == cmd` (current command),
2. `[ctx+0x114] == [cmd+0x40]` (generation),
3. state byte `[ctx+0x110]` is not 3 (aborting) and not 4 (stopped),
4. `[ctx+0x118] == [cmd+0x44]` (dispatch sequence).
It does not clear `ctx+0xb8` when a guard fails.

`0x14448e7a0` is **not** a function start: it is not a `.pdata` BeginAddress;
the enclosing runtime function starts at `0x14448e6fa` inside Random
`0x14448e6b0..0x14448ea24` (first instruction at `0x14448e7a0` is
`mov r8d, eax` in the weight-cache loop).

`jump_handler` `0x144488c50` (3144 B) entry markers:
`0x144488c73 mov r15, [rcx+0xb8]`; `0x144488c8d mov qword ptr [rcx+0xb8], 0`;
`0x144488ca1 cmp [rcx+0x114], edx`; `0x144488cb4/cbc cmp al,3 / cmp al,4`;
`0x144488cd6/ce8` global table `0x14891bb08` / `0x14891bb00`. Per the
recovered dossier (Ghidra `decomp_vm/vm_main.c`, FUN_144488c50) it then
relocates frames from the registered command object: walks the target command
chain (`cmd+0x20`), derives root via FName `SubCommands` `0x147560120`, checks
`bBackward` (`cmd+0x98`), increments nesting counter `ctx+0x128` against a
configured limit, calls `0x144489c70` frame push (`0x30`-byte frames) and
compacts callback arrays via `0x144488630`.

### Review status (owner snapshots 05:16Z / 05:22Z)
- **Correction to my earlier chat note:** the C++ `jump_register` already
  contained the state 3/4 guard (`state_ == VmState::Aborting || state_ ==
  VmState::Stopped`) plus current-command, generation and sequence guards in
  both snapshots (lines ~489-492 of `work/port24` and `work/port25` copies).
  My 05:11Z claim that it was missing was wrong and is retracted; only the
  Python reference had been checked at that moment, not the C++ body.
- `execute_command` calls `(void)jump_register(cmd); return false;` and the
  bad `0x14448e7a0` comment is removed.
- 05:22Z snapshot extracts the TargetPath/execution_order resolution out of
  `jump_handler` into `RecoveredVm::relocate_jump_target`; `jump_handler`
  clears `jump_target_`, validates generation/state and calls
  `relocate_jump_target(cmd)`. The verifier was updated accordingly (checks
  `jump_handler` for `return relocate_jump_target(cmd);` and the resolver for
  `property("TargetPath")`, `script->execution_order`, `frames_.emplace_back`,
  `state_ = VmState::Active;`).
- Residual limitation (non-blocking, disclosed): the decoded library has no
  cooked FName command table, so `relocate_jump_target` is a documented host
  abstraction (`TargetPath {Section,Index}` -> `execution_order` export ->
  root frame relocation), not a byte-faithful reimplementation of the 3144-byte
  `0x144488c50`. The P02C-06 PASS text discloses this; an explicit NOTE row
  (e.g. `P02C-06b`) would be more visible than prose inside PASS.

## P02C-07 — CBS_Command_Random `0x14448e6b0` and CBS_Condition_Random `0x14448f6a0`

`Random` `0x14448e6b0` (884 B) exact order (addresses verified by probe):

1. `0x14448e6cd` count = `[cmd+0x88]`; negative count exits before `rand`
   (`js 0x14448ea1b`). `0x14448e74b` candidates pointer `[cmd+0x80]`.
2. `0x14448e770-0x14448e7e6` weight-cache loop: per candidate pointer,
   `movss xmm6,[rax+0x80]` or `movaps xmm6,xmm9` (0.0f) when null; stores the
   float32 weight into a cached weight array; for `weight > 0.0f`
   (`comiss xmm6,xmm9; jbe skip`) it converts to double and calls `_finite`
   (IAT `0x1468f2910` at `0x14448e7d2`; return value unused here).
3. **`0x14448e7e8 call qword ptr [0x1468f2e28]` = `rand()` — always called
   once for every candidate count >= 0, BEFORE validation/summing.**
4. `0x14448e7fc and eax, 0x7fff`; `0x14448e818-821 movd/cvtdq2ps/mulss xmm10,
   [rip+0x24c448a → 0x146952cb4 = 0x38000100]` (float32 scale
   `3.0518509447574615e-05f`).
5. `0x14448e82a test ebp,ebp; jle 0x14448e9a3` → fail (count <= 0; `rand`
   already consumed).
6. `0x14448e835-0x14448e85f` sum loop over cached weights: skip
   `weight <= 0` or NaN (`comiss xmm0,xmm9; jbe`), convert to double, call
   `_finite` (`0x14448e845`), skip non-finite (`test eax,eax; je`), then
   `addsd xmm8,xmm6` (`0x14448e84f`, total in double) and
   `mov r14d,ebx` (`0x14448e854`, last positive finite index).
7. `0x14448e861 comisd xmm8,xmm7(0); jbe 0x14448e99e` → fail when total <= 0;
   `0x14448e86c cmp r14d,-1; je fail` → fail when no positive finite weight.
8. `0x14448e879 minss xmm10,[0x146926338 = 1.0f]`; `0x14448e882 maxss xmm10,
   xmm9(0.0f)`; `0x14448e887 cvtss2sd xmm10,xmm10`; `0x14448e88c mulsd xmm10,
   xmm8` → threshold = double(roll_float32) * total_double.
9. `0x14448e895-0x14448e8c2` selection loop: same positive+finite filter and
   `_finite` (`0x14448e8a5`), `addsd xmm7,xmm6`, `comisd xmm7,xmm10;
   ja 0x14448e8c7` → first index with **strict** cumulative > threshold;
   otherwise `0x14448e8c4 mov ebx,r14d` (fallback to last positive finite).
10. Fail path `js`/`jge`/null chosen candidate → `0x14448e99e` (`xor bl,bl`).
    Success: reset+append `SelectedCandidate` (`cmd+0x90`, `0x14448e8f3`),
    `lea r8, [rip+...]` FName `0x14755f980` at `0x14448e974`, `call
    0x144486e60` frame_push at `0x14448e990`, `mov bl,1` at `0x14448e99a`.

`CBS_Condition_Random` `0x14448f6a0` (67 B):
- `0x14448f6a9 call [0x1468f2e28]` = `rand()` (first),
  `0x14448f6bf and eax,0x7fff`, `0x14448f6c4-6cf movd/cvtdq2ps/mulss xmm2,
  [0x146952cb4]` (float32 scale),
- `0x14448f6af movss xmm1,[rbx+0x38]` (float32 Probability),
  `0x14448f6b7 minss xmm1,[0x146926338 = 1.0f]`,
  `0x14448f6c8 maxss xmm1,xmm0(0.0f)`,
- `0x14448f6d7 comiss xmm1,xmm2; 0x14448f6da seta al` → **strict
  `probability > roll`**, false on equality and unordered/NaN.
- Ctor `0x14448f660`: `0x14448f680 mov dword ptr [rbx+0x38], 0x3f000000`
  (default Probability 0.5f).

Counterexamples computed by the probe (`probe_result.json`):
- `r=32767`: native float32 roll = `1.0` (`0x3f800000`); old double model =
  `0.99999999906867743`.
- weights `[1.0, float32(1e-10)=1.000000013351432e-10]`, `r=32767`: native
  picks index **1** (cumulative never strictly exceeds threshold=total →
  last-positive fallback); old double-roll model picks index **0**.
- `prob=1.0, r=32767` → **false**; `prob=0.5, r=16384` (roll
  `0.5000152587890625`) → **false**; `prob=0.6, r=16384` → true;
  `prob=0.5, r=16383` → true; NaN→minss 1.0→false; -inf→0→false; +inf→1.0,
  r=0 → true.
- **RNG consumption ordering counterexample:** stateful `rand_source` sequence
  `[32767, 0]`; an all-zero-weight `Random` command (or empty Candidates)
  returns 0 in native but still consumes `32767`; a following
  `Condition_Random(Probability=1.0)` then sees `0` → **true**. A port that
  validates `total`/`last_positive` before calling `rand()` consumes nothing
  on the failed Random and lets the condition see `32767` → roll 1.0 →
  **false**.

### Review status (owner snapshots)
- Filters, float32 roll, strict cumulative `>` and last-positive fallback,
  null candidate = weight 0, no hard error for missing candidate: match the
  probe facts in both snapshots.
- **Ordering bug found in the 05:16Z snapshot (port24) and verified fixed in
  the 05:22Z snapshot (port25):**
  - port24 `exec_random` and reference `_exec_random` validated
    `total`/`last_positive` and returned early *before* calling `rand`. I
    appended an independent counterexample test
    (`event_recovered_vm_agent26.random_failed_consumes_rand_order`) to the
    port24 build worktree: `CHECK_EQ(vm.commands()[2].export_index, 10)` failed
    `11 != 10` and `CHECK(seq.empty())` failed, and the Python repro ended with
    `rand_left [0]`, events entering export 5 (Else) instead of 4 (Then).
  - port25 calls `rand_roll_unit(config_)` right after the weight loop and
    before `total`/`last_positive` validation in `exec_random`, and
    `_exec_random` calls `self._rand_roll()` after building `weights` and
    before the sum/validation loop. Owner added C++
    `event_recovered_vm_agent29.random_rng_consumption_order` and Python
    `TestReferenceVMFix04Regressions.test_random_rand_consumed_before_validation`.
    My independent Python repro on port25 consumes both draws and enters export
    4 with `rand_left []`.
- Verifier: the age35 P02C-07 check compared two hardcoded Python roll models
  (`orig_pick != port_pick`, statically 1 != 0). The 05:16Z/05:22Z verifier
  replaces that with source checks (float32 roll helper, callable
  `rand_source`, no `config_.rng_int`, finite+>0 filter, strict cumulative `>`,
  last-positive fallback) and, in 05:22Z, a source-order check
  (`rand_roll_unit` after `weights.push_back(weight)` and before the validation
  `if`, reference `roll = self._rand_roll()` likewise). It is a text-order
  check, not a behavioral probe, but it does catch the regression I found.

## Snapshot verification ledger (owner branch `agent-24/fix04`, unpushed at 05:26Z)

All snapshots were pulled from `agent-24`'s repo via tar over SSH; `work/` is
outside git and no game content is stored.

| Snapshot | Files (sha256 prefix) | Results |
| --- | --- | --- |
| port24 (05:16Z) | vm cpp `ce48030c`, hpp `3fe89759`, ref `2cd9e592`, verifier `d749d751`, dossier `f3a16376`, vectors `363627e9`, inputs `281e3f16`, vm_recovered_vectors.py `38774075` | owner verifier `--port-root work\port24`: **PASS 13 / MISMATCH 0 / NOTE 1, exit 0**; C++ `--filter=recovered` 43 tests 0 failed; Python `test_eventscript_vm_recovered` 15 OK; my extra ordering test FAILED (bug above). |
| port25 (05:22Z) | vm cpp `a01a4677` (49456 B), hpp `cc291c9a`, ref `746c9894` (32155 B), verifier `5989155d` (54333 B), dossier `3c1541bb` (2512820 B), md `3355bcab` (219470 B), vectors `4669c708` (1032978 B), inputs `15983c4e`, vm_recovered_vectors.py `792df50d` | owner verifier `--port-root work\port25`: **PASS 12 / MISMATCH 1 / NOTE 1, exit 1** — only MISMATCH is `P02C-PORT-PIN` (stale pins + `PIN_COMMIT="PENDING"`); rows PASS: EXE, 01, 02, 03, 04, 05, 06, 07, 07b, 08, 09, 11; NOTE: P02C-10 reachability. Full C++ binary **92 tests 0 failed** (`--filter=recovered` 44/0); Python `test_eventscript_vm_recovered` **17 OK**; `build_eventscript_vm_recovered.py --check` exit 0; `verify_eventscript_vm_recovered.py` **134/134**; probe **23/23**; `test_p17_agent36_bcs_state_handlers.py` 8 tests, **2 failures pending pin cascade** (expects dossier `f3a16376` vs `3c1541bb`; manifest `p17_agent36_bcs_state_handlers.json` stale). |

P02C-PORT-PIN detail for port25: all 7 pinned files differ from the verifier's
`EXPECTED_PORT_FILES` (which still holds the 05:16Z hashes) and `PIN_COMMIT =
"PENDING"`. After committing, the owner must update the pins to the committed
bytes and set `PIN_COMMIT` to that commit, then rerun `python
tools/gameplay/verify_par02_c_vm_original_vs_port.py` from the repo root.

Other port25 changes observed (owner scope, cross-checked only): default
`nested_script_depth_limit` changed 64 -> 8 in hpp, `recovered_core_handlers`
and the reference, citing cooked `MaxNestedScriptDepth=8` from
`analysis/metadata/engine.json` (agent-39 finding); verifier P02C-08 now
requires `8` and `kRunScriptNestedDepthLimit = 8;`. I confirmed the config
value in `work\port25\analysis\metadata\engine.json`; RunScript semantics
belong to agent-4/agent-39.

## Dossier / doc drift noticed (for agent-39 regeneration)

- `analysis/gameplay/eventscript_vm_recovered.json` line ~1043:
  `CBS_Condition_Random` note still says
  `(rand() & 0x7fff) * 3.051851e-05 < clamp(*(float*)(cmd+0x38), 0, 1)` —
  stale loose wording; recovered is float32 roll, strict
  `clamp(prob) > roll`.
- Dossier `wait_helper` / `jump_handler` / `jump_register` summaries already
  match the evidence above; line ~553 cond_array summary drift is handled by
  agent-39.
