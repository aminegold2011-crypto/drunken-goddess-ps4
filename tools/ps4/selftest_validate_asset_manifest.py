#!/usr/bin/env python3
"""Self-test for tools/ps4/validate_asset_manifest.py using synthetic fixtures only.

Creates a temporary asset root with synthetic packs (raw + multi-block zlib + loose video),
verifies the positive cases and a list of negative mutations (alignment, bounds, overlap,
dependency cycle, FAT32-unsafe path, tampered payload, ...). No game data is required.

Usage: python tools/ps4/selftest_validate_asset_manifest.py
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import validate_asset_manifest as V  # noqa: E402

EXAMPLE = REPO_ROOT / "docs" / "ps4" / "examples" / "asset_manifest.example.json"
SCHEMA = REPO_ROOT / "docs" / "ps4" / "asset_manifest.schema.json"


def pad_to(n: int, align: int) -> int:
    return (n + align - 1) // align * align


def make_fixture(tmp: Path):
    root = tmp / "assets"
    (root / "packs").mkdir(parents=True)
    (root / "video").mkdir(parents=True)

    # raw payload
    raw_boot = b"{\"boot\":true}" + b" " * (512 - len(b"{\"boot\":true}"))

    # two independent zlib blocks; block1 compressed length forced to 16-byte multiple
    raw1 = b"DG-BLOCK-A|" + bytes(range(256)) * 20
    while len(zlib.compress(raw1)) % 16 != 0:
        raw1 += b"x"
    c1 = zlib.compress(raw1)
    raw2 = b"DG-BLOCK-B|" + bytes(range(255, -1, -1)) * 20
    c2 = zlib.compress(raw2)
    assert len(c1) % 16 == 0

    blocks_off = 512
    off_block2 = blocks_off + len(c1)
    end_blocks = off_block2 + len(c2)

    off_tex = pad_to(end_blocks, 256)
    tex = bytes((i * 7) % 251 for i in range(4096))

    off_audio = pad_to(off_tex + len(tex), 4096)
    audio = bytes((i * 13) % 253 for i in range(4096))

    pack_size = pad_to(off_audio + len(audio), 4096)
    pack = bytearray(pack_size)
    pack[0:len(raw_boot)] = raw_boot
    pack[blocks_off:blocks_off + len(c1)] = c1
    pack[off_block2:off_block2 + len(c2)] = c2
    pack[off_tex:off_tex + len(tex)] = tex
    pack[off_audio:off_audio + len(audio)] = audio
    pack_bytes = bytes(pack)
    pack_path = root / "packs" / "core.dgpack"
    pack_path.write_bytes(pack_bytes)

    video = bytes((i * 3) % 247 for i in range(4096))
    video_path = root / "video" / "opening.mp4"
    video_path.write_bytes(video)

    manifest = {
        "schema": "dg.asset-manifest/1",
        "manifest_version": 1,
        "game_id": "drunken-goddess-reflux",
        "build_id": "selftest-0001",
        "generated_utc": "2026-12-29T00:00:00Z",
        "generator": "selftest_validate_asset_manifest/1.0",
        "asset_root": "/app0/assets",
        "byte_order": "little",
        "alignment_policy": {
            "min_entry_alignment": 16,
            "page_alignment": 4096,
            "direct_memory_alignment": 2097152,
        },
        "io_hints": {"default_chunk_bytes": 262144, "worker_threads": 2, "max_open_fds": 16},
        "packs": [
            {
                "id": "core",
                "path": "packs/core.dgpack",
                "kind": "core",
                "bytes": pack_size,
                "sha256": hashlib.sha256(pack_bytes).hexdigest(),
                "priority": 0,
            }
        ],
        "entries": [
            {
                "path": "data/boot",
                "type": "data",
                "format": "json",
                "storage": "pack",
                "pack": "core",
                "offset": 0,
                "size": 512,
                "raw_size": 512,
                "codec": "none",
                "align": 16,
                "residency": "resident",
                "priority": 0,
                "sha256": hashlib.sha256(raw_boot).hexdigest(),
                "meta": {"dataset": "boot", "encoding": "utf-8"},
            },
            {
                "path": "data/tables",
                "type": "data",
                "format": "json",
                "storage": "pack",
                "pack": "core",
                "offset": blocks_off,
                "size": len(c1) + len(c2),
                "raw_size": len(raw1) + len(raw2),
                "codec": "zlib",
                "align": 16,
                "residency": "ondemand",
                "priority": 20,
                "blocks": [
                    {"offset": blocks_off, "size": len(c1), "raw_size": len(raw1)},
                    {"offset": off_block2, "size": len(c2), "raw_size": len(raw2)},
                ],
                "sha256": hashlib.sha256(raw1 + raw2).hexdigest(),
                "meta": {"dataset": "tables", "encoding": "utf-8"},
            },
            {
                "path": "textures/ui/panel",
                "type": "texture",
                "format": "bc7",
                "storage": "pack",
                "pack": "core",
                "offset": off_tex,
                "size": len(tex),
                "raw_size": len(tex),
                "codec": "none",
                "align": 256,
                "residency": "preload",
                "priority": 10,
                "gpu_direct": True,
                "deps": ["data/boot"],
                "meta": {"width": 128, "height": 128, "pixel_format": "bc7", "srgb": True, "mip_count": 1},
            },
            {
                "path": "audio/bgm/theme",
                "type": "audio",
                "format": "ogg_vorbis",
                "storage": "pack",
                "pack": "core",
                "offset": off_audio,
                "size": len(audio),
                "raw_size": len(audio),
                "codec": "none",
                "align": 4096,
                "residency": "stream",
                "priority": 80,
                "chunk_size": 4096,
                "meta": {"sample_rate": 48000, "channels": 2, "sample_format": "vorbis", "duration_ms": 1000},
            },
            {
                "path": "video/opening.mp4",
                "type": "video",
                "format": "mp4",
                "storage": "loose",
                "size": len(video),
                "raw_size": len(video),
                "codec": "none",
                "align": 4096,
                "residency": "ondemand",
                "priority": 30,
                "sha256": hashlib.sha256(video).hexdigest(),
                "meta": {
                    "container": "mp4", "video_codec": "h264", "width": 1920, "height": 1080, "duration_ms": 1000
                },
            },
        ],
    }
    return root, manifest


def run(manifest, root, verify=True, use_jsonschema=False):
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    schema_errors = V.validate_with_builtin(manifest, schema)
    if use_jsonschema:
        js = V.validate_with_jsonschema(manifest, schema)
        if js is not None:
            for e in js:
                if e not in schema_errors:
                    schema_errors.append(e)
    sem_errors = V.validate_semantics(manifest, root=root, verify_payloads=verify)
    return schema_errors + sem_errors


def main() -> int:
    failures = 0

    def check(name: str, cond: bool, detail: str = ""):
        nonlocal failures
        if cond:
            print(f"PASS {name}")
        else:
            failures += 1
            print(f"FAIL {name}: {detail}")

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        root, manifest = make_fixture(tmp)

        errs = run(manifest, root, verify=True)
        check("valid fixture passes full semantic + payload verification", not errs, "; ".join(errs[:3]))

        # negative mutations
        def expect_fail(name: str, mutate, needle: str, verify=False):
            m = copy.deepcopy(manifest)
            mutate(m)
            errs2 = run(m, root, verify=verify)
            check(name, any(needle in e for e in errs2), f"needle={needle!r} errors={errs2[:2]}")

        def m_misalign(m):
            m["entries"][2]["offset"] += 8

        def m_bounds(m):
            m["entries"][2]["size"] += 100000

        def m_missing_pack(m):
            m["entries"][0]["pack"] = "nope"

        def m_zlib_expand(m):
            del m["entries"][1]["blocks"]
            m["entries"][1]["raw_size"] = m["entries"][1]["size"]

        def m_upper_path(m):
            m["entries"][0]["path"] = "Data/Boot"

        def m_reserved_name(m):
            m["entries"][0]["path"] = "data/con.json"

        def m_bad_blocks(m):
            m["entries"][1]["blocks"][0]["raw_size"] += 1

        def m_missing_dep(m):
            m["entries"][2]["deps"] = ["data/missing"]

        def m_cycle(m):
            m["entries"][0]["deps"] = ["textures/ui/panel"]

        def m_overlap(m):
            m["entries"][2]["offset"] = 0

        def m_loose_pack(m):
            m["entries"][4]["pack"] = "core"

        def m_stream_codec(m):
            m["entries"][3]["codec"] = "zlib"

        def m_stream_align(m):
            m["entries"][3]["align"] = 16
            m["entries"][3]["offset"] = m["entries"][3]["offset"] + 1

        def m_bad_meta(m):
            del m["entries"][2]["meta"]["width"]

        def m_dup_path(m):
            m["entries"][4]["path"] = "textures/ui/panel"

        expect_fail("misaligned offset rejected", m_misalign, "not aligned")
        expect_fail("out-of-bounds entry rejected", m_bounds, "exceeds pack")
        expect_fail("unknown pack rejected", m_missing_pack, "not declared")
        expect_fail("non-shrinking zlib rejected", m_zlib_expand, "must shrink")
        expect_fail("uppercase path rejected (schema)", m_upper_path, "pattern")
        expect_fail("reserved DOS name rejected", m_reserved_name, "reserved DOS device")
        expect_fail("block raw_size mismatch rejected", m_bad_blocks, "sum(block.raw_size)")
        expect_fail("missing dependency rejected", m_missing_dep, "is not in entries")
        expect_fail("dependency cycle rejected", m_cycle, "dependency cycle")
        expect_fail("overlapping entries rejected", m_overlap, "overlap")
        expect_fail("loose entry with pack rejected", m_loose_pack, "must not have 'pack'")
        expect_fail("stream entry with zlib rejected", m_stream_codec, "requires codec=none")
        expect_fail("stream entry without page alignment rejected", m_stream_align, "page alignment")
        expect_fail("texture meta missing width rejected (schema)", m_bad_meta, "missing required property 'width'")
        expect_fail("duplicate entry path rejected", m_dup_path, "duplicate entry path")

        # on-disk tampering checks
        m = copy.deepcopy(manifest)
        m["packs"][0]["sha256"] = "0" * 64
        errs3 = run(m, root, verify=False)
        check("pack sha256 mismatch detected with --root", any("sha256" in e for e in errs3), str(errs3[:2]))

        pack_file = root / "packs" / "core.dgpack"
        original = pack_file.read_bytes()
        tampered = bytearray(original)
        tampered[100] ^= 0xFF  # inside first zlib block
        pack_file.write_bytes(bytes(tampered))
        m = copy.deepcopy(manifest)
        m["packs"][0]["sha256"] = hashlib.sha256(bytes(tampered)).hexdigest()
        errs4 = run(m, root, verify=True)
        check("tampered zlib payload detected by --verify-payloads", any("decompress failed" in e or "sha256" in e for e in errs4), str(errs4[:2]))
        pack_file.write_bytes(original)

        # example manifest against zero-filled synthetic root
        if EXAMPLE.is_file():
            ex = json.loads(EXAMPLE.read_text(encoding="utf-8"))
            ex_root = tmp / "example_root"
            (ex_root / "packs").mkdir(parents=True)
            (ex_root / "video").mkdir(parents=True)
            for p in ex["packs"]:
                (ex_root / p["path"]).write_bytes(b"\x00" * p["bytes"])
            for e in ex["entries"]:
                if e["storage"] == "loose":
                    (ex_root / e["path"]).write_bytes(b"\x00" * e["size"])
            errs_ex = run(ex, ex_root, verify=False, use_jsonschema=True)
            check("committed example manifest validates (schema+semantics+pack hashes)", not errs_ex, "; ".join(errs_ex[:3]))
            errs_ex_nofile = run(ex, None, verify=False, use_jsonschema=True)
            check("committed example manifest validates without root", not errs_ex_nofile, "; ".join(errs_ex_nofile[:3]))

    print(f"RESULT: {'ALL PASS' if failures == 0 else str(failures) + ' FAILURE(S)'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
