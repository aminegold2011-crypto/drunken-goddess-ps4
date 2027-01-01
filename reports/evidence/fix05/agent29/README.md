# fix05 — helper agent-29 evidence bundle

Independent verification of the integrated movie-routing candidate
`origin/fix05-a16` @ `923f2ab5` (a2 `50a60f91` + a39 `6dc34488`) on branch
`agent-29/help-fix05`. No original game binaries or raw media are committed
here; everything below is derived metadata, source snippets, logs and hashes.

## PS4 Orbis closure build (GNM=ON + OpenH264 v2.6.0 + FDK-AAC v2.0.3)

- `orbis-build-info.txt` — toolchain versions, backend markers, artifact
  sizes/SHA-256, `render_ps4_gnm=ON`, `pkg_validate_ok_checks=28`.
- `orbis-SHA256SUMS.txt` — full artifact/shaders checksum list.
- `orbis_build_key_lines.txt` — ninja steps 227–249 and packaging tail.
- `orbis-video-closure.txt`, `orbis-aac-closure.txt` — backend closure markers.
- `shader-validate.txt`, `shader-manifest.json` — 7/7 `.sb` shaders valid for
  PS4 GNM target mode 1.
- `elf_closure_a29.json` — agent-12 checker output on the new ELF:
  `ps4OpenH264HookCompiled` returns true, `createPs4OpenH264DecodeHook`
  non-stub, `WelsCreateDecoder`/`WelsDestroyDecoder` defined.
- `run_orbis.sh` — exact build invocation used.

Key hashes (ELF `3a982ce8…`, OELF `33d92471…`, eboot `db8ac480…`,
PKG `d7c0c359…`, OpenH264 Orbis `b6b52ad1…`, AAC Orbis `20f965bc…`).

## PS4 ELF routing closure (not just host)

- `routing_closure.json` — parsed `.symtab`/`.rela.dyn` vtable slot map and
  symbol table for `MoviePresentationService`, `RuntimeEngine::Impl`,
  `EventRouter::dispatch`; includes the `wait_reason` compare constant
  (`wait_fullscreen_movie`).
- `vtable_dump.txt` — raw vtable relocation dump.
- `elf_disasm_excerpts.txt` — objdump excerpts for the constructor vptr
  stores, initialize wiring, FrameStepper tick, EventRouter dispatch
  indirect calls, resume callback lambda and wait-reason guard.

## Host rebuild + tests

- `host_tests_summary.txt` — 15/15 host test binaries rc=0 with exact result
  lines, host library hashes and environment variables.
- `host_routing.txt` — full `dg_ps4_movie_command_routing_tests` output
  (799 checks; 3 real original movies decoded through recovered scripts).

## Cross-review finding: non-movie external waits stall

- `wait_gap_evidence.json` — story bundle wait counts (10 scripts), code
  references and captured outputs.
- `repro_external_wait.cpp` / `repro_external_wait_output.txt` — real
  `RuntimeEngine` on host: 10/10 recovered scripts remain `WaitingExternal`
  after 600 ticks.
- `repro_wait_policy.cpp` / `repro_wait_policy_output.txt` — policy contrast
  on fresh `ScriptVm` + `RuntimeAdapter`: pre-a39 default policy finishes
  10/10; engine policy finishes 0/10.

See `reports/helpers/fix05-agent-29.md` for the full report and handoff.
