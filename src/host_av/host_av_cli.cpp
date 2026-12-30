// Host real A/V playback CLI (p74).
//
// Subcommands:
//   info                                  backend + staged cache diagnostics
//   movie <key> [--wav out.wav] ...       play a real converted MP4 movie
//   cues [--wav out.wav]                  exercise real BGM/SE/Voice cue semantics
//   bgm-loop                              play a real 60.9 s BGM through one full loop
//
// All output is key=value lines (stable keys for smoke scripts/reports).
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "dg/audio/wav_io.hpp"
#include "host_av/host_av_player.h"
#include "host_av/host_movie_audio.h"
#include "video/host_mp4_source.h"

#ifndef DG_HOST_AV_REPO_ROOT
#define DG_HOST_AV_REPO_ROOT "."
#endif

namespace {

using dg::host_av::HostAvFrame;
using dg::host_av::HostAvPlayer;
using dg::host_av::HostAvPlayerConfig;
using dg::host_av::HostAvStats;

struct Args {
  std::vector<std::string> tokens[2];  // positional + option pairs kept simple
  std::map<std::string, std::string> opts;
  std::vector<std::string> positional;
};

std::string fmt6(double v) {
  std::ostringstream out;
  out << std::fixed << std::setprecision(6) << v;
  return out.str();
}

std::vector<std::string> firstLines(const std::vector<std::string>& argv,
                                    const std::string& envName) {
  std::vector<uint8_t> bytes;
  int exitCode = -1;
  std::string error;
  if (!dg::video::runHostProcessCapture(argv, &bytes, &exitCode, &error, 1u << 20)) {
    return {"unavailable: " + error};
  }
  if (exitCode != 0) {
    return {"unavailable: exit " + std::to_string(exitCode)};
  }
  std::vector<std::string> lines;
  std::string text(reinterpret_cast<const char*>(bytes.data()), bytes.size());
  std::istringstream in(text);
  std::string line;
  while (std::getline(in, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (!line.empty()) lines.push_back(line);
    if (lines.size() >= 2) break;
  }
  if (lines.empty()) lines.push_back(envName + " produced no output");
  return lines;
}

HostAvPlayerConfig baseConfig(const Args& args) {
  HostAvPlayerConfig cfg;
  cfg.cacheRoot = args.opts.count("cache") ? args.opts.at("cache")
                                           : dg::host_av::defaultHostAvCacheRoot();
  cfg.repoRoot = args.opts.count("repo") ? args.opts.at("repo")
                                         : std::string(DG_HOST_AV_REPO_ROOT);
  if (args.opts.count("app0-root")) cfg.app0RootOverride = args.opts.at("app0-root");
  if (args.opts.count("ffmpeg")) cfg.mp4.ffmpegPath = args.opts.at("ffmpeg");
  if (args.opts.count("ffprobe")) cfg.mp4.ffprobePath = args.opts.at("ffprobe");
  if (args.opts.count("block-frames")) {
    cfg.blockFrames = static_cast<uint32_t>(
        std::strtoul(args.opts.at("block-frames").c_str(), nullptr, 10));
  }
  if (args.opts.count("no-cue")) cfg.enableCueAudio = false;
  if (args.opts.count("no-pack-sha")) cfg.verifyPackSha256 = false;
  return cfg;
}

double optDouble(const Args& args, const std::string& key, double fallback) {
  const auto it = args.opts.find(key);
  if (it == args.opts.end()) return fallback;
  return std::atof(it->second.c_str());
}

int optInt(const Args& args, const std::string& key, int fallback) {
  const auto it = args.opts.find(key);
  if (it == args.opts.end()) return fallback;
  return std::atoi(it->second.c_str());
}

void printStats(const HostAvStats& s) {
  std::cout << "steps=" << s.frames << "\n";
  std::cout << "preloads=" << s.preloads << "\n";
  std::cout << "preload_failures=" << s.preloadFailures << "\n";
  std::cout << "plays=" << s.plays << "\n";
  std::cout << "pauses=" << s.pauses << "\n";
  std::cout << "stops=" << s.stops << "\n";
  std::cout << "seeks=" << s.seeks << "\n";
  std::cout << "video_frames_presented=" << s.videoFramesPresented << "\n";
  std::cout << "video_loops=" << s.videoLoops << "\n";
  std::cout << "video_ends=" << s.videoEnds << "\n";
  std::cout << "audio_blocks=" << s.audioBlocks << "\n";
  std::cout << "audio_frames_rendered=" << s.audioFramesRendered << "\n";
  std::cout << "audio_driven_clock_updates=" << s.audioDrivenClockUpdates << "\n";
  std::cout << "platform_fallback_updates=" << s.platformFallbackUpdates << "\n";
  std::cout << "stall_fallbacks=" << s.stallFallbacks << "\n";
  std::cout << "hard_resyncs=" << s.hardResyncs << "\n";
  std::cout << "video_audio_driven_updates=" << s.videoAudioDrivenUpdates << "\n";
  std::cout << "video_wall_driven_updates=" << s.videoWallDrivenUpdates << "\n";
  std::cout << "video_audio_fallback_updates=" << s.videoAudioFallbackUpdates << "\n";
  std::cout << "max_abs_drift_seconds=" << fmt6(s.maxAbsDriftSeconds) << "\n";
  std::cout << "max_abs_residual_seconds=" << fmt6(s.maxAbsResidualSeconds) << "\n";
  std::cout << "peak_movie_audio=" << fmt6(s.peakMovieAudio) << "\n";
  std::cout << "peak_cue_audio=" << fmt6(s.peakCueAudio) << "\n";
  std::cout << "peak_mixed=" << fmt6(s.peakMixed) << "\n";
  std::cout << "clipped_output_samples=" << s.clippedOutputSamples << "\n";
  std::cout << "movie_audio_decode_frames=" << s.movieAudioDecodeFrames << "\n";
  std::cout << "movie_audio_trim_frames=" << s.movieAudioTrimFrames << "\n";
  std::cout << "cue_initialized=" << (s.cueAudioInitialized ? 1 : 0) << "\n";
  std::cout << "cue_play_ok=" << s.cueAudio.playOk << "\n";
  std::cout << "cue_play_failures=" << s.cueAudio.playFailures << "\n";
  std::cout << "cue_asset_unavailable=" << s.cueAudio.assetUnavailable << "\n";
  std::cout << "cue_commands_enqueued=" << s.cueAudio.commandsEnqueued << "\n";
  std::cout << "cue_commands_applied=" << s.cueAudio.commandsApplied << "\n";
  std::cout << "cue_commands_dropped=" << s.cueAudio.commandsDropped << "\n";
  std::cout << "cue_render_exceptions=" << s.cueAudio.renderExceptions << "\n";
  std::cout << "cue_bgm_duck_factor=" << fmt6(s.cueAudio.bgmDuckFactor) << "\n";
}

void printCapture(const HostAvPlayer& player) {
  const auto& c = player.capture();
  std::cout << "capture_uploads=" << c.uploads() << "\n";
  std::cout << "capture_upload_failures=" << c.uploadFailures() << "\n";
  std::cout << "capture_unique_frame_hashes=" << c.uniqueFrameHashes() << "\n";
  std::cout << "capture_repeated_uploads=" << c.repeatedFrameUploads() << "\n";
  std::cout << "capture_closed_calls=" << c.closedCalls() << "\n";
  std::cout << "capture_first_frame_hash=" << c.firstFrameHash() << "\n";
  std::cout << "capture_last_frame_hash=" << c.lastFrameHash() << "\n";
  std::cout << "capture_last_width=" << c.lastWidth() << "\n";
  std::cout << "capture_last_height=" << c.lastHeight() << "\n";
  std::cout << "capture_last_frame_index=" << c.lastFrameIndex() << "\n";
  std::cout << "capture_last_size_bytes=" << c.lastSizeBytes() << "\n";
  std::cout << "capture_last_mean_luma=" << fmt6(c.lastMeanLuma()) << "\n";
  const auto rgba = c.lastRgba0();
  std::cout << "capture_last_rgba0=" << static_cast<int>(rgba[0]) << ","
            << static_cast<int>(rgba[1]) << ","
            << static_cast<int>(rgba[2]) << ","
            << static_cast<int>(rgba[3]) << "\n";
}

int cmdInfo(const Args& args) {
  const std::string cache =
      args.opts.count("cache") ? args.opts.at("cache")
                               : dg::host_av::defaultHostAvCacheRoot();
  const std::string repo = args.opts.count("repo")
                               ? args.opts.at("repo")
                               : std::string(DG_HOST_AV_REPO_ROOT);
  const std::string ffmpeg = args.opts.count("ffmpeg") ? args.opts.at("ffmpeg")
                                                       : "ffmpeg";
  const std::string ffprobe = args.opts.count("ffprobe")
                                  ? args.opts.at("ffprobe")
                                  : "ffprobe";
  std::cout << "mode=info\n";
  std::cout << "cache_dir=" << cache << "\n";
  std::cout << "cache_usable=" << (dg::host_av::hostAvCacheLooksUsable(cache) ? 1 : 0)
            << "\n";
  std::cout << "repo_root=" << repo << "\n";
  for (const auto& line : firstLines({ffmpeg, "-version"}, "ffmpeg")) {
    std::cout << "ffmpeg=" << line << "\n";
  }
  for (const auto& line : firstLines({ffprobe, "-version"}, "ffprobe")) {
    std::cout << "ffprobe=" << line << "\n";
  }
  for (const char* rel :
       {"manifest.json", "packs/audio.dgpack", "packs/audio_se.dgpack",
        "packs/audio_bgm.dgpack", "packs/audio_voice.dgpack",
        "video/movie_00.mp4", "video/movie_01.mp4", "video/movie_04.mp4",
        "video/movie_51.mp4"}) {
    std::error_code ec;
    const auto path = std::filesystem::path(cache) / rel;
    const bool exists = std::filesystem::is_regular_file(path, ec);
    std::cout << "cache_file_" << rel << "="
              << (exists ? std::to_string(std::filesystem::file_size(path, ec))
                         : std::string("missing"))
              << "\n";
  }
  return 0;
}

int cmdMovie(const Args& args) {
  if (args.positional.size() < 2) {
    std::cerr << "usage: dg_host_av_cli movie <key> [options]\n";
    return 2;
  }
  const std::string key = args.positional[1];
  HostAvPlayerConfig cfg = baseConfig(args);
  HostAvPlayer player(cfg);
  std::string error;
  if (!player.init(&error)) {
    std::cerr << "error=" << error << "\n";
    return 1;
  }
  dg::video::PlaybackOptions playback;
  const bool loopInfinite = args.opts.count("loop") > 0;
  const int loopCount = optInt(args, "loop-count", 0);
  if (loopInfinite) playback.loopCount = -1;
  else if (loopCount != 0) playback.loopCount = loopCount;
  if (!player.preloadMovie(key, playback, &error)) {
    std::cerr << "error=" << error << "\n";
    return 1;
  }
  const auto* movie = player.av().video().currentMovie();
  const double fadeIn = optDouble(args, "fade-in", 0.0);
  const bool okPlay = player.play(fadeIn);
  if (!okPlay) {
    std::cerr << "error=play failed\n";
    return 1;
  }
  const bool looping = playback.loopCount < 0 || playback.loopCount > 0;
  const double maxSeconds = optDouble(args, "max-seconds", looping ? 5.0 : 30.0);
  const int maxSteps = std::max(1, static_cast<int>(std::ceil(maxSeconds * 60.0)));

  dg::audio::WavStreamWriter wav;
  const std::string wavPath = args.opts.count("wav") ? args.opts.at("wav") : "";
  const bool wavFloat = args.opts.count("wav-float") > 0;
  if (!wavPath.empty()) {
    if (!wav.open(wavPath, 48000, 2,
                  wavFloat ? dg::audio::SampleFormat::Float32
                           : dg::audio::SampleFormat::Int16,
                  &error)) {
      std::cerr << "error=" << error << "\n";
      return 1;
    }
  }

  std::cout << "mode=movie\n";
  std::cout << "cache_dir=" << cfg.cacheRoot << "\n";
  std::cout << "movie_key=" << key << "\n";
  if (movie != nullptr) {
    std::cout << "movie_index=" << movie->index << "\n";
    std::cout << "movie_filename=" << movie->filename << "\n";
    std::cout << "movie_category=" << movie->category << "\n";
    std::cout << "movie_manifest_duration=" << fmt6(movie->output.durationSeconds)
              << "\n";
    std::cout << "movie_manifest_has_audio=" << (movie->output.hasAudio ? 1 : 0)
              << "\n";
  }
  std::cout << "play_ok=" << (okPlay ? 1 : 0) << "\n";
  std::cout << "movie_has_audio_track="
            << (player.av().video().hasAudioTrack() ? 1 : 0) << "\n";
  std::cout << "movie_audio_frames=" << player.movieAudioFrames() << "\n";
  std::cout << "cue_audio_service=" << (player.audioService() != nullptr ? 1 : 0)
            << "\n";

  HostAvFrame frame;
  int steps = 0;
  bool ended = false;
  while (steps < maxSteps) {
    frame = player.stepFrame();
    ++steps;
    if (!wavPath.empty()) {
      const auto& mixed = player.lastMixedAudio();
      if (!wav.writeFloat(mixed.data(), cfg.blockFrames, &error)) {
        std::cerr << "error=" << error << "\n";
        return 1;
      }
    }
    if (frame.videoState == dg::runtime::VideoServiceState::Ended ||
        frame.videoState == dg::runtime::VideoServiceState::Idle ||
        frame.videoState == dg::runtime::VideoServiceState::Error) {
      ended = true;
      break;
    }
  }
  if (!wavPath.empty()) {
    if (!wav.finish(&error)) {
      std::cerr << "error=" << error << "\n";
      return 1;
    }
  }
  std::cout << "ended=" << (ended ? 1 : 0) << "\n";
  std::cout << "final_video_state="
            << dg::runtime::videoServiceStateName(
                   player.av().video().state())
            << "\n";
  std::cout << "final_video_position=" << fmt6(frame.videoPositionSeconds) << "\n";
  std::cout << "final_video_duration=" << fmt6(frame.videoDurationSeconds) << "\n";
  std::cout << "final_presentation_seconds=" << fmt6(frame.presentationSeconds)
            << "\n";
  std::cout << "final_audio_seconds=" << fmt6(frame.audioSeconds) << "\n";
  std::cout << "final_clock_master="
            << dg::avsync::clockMasterName(frame.clockMaster) << "\n";
  std::cout << "video_info=" << player.av().video().videoInfo().width << "x"
            << player.av().video().videoInfo().height << "@"
            << fmt6(player.av().video().videoInfo().fps) << " frames="
            << player.av().video().videoInfo().frameCount << "\n";
  std::cout << "movie_audio_voice_active="
            << (player.movieAudioVoiceActive() ? 1 : 0) << "\n";
  printStats(player.stats());
  printCapture(player);
  if (!wavPath.empty()) {
    std::cout << "wav_path=" << wavPath << "\n";
    std::cout << "wav_frames=" << wav.framesWritten() << "\n";
    std::cout << "wav_sample_rate=" << wav.sampleRate() << "\n";
  }
  return 0;
}

int cmdCues(const Args& args) {
  HostAvPlayerConfig cfg = baseConfig(args);
  cfg.enableCueAudio = true;
  HostAvPlayer player(cfg);
  std::string error;
  if (!player.init(&error)) {
    std::cerr << "error=" << error << "\n";
    return 1;
  }
  auto* service = player.audioService();
  if (service == nullptr) {
    std::cerr << "error=cue audio service not initialized\n";
    return 1;
  }
  dg::audio::WavStreamWriter wav;
  const std::string wavPath = args.opts.count("wav") ? args.opts.at("wav") : "";
  if (!wavPath.empty()) {
    if (!wav.open(wavPath, 48000, 2, dg::audio::SampleFormat::Int16, &error)) {
      std::cerr << "error=" << error << "\n";
      return 1;
    }
  }

  double phasePeak = 0.0;
  double maxCuePeak = 0.0;
  uint64_t totalSteps = 0;
  // Results/events are delivered by the ring once (the audio thread enqueues
  // each command result when the command is drained), so accumulate them
  // across steps instead of only inspecting the last step.
  std::map<dg::audio::AudioRequestId, dg::audio::AudioCommandResult>
      resultsById;
  std::vector<dg::audio::AudioServiceEvent> allEvents;
  auto stepN = [&](int n, double* lastStepPeak = nullptr) {
    phasePeak = 0.0;
    for (int i = 0; i < n; ++i) {
      const HostAvFrame f = player.stepFrame();
      phasePeak = std::max(phasePeak, static_cast<double>(f.cueAudioPeak));
      maxCuePeak = std::max(maxCuePeak, static_cast<double>(f.cueAudioPeak));
      if (lastStepPeak != nullptr) *lastStepPeak = f.cueAudioPeak;
      for (const auto& r : player.cueResults()) resultsById[r.requestId] = r;
      for (const auto& ev : player.cueEvents()) allEvents.push_back(ev);
      player.clearCueEvents();
      ++totalSteps;
      if (!wavPath.empty()) {
        const auto& mixed = player.lastMixedAudio();
        (void)wav.writeFloat(mixed.data(), cfg.blockFrames, nullptr);
      }
    }
  };
  auto findResult = [&](dg::audio::AudioRequestId id) {
    const auto it = resultsById.find(id);
    if (it != resultsById.end()) return it->second;
    return dg::audio::AudioCommandResult{};
  };

  // 1. Real BGM start (streaming from audio_bgm.dgpack).
  const auto bgmReq = player.playBgm("bgm/bgm150_2");
  stepN(12);  // 0.2 s (default 100 ms fade-in)
  const auto bgmResult = findResult(bgmReq);
  const double peakBgmStart = phasePeak;
  const size_t activeBgmStart = service->stats().activeBgm;

  // 2. BGM pause/resume via slot.
  const auto slot = bgmResult.slot;
  player.setBgmPaused(slot, true);
  stepN(2);  // let the queued pause command drain
  double lastPausedPeak = 0.0;
  stepN(8, &lastPausedPeak);
  const double peakBgmPaused = lastPausedPeak;
  const size_t activeBgmPaused = service->stats().activeBgm;
  player.setBgmPaused(slot, false);
  stepN(8);
  const double peakBgmResumed = phasePeak;

  // 3. Real SE (one-shot) from audio_se.dgpack.
  const auto seReq = player.playSe("se/ClickButton");
  stepN(6);
  const auto seResult = findResult(seReq);
  const double peakSe = phasePeak;
  stepN(24);
  const size_t activeSeAfterFinish = service->stats().activeSe;

  // 4. Real looping SE.
  dg::audio::PlayOptions seLoopOpts;
  seLoopOpts.loop = dg::audio::LoopMode::ForceLoop;
  const auto seLoopReq = player.playSe("se/ExpGauge_Loop", seLoopOpts);
  stepN(6);
  const auto seLoopResult = findResult(seLoopReq);
  stepN(60);  // 1.1 s > 625 ms clip; must still be active
  const double peakSeLoopTail = phasePeak;
  const size_t activeSeLoop = service->stats().activeSe;
  player.stopSe(seLoopResult.playbackId);
  stepN(4);

  // 5. Real Voice clip from audio_voice.dgpack -> BGM ducking.
  const auto voiceReq = player.playVoice("voice/BAR_F_NEXTBATTLE_PHASE000_000");
  stepN(10);
  const auto voiceResult = findResult(voiceReq);
  const double duckDuringVoice = service->stats().bgmDuckFactor;
  const double peakVoice = phasePeak;
  const size_t activeVoice = service->stats().activeVoice;
  player.stopVoice(voiceResult.playbackId, 0.0f);
  stepN(40);
  const double duckAfterVoice = service->stats().bgmDuckFactor;

  // 6. BGM crossfade to a second real track (slot A -> B, 400 ms default).
  const auto bgm2Req = player.playBgm("bgm/bgm140");
  stepN(36);  // 0.6 s > 400 ms crossfade
  const auto bgm2Result = findResult(bgm2Req);
  const double peakCrossfade = phasePeak;
  const size_t activeBgmAfterCrossfade = service->stats().activeBgm;

  // 7. Stop all BGM.
  player.stopAllBgm(0.0f);
  stepN(6);
  const double peakAfterStop = phasePeak;
  const size_t activeBgmAfterStop = service->stats().activeBgm;

  if (!wavPath.empty()) {
    if (!wav.finish(&error)) {
      std::cerr << "error=" << error << "\n";
      return 1;
    }
  }

  std::map<std::string, int> eventCounts;
  for (const auto& ev : allEvents) {
    eventCounts[dg::audio::cueEventTypeName(ev.type)]++;
  }
  int okResults = 0;
  int failedResults = 0;
  for (const auto& kv : resultsById) {
    if (kv.second.ok) ++okResults;
    else ++failedResults;
  }
  const auto stats = player.stats();
  std::cout << "mode=cues\n";
  std::cout << "cache_dir=" << cfg.cacheRoot << "\n";
  std::cout << "cue_audio_service=1\n";
  std::cout << "total_steps=" << totalSteps << "\n";
  std::cout << "bgm_request_id=" << bgmReq << "\n";
  std::cout << "bgm_play_ok=" << (bgmResult.ok ? 1 : 0) << "\n";
  std::cout << "bgm_status=" << dg::audio::cueStatusName(bgmResult.status) << "\n";
  std::cout << "bgm_slot=" << dg::audio::bgmSlotName(bgmResult.slot) << "\n";
  std::cout << "bgm_resolved_asset=" << bgmResult.resolvedAssetId << "\n";
  std::cout << "bgm_active_after_start=" << activeBgmStart << "\n";
  std::cout << "bgm_active_after_pause=" << activeBgmPaused << "\n";
  std::cout << "peak_bgm_start=" << fmt6(peakBgmStart) << "\n";
  std::cout << "peak_bgm_paused=" << fmt6(peakBgmPaused) << "\n";
  std::cout << "peak_bgm_resumed=" << fmt6(peakBgmResumed) << "\n";
  std::cout << "se_play_ok=" << (seResult.ok ? 1 : 0) << "\n";
  std::cout << "se_resolved_asset=" << seResult.resolvedAssetId << "\n";
  std::cout << "se_playback_id=" << seResult.playbackId << "\n";
  std::cout << "peak_se=" << fmt6(peakSe) << "\n";
  std::cout << "active_se_after_finish=" << activeSeAfterFinish << "\n";
  std::cout << "se_loop_play_ok=" << (seLoopResult.ok ? 1 : 0) << "\n";
  std::cout << "se_loop_playback_id=" << seLoopResult.playbackId << "\n";
  std::cout << "se_loop_active_after_1_1s=" << activeSeLoop << "\n";
  std::cout << "peak_se_loop_tail=" << fmt6(peakSeLoopTail) << "\n";
  std::cout << "voice_play_ok=" << (voiceResult.ok ? 1 : 0) << "\n";
  std::cout << "voice_resolved_asset=" << voiceResult.resolvedAssetId << "\n";
  std::cout << "voice_playback_id=" << voiceResult.playbackId << "\n";
  std::cout << "active_voice_during=" << activeVoice << "\n";
  std::cout << "duck_factor_during_voice=" << fmt6(duckDuringVoice) << "\n";
  std::cout << "duck_factor_after_voice=" << fmt6(duckAfterVoice) << "\n";
  std::cout << "peak_voice_duck=" << fmt6(peakVoice) << "\n";
  std::cout << "bgm2_play_ok=" << (bgm2Result.ok ? 1 : 0) << "\n";
  std::cout << "bgm2_resolved_asset=" << bgm2Result.resolvedAssetId << "\n";
  std::cout << "bgm2_slot=" << dg::audio::bgmSlotName(bgm2Result.slot) << "\n";
  std::cout << "peak_bgm_crossfade=" << fmt6(peakCrossfade) << "\n";
  std::cout << "bgm_active_after_crossfade=" << activeBgmAfterCrossfade << "\n";
  std::cout << "peak_after_stop=" << fmt6(peakAfterStop) << "\n";
  std::cout << "bgm_active_after_stop=" << activeBgmAfterStop << "\n";
  std::cout << "max_cue_peak=" << fmt6(maxCuePeak) << "\n";
  std::cout << "clipped_output_samples=" << stats.clippedOutputSamples << "\n";
  std::cout << "result_ok=" << okResults << "\n";
  std::cout << "result_failed=" << failedResults << "\n";
  std::cout << "events_total=" << allEvents.size() << "\n";
  for (const auto& kv : eventCounts) {
    std::cout << "events_" << kv.first << "=" << kv.second << "\n";
  }
  std::cout << "cue_play_ok=" << stats.cueAudio.playOk << "\n";
  std::cout << "cue_play_failures=" << stats.cueAudio.playFailures << "\n";
  std::cout << "cue_asset_unavailable=" << stats.cueAudio.assetUnavailable << "\n";
  std::cout << "cue_commands_enqueued=" << stats.cueAudio.commandsEnqueued << "\n";
  std::cout << "cue_commands_applied=" << stats.cueAudio.commandsApplied << "\n";
  std::cout << "cue_commands_dropped=" << stats.cueAudio.commandsDropped << "\n";
  std::cout << "cue_render_exceptions=" << stats.cueAudio.renderExceptions << "\n";
  if (!wavPath.empty()) {
    std::cout << "wav_path=" << wavPath << "\n";
    std::cout << "wav_frames=" << wav.framesWritten() << "\n";
  }
  return 0;
}

int cmdBgmLoop(const Args& args) {
  HostAvPlayerConfig cfg = baseConfig(args);
  cfg.enableCueAudio = true;
  HostAvPlayer player(cfg);
  std::string error;
  if (!player.init(&error)) {
    std::cerr << "error=" << error << "\n";
    return 1;
  }
  auto* service = player.audioService();
  if (service == nullptr) {
    std::cerr << "error=cue audio service not initialized\n";
    return 1;
  }
  const auto req = player.playBgm("bgm/bgm150_2");
  const double durationSeconds = optDouble(args, "seconds", 61.5);
  const int steps = static_cast<int>(std::ceil(durationSeconds * 60.0));
  double tailPeak = 0.0;
  size_t activeAtDuration = 0;
  bool startedOk = false;
  uint64_t bgmStartedEvents = 0;
  uint64_t bgmFinishedEvents = 0;
  uint64_t bgmStoppedEvents = 0;
  for (int i = 0; i < steps; ++i) {
    const HostAvFrame f = player.stepFrame();
    for (const auto& r : player.cueResults()) {
      if (r.requestId == req && r.ok) startedOk = true;
    }
    if (i >= steps - 60) tailPeak = std::max(tailPeak, static_cast<double>(f.cueAudioPeak));
    for (const auto& ev : player.cueEvents()) {
      if (ev.type == dg::audio::CueEventType::BgmStarted) ++bgmStartedEvents;
      if (ev.type == dg::audio::CueEventType::BgmFinished) ++bgmFinishedEvents;
      if (ev.type == dg::audio::CueEventType::BgmStopped) ++bgmStoppedEvents;
    }
    player.clearCueEvents();
  }
  activeAtDuration = service->stats().activeBgm;
  const auto stats = player.stats();
  std::cout << "mode=bgm-loop\n";
  std::cout << "cache_dir=" << cfg.cacheRoot << "\n";
  std::cout << "bgm_asset=bgm/bgm150_2\n";
  std::cout << "seconds_stepped=" << fmt6(steps / 60.0) << "\n";
  std::cout << "steps=" << steps << "\n";
  std::cout << "play_started=" << (startedOk ? 1 : 0) << "\n";
  std::cout << "active_bgm_after_duration=" << activeAtDuration << "\n";
  std::cout << "tail_peak=" << fmt6(tailPeak) << "\n";
  std::cout << "bgm_started_events=" << bgmStartedEvents << "\n";
  std::cout << "bgm_finished_events=" << bgmFinishedEvents << "\n";
  std::cout << "bgm_stopped_events=" << bgmStoppedEvents << "\n";
  std::cout << "cue_play_ok=" << stats.cueAudio.playOk << "\n";
  std::cout << "cue_play_failures=" << stats.cueAudio.playFailures << "\n";
  std::cout << "cue_render_exceptions=" << stats.cueAudio.renderExceptions << "\n";
  std::cout << "peak_cue_audio=" << fmt6(stats.peakCueAudio) << "\n";
  return 0;
}

void usage() {
  std::cout << "usage: dg_host_av_cli <info|movie|cues|bgm-loop> [options]\n"
            << "  info [--cache DIR] [--repo DIR]\n"
            << "  movie <key> [--loop] [--loop-count N] [--fade-in S]\n"
            << "      [--max-seconds S] [--wav out.wav] [--wav-float] [--no-cue]\n"
            << "  cues [--wav out.wav]\n"
            << "  bgm-loop [--seconds S]\n"
            << "common: [--cache DIR] [--repo DIR] [--ffmpeg PATH] [--ffprobe PATH]\n"
            << "        [--app0-root DIR] [--block-frames N] [--no-pack-sha]\n";
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) {
    usage();
    return 2;
  }
  Args args;
  const std::string command = argv[1];
  args.positional.push_back(command);
  for (int i = 2; i < argc; ++i) {
    const std::string tok = argv[i];
    if (tok.rfind("--", 0) == 0) {
      const std::string name = tok.substr(2);
      // Boolean flags that never take a value.
      if (name == "loop" || name == "wav-float" || name == "no-cue" ||
          name == "no-pack-sha") {
        args.opts[name] = "1";
        continue;
      }
      if (i + 1 >= argc) {
        std::cerr << "error=missing value for " << tok << "\n";
        return 2;
      }
      args.opts[name] = argv[++i];
    } else {
      args.positional.push_back(tok);
    }
  }
  if (command == "info") return cmdInfo(args);
  if (command == "movie") return cmdMovie(args);
  if (command == "cues") return cmdCues(args);
  if (command == "bgm-loop") return cmdBgmLoop(args);
  usage();
  return 2;
}
