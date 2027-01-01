// Host tests for the replay/regression golden corpus, standalone runner
// contract surface and r11 shell hook adapter (task r24).
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "core/placeholder_states.h"
#include "core/state_machine.h"
#include "dg/replay/harness.hpp"
#include "dg/replay/regression.hpp"
#include "dg/replay/replay_codec.hpp"
#include "dg/replay/sha256.hpp"
#include "dg/replay/shell_adapter.hpp"
#include "dg/replay/trace.hpp"
#include "text/json_lite.h"

namespace {

using namespace dg;
using namespace dg::replay;

int g_checks = 0;
int g_failures = 0;

void report_failure(const char* file, int line, const std::string& what) {
    ++g_failures;
    std::fprintf(stderr, "FAIL %s:%d: %s\n", file, line, what.c_str());
}

#define CHECK(cond)                                                       \
    do {                                                                  \
        ++g_checks;                                                       \
        if (!(cond)) {                                                    \
            report_failure(__FILE__, __LINE__, #cond);                    \
        }                                                                 \
    } while (0)

#define CHECK_MSG(cond, msg)                                                      \
    do {                                                                          \
        ++g_checks;                                                               \
        if (!(cond)) {                                                            \
            report_failure(__FILE__, __LINE__,                                    \
                           std::string(#cond) + " | " + std::string(msg));        \
        }                                                                         \
    } while (0)

const char* const kZeroHash = "0000000000000000000000000000000000000000000000000000000000000000";

std::string golden_dir() { return DG_REPLAY_GOLDEN_DIR; }
std::string golden_manifest_path() { return golden_dir() + "/manifest.json"; }
std::string golden_replay_json_path() {
    return golden_dir() + "/placeholder_demo.replay.json";
}
std::string work_dir() { return DG_REGRESSION_WORK_DIR; }

bool read_text_file(const std::string& path, std::string& out) {
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        return false;
    }
    std::ostringstream buffer;
    buffer << in.rdbuf();
    out = buffer.str();
    return in.good() || in.eof();
}

bool write_text_file(const std::string& path, const std::string& text) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        return false;
    }
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    return static_cast<bool>(out);
}

bool replace_once(std::string& text, const std::string& from, const std::string& to) {
    const std::size_t pos = text.find(from);
    if (pos == std::string::npos) {
        return false;
    }
    text.replace(pos, from.size(), to);
    return true;
}

void recreate_dir(const std::string& path) {
    std::error_code ec;
    std::filesystem::remove_all(path, ec);
    std::filesystem::create_directories(path, ec);
}

std::string replace_extension_path(const std::string& base, const std::string& name) {
    return (std::filesystem::path(base) / name).string();
}

// Copies manifest + replay input into `dst` and returns the manifest path.
std::string copy_golden_corpus(const std::string& dst) {
    recreate_dir(dst);
    const std::string manifest = replace_extension_path(dst, "manifest.json");
    std::error_code ec;
    std::filesystem::copy_file(golden_manifest_path(), manifest,
                               std::filesystem::copy_options::overwrite_existing, ec);
    if (ec) {
        return {};
    }
    std::filesystem::copy_file(golden_replay_json_path(),
                               replace_extension_path(dst, "placeholder_demo.replay.json"),
                               std::filesystem::copy_options::overwrite_existing, ec);
    return ec ? std::string() : manifest;
}

// ---------------------------------------------------------------------------
// Committed golden corpus contract
// ---------------------------------------------------------------------------

void test_committed_corpus() {
    const std::string manifest_path = golden_manifest_path();
    std::string manifest_text;
    CHECK(read_text_file(manifest_path, manifest_text));
    CHECK(manifest_text.find('\r') == std::string::npos);

    GoldenLoadResult loaded = load_golden_manifest(manifest_path);
    CHECK_MSG(loaded.ok, loaded.error.c_str());
    CHECK(loaded.manifest.contract == kGoldenContract);
    CHECK(loaded.manifest.version == kGoldenContractVersion);
    CHECK(loaded.manifest.entries.size() == 2);
    CHECK(!loaded.manifest.base_dir.empty());
    if (loaded.manifest.entries.size() != 2) {
        return;
    }

    const GoldenEntry& replay_entry = loaded.manifest.entries[0];
    CHECK(replay_entry.id == "placeholder_demo");
    CHECK(replay_entry.kind == GoldenKind::Replay);
    CHECK(replay_entry.scenario == "placeholder_demo");
    CHECK(replay_entry.input == "placeholder_demo.replay.json");
    CHECK(replay_entry.regenerate == "placeholder_demo");
    CHECK(replay_entry.expected_hash.size() == 64);
    CHECK(replay_entry.replay_metrics.frames == 33);
    CHECK(replay_entry.replay_metrics.events == 54);
    CHECK(replay_entry.replay_metrics.ticks == 45);
    CHECK(replay_entry.replay_metrics.events_dispatched == 5);
    CHECK(replay_entry.replay_metrics.transitions == 7);
    CHECK(replay_entry.replay_metrics.renders == 27);
    CHECK(replay_entry.replay_metrics.quit == 1);
    CHECK(replay_entry.replay_metrics.stack_empty == 1);

    const GoldenEntry& avsync_entry = loaded.manifest.entries[1];
    CHECK(avsync_entry.id == "avsync_manual_scheduler");
    CHECK(avsync_entry.kind == GoldenKind::Avsync);
    CHECK(avsync_entry.scenario == kDefaultAvsyncScenario);
    CHECK(avsync_entry.input.empty());
    CHECK(avsync_entry.regenerate.empty());
    CHECK(avsync_entry.expected_hash.size() == 64);

    // Canonical serialization is byte-identical to the committed manifest and
    // survives parse -> serialize -> parse -> serialize.
    const std::string canonical = serialize_golden_manifest(loaded.manifest);
    CHECK_MSG(canonical == manifest_text, "committed manifest is not canonical");
    GoldenLoadResult reparsed = parse_golden_manifest(canonical, manifest_path);
    CHECK_MSG(reparsed.ok, reparsed.error.c_str());
    CHECK(serialize_golden_manifest(reparsed.manifest) == canonical);

    // Committed replay JSON is the exact r07 canonical text encoding.
    std::string replay_text;
    CHECK(read_text_file(golden_replay_json_path(), replay_text));
    ReplayLoadResult decoded = decode_replay_json(replay_text);
    CHECK_MSG(decoded.ok, decoded.error.c_str());
    CHECK(decoded.data.header.scenario == "placeholder_demo");
    CHECK(decoded.data.frames.size() == 33);
    CHECK(decoded.data.event_count() == 54);
    CHECK(decoded.data.header.expected_trace_hash == replay_entry.expected_hash);
    CHECK(encode_replay_json(decoded.data) == replay_text);

    // Full corpus verification.
    GoldenVerifySummary summary = verify_golden_corpus(manifest_path);
    CHECK_MSG(summary.ok, summary.error.c_str());
    CHECK(summary.total_entries == 2);
    CHECK(summary.checked == 2);
    CHECK(summary.passed == 2);
    CHECK(summary.failed == 0);
    CHECK(summary.results.size() == 2);
    if (summary.results.size() == 2) {
        const GoldenEntryResult& rr = summary.results[0];
        CHECK(rr.id == "placeholder_demo");
        CHECK(rr.kind == GoldenKind::Replay);
        CHECK(rr.passed);
        CHECK(rr.hash_ok);
        CHECK(rr.metrics_ok);
        CHECK(rr.codec_ok);
        CHECK(rr.live_record_ok);
        CHECK(rr.failures.empty());
        CHECK(rr.expected_hash == replay_entry.expected_hash);
        CHECK(rr.actual_hash == replay_entry.expected_hash);
        CHECK(rr.replay_metrics == replay_entry.replay_metrics);
        CHECK(rr.binary_bytes == 2114);
        CHECK(rr.json_bytes == replay_text.size());

        const GoldenEntryResult& ar = summary.results[1];
        CHECK(ar.id == "avsync_manual_scheduler");
        CHECK(ar.kind == GoldenKind::Avsync);
        CHECK(ar.passed);
        CHECK(ar.hash_ok);
        CHECK(ar.metrics_ok);
        CHECK(ar.failures.empty());
        CHECK(ar.expected_hash == avsync_entry.expected_hash);
        CHECK(ar.actual_hash == avsync_entry.expected_hash);
        CHECK(ar.avsync_metrics == avsync_entry.avsync_metrics);
        CHECK(ar.avsync_metrics.ticks == 90);
        CHECK(ar.avsync_metrics.paused_ticks == 4);
        CHECK(ar.avsync_metrics.running_ticks == 86);
        CHECK(ar.avsync_metrics.stalled_ticks > 0);
        CHECK(ar.avsync_metrics.underrun_ticks > 0);
        CHECK(ar.avsync_metrics.clock_updates == 90);
        CHECK(ar.avsync_metrics.audio_driven_updates > 0);
        CHECK(ar.avsync_metrics.platform_fallback_updates > 0);
        CHECK(ar.avsync_metrics.stall_fallbacks >= 1);
        CHECK(ar.avsync_metrics.hard_resyncs >= 1);
        CHECK(ar.avsync_metrics.rendered_frames > 0);
        CHECK(ar.avsync_metrics.sim_ticks_run > 0);
        CHECK(ar.avsync_metrics.sim_ticks_dropped == 0);
    }

    // Capture-output mode exposes canonical trace/report text matching hashes.
    GoldenVerifyOptions capture;
    capture.capture_output = true;
    GoldenVerifySummary full = verify_golden_manifest(loaded.manifest, capture);
    CHECK(full.ok);
    if (full.results.size() == 2) {
        CHECK(!full.results[0].trace_text.empty());
        CHECK(sha256_hex(full.results[0].trace_text) == full.results[0].actual_hash);
        CHECK(full.results[0].trace_text.rfind("HDR trace=1", 0) == 0);
        CHECK(full.results[0].trace_text.find("END frames=33") != std::string::npos);
        CHECK(!full.results[1].report_text.empty());
        CHECK(sha256_hex(full.results[1].report_text) == full.results[1].actual_hash);
        CHECK(full.results[1].report_text.find("PresentationScheduler report") == 0);
    }

    // Deterministic repeat runs produce identical hashes and metrics.
    GoldenVerifySummary repeat = verify_golden_corpus(manifest_path, capture);
    CHECK(repeat.ok);
    if (repeat.results.size() == 2 && full.results.size() == 2) {
        CHECK(repeat.results[0].actual_hash == full.results[0].actual_hash);
        CHECK(repeat.results[0].trace_text == full.results[0].trace_text);
        CHECK(repeat.results[0].replay_metrics == full.results[0].replay_metrics);
        CHECK(repeat.results[1].actual_hash == full.results[1].actual_hash);
        CHECK(repeat.results[1].report_text == full.results[1].report_text);
        CHECK(repeat.results[1].avsync_metrics == full.results[1].avsync_metrics);
    }

    // Selection filters.
    GoldenVerifyOptions only_replay;
    only_replay.only_id = "placeholder_demo";
    GoldenVerifySummary one = verify_golden_manifest(loaded.manifest, only_replay);
    CHECK(one.ok);
    CHECK(one.total_entries == 2);
    CHECK(one.checked == 1);
    CHECK(one.passed == 1);
    CHECK(one.results.size() == 1 && one.results[0].id == "placeholder_demo");

    GoldenVerifyOptions only_avsync;
    only_avsync.only_id = "avsync_manual_scheduler";
    GoldenVerifySummary two = verify_golden_manifest(loaded.manifest, only_avsync);
    CHECK(two.ok);
    CHECK(two.checked == 1 && two.passed == 1);
    CHECK(two.results.size() == 1 && two.results[0].id == "avsync_manual_scheduler");

    GoldenVerifyOptions kind_replay;
    kind_replay.kind_filter_set = true;
    kind_replay.kind_filter = GoldenKind::Replay;
    GoldenVerifySummary kr = verify_golden_manifest(loaded.manifest, kind_replay);
    CHECK(kr.ok && kr.checked == 1 && kr.passed == 1);
    CHECK(kr.results.size() == 1 && kr.results[0].kind == GoldenKind::Replay);

    GoldenVerifyOptions kind_avsync;
    kind_avsync.kind_filter_set = true;
    kind_avsync.kind_filter = GoldenKind::Avsync;
    GoldenVerifySummary ka = verify_golden_manifest(loaded.manifest, kind_avsync);
    CHECK(ka.ok && ka.checked == 1 && ka.passed == 1);
    CHECK(ka.results.size() == 1 && ka.results[0].kind == GoldenKind::Avsync);

    GoldenVerifyOptions missing;
    missing.only_id = "no_such_entry";
    GoldenVerifySummary miss = verify_golden_manifest(loaded.manifest, missing);
    CHECK(!miss.ok);
    CHECK(miss.error.find("not found") != std::string::npos);
    CHECK(miss.results.empty());

    GoldenVerifyOptions conflict;
    conflict.only_id = "placeholder_demo";
    conflict.kind_filter_set = true;
    conflict.kind_filter = GoldenKind::Avsync;
    GoldenVerifySummary cf = verify_golden_manifest(loaded.manifest, conflict);
    CHECK(!cf.ok);
    CHECK(cf.error.find("does not match kind filter") != std::string::npos);

    // Update on an unmodified copy is a byte-stable no-op.
    const std::string work = replace_extension_path(work_dir(), "noop");
    const std::string copy_manifest = copy_golden_corpus(work);
    CHECK(!copy_manifest.empty());
    std::string before_manifest;
    std::string before_replay;
    CHECK(read_text_file(copy_manifest, before_manifest));
    CHECK(read_text_file(replace_extension_path(work, "placeholder_demo.replay.json"),
                         before_replay));
    GoldenUpdateSummary update = update_golden_corpus(copy_manifest);
    CHECK_MSG(update.ok, update.error.c_str());
    CHECK(update.updated == 2);
    CHECK(update.updated_ids.size() == 2);
    std::string after_manifest;
    std::string after_replay;
    CHECK(read_text_file(copy_manifest, after_manifest));
    CHECK(read_text_file(replace_extension_path(work, "placeholder_demo.replay.json"),
                         after_replay));
    CHECK(after_manifest == before_manifest);
    CHECK(after_manifest == manifest_text);
    CHECK(after_replay == before_replay);
    CHECK(verify_golden_corpus(copy_manifest).ok);
}

// ---------------------------------------------------------------------------
// Manifest schema negatives
// ---------------------------------------------------------------------------

std::string expect_parse_failure(const std::string& text, const char* label) {
    GoldenLoadResult result = parse_golden_manifest(text, label);
    if (result.ok) {
        report_failure(__FILE__, __LINE__,
                       std::string("invalid manifest accepted: ") + label);
        return std::string();
    }
    return result.error;
}

void test_manifest_validation() {
    std::string base;
    CHECK(read_text_file(golden_manifest_path(), base));
    GoldenLoadResult loaded = load_golden_manifest(golden_manifest_path());
    CHECK(loaded.ok);
    if (!loaded.ok || loaded.manifest.entries.size() != 2) {
        return;
    }
    const std::string replay_hash = loaded.manifest.entries[0].expected_hash;
    const std::string avsync_hash = loaded.manifest.entries[1].expected_hash;

    // Basic structural failures.
    CHECK(!parse_golden_manifest("{", "bad").ok);
    CHECK(!parse_golden_manifest("[]", "bad").ok);
    CHECK(!parse_golden_manifest(
               "{\"contract\":\"dg-replay-golden\",\"version\":1,\"entries\":[]}", "bad")
               .ok);
    {
        const std::string err = expect_parse_failure(
            "{\"contract\":\"dg-replay-golden\",\"version\":2,\"entries\":[]}", "version");
        CHECK(err.find("unsupported contract version") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"contract\": \"dg-replay-golden\"",
                           "\"contract\": \"other-contract\""));
        const std::string err = expect_parse_failure(text, "contract");
        CHECK(err.find("unsupported contract") != std::string::npos);
    }
    GoldenLoadResult missing_file = load_golden_manifest(
        replace_extension_path(work_dir(), "does_not_exist.json"));
    CHECK(!missing_file.ok);
    CHECK(missing_file.error.find("cannot open file") != std::string::npos);

    // Top-level unknown key.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"version\": 1,", "\"version\": 1,\n  \"extra\": true,"));
        const std::string err = expect_parse_failure(text, "root-extra");
        CHECK(err.find("unknown key 'extra'") != std::string::npos);
    }

    // Duplicate ids.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"id\": \"avsync_manual_scheduler\"",
                           "\"id\": \"placeholder_demo\""));
        const std::string err = expect_parse_failure(text, "dup-id");
        CHECK(err.find("duplicate entry id") != std::string::npos);
    }

    // Invalid id characters.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"id\": \"placeholder_demo\"",
                           "\"id\": \"bad id\""));
        const std::string err = expect_parse_failure(text, "bad-id");
        CHECK(err.find("invalid id") != std::string::npos);
    }

    // Unknown kind and kind/metrics mismatch.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"kind\": \"avsync\"", "\"kind\": \"video\""));
        const std::string err = expect_parse_failure(text, "bad-kind");
        CHECK(err.find("unknown kind") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"scenario\": \"avsync_manual_scheduler\"",
                           "\"scenario\": \"\""));
        const std::string err = expect_parse_failure(text, "empty-scenario");
        CHECK(err.find("scenario must be 1..128") != std::string::npos);
    }

    // Hash format.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"expected_hash\": \"" + avsync_hash + "\"",
                           "\"expected_hash\": \"short\""));
        const std::string err = expect_parse_failure(text, "short-hash");
        CHECK(err.find("64 lowercase hex") != std::string::npos);
    }
    {
        std::string text = base;
        std::string upper = avsync_hash;
        for (char& ch : upper) {
            if (ch >= 'a' && ch <= 'f') {
                ch = static_cast<char>(ch - 'a' + 'A');
            }
        }
        CHECK(replace_once(text, "\"expected_hash\": \"" + avsync_hash + "\"",
                           "\"expected_hash\": \"" + upper + "\""));
        const std::string err = expect_parse_failure(text, "upper-hash");
        CHECK(err.find("64 lowercase hex") != std::string::npos);
    }

    // Replay entry rules.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"input\": \"placeholder_demo.replay.json\",\n      ", ""));
        const std::string err = expect_parse_failure(text, "replay-no-input");
        CHECK(err.find("replay entry requires 'input'") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"input\": \"placeholder_demo.replay.json\"",
                           "\"input\": \"../escape.json\""));
        const std::string err = expect_parse_failure(text, "replay-dotdot");
        CHECK(err.find("replay entry requires 'input'") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"input\": \"placeholder_demo.replay.json\"",
                           "\"input\": \"placeholder_demo.dgrp\""));
        const std::string err = expect_parse_failure(text, "replay-non-json");
        CHECK(err.find("replay entry requires 'input'") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"regenerate\": \"placeholder_demo\"",
                           "\"regenerate\": \"other\""));
        const std::string err = expect_parse_failure(text, "bad-regenerate");
        CHECK(err.find("unsupported regenerate mode") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"regenerate\": \"placeholder_demo\"",
                           "\"regenerate\": 7"));
        const std::string err = expect_parse_failure(text, "regenerate-type");
        CHECK(err.find("must be a string") != std::string::npos);
    }

    // Avsync entry must not carry replay-only fields.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"kind\": \"avsync\",",
                           "\"kind\": \"avsync\",\n      \"input\": \"x.json\","));
        const std::string err = expect_parse_failure(text, "avsync-input");
        CHECK(err.find("avsync entry must not define") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"kind\": \"avsync\",",
                           "\"kind\": \"avsync\",\n      \"regenerate\": \"placeholder_demo\","));
        const std::string err = expect_parse_failure(text, "avsync-regenerate");
        CHECK(err.find("avsync entry must not define") != std::string::npos);
    }

    // Metrics type/range and key-set strictness.
    {
        std::string text = base;
        CHECK(replace_once(text, "\"frames\": 33,", "\"frames\": 33.5,"));
        const std::string err = expect_parse_failure(text, "metrics-fraction");
        CHECK(err.find("expected a non-negative integer") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"frames\": 33,", "\"frames\": -1,"));
        const std::string err = expect_parse_failure(text, "metrics-negative");
        CHECK(err.find("expected a non-negative integer") != std::string::npos);
    }
    {
        std::string text = base;
        CHECK(replace_once(text, "\"frames\": 33,", "\"frames\": 33,\n        \"bogus\": 0,"));
        const std::string err = expect_parse_failure(text, "metrics-unknown-key");
        CHECK(err.find("unknown key 'bogus'") != std::string::npos);
    }
    {
        // Avsync metrics object with the replay key set is rejected.
        std::string text = base;
        const std::string avsync_start = "\"id\": \"avsync_manual_scheduler\"";
        const std::size_t entry_pos = text.find(avsync_start);
        CHECK(entry_pos != std::string::npos);
        const std::size_t metrics_pos = text.find("\"expected_metrics\"", entry_pos);
        CHECK(metrics_pos != std::string::npos);
        // Change the first avsync metric key "ticks" to "frames" -> unknown key.
        const std::size_t ticks_pos = text.find("\"ticks\"", metrics_pos);
        CHECK(ticks_pos != std::string::npos);
        text.replace(ticks_pos, 7, "\"frames\"");
        const std::string err = expect_parse_failure(text, "avsync-wrong-metric-key");
        CHECK(err.find("unknown key 'frames'") != std::string::npos);
    }
    {
        // Missing required metric key.
        std::string text = base;
        CHECK(replace_once(text, "        \"quit\": 1,\n", ""));
        const std::string err = expect_parse_failure(text, "replay-missing-metric");
        CHECK(err.find("missing required metric 'quit'") != std::string::npos);
    }

    // Loaded valid manifest keeps base directory/path metadata out of the
    // serialized document.
    CHECK(serialize_golden_manifest(loaded.manifest).find("base_dir") == std::string::npos);
    CHECK(serialize_golden_manifest(loaded.manifest).find("source_path") == std::string::npos);
    (void)replay_hash;
}

// ---------------------------------------------------------------------------
// Tamper detection and rebaseline round-trips
// ---------------------------------------------------------------------------

void test_tamper_detection() {
    const std::string work = replace_extension_path(work_dir(), "tamper");
    const std::string manifest_path = copy_golden_corpus(work);
    CHECK(!manifest_path.empty());
    if (manifest_path.empty()) {
        return;
    }
    const std::string replay_path = replace_extension_path(work, "placeholder_demo.replay.json");

    std::string good_manifest;
    std::string good_replay;
    CHECK(read_text_file(manifest_path, good_manifest));
    CHECK(read_text_file(replay_path, good_replay));
    CHECK(verify_golden_corpus(manifest_path).ok);

    // Tampered manifest hash -> hash mismatch (and header/manifest mismatch).
    {
        std::string text = good_manifest;
        CHECK(replace_once(text, good_manifest.substr(good_manifest.find("\"expected_hash\": \"") + 18, 64),
                           std::string(kZeroHash)));
        CHECK(write_text_file(manifest_path, text));
        GoldenVerifySummary summary = verify_golden_corpus(manifest_path);
        CHECK(!summary.ok);
        CHECK(summary.checked == 2);
        CHECK(summary.passed == 1);
        CHECK(summary.failed == 1);
        CHECK(summary.results.size() == 2);
        if (summary.results.size() == 2) {
            const GoldenEntryResult& rr = summary.results[0];
            CHECK(!rr.passed);
            CHECK(!rr.hash_ok);
            CHECK(rr.metrics_ok);
            bool saw_hash_mismatch = false;
            bool saw_header_mismatch = false;
            for (const std::string& failure : rr.failures) {
                if (failure.find("trace hash mismatch") != std::string::npos) {
                    saw_hash_mismatch = true;
                }
                if (failure.find("does not match manifest expected_hash") != std::string::npos) {
                    saw_header_mismatch = true;
                }
            }
            CHECK(saw_hash_mismatch);
            CHECK(saw_header_mismatch);
            CHECK(summary.results[1].passed);
        }
        CHECK(write_text_file(manifest_path, good_manifest));
    }

    // Tampered metric -> metrics mismatch only.
    {
        std::string text = good_manifest;
        CHECK(replace_once(text, "\"frames\": 33,", "\"frames\": 34,"));
        CHECK(write_text_file(manifest_path, text));
        GoldenVerifySummary summary = verify_golden_corpus(manifest_path);
        CHECK(!summary.ok);
        CHECK(summary.failed == 1);
        if (!summary.results.empty()) {
            const GoldenEntryResult& rr = summary.results[0];
            CHECK(!rr.passed);
            CHECK(rr.hash_ok);
            CHECK(!rr.metrics_ok);
            bool saw_metric = false;
            for (const std::string& failure : rr.failures) {
                if (failure.find("metrics mismatch") != std::string::npos &&
                    failure.find("frames expected=34 actual=33") != std::string::npos) {
                    saw_metric = true;
                }
            }
            CHECK(saw_metric);
        }
        CHECK(write_text_file(manifest_path, good_manifest));
    }

    // Tampered avsync hash -> avsync entry fails while replay entry passes.
    {
        GoldenLoadResult loaded = load_golden_manifest(manifest_path);
        CHECK(loaded.ok && loaded.manifest.entries.size() == 2);
        const std::string avsync_hash = loaded.manifest.entries[1].expected_hash;
        std::string bad_hash = avsync_hash;
        bad_hash[63] = bad_hash[63] == '0' ? '1' : '0';
        std::string text = good_manifest;
        const std::size_t pos = text.find(avsync_hash);
        CHECK(pos != std::string::npos);
        text.replace(pos, avsync_hash.size(), bad_hash);
        CHECK(write_text_file(manifest_path, text));
        GoldenVerifySummary summary = verify_golden_corpus(manifest_path);
        CHECK(!summary.ok);
        CHECK(summary.failed == 1);
        CHECK(summary.results.size() == 2);
        if (summary.results.size() == 2) {
            CHECK(summary.results[0].passed);
            CHECK(!summary.results[1].passed);
            CHECK(!summary.results[1].hash_ok);
            CHECK(summary.results[1].metrics_ok);
            bool saw = false;
            for (const std::string& failure : summary.results[1].failures) {
                if (failure.find("report hash mismatch") != std::string::npos) {
                    saw = true;
                }
            }
            CHECK(saw);
        }
        CHECK(write_text_file(manifest_path, good_manifest));
    }

    // Tampered replay JSON (scenario changed, header hash stale) -> multiple failures.
    {
        ReplayLoadResult decoded = decode_replay_json(good_replay);
        CHECK(decoded.ok);
        ReplayData tampered = decoded.data;
        tampered.header.scenario = "tampered_demo";
        std::string encode_error;
        const std::string tampered_json = encode_replay_json(tampered, &encode_error);
        CHECK_MSG(!tampered_json.empty(), encode_error.c_str());
        CHECK(write_text_file(replay_path, tampered_json));
        GoldenVerifySummary summary = verify_golden_corpus(manifest_path);
        CHECK(!summary.ok);
        CHECK(summary.failed == 1);
        if (!summary.results.empty()) {
            const GoldenEntryResult& rr = summary.results[0];
            CHECK(!rr.passed);
            CHECK(!rr.hash_ok);
            CHECK(!rr.live_record_ok);
            bool saw_scenario = false;
            bool saw_hash = false;
            bool saw_live = false;
            for (const std::string& failure : rr.failures) {
                if (failure.find("header scenario 'tampered_demo' does not match manifest scenario") !=
                    std::string::npos) {
                    saw_scenario = true;
                }
                if (failure.find("trace hash mismatch") != std::string::npos) {
                    saw_hash = true;
                }
                if (failure.find("not byte-identical to live") != std::string::npos) {
                    saw_live = true;
                }
            }
            CHECK(saw_scenario);
            CHECK(saw_hash);
            CHECK(saw_live);
        }
        // Rebaseline repairs the JSON and manifest deterministically.
        GoldenUpdateSummary repaired = update_golden_corpus(manifest_path);
        CHECK_MSG(repaired.ok, repaired.error.c_str());
        CHECK(repaired.updated == 2);
        std::string repaired_manifest;
        std::string repaired_replay;
        CHECK(read_text_file(manifest_path, repaired_manifest));
        CHECK(read_text_file(replay_path, repaired_replay));
        CHECK(repaired_manifest == good_manifest);
        CHECK(repaired_replay == good_replay);
        CHECK(verify_golden_corpus(manifest_path).ok);
    }

    // Missing input file is reported, not crashed on.
    {
        std::error_code ec;
        std::filesystem::remove(replay_path, ec);
        GoldenVerifySummary summary = verify_golden_corpus(manifest_path);
        CHECK(!summary.ok);
        CHECK(summary.failed == 1);
        if (!summary.results.empty()) {
            bool saw = false;
            for (const std::string& failure : summary.results[0].failures) {
                if (failure.find("cannot open file") != std::string::npos) {
                    saw = true;
                }
            }
            CHECK(saw);
        }
        // Recreate via update (regenerate mode rewrites the missing file).
        GoldenUpdateSummary recreated = update_golden_corpus(manifest_path);
        CHECK_MSG(recreated.ok, recreated.error.c_str());
        CHECK(verify_golden_corpus(manifest_path).ok);
    }

    // Failed update surfaces a clear error and does not claim success.
    GoldenUpdateSummary missing_manifest = update_golden_corpus(
        replace_extension_path(work, "missing.json"));
    CHECK(!missing_manifest.ok);
    CHECK(!missing_manifest.error.empty());

    // Update with an unknown entry / kind mismatch fails cleanly.
    GoldenVerifyOptions bad_option;
    bad_option.only_id = "nope";
    GoldenUpdateSummary bad_update = update_golden_corpus(manifest_path, bad_option);
    CHECK(!bad_update.ok);
    CHECK(bad_update.error.find("not found") != std::string::npos);
    GoldenVerifyOptions bad_kind;
    bad_kind.only_id = "placeholder_demo";
    bad_kind.kind_filter_set = true;
    bad_kind.kind_filter = GoldenKind::Avsync;
    GoldenUpdateSummary bad_kind_update = update_golden_corpus(manifest_path, bad_kind);
    CHECK(!bad_kind_update.ok);
    CHECK(bad_kind_update.error.find("does not match kind filter") != std::string::npos);

    // Filtered update only touches the selected entry.
    {
        std::string text = good_manifest;
        CHECK(replace_once(text, "\"frames\": 33,", "\"frames\": 34,"));
        CHECK(write_text_file(manifest_path, text));
        GoldenVerifyOptions only_avsync;
        only_avsync.only_id = "avsync_manual_scheduler";
        GoldenUpdateSummary partial = update_golden_corpus(manifest_path, only_avsync);
        CHECK_MSG(partial.ok, partial.error.c_str());
        CHECK(partial.updated == 1);
        std::string patched;
        CHECK(read_text_file(manifest_path, patched));
        // Replay metrics tamper remains because only the avsync entry was updated.
        CHECK(patched.find("\"frames\": 34,") != std::string::npos);
        GoldenVerifySummary still_bad = verify_golden_corpus(manifest_path);
        CHECK(!still_bad.ok);
        CHECK(still_bad.failed == 1);
    }
}

// ---------------------------------------------------------------------------
// Shell hook adapter + avsync scenario
// ---------------------------------------------------------------------------

void test_shell_adapter_and_avsync() {
    const std::string manifest_path = golden_manifest_path();
    GoldenLoadResult loaded = load_golden_manifest(manifest_path);
    CHECK(loaded.ok);
    if (!loaded.ok || loaded.manifest.entries.size() != 2) {
        return;
    }
    const GoldenEntry& replay_entry = loaded.manifest.entries[0];
    const GoldenEntry& avsync_entry = loaded.manifest.entries[1];

    ShellReplayAdapter adapter(manifest_path);
    CHECK(adapter.goldenManifestPath() == manifest_path);
    GoldenVerifySummary all = adapter.verifyGolden();
    CHECK_MSG(all.ok, all.error.c_str());
    CHECK(all.checked == 2 && all.passed == 2);
    GoldenVerifySummary one = adapter.verifyGolden("placeholder_demo");
    CHECK(one.ok && one.checked == 1 && one.passed == 1);
    GoldenVerifySummary missing = adapter.verifyGolden("missing_entry");
    CHECK(!missing.ok);
    CHECK(missing.error.find("not found") != std::string::npos);

    ShellReplayAdapter unconfigured;
    GoldenVerifySummary unconfigured_result = unconfigured.verifyGolden();
    CHECK(!unconfigured_result.ok);
    CHECK(unconfigured_result.error.find("no golden manifest path") != std::string::npos);

    // Built-in demo recording matches the committed corpus byte-for-byte.
    DemoRecordResult recorded = ShellReplayAdapter::recordBuiltinDemo();
    CHECK_MSG(recorded.ok, recorded.error.c_str());
    CHECK(recorded.live_trace_hash == replay_entry.expected_hash);
    CHECK(ShellReplayAdapter::hashOutput(recorded.trace_text) == recorded.live_trace_hash);
    std::string committed_replay;
    CHECK(read_text_file(golden_replay_json_path(), committed_replay));
    CHECK(encode_replay_json(recorded.data) == committed_replay);

    // Replay against a shell-prepared state machine (queued placeholder boot,
    // same as the recording domain) with a pre-existing observer restored.
    {
        auto ctx = std::make_shared<core::placeholder::PlaceholderContext>();
        core::StateMachine machine;
        core::placeholder::install_placeholder_boot(machine, ctx);
        TraceRecorder user_observer;
        machine.set_observer(&user_observer);
        ShellReplayOutcome outcome =
            ShellReplayAdapter::replayOnMachine(recorded.data, machine);
        CHECK_MSG(outcome.ok, outcome.error.c_str());
        CHECK(outcome.hash_matches);
        CHECK(outcome.expected_hash == replay_entry.expected_hash);
        CHECK(outcome.actual_hash == replay_entry.expected_hash);
        CHECK(outcome.metrics == replay_entry.replay_metrics);
        CHECK(ShellReplayAdapter::hashOutput(outcome.trace_text) == outcome.actual_hash);
        CHECK(machine.observer() == &user_observer);
    }

    // Wrong expected hash -> hash mismatch diagnostic, observer still restored.
    {
        ReplayData bad = recorded.data;
        bad.header.expected_trace_hash = kZeroHash;
        auto ctx = std::make_shared<core::placeholder::PlaceholderContext>();
        core::StateMachine machine;
        core::placeholder::install_placeholder_boot(machine, ctx);
        machine.set_observer(nullptr);
        ShellReplayOutcome outcome = ShellReplayAdapter::replayOnMachine(bad, machine);
        CHECK(!outcome.ok);
        CHECK(!outcome.hash_matches);
        CHECK(outcome.expected_hash == kZeroHash);
        CHECK(outcome.actual_hash == replay_entry.expected_hash);
        CHECK(outcome.error.find("mismatch") != std::string::npos);
        CHECK(machine.observer() == nullptr);
    }

    // Truncated replay (still structurally valid, stale expected hash) fails.
    {
        ReplayData truncated = recorded.data;
        truncated.frames.pop_back();
        auto ctx = std::make_shared<core::placeholder::PlaceholderContext>();
        core::StateMachine machine;
        core::placeholder::install_placeholder_boot(machine, ctx);
        ShellReplayOutcome outcome = ShellReplayAdapter::replayOnMachine(truncated, machine);
        CHECK(!outcome.ok);
        CHECK(!outcome.hash_matches);
        CHECK(!outcome.error.empty());
    }

    // Invalid replay data is rejected before touching the machine.
    {
        ReplayData invalid = recorded.data;
        invalid.header.scenario = "bad scenario with spaces";
        auto ctx = std::make_shared<core::placeholder::PlaceholderContext>();
        core::StateMachine machine;
        core::placeholder::install_placeholder_boot(machine, ctx);
        ShellReplayOutcome outcome = ShellReplayAdapter::replayOnMachine(invalid, machine);
        CHECK(!outcome.ok);
        CHECK(!outcome.error.empty());
        CHECK(machine.observer() == nullptr);
    }

    // Known SHA-256 vector through the adapter hashing helper.
    CHECK(ShellReplayAdapter::hashOutput("abc") ==
          "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");

    // r09 avsync scheduler golden scenario.
    CHECK(avsync_scenarios_available());
    AvsyncScenarioResult first = run_avsync_scenario();
    CHECK_MSG(first.ok, first.error.c_str());
    CHECK(first.scenario == kDefaultAvsyncScenario);
    CHECK(!first.report_text.empty());
    CHECK(first.report_hash == avsync_entry.expected_hash);
    CHECK(sha256_hex(first.report_text) == first.report_hash);
    CHECK(ShellReplayAdapter::hashOutput(first.report_text) == first.report_hash);
    CHECK(first.metrics == avsync_entry.avsync_metrics);
    AvsyncScenarioResult second = run_avsync_scenario(kDefaultAvsyncScenario);
    CHECK(second.ok);
    CHECK(second.report_hash == first.report_hash);
    CHECK(second.report_text == first.report_text);
    CHECK(second.metrics == first.metrics);

    AvsyncScenarioResult unknown = run_avsync_scenario("no_such_scenario");
    CHECK(!unknown.ok);
    CHECK(unknown.error.find("unknown avsync scenario") != std::string::npos);
    CHECK(unknown.report_hash.empty());

    // Manifest/runner kind helpers round-trip.
    GoldenKind kind = GoldenKind::Replay;
    CHECK(parse_golden_kind("replay", &kind) && kind == GoldenKind::Replay);
    CHECK(parse_golden_kind("avsync", &kind) && kind == GoldenKind::Avsync);
    CHECK(!parse_golden_kind("other", &kind));
    CHECK(!parse_golden_kind("replay", nullptr));
    CHECK(std::string(golden_kind_name(GoldenKind::Replay)) == "replay");
    CHECK(std::string(golden_kind_name(GoldenKind::Avsync)) == "avsync");
}

} // namespace

int main() {
    struct TestCase {
        const char* name;
        void (*fn)();
    };
    const TestCase tests[] = {
        {"committed_corpus", test_committed_corpus},
        {"manifest_validation", test_manifest_validation},
        {"tamper_detection", test_tamper_detection},
        {"shell_adapter_and_avsync", test_shell_adapter_and_avsync},
    };
    int failed_tests = 0;
    for (const TestCase& test : tests) {
        const int before_checks = g_checks;
        const int before_failures = g_failures;
        test.fn();
        const bool passed = g_failures == before_failures;
        if (!passed) {
            ++failed_tests;
        }
        std::printf("[%s] %s (%d checks)\n", passed ? "PASS" : "FAIL", test.name,
                    g_checks - before_checks);
    }
    std::printf("dg_regression_tests: %zu tests, %d checks, %d failures\n",
                sizeof(tests) / sizeof(tests[0]), g_checks, g_failures);
    return failed_tests == 0 && g_failures == 0 ? 0 : 1;
}
