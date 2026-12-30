#include "ps4_video_decoder_selection.h"

namespace dg::video {
namespace {

std::string withDetail(const std::string& base, const std::string& detail) {
  if (detail.empty()) {
    return base;
  }
  return base + ": " + detail;
}

}  // namespace

const char* ps4DecodeBackendName(Ps4DecodeBackend backend) noexcept {
  switch (backend) {
    case Ps4DecodeBackend::Unavailable:
      return "unavailable";
    case Ps4DecodeBackend::Auto:
      return "auto";
    case Ps4DecodeBackend::SoftwareFfmpeg:
      return "software-ffmpeg";
    case Ps4DecodeBackend::HardwareVideodec2:
      return "hardware-videodec2";
    case Ps4DecodeBackend::AvPlayer:
      return "avplayer";
  }
  return "unknown";
}

Ps4DecodeSelection selectPs4DecodeBackend(
    Ps4DecodeBackend requested, const Ps4VideoBackendAvailability& availability,
    bool allowSoftwareFallback) {
  Ps4DecodeSelection result;

  if (requested == Ps4DecodeBackend::Auto) {
    if (availability.hardwareVideodec2) {
      result.backend = Ps4DecodeBackend::HardwareVideodec2;
      result.reason = withDetail(
          "auto selected hardware-videodec2 because the optional tier is "
          "available",
          availability.hardwareDetail);
      return result;
    }
    if (availability.softwareFfmpeg) {
      result.backend = Ps4DecodeBackend::SoftwareFfmpeg;
      result.reason = withDetail(
          "auto selected software-ffmpeg (primary v1 path; hardware decode not "
          "available/unproven)",
          availability.softwareDetail);
      if (!availability.hardwareDetail.empty()) {
        result.reason += "; hardware: " + availability.hardwareDetail;
      }
      return result;
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason =
        "no PS4 decode backend available: software FFmpeg hook is not built "
        "and hardware-videodec2 is unavailable/unproven";
    return result;
  }

  if (requested == Ps4DecodeBackend::HardwareVideodec2) {
    if (availability.hardwareVideodec2) {
      result.backend = Ps4DecodeBackend::HardwareVideodec2;
      result.reason = withDetail(
          "explicit hardware-videodec2 request is available",
          availability.hardwareDetail);
      return result;
    }
    if (availability.softwareFfmpeg && allowSoftwareFallback) {
      result.backend = Ps4DecodeBackend::SoftwareFfmpeg;
      result.usedFallback = true;
      result.reason = withDetail(
          "hardware-videodec2 unavailable/unproven; fell back to "
          "software-ffmpeg (c09 primary path)",
          availability.hardwareDetail);
      return result;
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason = withDetail(
        availability.softwareFfmpeg
            ? "hardware-videodec2 unavailable/unproven and software fallback "
              "was disabled by the caller"
            : "hardware-videodec2 unavailable/unproven and software-ffmpeg "
              "is not available",
        availability.hardwareDetail);
    return result;
  }

  if (requested == Ps4DecodeBackend::SoftwareFfmpeg) {
    if (availability.softwareFfmpeg) {
      result.backend = Ps4DecodeBackend::SoftwareFfmpeg;
      result.reason = withDetail(
          "explicit software-ffmpeg request is available",
          availability.softwareDetail);
      return result;
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason = withDetail(
        "software-ffmpeg decoder was requested but is not built/available",
        availability.softwareDetail);
    return result;
  }

  if (requested == Ps4DecodeBackend::AvPlayer) {
    if (availability.avPlayer) {
      result.backend = Ps4DecodeBackend::AvPlayer;
      result.reason = withDetail(
          "explicit sceAvPlayer request is available (requires on-device "
          "proof; c09 rejected it as a default dependency)",
          availability.avPlayerDetail);
      return result;
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason = withDetail(
        "sceAvPlayer rejected: OpenOrbis AvPlayer.h contains only empty void "
        "stubs and public on-device evidence reports 0 decoded frames "
        "(entitlement wall, c09 section 4.3)",
        availability.avPlayerDetail);
    return result;
  }

  result.backend = Ps4DecodeBackend::Unavailable;
  result.reason = "invalid decode backend request";
  return result;
}

}  // namespace dg::video
