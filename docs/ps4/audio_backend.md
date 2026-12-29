# PS4 audio backend approach and mixer plan (c10)

- **Task:** `c10` — PS4 audio backend approach and mixer plan (owner agent-29)
- **Status:** research + design complete; runtime implemented in `src/audio` (`d06`/`c03`, PS4 runtime `s11`) and wired into the PS4 entry by `s12` (`Ps4RuntimePorts`); on-console execution and tone tests still pending (`c12`)
- **Target:** 48 kHz stereo mixer with streaming BGM, SFX voice pool, voice lines, and Master/BGM/SE/Voice volume categories
- **Evidence labels used in this document:**
  - **[CONFIRMED]** observed directly in public headers, samples, release artifacts, or the original game cache (paths/hashes/commands given).
  - **[THIRD-PARTY]** consistent across independent reverse-engineered PS4 emulator sources (shadPS4, fpPS4); strong evidence, not Sony documentation.
  - **[UNKNOWN]** must be verified on PS4 hardware before relying on it.

## 1. Decision summary

| Question | Decision |
|---|---|
| PS4 output API | `libSceAudioOut` via OpenOrbis (`<orbis/AudioOut.h>`): `sceAudioOutInit` -> `sceAudioOutOpen` -> `sceAudioOutOutput` -> `sceAudioOutClose`. **[CONFIRMED]** |
| AudioOut2 | **Do not target on PS4.** `libSceAudioOut2` is a PS5 (Prospero) module; it is absent from the PS4 12.52 system-module table and is implemented by PS5 emulator/SDK code only. **[CONFIRMED]** for absence in PS4 12.52 table; see section 2.2. |
| GCM / OpenGNM audio | **No such PS4 audio API found.** GNM/GCM driver is graphics; audio output is a separate `libSceAudioOut` system library. Do not design around "GCM audio". **[CONFIRMED]** no audio entry in OpenOrbis GNM headers; PS4 module table separates `libSceGnmDriver` and `libSceAudioOut`. |
| Port strategy | Open **one `MAIN` port** (`ORBIS_AUDIO_OUT_PORT_TYPE_MAIN`, index 0) with `ORBIS_USER_SERVICE_USER_ID_SYSTEM` (0xFF), `48000` Hz, `ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO`, block length **512 frames** (configurable 256..2048 step 256). Mix BGM + SE + Voice on the CPU in software. |
| Output format | Interleaved **S16LE stereo**, 48 kHz. Internal mixing in float32 stereo, deterministic clamp/round to S16 at the end. |
| Runtime asset format | **Primary:** pre-decoded 48 kHz PCM (raw/`.dgsnd` or WAV for dev/tests). **Optional compressed BGM:** Ogg Vorbis decoded on the loader thread via `stb_vorbis`. Decode original UE5 assets offline; never decode `.uasset/.ubulk` on PS4. |
| Host fallback | Same mixer core on host with `WavFileSink` (offline golden output), `NullSink` (deterministic tick tests), and an optional live sink (SDL3/miniaudio) for manual play. |
| Mixer categories | `Master`, `Bgm`, `Se`, `Voice` — matches the original game's `SC_Master` / `SC_BGM` / `SC_SE` / `SC_Voice` asset names. |

## 2. PS4 audio API landscape

### 2.1 `libSceAudioOut` — the PS4 path (selected)

Evidence from OpenOrbis master commit `0a1aaf9dd4a92695538bdeb09fb056d06dd11725` and release `v0.5.4` (`toolchain-llvm-18.tar.gz`, SHA-256 `3C7CD5BB593CA74FA1C13FD59F3938DC0FC07985167F7275063019E63ABE4526`):

- Header `OpenOrbis/PS4Toolchain/include/orbis/AudioOut.h` (3,098 bytes, SHA-256 `A1832E3033F032B0630C2D5B6E5A897150A0EC4F27C5E7EE299AD66A69211348`) declares:
  - `int32_t sceAudioOutInit(void);`
  - `int32_t sceAudioOutOpen(OrbisUserServiceUserId UserId, enum OrbisAudioOutPort, int32_t, uint32_t length, uint32_t sample_rate, uint32_t param_type);`
  - `int32_t sceAudioOutOutput(int32_t, const void *);`
  - `int32_t sceAudioOutOutputs(void *, uint32_t);`
  - `int32_t sceAudioOutSetVolume(int32_t, int32_t, int32_t *);`
  - `int32_t sceAudioOutClose(int32_t);`
  - `int32_t sceAudioOutGetPortState(int32_t, void *);`
  - `int32_t sceAudioOutGetLastOutputTime(int32_t, uint64_t *);`
  - `int32_t sceAudioOutGetSystemState(void *);`
  - mastering APIs: `sceAudioOutMasteringInit/SetParam/GetState/Term`
  - many prototype-less/undocumented functions (A3d, Ex, Pt, Spark, debug) that we do not need.
- `include/orbis/_types/audio_out.h` (859 bytes, SHA-256 `4D8AD467EB767BB7917251AA1DAAE34E4E76B425F9F16A7023D30000BA4C4674`) defines only:
  - `ORBIS_AUDIO_OUT_PORT_TYPE_MAIN = 0`
  - `ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_MONO = 0`, `S16_STEREO = 1`, `FLOAT_MONO = 3`, `FLOAT_STEREO = 4`
  - `OrbisAudioOutPostState`, `OrbisAudioOutSystemState`, `OrbisAudioOutMasteringStatesHeader`, `OrbisAudioOutOutputParam`
- Release artifact `lib/libSceAudioOut.so` (21,336 bytes, SHA-256 `256CCD178F44B443A6CB43F4FD27305FCC4F8468C6BB946DCA78D96273C105C7`) is present in the toolchain and exports all `sceAudioOut*` symbols; `readelf --dyn-syms` shows 68 exported functions including `sceAudioOutInit`, `sceAudioOutOpen`, `sceAudioOutOutput`, `sceAudioOutOutputs`, `sceAudioOutClose`, `sceAudioOutSetVolume`, `sceAudioOutGetPortState`, `sceAudioOutGetLastOutputTime`, `sceAudioOutGetSystemState`. Companion stubs `libSceAudioOutDeviceService.so` and `libSceAudioDeviceControl.so` are also shipped.
- The official sample `samples/audio-wav/audio-wav/main.cpp` (2,241 bytes, SHA-256 `3A2821DCEC088B09FD743206729BD325D82F6FB740795AAF0DBC693E67268FCD`) demonstrates the exact working call pattern:
  1. `sceUserServiceInitialize(NULL)`
  2. `sceAudioOutInit()` (must return 0)
  3. `sceAudioOutOpen(ORBIS_USER_SERVICE_USER_ID_SYSTEM, ORBIS_AUDIO_OUT_PORT_TYPE_MAIN, 0, 256, 48000, ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO)`
  4. decode a 16-bit stereo WAV with `dr_wav` to memory
  5. loop: `sceAudioOutOutput(audio, NULL)` then `sceAudioOutOutput(audio, pSample)` with 256-frame stereo chunks; check `< 0`
  6. sample `Makefile` links `-lSceAudioOut -lSceUserService`
- `include/orbis/_types/user.h` defines `ORBIS_USER_SERVICE_USER_ID_SYSTEM 0xFF`, `ORBIS_USER_SERVICE_USER_ID_INVALID -1`, and FIFO priorities `LOWEST 0x2FF`, `NORMAL 0x2BC`, `HIGHEST 0x100`.
- `include/orbis/UserService.h` declares `int32_t sceUserServiceInitialize(void *);`.
- **Compile/link check performed during c10 (host cross-build, not executed on PS4):** with the v0.5.4 toolchain extracted to a temp directory, LLVM/clang 20.1.8 (`clang++ --target=x86_64-pc-freebsd12-elf -fPIC -funwind-tables -c -isysroot <toolchain> -isystem <toolchain>/include -isystem <toolchain>/include/c++/v1`) compiled the official `samples/audio-wav/audio-wav/main.cpp` to a 77,240-byte x86-64 ELF object (exit 0; undefined dynamic symbols include `sceAudioOutInit`, `sceAudioOutOpen`, `sceAudioOutOutput`, `sceUserServiceInitialize`). `ld.lld` with the sample's `LDFLAGS` (`-m elf_x86_64 -pie --script link.x --eh-frame-hdr -Llib -lc -lkernel -lc++ -lSceAudioOut -lSceUserService lib/crt1.o`) linked a 169,984-byte PIE ELF, SHA-256 `95FAD024A632DA8D385F37C9D05EC9BB137D68DD400B268463D212E672667EA1`, whose `DT_NEEDED` entries are `libkernel.so`, `libSceAudioOut.so`, `libSceUserService.so`. Running the resulting ELF on PS4 hardware/OpenOrbis runtime remains to be done (`c12`).

### 2.2 AudioOut2 — PS5 only, not available on PS4

- shadPS4 `src/core/libraries/sysmodule/sysmodule_table.h` (header comment: "contents of this array, as dumped from 12.52's libSceSysmodule") lists **310 PS4 system modules** (`g_num_modules = 310`), including `libSceAudioOut` (id `0x80000001`), `libSceAudioIn`, `libSceAudio3d`, `libSceAudiodec`, `libSceAudiodecCpu*`, `libSceVorbisDec`, `libSceOpusDec`, `libSceSrcUtl`, `libSceGnmDriver`, but **no `libSceAudioOut2`**.
- PS5 sources treat AudioOut2 as PS5-only:
  - `ps5-payload-dev/sdk` `sce_stubs/libSceAudioOut.c` (commit `ca939c8d983adfce23df9d58d803695452424e3b`) exports `sceAudioOut2Initialize`, `sceAudioOut2InitializeEx`, etc. alongside legacy `sceAudioOut`.
  - `sharpemu/sharpemu` `src/SharpEmu.Libs/Audio/AudioOut2Exports.cs` (commit `620047a752e8e25dc75a413e25d29ec3a9eca98f`) says "libSceAudioOut2: PS5 audio output contexts, users and ports" and its audit notes label it "PS5-only; no Kyty/shadPS4 reference exists".
  - shadPS4 (PS4 emulator) has `audioout.cpp` only, no `audioout2`.
- **Consequence:** do not add `libSceAudioOut2` NIDs or calls to the PS4 build. Any future PS5 port is a separate backend.

### 2.3 Other audio modules present on PS4 (not selected for the initial backend)

From the same PS4 12.52 module table and OpenOrbis headers:

| Module / header | Notes | Decision |
|---|---|---|
| `libSceAudio3d` (`include/orbis/Audio3d.h`) | 3D audio ports/objects; OpenOrbis prototypes are mostly `void`/undocumented. | Not needed for 2D stereo game audio. |
| `libSceAudiodec` / `libSceAudiodecCpu*` (`Audiodec.h`) | Hardware/CPU decoders (AT9, MP3, M4AAC; CPU variants FLAC/ALAC/etc.). OpenOrbis header structs are partially reversed (`unk1` fields); additional CPU codec modules are separate libraries. | Avoid on PS4 runtime; pre-decode offline to PCM. |
| `libSceVorbisDec` (module id 0xea in PS4 12.52 table) | Present in system module list, but **no OpenOrbis header or stub** in v0.5.4. | Do not use; use user-space `stb_vorbis` if Ogg is needed. |
| `libSceOpusDec` (module id 0x80000069) | Present in module list; no OpenOrbis header. | Optional future work only. |
| `libSceAudioIn` (`AudioIn.h`) | Microphone input. | Out of scope (no mic requirement in c10 brief). |
| `libSceGnmDriver` | Graphics command submission (GNM/GCM). No audio functions in OpenOrbis `GnmDriver.h`. | Not an audio API. |

## 3. Required NIDs and API notes

### 3.1 NID derivation and validation

PS4 NID encoding (validated against two independent emulator implementations):

```
digest = SHA1(symbol_name_ascii || 0x518d64a635ded8c1e6b039b1c3e55230)
nid11  = custom_base64(byte_swap64(digest[0:8]))   # 10 chars of 6 bits + 1 char of 4 bits
u64_le = little_endian_uint64(digest[0:8])
```

- `tools/audio/verify_ps4_audio_nids.py` (added by c10) computes every NID from the symbol name independently and compares against:
  - shadPS4 commit `c8cca1063f9f821761dde6dbda08a19781f121de`: the committed script embeds the full **71-entry** `RegisterLib()` table from `audioout.cpp` and checks all **71/71** exports against the computed 11-char NID; it also checks the 23 curated symbols below (22 of them in `audioout.cpp`, plus `sceUserServiceInitialize` = `j3YMu1MVNNo` from `src/core/libraries/system/userservice.cpp`).
  - fpPS4 commit `04cefd43e6fddd1ab033e7980cd356d14c964905`: all **10/10** required `libSceAudioOut` NIDs matched the little-endian u64 constants in `Load_libSceAudioOut()`.
- Command: `python tools/audio/verify_ps4_audio_nids.py` -> exit 0; output ends with `== shadPS4 full audioout RegisterLib table: 71/71 matched ==` and `PASS: 23 curated symbols verified (shadPS4 NIDs, sceUserServiceInitialize from userservice.cpp); 71/71 shadPS4 audioout RegisterLib exports matched; 10/10 required symbols match fpPS4 u64 NIDs.`

### 3.2 Required NIDs (all in `libSceAudioOut` unless noted)

| Symbol | NID (11-char) | u64 LE | Purpose / when used |
|---|---|---|---|
| `sceAudioOutInit` | `JfEPXVxhFqA` | `0x25f10f5d5c6116a0` | Once at startup; fpPS4 names error `0x8026000E` `ALREADY_INIT` (double-init behavior unverified on hardware). |
| `sceAudioOutOpen` | `ekNvsT22rsY` | `0x7a436fb13db6aec6` | Open MAIN port, 48 kHz, S16 stereo, 512 frames. |
| `sceAudioOutOutput` | `QOQtbeDqsT4` | `0x40e42d6de0eab13e` | Submit each mixed block; `NULL` pointer waits for completion per OpenOrbis sample comment. |
| `sceAudioOutClose` | `s1--uE9mBFw` | `0xb35fffb84f66045c` | Close handle after drain. |
| `sceAudioOutSetVolume` | `b+uAV89IlxE` | `0x6feb8057cf489711` | Optional hardware port volume; leave at 0 dB (`32768`) and mix in software. |
| `sceAudioOutGetPortState` | `GrQ9s4IrNaQ` | `0x1ab43db3822b35a4` | Optional output/route diagnostics. |
| `sceAudioOutGetLastOutputTime` | `Ptlts326pds` | `0x3ed96db37dbaa5db` | Optional timestamp; units unverified. |
| `sceAudioOutGetSystemState` | `R5hemoKKID8` | `0x47985e9a828a203f` | Optional loudness/system diagnostics. |
| `sceAudioOutOutputs` | `w3PdaSTSwGE` | `0xc373dd6924d2c061` | Optional multi-port batched submit; not needed for one port. |
| `sceAudioOutSetMixLevelPadSpk` | `wVwPU50pS1c` | `0xc15c0f539d294b57` | Only for PADSPK port; not used initially. |
| `sceUserServiceInitialize` (`libSceUserService`) | `j3YMu1MVNNo` | n/a | Optional; OpenOrbis sample calls `sceUserServiceInitialize(NULL)` before audio init. |

Optional / not planned initially (verified in script): `sceAudioOutOpenEx` (`qLpSK75lXI4`), `sceAudioOutGetInfo` (`-00OAutAw+c`), `sceAudioOutMasteringInit` (`xX4RLegarbg`), `sceAudioOutMasteringSetParam` (`4055yaUg3EY`), `sceAudioOutMasteringGetState` (`r+qKw+ueD+Q`), `sceAudioOutMasteringTerm` (`RVWtUgoif5o`), `sceAudioOutSuspendResume` (`95bdtHdNUic`), `sceAudioOutDeviceIdOpen` (`cx2dYFbzIAg`), `sceAudioDeviceControlGet` (`tKumjQSzhys`), `sceAudioDeviceControlSet` (`5ChfcHOf3SM`), `sceAudioOutSparkControlSetEqCoef` (`Mt7JB3lOyJk`), `sceAudioOutSetSystemDebugState` (`7UsdDOEvjlk`).

- OpenOrbis stubs are linked by library name (`-lSceAudioOut -lSceUserService`); the header/symbol names are what the linker resolves. The NID table is for verification, runtime debug symbol checks, and any future non-OpenOrbis toolchain.
- No AudioOut2 NIDs are listed because AudioOut2 is not a PS4 module.

### 3.3 Constants, formats, and limits

| Item | Value | Source / status |
|---|---|---|
| Sample rate | `48000` Hz only | OpenOrbis sample uses 48000; fpPS4 rejects any other rate; shadPS4 returns `INVALID_SAMPLE_FREQ` for `!= 48000` **[THIRD-PARTY]** |
| Buffer granularity (`length`) | `256, 512, 768, 1024, 1280, 1536, 1792, 2048` frames per channel | fpPS4 explicit list; shadPS4 checks `1..2048` and multiple of 256 **[THIRD-PARTY]**; sample uses 256 **[CONFIRMED]** |
| Port types | `MAIN=0`, `BGM=1`, `VOICE=2`, `PERSONAL=3`, `PADSPK=4`, `AUDIO3D=126`, `AUX=127` | OpenOrbis defines `MAIN=0` only; others from shadPS4/fpPS4 **[THIRD-PARTY]** |
| Data formats | `S16_MONO=0`, `S16_STEREO=1`, `S16_8CH=2`, `FLOAT_MONO=3`, `FLOAT_STEREO=4`, `FLOAT_8CH=5`, `S16_8CH_STD=6`, `FLOAT_8CH_STD=7` | 0,1,3,4 in OpenOrbis header **[CONFIRMED]**; full range in shadPS4/fpPS4 **[THIRD-PARTY]** |
| Param attributes | bits 16..19: `RESTRICTED=0x10000`, `MIX_TO_MAIN=0x20000` | shadPS4 **[THIRD-PARTY]**; not in OpenOrbis header; pass 0 |
| Port volume scale | `0..32768` (`ORBIS_AUDIO_OUT_VOLUME_0DB = 32768`, 1<<15); flags L=1, R=2, ... | shadPS4/fpPS4 **[THIRD-PARTY]** |
| Handle | non-negative int32 on success; negative error code on failure | OpenOrbis sample rejects `<= 0`; shadPS4 uses handles; use `handle < 0` as failure and log value |
| `sceAudioOutOutput` return | `<0` error; `>=0` success (shadPS4 returns frames sent, fpPS4/OpenOrbis sample only check sign) | **[THIRD-PARTY]** / sample; do not depend on exact non-negative value |
| `output=NULL` | OpenOrbis sample comment: `NULL: wait for completion`. shadPS4 blocks until the previous buffer is consumed and returns 0; fpPS4 returns 0 immediately as a no-op. | OpenOrbis sample **[CONFIRMED]**; emulators **[THIRD-PARTY]**; blocking/semantics on real hardware **[UNKNOWN]** |
| `userId` | `ORBIS_USER_SERVICE_USER_ID_SYSTEM = 0xFF` for MAIN in sample | OpenOrbis sample + `_types/user.h` **[CONFIRMED]** |

Error codes (from fpPS4 constants, matching shadPS4 behavior where implemented; all are negative int32):

| Code | Name | Meaning |
|---|---|---|
| `0x80260001` | `NOT_OPENED` | Port/handle not open. |
| `0x80260002` | `BUSY` | Port busy. |
| `0x80260003` | `INVALID_PORT` | Invalid port/handle. |
| `0x80260004` | `INVALID_POINTER` | Null pointer. |
| `0x80260005` | `PORT_FULL` | No free port of this type / too many output params. |
| `0x80260006` | `INVALID_SIZE` | Buffer length not in allowed set. |
| `0x80260007` | `INVALID_FORMAT` | Unsupported format/attribute combination. |
| `0x80260008` | `INVALID_SAMPLE_FREQ` | Sample rate not 48000. |
| `0x80260009` | `INVALID_VOLUME` | Volume outside 0..32768. |
| `0x8026000A` | `INVALID_PORT_TYPE` | Unknown port type. |
| `0x8026000C` | `INVALID_CONF_TYPE` | Invalid config type. |
| `0x8026000D` | `OUT_OF_MEMORY` | Out of memory. |
| `0x8026000E` | `ALREADY_INIT` | `sceAudioOutInit` called twice. |
| `0x8026000F` | `NOT_INIT` | Audio not initialized. |
| `0x80260010` | `MEMORY` | Memory error. |
| `0x80260011` | `SYSTEM_RESOURCE` | System resource error. |
| `0x80260012` | `TRANS_EVENT` | Transition event error. |
| `0x80260013` | `INVALID_FLAG` | Invalid flag. |
| `0x80260014` | `INVALID_MIXLEVEL` | Invalid mix level. |
| `0x80260015` | `INVALID_ARG` | Invalid argument. |
| `0x80260016` | `INVALID_PARAM` | Invalid parameter. |

### 3.4 Reference call sequence (single MAIN port)

```cpp
#include <orbis/AudioOut.h>
#include <orbis/UserService.h>
#include <cstdint>

static constexpr uint32_t kRate = 48000;
static constexpr uint32_t kBlockFrames = 512; // 10.667 ms; must be 256..2048 step 256
alignas(32) int16_t block[kBlockFrames * 2];  // interleaved S16LE stereo

int start_ps4_audio() {
    sceUserServiceInitialize(nullptr); // optional; sample does this; ignore non-fatal rc
    int32_t rc = sceAudioOutInit();
    if (rc < 0) return rc;
    // OpenOrbis sample uses <= 0; valid handles are non-negative, treat negative as error.
    int32_t handle = sceAudioOutOpen(
        ORBIS_USER_SERVICE_USER_ID_SYSTEM,
        ORBIS_AUDIO_OUT_PORT_TYPE_MAIN,
        0,
        kBlockFrames,
        kRate,
        ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO);
    if (handle < 0) return handle;
    return handle;
}

// Audio render thread: fill block (float mix -> S16), then:
// rc = sceAudioOutOutput(handle, block);
// On shutdown: sceAudioOutOutput(handle, nullptr); sceAudioOutClose(handle);
```

- The OpenOrbis sample issues `sceAudioOutOutput(audio, NULL)` before every `sceAudioOutOutput(audio, pSample)`. Our render thread should rely on a **single blocking `sceAudioOutOutput(handle, block)`** in steady state and call the `NULL` drain once during shutdown. **[UNKNOWN]** whether steady-state `sceAudioOutOutput` blocks until the previous block is consumed or returns immediately with a deep queue; the driver thread must tolerate both (see section 5.5).
- Call `sceAudioOutSetVolume(handle, 3, vols)` with `{32768, 32768}` only if we want to pin hardware port volume to 0 dB; otherwise leave default. Do **not** use hardware volume for the game's volume slider; software mixing gives identical host/PS4 results and category balance.
- `sceAudioOutMastering*` is a system EQ/compressor/limiter chain. Skip it initially: structs/prototypes are not in OpenOrbis headers, firmware support is unverified, and `d06` already needs a deterministic software limiter for host parity.

## 4. Original game audio evidence (what the backend must serve)

Quick scans of the original Windows cache (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`, never committed) to bound the design; detailed payload inventory belongs to `a10`/`e03` and cue mapping to `b12`.

- Shipping executable `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes), raw ASCII/UTF-16 string counts:
  - Wwise / `AkSoundEngine` / `AkAudio` / `AudioKinetic` / FMOD: **0** -> not Wwise/FMOD.
  - `XAudio2` 3/16 (ASCII/UTF-16), `AudioMixer` 34/38, `BinkAudio` 3/1, `Bink` 3/10, `SoundWave` 48/47, `SoundCue` 5/5, `Submix` 125/82, `ADPCM` 3/33, `PCM` 9/43, `Ogg` 0/8, `Vorbis` 0/10, `Opus` 4/6.
  - Context hit for `AudioMixer` (`AudioMixerStreamDataFormatType::Unknown/Float/Int16`) and `XAudio2` (`Engine/Source/Runtime/Windows/AudioMixerXAudio2/Private/AudioMixerPlatformXAudio2.cpp`) confirms the original build uses **UE5's built-in AudioMixer/XAudio2** on Windows. It does not prove which codec each SoundWave uses (to be confirmed by a10/e03).
- `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` (849,459 bytes) ASCII string scan:
  - 7,400 ASCII strings of length >=4; 4,155 unique `.uasset` and 1,158 unique `.ubulk` names (not a full IoStore parse; names visible in container metadata).
  - BGM: **31** `bgm*.uasset` + **31** matching `.ubulk` (e.g. `bgm010`, `bgm020-1`, `bgm020-2`, `bgm020-4`, ..., `bgm210`; note `SC_bgm010_Once`, `SC_bgm210_Once` cues).
  - Voice: **11** `END_000_VOICE` .. `END_100_VOICE` `.uasset/.ubulk` pairs (plus other voice-related cues such as `CS_Search_BarDrink_CheersVoice`).
  - Categories: `SC_Master.uasset`, `SC_BGM.uasset`, `SC_SE.uasset`, `SC_Voice.uasset`; 9 `SC_*.uasset` names total, including `SC_MainGame_Board_Count_Down/Up` and `SC_MainGame_Serach_FootStep`.
  - Submix assets visible: `MasterSubmixDefault.uasset`, `MasterEQSubmixDefault.uasset`, `MasterReverbSubmixDefault.uasset` — suggests a master/EQ/reverb bus chain in the original; MVP can start with one master bus (optional reverb later, not required by c10).
  - 126 `CS_*.uasset` names with SoundCue-style names (`CS_Battle_*`, `CS_Search_*`, `CS_Title_*`); 128 asset names match SE-like patterns (includes false positives from texture/material names; exact audio asset set is a10's job).
- Implications for the port:
  - Four volume categories (`Master`, `BGM`, `SE`, `Voice`) are grounded in the original asset names.
  - BGM is 31 tracks plus short "once" cues; streaming + crossfade/loop control is required. One-shot SE and voice lines fit a preloaded/large-clip model; exact cue-to-file mapping comes from `b12`/`e03`.
  - Clean-room extraction must decode cooked UE5 SoundWave `.ubulk` payloads offline (a10/e03); the PS4 runtime should never parse UE5 packages or Oodle/IoStore for audio.

## 5. Target architecture

### 5.1 Layers and device abstraction

```
game code (scene/UI/event scripts)
        |  enqueue commands (lock-free SPSC)
        v
AudioSystem facade (thread-safe API, owned by game thread)
        |  commands + finished events (SPSC back)
        v
AudioMixer (pure C++ core, deterministic, no OS deps)
  - VoiceManager: BGM slots, SE pool, Voice slots
  - Category gains: Master/BGM/SE/Voice + fades/ducking
  - float32 stereo 48k block render -> S16LE conversion
        ^                         |
        | PCM chunks              | mixed S16 block (512 frames)
StreamLoader thread               v
  - file/asset reads        AudioSink interface
  - WAV/PCM/Ogg decode       - Ps4AudioOutSink (libSceAudioOut MAIN port)
  - ring buffer per stream   - HostWavSink (offline test/golden)
                             - NullSink (deterministic tick)
                             - (optional) Sdl3Sink/miniaudio live host
```

- `AudioSink` contract (same semantics on host and PS4):
  - `open(uint32_t block_frames)` with `kSampleRate=48000`, stereo S16LE.
  - `write(const int16_t* interleaved_stereo, uint32_t frames)` **blocking** until device can accept/consume the block; returns false on unrecoverable error.
  - `drain()` waits for queued audio; `close()` releases handle.
- `Ps4AudioOutSink` owns `sceAudioOutInit`/`sceAudioOutOpen`/`sceAudioOutOutput`/`sceAudioOutClose`; no other layer calls `libSceAudioOut`.
- Host fallback implements the same contract without `<orbis/*>` includes; the mixer core compiles unchanged on Windows/Linux (`d06`).

### 5.2 Why one MAIN port with software mixing

- **Parity and determinism:** host fallback has no PS4 port semantics; mixing in one shared float graph yields identical output on host and PS4 for golden tests.
- **Full category/ducking control:** BGM/SE/Voice gains, voice-line ducking of BGM, SE voice stealing, crossfades, and a final limiter all need sample-accurate control that a handful of hardware ports would not give uniformly.
- **Fewer unverified APIs:** one `sceAudioOutOpen` call uses only the API path proven by the OpenOrbis audio-wav sample (`MAIN`, `S16_STEREO`, 48 kHz, `SYSTEM` user). Multiple port types (BGM/VOICE/PERSONAL) and `sceAudioOutOutputs` batching are third-party documented only; revisit them in `c12` if hardware profiling shows a need (e.g. separate BGM port for system music routing).
- **Hardware volume:** leave port volume at default/0 dB; Master category gain lives in software. System volume/OSD still applies outside our process.

### 5.3 Mixer graph, voices, and volume categories

| Stage | Detail |
|---|---|
| Source sample format | All decoded assets normalized offline to 48 kHz, S16LE, mono or stereo. Runtime treats mono as center (L=R) or pans with equal-power law. |
| Voice types | **BGM:** 2 streaming slots (A/B for crossfade; only one audible at a time normally), loop + fade-in/out, 2-4 s prebuffer; **SE:** pool of 16 simultaneous one-shot/loop voices (config max 24), each with priority, max-concurrent-per-cue limit (default 4), oldest/quietest steal rule; **Voice:** 2 slots (one primary + optional queue), preloaded or streamed by size, ducks BGM while active. |
| Per-voice controls | linear gain 0..1, stereo pan (-1..+1, balance for stereo), optional linear pitch/resample (skip in MVP), fade envelope, loop flag/points, start offset, `Bgm`/`Se`/`Voice` category tag. |
| Category gains | `Master`, `Bgm`, `Se`, `Voice` persisted as 0..100 sliders (`d09` save layer). Map to linear gain `g = (slider / 100.0f)^2` (perceptual taper; default 100 -> 1.0), or store dB if settings schema prefers. Smooth changes over ~20 ms to avoid zipper noise. |
| Ducking | While a `Voice` line is active, scale `Bgm` by `duck_gain` (default -8 dB = 0.398) with ~50 ms attack and ~250 ms release; SE unaffected. Configurable per cue. |
| Sum and output | `mix = clamp((bgm*gb + se*gs + voice*gv) * gm)` in float; optional soft limiter flag (default simple hard clamp for deterministic behavior); convert to S16LE: `int32_t s = clamp_i32(lrintf(x * 32768.0f), -32768, 32767)` (define rounding explicitly in `d06`; golden tests must lock it). |
| Block size | Default **512 frames** = 10.667 ms, 2,048 bytes S16 stereo; configurable `256..2048` step 256. Fallback 1024 if `c12` shows underruns. |

### 5.4 Streaming BGM and decoded asset handling

- Loader thread reads chunks of **2,048 frames** (8,192 bytes S16 stereo; 42.67 ms) from disk/asset pack; ring has **4 chunks** (32 KiB, ~170.7 ms) per streaming slot; playback starts after **2 chunks** prebuffered (~85 ms) or immediately with silence padding for fades if desired.
- Stream ring is single-producer (loader) / single-consumer (mix thread) using atomic indices; the mix thread never blocks and never allocates. On underrun it outputs silence for the missing frames and increments an atomic underrun counter; loader logs it. On track change, loader is told (via command queue) to drop queued chunks and load new track; old chunks are not freed on the mix thread (returned to a free list / freed by loader).
- Short SE/Voice clips are preloaded decoded PCM in RAM (from manifest); long voice lines above a configurable threshold (e.g. > 10 s or > 1.5 MiB) use the same streaming slot mechanism. Exact threshold comes from a10/e03 duration/size stats.
- Loops: manifest carries `loop_start_frame`/`loop_end_frame`; mixer loops by rewinding the stream cursor / seeking the loader; if loops are simple full-file loops, loader wraps the file read by itself. Fade envelopes are applied in mixer, never baked into converted assets.
- Track selection data comes from `b12` cue table (`SC_BGM`, `SC_bgm010_Once`, etc.) mapped to converted IDs; `bgm010`..`bgm210` naming should be preserved in the manifest IDs for traceability.

### 5.5 Buffering, threading, and lifecycle

| Thread | Owner | Responsibilities | Real-time constraints |
|---|---|---|---|
| Game/main thread | runtime | Calls `AudioSystem` API: play/stop BGM, play SE/Voice, set category gains, poll finished events. | Must never block on audio device; command enqueue is lock-free and returns false if full (count dropped commands). |
| Audio render thread | `AudioSystem` | Drain command ring at block start; advance voices; render 512 frames float; convert S16; `sink.write(block)`; publish telemetry snapshot. | No heap allocation, no file I/O, no mutexes, no logging in steady state; only atomics and preallocated buffers. |
| Stream loader thread | `StreamLoader` | Fill stream rings, decode WAV/PCM/Ogg chunks, report EOF/errors via event ring; free retired buffers. | Lower priority; bounded blocking I/O; wakes on request/space. |
| Shutdown caller | main thread | Enqueue shutdown, join render thread (which drains via `sink.drain()`), stop loader, close sink. | Runs once at exit. |

- **Command queue:** fixed-size SPSC ring, 256 entries × 32 bytes (~8 KiB), `std::atomic<uint32_t>` head/tail with acquire/release. Command POD: type (`PlayBgm`, `StopBgm`, `PlaySe`, `PlayVoice`, `SetCategoryGain`, `SetMasterGain`, `Pause`, `Resume`, `Shutdown`), IDs, flags, float params. Game thread gets `bool` from enqueue; drop + counter when full.
- **Event queue:** SPSC ring back to game thread, 64 entries: `BgmFinished`, `VoiceFinished`, `StreamUnderrun`, `DeviceError`, plus BGM playback cursor snapshot (`frames_played`, track id).
- **State snapshots:** atomics for `playing_bgm_id`, `bgm_frames_played`, `active_voice_count`, `underrun_count`, `last_write_rc`; no locks needed for UI/debug.
- **Pacing and blocking behavior:** the render thread calls `sink.write(block)` once per block. On PS4 `sceAudioOutOutput(handle, block)` is expected to block when the device queue is full (OpenOrbis sample uses the blocking-call pattern). **[UNKNOWN]** exact queue depth/blocking on hardware: if output returns immediately and queues deeply, cap in-flight blocks by keeping at most 2 blocks and waiting on `sceAudioOutGetLastOutputTime`/usleep only after hardware characterization; do not assume unlimited queueing. `c12` must measure actual behavior with 256/512/1024-frame blocks. On host, `WavFileSink` writes immediately (no pace), `NullSink` counts blocks, live sinks pace via device callbacks/blocking write.
- **Startup order:** `sceUserServiceInitialize` (optional) -> `sceAudioOutInit` -> `sceAudioOutOpen` -> allocate all buffers/rings -> start loader -> start render thread last. **Shutdown order:** stop accepting commands -> enqueue Shutdown -> render thread calls `sink.drain()` (`sceAudioOutOutput(handle, NULL)`) then exits -> join -> loader exits -> `sceAudioOutClose(handle)`. There is no `sceAudioOutTerm` in OpenOrbis `AudioOut.h`; process exit releases the rest.
- **Error handling:** if init/open fails, `AudioSystem` logs rc and runs with `NullSink` (game continues silently) unless a strict debug flag is set. Any negative return from `sceAudioOutOutput` is logged with handle/rc, device marked failed, render thread exits cleanly; main thread can attempt re-open once (e.g. after resume) with backoff. Do not call `sceAudioOutOutput` concurrently on the same handle.
- **Suspend/resume and route changes:** `sceAudioOutGetPortState` reports output flags (`0x01` primary, `0x02` secondary, `0x04` tertiary, `0x40` headphone, `0x80` external) and channel count (`0/1/2/6/8`). Poll occasionally from a non-realtime thread for diagnostics (not required for audio correctness). Suspend/resume behavior of AudioOut handles (whether `sceAudioOutOutput` blocks/errors, whether `sceAudioOutSuspendResume` is needed) is **[UNKNOWN]**; `c12` test: suspend while BGM playing, resume, verify audio continues; if not, close/reopen port on resume. Never assume `sceAudioOutMastering` is needed for this.

### 5.6 Timing, sync, and latency budget

- Theoretical render block: 512 frames / 48,000 = **10.667 ms**. One buffer in flight adds up to 10.667 ms; expected steady-state output latency ~1-2 blocks (~11-21 ms) plus system/display audio path. Choose 256 frames (5.33 ms) for rhythm-critical cues if `c12` confirms CPU headroom; default 512 balances syscall rate and latency.
- `sceAudioOutGetLastOutputTime` likely returns a timestamp in microseconds (guest process time in shadPS4), but units and epoch are **[UNKNOWN]**; use only after calibrating against `c12` logs. Do not use it for gameplay timing in MVP.
- Visual/rhythm sync: drive game state from the mixer's `frames_played` counter (atomic updated after each successful `sink.write`) and expose `AudioClock::now_frames()`. On host offline tests, `frames_played` is exact; on PS4, compare against video/FT frame count in `c12` and add a constant calibrated offset in the platform layer if needed.

## 6. Format support and recommendations

### 6.1 Original assets vs runtime formats

| Stage | Format | Notes |
|---|---|---|
| Original game (Windows UE5) | Cooked `.uasset` + `.ubulk` SoundWave data; UE5 AudioMixer/XAudio2 on Windows; BinkAudio/ADPCM/PCM/Ogg/Opus strings present | Decode offline in `a10`/`e03`; actual per-asset codec/sample rate pending a10. Do not ship or parse originals on PS4. |
| Conversion output (canonical) | **48 kHz, S16LE, mono or stereo PCM** in raw `.pcm`/`.dgsnd` or WAV + JSON manifest (`id`, path, frames, channels, sample_rate, loop points, source hash, category hint) | Recommended MVP format. All mixing at 48 kHz; no runtime resampler needed if sources are converted/resampled offline. |
| WAV (dev/short SFX) | PCM 16-bit stereo/mono 48 kHz, extensible PCM accepted | Use `dr_wav` (public domain/MIT-0, already shipped in OpenOrbis `samples/audio-wav/audio-wav/dr_wav.h`); convenient for tests and short SFX; stream-read for large files. |
| Ogg Vorbis (optional compressed BGM) | 48 kHz stereo/mono; decode on loader thread to PCM chunks | Use `stb_vorbis` (public domain) or libvorbis; measure decode CPU/memory on PS4 (`c12`). Good if decoded BGM PCM (31 tracks) is too large for distribution; keep decoded PCM as test oracle. Do **not** depend on `libSceVorbisDec` (no OpenOrbis header/stub). |
| AT9 / MP3 / AAC / FLAC | PS4 system decoders exist (`libSceAudiodec`, CPU variants) | Not recommended for initial port: OpenOrbis `Audiodec.h` structs are partially reversed, codec support requires extra system modules, and we still need PCM for software mixing. Decode FLAC/others offline if encountered. |
| Opus | PS4 `libSceOpusDec` in module table, no OpenOrbis header | Optional future; not MVP. |

### 6.2 Format recommendation

1. **MVP:** decode all 31 BGM tracks, SE cues, and voice lines offline to 48 kHz S16LE PCM; store as packed raw PCM files + manifest (or WAV for small clips). Stream BGM chunks (2,048 frames); preload short SE/Voice clips. This gives deterministic host/PS4 bit-exact output, zero runtime codec risk, and minimal CPU in the audio thread.
2. **If package size is unacceptable:** keep PCM for SE/Voice, switch BGM (largest files) to Ogg Vorbis decoded by `stb_vorbis` on the loader thread; keep a `PcmDecoder`/`VorbisDecoder` interface behind the stream loader and run the same mixer golden tests on decoded PCM.
3. **Never** put a general-purpose resampler in the realtime mixer for MVP; resample offline to 48 kHz. If runtime pitch variation is added later, use integer/linear interpolation on preloaded short SFX only and document its output difference.
4. Mono assets: either duplicate to both channels (center) or pan with equal-power `cos/sin`; manifest should mark `channels`; test both paths.

## 7. Host fallback and test strategy

### 7.1 Host backends

- **`WavFileSink` (offline golden mode):** writes 48 kHz S16LE stereo WAV; `NullSink` advances exactly `block_frames` per tick with no wall-clock pacing. Both are CI-safe on Linux/Windows.
- **Optional live host sink:** SDL3 audio stream or miniaudio (single-header) behind the same `AudioSink::write` contract for manual play; never required by CI or tests.
- Compile the mixer core (`src/audio/*` per `d06`) for host and for PS4 (`Ps4AudioOutSink` only under `DG_PLATFORM_PS4`); keep platform includes out of core headers.

### 7.2 Automated tests (host + CI)

| Test group | Cases / acceptance |
|---|---|
| NID/config verification | `python tools/audio/verify_ps4_audio_nids.py` exits 0; assertions for `kSampleRate=48000`, block sizes in `{256..2048 step 256}`, `VOLUME_0DB=32768`. |
| Deterministic render | Scripted command timeline (BGM + 3 SE + Voice, category gain changes, fades) rendered via `NullSink` -> assert exact S16 byte hash against committed golden hash (hash stored in test, not raw audio); run twice and on Windows+Linux to prove determinism. |
| Mixing math | Unit tests: gain 0/0.5/1, `(slider/100)^2` curve, pan center/left/right, mono->stereo, float clamp boundaries (`-32768`, `32767`, `-1.0` -> `-32768`). |
| Voice management | SE pool exhaustion -> steal lowest priority/oldest; max per-cue concurrency; BGM crossfade A->B; Voice ducking attack/release; loop wrap at `loop_end_frame`; stop/finish events delivered once. |
| Streaming | Loader/mixer ring with tiny test files: prebuffer, EOF, loop, underrun (force starvation -> exact silence + counter increment), seek/stop flushes chunks without leaks; run under AddressSanitizer/TSan on host if available. |
| Realtime hygiene | Instrument `operator new` / allocator counter around `render_block()`: zero allocations; assert command queue full returns false without blocking; measure 512-frame render with 20 active voices on host < 1 ms (debug build target < 5 ms; PS4 budget 10.67 ms to be measured in c12). |
| Format tests | `dr_wav` decode of generated 48 kHz mono/stereo 16-bit and 24-bit/float WAV -> S16; 44.1 kHz file rejected or offline-resampled by conversion tool (not runtime mixer); Ogg decode (if enabled) matches PCM oracle within tolerance; corrupted/truncated file returns error event and silence. |
| PS4 compile-only CI | Cross-compile `Ps4AudioOutSink` against OpenOrbis v0.5.4 headers/stub `libSceAudioOut.so` and link test ELF in Linux CI (coordinate with `c03`/`c11`); host CI builds core tests with gcc/clang. The same clang++/ld.lld command shape in section 2.1 already compiles and links the official audio-wav sample on a Windows host (no PS4 run). |

### 7.3 PS4 hardware verification matrix (handoff to `c12`)

1. Init/open error paths: double `sceAudioOutInit` -> expect `0x8026000E`; invalid length (0, 100, 4096) -> `0x80260006`; wrong rate (44100) -> `0x80260008`; invalid format -> `0x80260007`; invalid pointer -> `0x80260004`.
2. Valid opens for `MAIN`, lengths 256/512/1024/2048, `S16_STEREO`, SYSTEM user; record actual handle values and port state (`GetPortState` output flags/channels).
3. Play 1 kHz stereo sine at 0 dBFS for 5 s over HDMI and headphone; confirm clean tone, no clipping/aliasing; verify `sceAudioOutOutput` return values and whether `NULL` drain is needed before each block.
4. Clock/latency: compare `frames_played` vs wall clock over 60 s; measure `GetLastOutputTime` units; check for drift/underruns at 256/512/1024 blocks with full mixer load (BGM + 8 SE + Voice).
5. Suspend/resume, route change/hotplug, system volume/OSD interaction, graceful `Close` + re-open in one process.
6. CPU/memory: render time per block on PS4, stream decode CPU if Ogg, memory per stream slot.

## 8. Verified vs unknown

| Claim | Status | Evidence |
|---|---|---|
| PS4 has `libSceAudioOut` with `sceAudioOutInit/Open/Output/Close/SetVolume/GetPortState/GetLastOutputTime/GetSystemState` | **[CONFIRMED]** | OpenOrbis master headers + release `libSceAudioOut.so` + audio-wav sample + NID check. |
| OpenOrbis audio-wav sample plays 48 kHz S16 stereo through MAIN port with SYSTEM user, 256-frame blocks, linking `-lSceAudioOut -lSceUserService` | **[CONFIRMED]** | sample `main.cpp`, `Makefile`, `README.md`. |
| OpenOrbis audio-wav sample compiles and links against v0.5.4 headers/libs with clang 20 + ld.lld | **[CONFIRMED compile/link only]** | c10 host cross-build: 77,240-byte object; 169,984-byte PIE ELF SHA-256 `95FAD024A632DA8D385F37C9D05EC9BB137D68DD400B268463D212E672667EA1`; not executed on PS4. |
| Required NID mappings in section 3.2 | **[CONFIRMED cross-source]** (not Sony docs) | Computed via SHA1+salt; `tools/audio/verify_ps4_audio_nids.py` verifies 23 curated symbols and 71/71 shadPS4 audioout RegisterLib exports, 10/10 required match fpPS4 u64. |
| AudioOut2 is PS5-only and not in PS4 12.52 module table | **[CONFIRMED]** | shadPS4 `sysmodule_table.h` (310 modules, no AudioOut2); sharpemu/ps5-payload-dev treat AudioOut2 as PS5. |
| No PS4 GCM audio API | **[CONFIRMED negative]** | OpenOrbis headers list `GnmDriver` graphics only; PS4 12.52 module list has separate audio libraries. |
| Port types other than MAIN; length limits 256..2048 step 256; only 48000 Hz accepted; error code table; volume scale 32768 | **[THIRD-PARTY]** | shadPS4 `audioout.h/.cpp`, fpPS4 `ps4_libsceaudioout.pas`; not in OpenOrbis header docs. |
| Original game uses UE5 AudioMixer/XAudio2, not Wwise/FMOD; 31 BGM pairs, 11 END voice pairs, SC_Master/BGM/SE/Voice assets | **[CONFIRMED]** | String scans of original exe/utoc (counts above); codec/sample-rate per asset pending a10/e03. |
| `sceAudioOutOutput(handle, block)` blocking/queue semantics and actual latency | **[UNKNOWN]** | Needs `c12` hardware test; design tolerates blocking or immediate return. |
| `sceAudioOutOutput(handle, NULL)` drains; behavior across firmware | **[UNKNOWN on hardware]** (sample says wait; fpPS4 no-op) | OpenOrbis sample comment; implement drain only at shutdown. |
| `sceAudioOutGetLastOutputTime` units/epoch | **[UNKNOWN]** | Not documented in OpenOrbis; shadPS4 uses guest time; do not rely in MVP. |
| Suspend/resume, route change, system UI focus behavior | **[UNKNOWN]** | `c12` matrix; fallback close/reopen on resume if needed. |
| `sceAudioOutMastering*` availability/behavior and whether it should replace software limiter | **[UNKNOWN]** | Structs/prototypes not in OpenOrbis headers; skip initially. |
| OpenOrbis std::thread / C++ threading works on PS4 and is safe for audio thread | **[CONFIRMED]** | OpenOrbis CHANGELOG v0.5 notes C++ threading support; exact realtime priority control still **[UNKNOWN]**. |
| Source audio codecs/sample rates/durations, decoded BGM footprint, Ogg decode CPU on PS4 | **[UNKNOWN]** | Pending `a10`/`e03` inventory and `c12` profiling. |
| Whether system volume affects our software-mixed MAIN port normally | **[UNKNOWN]** | Hardware test (c12); expected yes since AudioOut is system mixer input. |

## 9. Handoff / Next steps

- **`d06` (audio mixer core):** implement `AudioMixer` + `AudioSink` per sections 5.1-5.5 as pure C++ with `WavFileSink`/`NullSink`; keep deterministic block math and golden tests; expose `frames_played`, command/event SPSC rings, category gains, streaming ring interface. Reuse script/data in this doc for constants and NID table if any PS4 stub debug needed.
- **`e03` / `a10` (asset pipeline):** decode original UE5 SoundWave payloads offline to 48 kHz S16LE PCM + manifest; record per-asset sample rate/channels/duration/size and BGM total footprint; expose `bgm010..bgm210`, `END_*_VOICE`, SE cue IDs; decide whether Ogg Vorbis is required for packaging based on measured size.
- **`b12` (cue table):** map original `SC_*`/`CS_*` cues to converted IDs, loop/once flags, category, default gain/ducking; feed manifest.
- **`c03`/`c11` (OpenOrbis build/CI):** add `-lSceAudioOut -lSceUserService` to PS4 link line; compile `Ps4AudioOutSink` against OpenOrbis v0.5.4 in Linux CI; add a tiny `audio_smoke` ELF that opens MAIN 512/S16/48k and writes 1 s silence (no asset needed).
- **`c12` (hardware telemetry):** execute section 7.3 matrix; capture return codes, handle values, port state, latency/drift, underrun/CPU stats, suspend/resume behavior; report which unknowns above become verified and tune block size/thread priority.
- **Integrator:** merge `tools/audio/verify_ps4_audio_nids.py` + `docs/ps4/audio_backend.md`; do not merge this branch's doc with raw game data (none committed).

## 10. References

- OpenOrbis PS4 Toolchain, master commit `0a1aaf9dd4a92695538bdeb09fb056d06dd11725`: `include/orbis/AudioOut.h`, `include/orbis/_types/audio_out.h`, `include/orbis/UserService.h`, `include/orbis/_types/user.h`, `include/orbis/Audiodec.h`, `include/orbis/Audio3d.h`, `samples/audio-wav/*`. Release v0.5.4 `toolchain-llvm-18.tar.gz` SHA-256 `3C7CD5BB593CA74FA1C13FD59F3938DC0FC07985167F7275063019E63ABE4526`; hashes of inspected files in section 2.1.
- shadPS4 commit `c8cca1063f9f821761dde6dbda08a19781f121de`: `src/core/libraries/audio/audioout.h`, `audioout.cpp`, `sdl_audio_out.cpp`; `src/core/libraries/sysmodule/sysmodule_table.h`; `src/core/kernel/nid.h`; `src/core/libraries/system/userservice.cpp`.
- fpPS4 commit `04cefd43e6fddd1ab033e7980cd356d14c964905`: `src/audio/ps4_libsceaudioout.pas`.
- ps4-payload-dev/sdk commit `ec404898c2829712d9b774cbf5ee6ad5c388a949`: `crt/nid.c`, `host/bin/orbis-nid.c`.
- ps5-payload-dev/sdk commit `ca939c8d983adfce23df9d58d803695452424e3b`: `sce_stubs/libSceAudioOut.c` (AudioOut2 entries).
- sharpemu/sharpemu commit `620047a752e8e25dc75a413e25d29ec3a9eca98f`: `src/SharpEmu.Libs/Audio/AudioOut2Exports.cs`.
- Original game cache `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` (not committed): executable and `.utoc` scans summarized in section 4.
- Repo verification tool: `tools/audio/verify_ps4_audio_nids.py`.
