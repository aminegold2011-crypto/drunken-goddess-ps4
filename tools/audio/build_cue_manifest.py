#!/usr/bin/env python3
"""Build the compact audio cue manifest (task g05) from b12's audio_cues.json.

Input : analysis/audio/audio_cues.json (b12, schema dgps4.audio_cues/v1)
Output: data/audio/audio_cue_manifest.json (schema dgps4.audio_cue_manifest/v1)

The output maps SC_* SoundCues and CS_* EventScript packages to playable wave
asset IDs and categories (bgm/se/me/voice), adds loop/once hints and the c10/d06
mixing defaults used by dg::audio::CueController.  It contains no original game
media: only names, IDs, reference edges and counts derived from b12's committed
analysis.  Deterministic: identical input bytes produce identical output bytes.

Usage:
  python tools/audio/build_cue_manifest.py \
      --source analysis/audio/audio_cues.json \
      --out data/audio/audio_cue_manifest.json

Before b12 is merged to main, read the source directly from its branch:
  python tools/audio/build_cue_manifest.py \
      --source-ref origin/agent-36/b12:analysis/audio/audio_cues.json \
      --out data/audio/audio_cue_manifest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict

SCHEMA = "dgps4.audio_cue_manifest/v1"
EXPECTED_SOURCE_SCHEMA = "dgps4.audio_cues/v1"
EXPECTED_SOURCE_SHA256 = (
    "33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa"
)

SC_TO_BUS = {
    "SC_Master": "Master",
    "SC_BGM": "BGM",
    "SC_SE": "SFX",
    "SC_Voice": "Voice",
}
CAT_TO_BUS = {"bgm": "BGM", "se": "SFX", "me": "SFX", "voice": "Voice"}
WAVE_CATEGORIES = ("bgm", "se", "me", "voice")
PRIORITY_SCORE = {"P0": 3, "P1": 2, "P2": 1, "P3": 0}


def basename(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def strip_pkg(path: str) -> str:
    name = basename(path)
    return name[: -len(".uasset")] if name.endswith(".uasset") else name


def short_sound_class(sc: str | None) -> str:
    if not sc:
        return ""
    return basename(sc)


def build(source_bytes: bytes, source_label: str) -> tuple[dict, dict]:
    """Return (manifest_object, stats_for_stdout)."""
    source_sha = hashlib.sha256(source_bytes).hexdigest()
    data = json.loads(source_bytes.decode("utf-8"))
    if data.get("schema") != EXPECTED_SOURCE_SCHEMA:
        raise SystemExit(
            f"unexpected source schema {data.get('schema')!r}; expected {EXPECTED_SOURCE_SCHEMA!r}"
        )

    assets = data["assets"]
    by_path = {a["path"]: a for a in assets}
    by_name = defaultdict(list)
    for a in assets:
        by_name[a["name"]].append(a)

    def asset_id(a: dict) -> str:
        return f"{a['category']}/{a['name']}"

    # All 906 b12 assets must map to unique <category>/<name> IDs.
    id_to_asset = {}
    for a in assets:
        aid = asset_id(a)
        if aid in id_to_asset:
            raise SystemExit(f"duplicate asset id {aid}")
        id_to_asset[aid] = a

    waves = [a for a in assets if a["kind"] == "sound_wave"]
    sound_cue_assets = [a for a in assets if a["kind"] == "sound_cue"]
    control_assets = [
        a for a in assets if a["kind"] not in ("sound_wave", "sound_cue")
    ]
    cue_by_name = {c["cue"]: c for c in data["sound_cues"]}
    cue_by_path = {c["path"]: c for c in data["sound_cues"]}

    # ------------------------------------------------------------------ assets
    manifest_assets: dict[str, dict] = {}
    unresolved_sound_class: list[str] = []
    for a in sorted(waves, key=lambda x: asset_id(x)):
        aid = asset_id(a)
        flags: list[str] = []
        if a["category"] == "bgm" or a["name"].endswith("_Loop"):
            flags.append("loop")
        sc_raw = a.get("sound_class")
        if not sc_raw or isinstance(sc_raw, list):
            unresolved_sound_class.append(aid)
        entry: dict = {
            "cat": a["category"],
            "fam": a["family"],
            "prio": a["extraction_priority"],
            "conf": a["trigger_confidence"],
        }
        if flags:
            entry["flags"] = flags
        manifest_assets[aid] = entry

    # ---------------------------------------------------------------- controls
    controls: dict[str, dict] = {}
    for a in sorted(control_assets, key=lambda x: asset_id(x)):
        controls[asset_id(a)] = {"cat": a["category"], "kind": a["kind"]}

    # ---------------------------------------------------------- sound classes
    sound_classes = {}
    for sc_name, sc in sorted(data["sound_classes"].items()):
        bus = SC_TO_BUS[sc_name]
        sound_classes[sc_name] = {
            "bus": bus,
            "parent": short_sound_class(sc.get("parent")) or None,
            "children": [short_sound_class(c) for c in sc.get("children", [])],
        }

    # ------------------------------------------------------------ name lookups
    name_collisions = {
        name: sorted(asset_id(by_path[p]) for p in paths)
        for name, paths in sorted(data["name_collisions"].items())
    }
    bgm_families = {
        fam: [f"bgm/{n}" for n in members]
        for fam, members in data["naming"]["bgm_families"].items()
    }
    se_numbered_groups = {
        grp: [f"se/{n}" for n in members]
        for grp, members in data["naming"]["se_numbered_groups"].items()
    }
    alias_groups = data["naming"]["shortened_internal_alias_groups"]

    # -------------------------------------------------------------- SC cues
    cues: dict[str, dict] = {}
    for sc in sorted(data["sound_cues"], key=lambda c: c["cue"]):
        name = sc["cue"]
        variants = []
        for wp in sc["waves"]:
            a = by_path.get(wp)
            if a is None or a["kind"] != "sound_wave":
                raise SystemExit(f"SC cue {name} references non-wave path {wp}")
            variants.append(asset_id(a))
        sc_bus = SC_TO_BUS.get(short_sound_class(sc.get("sound_class")), "")
        mode = "once" if name.endswith("_Once") else ("variants" if len(variants) > 1 else "single")
        cues[name] = {
            "src": "SC",
            "cat": sc["category"],
            "bus": sc_bus,
            "mode": mode,
            "variants": variants,
            "nodes": list(sc.get("nodes", [])),
            "switch": list(sc.get("switch_params", [])),
            "cs_refs": [],
        }

    # -------------------------------------------------------------- CS cues
    ext = data["external_reference_packages"]
    stats = Counter()
    unresolved_refs: list[dict] = []
    ambiguous_name_refs: list[dict] = []
    cs_direct_assets: set[str] = set()
    cs_effective_assets: set[str] = set()
    cs_refs_by_cat: Counter = Counter()

    cs_keys = sorted(k for k in ext if basename(k).startswith("CS_"))
    for pkg in cs_keys:
        ref = ext[pkg]
        name = strip_pkg(pkg)
        pkg_dir = pkg.split("/", 1)[1].rsplit("/", 1)[0] if "/" in pkg else ""
        buckets: dict[str, set[str]] = {c: set() for c in WAVE_CATEGORIES}
        cue_refs: set[str] = set()

        # Exact package paths (waves and SoundCue assets)
        path_ref_names: set[str] = set()
        path_ref_paths = set(ref.get("path_refs", []))
        for pr in ref.get("path_refs", []):
            stats["cs_path_refs"] += 1
            a = by_path.get(pr)
            if a is not None:
                path_ref_names.add(a["name"])
                if a["kind"] == "sound_wave":
                    buckets[a["category"]].add(asset_id(a))
                    stats["cs_path_refs_to_wave"] += 1
                elif a["kind"] == "sound_cue":
                    cue_refs.add(a["name"])
                    stats["cs_path_refs_to_sound_cue"] += 1
                else:
                    stats["cs_path_refs_to_control"] += 1
                    unresolved_refs.append({"cue": name, "ref": pr, "kind": "control"})
            elif pr in cue_by_path:
                cue_refs.add(cue_by_path[pr]["cue"])
                stats["cs_path_refs_to_sound_cue"] += 1
            else:
                stats["cs_path_refs_unresolved"] += 1
                unresolved_refs.append({"cue": name, "ref": pr, "kind": "path"})

        # Shortened internal alias paths expand to every group member
        for ar in ref.get("alias_path_refs", []):
            stats["cs_alias_refs"] += 1
            members = alias_groups.get(ar)
            if members is None:
                stats["cs_alias_refs_unresolved"] += 1
                unresolved_refs.append({"cue": name, "ref": ar, "kind": "alias"})
                continue
            for mp in members:
                a = by_path.get(mp)
                if a is None:
                    unresolved_refs.append({"cue": name, "ref": mp, "kind": "alias_member"})
                    continue
                if a["kind"] == "sound_wave":
                    buckets[a["category"]].add(asset_id(a))
                    path_ref_names.add(a["name"])
                    path_ref_paths.add(mp)
                    stats["cs_alias_assets_added"] += 1
                elif a["kind"] == "sound_cue":
                    cue_refs.add(a["name"])
                    stats["cs_alias_assets_added"] += 1

        # Name tokens (paths are preferred when a name collides)
        for nm in ref.get("name_refs", []):
            stats["cs_name_refs"] += 1
            if nm in by_name:
                cands = by_name[nm]
                if len(cands) == 1:
                    a = cands[0]
                    if a["kind"] == "sound_wave":
                        buckets[a["category"]].add(asset_id(a))
                        stats["cs_name_refs_unique"] += 1
                    elif a["kind"] == "sound_cue":
                        cue_refs.add(a["name"])
                        stats["cs_name_refs_sound_cue"] += 1
                    else:
                        stats["cs_name_refs_control"] += 1
                else:
                    preferred = [
                        c
                        for c in cands
                        if c["path"] in path_ref_paths or c["name"] in path_ref_names
                    ]
                    if preferred:
                        a = preferred[0]
                        buckets[a["category"]].add(asset_id(a))
                        stats["cs_name_refs_collision_resolved"] += 1
                    else:
                        stats["cs_name_refs_ambiguous"] += 1
                        ambiguous_name_refs.append(
                            {
                                "cue": name,
                                "name": nm,
                                "candidates": sorted(asset_id(c) for c in cands),
                            }
                        )
            elif nm in cue_by_name:
                cue_refs.add(nm)
                stats["cs_name_refs_sound_cue"] += 1
            else:
                stats["cs_name_refs_unresolved"] += 1
                unresolved_refs.append({"cue": name, "ref": nm, "kind": "name"})

        refs_out = {cat: sorted(buckets[cat]) for cat in WAVE_CATEGORIES}
        all_direct = set().union(*buckets.values())
        cs_direct_assets.update(all_direct)
        effective = set(all_direct)
        for cn in cue_refs:
            effective.update(cues[cn]["variants"])
            cues[cn]["cs_refs"].append(name)
        cs_effective_assets.update(effective)
        for cat in WAVE_CATEGORIES:
            cs_refs_by_cat[cat] += len(buckets[cat])
        cats = sorted(cat for cat in WAVE_CATEGORIES if buckets[cat])
        if len(cats) == 1:
            cat_label = cats[0]
        elif cats:
            cat_label = "mixed"
        else:
            cat_label = "mixed" if cue_refs else "empty"
        entry = {
            "src": "CS",
            "pkg": pkg_dir,
            "cat": cat_label,
            "cats": sorted(cats + (["sound_cue"] if cue_refs else [])),
            "refs": refs_out,
        }
        if cue_refs:
            entry["cues"] = sorted(cue_refs)
        cues[name] = entry

    for sc in cues.values():
        if sc["src"] == "SC":
            sc["cs_refs"] = sorted(sc["cs_refs"])

    # ------------------------------------------------------ mapping coverage
    sc_assets: set[str] = set()
    for c in cues.values():
        for vid in c.get("variants", []):
            sc_assets.add(vid)
    mapped = cs_effective_assets | sc_assets
    mapped_by_cat = Counter(manifest_assets[aid]["cat"] for aid in mapped)
    wave_ids = set(manifest_assets)
    unmapped_waves = sorted(wave_ids - mapped)
    unmapped_by_cat = Counter(manifest_assets[aid]["cat"] for aid in unmapped_waves)
    cs_effective_by_cat = Counter(manifest_assets[aid]["cat"] for aid in cs_effective_assets)
    sc_by_cat = Counter(manifest_assets[aid]["cat"] for aid in sc_assets)

    # ---------------------------------------------------------- unresolved
    unreferenced = [
        asset_id(by_path[p])
        for p in data["summary"].get("unreferenced_assets", [])
        if p in by_path
    ]
    unresolved = {
        "pending_conversion": {
            "task": "e03",
            "converted": 0,
            "pending": len(waves),
            "note": "No audio conversion pipeline output exists yet; all wave PCM is supplied at runtime via CueAssetProvider.",
        },
        "unreferenced_assets": sorted(unreferenced),
        "unresolved_sound_class": sorted(unresolved_sound_class),
        "unresolved_sound_class_note": "Waves without an embedded SC_* path; SC_MainGame_Serach_FootStep resolves them to SC_SE/SC_SFX.",
        "ambiguous_name_refs": ambiguous_name_refs,
        "unresolved_refs": unresolved_refs,
        "unmapped_waves": unmapped_waves,
    }

    # --------------------------------------------------------------- summary
    counts_by_kind = Counter(a["kind"] for a in assets)
    waves_by_cat = Counter(a["category"] for a in waves)
    cs_cats = Counter(c["cat"] for c in cues.values() if c["src"] == "CS")
    sc_cats = Counter(c["cat"] for c in cues.values() if c["src"] == "SC")
    summary = {
        "b12_assets": len(assets),
        "waves": len(waves),
        "waves_by_category": {k: waves_by_cat[k] for k in sorted(waves_by_cat)},
        "sound_cues": len(sound_cue_assets),
        "controls": len(control_assets),
        "controls_by_kind": {
            k: v for k, v in sorted(counts_by_kind.items()) if k not in ("sound_wave", "sound_cue")
        },
        "playable_assets": len(manifest_assets),
        "sc_cues": sum(1 for c in cues.values() if c["src"] == "SC"),
        "cs_cues": sum(1 for c in cues.values() if c["src"] == "CS"),
        "total_cues": len(cues),
        "sc_cues_by_category": dict(sorted(sc_cats.items())),
        "cs_cues_by_category": dict(sorted(cs_cats.items())),
        "cs_direct_refs_by_category": {k: cs_refs_by_cat[k] for k in WAVE_CATEGORIES},
        "cs_distinct_direct_assets": len(cs_direct_assets),
        "cs_distinct_effective_assets": len(cs_effective_assets),
        "cs_effective_by_category": {k: cs_effective_by_cat[k] for k in WAVE_CATEGORIES},
        "sc_cue_variant_assets": len(sc_assets),
        "sc_cue_variants_by_category": {k: sc_by_cat[k] for k in sorted(sc_by_cat)},
        "mapped_assets": len(mapped),
        "mapped_by_category": {k: mapped_by_cat[k] for k in WAVE_CATEGORIES},
        "unmapped_waves": len(unmapped_waves),
        "unmapped_by_category": {k: unmapped_by_cat[k] for k in WAVE_CATEGORIES},
        "coverage_percent": round(100.0 * len(mapped) / len(waves), 2),
        "unreferenced_assets": len(unreferenced),
        "unresolved_sound_class": len(unresolved_sound_class),
        "name_collisions": len(name_collisions),
        "cs_resolution": {
            k: stats[k]
            for k in (
                "cs_path_refs",
                "cs_path_refs_to_wave",
                "cs_path_refs_to_sound_cue",
                "cs_path_refs_to_control",
                "cs_path_refs_unresolved",
                "cs_alias_refs",
                "cs_alias_refs_unresolved",
                "cs_alias_assets_added",
                "cs_name_refs",
                "cs_name_refs_unique",
                "cs_name_refs_collision_resolved",
                "cs_name_refs_sound_cue",
                "cs_name_refs_ambiguous",
                "cs_name_refs_unresolved",
            )
        },
    }

    # ------------------------------------------------------------------- mix
    mix = {
        "sample_rate": 48000,
        "channels": 2,
        "buses": {"Master": 1.0, "BGM": 1.0, "SFX": 1.0, "Voice": 1.0, "UI": 1.0},
        "bgm_slots": ["A", "B"],
        "bgm_fade_in_ms": 100.0,
        "bgm_crossfade_ms": 400.0,
        "fade_quantum_frames": 64,
        "se_pool_size": 16,
        "se_pool_max_size": 24,
        "se_pool_max_per_cue": 4,
        "voice_slots": 2,
        "ducking": [
            {
                "id": "voice_active",
                "trigger": "voice_active",
                "target": "BGM",
                "gain": 0.398,
                "attack_ms": 50.0,
                "release_ms": 250.0,
                "priority": 30,
            }
        ],
        "priority_by_extraction": PRIORITY_SCORE,
    }

    manifest = {
        "schema": SCHEMA,
        "task": "g05",
        "description": (
            "Compact cue manifest derived from b12 audio_cues.json: SC_* SoundCues "
            "and CS_* EventScript audio references mapped to playable wave asset IDs, "
            "categories, loop/once hints, and c10/d06 controller defaults. No media."
        ),
        "generator": "tools/audio/build_cue_manifest.py",
        "source": {
            "task": data.get("task", "b12"),
            "schema": data.get("schema"),
            "sha256": source_sha,
            "expected_sha256": EXPECTED_SOURCE_SHA256,
            "sha256_match": source_sha == EXPECTED_SOURCE_SHA256,
            "bytes": len(source_bytes),
            "assets": len(assets),
            "label": source_label,
        },
        "summary": summary,
        "mix": mix,
        "sound_classes": sound_classes,
        "assets": manifest_assets,
        "name_collisions": name_collisions,
        "bgm_families": bgm_families,
        "se_numbered_groups": se_numbered_groups,
        "controls": controls,
        "cues": cues,
        "unresolved": unresolved,
    }
    return manifest, summary


def _compact(value) -> str:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


LINE_SECTIONS = (
    "sound_classes",
    "assets",
    "name_collisions",
    "bgm_families",
    "se_numbered_groups",
    "controls",
    "cues",
)


def dump_manifest(manifest: dict) -> str:
    """Deterministic compact-yet-readable serialization: one entry per line for maps."""
    lines = ["{"]
    keys = list(manifest.keys())
    for ki, key in enumerate(keys):
        value = manifest[key]
        comma = "," if ki != len(keys) - 1 else ""
        if key in LINE_SECTIONS and isinstance(value, dict):
            lines.append(f'"{key}":{{')
            items = list(value.items())
            for i, (k, v) in enumerate(items):
                c = "," if i != len(items) - 1 else ""
                lines.append(f"{_compact(k)}:{_compact(v)}{c}")
            lines.append(f"}}{comma}")
        else:
            lines.append(f'"{key}":{_compact(value)}{comma}')
    lines.append("}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", help="path to b12 analysis/audio/audio_cues.json")
    parser.add_argument(
        "--source-ref",
        help="git object spec <ref>:<path> to read the b12 JSON from (used before b12 merges)",
    )
    parser.add_argument("--out", required=True, help="output manifest path")
    parser.add_argument("--print-summary", action="store_true")
    args = parser.parse_args(argv)

    if bool(args.source) == bool(args.source_ref):
        parser.error("pass exactly one of --source or --source-ref")
    if args.source_ref:
        source_bytes = subprocess.check_output(
            ["git", "show", args.source_ref], stderr=subprocess.PIPE
        )
    else:
        with open(args.source, "rb") as handle:
            source_bytes = handle.read()
    # Canonical label so --source and --source-ref produce identical bytes
    # regardless of the local filename / branch used before b12 merges.
    label = "analysis/audio/audio_cues.json"

    manifest, summary = build(source_bytes, label)
    text = dump_manifest(manifest)
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print(
        f"wrote {args.out}: {len(text.encode('utf-8'))} bytes, sha256={digest}, "
        f"assets={len(manifest['assets'])}, cues={len(manifest['cues'])}"
    )
    if not manifest["source"]["sha256_match"]:
        print(
            "WARNING: source sha256 differs from the b12 manifest hash recorded for g05",
            file=sys.stderr,
        )
    if args.print_summary:
        print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
