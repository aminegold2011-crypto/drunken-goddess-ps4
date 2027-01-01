#!/usr/bin/env python3
"""Compile e08 gameplay extracts and the b02 census into runtime datasets.

Inputs (verified by sha256/counts before anything is emitted):
  analysis/gameplay/extracted/      e08 extracted gameplay JSON (60 files)
  analysis/gameplay/data_assets.json b02 406-row gameplay data-asset census

Outputs:
  data/gameplay/<dataset>.json       25 deterministic runtime datasets
  data/gameplay/index.json           sha256/size/counts index (not a fragment entry)
  analysis/gameplay/gameplay_fragment.json  dg.asset-fragment/1 for build_manifest.py

Usage:
  python tools/assets/compile_gameplay_data.py
  python tools/assets/compile_gameplay_data.py --check
  python tools/assets/compile_gameplay_data.py --out-dir DIR --index PATH --fragment PATH
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from gameplay_compile import content, domain, media, textual, visual, world  # noqa: E402
from gameplay_compile.common import (  # noqa: E402
    CompileError,
    FRAGMENT_SCHEMA,
    GENERATOR,
    INDEX_SCHEMA,
    PRODUCER,
    Inputs,
    fail,
    schema_name,
    serialize_json,
    sha256_hex,
)

REPO_ROOT = _SCRIPT_DIR.parents[1]
DEFAULT_EXTRACTED = REPO_ROOT / "analysis" / "gameplay" / "extracted"
DEFAULT_CENSUS = REPO_ROOT / "analysis" / "gameplay" / "data_assets.json"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "gameplay"
DEFAULT_INDEX = DEFAULT_OUT_DIR / "index.json"
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "gameplay" / "gameplay_fragment.json"

INDEX_REL = "data/gameplay/index.json"
FRAGMENT_REL = "analysis/gameplay/gameplay_fragment.json"
EXTRACTED_REL = "analysis/gameplay/extracted"
CENSUS_REL = "analysis/gameplay/data_assets.json"


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    builder: Callable[[Inputs], tuple[dict[str, Any], dict[str, Any]]]
    residency: str
    priority: int
    deps: tuple[str, ...]
    raw_root: bool = False


# Order is informative only; output is sorted by name/path.
DATASET_SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec("config", domain.build_config, "resident", 4, ()),
    DatasetSpec("drinks", domain.build_drinks, "preload", 20, ("gameplay/config",)),
    DatasetSpec("skill_items", domain.build_skill_items, "preload", 20, ("gameplay/config",)),
    DatasetSpec("fam_rules", domain.build_fam_rules, "preload", 20, ("gameplay/config",)),
    DatasetSpec("decks", domain.build_decks, "preload", 22, ("gameplay/config", "gameplay/drinks")),
    DatasetSpec("scoring", domain.build_scoring, "preload", 22, ("gameplay/config",)),
    DatasetSpec("levels", world.build_levels, "preload", 24, ("gameplay/config", "gameplay/fam_rules")),
    DatasetSpec(
        "souls",
        world.build_souls,
        "preload",
        24,
        ("gameplay/config", "gameplay/drinks", "gameplay/skill_items"),
    ),
    DatasetSpec(
        "bar_rules",
        domain.build_bar_rules,
        "preload",
        26,
        (
            "gameplay/config",
            "gameplay/drinks",
            "gameplay/skill_items",
            "gameplay/fam_rules",
            "gameplay/souls",
            "gameplay/levels",
        ),
    ),
    DatasetSpec(
        "search_mode",
        domain.build_search_mode,
        "preload",
        26,
        ("gameplay/config", "gameplay/drinks", "gameplay/skill_items", "gameplay/script_metadata"),
    ),
    DatasetSpec("localization_keys", textual.build_localization_keys, "preload", 30, ()),
    DatasetSpec("text", textual.build_text, "preload", 30, ("gameplay/localization_keys",)),
    DatasetSpec("script_metadata", textual.build_script_metadata, "preload", 32, ()),
    DatasetSpec("audio_metadata", media.build_audio_metadata, "preload", 34, ()),
    DatasetSpec("ui_metadata", media.build_ui_metadata, "preload", 34, ()),
    DatasetSpec("level_looks", world.build_level_looks, "preload", 36, ()),
    DatasetSpec("nega_pulse", world.build_nega_pulse, "preload", 36, ()),
    DatasetSpec("tips", world.build_tips, "preload", 36, ()),
    DatasetSpec("chobi_assets", world.build_chobi_assets, "preload", 36, ()),
    DatasetSpec("curves", visual.build_curves, "preload", 36, ()),
    DatasetSpec(
        "fam_animations",
        visual.build_fam_animations,
        "preload",
        36,
        ("gameplay/script_metadata",),
    ),
    DatasetSpec("fam_mouth_table", visual.build_fam_mouth_table, "preload", 36, ()),
    DatasetSpec("asset_census", content.build_asset_census, "preload", 50, ()),
    DatasetSpec("diagnostics", content.build_diagnostics, "preload", 50, ("gameplay/asset_census",)),
    DatasetSpec("r03_bundle", content.build_r03_bundle, "preload", 60, (), raw_root=True),
)

_DATASET_NAMES = tuple(spec.name for spec in DATASET_SPECS)


@dataclass
class DatasetOutput:
    spec: DatasetSpec
    schema: str
    schema_version: int
    counts: dict[str, Any]
    obj: dict[str, Any]
    data: bytes
    sha256: str

    @property
    def name(self) -> str:
        return self.spec.name

    @property
    def logical_path(self) -> str:
        return f"gameplay/{self.spec.name}"

    @property
    def rel_path(self) -> str:
        return f"data/gameplay/{self.spec.name}.json"

    @property
    def deps(self) -> list[str]:
        return sorted(self.spec.deps)


@dataclass
class CompileResult:
    inputs: Inputs
    datasets: dict[str, DatasetOutput]
    index_obj: dict[str, Any]
    index_bytes: bytes
    index_sha256: str
    fragment_obj: dict[str, Any]
    fragment_bytes: bytes
    fragment_sha256: str


def _validate_specs() -> None:
    names = [spec.name for spec in DATASET_SPECS]
    if len(set(names)) != len(names):
        fail("dataset specs contain duplicate names")
    known = set(names)
    for spec in DATASET_SPECS:
        if spec.residency not in ("resident", "preload", "ondemand", "stream"):
            fail(f"{spec.name}: invalid residency {spec.residency!r}")
        if not 0 <= spec.priority <= 255:
            fail(f"{spec.name}: priority out of range")
        if spec.name == "config" and spec.residency != "resident":
            fail("config dataset must be resident")
        if spec.name != "config" and spec.residency == "resident":
            fail(f"{spec.name}: only config may be resident")
        if len(set(spec.deps)) != len(spec.deps):
            fail(f"{spec.name}: duplicate deps")
        for dep in spec.deps:
            if dep == f"gameplay/{spec.name}":
                fail(f"{spec.name}: self dependency")
            if not dep.startswith("gameplay/") or dep[len("gameplay/"):] not in known:
                fail(f"{spec.name}: dependency {dep!r} is not in this fragment")
    # Acyclic check (DFS over sorted names).
    visiting: set[str] = set()
    done: set[str] = set()

    def visit(name: str) -> None:
        if name in done:
            return
        if name in visiting:
            fail(f"dependency cycle involving {name}")
        visiting.add(name)
        spec = next(s for s in DATASET_SPECS if s.name == name)
        for dep in spec.deps:
            visit(dep[len("gameplay/"):])
        visiting.remove(name)
        done.add(name)

    for spec in DATASET_SPECS:
        visit(spec.name)


def compile_all(
    extracted_dir: Path | str = DEFAULT_EXTRACTED,
    census_path: Path | str = DEFAULT_CENSUS,
) -> CompileResult:
    """Load and verify inputs, then build all datasets in memory."""
    _validate_specs()
    inp = Inputs(Path(extracted_dir), Path(census_path))
    project = {
        "producer": PRODUCER,
        "generator": GENERATOR,
        "inputs": {
            "extractedIndexSha256": inp.index_sha,
            "censusSha256": inp.census_sha,
        },
    }
    outputs: dict[str, DatasetOutput] = {}
    for spec in DATASET_SPECS:
        data_obj, counts = spec.builder(inp)
        if not isinstance(data_obj, dict):
            fail(f"{spec.name}: builder did not return an object")
        if not isinstance(counts, dict):
            fail(f"{spec.name}: builder did not return counts object")
        schema = schema_name(spec.name)
        if spec.raw_root:
            obj = data_obj
            schema_version = obj.get("schemaVersion")
            if schema_version != 1:
                fail(f"{spec.name}: raw root schemaVersion must be 1")
        else:
            schema_version = 1
            obj = {
                "schema": schema,
                "schemaVersion": schema_version,
                "generator": PRODUCER,
                "source": {
                    "extractedIndexSha256": inp.index_sha,
                    "censusSha256": inp.census_sha,
                },
                "counts": counts,
                "data": data_obj,
            }
        payload = serialize_json(obj)
        outputs[spec.name] = DatasetOutput(
            spec=spec,
            schema=schema,
            schema_version=schema_version,
            counts=counts,
            obj=obj,
            data=payload,
            sha256=sha256_hex(payload),
        )
    if tuple(outputs) != _DATASET_NAMES:
        fail("dataset registry order drifted")
    if len(outputs) != 25:
        fail(f"expected 25 datasets, got {len(outputs)}")

    index_datasets = []
    for name in sorted(outputs):
        ds = outputs[name]
        index_datasets.append(
            {
                "name": name,
                "logicalPath": ds.logical_path,
                "path": ds.rel_path,
                "format": "json",
                "schema": ds.schema,
                "schemaVersion": ds.schema_version,
                "envelope": not ds.spec.raw_root,
                "bytes": len(ds.data),
                "sha256": ds.sha256,
                "residency": ds.spec.residency,
                "priority": ds.spec.priority,
                "deps": ds.deps,
                "counts": ds.counts,
            }
        )
    index_obj = {
        "schema": INDEX_SCHEMA,
        "generator": PRODUCER,
        "tool": project["generator"],
        "fragment": FRAGMENT_REL,
        "source": {
            "extracted": EXTRACTED_REL,
            "extractedIndexSha256": inp.index_sha,
            "census": CENSUS_REL,
            "censusSha256": inp.census_sha,
        },
        "datasets": index_datasets,
    }
    index_bytes = serialize_json(index_obj)

    entries = []
    for name in sorted(outputs):
        ds = outputs[name]
        entries.append(
            {
                "path": ds.logical_path,
                "type": "data",
                "format": "json",
                "source": ds.rel_path,
                "residency": ds.spec.residency,
                "priority": ds.spec.priority,
                "meta": {
                    "dataset": f"gameplay.{name}",
                    "encoding": "utf-8",
                    "schema": ds.schema,
                },
                "codec": "auto",
                "sha256": ds.sha256,
                "raw_size": len(ds.data),
                "deps": ds.deps,
            }
        )
    fragment_obj = {
        "schema": FRAGMENT_SCHEMA,
        "producer": PRODUCER,
        "source_root": "../..",
        "notes": (
            "Runtime gameplay datasets compiled from e08 gameplay extracts and the "
            "b02 asset census. Per-file sha256/size/counts index: "
            "data/gameplay/index.json (not shipped as a dataset entry)."
        ),
        "entries": entries,
    }
    fragment_bytes = serialize_json(fragment_obj)
    return CompileResult(
        inputs=inp,
        datasets=outputs,
        index_obj=index_obj,
        index_bytes=index_bytes,
        index_sha256=sha256_hex(index_bytes),
        fragment_obj=fragment_obj,
        fragment_bytes=fragment_bytes,
        fragment_sha256=sha256_hex(fragment_bytes),
    )


def write_outputs(
    result: CompileResult,
    out_dir: Path | str = DEFAULT_OUT_DIR,
    index_path: Path | str = DEFAULT_INDEX,
    fragment_path: Path | str = DEFAULT_FRAGMENT,
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    index_path = Path(index_path)
    fragment_path = Path(fragment_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in sorted(result.datasets):
        (out_dir / f"{name}.json").write_bytes(result.datasets[name].data)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_bytes(result.index_bytes)
    fragment_path.parent.mkdir(parents=True, exist_ok=True)
    fragment_path.write_bytes(result.fragment_bytes)
    return {
        "datasets": len(result.datasets),
        "out_dir": str(out_dir),
        "index": str(index_path),
        "fragment": str(fragment_path),
        "total_dataset_bytes": sum(len(d.data) for d in result.datasets.values()),
        "index_bytes": len(result.index_bytes),
        "fragment_bytes": len(result.fragment_bytes),
    }


def check_outputs(
    result: CompileResult,
    out_dir: Path | str = DEFAULT_OUT_DIR,
    index_path: Path | str = DEFAULT_INDEX,
    fragment_path: Path | str = DEFAULT_FRAGMENT,
) -> list[str]:
    out_dir = Path(out_dir)
    index_path = Path(index_path)
    fragment_path = Path(fragment_path)
    problems: list[str] = []
    expected_names = set()
    for name in sorted(result.datasets):
        expected_names.add(f"{name}.json")
        path = out_dir / f"{name}.json"
        expected = result.datasets[name].data
        if not path.is_file():
            problems.append(f"missing dataset file: {path}")
            continue
        actual = path.read_bytes()
        if actual != expected:
            problems.append(
                f"dataset drift: {path} sha256 {sha256_hex(actual)} != expected "
                f"{result.datasets[name].sha256}"
            )
    if index_path.parent == out_dir:
        expected_names.add(index_path.name)
    if not index_path.is_file():
        problems.append(f"missing index file: {index_path}")
    else:
        actual = index_path.read_bytes()
        if actual != result.index_bytes:
            problems.append(
                f"index drift: {index_path} sha256 {sha256_hex(actual)} != expected "
                f"{result.index_sha256}"
            )
    if not fragment_path.is_file():
        problems.append(f"missing fragment file: {fragment_path}")
    else:
        actual = fragment_path.read_bytes()
        if actual != result.fragment_bytes:
            problems.append(
                f"fragment drift: {fragment_path} sha256 {sha256_hex(actual)} != "
                f"expected {result.fragment_sha256}"
            )
    if out_dir.is_dir():
        extra = sorted(
            p.name for p in out_dir.glob("*.json") if p.name not in expected_names
        )
        if extra:
            problems.append(f"unexpected extra json file(s) in {out_dir}: {extra}")
    return problems


def _summary_payload(result: CompileResult) -> dict[str, Any]:
    return {
        "producer": PRODUCER,
        "source": {
            "extractedIndexSha256": result.inputs.index_sha,
            "censusSha256": result.inputs.census_sha,
        },
        "datasets": [
            {
                "name": name,
                "logicalPath": result.datasets[name].logical_path,
                "bytes": len(result.datasets[name].data),
                "sha256": result.datasets[name].sha256,
                "residency": result.datasets[name].spec.residency,
                "priority": result.datasets[name].spec.priority,
                "deps": result.datasets[name].deps,
                "counts": result.datasets[name].counts,
            }
            for name in sorted(result.datasets)
        ],
        "totalDatasetBytes": sum(len(d.data) for d in result.datasets.values()),
        "indexBytes": len(result.index_bytes),
        "indexSha256": result.index_sha256,
        "fragmentBytes": len(result.fragment_bytes),
        "fragmentSha256": result.fragment_sha256,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compile e08 extracted gameplay datasets and b02 census into runtime "
            "JSON datasets, index, and asset fragment."
        )
    )
    parser.add_argument("--extracted", type=Path, default=DEFAULT_EXTRACTED)
    parser.add_argument("--census", type=Path, default=DEFAULT_CENSUS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--fragment", type=Path, default=DEFAULT_FRAGMENT)
    parser.add_argument(
        "--check",
        action="store_true",
        help="rebuild in memory and verify existing outputs byte-for-byte; write nothing",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON summary")
    args = parser.parse_args(argv)

    try:
        result = compile_all(args.extracted, args.census)
        if args.check:
            problems = check_outputs(result, args.out_dir, args.index, args.fragment)
            if problems:
                for problem in problems:
                    print(f"error: {problem}", file=sys.stderr)
                return 1
            if args.json:
                print(
                    json.dumps(
                        {"ok": True, **_summary_payload(result)},
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                )
            else:
                print(
                    f"check ok: {len(result.datasets)} datasets, index, and fragment "
                    f"match expected bytes (index {result.index_sha256[:12]}, "
                    f"fragment {result.fragment_sha256[:12]})"
                )
            return 0

        stats = write_outputs(result, args.out_dir, args.index, args.fragment)
    except CompileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(_summary_payload(result), ensure_ascii=False, sort_keys=True))
    else:
        print(
            f"compiled {stats['datasets']} datasets from e08 index "
            f"{result.inputs.index_sha[:12]} and census {result.inputs.census_sha[:12]}"
        )
        for name in sorted(result.datasets):
            ds = result.datasets[name]
            print(
                f"  {name:<18} {len(ds.data):>8} B  {ds.sha256}  "
                f"{ds.spec.residency}/p{ds.spec.priority}"
            )
        print(
            f"total dataset bytes: {stats['total_dataset_bytes']}; "
            f"index: {stats['index_bytes']} B sha256 {result.index_sha256}; "
            f"fragment: {stats['fragment_bytes']} B sha256 {result.fragment_sha256}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
