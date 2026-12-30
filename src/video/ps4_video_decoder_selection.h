// Decode-backend selection policy for PS4 video playback.
//
// c09 (docs/ps4/video_playback.md) established:
//   * v1 primary path: host-prepared 720p H.264/AAC derived pack decoded by a
//     minimal FFmpeg software decoder, presented through sceVideoOut and
//     clocked by sceAudioOut.
//   * sceVideodec2 GPU decode is an optional tier that requires a privileged
//     GoldHEN module load and reverse-engineered private structs; it is not a
//     proven dependency for unprivileged homebrew and must always fall back to
//     software.
//   * sceAvPlayer is rejected as a dependency: OpenOrbis ships only empty
//     void stubs (include/orbis/AvPlayer.h) and public on-device evidence
//     reports zero decoded frames (entitlement wall).
//
// This module keeps that policy host-testable and independent of any PS4 API.
#pragma once

#include <string>

namespace dg::video {

enum class Ps4DecodeBackend {
  Unavailable,
  Auto,
  SoftwareFfmpeg,
  HardwareVideodec2,
  AvPlayer,
};

struct Ps4VideoBackendAvailability {
  bool softwareFfmpeg = false;
  bool hardwareVideodec2 = false;
  bool avPlayer = false;
  std::string softwareDetail;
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
//     Auto never chooses AvPlayer because c09 rejected it as a dependency.
//   * An explicit HardwareVideodec2 request falls back to SoftwareFfmpeg when
//     software is available and fallback is permitted by the caller
//     (allowSoftwareFallback=true) or always? The caller passes
//     allowSoftwareFallback separately; when false an unavailable hardware
//     request resolves to Unavailable with the same diagnostic.
//   * An explicit SoftwareFfmpeg request never silently upgrades to hardware.
//   * An explicit AvPlayer request succeeds only when the caller advertised
//     availability (which default builds must leave false until on-device
//     evidence exists); otherwise Unavailable with a rejection reason.
Ps4DecodeSelection selectPs4DecodeBackend(
    Ps4DecodeBackend requested, const Ps4VideoBackendAvailability& availability,
    bool allowSoftwareFallback = true);

}  // namespace dg::video
