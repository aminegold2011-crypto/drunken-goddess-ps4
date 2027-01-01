# My Dystopian Robot Girlfriend — native Unity iOS port

## Identity
- Game: **My Dystopian Robot Girlfriend** (`!Ω Factorial Omega`), Incontinent Cell — original port request **v0.97.12**; updated to **v0.98.2** (Unity `6000.3.30f1`, changeset `2fdaaa454674`) and delivered 2026-12-20.
- Engine (v0.97.12): Unity **6000.3.8f1** (some exported collections 6000.3.6f1); source is the **macOS Mono build** (itch.io upload ID `9678137`, ~587 MB zip). `Managed/GameAssembly.dll` is a managed PE (4,062,208 bytes) with real C# code; `MonoBleedingEdge` present — NOT IL2CPP.
- Repo: https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS (public, default `main`)
- Account: GitHub `aminegold1970-bot` (`gh` CLI authenticated; never persist tokens)
- Bundle ID `com.incontinentcell.mdrg`, version `0.97.12`, min iOS `13.0`, portrait disabled / landscape left+right, Metal only, IL2CPP, .NET Framework (`NET_Unity_4_8`), stripping disabled, color space Gamma.

## Objective
- Build a **playable native Unity iOS port** as an **unsigned IPA** via GitHub Actions, published as a GitHub prerelease (IPA only, **do not zip with dSYMs**), installable with TrollStore on the user's iPhone 12,8 (iOS 16.5, arm64).
- User rejected the earlier WebGL/WKWebView wrapper for this port: "i want native unity port not web i want just like prevus project".

## Related repos
- `aminegold1970-bot/MyDystopianRobotGirlfriend-iOS` — working WebGL wrapper fallback. Release `ios-build-2` / tag `ios-build-2` has `MDRG-unsigned.ipa` (355,191,730 bytes, sha256 `cec0149689d6b985d9fec330de54cd3db10b1583dbcd9749bdabeff5cf672875`), installed and runtime-verified on device. Keep intact as fallback.
- `aminegold1970-bot/ApostateVerity-iOS` — earlier successful native Unity iOS port; source of the CI/license/build recipe (`/var/jb/tmp/av43/apostate-ios.yml`) and originally held Unity secrets (migrated here; temp `assetripper-ios-poc.yml` workflow/branch may still exist there).
- Scripts in this repo's workflow were adapted from those projects; `scripts/fetch_mac_build.py`, `scripts/prepare_project.py`, `unity/Assets/Editor/{iOSBuild,ContentProbe}.cs`, `overlay/`.

## Current status (completed 2026-12-20 19:35 UTC — v0.98.2 delivered)
- Latest delivered build: **ios-build-19**, asset `MDRG-unsigned.ipa` 897,850,769 B, sha256 `f80fe36da901edb2a65d4c96d1df3fbc862e9549ea4ea99d3685233e997ae38e`; validated OK (bundle `com.incontinentcell.mdrg`, version `0.98.2` build 1, min iOS 15.0, arm64). Canonical copy was `/var/jb/tmp/mdrg/MDRG.ipa` (not present after tmp cleanup on 2026-12-25; re-download from the prerelease if needed).
- v0.98.2 pipeline/verification details and the earlier v0.97.12 delivery (`ios-build-6`, 564,856,924 B) are in `status.md`; build recipe in `pipeline.md` / `content-recovery.md`.
- Mac host access notes: see `mac-access.md` (helpers `/var/jb/tmp/av43/macssh`, `macssh-pub`). Never store the Mac password or tokens.
- **2026-12-29 — faithful-parity rebuild / simulator + speed fixes:** main `5f5b179` (build-speed fixes `e5a691e`/`5f5b179`: preserve `UnityProject/Library` across export extraction, Library cache v4 saved on import success, sim/device concurrency groups split; `05499dd`: libmem IL patch + dev-console/Fungus runtime fixes). Latest published release `ios-build-28` (2026-12-29 13:11 UTC, 370,424,577 B) awaiting device install test; device IPA build `52592573726` on `5f5b179` at `Archive unsigned app` 19:58 UTC. Full details in `status.md` / `pipeline.md`. Note: the 60-agent Windows fleet is currently assigned to the Drunken Goddess PS4 port; only ~1 fleet2 agent + 5 canonical racers remain active.
- Status: v0.98.2 baseline delivered; faithful-parity rebuild ACTIVE (device IPA build `52592573726` in progress, not yet re-delivered).

## User expectations / working rules
- All heavy builds/exports run on **GitHub Actions**, never on the phone (on-device `arcli export full-project` previously exhausted RAM and crashed apps).
- User wants progress updates: task files / `set-progress.sh` are only for big/long multi-step tasks (small tasks never touch them); `task.txt`/`taskN.txt` shows current task and `overall.txt` shows overall port % (old `mdrg-progress*` files retired 2026-12-20).
- Keep files/work under `/var/jb` (`/var/jb/tmp/av43` is the main scratch dir). Do not create files outside `/var/jb`; no `.DS_Store`/temp files committed.
- User communicates in short, direct messages and checks progress frequently.
- Never store secret values in memory files (only names: repo secrets `UNITY_EMAIL`, `UNITY_PASSWORD`, optional `UNITY_LICENSE`).
