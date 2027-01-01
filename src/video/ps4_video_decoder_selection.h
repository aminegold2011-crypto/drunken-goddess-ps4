// Decode-backend selection policy for PS4 video playback.
//
// c09 (docs/ps4/video_playback.md) established:
//   * v1 primary path: host-prepared 720p H.264/AAC derived pack decoded by a
//     minimal software decoder (FFmpeg or the self-contained in-tree OpenH264
//     subset, task p25), presented through sceVideoOut and clocked by
//     sceAudioOut.
//   * sceVideodec2 GPU decode is an optional tier that requires a privileged
//     GoldHEN module load and reverse-engineered private structs; it is not a
//     proven dependency for unprivileged homebrew and must always fall back to
//     software.
//   * sceAvPlayer is rejected as a dependency: OpenOrbis ships only
//     parameterless void declarations (include/orbis/AvPlayer.h) and public
//     on-device evidence reports zero decoded frames (entitlement wall).
//
// This module keeps that policy host-testable and independent of any PS4 API.
#pragma once

#include <string>

namespace dg::video {

enum class Ps4DecodeBackend {
  Unavailable,
  Auto,
  SoftwareFfmpeg,
  SoftwareOpenH264,
  HardwareVideodec2,
  AvPlayer,
};

struct Ps4VideoBackendAvailability {
  bool softwareFfmpeg = false;
  bool softwareOpenH264 = false;
  bool hardwareVideodec2 = false;
  bool avPlayer = false;
  std::string softwareDetail;
  std::string softwareOpenH264Detail;
  std::string hardwareDetail;
  std::string avPlayerDetail;
};

struct Ps4DecodeSelection {
  Ps4DecodeBackend backend = Ps4DecodeBackend::Unavailable;
  bool usedFallback = false;
  std::string reason;
};

const char* ps4DecodeBackendName(Ps4DecodeBackend backend) noexcept;

// Resolves the requested backend against runtime/build availability.
//
// Policy:
//   * Auto prefers HardwareVideodec2 when available, otherwise software.
//     Between software decoders, Auto keeps FFmpeg first when it is compiled
//     in (c09 primary) and otherwise selects the self-contained OpenH264
//     subset. Auto never chooses AvPlayer because c09 rejected it.
//   * An explicit HardwareVideodec2 request falls back to the available
//     software decoder (FFmpeg, else OpenH264) when allowSoftwareFallback is
//     true; when false an unavailable hardware request resolves to
//     Unavailable with the same diagnostic.
//   * Explicit software requests never silently upgrade to hardware and never
//     switch to the other software decoder.
//   * An explicit AvPlayer request succeeds only when the caller advertised
//     availability (which default builds must leave false until on-device
//     evidence exists); otherwise Unavailable with a rejection reason.
Ps4DecodeSelection selectPs4DecodeBackend(
    Ps4DecodeBackend requested, const Ps4VideoBackendAvailability& availability,
    bool allowSoftwareFallback = true);

}  // namespace dg::video
