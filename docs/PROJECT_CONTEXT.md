# Project context — Drunken Goddess Reflux fresh PS4 port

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
- The game is an **Unreal Engine 5** cooked build (UE 5.5.x family; exact version to be confirmed by `a05`).
- Main `.pak` uses pak footer magic `0x5A6F12E1`, version 12; its index lives around offset 592,148,378 (size 76,402 in the original file) and references directory entries such as `.ufont`, `.ini`, configs.
- IoStore `.utoc` headers use magic `-==--==--==--==-`; package paths include `/Game/Bacchus/...` (audio SC_BGM/SC_SE/SC_Voice/SC_Master, UI widgets like `BCS_ChobiWidget`, gameplay `DA_SkillItemV2_*`, characters/Fam animations, EventScript, SearchMode, media).
- Original release assets mirrored on this repo's `originals` release tag as `original-ue5-core.zip` (1,195,412,703 bytes, SHA-256 `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`). Cache root has marker/canonical path.

## Scope boundaries

- **No iOS port code/assets/reports** may be used. This is a fresh implementation from the original UE5 build and public tooling.
- 60 Windows RDP agents share this repo's task board. Each task delivers a pushed branch with a final report; integrators merge accepted work to `main`.
- PS4 target path is clean-room homebrew (OpenOrbis / ps4-kit Vulkan+vkd3d / OpenGNM evaluated by group C tasks). Host-testable clean-room C++ runtime is built in group D.
- The single shared board pool lives in `board/tasks.json`; new waves are appended by the coordinator as earlier work lands.

## Working assumptions to verify, not assume

- UE5 cooked package/data formats and Oodle compression need confirmation from the actual files (`a02`–`a08`).
- Exact gameplay rules must be reconstructed from extracted assets/bytecode/data, not guessed.
- PS4 runtime APIs/toolchain support must be verified by `c01`–`c12`; final console firmware/hardware details are still to be confirmed with the user.
