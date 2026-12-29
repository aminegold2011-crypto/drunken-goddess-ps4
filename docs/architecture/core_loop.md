# Core loop: state stack, event queue and fixed-step host loop (d08)

Status: implemented and host-verified (C++17, namespace `dg::core`). This is the
clean-room core loop for the Drunken Goddess Reflux PS4 port. It has no
platform, renderer, audio or input dependencies; later tasks plug into the
interfaces described under [Integration points](#integration-points).

Source files:

| File | Role |
| --- | --- |
| `src/core/event.h` | `Event` value type (type id, sequence, timestamp, <=32-byte inline payload), reserved event ids |
| `src/core/event_queue.h/.cpp` | Deterministic FIFO `EventQueue` with capacity cap and monotonic sequence numbers |
| `src/core/state_machine.h/.cpp` | `State` base class, `StateMachine` stack, deferred transitions, event dispatch, `step()` / `render()` |
| `src/core/game_loop.h/.cpp` | `GameLoop`: fixed-step accumulator (with interpolation alpha), variable-step mode, headless `run_*_ticks()` |
| `src/core/placeholder_states.h/.cpp` | Placeholder `Boot -> Title -> Gameplay` (+ `Pause` overlay) states and lifecycle trace |
| `src/core/headless_host.h/.cpp` | `HeadlessHost`: deterministic scripted event timeline + N-tick run, returns trace/result |
| `src/host/headless_main.cpp` | `dg_headless_loop` CLI demo (`--ticks`, `--fixed-dt`, `--variable`, `--no-script`, `--verbose`) |
| `tests/test_state_machine.cpp` | 33 host unit tests for transitions, events, timing and placeholder sequence |

## State diagram (placeholder sequence)

The names and transitions below describe the **placeholder** states only.
Reconstructed real states (tasks b05 / b15) replace them behind the same
`State` interface.

```mermaid
stateDiagram-v2
    [*] --> Boot: install_placeholder_boot() [request_push]
    Boot --> Title: boot timer elapsed (0.25 s default) [request_replace]
    Title --> Gameplay: event kMenuConfirm [request_replace]
    Gameplay --> Pause: event kMenuPause [request_push]
    Pause --> Gameplay: kMenuConfirm / kMenuCancel / kMenuPause [request_pop]
    Gameplay --> Title: event kMenuCancel [request_replace]
    Title --> Quit: kMenuCancel or kAppQuit [request_clear + request_quit]
    Gameplay --> Quit: kAppQuit [request_clear + request_quit]
    Pause --> Quit: kAppQuit [request_clear + request_quit]
    Boot --> Quit: kAppQuit [request_clear + request_quit]
    Quit --> [*]: stack empty -> GameLoop::should_stop()
```

Stack shapes during the default scripted run:

```text
tick 1..14    [boot]                  enter boot
tick 15..29   [title]                 boot exit, title enter (replace)
tick 30..59   [gameplay]              title exit, gameplay enter (replace)
tick 60..69   [gameplay, pause]       gameplay pause, pause enter (push)
tick 70..89   [gameplay]              pause exit, gameplay resume (pop)
tick 90..119  [title]                 gameplay exit, title enter (replace)
tick 120      []                      title exit (clear), quit flag set
```

Only the **top** state receives `update()`. Every state on the stack is
rendered **bottom -> top**, so an overlay such as `Pause` draws above the
paused `Gameplay` state while `Gameplay::update()` is frozen.

## State stack contract

All mutations are *deferred requests*. A state may call them from any callback
(`on_enter`, `on_exit`, `handle_event`, `update`) without invalidating the
stack mid-callback; requests are queued FIFO and applied at the next
transition point. `apply_transitions()` applies at most
`max_transitions_per_pass` (default 256) per call; leftovers stay queued.

| Request | Stack effect | Callback order (confirmed by tests) |
| --- | --- | --- |
| `request_push(S)` | `[..., A] -> [..., A, S]` | `A.on_pause()` (sees `top()==A`), then `S.on_enter()` (sees `top()==S`) |
| `request_pop()` | `[..., A, B] -> [..., A]` | `B.on_exit()` (sees `top()==B`), then `A.on_resume()` |
| `request_replace(S)` | `[..., A] -> [..., S]` | `A.on_exit()`, then `S.on_enter()`; states below A stay paused (no pause/resume) |
| `request_replace(S)` on empty stack | `[] -> [S]` | `S.on_enter()` (acts like push) |
| `request_clear()` | all -> `[]` | `on_exit()` top -> bottom, no `on_resume()` |
| `request_pop()` on empty | no change | rejected: `stats.rejected_transitions++` |
| `request_push(null)` / push when `depth == max_depth` | no change | rejected: state destroyed, no callbacks |
| `request_replace(null)` | no change | rejected |

Other rules:

- `request_quit(true)` sets a flag immediately; `GameLoop::should_stop()`
  becomes true, `dispatch_events()` stops draining further events, and
  `step()` skips `update()`.
- Requests issued inside `on_exit()`/`on_enter()` are appended behind the
  transition being applied and run in the same `apply_transitions()` pass
  while under the per-pass cap (e.g. `B.on_exit()` requesting `pop()` aborts
  into popping `A` next).
- `render()` must be stack side-effect free. Any request made during render is
  picked up at Phase 1 of the next `step()`.
- `StateMachine` is single-threaded, non-copyable, non-movable; the stack owns
  states via `std::unique_ptr<State>`.

## Tick contract

`StateMachine::step(dt)` and `StateMachine::render(alpha)` are separate phases.
`run_tick(dt, alpha)` is `step(dt)` followed by `render(alpha)`.

```mermaid
sequenceDiagram
    participant GL as GameLoop
    participant SM as StateMachine
    participant TOP as Top state
    participant ALL as All states (bottom->top)
    participant Q as EventQueue
    GL->>SM: step(dt)
    Note over SM: tick_index++, elapsed += dt
    SM->>SM: Phase 1 apply_transitions()
    loop up to max_events_per_tick, FIFO, stop on quit/budget
        SM->>Q: pop oldest event
        SM->>TOP: handle_event, bubble down until Consumed
        SM->>SM: Phase 2 apply_transitions()
    end
    SM->>TOP: Phase 3 update(TickContext{tick, dt, elapsed})
    SM->>SM: Phase 4 apply_transitions()
    GL->>SM: render(alpha)
    SM->>ALL: render(RenderContext{frame, tick, elapsed, alpha, backend})
```

Phase consequences (all covered by unit tests):

1. A transition requested by an event handler takes effect **before** the
   next queued event and before `update()` of the same tick.
2. A transition requested by `update()` takes effect **before** `render()` of
   the same tick; the exiting state is not rendered that tick.
3. An event pushed during `update()` is not dispatched until the next tick.
4. An event pushed during `handle_event()` is dispatched later in the same
   tick (subject to `max_events_per_tick`), after the handler's transitions
   have been applied.
5. Events bubble top -> bottom; `EventResult::Consumed` stops bubbling,
   `PassThrough` continues to the state below.
6. If `max_events_per_tick` (default 256, `0` = unlimited) is reached with
   events left, the rest stay queued for the next tick and
   `stats.event_budget_exhausted_ticks` increments.

`TickContext` / `RenderContext` timestamps are deterministic: `tick` is
1-based, `RenderContext.frame` is 1-based and increments only for non-empty
renders, `interpolation_alpha` is clamped to `[0, 1]`, and `elapsed` is the
sum of simulated `dt` values (never wall-clock time).

## Event queue contract

- FIFO; `EventQueue::push()` assigns `sequence = 1, 2, 3, ...` on every
  successful push. Rejected pushes (capacity full) and `clear()` never reuse or
  reset sequence numbers.
- Default capacity is 4096 events (`EventQueue(capacity)`; `0` = unbounded);
  overflow increments `dropped_count()` and leaves the queued events intact.
- Payload: trivially copyable types up to 32 bytes via
  `Event::make<T>(type, value)` / `event.as<T>()`; `holds<T>()` checks the
  stored size. `timestamp_ns` is optional producer metadata (default 0).
- Reserved event ids in `src/core/event.h`:
  - `kAppQuit = 1` (1..99 core/runtime range)
  - `kMenuConfirm = 10`, `kMenuCancel = 11`, `kMenuPause = 12` (placeholder
    menu events; d07 input will feed these or real replacements)
  - `kGameplayFirst = 1000` (gameplay event range reserved for b05/b15)

## Fixed-step timing

`LoopConfig` defaults: `mode = Fixed`, `fixed_dt = 1/60`, 
`max_fixed_steps_per_frame = 8`, `max_frame_dt = 0.25`,
`stop_on_empty_stack = true`.  Invalid values are normalized in the
`GameLoop` constructor (`fixed_dt <= 0 -> 1/60`, min 1 step, negative
`max_frame_dt -> 0.25`).

`GameLoop::advance(real_dt)` in `Fixed` mode:

1. `real_dt` is clamped to `[0, max_frame_dt]`; excess is added to
   `stats.clamped_time` (spiral-of-death / suspend-resume guard).
2. `accumulator += clamped_dt`.
3. While `accumulator + 1e-9 >= fixed_dt` and `steps < max_fixed_steps_per_frame`:
   `accumulator -= fixed_dt` (clamped at 0), `machine.step(fixed_dt)`,
   `steps++`. The 1e-9 s epsilon keeps exact-boundary deltas (60 frames of
   `1/60 s` -> 60 ticks) from drifting due to binary floating point.
4. If steps were capped, whole unserved steps are **dropped**
   (`dropped_steps`, counted in `stats.dropped_steps`) so latency stays
   bounded instead of accumulating a backlog.
5. `interpolation_alpha = clamp(accumulator / fixed_dt, 0, 1)`; `machine.render(alpha)`
   is called once per `advance()` regardless of how many ticks ran.

Verified timing cases: 60 frames @ 1/60 s -> 60 ticks / 60 renders;
60 frames @ 1/30 s -> 120 ticks / 60 renders; 120 frames @ 1/120 s -> 60 ticks
/ 120 renders with alternating alpha 0.5 and 0; `advance(0.5)` with cap 8 ->
8 ticks + 22 dropped steps; `advance(0.008)` -> 0 ticks, alpha 0.48, one
render; following `advance(0.009)` -> 1 tick, alpha 0.02.

`Variable` mode runs exactly one tick per `advance()` with
`dt = clamp(real_dt, 0, max_frame_dt)` and `alpha = 1.0`. Internal edges
(non-negative `dt`) are handled identically.

Headless helpers (`GameLoop::run_fixed_ticks(n)`, `run_variable_ticks(n, dt)`)
run up to `n` ticks with no wall-clock input, render with alpha 1.0 per tick,
and stop early when `should_stop()` is true (`quit_requested()` or
`stop_on_empty_stack && stack empty && no pending transitions`). This is what
`HeadlessHost` uses to run N ticks deterministically.

## Placeholder sequence and scripted timeline

`HeadlessHost` drives `install_placeholder_boot()` + `default_placeholder_script()`:

| Tick | Event | Trace entries recorded |
| --- | --- | --- |
| 1 | initial push applied | `1:enter:boot` |
| 15 | boot timer 0.25 s elapsed (`replace`) | `15:exit:boot`, `15:enter:title` |
| 30 | `kMenuConfirm` (`replace`) | `30:exit:title`, `30:enter:gameplay` |
| 60 | `kMenuPause` (`push`) | `60:pause:gameplay`, `60:enter:pause` |
| 70 | `kMenuConfirm` (`pop`) | `70:exit:pause`, `70:resume:gameplay` |
| 90 | `kMenuCancel` (`replace`) | `90:exit:gameplay`, `90:enter:title` |
| 120 | `kAppQuit` (`clear` + quit) | `120:exit:title` |

Result of the default 120-tick run: `ticks_run=120`, `simulated_time=2.0`,
`events_dispatched=5`, `transitions_applied=7`, stack empty, `quit=1`,
`gameplay_ticks=50` (ticks 30-59 and 70-89, frozen during the pause overlay),
`score=50.0`, `renders=119` (tick 120 empties the stack before render, so the
empty render is a no-op). Repeating the run yields bit-identical results.

`PlaceholderConfig` exposes `boot_duration_seconds` and `score_per_tick`;
`HeadlessOptions` exposes `ticks`, `fixed_dt`, `mode`, `use_default_script`
and custom `scripted_events` (`ScriptedEvent::at(tick, type)`).

### Replacing placeholders with reconstructed states

`placeholder_states.*` is intentionally isolated: the rest of the core only
depends on `State` and `StateMachine`. To swap in real states (b05 state
machine research, b15 boot/startup trace):

1. Implement the reconstructed state classes deriving from `dg::core::State`.
2. Replace the factory calls in `placeholder_states.cpp` or build a new app
   bootstrap that calls `sm.request_push(std::make_unique<RealBootState>(...))`.
3. Map real input (d07) / startup events onto `Event::make` ids in the
   `1000+` gameplay range; keep `kAppQuit` semantics or call
   `sm.request_quit()` directly from the platform layer.
4. Delete or keep the placeholder factories only as a test fixture; the unit
   tests `placeholder_*` document the expected lifecycle trace.

## Integration points

| Task | Integration |
| --- | --- |
| d01 (skeleton) | Root `CMakeLists.txt` in this branch is a self-contained host build (`dg_core_state` static lib, `dg_core_state_tests`, `dg_headless_loop`). Absorb these targets into the canonical skeleton; headers are included as `"core/..."` with `src/` as include root. `src/main.cpp` (d01) should own `--version`/`--self-test` and can call `HeadlessHost` for a loop self-test. |
| d02 (platform) | Feed `platform::Clock` deltas into `GameLoop::advance(real_dt)`; call `StateMachine::request_quit()` on window close/fatal error; no platform types are referenced by d08. |
| d04 (renderer) | Set `StateMachine::set_render_backend(renderer)` (or `StateMachineConfig::render_backend`); `State::render()` receives it as `RenderContext::backend`. Call `GameLoop::advance()` then `renderer->present()` once per frame; use `RenderContext::interpolation_alpha` for interpolation. |
| d07 (input) | The platform/input layer translates logical actions into `Event`s and calls `StateMachine::events().push(Event::make(...))` before `advance()`/between ticks. Current `kMenuConfirm/kMenuCancel/kMenuPause` ids are placeholder-only replacements. |
| b05 / b15 (real states) | Replace placeholder state factories; keep the deferred transition and top-only update rules (or extend `StateMachine` with explicit policy if the real game requires lower-state updates). |
| d09 (save/settings) | Save/load triggered from state callbacks; blocking I/O should be dispatched as events or off-thread work before the next tick, not inside `update()`. |
| d11 (video) | Video/dialog playback can be an overlay state pushed above Gameplay, using render() ordering and event-driven completion. |
| PS4 (OpenOrbis) | Main loop: `GameLoop loop(sm, cfg); while (!loop.should_stop()) { loop.advance(frame_seconds_from_vsync_or_timer()); renderer.present(); }`. No dynamic allocation occurs on the hot path except when states are created during transitions; `EventQueue` capacity and stack depth are bounded by config. |

## Determinism and limitations

- No wall-clock, RNG, thread or OS calls anywhere in `src/core` or `src/host`;
  the same inputs always produce the same trace, tick counts and elapsed time
  (verified by repeated-run tests, including under two compilers).
- Fixed-step loop is a pure accumulator; it does not yet model OS timer jitter
  or sleep pacing. Wall-clock pacing belongs in d02/PS4 integration.
- Placeholder states are intentional stubs for `Boot`, `Title`, `Gameplay` and
  `Pause` only; they do not claim to reflect the real game's menus, save data
  or rules.
- `EventQueue` is not thread-safe by itself; `d02`/`d07` must serialize
  producer pushes to the main thread (or add a lock at the platform boundary).
- Stack depth is capped (`max_depth = 64` default) and queued transitions per
  pass are capped (`max_transitions_per_pass = 256` default) as runaway-loop
  guards.

## Build and test (host)

Windows (MinGW g++ 14.2.0 / clang++ 20.1.8, CMake 3.31.6, Ninja):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_core_state.ps1
# or manually:
cmake -S . -B build/d08-host -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build/d08-host
ctest --test-dir build/d08-host --output-on-failure
.\build\d08-host\dg_headless_loop.exe --ticks 120 --verbose
```

Linux/macOS: `bash scripts/build_core_state.sh`.
