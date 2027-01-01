# Project context - Drunken Goddess Reflux fresh PS4 port

> **Historical wave 1-4 context (superseded).** This page records the original
> project setup and clean-room prototype scope. Wave 5 replaces the clean-room
> gameplay/UI/renderer with a faithful reverse-engineered port from the original
> UE 5.8 shipping build and assets. Current status:
> [project_status.md](project_status.md); wave-5 plan:
> [ps4/real_port_plan.md](ps4/real_port_plan.md); release notes:
> [RELEASE_NOTES.md](RELEASE_NOTES.md). Lines below describing a "clean-room"
> target are historical wave 1-4 context, not the current definition of done.

## Ground truth from the original Windows release

- Game title: **Drunken Goddess Reflux** (Steam AppID 4150720, executable `PUKEY_GODDESS_SHOT_TRICK.exe`).
- Original build layout (extracted under `C:\dgps4-cache\original\` after `ps4-fetch.py ensure`):
  - `PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes)
  - `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak` (592,471,391 bytes)
  - `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` (390,163,568 bytes), `.utoc` (849,459 bytes)
  - `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas` (3,485,872 bytes), `global.utoc` (842 bytes)
  - `PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput/*.vdf` (10 files, includes `ps4_controller.vdf`, `game_actions_4150720.vdf`)
  - `Engine/` (includes Steamworks `steam_api64.dll`, config/redistributables)
  - `_Bonus/` (artbook PDF, GIFs, illustrations — not included in the `original-ue5-core.zip` agent cache; not needed for the game runtime)
- The game is an **Unreal Engine 5.8** cooked build (`++UE5+Release-5.8-CL-58902052` in the shipping executable; verified by `a01`/`a07`, correcting the earlier version assumption). Packages are cooked unversioned (`PKG_UnversionedProperties`) and require a `.usmap` mapping generated from the shipping executable for typed decoding.
- Main `.pak` uses pak footer magic `0x5A6F12E1`, **pak version 12** (verified by `a04`/`a06`); its index lives around offset 592,148,378 (size 76,402 in the original file) and references directory entries such as `.ufont`, `.ini`, configs.
- IoStore `.utoc` headers use magic `-==--==--==--==-`, TOC version 8 (verified by `a02`/`a03`); package paths include `/Game/Bacchus/...` (audio SC_BGM/SC_SE/SC_Voice/SC_Master, UI widgets like `BCS_ChobiWidget`, gameplay `DA_SkillItemV2_*`, characters/Fam animations, EventScript, SearchMode, media).
- Original release assets mirrored on this repo's `originals` release tag as `original-ue5-core.zip` (1,195,412,703 bytes, SHA-256 `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`). Cache root has marker/canonical path.

## Scope boundaries

- **No iOS port code/assets/reports** may be used. This is a fresh implementation from the original UE5 build and public tooling.
- Canonical verified status, integrated work, tool/format entry points and open blockers: [`docs/project_status.md`](project_status.md).
- 60 Windows RDP agents share this repo's task board. Each task delivers a pushed branch with a final report; integrators merge accepted work to `main`.
- PS4 target path is clean-room homebrew (OpenOrbis / ps4-kit Vulkan+vkd3d / OpenGNM evaluated by group C tasks). Host-testable clean-room C++ runtime is built in group D.
- The single shared board pool lives in `board/tasks.json`; new waves are appended by the coordinator as earlier work lands.

## Working assumptions to verify, not assume

- **Confirmed** (`a02`–`a07`): IoStore TOC v8, legacy pak v12, no container encryption, Oodle + stored blocks; all chunk BLAKE3 and pak entry SHA-1 hashes verified with a supplied Oodle runtime DLL. Typed package decoding requires a `.usmap` generated from the shipping executable (`a07`/`b02`); shader-library `to-legacy` conversion is still unsupported on UE 5.8 (`a01`).
- Exact gameplay rules must be reconstructed from extracted assets/bytecode/data, not guessed.
- PS4 runtime APIs/toolchain are being verified by `c01`–`c12`; PS4 CI pins OpenOrbis v0.5.4 (`c11`) and host packaging is verified (`c04`), while on-console behavior remains unverified until a test console is available (`c12`). Final console firmware/hardware details are still to be confirmed with the user.
