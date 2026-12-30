// PS4 AudioOut cookbook snippet: process init, MAIN stereo port open, volume,
// blocking block output, NULL drain and close.
//
// Compile-checked against OpenOrbis v0.5.4 <orbis/AudioOut.h>,
// <orbis/UserService.h> and <orbis/_types/audio_out.h> (console-PENDING).
// Mirrors
//   - samples/audio-wav/audio-wav/main.cpp (OpenOrbis v0.5.4)
//   - src/audio/ps4_audio_out_backend/ps4_audio_out.cpp (s02/c10/s11)
//   - docs/ps4/audio_backend.md (pins, constants and error table).
//
// Pins: OpenOrbis toolchain v0.5.4
//   (toolchain-llvm-18.tar.gz SHA-256
//    3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526)
//   AudioOut.h SHA-256 a1832e3033f032b0630c2d5b6e5a897150a0ec4f27c5e7ee299ad66a69211348
// Link libraries: -lSceAudioOut -lSceUserService -lkernel.
#include <orbis/AudioOut.h>
#include <orbis/UserService.h>

#include <cstdint>

static_assert(ORBIS_AUDIO_OUT_PORT_TYPE_MAIN == 0, "MAIN port constant changed");
static_assert(ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO == 1,
              "S16 stereo format constant changed");
static_assert(ORBIS_USER_SERVICE_USER_ID_SYSTEM == 0xFF, "system user id changed");

namespace {

// Block length (frames per channel), sample rate and format. OpenOrbis
// declares the types but not these limits: 48000 Hz + S16 stereo are
// CONFIRMED by the audio-wav sample; the allowed block sizes
// 256..2048 in steps of 256, hardware volume 0..32768 and the 0x8026xxxx error
// table are THIRD-PARTY (shadPS4/fpPS4, see docs/ps4/audio_backend.md) until
// verified on hardware. The repo default is 1024 frames (~21.33 ms).
constexpr uint32_t kCookbookBlockFrames = 1024;
constexpr uint32_t kCookbookSampleRate = 48000;
constexpr int32_t kCookbookVolume0Db = 32768;        // third-party
constexpr int32_t kCookbookVolumeFlagsStereo = 3;    // L=1 | R=2, third-party
constexpr int32_t kCookbookAlreadyInit = static_cast<int32_t>(0x8026000Eu);

bool audioout_error_is(int32_t rc, uint32_t code) {
  return rc < 0 && static_cast<uint32_t>(rc) == code;
}

}  // namespace

// Process-global init. sceAudioOutInit() is called once per process; the
// OpenOrbis header has no Term function. The audio-wav sample calls
// sceUserServiceInitialize(NULL) first and ignores its return value.
extern "C" int dg_cookbook_audioout_init() {
  (void)sceUserServiceInitialize(nullptr);
  const int32_t rc = sceAudioOutInit();
  if (rc == 0 ||
      audioout_error_is(rc, static_cast<uint32_t>(kCookbookAlreadyInit))) {
    return 0;
  }
  return rc;
}

// Opens one MAIN port as 48 kHz 16-bit signed stereo, 1024-frame blocks, and
// sets port volume to 0 dB (32768) on both channels. Returns the port handle
// (>= 0) on success or a negative error code (OpenOrbis sample checks <= 0,
// but valid handles start at 0 on some runtimes; treat only rc < 0 as error).
extern "C" int32_t dg_cookbook_audioout_open() {
  const int32_t handle = sceAudioOutOpen(
      ORBIS_USER_SERVICE_USER_ID_SYSTEM, ORBIS_AUDIO_OUT_PORT_TYPE_MAIN, 0,
      kCookbookBlockFrames, kCookbookSampleRate,
      ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO);
  if (handle < 0) {
    return handle;
  }
  int32_t volumes[2] = {kCookbookVolume0Db, kCookbookVolume0Db};
  const int32_t vrc = sceAudioOutSetVolume(handle, kCookbookVolumeFlagsStereo, volumes);
  if (vrc < 0) {
    (void)sceAudioOutClose(handle);
    return vrc;
  }
  return handle;
}

// Submits one block of kCookbookBlockFrames interleaved stereo S16 frames
// (1024 * 2 int16 = 4096 bytes) to the port. Output blocks: the next block
// should use a separate buffer. Returns >= 0 on success (frames queued) or
// a negative error code. Must not be called concurrently on the same handle
// with a different buffer layout; a single dedicated audio thread drives it.
extern "C" int32_t dg_cookbook_audioout_output(int32_t handle,
                                               const int16_t* interleaved_stereo) {
  if (handle < 0 || interleaved_stereo == nullptr) {
    return static_cast<int32_t>(0x80260004u);  // INVALID_POINTER (third-party)
  }
  return sceAudioOutOutput(handle, interleaved_stereo);
}

// Drain: the audio-wav sample passes NULL to sceAudioOutOutput to wait for
// queued output completion. Call after the audio thread has stopped, before
// closing the port.
extern "C" int32_t dg_cookbook_audioout_drain(int32_t handle) {
  if (handle < 0) {
    return static_cast<int32_t>(0x80260003u);  // INVALID_PORT (third-party)
  }
  return sceAudioOutOutput(handle, nullptr);
}

extern "C" int32_t dg_cookbook_audioout_close(int32_t handle) {
  if (handle < 0) {
    return 0;
  }
  return sceAudioOutClose(handle);
}

// Symbolic names for the signed libSceAudioOut error codes. The 0x8026xxxx
// table is THIRD-PARTY (shadPS4/fpPS4) evidence, not present in OpenOrbis
// headers; see docs/ps4/audio_backend.md and the repo's
// ps4AudioOutErrorName() (src/audio/include/dg/audio/ps4_audio_out_backend.hpp).
extern "C" const char* dg_cookbook_audioout_error_name(int32_t error) {
  switch (static_cast<uint32_t>(error)) {
    case 0x80260001u: return "NOT_OPENED";
    case 0x80260002u: return "BUSY";
    case 0x80260003u: return "INVALID_PORT";
    case 0x80260004u: return "INVALID_POINTER";
    case 0x80260005u: return "PORT_FULL";
    case 0x80260006u: return "INVALID_SIZE";
    case 0x80260007u: return "INVALID_FORMAT";
    case 0x80260008u: return "INVALID_SAMPLE_FREQ";
    case 0x80260009u: return "INVALID_VOLUME";
    case 0x8026000Au: return "INVALID_PORT_TYPE";
    case 0x8026000Cu: return "INVALID_CONF_TYPE";
    case 0x8026000Du: return "OUT_OF_MEMORY";
    case 0x8026000Eu: return "ALREADY_INIT";
    case 0x8026000Fu: return "NOT_INIT";
    case 0x80260010u: return "MEMORY";
    case 0x80260011u: return "SYSTEM_RESOURCE";
    case 0x80260012u: return "TRANS_EVENT";
    case 0x80260013u: return "INVALID_FLAG";
    case 0x80260014u: return "INVALID_MIXLEVEL";
    case 0x80260015u: return "INVALID_ARG";
    case 0x80260016u: return "INVALID_PARAM";
    default: return "UNKNOWN";
  }
}
