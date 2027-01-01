#!/usr/bin/env python3
"""Unit tests for tools/ps4/p93/agent6/verify_runtime_merge_agent6.py.

Run from the repo root::

    python -m unittest discover -s tests/ps4/p93/agent6 -p "test_*.py" -v

All fixtures are synthetic (small byte strings with their SHA-256 computed at
test time); no original game or release artifacts are required.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "ps4" / "p93" / "agent6"))

import verify_runtime_merge_agent6 as V  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pin(data: bytes) -> tuple[int, str]:
    return (len(data), sha(data))


@contextlib.contextmanager
def patched(**overrides):
    old = {name: getattr(V, name) for name in overrides}
    try:
        for name, value in overrides.items():
            setattr(V, name, value)
        yield
    finally:
        for name, value in old.items():
            setattr(V, name, value)


# ---------------------------------------------------------------------------
# Synthetic source tree
# ---------------------------------------------------------------------------
RUNTIME_REL = [
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/runtime_engine.h",
    "src/ps4_app/runtime_state_telemetry.cpp",
    "src/ps4_app/runtime_state_telemetry.h",
    "src/ps4_app/replay_runtime_input.cpp",
    "src/ps4_app/replay_runtime_input.hpp",
    "src/ps4_app/runtime_facade.cpp",
    "src/ps4_app/runtime_facade.h",
    "src/ps4_app/device_markers.cpp",
    "src/ps4_app/device_markers.h",
    "src/ps4_app/runtime_entry_flow.cpp",
    "src/ps4_app/runtime_entry_flow.h",
]
GNM_REL = [
    "src/render/ps4/ps4_gnm_backend.cpp",
    "src/render/ps4/ps4_gnm_backend.h",
    "src/render/ps4/ps4_gnm_device.h",
    "src/render/ps4/ps4_gnm_device_ps4.cpp",
    "src/render/ps4/ps4_gnm_device_ps4.h",
]
BASE_REL = [
    "src/gameplay/scoring.cpp",
    "src/gameplay/scoring.h",
    "src/scoring_ui/scoring_ui.cpp",
    "src/scoring_ui/scoring_ui.h",
    "src/scoring_ui/recovered_result_composition.cpp",
    "src/scoring_ui/recovered_result_composition.h",
]
ENTRY_REL = [
    "src/ps4_app/ps4_entry.cpp",
    "src/ps4_app/ps4_runtime_ports.cpp",
    "src/ps4_app/ps4_runtime_ports.h",
    "src/ps4_app/CMakeLists.txt",
    "src/render/ps4/CMakeLists.txt",
]
SESSION_REL = ["src/gameplay/main_game_session.cpp", "src/gameplay/main_game_session.h"]
P87_REL = [
    "src/gameplay/p87_agent43_fam_level_state.cpp",
    "src/gameplay/bar_rules.cpp",
]
SYNTH_HOOK = (
    b"deps.scoring_hooks.victory_coin_reward = [](const scoring::VictoryCoinInput&)\n"
    b"    -> std::optional<int> { return 100; };\n"
)


def _source_blob(rel: str, *, hook: bool = False) -> bytes:
    if rel == "src/render/ps4/ps4_gnm_backend.cpp":
        return b'default_ps4_shader_dir uses DG_PS4_DEFAULT_SHADER_DIR "/app0/assets/shaders"\n'
    if rel == "src/render/ps4/CMakeLists.txt":
        return b'set(DG_PS4_SHADER_DIR "/app0/assets/shaders" CACHE PATH "")\n'
    if rel == "src/ps4_app/ps4_entry.cpp":
        return b"// RuntimeEngine runtime_entry_flow.h dispatchEntryFlowInput\n"
    if rel == "src/gameplay/main_game_session.cpp":
        head = SYNTH_HOOK if hook else b"// recovered evaluate_victory_coin_reward (no host hook)\n"
        return head + b"// session body\n"
    return f"// synthetic blob for {rel}\n".encode()


def _source_files(*, hook: bool = False) -> dict[str, bytes]:
    rels = RUNTIME_REL + GNM_REL + BASE_REL + ENTRY_REL + SESSION_REL + P87_REL
    return {rel: _source_blob(rel, hook=hook) for rel in rels}


def _source_overrides(files: dict[str, bytes]) -> dict[str, object]:
    def pins(rels: list[str]) -> dict[str, tuple[int, str]]:
        return {rel: pin(files[rel]) for rel in rels}

    return {
        "RUNTIME_PINS": pins(RUNTIME_REL),
        "GNM_PINS": pins(GNM_REL),
        "FINAL_GAMEPLAY_BASE_PINS": pins(BASE_REL),
        "FINAL_SESSION_VARIANTS": {"p95_p87_5ad3c14a": pins(SESSION_REL)},
        "P87_EXTRA_PINS": pins(P87_REL),
        "ENTRY_VARIANTS": {"synthetic_entry": pins(ENTRY_REL)},
        "REJECTED_ENTRY_SHA256": {"0" * 64: "synthetic rejected auto-flow entry"},
        "STALE_SOURCE_LABELS": {},
    }


def write_source_tree(root: Path, files: dict[str, bytes]) -> None:
    for rel, data in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


class SourceAuditTests(unittest.TestCase):
    def _run(self, files: dict[str, bytes], overrides: dict[str, object] | None = None):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_source_tree(root, files)
            opts = _source_overrides(files)
            if overrides:
                opts.update(overrides)
            with patched(**opts):
                a = V.Audit()
                ev = V.audit_source(a, V.source_from_dir(root), "synthetic")
        return a, ev

    def test_clean_source_passes(self):
        files = _source_files()
        a, ev = self._run(files)
        self.assertEqual([], a.failures())
        self.assertEqual("p95_p87_5ad3c14a", ev["session_variant"])
        self.assertTrue(any(c["group"] == "p87" and c["ok"] for c in a.checks))
        # No stale warning on both structural and pin checks.
        self.assertTrue(all(c["ok"] for c in a.checks))

    def test_synthetic_coin_hook_is_rejected_even_if_rehashed(self):
        clean_opts = _source_overrides(_source_files())
        files = _source_files(hook=True)
        a, _ = self._run(files, clean_opts)
        failed = {c["name"] for c in a.failures()}
        self.assertIn("source.main_game_session.no_synthetic_victory_coin_hook", failed)
        self.assertIn("source.main_game_session.pin_final_variant", failed)

    def test_hook_regex_matches_and_ignores_recovered_evaluation(self):
        self.assertTrue(V.has_synthetic_coin_hook(SYNTH_HOOK.decode()))
        self.assertFalse(
            V.has_synthetic_coin_hook(
                "const auto r = evaluate_victory_coin_reward(input, ctx.scoring_hooks);"
            )
        )
        self.assertFalse(
            V.has_synthetic_coin_hook(
                "deps.scoring_hooks.victory_coin_reward = [](const VictoryCoinInput& in) "
                "-> std::optional<int> { return evaluate(in); };"
            )
        )

    def test_entry_wiring_missing_dispatch_is_rejected(self):
        clean_opts = _source_overrides(_source_files())
        files = _source_files()
        files["src/ps4_app/ps4_entry.cpp"] = b"// auto-flow, no input dispatch\n"
        a, _ = self._run(files, clean_opts)
        failed = {c["name"] for c in a.failures()}
        self.assertIn("source.entry_wiring", failed)
        self.assertIn("source.ps4_entry.runtime_engine_wiring", failed)

    def test_stale_scoring_blob_is_flagged_with_diagnosis(self):
        files = _source_files()
        stale = b"// stale pre-3249452b scoring\n"
        files["src/gameplay/scoring.cpp"] = stale
        opts = _source_overrides(files)
        opts["FINAL_GAMEPLAY_BASE_PINS"] = dict(opts["FINAL_GAMEPLAY_BASE_PINS"])
        opts["FINAL_GAMEPLAY_BASE_PINS"]["src/gameplay/scoring.cpp"] = pin(b"// expected final\n")
        opts["STALE_SOURCE_LABELS"] = {sha(stale): "pre-3249452b scoring.cpp (old evidence table)"}
        a, _ = self._run(files, opts)
        stale_checks = [
            c for c in a.failures() if c["name"] == "source.src/gameplay/scoring.cpp"
        ]
        self.assertEqual(1, len(stale_checks))
        self.assertIn("pre-3249452b", stale_checks[0]["detail"]["diagnosis"])

    def test_gnm_bad_default_source_default_is_rejected(self):
        files = _source_files()
        files["src/render/CMakeLists.txt"] = b'set(DG_PS4_SHADER_DIR "/app0/assets/shaders")\n'
        # entry pin now mismatches (expected) and the structural check accepts
        # the clean CMake default; mutate it to a host path to exercise failure.
        files["src/render/CMakeLists.txt"] = (
            b'set(DG_PS4_SHADER_DIR "C:/Program Files/Git/app0/assets/shaders")\n'
        )
        a, _ = self._run(files)
        failed = {c["name"] for c in a.failures()}
        self.assertIn("source.render_cmake.shader_dir_default", failed)

    def test_cli_json_includes_source_evidence(self):
        import io
        from contextlib import redirect_stdout
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = V.main(
                    [
                        "source",
                        "--git-repo",
                        str(ROOT),
                        "--git-ref",
                        "HEAD",
                        "--json",
                        str(out),
                        "--quiet",
                    ]
                )
            # This repo branch may or may not contain the pinned runtime blobs;
            # either way the JSON must be written with source evidence merged.
            self.assertIn(rc, (0, 2))
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual("source", doc["evidence"]["mode"])
            self.assertIn("session_variant", doc["evidence"]["source"])
            self.assertIn("files", doc["evidence"]["source"])
            self.assertEqual(
                doc["summary"]["total"], len(doc["checks"])
            )

    def test_source_from_git_reads_pinned_blob(self):
        # The verifier repo itself contains a known file; getter must return bytes.
        getter = V.source_from_git(ROOT, "HEAD")
        data = getter("tools/ps4/p93/agent6/verify_runtime_merge_agent6.py")
        if data is not None:
            self.assertTrue(data.startswith(b"#!/usr/bin/env python3"))
        self.assertIsNone(getter("definitely/not/a/file"))


# ---------------------------------------------------------------------------
# ELF / eboot tests
# ---------------------------------------------------------------------------
def make_elf(extra: bytes = b"") -> bytes:
    base = bytearray(b"\x7fELF\x02\x01\x01" + b"\x00" * 20)
    for marker in V.ELF_REQUIRED_MARKERS:
        base += marker + b"\x00"
    base += b"/app0/assets/shaders\x00"
    base += extra
    base += b"\x00" * 160
    return bytes(base)


class ElfAuditTests(unittest.TestCase):
    def _audit_elf(self, data: bytes, expect_sha: str | None = None, **overrides):
        opts = {"MIN_ELF_BYTES": 64}
        opts.update(overrides)
        with patched(**opts):
            a = V.Audit()
            ev = V.audit_elf(a, data, "synthetic.elf", expect_sha)
        return a, ev

    def test_clean_unknown_elf_passes_structurally(self):
        a, ev = self._audit_elf(make_elf())
        self.assertEqual([], a.failures())
        self.assertIsNone(ev["canonical_label"])

    def test_host_mangled_shader_path_is_rejected(self):
        data = make_elf(b"C:/Program Files/Git/app0/assets/shaders\x00")
        a, _ = self._audit_elf(data)
        failed = {c["name"] for c in a.failures()}
        self.assertIn("shader_dir.no_host_mangled_path", " ".join(failed))
        self.assertIn("elf.shader_dir.no_host_mangled_path", failed)
        self.assertIn("elf.no_host_drive_paths", failed)

    def test_missing_runtime_marker_is_rejected(self):
        data = make_elf().replace(b"RuntimeEngine", b"MissingEngine")
        a, _ = self._audit_elf(data)
        failed = {c["name"] for c in a.failures()}
        self.assertIn("elf.runtime_markers", failed)

    def test_sha_classification_bad_stale_canonical(self):
        data = make_elf()
        h = sha(data)
        a, _ = self._audit_elf(data, BAD_ELFS={h: "synthetic bad"})
        self.assertIn("elf.not_known_bad_sha256", {c["name"] for c in a.failures()})

        a, ev = self._audit_elf(data, STALE_SOURCE_ELFS={h: (len(data), "synthetic stale")})
        self.assertIn("elf.not_known_stale_source_sha256", {c["name"] for c in a.failures()})
        self.assertEqual("synthetic stale", ev["stale_source"])

        a, ev = self._audit_elf(data, CANONICAL_ELF_CANDIDATES={h: (len(data), "synthetic canonical")})
        self.assertEqual([], a.failures())
        self.assertEqual("synthetic canonical", ev["canonical_label"])

    def test_expect_sha_and_size_mismatch_fail(self):
        data = make_elf()
        a, _ = self._audit_elf(data, expect_sha="f" * 64)
        self.assertIn("elf.expected_sha256", {c["name"] for c in a.failures()})
        a, _ = self._audit_elf(data, MIN_ELF_BYTES=100000)
        self.assertIn("elf.minimum_payload_size", {c["name"] for c in a.failures()})

    def test_eboot_clean_passes_and_host_path_fails(self):
        good = V.FSELF_MAGIC + b"".join(m + b"\x00" for m in V.EBOOT_REQUIRED_MARKERS)
        good += b"/app0/assets/shaders\x00C:/dgps4-a30/work/input.elf\x00"
        with patched(MIN_ELF_BYTES=64):
            a = V.Audit()
            V.audit_eboot_bytes(a, good)
        self.assertEqual([], a.failures(), a.failures())

        bad = good + b"C:/Program Files/Git/app0/assets/shaders\x00"
        with patched(MIN_ELF_BYTES=64):
            a = V.Audit()
            V.audit_eboot_bytes(a, bad)
        failed = {c["name"] for c in a.failures()}
        self.assertIn("eboot.shader_dir.no_host_mangled_path", failed)
        self.assertIn("eboot.no_host_drive_paths", failed)


# ---------------------------------------------------------------------------
# extract_entry test
# ---------------------------------------------------------------------------
class ExtractEntryTests(unittest.TestCase):
    def test_zlib_and_blocks(self):
        raw1, raw2 = b"hello world " * 20, b"second block " * 20
        comp1, comp2 = zlib.compress(raw1), zlib.compress(raw2)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "packs").mkdir()
            blob = comp1 + comp2
            (root / "packs" / "data.pack").write_bytes(blob)
            manifest = {"packs": [{"id": "data", "path": "packs/data.pack"}]}
            single = {
                "pack": "data",
                "offset": 0,
                "size": len(comp1),
                "codec": "zlib",
            }
            blocks = {
                "pack": "data",
                "blocks": [
                    {"offset": 0, "size": len(comp1)},
                    {"offset": len(comp1), "size": len(comp2)},
                ],
            }
            self.assertEqual(raw1, V.extract_entry(root, manifest, single))
            self.assertEqual(raw1 + raw2, V.extract_entry(root, manifest, blocks))
            raw_entry = {"pack": "data", "offset": 0, "size": 4, "codec": "none"}
            self.assertEqual(blob[:4], V.extract_entry(root, manifest, raw_entry))


# ---------------------------------------------------------------------------
# Synthetic package stage / extract fixture
# ---------------------------------------------------------------------------
MOVIE_BYTES = b"FAKE-MP4-PAYLOAD-0123456789"
SHADER_BYTES = b"\x00\x01SHADER-BYTES\xff"
BOOT_BYTES = b'{"boot": true}\n'
MANIFEST_COPIES = (
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
)


def build_artifact_fixture(root: Path, *, stage: bool = True) -> tuple[dict[str, object], dict[str, object]]:
    """Create a minimal synthetic stage/extract tree; return (patched_consts, meta)."""
    scored = {
        "schema": "dgps4.gameplay.scoring/1",
        "counts": {
            "characters": 2,
            "maxLevel": 20,
            "minLevel": 1,
            "playerLevelRows": 20,
            "totalXpToLevelHard": 1934,
            "totalXpToLevelNormal": 1372,
        },
        "data": {
            "playerLevelTable": {
                "rows": [{"level": i + 1} for i in range(20)],
                "rowCount": 20,
                "asset": "synthetic",
            }
        },
    }
    scoring_raw = json.dumps(scored, sort_keys=True).encode()
    input_paths = [f"input/{i:02d}" for i in range(18)]
    input_paths.append("gameplay/scoring")
    input_paths.extend(["input/aggregate_0", "input/aggregate_1"])

    raw_by_path: dict[str, bytes] = {}
    for p in input_paths:
        if p == "gameplay/scoring":
            raw_by_path[p] = scoring_raw
        elif p.startswith("input/"):
            raw_by_path[p] = f"payload:{p}".encode()
    pack = bytearray()
    entries = []
    by_path: dict[str, dict[str, object]] = {}
    for p in input_paths:
        raw = raw_by_path[p]
        comp = zlib.compress(raw, 9)
        offset = len(pack)
        pack += comp
        entry = {
            "path": p,
            "pack": "data",
            "offset": offset,
            "size": len(comp),
            "raw_size": len(raw),
            "sha256": sha(raw),
            "codec": "zlib",
        }
        entries.append(entry)
        by_path[p] = entry

    # boot file
    boot_rel = "analysis/gameplay/blueprint_probe.json"
    (root / boot_rel).parent.mkdir(parents=True, exist_ok=True)
    (root / boot_rel).write_bytes(BOOT_BYTES)

    # movie + manifest
    movie_rel = "movies/movie_00.mp4"
    (root / movie_rel).parent.mkdir(parents=True, exist_ok=True)
    (root / movie_rel).write_bytes(MOVIE_BYTES)
    manifest_obj = {
        "schema": "dgps4.prepared-movies.v1",
        "policy": "uniform720",
        "generated_utc": "2027-01-01T00:00:00Z",
        "source_manifest": {"sha256": "s" * 64, "videos": 1},
        "summary": {
            "outputs": 1,
            "failed": 0,
            "escalated": 0,
            "output_bytes": len(MOVIE_BYTES),
            "output_resolutions": {"1280x720": 1},
            "output_video_profiles": {"High@L4.0": 1},
            "pack_digest_sha256": "p" * 64,
        },
        "videos": [
            {
                "ok": True,
                "action": "transcode",
                "index": 0,
                "output_relpath": movie_rel,
                "output": {
                    "width": 1280,
                    "height": 720,
                    "profile": "High",
                    "level": 40,
                    "bytes": len(MOVIE_BYTES),
                    "sha256": sha(MOVIE_BYTES),
                },
            }
        ],
    }
    manifest_bytes = json.dumps(manifest_obj, sort_keys=True).encode()
    for rel in MANIFEST_COPIES:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(manifest_bytes)

    # shader
    shader_rel = "assets/shaders/clear.frag.sb"
    (root / shader_rel).parent.mkdir(parents=True, exist_ok=True)
    (root / shader_rel).write_bytes(SHADER_BYTES)

    # bundle assets manifest + pack
    assets_root = root / "assets"
    (assets_root / "packs").mkdir(parents=True, exist_ok=True)
    (assets_root / "packs" / "data.pack").write_bytes(bytes(pack))
    xmanifest = {
        "schema": "synthetic",
        "packs": [{"id": "data", "path": "packs/data.pack"}],
        "entries": entries,
    }
    (assets_root / "manifest.json").write_text(json.dumps(xmanifest), encoding="utf-8")

    # eboot
    eboot = V.FSELF_MAGIC + b"".join(m + b"\x00" for m in V.EBOOT_REQUIRED_MARKERS)
    eboot += b"/app0/assets/shaders\x00C:/dgps4-a30/build/input.elf\x00"
    (root / "eboot.bin").write_bytes(eboot)

    # stage vs extract marker
    sce = root / "sce_sys"
    sce.mkdir(parents=True, exist_ok=True)
    if stage:
        (sce / "param.sfo").write_bytes(b"synthetic-sfo")
        (root / "pkg.gp4").write_bytes(b"gp4")
    else:
        (sce / "keystone").write_bytes(b"k" * 96)

    # shape constants from the actual synthetic tree
    all_files = sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
    )
    counts: dict[str, int] = {}
    for rel in all_files:
        top = rel.split("/", 1)[0]
        counts[top] = counts.get(top, 0) + 1
    stage_counts = {
        k: v for k, v in counts.items() if k not in ("eboot.bin", "pkg.gp4")
    }
    stage_total = len([r for r in all_files if r != "pkg.gp4"])
    extract_total = len(all_files)

    # build-info
    sc_entry = by_path["gameplay/scoring"]
    build_info = (
        "render_ps4_gnm=ON\n"
        "split_release=0\n"
        "packaging=ok\n"
        f"eboot_sha256={sha(eboot)}\n"
        f"eboot_bytes={len(eboot)}\n"
        f"elf_sha256={'a' * 64}\n"
        "elf_bytes=2000000\n"
        f"shader_manifest_sha256={V.SHADER_MANIFEST_SHA256}\n"
        f"extra_file_count={V.EXTRA_FILE_COUNT}\n"
        f"prepared_movies_manifest_sha256={sha(manifest_bytes)}\n"
    )
    bi_path = root.parent / "build-info.txt"
    bi_path.write_text(build_info, encoding="utf-8")

    p86_pins: dict[str, tuple[int, str] | None] = {}
    for p in input_paths:
        if p in ("input/aggregate_0", "input/aggregate_1"):
            p86_pins[p] = None
        else:
            raw = raw_by_path[p]
            p86_pins[p] = (len(raw), sha(raw))

    consts: dict[str, object] = {
        "BOOT_FILES": {boot_rel: pin(BOOT_BYTES)},
        "MANIFEST_COPIES": MANIFEST_COPIES,
        "MANIFEST_PIN_SHA256": sha(manifest_bytes),
        "MANIFEST_PIN_BYTES": len(manifest_bytes),
        "MANIFEST_KNOWN_SEMANTIC_SHA256": {},
        "STALE_MANIFEST_SHA256": "0" * 64,
        "MOVIE_COUNT": 1,
        "MOVIE_TOTAL_BYTES": len(MOVIE_BYTES),
        "UNIFORM720_PACK_DIGEST": "p" * 64,
        "SOURCE_MANIFEST_SHA256": "s" * 64,
        "SHADERS": {"clear.frag.sb": pin(SHADER_BYTES)},
        "P86_INPUTS": p86_pins,
        "P86_SOURCE_BY_ENTRY": {},
        "P86_AGGREGATE_COUNT": 2,
        "BUNDLE_MANIFEST_ENTRIES": len(input_paths),
        "SCORING_PACK": "data",
        "SCORING_OFFSET": sc_entry["offset"],
        "SCORING_SIZE": sc_entry["size"],
        "SCORING_RAW_BYTES": len(scoring_raw),
        "SCORING_SHA256": sha(scoring_raw),
        "STAGE_COUNTS": stage_counts,
        "STAGE_TOTAL_FILES": stage_total,
        "EXTRACT_TOTAL_FILES": extract_total,
    }
    meta = {
        "boot_rel": boot_rel,
        "movie_rel": movie_rel,
        "shader_rel": shader_rel,
        "manifest_bytes": manifest_bytes,
        "build_info": bi_path,
        "eboot": eboot,
    }
    return consts, meta


class ArtifactAuditTests(unittest.TestCase):
    def _setup(self, *, stage: bool = True):
        td = tempfile.TemporaryDirectory()
        base = Path(td.name)
        root = base / "root"
        root.mkdir()
        consts, meta = build_artifact_fixture(root, stage=stage)
        return td, root, consts, meta

    def _run(self, root, consts, meta, **kwargs):
        with patched(**consts):
            a = V.Audit()
            ev = V.audit_artifact(
                a,
                root,
                build_info=meta["build_info"],
                **kwargs,
            )
        return a, ev

    def test_stage_fixture_passes(self):
        td, root, consts, meta = self._setup(stage=True)
        try:
            a, ev = self._run(root, consts, meta)
            self.assertEqual([], a.failures(), a.failures())
            self.assertEqual("stage", ev["shape"]["mode"])
        finally:
            td.cleanup()

    def test_extract_fixture_passes(self):
        td, root, consts, meta = self._setup(stage=False)
        try:
            a, ev = self._run(root, consts, meta)
            self.assertEqual([], a.failures(), a.failures())
            self.assertEqual("extract", ev["shape"]["mode"])
        finally:
            td.cleanup()

    def test_missing_boot_file_fails(self):
        td, root, consts, meta = self._setup()
        try:
            (root / meta["boot_rel"]).unlink()
            a, _ = self._run(root, consts, meta)
            self.assertIn(
                "boot.analysis/gameplay/blueprint_probe.json",
                {c["name"] for c in a.failures()},
            )
        finally:
            td.cleanup()

    def test_corrupt_movie_fails(self):
        td, root, consts, meta = self._setup()
        try:
            p = root / meta["movie_rel"]
            p.write_bytes(p.read_bytes()[:-1] + b"X")
            a, _ = self._run(root, consts, meta)
            self.assertIn("movies.payloads_match_manifest", {c["name"] for c in a.failures()})
        finally:
            td.cleanup()

    def test_corrupt_shader_fails(self):
        td, root, consts, meta = self._setup()
        try:
            (root / meta["shader_rel"]).write_bytes(b"tampered")
            a, _ = self._run(root, consts, meta)
            self.assertIn("shaders.sb_hashes", {c["name"] for c in a.failures()})
        finally:
            td.cleanup()

    def test_manifest_unpinned_fails_but_allow_override_accepts_semantics(self):
        td, root, consts, meta = self._setup()
        try:
            old = meta["manifest_bytes"]
            new = old.replace(b"2027-01-01T00:00:00Z", b"2027-01-01T00:00:01Z")
            self.assertEqual(len(old), len(new))
            for rel in MANIFEST_COPIES:
                (root / rel).write_bytes(new)
            a, _ = self._run(root, consts, meta)
            self.assertIn(
                "manifest.analysis/video/prepared_movies_manifest.json.pinned_sha256",
                {c["name"] for c in a.failures()},
            )
            # With explicit allow, same length + identical copies + semantics pass.
            a2, _ = self._run(root, consts, meta, allow_manifest_shas=[sha(new)])
            self.assertEqual([], a2.failures(), a2.failures())
        finally:
            td.cleanup()

    def test_bad_and_stale_elf_anchors_fail(self):
        td, root, consts, meta = self._setup()
        try:
            bi = meta["build_info"]
            original = bi.read_text(encoding="utf-8")
            bi.write_text(
                original.replace("a" * 64, "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"),
                encoding="utf-8",
            )
            a, _ = self._run(root, consts, meta)
            self.assertIn(
                "build_info.elf_sha_not_known_bad",
                {c["name"] for c in a.failures()},
            )
            bi.write_text(
                original.replace("a" * 64, "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208"),
                encoding="utf-8",
            )
            a, _ = self._run(root, consts, meta)
            self.assertIn(
                "build_info.elf_sha_not_stale_source",
                {c["name"] for c in a.failures()},
            )
        finally:
            td.cleanup()

    def test_build_info_missing_v21_metadata_fails(self):
        td, root, consts, meta = self._setup()
        try:
            bi = meta["build_info"]
            lines = bi.read_text(encoding="utf-8").splitlines()
            lines = [
                ln
                for ln in lines
                if not ln.startswith("extra_file_count=")
                and not ln.startswith("prepared_movies_manifest_sha256=")
            ]
            bi.write_text("\n".join(lines) + "\n", encoding="utf-8")
            a, _ = self._run(root, consts, meta)
            failed = {c["name"] for c in a.failures()}
            self.assertIn("build_info.extra_file_count", failed)
            self.assertIn("build_info.prepared_movies_manifest_pin", failed)
        finally:
            td.cleanup()

    def test_eboot_host_shader_path_fails(self):
        td, root, consts, meta = self._setup()
        try:
            eb = root / "eboot.bin"
            eb.write_bytes(eb.read_bytes() + b"C:/Program Files/Git/app0/assets/shaders\x00")
            a, _ = self._run(root, consts, meta)
            failed = {c["name"] for c in a.failures()}
            self.assertIn("eboot.shader_dir.no_host_mangled_path", failed)
            self.assertIn("eboot.no_host_drive_paths", failed)
        finally:
            td.cleanup()

    def test_p86_scoring_mismatch_fails(self):
        td, root, consts, meta = self._setup()
        try:
            consts2 = dict(consts)
            consts2["SCORING_SHA256"] = "f" * 64
            a, _ = self._run(root, consts2, meta)
            failed = {c["name"] for c in a.failures()}
            self.assertIn("p86.scoring_anchor", failed)
        finally:
            td.cleanup()


if __name__ == "__main__":
    unittest.main()
