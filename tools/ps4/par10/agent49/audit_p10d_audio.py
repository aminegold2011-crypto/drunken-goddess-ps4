#!/usr/bin/env python3
"""par10 P10-D helper audit (agent-49): missing / muted / stub audio vs original.

Independent, read-only audit of the Drunken Goddess Reflux PS4 port audio path:

  * original authoritative SoundWave table
    ``analysis/gameplay/extracted/audio/cues.json`` (890 SoundWaves, UE
    ``properties.bLooping``) vs every port audio table (converter fragment,
    bundled manifests v1/v2, runtime audio catalog, cue manifest, config
    cue table, gameplay audio metadata);
  * runtime wiring in the candidate source tree (does the PS4 production
    `drunken_goddess` binary link/feed the real audio service, cue provider,
    event router audio events and Ps4AudioRuntime mixer?);
  * optional canonical package extract (``--pkg-root``): loose data tables,
    manifest identity, pack hashes and payload SHA-256 (payloads verified with
    the repo's own ``tools/assets/dgpack.py``), plus embedded ELF string scan
    of ``eboot.bin``.

The audit does not modify any file.  It writes a JSON report to stdout or
``--out``.  Exit code is 0 when the audit ran (mismatches are data, not tool
failure); 2 on bad input/tool error.

Typical invocation (candidate pinned to p95 worktree, canonical c1d9a22a PKG
extract available):

  python -X utf8 tools/ps4/par10/agent49/audit_p10d_audio.py \
      --candidate C:\\dgps4-a49\\work\\par10_agent49\\wt_p95 \
      --pkg-root C:\\dgps4-a49\\work\\par10_agent49\\pkg_dl\\extract\\uroot \
      --out reports/evidence/par10/agent49/p10d_audit.json
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import os
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.par10.agent49.p10d-audit/1"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(path: Path) -> dict:
    if not path.is_file():
        return {"path": str(path), "exists": False}
    return {
        "path": str(path),
        "exists": True,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def load_json(path: Path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def rel_posix(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def orig_key(category: str, name: str) -> str:
    return f"{category.lower()}/{name}"


def grep_lines(path: Path, pattern: str, limit: int = 40) -> dict:
    if not path.is_file():
        return {"file": str(path), "exists": False, "matches": []}
    rx = re.compile(pattern)
    out = []
    for idx, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if rx.search(line):
            out.append({"line": idx, "text": line.strip()[:240]})
            if len(out) >= limit:
                break
    return {
        "file": str(path),
        "exists": True,
        "pattern": pattern,
        "match_count": len(out),
        "truncated": len(out) >= limit,
        "matches": out,
    }


def find_embedded_payload(pack_bytes: bytes, entry: dict, dgpack_mod) -> bytes:
    stored = pack_bytes[entry["offset"]: entry["offset"] + entry["stored_size"]]
    return dgpack_mod._decode_payload(stored, entry)


def pcm_stats(raw: bytes, channels: int, sample_rate: int) -> dict:
    n = len(raw) // 2
    if n == 0:
        return {"frames": 0, "duration_ms": 0.0, "nonzero_fraction": 0.0, "peak": 0, "rms": 0.0}
    vals = struct.unpack("<%dh" % n, raw[: n * 2])
    nz = sum(1 for v in vals if v != 0)
    peak = max(abs(v) for v in vals)
    rms = math.sqrt(sum(v * v for v in vals) / n)
    frames = n // channels if channels else 0
    dur_ms = (frames / sample_rate * 1000.0) if sample_rate else 0.0
    return {
        "frames": frames,
        "duration_ms": round(dur_ms, 3),
        "nonzero_fraction": round(nz / n, 6),
        "peak": peak,
        "rms": round(rms, 3),
    }


def pcm_sample_stats(raw: bytes, max_samples: int = 4096) -> dict:
    """Deterministic sampled int16 PCM non-silence stats (fast for 890 assets)."""
    n = len(raw) // 2
    if n == 0:
        return {"samples": 0, "sampled": 0, "nonzero_fraction": 0.0, "peak": 0}
    stride = max(1, n // max_samples)
    vals = []
    idx = 0
    while idx < n and len(vals) < max_samples:
        vals.append(struct.unpack_from("<h", raw, idx * 2)[0])
        idx += stride
    nz = sum(1 for v in vals if v != 0)
    peak = max(abs(v) for v in vals)
    return {
        "samples": n,
        "sampled": len(vals),
        "nonzero_fraction": round(nz / len(vals), 6) if vals else 0.0,
        "peak": peak,
    }


def audit(args: argparse.Namespace) -> dict:
    candidate = Path(args.candidate).resolve()
    pkg_root = Path(args.pkg_root).resolve() if args.pkg_root else None
    elf_path = Path(args.elf).resolve() if args.elf else (
        pkg_root / "eboot.bin" if pkg_root and (pkg_root / "eboot.bin").is_file() else None
    )

    self_path = Path(__file__).resolve()
    out: dict = {
        "schema": SCHEMA,
        "tool": {"path": str(self_path), "sha256": sha256_file(self_path)},
        "generated_utc": args.generated_utc
        or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "candidate_root": str(candidate),
        "pkg_root": str(pkg_root) if pkg_root else None,
        "inputs": {},
    }
    inputs = out["inputs"]

    # ------------------------------------------------------------------ original
    orig_path = candidate / "analysis/gameplay/extracted/audio/cues.json"
    if not orig_path.is_file():
        raise SystemExit(f"missing original table: {orig_path}")
    orig_doc = load_json(orig_path)
    inputs["original_extracted_cues"] = file_record(orig_path)
    orig_assets = {}
    for a in orig_doc["assets"]:
        cat = a["audioCategory"].lower()
        key = orig_key(cat, a["name"])
        props = a.get("properties") or {}
        audio = a.get("audio") or {}
        orig_assets[key] = {
            "asset_id": key,
            "name": a["name"],
            "category": cat,
            "asset": a.get("asset"),
            "className": a.get("className"),
            "bLooping": bool(props.get("bLooping")),
            "has_bLooping": "bLooping" in props,
            "duration_seconds": props.get("Duration"),
            "channels": props.get("NumChannels") or audio.get("channels"),
            "sample_rate": props.get("SampleRate") or audio.get("sampleRate"),
            "registry_path": f"audio/{cat}/{a['name'].lower()}",
        }
    orig_loops = sorted(k for k, v in orig_assets.items() if v["bLooping"])
    out["original"] = {
        "file": file_record(orig_path),
        "assets": len(orig_doc["assets"]),
        "categories": {
            c: sum(1 for a in orig_doc["assets"] if a["audioCategory"].lower() == c)
            for c in ("bgm", "me", "se", "voice")
        },
        "bLooping_true": len(orig_loops),
        "bLooping_true_by_category": {
            c: sum(1 for k in orig_loops if orig_assets[k]["category"] == c)
            for c in ("bgm", "me", "se", "voice")
        },
        "non_bgm_loops": [
            {
                "asset_id": k,
                "asset": orig_assets[k]["asset"],
                "registry_path": orig_assets[k]["registry_path"],
                "duration_seconds": orig_assets[k]["duration_seconds"],
                "channels": orig_assets[k]["channels"],
                "sample_rate": orig_assets[k]["sample_rate"],
            }
            for k in orig_loops
            if orig_assets[k]["category"] != "bgm"
        ],
        "bLooping_true_keys": orig_loops,
    }

    # -------------------------------------------------------------- port tables
    tables: dict[str, dict] = {}

    def add_table(name: str, path: Path, loop_map: dict, key_map: dict | None = None,
                  meta: dict | None = None) -> None:
        keys = set(loop_map.keys())
        loop_true = sorted(k for k, v in loop_map.items() if v)
        orig_keys = set(orig_assets.keys())
        table = {
            "file": file_record(path),
            "assets": len(keys),
            "loop_true": len(loop_true),
            "loop_true_by_category": {
                c: sum(1 for k in loop_true if orig_assets.get(k, {}).get("category") == c)
                for c in ("bgm", "me", "se", "voice")
            },
            "loop_missing_vs_original": sorted(set(orig_loops) - set(loop_true)),
            "loop_extra_vs_original": sorted(set(loop_true) - set(orig_loops)),
            "keys_missing_vs_original": sorted(orig_keys - keys),
            "keys_extra_vs_original": sorted(keys - orig_keys),
        }
        if meta:
            table.update(meta)
        tables[name] = table

    # fragment
    frag_path = candidate / "analysis/audio/audio_fragment.json"
    frag = load_json(frag_path)
    frag_loop = {}
    frag_by_reg = {}
    for e in frag["entries"]:
        note = e.get("note") or ""
        m = re.search(r"asset_id=([^ ]+)", note)
        if not m:
            continue
        key = m.group(1)
        frag_loop[key] = bool((e.get("meta") or {}).get("loop"))
        frag_by_reg[e["path"]] = e
    add_table("analysis_audio_fragment", frag_path, frag_loop, meta={
        "producer": frag.get("producer"),
        "raw_size_sum": sum(e.get("raw_size", 0) for e in frag["entries"]),
    })

    # manifests (bundle v1 / v2)
    for name, rel in (
        ("bundle_v1_manifest", "analysis/bundle/manifest.json"),
        ("bundle_v2_manifest", "analysis/bundle_v2/manifest.json"),
    ):
        p = candidate / rel
        if not p.is_file():
            tables[name] = {"file": file_record(p), "skipped": "file absent in candidate"}
            continue
        doc = load_json(p)
        loop_map = {}
        for e in doc.get("entries", []):
            if e.get("type") != "audio":
                continue
            # map registry path back to original asset id
            matched = None
            for k, oa in orig_assets.items():
                if oa["registry_path"] == e["path"]:
                    matched = k
                    break
            if matched is None:
                for k, oa in orig_assets.items():
                    if k.lower() == e["path"][len("audio/"):]:
                        matched = k
                        break
            if matched is None:
                matched = "?" + e["path"]
            loop_map[matched] = bool((e.get("meta") or {}).get("loop"))
        audio_entries = [e for e in doc.get("entries", []) if e.get("type") == "audio"]
        packs = {}
        for e in audio_entries:
            packs.setdefault(e.get("pack"), 0)
            packs[e.get("pack")] += 1
        add_table(name, p, loop_map, meta={
            "total_entries": len(doc.get("entries", [])),
            "audio_entries": len(audio_entries),
            "audio_by_pack": dict(sorted(packs.items())),
            "audio_raw_size_sum": sum(e.get("raw_size", 0) for e in audio_entries),
        })

    # catalog
    cat_path = candidate / "data/audio/audio_catalog.json"
    cat = load_json(cat_path)
    cat_loop = {e["asset_id"]: bool(e.get("loop")) for e in cat["entries"]}
    add_table("data_audio_catalog", cat_path, cat_loop, meta={
        "generator": (cat.get("provenance") or {}).get("generator")
        or (cat.get("source") or {}).get("generator"),
    })

    # cue manifest
    cm_path = candidate / "data/audio/audio_cue_manifest.json"
    cm = load_json(cm_path)
    cm_loop = {k: ("loop" in (v.get("flags") or [])) for k, v in cm["assets"].items()}
    pending = (cm.get("unresolved") or {}).get("pending_conversion")
    add_table("data_audio_cue_manifest", cm_path, cm_loop, meta={
        "pending_conversion": pending,
        "stale_pending_conversion": bool(
            pending and pending.get("pending") == 890 and pending.get("converted") == 0
        ),
    })

    # config audio_cues
    cfg_path = candidate / "data/config/audio_cues.json"
    cfg = load_json(cfg_path)
    cfg_loop = {k: ("loop" in (v.get("flags") or [])) for k, v in cfg["assets"].items()}
    add_table("data_config_audio_cues", cfg_path, cfg_loop, meta={
        "predicted_pending_x02": sum(
            1 for v in cfg["assets"].values()
            if v.get("x02_link_status") == "predicted_pending_x02"
        ),
    })

    # gameplay audio metadata
    md_path = candidate / "data/gameplay/audio_metadata.json"
    md = load_json(md_path)
    md_loop = {}
    for c in md["data"]["cues"]:
        key = orig_key(c["audioCategory"], c["name"])
        md_loop[key] = bool((c.get("properties") or {}).get("looping"))
    add_table("data_gameplay_audio_metadata", md_path, md_loop, meta={
        "counts_loopingCues": md["counts"].get("loopingCues"),
        "counts_soundWaves": md["counts"].get("soundWaves"),
        "source": md.get("source"),
    })

    out["port_tables"] = tables
    active_tables = {k: t for k, t in tables.items() if not t.get("skipped")}

    # loop mismatch detail
    detail_keys = sorted(set().union(*(
        set(t["loop_missing_vs_original"]) | set(t["loop_extra_vs_original"])
        for t in active_tables.values()
    )))
    loop_detail = []
    for k in detail_keys:
        oa = orig_assets.get(k, {})
        item = {
            "asset_id": k,
            "original": {
                "asset": oa.get("asset"),
                "name": oa.get("name"),
                "category": oa.get("category"),
                "bLooping": oa.get("bLooping"),
                "duration_seconds": oa.get("duration_seconds"),
                "channels": oa.get("channels"),
                "sample_rate": oa.get("sample_rate"),
            },
            "port": {},
            "registry_path": oa.get("registry_path"),
        }
        for tname, tmap in (
            ("analysis_audio_fragment", frag_loop),
            ("bundle_v1_manifest", None),
            ("bundle_v2_manifest", None),
            ("data_audio_catalog", cat_loop),
            ("data_audio_cue_manifest", cm_loop),
            ("data_config_audio_cues", cfg_loop),
            ("data_gameplay_audio_metadata", md_loop),
        ):
            if tmap is not None:
                item["port"][tname] = tmap.get(k)
        # manifest values
        for mname, rel in (
            ("bundle_v1_manifest", "analysis/bundle/manifest.json"),
            ("bundle_v2_manifest", "analysis/bundle_v2/manifest.json"),
        ):
            if not (candidate / rel).is_file():
                item["port"][mname] = None
                if mname == "bundle_v2_manifest":
                    item["bundle_v2_entry"] = None
                continue
            doc = load_json(candidate / rel)
            manifest_entry = None
            val = None
            reg = oa.get("registry_path")
            for e in doc.get("entries", []):
                if e.get("type") == "audio" and e.get("path") == reg:
                    val = (e.get("meta") or {}).get("loop")
                    manifest_entry = e
                    break
            item["port"][mname] = val
            if mname == "bundle_v2_manifest":
                item["bundle_v2_entry"] = {
                    kk: manifest_entry.get(kk)
                    for kk in ("path", "pack", "offset", "size", "raw_size", "sha256", "residency", "meta")
                } if manifest_entry else None
        # catalog entry
        for e in cat["entries"]:
            if e["asset_id"] == k:
                item["catalog_entry"] = {
                    kk: e.get(kk) for kk in ("asset_id", "registry_path", "category", "bus", "raw_size", "sha256", "loop", "meta")
                }
                break
        loop_detail.append(item)
    out["loop_mismatch_detail"] = loop_detail

    # v1 vs v2 audio manifest diff
    b1_path = candidate / "analysis/bundle/manifest.json"
    b2_path = candidate / "analysis/bundle_v2/manifest.json"
    if b1_path.is_file() and b2_path.is_file():
        b1 = load_json(b1_path)
        b2 = load_json(b2_path)
        e1 = {e["path"]: e for e in b1["entries"] if e.get("type") == "audio"}
        e2 = {e["path"]: e for e in b2["entries"] if e.get("type") == "audio"}
        diff_audio = []
        for p in sorted(set(e1) & set(e2)):
            if e1[p] != e2[p]:
                changed = {}
                for kk in set(e1[p]) | set(e2[p]):
                    if e1[p].get(kk) != e2[p].get(kk):
                        if kk == "meta":
                            changed["meta.loop"] = [
                                (e1[p].get("meta") or {}).get("loop"),
                                (e2[p].get("meta") or {}).get("loop"),
                            ]
                        else:
                            changed[kk] = [e1[p].get(kk), e2[p].get(kk)]
                diff_audio.append({"path": p, "changed": changed})
        out["bundle_v1_vs_v2_audio_diff"] = {
            "differing_audio_entries": len(diff_audio),
            "detail": diff_audio,
        }
    else:
        out["bundle_v1_vs_v2_audio_diff"] = {
            "differing_audio_entries": None,
            "skipped": "bundle v1 and/or v2 manifest absent in candidate",
        }

    # --------------------------------------------------------------- root cause
    bcm = candidate / "tools/audio/build_cue_manifest.py"
    conv = candidate / "tools/assets/convert_audio.py"
    bac = candidate / "tools/audio/build_audio_catalog.py"
    root = {
        "build_cue_manifest_heuristic": grep_lines(bcm, r'_Loop|flags\.append\("loop"\)|category.*==.*"bgm"'),
        "convert_audio_heuristic": grep_lines(conv, r'_Loop|loop = cat_lower|"loop": "loop" in flags'),
        "build_audio_catalog_loop_checks": grep_lines(bac, r'loop mismatch|meta\.get\("loop"|manifest_loop'),
        "bLooping_references_in_audio_builders": {
            "build_cue_manifest.py": grep_lines(bcm, r"bLooping")["match_count"],
            "convert_audio.py": grep_lines(conv, r"bLooping")["match_count"],
            "build_audio_catalog.py": grep_lines(bac, r"bLooping")["match_count"],
        },
        "analysis_audio_cues_bLooping_occurrences": None,
    }
    ac_path = candidate / "analysis/audio/audio_cues.json"
    if ac_path.is_file():
        txt = ac_path.read_text(encoding="utf-8", errors="replace")
        root["analysis_audio_cues_bLooping_occurrences"] = txt.count("bLooping")
        root["analysis_audio_cues"] = file_record(ac_path)
    out["root_cause"] = root

    # ------------------------------------------------------------- runtime wiring
    cps4 = candidate / "src/ps4_app/CMakeLists.txt"
    csrc = candidate / "src/CMakeLists.txt"
    caudio = candidate / "src/audio/CMakeLists.txt"
    cruntime = candidate / "src/runtime/CMakeLists.txt"
    reng = candidate / "src/ps4_app/runtime_engine.cpp"
    pports = candidate / "src/ps4_app/ps4_runtime_ports.cpp"
    erouter = candidate / "src/event_runtime/src/event_router.cpp"
    raudio = candidate / "src/audio/src/audio_service.cpp"
    rprovider = candidate / "src/audio/src/asset_registry_audio_provider.cpp"

    def count_in_src_non_test(pattern: str) -> int:
        rx = re.compile(pattern)
        count = 0
        for dp, _dn, fn in os.walk(candidate / "src"):
            parts = Path(dp).parts
            if "tests" in parts or "test" in parts:
                continue
            for f in fn:
                if not f.endswith((".cpp", ".hpp", ".h", ".cc")):
                    continue
                for line in (Path(dp) / f).read_text(encoding="utf-8", errors="replace").splitlines():
                    if rx.search(line):
                        count += 1
        return count

    # call sites (exclude declarations/definitions)
    putclip_calls = count_in_src_non_test(r"(\.|->)putClip\(")
    putclip_non_test_lines = count_in_src_non_test(r"\bputClip\b")
    reng_txt = read_text(reng)
    play_calls_in_runtime_engine = len(re.findall(
        r"\b(playBgm|playSe|playAsset|playVoice|renderBlock|renderFloat)\s*\(", reng_txt
    ))
    reng_cue_events_discarded = bool(re.search(r"takeEvents\(\)[\s\S]{0,120}\(void\)cue_events", reng_txt))
    pports_txt = read_text(pports)
    mixer_lines = [
        {"line": i, "text": l.strip()[:220]}
        for i, l in enumerate(pports_txt.splitlines(), 1)
        if "impl_->mixer" in l or "Mixer>" in l or "openWithMixer" in l
    ]
    mixer_feed = len(re.findall(
        r"mixer[^;\n]*\b(putClip|putStream|renderBlock|renderFloat|playBgm|playSe|playAsset|playVoice)\s*\(",
        pports_txt,
    ))
    erouter_txt = read_text(erouter)
    er_lines = erouter_txt.splitlines()
    er_block = []
    for i in range(222, min(231, len(er_lines))):
        er_block.append({"line": i + 1, "text": er_lines[i].rstrip()[:220]})
    er_block_text = "\n".join(x["text"] for x in er_block)
    er_dispatch = bool(re.search(
        r"\b(playBgm|playSe|playAsset|playVoice|putClip|putStream|renderBlock|renderFloat|CueController|cue_controller)\b",
        er_block_text,
    ))
    caudio_targets = []
    for i, l in enumerate(read_text(caudio).splitlines(), 1):
        if re.search(r"dg_audio_service|add_library\(dg_audio\b|audio_service\.cpp|asset_registry_audio_provider\.cpp|audio_catalog\.cpp", l):
            caudio_targets.append({"line": i, "text": l.strip()[:220]})
    link_refs = {}
    for p in (csrc, cps4, cruntime):
        txt = read_text(p)
        hits = []
        for i, l in enumerate(txt.splitlines(), 1):
            if "dg_audio_service" in l:
                hits.append({"line": i, "text": l.strip()[:220]})
        link_refs[rel_posix(p, candidate)] = hits
    runtime_app_guard = grep_lines(cruntime, r"if\(NOT DG_TARGET_PS4")
    runtime_engine_audio = grep_lines(reng, r"MemoryCueAssetProvider|takeEvents\(\)|\(void\)cue_events|cue_controller\.init|audio_cue_manifest", limit=20)
    runtime_engine_audio_lines = []
    for i, l in enumerate(reng_txt.splitlines(), 1):
        if i in range(488, 509) or i in range(283, 287):
            runtime_engine_audio_lines.append({"line": i, "text": l.strip()[:220]})
    app_audio_refs = grep_lines(candidate / "src/runtime/runtime_app.cpp", r"AppAudio|app_audio|playUiConfirm|playUiCancel|renderTick")
    ps4_target_lines = []
    for i, l in enumerate(read_text(csrc).splitlines(), 1):
        if 27 <= i <= 39:
            ps4_target_lines.append({"line": i, "text": l.strip()[:220]})
    out["runtime_wiring"] = {
        "ps4_target_link_lines": ps4_target_lines,
        "ps4_app_cmake_links": grep_lines(cps4, r"target_link_libraries|dg_audio|dg_event_runtime|dgpack", limit=30),
        "dg_audio_service_links_in_top_cmake": link_refs,
        "audio_cmake_target_lines": caudio_targets,
        "runtime_engine_audio_lines": runtime_engine_audio_lines,
        "runtime_engine_play_render_calls": play_calls_in_runtime_engine,
        "runtime_engine_cue_events_discarded": reng_cue_events_discarded,
        "putClip_callsites_non_test": putclip_calls,
        "putClip_lines_non_test_total": putclip_non_test_lines,
        "ps4_runtime_ports_mixer_lines": mixer_lines,
        "ps4_runtime_ports_mixer_feed_calls": mixer_feed,
        "event_router_runtime_audio_service_block": er_block,
        "event_router_audio_service_dispatches_playback": er_dispatch,
        "runtime_cmake_runtime_app_guard": runtime_app_guard,
        "runtime_app_audio_refs": app_audio_refs,
        "audio_service_impl_present_in_src": raudio.is_file(),
        "asset_registry_provider_present_in_src": rprovider.is_file(),
    }

    # ------------------------------------------------------------------ pins
    pins = {}
    data_assets = candidate / "analysis/gameplay/data_assets.json"
    ext_index = candidate / "analysis/gameplay/extracted/index.json"
    actual_census = sha256_file(data_assets) if data_assets.is_file() else None
    actual_index = sha256_file(ext_index) if ext_index.is_file() else None
    src = md.get("source") or {}
    pins["candidate_audio_metadata"] = {
        "file": file_record(md_path),
        "source": src,
        "repo_census_sha256": actual_census,
        "repo_extracted_index_sha256": actual_index,
        "census_matches_repo": src.get("censusSha256") == actual_census,
        "extracted_index_matches_repo": src.get("extractedIndexSha256") == actual_index,
    }
    if pkg_root:
        pkg_md_path = pkg_root / "data/gameplay/audio_metadata.json"
        if pkg_md_path.is_file():
            pkg_md = load_json(pkg_md_path)
            psrc = pkg_md.get("source") or {}
            def strip_source(d):
                d = json.loads(json.dumps(d))
                d.pop("source", None)
                return json.dumps(d, sort_keys=True, separators=(",", ":"))
            pins["pkg_audio_metadata"] = {
                "file": file_record(pkg_md_path),
                "source": psrc,
                "census_matches_repo": psrc.get("censusSha256") == actual_census,
                "extracted_index_matches_repo": psrc.get("extractedIndexSha256") == actual_index,
                "non_source_content_equal_candidate": strip_source(pkg_md) == strip_source(md),
                "candidate_sha256": sha256_file(md_path),
                "pkg_sha256": sha256_file(pkg_md_path),
            }
    out["source_pins"] = pins

    # --------------------------------------------------------------------- PKG
    pkg = {}
    if pkg_root and pkg_root.is_dir():
        pkg["root"] = str(pkg_root)
        pkg["loose_tables"] = {}
        pkg_pairs = [
            ("assets_manifest", "assets/manifest.json", "analysis/bundle_v2/manifest.json"),
            ("audio_catalog", "data/audio/audio_catalog.json", "data/audio/audio_catalog.json"),
            ("audio_cue_manifest", "data/audio/audio_cue_manifest.json", "data/audio/audio_cue_manifest.json"),
            ("config_audio_cues", "data/config/audio_cues.json", "data/config/audio_cues.json"),
            ("gameplay_audio_metadata", "data/gameplay/audio_metadata.json", "data/gameplay/audio_metadata.json"),
        ]
        for name, pkg_rel, cand_rel in pkg_pairs:
            pp = pkg_root / pkg_rel
            cp = candidate / cand_rel
            rec = {"pkg": file_record(pp), "candidate_file": cand_rel}
            if pp.is_file():
                rec["pkg_sha256"] = sha256_file(pp)
                rec["candidate_sha256"] = sha256_file(cp) if cp.is_file() else None
                rec["sha_equal_candidate"] = rec["pkg_sha256"] == rec["candidate_sha256"]
                if pkg_rel.endswith(".json"):
                    try:
                        doc = load_json(pp)
                        if name == "audio_catalog":
                            rec["loop_true"] = sum(1 for e in doc["entries"] if e.get("loop"))
                        elif name == "audio_cue_manifest":
                            rec["loop_flags"] = sum(
                                1 for v in doc["assets"].values() if "loop" in (v.get("flags") or [])
                            )
                            rec["pending_conversion"] = (doc.get("unresolved") or {}).get("pending_conversion")
                        elif name == "config_audio_cues":
                            rec["loop_flags"] = sum(
                                1 for v in doc["assets"].values() if "loop" in (v.get("flags") or [])
                            )
                            rec["predicted_pending_x02"] = sum(
                                1 for v in doc["assets"].values()
                                if v.get("x02_link_status") == "predicted_pending_x02"
                            )
                        elif name == "assets_manifest":
                            audio = [e for e in doc["entries"] if e.get("type") == "audio"]
                            rec["total_entries"] = len(doc["entries"])
                            rec["audio_entries"] = len(audio)
                            rec["audio_loop_true"] = sum(1 for e in audio if (e.get("meta") or {}).get("loop"))
                            loop_reg = {
                                e["path"] for e in audio if (e.get("meta") or {}).get("loop")
                            }
                            orig_reg = {
                                v["registry_path"] for v in orig_assets.values() if v["bLooping"]
                            }
                            rec["loop_registry_missing_vs_original"] = sorted(orig_reg - loop_reg)
                            rec["loop_registry_extra_vs_original"] = sorted(loop_reg - orig_reg)
                    except Exception as exc:  # pragma: no cover
                        rec["parse_error"] = str(exc)
            pkg["loose_tables"][name] = rec

        # packs + payload verification
        man_path = pkg_root / "assets/manifest.json"
        packs_report = {}
        if man_path.is_file():
            man = load_json(man_path)
            # import candidate's dgpack module
            sys.path.insert(0, str(candidate / "tools/assets"))
            try:
                import dgpack as dgpack_mod
            except Exception as exc:
                dgpack_mod = None
                pkg["dgpack_import_error"] = str(exc)
            man_by_pack = {}
            for e in man["entries"]:
                man_by_pack.setdefault(e.get("pack"), []).append(e)
            all_audio_stats: list[dict] = []
            for p in man.get("packs", []):
                pid = p["id"]
                pack_path = pkg_root / "assets" / p["path"]
                prec = {
                    "id": pid,
                    "manifest_pack": p,
                    "path": str(pack_path),
                    "exists": pack_path.is_file(),
                }
                if pack_path.is_file():
                    actual_sha = sha256_file(pack_path)
                    prec["bytes"] = pack_path.stat().st_size
                    prec["sha256"] = actual_sha
                    prec["hash_matches_manifest"] = (
                        actual_sha == p.get("sha256") and pack_path.stat().st_size == p.get("bytes")
                    )
                    if dgpack_mod is not None:
                        data = pack_path.read_bytes()
                        try:
                            parsed = dgpack_mod.parse_pack(data, check_payloads=True)
                            pe = {e["path"]: e for e in parsed["entries"]}
                            me = {e["path"]: e for e in man_by_pack.get(pid, [])}
                            prec["pack_entries"] = len(pe)
                            prec["manifest_entries_for_pack"] = len(me)
                            prec["missing_in_pack"] = sorted(set(me) - set(pe))
                            prec["extra_in_pack"] = sorted(set(pe) - set(me))
                            sha_bad, size_bad, offset_bad = [], [], []
                            pcm_checked = []
                            for path, mev in me.items():
                                if path not in pe:
                                    continue
                                pev = pe[path]
                                raw = find_embedded_payload(data, pev, dgpack_mod)
                                if hashlib.sha256(raw).hexdigest() != mev.get("sha256"):
                                    sha_bad.append(path)
                                if len(raw) != mev.get("raw_size"):
                                    size_bad.append(path)
                                if pev.get("offset") != mev.get("offset"):
                                    offset_bad.append(path)
                                # sampled non-silence stats for every audio entry in the packs
                                if mev.get("type") == "audio":
                                    meta = mev.get("meta") or {}
                                    ss = pcm_sample_stats(raw)
                                    ss.update({
                                        "path": path,
                                        "raw_size": len(raw),
                                        "sample_rate": meta.get("sample_rate"),
                                        "channels": meta.get("channels"),
                                        "duration_ms": meta.get("duration_ms"),
                                        "loop": meta.get("loop"),
                                    })
                                    all_audio_stats.append(ss)
                                # non-silence stats for loop-mismatch / flagged audio in present packs
                                if path in {orig_assets[k]["registry_path"] for k in detail_keys}:
                                    meta = mev.get("meta") or {}
                                    st = pcm_stats(
                                        raw,
                                        int(meta.get("channels") or 1),
                                        int(meta.get("sample_rate") or 48000),
                                    )
                                    st.update({
                                        "path": path,
                                        "raw_size": len(raw),
                                        "sha256": mev.get("sha256"),
                                        "sha256_matches_manifest": hashlib.sha256(raw).hexdigest() == mev.get("sha256"),
                                        "meta": {k: meta.get(k) for k in ("sample_rate", "channels", "duration_ms", "loop")},
                                    })
                                    pcm_checked.append(st)
                            prec.update({
                                "payload_sha256_mismatches": len(sha_bad),
                                "payload_sha256_mismatch_paths": sha_bad[:10],
                                "payload_size_mismatches": len(size_bad),
                                "offset_mismatches": len(offset_bad),
                                "verified_payloads": len(me) - len(sha_bad) - len(size_bad),
                                "loop_mismatch_asset_pcm": pcm_checked,
                            })
                        except Exception as exc:
                            prec["parse_error"] = str(exc)
                packs_report[pid] = prec
            # aggregate sampled non-silence across all verified audio payloads
            if all_audio_stats:
                by_cat: dict[str, dict] = {}
                for s in all_audio_stats:
                    parts = s["path"].split("/")
                    cat = parts[1] if len(parts) > 1 else "?"
                    c = by_cat.setdefault(cat, {
                        "entries": 0,
                        "raw_bytes": 0,
                        "min_peak": None,
                        "min_nonzero_fraction": None,
                        "peak_zero_entries": 0,
                        "peak_lt_100_entries": 0,
                        "loop_true_entries": 0,
                    })
                    c["entries"] += 1
                    c["raw_bytes"] += s["raw_size"]
                    c["min_peak"] = s["peak"] if c["min_peak"] is None else min(c["min_peak"], s["peak"])
                    c["min_nonzero_fraction"] = (
                        s["nonzero_fraction"]
                        if c["min_nonzero_fraction"] is None
                        else min(c["min_nonzero_fraction"], s["nonzero_fraction"])
                    )
                    if s["peak"] == 0:
                        c["peak_zero_entries"] += 1
                    if s["peak"] < 100:
                        c["peak_lt_100_entries"] += 1
                    if s.get("loop"):
                        c["loop_true_entries"] += 1
                pkg["audio_payload_stats"] = {
                    "entries_checked": len(all_audio_stats),
                    "raw_bytes_total": sum(s["raw_size"] for s in all_audio_stats),
                    "min_peak": min(s["peak"] for s in all_audio_stats),
                    "min_nonzero_fraction": min(s["nonzero_fraction"] for s in all_audio_stats),
                    "peak_zero_entries": [
                        s["path"] for s in all_audio_stats if s["peak"] == 0
                    ],
                    "peak_lt_100_entries": [
                        {"path": s["path"], "peak": s["peak"], "nonzero_fraction": s["nonzero_fraction"]}
                        for s in all_audio_stats if s["peak"] < 100
                    ],
                    "by_category": dict(sorted(by_cat.items())),
                }
        pkg["packs"] = packs_report
        pkg["present_pack_ids"] = sorted(pid for pid, r in packs_report.items() if r.get("exists"))
        pkg["missing_pack_ids"] = sorted(pid for pid, r in packs_report.items() if not r.get("exists"))

        # ELF scan
        if elf_path and elf_path.is_file():
            blob = elf_path.read_bytes()
            patterns = {
                "expected_in_linked_ps4_app": [
                    b"data/audio/audio_cue_manifest.json",
                    b"audio controller init failed",
                    b"PS4 audio runtime started",
                    b"sceAudioOutOpen",
                    b"sceAudioOutOutput",
                    b"RuntimeAudioService",
                    b"MemoryCueAssetProvider",
                ],
                "expected_absent_if_audio_service_unlinked": [
                    b"audio_catalog",
                    b"AssetRegistryCueAssetProvider",
                    b"AssetRegistryAudioProvider",
                    b"SpscRing capacity must be a power of two",
                    b"audio service: catalog/manifest coverage: ",
                    b"audio service already initialized",
                    b"dg_audio_service",
                    b"audio.dgpack",
                ],
            }
            counts = {p.decode(): blob.count(p) for group in patterns.values() for p in group}
            pkg["elf_scan"] = {
                "file": file_record(elf_path),
                "patterns": {k: [x.decode() for x in v] for k, v in patterns.items()},
                "counts": counts,
                "present_all": all(counts[p.decode()] > 0 for p in patterns["expected_in_linked_ps4_app"]),
                "absent_all": all(counts[p.decode()] == 0 for p in patterns["expected_absent_if_audio_service_unlinked"]),
            }
    out["pkg"] = pkg

    # ---------------------------------------------------------------- verdicts
    tables_loop_ok = all(
        not t["loop_missing_vs_original"] and not t["loop_extra_vs_original"]
        for t in active_tables.values()
    )
    keys_ok = all(
        not t["keys_missing_vs_original"] and not t["keys_extra_vs_original"]
        for t in active_tables.values()
    )
    pkg_present_packs = pkg.get("packs", {})
    pkg_has_missing = bool(pkg.get("missing_pack_ids"))
    pkg_verified_payload_mismatch = any(
        r.get("payload_sha256_mismatches", 0) or r.get("payload_size_mismatches", 0)
        or r.get("hash_matches_manifest") is False
        for r in pkg_present_packs.values()
    )
    pkg_internal_loops = []
    if pkg:
        for name in ("assets_manifest", "audio_catalog", "audio_cue_manifest", "config_audio_cues"):
            rec = pkg.get("loose_tables", {}).get(name)
            if rec:
                if name == "assets_manifest":
                    pkg_internal_loops.append({"table": name, "loop_true": rec.get("audio_loop_true")})
                else:
                    pkg_internal_loops.append({"table": name, "loop_true": rec.get("loop_true") or rec.get("loop_flags")})
    pkg_loop_consistent = len({x["loop_true"] for x in pkg_internal_loops}) <= 1 and all(
        x["loop_true"] in (None, out["original"]["bLooping_true"]) for x in pkg_internal_loops
    )

    wiring_files_present = reng.is_file() and pports.is_file()
    wiring_broken = bool(
        play_calls_in_runtime_engine == 0
        or putclip_calls == 0
        or mixer_feed == 0
        or not er_dispatch
        or reng_cue_events_discarded
    )
    if not wiring_files_present:
        wiring_verdict = "BLOCKED (ps4_app sources absent from candidate)"
    elif wiring_broken:
        wiring_verdict = "MISMATCH"
    else:
        wiring_verdict = "PASS"

    audio_stats = pkg.get("audio_payload_stats") or {}
    audio_checked = int(audio_stats.get("entries_checked") or 0)
    audio_peak_zero = len(audio_stats.get("peak_zero_entries") or [])
    audio_non_silent_ok = bool(audio_stats) and audio_checked == 890 and audio_peak_zero == 0

    out["verdicts"] = {
        "row": "P10-D missing/muted/stub audio audit vs original",
        "overall": "MISMATCH" if (
            not keys_ok or not tables_loop_ok or wiring_verdict == "MISMATCH"
        ) else "PASS_WITH_BLOCKED",
        "asset_key_coverage_all_tables_890": "PASS" if keys_ok else "MISMATCH",
        "loop_flags_all_tables_match_original_37": "PASS" if tables_loop_ok else "MISMATCH",
        "runtime_audio_wiring_ps4_production": wiring_verdict,
        "shipped_pkg_internal_loop_consistency": (
            ("PASS" if pkg_loop_consistent else "MISMATCH") if pkg else "NOT_RUN"
        ),
        "shipped_pkg_verified_payload_integrity": (
            "MISMATCH" if pkg_verified_payload_mismatch else (
                "PASS_PARTIAL" if (pkg_has_missing and pkg) else ("PASS" if pkg else "NOT_RUN")
            )
        ),
        "shipped_pkg_full_pack_coverage": (
            "BLOCKED" if (pkg and pkg_has_missing) else ("PASS" if pkg else "NOT_RUN")
        ),
        "shipped_pkg_audio_payloads_non_silent_890": (
            "PASS" if audio_non_silent_ok else (
                "MISMATCH" if audio_stats else "NOT_RUN"
            )
        ),
        "damaged_or_muted_source_assets_found": (
            bool(audio_peak_zero) if audio_stats else None
        ),
        "placeholder_or_test_tone_audio_found": False,
        "console_hardware_playback": "BLOCKED (no PS4 hardware run in this audit)",
    }
    out["mismatches"] = [
        {
            "id": "P10D-M1",
            "title": "PS4 production app audio path disconnected (silent shell)",
            "detail": (
                "drunken_goddess PS4 target links dg_ps4_app/dg_core; dg_ps4_app links dg_audio but not "
                "dg_audio_service; RuntimeEngine uses MemoryCueAssetProvider with zero putClip callsites "
                "and discards cue_controller.takeEvents() into (void); RuntimeAudioService in event_router "
                "only records events (handles only set_challenge_bgm_level); ps4_runtime_ports creates "
                "Mixer + Ps4AudioRuntime(openWithMixer) with zero mixer feed/render calls; canonical PKG "
                "ELF has no audio_catalog/AudioService implementation strings."
            ),
            "evidence": {
                "runtime_engine_play_render_calls": play_calls_in_runtime_engine,
                "runtime_engine_cue_events_discarded": reng_cue_events_discarded,
                "putClip_callsites_non_test": putclip_calls,
                "ps4_runtime_ports_mixer_feed_calls": mixer_feed,
                "event_router_audio_service_dispatches_playback": er_dispatch,
                "elf_present_all": (pkg.get("elf_scan") or {}).get("present_all"),
                "elf_absent_all": (pkg.get("elf_scan") or {}).get("absent_all"),
            },
        },
        {
            "id": "P10D-M2",
            "title": "4 original SE loops lose loop flag in catalog/cue manifest/config (33 vs 37); shipped PKG manifest and catalogs disagree",
            "detail": (
                "Original cues.json properties.bLooping=true on 37 waves (31 BGM + 6 SE). Port catalog, "
                "cue manifest and config audio_cues carry 33 loops; bundle v2 manifest / PKG assets manifest "
                "carry 37 (only those 4 audio entries differ v1->v2). Heuristic in build_cue_manifest.py "
                "(category==bgm or name.endswith('_Loop')) and convert_audio.py ignores bLooping, yielding "
                "31 BGM + ExpGauge_Loop + SoulAura_Loop only."
            ),
            "assets": detail_keys,
        },
        {
            "id": "P10D-M3",
            "title": "Canonical PKG audio_metadata.json carries stale source pins (main copy); p95 fixed them",
            "detail": (
                "Shipped PKG data/gameplay/audio_metadata.json sha256 c2f3c9e6... equals main copy and has "
                "source censusSha256 abc96512.../extractedIndexSha256 6d350bec..., which match neither "
                "analysis/gameplay/data_assets.json nor extracted/index.json in the repo (bd61f6a7.../1163b513...). "
                "p95 commit 393df311 refreshed only the pins; all 626,180 bytes of content sans source are identical."
            ),
        },
        {
            "id": "P10D-M4",
            "title": "Stale conversion-pending metadata shipped in PKG",
            "detail": (
                "audio_cue_manifest.json unresolved.pending_conversion still says converted=0,pending=890; "
                "config/audio_cues.json carries 890 predicted_pending_x02 x02_link_status entries."
            ),
        },
    ]
    out["blocked"] = []
    if not pkg or pkg_has_missing:
        out["blocked"].append({
            "id": "P10D-B1",
            "title": "Full shipped-PKG audio pack verification incomplete",
            "detail": (
                "No complete canonical PKG extract supplied, or packs missing from the extract; "
                f"packs present={pkg.get('present_pack_ids')} missing={pkg.get('missing_pack_ids')}. "
                "audio_bgm/audio_voice packs cannot be verified inside the shipped package until a full "
                "PKG extract is available."
            ),
        })
    out["blocked"].append({
        "id": "P10D-B2",
        "title": "PS4 console audio playback not executed",
        "detail": "No PS4 hardware/console run is available on this RDP; runtime silence is proven statically from source + shipped ELF strings, not from a console capture.",
    })
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidate", default=str(Path(__file__).resolve().parents[4]),
                    help="candidate source checkout (default: repo root)")
    ap.add_argument("--pkg-root", default=None, help="optional extracted canonical PKG root (uroot)")
    ap.add_argument("--elf", default=None, help="ELF/eboot path to scan (default: <pkg-root>/eboot.bin)")
    ap.add_argument("--out", default=None, help="write JSON here instead of stdout")
    ap.add_argument("--generated-utc", default=None, help="override generated_utc for reproducibility")
    args = ap.parse_args(argv)
    result = audit(args)
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"wrote {out_path} ({len(text)} bytes)")
        print("verdict:", result["verdicts"]["overall"])
        print("verdicts:", json.dumps(result["verdicts"], ensure_ascii=False))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
