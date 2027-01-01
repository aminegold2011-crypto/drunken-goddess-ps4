#!/usr/bin/env python3
"""P02-D original-game comparison for shaders + shader containers (agent-54).

Compares the canonical PS4 package's shader payload against the ORIGINAL
Windows shipping build in ``C:\\dgps4-cache\\original``:

  1. Re-hashes the original container files (exe, .pak, .ucas, .utoc,
     global.*) and checks them against the pins used by the repo's
     ``analysis/rendering/render_sources.json``.
  2. Reads the 2 original ``*.ushaderbytecode`` ShaderCodeLibrary files
     directly out of the original ``.ucas`` (uncompressed IoStore chunks) and
     verifies size + SHA-256 + SHA-1 against ``analysis/extraction/manifest.part-001.jsonl``
     and ``analysis/rendering/render_sources.json``.
  3. Oodle-decompresses the 3 original PCD3D_SM5 shader files stored in the
     original ``.pak`` (Engine/GlobalShaderCache-PCD3D_SM5.bin and the two
     ``ShaderTypeInfo-*.stinfo``) using the OodleLZ_Decompress statically
     linked in the original exe (same technique as tools/extract_pak_oodle.py)
     and verifies size + SHA-256 + SHA-1 against ``shipped_files.json``,
     ``manifest.part-002.jsonl`` and ``render_sources.json``.
  4. Re-validates the 7 GNM PSBC/PSSL0.4 ``.sb`` blobs extracted from the
     canonical PKG c1d9a22a (pins + regenerated manifest 8cfd506e) and compares
     them with the original shader files.

What the comparison can and cannot prove:
  * CAN prove: the original game ships Windows/D3D11 SM5 UE5.8 shader data
    (5 files, verified from original bytes); the PS4 build ships 7 real
    PS4 GNM PSBC PSSL 0.4 `.sb` blobs (verified from PKG bytes); the two sets
    are disjoint (no copied Windows shader data in the PKG), and the PKG tree
    embeds no original game container/binary hashes or Windows binary types.
  * CANNOT prove here: byte-equality or rendered-output equivalence between
    the original UE5 D3D11 SM5 shader pipeline and the PS4 GNM PSBC shaders.
    Different GPU ISA/engine renderer: this is a cross-target semantic
    comparison only.  Console shader execution/visual parity is PENDING (no
    PS4 hardware).

Run:
  python tools/ps4/par02/agent54/compare_original_shaders_agent54.py \
      --json reports/evidence/par02/agent54/p02d_original_comparison_shaders.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO_DEFAULT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO_DEFAULT / "tools"))
import audit_embedded_elf_shaders_agent54 as A  # noqa: E402

SCHEMA = "dgps4.par02.agent54.original-shader-comparison/v1"
TASK = "par02"
AGENT = 54

ORIGINAL_FILES = {
    "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe": (
        151393064, "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"),
    "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak": (
        592471391, "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"),
    "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas": (
        390163568, "03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b"),
    "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc": (
        849459, "6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0"),
    "Content/Paks/global.ucas": (
        3485872, "40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412"),
    "Content/Paks/global.utoc": (
        842, "df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada"),
}

# Original PCD3D_SM5 shader files stored Oodle-compressed in the original .pak.
ORIGINAL_PAK_SHADERS = {
    "Engine/GlobalShaderCache-PCD3D_SM5.bin": {
        "entry_offset": 44417024, "data_offset": 44417561, "header_size": 537,
        "stored_size": 230358, "bytes": 1931865, "block_count": 30, "block_size": 65536,
        "sha256": "a50bf3ce8c56df13867e60ed1b6af4fc4e1b7b755ffbd991357a167dc6bc481b",
        "sha1": "421d48d236057417fcbe06ebafe613e162b765c9",
        "kind": "global_shader_cache",
        "role": "Engine global shader cache, PCD3D_SM5 (D3D11 SM5)",
    },
    "PUKEY_GODDESS_SHOT_TRICK/Content/ShaderTypeInfo-Global-PCD3D_SM5-PCD3D_SM5.stinfo": {
        "entry_offset": 591910912, "data_offset": 591910985, "header_size": 73,
        "stored_size": 11226, "bytes": 47360, "block_count": 1, "block_size": 47360,
        "sha256": "98ebe9a2f0b25d32fdf8173b92380deaf035fac50ea08db18248ada83047f513",
        "sha1": "33dbbeb57d1993c5980b3e1e5eb0248462e7aff4",
        "kind": "shader_type_info",
        "role": "UE ShaderTypeInfo metadata, PCD3D_SM5 only",
    },
    "PUKEY_GODDESS_SHOT_TRICK/Content/ShaderTypeInfo-PUKEY_GODDESS_SHOT_TRICK-PCD3D_SM5-PCD3D_SM5.stinfo": {
        "entry_offset": 591923200, "data_offset": 591923273, "header_size": 73,
        "stored_size": 1712, "bytes": 13824, "block_count": 1, "block_size": 13824,
        "sha256": "bbc245ac1da2519f672de0fe053d579407b46373f0c5916739bd801abefe09bc",
        "sha1": "a132bba25323a4cf22e8cff22fba06176e99b253",
        "kind": "shader_type_info",
        "role": "UE ShaderTypeInfo metadata (game), PCD3D_SM5 only",
    },
}

# Original ShaderCodeLibrary payloads stored raw in the original .ucas (IoStore).
ORIGINAL_IOSTORE_SHADERS = {
    "PUKEY_GODDESS_SHOT_TRICK/Content/ShaderArchive-Global-PCD3D_SM5-PCD3D_SM5.ushaderbytecode": {
        "ucas_offset": 0, "bytes": 107656,
        "sha256": "86b94f982a189e1b6be218d05f1315665333a02990acb3263f581f1906b059fe",
        "sha1": "bb401374c8f28cb55a274296f8cfa6e36df65a95",
        "logical_offset": 0, "toc_index": 1536, "chunk_id": "c3fad98e7ca0cc3100000008",
        "kind": "shader_archive",
        "role": "UE ShaderCodeLibrary archive, PCD3D_SM5 (D3D11 SM5)",
    },
    "PUKEY_GODDESS_SHOT_TRICK/Content/ShaderArchive-PUKEY_GODDESS_SHOT_TRICK-PCD3D_SM5-PCD3D_SM5.ushaderbytecode": {
        "ucas_offset": 108544, "bytes": 37528,
        "sha256": "c48f1a8558f92865fca2b9fcc9f407bb18ab83cf4bea32c22b1f9896bdd0befb",
        "sha1": "3f259b62336b9e920ca7e22897cfc095626cff8e",
        "logical_offset": 131072, "toc_index": 3160, "chunk_id": "7f54c7f801d8ddcf00000008",
        "kind": "shader_archive",
        "role": "UE ShaderCodeLibrary archive (game), PCD3D_SM5 (D3D11 SM5)",
    },
}

# 7 GNM PSBC PSSL 0.4 .sb blobs in the canonical PKG c1d9a22a (manifest 8cfd506e).
PORT_SHADERS = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 2),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 2),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 1),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 2),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 1),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 2),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 1),
}
PORT_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
PORT_MANIFEST_BYTES = 3059
FORBIDDEN_PKG_EXTENSIONS = {".exe", ".dll", ".pak", ".ucas", ".utoc", ".ushaderbytecode",
                            ".stinfo", ".pdb", ".lib"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, group: str, name: str, ok: bool, detail: str) -> bool:
        self.items.append({"group": group, "name": name, "ok": bool(ok),
                           "detail": str(detail)})
        return bool(ok)

    def failed(self) -> list[dict]:
        return [c for c in self.items if not c["ok"]]


def manifest_records(repo: pathlib.Path, wanted: set[str]) -> dict[str, dict]:
    """Read the 5 shader records from analysis/extraction/manifest.part-*.jsonl."""
    out: dict[str, dict] = {}
    for part in sorted((repo / "analysis" / "extraction").glob("manifest.part-*.jsonl")):
        with part.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or '"path"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                path = rec.get("path")
                if path in wanted:
                    rec["_manifest_file"] = f"analysis/extraction/{part.name}"
                    out[path] = rec
    return out


def extract_pak_entry(pak: bytes, decompress, entry_offset: int, usize: int) -> tuple[bytes, dict]:
    csize, h_usize, method = struct.unpack_from("<QQI", pak, entry_offset + 8)
    if h_usize != usize:
        raise RuntimeError(f"pak entry {entry_offset:#x}: header usize {h_usize} != {usize}")
    if method != 1:
        raise RuntimeError(f"pak entry {entry_offset:#x}: expected Oodle method 1, got {method}")
    nblocks = struct.unpack_from("<i", pak, entry_offset + 48)[0]
    blocks = [struct.unpack_from("<QQ", pak, entry_offset + 52 + 16 * i)
              for i in range(nblocks)]
    out = b""
    for i, (start, end) in enumerate(blocks):
        want = min(65536, usize - len(out))
        out += decompress(pak[entry_offset + start:entry_offset + end], want)
    if len(out) != usize:
        raise RuntimeError(f"pak entry {entry_offset:#x}: decompressed {len(out)} != {usize}")
    return out, {"compressed_size": csize, "method": method, "nblocks": nblocks,
                 "first_block": list(blocks[0]), "last_block": list(blocks[-1])}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(REPO_DEFAULT))
    ap.add_argument("--original-root",
                    default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK")
    ap.add_argument("--original-exe",
                    default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--uroot", default=r"C:\dgps4-a54\work\par02_agent54\extract_c1d9a22a\uroot")
    ap.add_argument("--json", help="write JSON evidence here")
    args = ap.parse_args(argv)

    repo = pathlib.Path(args.repo)
    orig_root = pathlib.Path(args.original_root)
    orig_exe = pathlib.Path(args.original_exe)
    uroot = pathlib.Path(args.uroot)
    checks = Checks()
    ev: dict = {
        "schema": SCHEMA, "task": TASK, "agent": AGENT,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": " ".join(sys.argv),
        "inputs": {"repo": str(repo), "original_root": str(orig_root),
                   "original_exe": str(orig_exe), "uroot": str(uroot)},
        "scope": {
            "verified_from_original_bytes": [
                "6 original container files (exe/pak/ucas/utoc/global.*)",
                "3 PCD3D_SM5 shader cache/type-info files Oodle-decompressed from original .pak",
                "2 PCD3D_SM5 ShaderCodeLibrary files read raw from original .ucas",
                "7 PS4 GNM PSBC/PSSL0.4 .sb shaders extracted from canonical PKG c1d9a22a",
            ],
            "not_byte_comparable": "original UE5 Windows PCD3D_SM5 (D3D11 SM5) shader data vs "
                                   "PS4 Orbis GNM PSBC PSSL 0.4 .sb: different GPU ISA and engine renderer",
            "console_pending": "PS4 GNM shader execution and rendered-output parity vs original "
                               "Windows game are PENDING (no PS4 hardware); no visual parity claimed",
        },
    }

    # --- 1. original container pins -----------------------------------------
    orig_files: dict = {}
    for rel, (want_bytes, want_sha) in ORIGINAL_FILES.items():
        p = orig_root / rel
        if not p.is_file():
            checks.add("original_pins", f"original.file.{rel}", False, f"missing {p}")
            continue
        size = p.stat().st_size
        sha = sha256_file(p)
        orig_files[rel] = {"bytes": size, "sha256": sha}
        checks.add("original_pins", f"original.file.{rel}",
                   size == want_bytes and sha == want_sha,
                   f"bytes={size} (want {want_bytes}) sha={sha} (want {want_sha})")
    ev["original_files"] = orig_files

    # repo analysis pins: render_sources.json
    rs_path = repo / "analysis" / "rendering" / "render_sources.json"
    rs = json.loads(rs_path.read_text(encoding="utf-8"))
    rs_archives = {e["path"]: e for e in rs.get("shader_archives", [])}
    expected_shader_paths = sorted(list(ORIGINAL_PAK_SHADERS) + list(ORIGINAL_IOSTORE_SHADERS))
    ev["repo_pins"] = {
        "render_sources_sha256": sha256_file(rs_path),
        "shader_archives_count": len(rs_archives),
        "shader_archives_paths": sorted(rs_archives),
        "renderer_settings": (rs.get("ini") or {}).get("DefaultEngine.ini", {}).get("RendererSettings"),
        "pak_files": rs.get("pak_files"),
    }
    checks.add("repo_pins", "render_sources.shader_archives_exact_5",
               sorted(rs_archives) == expected_shader_paths,
               f"paths={sorted(rs_archives)}")
    for path in expected_shader_paths:
        pin = ORIGINAL_PAK_SHADERS.get(path) or ORIGINAL_IOSTORE_SHADERS.get(path)
        e = rs_archives.get(path) or {}
        checks.add("repo_pins", f"render_sources.pin.{pathlib.Path(path).name}",
                   e.get("bytes") == pin["bytes"] and e.get("sha256") == pin["sha256"]
                   and e.get("kind") == pin["kind"],
                   f"render_sources=({e.get('bytes')},{e.get('sha256')},{e.get('kind')}) "
                   f"pin=({pin['bytes']},{pin['sha256']},{pin['kind']})")

    # shipped_files.json pins for the 3 pak entries
    sf = json.loads((repo / "analysis" / "metadata" / "shipped_files.json").read_text(encoding="utf-8"))
    sf_pak = {e["path"]: e for e in sf.get("pak_embedded_files", [])
              if e.get("path") in ORIGINAL_PAK_SHADERS}
    for path, pin in ORIGINAL_PAK_SHADERS.items():
        e = sf_pak.get(path) or {}
        checks.add("repo_pins", f"shipped_files.pin.{pathlib.Path(path).name}",
                   e.get("size") == pin["bytes"] and e.get("sha256") == pin["sha256"]
                   and e.get("compressed_size") == pin["stored_size"]
                   and e.get("pak_offset") == pin["entry_offset"]
                   and e.get("data_offset") == pin["data_offset"]
                   and e.get("blocks") == pin["block_count"]
                   and e.get("block_size") == pin["block_size"],
                   f"shipped_files=(size={e.get('size')},sha={e.get('sha256')},"
                   f"stored={e.get('compressed_size')},off={e.get('pak_offset')},"
                   f"data={e.get('data_offset')},blocks={e.get('blocks')})")
        checks.add("repo_pins", f"shipped_files.windows_only.{pathlib.Path(path).name}",
                   e.get("ps4_relevance") == "windows-only",
                   f"ps4_relevance={e.get('ps4_relevance')!r} category={e.get('category')!r}")

    # extraction manifest records for all 5
    recs = manifest_records(repo, set(expected_shader_paths))
    checks.add("repo_pins", "extraction_manifest.records_5_of_5",
               sorted(recs) == expected_shader_paths,
               f"found={sorted(recs)}")
    for path, pin in {**ORIGINAL_PAK_SHADERS, **ORIGINAL_IOSTORE_SHADERS}.items():
        rec = recs.get(path) or {}
        src = rec.get("source") or {}
        checks.add("repo_pins", f"extraction_manifest.pin.{pathlib.Path(path).name}",
                   rec.get("sha256") == pin["sha256"] and rec.get("sha1") == pin["sha1"]
                   and rec.get("size") == pin["bytes"],
                   f"manifest=({rec.get('size')},{rec.get('sha256')},{rec.get('sha1')}) "
                   f"manifest_file={rec.get('_manifest_file')}")

    # iostore summary non-package entries
    io = json.loads((repo / "analysis" / "iostore" / "summary.json").read_text(encoding="utf-8"))
    iostore_entries = {e["pak_path"]: e for e in io.get("non_package_directory_entries", [])}
    for path, pin in ORIGINAL_IOSTORE_SHADERS.items():
        e = iostore_entries.get(path) or {}
        rec_src = (recs.get(path) or {}).get("source") or {}
        # IoStore stores raw chunks in 64 KiB blocks; the manifest records each
        # block as [ucas_offset, stored_bytes, uncompressed_bytes, method=0].
        expected_blocks = []
        off, remaining = pin["ucas_offset"], pin["bytes"]
        while remaining > 0:
            n = min(65536, remaining)
            expected_blocks.append([off, n, n, 0])
            off += n
            remaining -= n
        checks.add("repo_pins", f"iostore_summary.pin.{pathlib.Path(path).name}",
                   e.get("length") == pin["bytes"] and e.get("type") == "ShaderCodeLibrary"
                   and e.get("compressed") is False
                   and e.get("id") == pin["chunk_id"] and e.get("toc_index") == pin["toc_index"]
                   and e.get("offset") == pin["logical_offset"]
                   and rec_src.get("blocks") == expected_blocks,
                   f"iostore=({e.get('length')},{e.get('id')},{e.get('offset')}) "
                   f"manifest_blocks={rec_src.get('blocks')} pin_ucas_offset={pin['ucas_offset']}")

    # --- 2. read the 2 ShaderCodeLibrary files from original .ucas ----------
    ucas_path = orig_root / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
    iostore_verified: dict = {}
    if ucas_path.is_file():
        with ucas_path.open("rb") as fh:
            for path, pin in ORIGINAL_IOSTORE_SHADERS.items():
                fh.seek(pin["ucas_offset"])
                data = fh.read(pin["bytes"])
                sha = sha256_bytes(data)
                sha1 = sha1_bytes(data)
                iostore_verified[path] = {
                    "ucas_offset": pin["ucas_offset"], "bytes": len(data),
                    "sha256": sha, "sha1": sha1, "first16_hex": data[:16].hex(),
                    "matches_pin": len(data) == pin["bytes"] and sha == pin["sha256"]
                                    and sha1 == pin["sha1"],
                }
                checks.add("original_iostore", f"ucas.{pathlib.Path(path).name}",
                           iostore_verified[path]["matches_pin"],
                           f"offset={pin['ucas_offset']} bytes={len(data)} sha256={sha} "
                           f"sha1={sha1} first16={data[:16].hex()}")
    ev["original_iostore_shaders"] = iostore_verified

    # --- 3. Oodle-decompress the 3 shader files from the original .pak ------
    pak_path = orig_root / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    pak_verified: dict = {}
    oodle_error = None
    if pak_path.is_file() and orig_exe.is_file():
        try:
            import extract_pak_oodle as E  # noqa: PLC0415
            decompress = E.load_oodle(orig_exe)
            pak = pak_path.read_bytes()
            for path, pin in ORIGINAL_PAK_SHADERS.items():
                data, meta = extract_pak_entry(pak, decompress, pin["entry_offset"], pin["bytes"])
                sha = sha256_bytes(data)
                sha1 = sha1_bytes(data)
                rec_src = (recs.get(path) or {}).get("source") or {}
                pak_verified[path] = {
                    "entry_offset": pin["entry_offset"], "data_offset": pin["data_offset"],
                    "bytes": len(data), "sha256": sha, "sha1": sha1,
                    "stored_size": meta["compressed_size"], "nblocks": meta["nblocks"],
                    "first16_hex": data[:16].hex(),
                    "manifest_source_matches": (
                        rec_src.get("entry_offset") == pin["entry_offset"]
                        and rec_src.get("data_offset") == pin["data_offset"]
                        and rec_src.get("stored_size") == pin["stored_size"]
                        and rec_src.get("block_count") == pin["block_count"]
                        and rec_src.get("block_size") == pin["block_size"]
                        and rec_src.get("compression") == "Oodle"),
                    "matches_pin": len(data) == pin["bytes"] and sha == pin["sha256"]
                                    and sha1 == pin["sha1"]
                                    and meta["compressed_size"] == pin["stored_size"]
                                    and meta["nblocks"] == pin["block_count"],
                }
                checks.add("original_pak", f"pak.{pathlib.Path(path).name}",
                           pak_verified[path]["matches_pin"]
                           and pak_verified[path]["manifest_source_matches"],
                           f"entry={pin['entry_offset']:#x} decompressed={len(data)} "
                           f"(stored {meta['compressed_size']}, blocks {meta['nblocks']}) "
                           f"sha256={sha} sha1={sha1} first16={data[:16].hex()}")
        except Exception as exc:  # noqa: BLE001
            oodle_error = f"{type(exc).__name__}: {exc}"
            checks.add("original_pak", "pak.oodle_decompress_3_files", False, oodle_error)
    else:
        checks.add("original_pak", "pak.inputs_present", False,
                   f"missing {pak_path} or {orig_exe}")
    ev["original_pak_shaders"] = pak_verified

    # --- 4. port .sb blobs from canonical PKG extraction --------------------
    shader_dir = uroot / "assets" / "shaders"
    port_verified: dict = {}
    if shader_dir.is_dir():
        present = sorted(p.name for p in shader_dir.iterdir() if p.is_file())
        checks.add("port_shaders", "port.exact_7_files", present == sorted(PORT_SHADERS),
                   f"present={present}")
        for name in sorted(PORT_SHADERS):
            p = shader_dir / name
            if not p.is_file():
                checks.add("port_shaders", f"port.pin.{name}", False, "missing")
                continue
            data = p.read_bytes()
            want_bytes, want_sha, want_type = PORT_SHADERS[name]
            sha = sha256_bytes(data)
            parsed = A.validate_shader_bytes(name, data, target=1)
            entry = {
                "bytes": len(data), "sha256": sha, "first16_hex": data[:16].hex(),
                "format": "PSBC PSSL " + str(parsed.get("pssl_version")),
                "pssl_version": parsed.get("pssl_version"),
                "gnm_type": parsed.get("gnm_type"), "gnm_target": parsed.get("gnm_target"),
                "gcn_code_size": parsed.get("gcn_code_size"),
                "shader_hash": parsed.get("shader_hash"), "crc32": parsed.get("crc32"),
                "stage": "vertex" if name.endswith(".vert.sb") else "fragment",
            }
            port_verified[name] = entry
            checks.add("port_shaders", f"port.pin.{name}",
                       len(data) == want_bytes and sha == want_sha
                       and parsed.get("pssl_version") == "0.4"
                       and parsed.get("gnm_type") == want_type and parsed.get("gnm_target") == 1,
                       f"bytes={len(data)} sha={sha} pssl={parsed.get('pssl_version')} "
                       f"gnm_type={parsed.get('gnm_type')} target={parsed.get('gnm_target')}")
        regen, regen_entries, regen_errors = A.regenerate_shader_manifest(shader_dir, "base")
        ev["port_shaders"] = {
            "dir": str(shader_dir), "files": port_verified,
            "manifest_bytes": len(regen), "manifest_sha256": sha256_bytes(regen),
            "manifest_entries": len(regen_entries), "manifest_errors": regen_errors,
        }
        checks.add("port_shaders", "port.manifest_8cfd506e_7_entries",
                   len(regen) == PORT_MANIFEST_BYTES
                   and sha256_bytes(regen) == PORT_MANIFEST_SHA
                   and len(regen_entries) == 7 and not regen_errors,
                   f"bytes={len(regen)} sha={sha256_bytes(regen)} entries={len(regen_entries)} "
                   f"errors={regen_errors}")
    else:
        checks.add("port_shaders", "port.dir_present", False, f"missing {shader_dir}")
        ev["port_shaders"] = {}

    # --- 5. cross comparison -------------------------------------------------
    orig_hashes = {
        **{p: v["sha256"] for p, v in iostore_verified.items()},
        **{p: v["sha256"] for p, v in pak_verified.items()},
    }
    port_hashes = {n: v["sha256"] for n, v in port_verified.items()}
    overlap = sorted(set(orig_hashes.values()) & set(port_hashes.values()))
    checks.add("cross_comparison", "cross.no_original_shader_sha_in_port_set",
               len(orig_hashes) == 5 and len(port_hashes) == 7 and not overlap,
               f"original={len(orig_hashes)} port={len(port_hashes)} overlap={overlap}")
    checks.add("cross_comparison", "cross.no_port_shader_sha_in_original_set",
               not (set(orig_hashes.values()) & set(port_hashes.values())),
               "bidirectional SHA-256 set intersection is empty")
    orig_bytes_total = sum(pin["bytes"] for pin in ORIGINAL_PAK_SHADERS.values()) + \
        sum(pin["bytes"] for pin in ORIGINAL_IOSTORE_SHADERS.values())
    port_bytes_total = sum(v["bytes"] for v in port_verified.values())
    ev["cross_comparison"] = {
        "original_shader_files": 5, "original_shader_total_bytes": orig_bytes_total,
        "port_shader_files": len(port_verified), "port_shader_total_bytes": port_bytes_total,
        "sha256_intersection": overlap,
        "original_format": "UE5.8 Windows PCD3D_SM5 (D3D11 SM5) shader cache/type-info + "
                           "ShaderCodeLibrary archives",
        "port_format": "PS4 Orbis GNM PSBC PSSL 0.4 .sb (7 shaders: clear.frag, dg_2d.vert/frag, "
                       "dg_scene3d.vert/frag, tri_static.vert/frag)",
        "byte_comparable": False,
        "byte_comparability_reason": "different GPU ISA/engine renderer (Windows D3D11 SM5 vs "
                                     "PS4 GNM PSBC PSSL 0.4); the port does not and cannot embed "
                                     "the original Windows shader binaries",
        "gpu_behavioral_parity": "PENDING console verification (no PS4 hardware)",
    }

    # PKG tree must not embed original binaries or Windows-binary file types
    all_orig_hashes = {v["sha256"]: k for k, v in orig_files.items()}
    all_orig_hashes.update(orig_hashes)
    embedded_matches = []
    forbidden_files = []
    file_count = 0
    if uroot.is_dir():
        for p in sorted(uroot.rglob("*")):
            if not p.is_file():
                continue
            file_count += 1
            rel = p.relative_to(uroot).as_posix()
            if p.suffix.lower() in FORBIDDEN_PKG_EXTENSIONS:
                forbidden_files.append(rel)
            sha = sha256_file(p)
            if sha in all_orig_hashes:
                embedded_matches.append({"path": rel, "sha256": sha,
                                         "original": all_orig_hashes[sha]})
    checks.add("cross_comparison", "cross.pkg_tree_no_original_container_or_shader_hashes",
               not embedded_matches,
               f"scanned {file_count} files against {len(all_orig_hashes)} original SHA-256 pins; "
               f"matches={embedded_matches[:4]}")
    checks.add("cross_comparison", "cross.pkg_tree_no_windows_binary_extensions",
               not forbidden_files,
               f"forbidden ext {sorted(FORBIDDEN_PKG_EXTENSIONS)} files={forbidden_files[:8]}")
    ev["cross_comparison"]["pkg_tree_scan"] = {
        "files_scanned": file_count,
        "original_hash_pins_checked": len(all_orig_hashes),
        "embedded_original_matches": embedded_matches,
        "forbidden_extension_files": forbidden_files,
    }

    failed = checks.failed()
    ev["checks"] = checks.items
    ev["failed_checks"] = failed
    ev["summary"] = {
        "passed": len(checks.items) - len(failed),
        "failed": len(failed),
        "verdict": "PASS" if not failed else "FAIL",
        "console_pending": True,
    }
    if args.json:
        out_path = pathlib.Path(args.json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(ev, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out_path}")
    print(f"agent-54 par02 P02-D original shader comparison: {ev['summary']['verdict']} "
          f"({ev['summary']['passed']} pass, {ev['summary']['failed']} fail)")
    print(f"  original: 3 Oodle .pak shader files + 2 .ucas ShaderCodeLibrary files = {orig_bytes_total} B")
    print(f"  port: 7 GNM PSBC PSSL0.4 .sb blobs = {port_bytes_total} B; "
          f"manifest 8cfd506e; sha256 intersection={overlap}")
    for c in failed:
        print(f"  FAIL[{c['name']}]: {c['detail']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
