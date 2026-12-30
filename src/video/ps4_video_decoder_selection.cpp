#include "ps4_video_decoder_selection.h"

namespace dg::video {
namespace {

std::string withDetail(const std::string& base, const std::string& detail) {
  if (detail.empty()) {
    return base;
  }
  return base + ": " + detail;
}

bool anySoftwareAvailable(const Ps4VideoBackendAvailability& availability) {
  return availability.softwareFfmpeg || availability.softwareOpenH264;
}

Ps4DecodeSelection selectSoftware(
    Ps4DecodeBackend backend, const std::string& baseReason,
    const std::string& detail) {
  Ps4DecodeSelection result;
  result.backend = backend;
  result.reason = withDetail(baseReason, detail);
  return result;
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
    case Ps4DecodeBackend::SoftwareOpenH264:
      return "software-openh264";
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
      result = selectSoftware(
          Ps4DecodeBackend::SoftwareFfmpeg,
          "auto selected software-ffmpeg (primary v1 path; hardware decode "
          "not available/unproven)",
          availability.softwareDetail);
      if (!availability.hardwareDetail.empty()) {
        result.reason += "; hardware: " + availability.hardwareDetail;
      }
      return result;
    }
    if (availability.softwareOpenH264) {
      result = selectSoftware(
          Ps4DecodeBackend::SoftwareOpenH264,
          "auto selected software-openh264 (self-contained software path; "
          "FFmpeg hook not built and hardware decode unavailable/unproven)",
          availability.softwareOpenH264Detail);
      if (!availability.hardwareDetail.empty()) {
        result.reason += "; hardware: " + availability.hardwareDetail;
      }
      return result;
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason =
        "no PS4 decode backend available: no software decoder (FFmpeg or "
        "OpenH264) is built and hardware-videodec2 is unavailable/unproven";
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
    if (anySoftwareAvailable(availability) && allowSoftwareFallback) {
      if (availability.softwareFfmpeg) {
        result = selectSoftware(
            Ps4DecodeBackend::SoftwareFfmpeg,
            "hardware-videodec2 unavailable/unproven; fell back to "
            "software-ffmpeg (c09 primary path)",
            availability.hardwareDetail);
      } else {
        result = selectSoftware(
            Ps4DecodeBackend::SoftwareOpenH264,
            "hardware-videodec2 unavailable/unproven; fell back to "
            "software-openh264 (self-contained software path)",
            availability.hardwareDetail);
      }
      result.usedFallback = true;
      return result;
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason = withDetail(
        anySoftwareAvailable(availability)
            ? "hardware-videodec2 unavailable/unproven and software fallback "
              "was disabled by the caller"
            : "hardware-videodec2 unavailable/unproven and software-ffmpeg "
              "is not available",
        availability.hardwareDetail);
    return result;
  }

  if (requested == Ps4DecodeBackend::SoftwareFfmpeg) {
    if (availability.softwareFfmpeg) {
      return selectSoftware(Ps4DecodeBackend::SoftwareFfmpeg,
                            "explicit software-ffmpeg request is available",
                            availability.softwareDetail);
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason = withDetail(
        "software-ffmpeg decoder was requested but is not built/available",
        availability.softwareDetail);
    return result;
  }

  if (requested == Ps4DecodeBackend::SoftwareOpenH264) {
    if (availability.softwareOpenH264) {
      return selectSoftware(
          Ps4DecodeBackend::SoftwareOpenH264,
          "explicit software-openh264 request is available",
          availability.softwareOpenH264Detail);
    }
    result.backend = Ps4DecodeBackend::Unavailable;
    result.reason = withDetail(
        "software-openh264 decoder was requested but is not built/available",
        availability.softwareOpenH264Detail);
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
