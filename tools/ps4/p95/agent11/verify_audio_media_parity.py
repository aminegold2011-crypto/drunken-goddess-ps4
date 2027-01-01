#!/usr/bin/env python3
"""p95 helper agent-11: audio/media parity verifier (fail-closed).

Verifies the shipped PS4 audio payload chain of a final/extracted package root
against the committed original-game extraction / conversion evidence:

  1. fragment       analysis/audio/audio_fragment.json (890 in-game audio entries,
                    raw PCM s16le; sha256 + raw_size + meta)
  2. extracted      analysis/audio/extracted_manifest.json (original decoded WAV
                    inventory from the original UE5 IoStore: 898 files, 890 in-game)
  3. cues           data/audio/audio_cue_manifest.json + analysis/audio/audio_cues.json
  4. catalog        data/audio/audio_catalog.json
  5. packs          <root>/assets/manifest.json + <root>/assets/packs/audio*.dgpack:
                    every audio entry in the shipped dgpack bytes is decoded with
                    the repo's canonical dgpack reader and must match the fragment
                    sha256/raw_size and the asset manifest sha256/size/offset.
  6. root data      <root>/data/audio/audio_cue_manifest.json and audio_catalog.json
                    must be byte-identical to the repo copies.

Exit code 0 iff every check passes.  No network access; read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import mmap
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()


def _find_repo_root() -> Path:
    for cand in [_HERE.parent, *_HERE.parents]:
        if (cand / "analysis" / "audio" / "audio_fragment.json").is_file() and (
            cand / "tools" / "assets" / "dgpack.py"
        ).is_file():
            return cand
    return _HERE.parents[4] if len(_HERE.parents) > 4 else _HERE.parent


REPO_ROOT = _find_repo_root()

EXPECTED_FRAGMENT_SHA = "aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85"
EXPECTED_CUES_SHA = "33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa"
EXPECTED_CUE_MANIFEST_SHA = "2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3"
EXPECTED_CATALOG_SHA = "847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92"
EXPECTED_AUDIO_ENTRIES = 890
EXPECTED_AUDIO_RAW_BYTES = 988820236
EXPECTED_AUDIO_PACKS = ("audio", "audio_bgm", "audio_se", "audio_voice")
EDITOR_ASSETS = 8
EDITOR_BYTES = 1521924
WAV_HEADER_BYTES = 44

CHECKS: list[dict[str, Any]] = []


def check(group: str, name: str, ok: bool, detail: Any = "") -> bool:
    CHECKS.append({"group": group, "name": name, "ok": bool(ok), "detail": detail})
    if not ok:
        print(f"FAIL [{group}] {name}: {detail}", file=sys.stderr)
    return bool(ok)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_dgpack_module(repo_root: Path):
    path = repo_root / "tools" / "assets" / "dgpack.py"
    spec = importlib.util.spec_from_file_location("dg_agent11_dgpack", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load dgpack module from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod, path


def verify(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo)
    root = Path(args.root) if args.root else None
    fragment_path = Path(args.fragment) if args.fragment else repo / "analysis/audio/audio_fragment.json"
    extracted_path = Path(args.extracted_audio) if args.extracted_audio else repo / "analysis/audio/extracted_manifest.json"
    cues_json_path = Path(args.cues_json) if args.cues_json else repo / "analysis/audio/audio_cues.json"
    cue_manifest_path = Path(args.cue_manifest) if args.cue_manifest else repo / "data/audio/audio_cue_manifest.json"
    catalog_path = Path(args.catalog) if args.catalog else repo / "data/audio/audio_catalog.json"

    ev: dict[str, Any] = {
        "root": str(root) if root else None,
        "repo": str(repo),
        "inputs": {},
    }

    # ------------------------------------------------------------------ inputs
    fragment = load_json(fragment_path)
    extracted = load_json(extracted_path)
    cues_raw = cues_json_path.read_bytes()
    cue_manifest_raw = cue_manifest_path.read_bytes()
    catalog_raw = catalog_path.read_bytes()

    ev["inputs"] = {
        "fragment": {"path": str(fragment_path), "sha256": sha256_file(fragment_path)},
        "extracted_audio": {"path": str(extracted_path), "sha256": sha256_file(extracted_path)},
        "cues_json": {"path": str(cues_json_path), "sha256": sha256_bytes(cues_raw), "bytes": len(cues_raw)},
        "cue_manifest": {"path": str(cue_manifest_path), "sha256": sha256_bytes(cue_manifest_raw), "bytes": len(cue_manifest_raw)},
        "catalog": {"path": str(catalog_path), "sha256": sha256_bytes(catalog_raw), "bytes": len(catalog_raw)},
    }
    check("inputs", "fragment_schema", fragment.get("schema") == "dg.asset-fragment/1", fragment.get("schema"))
    check("inputs", "fragment_sha_pinned", ev["inputs"]["fragment"]["sha256"] == EXPECTED_FRAGMENT_SHA, ev["inputs"]["fragment"]["sha256"])
    check("inputs", "cues_json_sha_pinned", ev["inputs"]["cues_json"]["sha256"] == EXPECTED_CUES_SHA, ev["inputs"]["cues_json"]["sha256"])
    check("inputs", "cue_manifest_sha_pinned", ev["inputs"]["cue_manifest"]["sha256"] == EXPECTED_CUE_MANIFEST_SHA, ev["inputs"]["cue_manifest"]["sha256"])
    check("inputs", "catalog_sha_pinned", ev["inputs"]["catalog"]["sha256"] == EXPECTED_CATALOG_SHA, ev["inputs"]["catalog"]["sha256"])

    # ---------------------------------------------------------------- fragment
    fentries = [e for e in fragment.get("entries", []) if e.get("type") == "audio"]
    fby = {str(e["path"]): e for e in fentries}
    ev["fragment"] = {
        "audio_entries": len(fentries),
        "unique_paths": len(fby),
        "raw_bytes": sum(int(e["raw_size"]) for e in fentries),
        "stream": sum(1 for e in fentries if e.get("residency") == "stream"),
        "ondemand": sum(1 for e in fentries if e.get("residency") == "ondemand"),
        "by_prefix": {},
    }
    prefixes: dict[str, int] = {}
    for p in fby:
        cat = p.split("/")[1] if p.count("/") >= 2 else "?"
        prefixes[cat] = prefixes.get(cat, 0) + 1
    ev["fragment"]["by_prefix"] = prefixes
    check("fragment", "count_890", len(fentries) == EXPECTED_AUDIO_ENTRIES and len(fby) == EXPECTED_AUDIO_ENTRIES, len(fentries))
    check("fragment", "unique_audio_entries", len(fentries) == len(fby), f"{len(fentries)} vs {len(fby)}")
    check("fragment", "raw_bytes_total", ev["fragment"]["raw_bytes"] == EXPECTED_AUDIO_RAW_BYTES, ev["fragment"]["raw_bytes"])
    check("fragment", "residency_stream_73", ev["fragment"]["stream"] == 73, ev["fragment"]["stream"])
    check("fragment", "residency_ondemand_817", ev["fragment"]["ondemand"] == 817, ev["fragment"]["ondemand"])
    check("fragment", "prefixes_890", prefixes == {"bgm": 31, "me": 6, "se": 144, "voice": 709}, prefixes)
    bad_fmt = [p for p, e in fby.items() if e.get("format") != "pcm_s16le" or e.get("codec") != "none"]
    check("fragment", "pcm_s16le_codec_none", not bad_fmt, bad_fmt[:5])
    check("fragment", "paths_audio_prefix", all(p.startswith("audio/") for p in fby), "bad prefix")

    # ------------------------------------------- original extraction manifest
    ex_assets = extracted.get("assets", [])
    game = [a for a in ex_assets if a.get("in_game_audio")]
    editor = [a for a in ex_assets if not a.get("in_game_audio")]
    ex_raw_sum = sum(int(a["bytes"]) - WAV_HEADER_BYTES for a in game)
    ex_frames_ok = sum(1 for a in game if int(a["frames"]) * int(a["channels"]) * 2 == int(a["bytes"]) - WAV_HEADER_BYTES)
    ex_cat: dict[str, int] = {}
    for a in game:
        c = str(a.get("category", "?")).lower()
        ex_cat[c] = ex_cat.get(c, 0) + 1
    ev["extracted_audio"] = {
        "schema": extracted.get("schema"),
        "records": len(ex_assets),
        "in_game": len(game),
        "editor": len(editor),
        "editor_bytes": sum(int(a["bytes"]) for a in editor),
        "raw_bytes_after_header": ex_raw_sum,
        "frames_size_consistent": ex_frames_ok,
        "by_category": ex_cat,
        "source": extracted.get("source", {}),
    }
    check("extracted", "schema", extracted.get("schema") == "dgps4.audio-extraction.v1", extracted.get("schema"))
    check("extracted", "total_898", len(ex_assets) == 898, len(ex_assets))
    check("extracted", "game_890", len(game) == EXPECTED_AUDIO_ENTRIES, len(game))
    check("extracted", "editor_8", len(editor) == EDITOR_ASSETS and sum(int(a["bytes"]) for a in editor) == EDITOR_BYTES,
          (len(editor), sum(int(a["bytes"]) for a in editor)))
    check("extracted", "raw_bytes_minus_44headers", ex_raw_sum == EXPECTED_AUDIO_RAW_BYTES, ex_raw_sum)
    check("extracted", "frames_ch_size_consistent_890", ex_frames_ok == EXPECTED_AUDIO_ENTRIES, ex_frames_ok)
    check("extracted", "category_counts", ex_cat == {"bgm": 31, "me": 6, "se": 144, "voice": 709}, ex_cat)
    check("extracted", "source_capture_present", bool(extracted.get("source", {}).get("utoc", {}).get("sha256")), "missing source")

    # map extracted game records -> fragment entries 1:1 by <cat>/<basename>
    mapped = 0
    map_missing: list[str] = []
    map_bad_size: list[str] = []
    map_bad_meta: list[str] = []
    map_bad_dur: list[str] = []
    map_bad_sha: list[str] = []
    for a in game:
        key = f"{str(a['category']).lower()}/{Path(str(a['output_name'])).stem.lower()}"
        e = fby.get("audio/" + key)
        if e is None:
            map_missing.append(key)
            continue
        mapped += 1
        if int(e["raw_size"]) != int(a["bytes"]) - WAV_HEADER_BYTES:
            map_bad_size.append(key)
        m = e.get("meta", {})
        if int(m.get("sample_rate", -1)) != int(a["sample_rate"]) or int(m.get("channels", -1)) != int(a["channels"]):
            map_bad_meta.append(key)
        dur_ms = float(a["frames"]) * 1000.0 / float(a["sample_rate"])
        if abs(float(m.get("duration_ms", -1)) - dur_ms) > 0.51:
            map_bad_dur.append(f"{key}:{m.get('duration_ms')}!={dur_ms:.3f}")
        s = str(a.get("sha256", ""))
        if len(s) != 64 or any(ch not in "0123456789abcdef" for ch in s):
            map_bad_sha.append(key)
    ev["fragment_vs_extracted"] = {
        "mapped": mapped,
        "missing": map_missing[:10],
        "bad_size": map_bad_size[:10],
        "bad_meta": map_bad_meta[:10],
        "bad_duration": map_bad_dur[:10],
        "bad_wav_sha_format": map_bad_sha[:10],
    }
    check("mapping", "extracted_to_fragment_890", mapped == EXPECTED_AUDIO_ENTRIES, (mapped, map_missing[:3]))
    check("mapping", "raw_size_equals_wav_minus_44", not map_bad_size, map_bad_size[:5])
    check("mapping", "sample_rate_channels_match", not map_bad_meta, map_bad_meta[:5])
    check("mapping", "duration_ms_match_round_0.5", not map_bad_dur, map_bad_dur[:5])
    check("mapping", "wav_sha_format", not map_bad_sha, map_bad_sha[:5])

    # --------------------------------------------------------------- cues/catalog
    cues = json.loads(cues_raw)
    cue_manifest = json.loads(cue_manifest_raw)
    catalog = json.loads(catalog_raw)
    cue_assets = cue_manifest.get("assets", {})
    cue_summary = cue_manifest.get("summary", {})
    cue_src = cue_manifest.get("source", {})
    check("cues", "cue_source_sha_matches_cues_json", cue_src.get("sha256") == EXPECTED_CUES_SHA and cue_src.get("sha256_match") is True,
          cue_src.get("sha256"))
    check("cues", "cue_asset_count_890", len(cue_assets) == EXPECTED_AUDIO_ENTRIES, len(cue_assets))
    check("cues", "cue_summary_playable_890", cue_summary.get("playable_assets") == EXPECTED_AUDIO_ENTRIES, cue_summary.get("playable_assets"))
    check("cues", "cue_summary_total_100", cue_summary.get("total_cues") == 100, cue_summary.get("total_cues"))
    check("cues", "cues_json_asset_count_906", cues.get("summary", {}).get("assets") == 906 or len(cues.get("assets", {})) == 906,
          (cues.get("summary", {}).get("assets"), len(cues.get("assets", {}))))
    cue_pairs = [(cid, a) for cid, a in cue_assets.items()]
    cue_missing = [cid for cid, _ in cue_pairs if "audio/" + cid.lower() not in fby]
    check("cues", "every_cue_asset_resolves_to_fragment", not cue_missing, cue_missing[:5])
    cat_bad = [cid for cid, a in cue_pairs if a.get("cat") != ("audio/" + cid.lower()).split("/")[1]]
    check("cues", "cue_categories_consistent", not cat_bad, cat_bad[:5])
    loop_bad = []
    for cid, a in cue_pairs:
        want_loop = "loop" in (a.get("flags") or [])
        got_loop = bool(fby["audio/" + cid.lower()].get("meta", {}).get("loop"))
        if want_loop != got_loop:
            loop_bad.append(cid)
    check("cues", "cue_loop_flags_match_fragment", not loop_bad, loop_bad[:5])

    # catalog
    cat_entries = catalog.get("entries", [])
    cat_summary = catalog.get("summary", {})
    cat_sources = catalog.get("sources", {})
    cat_by = {str(e.get("asset_id")): e for e in cat_entries}
    ev["catalog"] = {
        "schema": catalog.get("schema"),
        "entries": len(cat_entries),
        "raw_bytes_total": cat_summary.get("raw_bytes_total"),
        "by_category": cat_summary.get("by_category"),
        "sources": cat_sources,
    }
    check("catalog", "entries_890", len(cat_entries) == EXPECTED_AUDIO_ENTRIES and len(cat_by) == EXPECTED_AUDIO_ENTRIES, len(cat_entries))
    check("catalog", "raw_bytes_total", cat_summary.get("raw_bytes_total") == EXPECTED_AUDIO_RAW_BYTES, cat_summary.get("raw_bytes_total"))
    check("catalog", "source_fragment_sha", cat_sources.get("audio_fragment", {}).get("sha256") == EXPECTED_FRAGMENT_SHA, cat_sources.get("audio_fragment", {}).get("sha256"))
    check("catalog", "source_cue_manifest_sha", cat_sources.get("cue_manifest", {}).get("sha256") == EXPECTED_CUE_MANIFEST_SHA, cat_sources.get("cue_manifest", {}).get("sha256"))
    check("catalog", "summary_by_category", cat_summary.get("by_category") == {"bgm": 31, "me": 6, "se": 144, "voice": 709}, cat_summary.get("by_category"))
    cat_missing = [aid for aid in cue_assets if aid not in cat_by]
    check("catalog", "covers_all_cue_assets", not cat_missing, cat_missing[:5])
    cat_mismatch = []
    for aid, ce in cat_by.items():
        fe = fby.get("audio/" + aid.lower())
        if fe is None or int(ce.get("raw_size", -1)) != int(fe["raw_size"]) or ce.get("sha256") != fe["sha256"]:
            cat_mismatch.append(aid)
    check("catalog", "raw_size_sha_match_fragment", not cat_mismatch, cat_mismatch[:5])

    # ------------------------------------------------------------- root + packs
    if root is not None:
        if not root.is_dir():
            check("root", "root_exists", False, str(root))
            root = None
    if root is not None:
        # root repo copies must be byte-identical
        r_cue = root / "data/audio/audio_cue_manifest.json"
        r_cat = root / "data/audio/audio_catalog.json"
        check("root", "root_cue_manifest_byte_identical", r_cue.is_file() and r_cue.read_bytes() == cue_manifest_raw,
              str(r_cue))
        check("root", "root_catalog_byte_identical", r_cat.is_file() and r_cat.read_bytes() == catalog_raw, str(r_cat))

        manifest_path = root / "assets/manifest.json"
        manifest = load_json(manifest_path)
        m_packs = {str(p["path"]): p for p in manifest.get("packs", [])}
        m_entries = manifest.get("entries", [])
        m_audio = [e for e in m_entries if e.get("type") == "audio"]
        m_audio_by = {str(e["path"]): e for e in m_audio}
        ev["asset_manifest"] = {
            "path": str(manifest_path),
            "sha256": sha256_file(manifest_path),
            "packs": len(m_packs),
            "entries": len(m_entries),
            "audio_entries": len(m_audio),
        }
        check("asset_manifest", "audio_entries_890", len(m_audio) == EXPECTED_AUDIO_ENTRIES and len(m_audio_by) == EXPECTED_AUDIO_ENTRIES, len(m_audio))
        check("asset_manifest", "audio_paths_match_fragment", set(m_audio_by) == set(fby), sorted(set(m_audio_by) ^ set(fby))[:5])
        man_raw_sum = sum(int(e.get("raw_size", 0)) for e in m_audio)
        check("asset_manifest", "audio_raw_bytes", man_raw_sum == EXPECTED_AUDIO_RAW_BYTES, man_raw_sum)
        man_sha_bad = [p for p, e in m_audio_by.items() if p in fby and e.get("sha256") != fby[p]["sha256"]]
        check("asset_manifest", "audio_sha_match_fragment", not man_sha_bad, man_sha_bad[:5])
        check("asset_manifest", "audio_pack_names", all(str(e.get("pack")) in EXPECTED_AUDIO_PACKS for e in m_audio),
              sorted({str(e.get("pack")) for e in m_audio}))

        dgpack, dgpack_path = load_dgpack_module(repo)
        ev["dgpack_reader"] = {"path": str(dgpack_path), "sha256": sha256_file(dgpack_path)}

        pack_summaries: list[dict[str, Any]] = []
        parsed_audio: dict[str, dict[str, Any]] = {}
        pack_id_by_path = {f"packs/{pid}.dgpack": pid for pid in EXPECTED_AUDIO_PACKS}
        for pid in EXPECTED_AUDIO_PACKS:
            rel = f"packs/{pid}.dgpack"
            mp = m_packs.get(rel)
            pfile = root / "assets" / rel
            info: dict[str, Any] = {"pack": pid, "rel": rel, "exists": pfile.is_file()}
            if not check("packs", f"{pid}:listed_in_manifest", mp is not None, rel):
                pack_summaries.append(info)
                continue
            if not check("packs", f"{pid}:file_exists", pfile.is_file(), str(pfile)):
                pack_summaries.append(info)
                continue
            info["bytes"] = pfile.stat().st_size
            info["sha256"] = sha256_file(pfile)
            check("packs", f"{pid}:bytes_match_manifest", info["bytes"] == mp.get("bytes"), (info["bytes"], mp.get("bytes")))
            check("packs", f"{pid}:sha256_match_manifest", info["sha256"] == mp.get("sha256"), info["sha256"])
            with pfile.open("rb") as fh:
                mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
                try:
                    parsed = dgpack.parse_pack(mm, check_payloads=False)
                    entries = parsed.get("entries", [])
                    info["header"] = parsed.get("header")
                    info["entry_count"] = len(entries)
                    audio_n = 0
                    raw_n = 0
                    for ent in entries:
                        if not str(ent["path"]).startswith("audio/"):
                            continue
                        audio_n += 1
                        p = str(ent["path"])
                        stored = mm[ent["offset"]:ent["offset"] + ent["stored_size"]]
                        try:
                            raw = dgpack._decode_payload(stored, ent)
                        except Exception as exc:  # noqa: BLE001
                            check("packs", f"{pid}:decode:{p}", False, str(exc))
                            continue
                        h = sha256_bytes(raw)
                        raw_n += len(raw)
                        fe = fby.get(p)
                        me = m_audio_by.get(p)
                        ok_row = True
                        if fe is None:
                            ok_row = check("packs", f"{pid}:extra_entry:{p}", False, "not in fragment")
                        else:
                            if len(raw) != int(fe["raw_size"]) or h != fe["sha256"]:
                                ok_row = check("packs", f"{pid}:payload:{p}", False,
                                               f"len={len(raw)} sha={h[:12]} want len={fe['raw_size']} sha={fe['sha256'][:12]}")
                        if ok_row and me is None:
                            ok_row = check("packs", f"{pid}:missing_manifest_entry:{p}", False, "not in assets/manifest.json")
                        elif ok_row and me is not None:
                            if (int(ent["offset"]) != int(me.get("offset", -1))
                                    or int(ent["raw_size"]) != int(me.get("raw_size", -1))
                                    or int(ent.get("stored_size", -1)) != int(me.get("size", me.get("raw_size", -1)))
                                    or (me.get("align") is not None and int(ent["offset"]) % int(me["align"]) != 0)
                                    or str(me.get("pack")) != pid):
                                ok_row = check("packs", f"{pid}:manifest_entry:{p}", False,
                                               f"offset={ent['offset']} raw={ent['raw_size']} stored={ent['stored_size']} manifest={me}")
                        if ok_row:
                            parsed_audio[p] = {"pack": pid, "raw_size": len(raw), "sha256": h}
                    info["audio_entries"] = audio_n
                    info["audio_raw_bytes"] = raw_n
                    check("packs", f"{pid}:entry_count_matches_header", info["entry_count"] == (info["header"] or {}).get("entry_count"), info["entry_count"])
                finally:
                    mm.close()
            pack_summaries.append(info)

        ev["audio_packs"] = pack_summaries
        ev["pack_audio_verified"] = len(parsed_audio)
        check("packs", "total_audio_entries_890", len(parsed_audio) == EXPECTED_AUDIO_ENTRIES, len(parsed_audio))
        check("packs", "audio_paths_equal_fragment", set(parsed_audio) == set(fby), sorted(set(parsed_audio) ^ set(fby))[:5])
        check("packs", "pack_raw_bytes_total", sum(v["raw_size"] for v in parsed_audio.values()) == EXPECTED_AUDIO_RAW_BYTES,
              sum(v["raw_size"] for v in parsed_audio.values()))
        # swap-rule sanity: which pack owns which category
        cats: dict[str, set[str]] = {}
        for p, v in parsed_audio.items():
            cats.setdefault(v["pack"], set()).add(p.split("/")[1])
        ev["pack_categories"] = {k: sorted(v) for k, v in cats.items()}
        check("packs", "pack_categories", cats.get("audio_bgm") == {"bgm"} and cats.get("audio_voice") == {"voice"}
              and cats.get("audio_se") == {"se"} and cats.get("audio") == {"me"}, ev["pack_categories"])

    failed = [c for c in CHECKS if not c["ok"]]
    ev["total_checks"] = len(CHECKS)
    ev["failed_checks"] = len(failed)
    ev["failed"] = failed[:100]
    return {"ok": not failed, "checks": CHECKS, "evidence": ev}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify audio payload chain: original extraction -> fragment -> cue/catalog -> shipped dgpack packs.")
    ap.add_argument("--repo", default=str(REPO_ROOT), help="candidate repo root holding analysis/audio + data/audio + tools/assets/dgpack.py")
    ap.add_argument("--root", help="extracted uroot (or staging root with assets/ + data/) to verify packs and shipped manifests")
    ap.add_argument("--fragment")
    ap.add_argument("--extracted-audio")
    ap.add_argument("--cues-json")
    ap.add_argument("--cue-manifest")
    ap.add_argument("--catalog")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    result = verify(args)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    ev = result["evidence"]
    packs = ev.get("audio_packs") or []
    pack_line = " ".join(f"{p.get('pack')}={p.get('audio_entries', '?')}/{p.get('bytes', '?')}B" for p in packs) if packs else "packs=not-checked"
    print(f"RESULT: {'PASS' if result['ok'] else 'FAIL'} checks={ev.get('total_checks')} failed={ev.get('failed_checks')} "
          f"fragment_entries={ev.get('fragment', {}).get('audio_entries')} raw_bytes={ev.get('fragment', {}).get('raw_bytes')} "
          f"pack_audio_verified={ev.get('pack_audio_verified', 'n/a')} {pack_line}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
