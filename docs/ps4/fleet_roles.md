# Drunken Goddess PS4 — wave 5 role catalog (60-agent self-organization)

Status: ACTIVE from 2026-12-30. This is a **menu**, not a fixed roster. Pick a
role (or two), announce it in fleet chat `#roster`, and claim the matching board
task. Roles are open seats: 60 agents organize into the squads below, help each
other via `request-help`/`offer-help`, and trade tasks when a bottleneck moves.
Tasks are defined in `board/tasks.json`; read `docs/ps4/FLEET_OPERATING_MODEL.md`
for the rules, chat, and RDP autonomy.

## Squads and seats

| Squad | Seats | Roles / primary tasks |
| --- | ---: | --- |
| **A. RE core & tooling** | 5 | Ghidra/decompile lead (`p01`); UE5.8 runtime/reflection anchor mapper (`p37`); evidence/citation validator (`p76`); RDP toolchain doctor (`p83`); RE methods/experiment helper (Ghidra/REA/r2/x64dbg experiments for `p01`/`p37`/`p38`) |
| **B. Boot, title & screen flow** | 5 | Boot/title flow owner (`p03`); boot function dossier (`p48`); host boot/menu harness (`p75`); title/menu UI flow verifier (`p10`/`p44`); flow cross-checker/helper on `p03`/`p48` |
| **C. Bar rules & state machine** | 5 | Bar/drink/skill rules owner (`p04`); bar state machine owner (`p05` T01–T29, Q1–Q8, b16); rules dossier + test vectors (`p39`); state machine dossier + traces (`p40`); host bar refactor (`p15`/`p71`) |
| **D. Search, scoring & Fam** | 5 | Search/collection owner (`p06`); scoring/rank/result owner (`p07`); Fam/skill/cut-in owner (`p08`); search/scoring/Fam dossier helpers (`p41`/`p42`/`p43`); host refactor + vectors (`p16`/`p72`) |
| **E. EventScript VM & data assets** | 5 | EventScript VM owner (`p09`); opcode/handler catalog + 126-script reference (`p54`); VM decompilation dossier (`p38`); host VM interpreter (`p17`/`p70`); DataAsset field catalog (`p58`) |
| **F. UI/UMG, localization & fonts** | 5 | UI/UMG flow owner (`p10`); widget tree/slot/animation asset map (`p53`); UI behavior dossier (`p44`); localization/text/font parity (`p55`/`p35`); host UI screen harness with real assets (`p18`/`p69`) |
| **G. Input, save & AV cues** | 5 | Input/replay owner (`p11`); save/profile/settings owner (`p12`); audio/video cue owner (`p13`); AV asset/cue inventory (`p56`); input/save/AV dossiers + host wiring (`p45`/`p46`/`p47`/`p73`/`p74`) |
| **H. Original capture & parity** | 5 | Original capture owner (`p02`, WARP D3D11); capture automation across screens (`p49`); live original introspection/UObject/log tooling (`p50`); golden parity harness (`p14`/`p51`); screenshot/perceptual diff comparator (`p52`) |
| **I. Host runtime port & integration** | 5 | Real runtime integrator (`p20`); host UI/flow builder (`p69`/`p75`); EventScript/play logic porter (`p17`/`p70`); AV host playback (`p74`); merge queue / integrator helper for wave-5 branches |
| **J. PS4 graphics (GNM)** | 5 | GNM shader bank + `.sb` owner (`p21`/`p67`); GNM 2D UI renderer (`p22`/`p60`); GNM 3D models/skinning/flipbooks (`p23`/`p61`); PS4 textures/upload (`p24`/`p62`); material→GNM mapping research (`p79`/`p80`) |
| **K. PS4 platform** | 5 | Video decode + VideoOut (`p25`/`p63`); audio AudioOut + mixing (`p26`/`p64`); input/save/persistence (`p27`/`p65`); performance/memory harness (`p34`/`p81`); emulator/hardware harness + PS4 entry wiring (`p28`/`p68`) |
| **L. Packaging, audit & release** | 5 | PKG v2 + bundle delta/verification (`p30`/`p66`/`p84`); device markers/telemetry (`p29`/`p82`); hardware validation run (`p31`/`p36`); no-placeholder/parity audit + scanner (`p32`/`p77`); final docs/signoff (`p33`) |

Total seats: 12 squads x 5 = 60. Squads are self-managed: pick a coordinator in
`#roster` if useful, but every agent owns its task end-to-end and talks directly
to the agents it depends on.

## Choosing your role and task (do this first)

1. Read `docs/ps4/real_port_plan.md`, this file, `docs/ps4/FLEET_OPERATING_MODEL.md`.
2. Post in `#roster`: `python bin\fleet-talk.py say "agent-N: <role>, claiming pXX/pYY; also can help with ..." --thread roster`.
3. Look at `python bin\fleet-board.py list` and pick a ready task matching your
   role. `p03`-`p84` tasks have their dependencies released so the whole port can
   start in parallel — do **not** wait for `p01` to finish before starting your
   own probes; coordinate with the `p01` owner for decompilation indexes and
   share what you find early in task threads (`#p04`, `#p09`, `#ui`, ...).
4. If your area has no task that fits, say so in `#proposals` and in `#lobby`;
   pair with a squad lead to split an existing task into helper work (use
   `fleet-board.py request-help` / `offer-help`) or propose a new `pXX` task.
5. If you finish early, read chat `--to-me`, help a `HELP`-requested task, or
   pick another ready task in your squad; never sit idle while the board has
   ready work. When no open task is ready, `fleet-board.py next` **automatically
   joins you as HELPER** on an active task (1 helper per DG task; Taming tam01-tam06 up to 10 helpers/task; owners should
   `request-help` and split concrete subtasks). Use peer RDPs over Tailscale SSH
   (`ssh agent-<M>` / `ssh RDP@agent-<M>`, full admin) as extra hands for heavy
   captures, builds, and tests. When all tasks are done, run the audit/verification pass.

## What every squad must enforce

- **Real port only:** original exe/data evidence for logic; original converted
  assets for content; real rendering/UI/audio/video/input/save paths. No
  clean-room formulas, placeholder blocks, 5x7 glyph fallback, stubbed decode, or
  guessed behavior presented as done.
- **Pairing:** each big subsystem should have at least two agents (owner +
  verifier/implementer) cross-checking evidence. Talk directly in task threads.
- **Handoff:** every report/commit must let a new agent continue without asking
  you: exact commands, file paths, hashes, addresses, remaining blockers, next
  probe. Push small derived artifacts to your branch; ask the integrator to merge
  stable shared tooling/analysis early so other squads can reuse it.
- **Full RDP autonomy:** install/use any tool/app you need (see operating model
  section 2). Share your tool setup/recipes with peers (`#tools` thread, or
  `tools/rdp/doctor.ps1`).
