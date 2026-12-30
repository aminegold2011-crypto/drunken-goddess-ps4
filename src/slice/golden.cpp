// Golden hash manifest helpers for the r01 vertical slice.
#include "slice/golden.h"

#include <cmath>
#include <fstream>
#include <map>
#include <utility>

namespace dg::slice {
namespace {

using Entry = std::pair<std::string, std::string>;
using EntryList = std::vector<Entry>;

std::string boolText(bool value) { return value ? "true" : "false"; }

std::string fixed2(double value) {
  if (!std::isfinite(value)) {
    return "nan";
  }
  const bool negative = value < 0.0;
  const double scaled = std::floor(std::fabs(value) * 100.0 + 0.5);
  const std::uint64_t total = static_cast<std::uint64_t>(scaled);
  std::string out = std::to_string(total / 100u);
  out.push_back('.');
  const unsigned fraction = static_cast<unsigned>(total % 100u);
  if (fraction < 10u) {
    out.push_back('0');
  }
  out += std::to_string(fraction);
  if (negative && total != 0) {
    out.insert(out.begin(), '-');
  }
  return out;
}

// Canonical manifest entries (ordered, portable: no absolute paths, no wall
// clock values, no platform-dependent fields).
EntryList goldenEntries(const SliceResult& r) {
  EntryList entries;
  entries.emplace_back("format", "vertical-slice-golden-v1");
  entries.emplace_back("backend", r.backend_name);
  entries.emplace_back("frames_requested", std::to_string(r.frames_requested));
  entries.emplace_back("frames_run", std::to_string(r.frames_run));
  entries.emplace_back("ticks", std::to_string(r.ticks));
  entries.emplace_back("final_stack", r.final_stack);
  entries.emplace_back("final_stack_depth", std::to_string(r.final_stack_depth));
  entries.emplace_back("stack_empty", boolText(r.stack_empty));
  entries.emplace_back("quit_requested", boolText(r.quit_requested));
  entries.emplace_back("gameplay_ticks", std::to_string(r.gameplay_ticks));
  entries.emplace_back("placeholder_score", fixed2(r.placeholder_score));
  entries.emplace_back("events_dispatched", std::to_string(r.events_dispatched));
  entries.emplace_back("transitions_applied", std::to_string(r.transitions_applied));
  entries.emplace_back("input_frames_consumed", std::to_string(r.input_frames_consumed));
  entries.emplace_back("pack_entries", std::to_string(r.pack_entries));
  entries.emplace_back("asset_hash", hash_hex(r.asset_hash));
  entries.emplace_back("trace_hash", hash_hex(r.trace_hash));
  entries.emplace_back("trace_bytes", std::to_string(r.trace_bytes));
  entries.emplace_back("trace_lines", std::to_string(r.trace_lines));
  entries.emplace_back("state_trace_hash", hash_hex(r.state_trace_hash));
  entries.emplace_back("state_trace_entries", std::to_string(r.state_trace_entries));
  entries.emplace_back("initial_load_status", r.initial_load_status);
  entries.emplace_back("final_load_status", r.final_load_status);
  entries.emplace_back("settings_saved", boolText(r.settings_saved));
  entries.emplace_back("settings_roundtrip_equal", boolText(r.settings_roundtrip_equal));
  entries.emplace_back("settings_file_hash", hash_hex(r.settings_file_hash));
  entries.emplace_back("settings_file_bytes", std::to_string(r.settings_file_bytes));
  entries.emplace_back("ppm_hash", hash_hex(r.ppm_hash));
  entries.emplace_back("ppm_bytes", std::to_string(r.ppm_bytes));
  entries.emplace_back("rgba_hash", hash_hex(r.rgba_hash));
  entries.emplace_back("rgba_bytes", std::to_string(r.rgba_bytes));
  entries.emplace_back("render_draw_calls", std::to_string(r.render_draw_calls));
  entries.emplace_back("render_triangles", std::to_string(r.render_triangles));
  entries.emplace_back("render_fragments", std::to_string(r.render_fragments));
  entries.emplace_back("wav_hash", hash_hex(r.wav_hash));
  entries.emplace_back("wav_bytes", std::to_string(r.wav_bytes));
  entries.emplace_back("wav_frames", std::to_string(r.wav_frames));
  entries.emplace_back("wav_nonzero_samples", std::to_string(r.wav_nonzero_samples));
  entries.emplace_back("mixer_voices_started", std::to_string(r.mixer_voices_started));
  entries.emplace_back("mixer_voices_finished", std::to_string(r.mixer_voices_finished));
  entries.emplace_back("mixer_peak_active_voices", std::to_string(r.mixer_peak_active_voices));
  entries.emplace_back("mixer_frames_rendered", std::to_string(r.mixer_frames_rendered));
  entries.emplace_back("video_opened", boolText(r.video_opened));
  entries.emplace_back("video_uploads", std::to_string(r.video_uploads));
  entries.emplace_back("video_sequence_hash", hash_hex(r.video_sequence_hash));
  entries.emplace_back("video_last_frame", std::to_string(r.video_last_frame));
  return entries;
}

}  // namespace

GoldenVerifyResult verify_against_golden(const SliceResult& result,
                                         const std::string& golden_path) {
  GoldenVerifyResult out;
  std::ifstream in(golden_path, std::ios::binary);
  if (!in) {
    out.error = "cannot open golden manifest: " + golden_path;
    return out;
  }

  const EntryList actual = goldenEntries(result);
  std::map<std::string, std::string> actual_map;
  for (const Entry& entry : actual) {
    actual_map.emplace(entry.first, entry.second);
  }

  std::map<std::string, std::string> expected_map;
  std::string line;
  std::size_t line_number = 0;
  while (std::getline(in, line)) {
    ++line_number;
    if (!line.empty() && line.back() == '\r') {
      line.pop_back();
    }
    if (line.empty() || line[0] == '#') {
      continue;
    }
    const std::size_t eq = line.find('=');
    if (eq == std::string::npos || eq == 0) {
      out.error = "malformed golden line " + std::to_string(line_number);
      return out;
    }
    const std::string key = line.substr(0, eq);
    const std::string value = line.substr(eq + 1);
    if (actual_map.find(key) == actual_map.end()) {
      out.error = "unknown golden key '" + key + "' on line " +
                  std::to_string(line_number);
      return out;
    }
    if (!expected_map.emplace(key, value).second) {
      out.error = "duplicate golden key '" + key + "' on line " +
                  std::to_string(line_number);
      return out;
    }
  }
  if (!in.eof() && in.fail()) {
    out.error = "I/O error reading golden manifest";
    return out;
  }

  for (const Entry& entry : actual) {
    const auto it = expected_map.find(entry.first);
    if (it == expected_map.end()) {
      out.error = "missing golden key '" + entry.first + "'";
      return out;
    }
    ++out.checked;
    if (it->second != entry.second) {
      out.mismatches.push_back(entry.first + ": expected '" + it->second + "', actual '" +
                               entry.second + "'");
    }
  }
  out.ok = out.error.empty() && out.mismatches.empty();
  return out;
}

bool write_golden_manifest(const SliceResult& result, const std::string& golden_path,
                           std::string* error) {
  std::ofstream out(golden_path, std::ios::binary | std::ios::trunc);
  if (!out) {
    if (error != nullptr) {
      *error = "cannot open golden manifest for writing: " + golden_path;
    }
    return false;
  }
  out << "# Deterministic golden hashes/counts for the r01 vertical slice.\n";
  out << "# Expected run: software renderer + WAV audio sink, 120 fixed 60 Hz frames,\n";
  out << "# fresh output directory (missing settings => defaults), default scripted input.\n";
  out << "# Regenerate with:\n";
  out << "#   dg_vertical_slice --pack tests/fixtures/dgpack/sample.dgpack \\\n";
  out << "#     --output-dir build/slice_golden --fresh \\\n";
  out << "#     --emit-golden tests/slice/golden/vertical_slice_hashes.txt\n";
  for (const Entry& entry : goldenEntries(result)) {
    out << entry.first << "=" << entry.second << "\n";
  }
  out.flush();
  if (!out.good()) {
    if (error != nullptr) {
      *error = "failed writing golden manifest: " + golden_path;
    }
    return false;
  }
  return true;
}

}  // namespace dg::slice
