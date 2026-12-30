#!/usr/bin/env python3
"""Verifier for analysis/gameplay/cooked_export_manifest.json (task a14).

What it checks
--------------
* Manifest schema/version/provenance fields (engine, inputs, generated-usmap
  metadata, mounted containers, selection counters, run settings).
* Every per-package entry: sorted unique Content-relative paths, status/shape
  rules, asset_path/json_file consistency, hash/size fields.
* Recomputes all aggregate counters from the 3,672 per-package entries:
  totals, success/acceptance rates, extension/path-group/cooked-class tables,
  DataTable and LocalizeTextData inventories, errors, value errors,
  truncations, reference totals and per-kind counts.
* When the per-package JSON output root exists (or --out-root is given):
  verifies exact file set (no missing/extra JSON), every file's byte size and
  SHA-256, parses every JSON document and cross-checks its contents against
  the manifest entry, and recomputes export-class, reference-kind and
  top-referenced-package aggregates directly from the JSON documents.

Exit code 0 means all executed checks passed; 1 means at least one check
failed. Only the Python standard library is required.

Examples
--------
    python tools/ue5/cooked_json_export/verify_manifest.py
    python tools/ue5/cooked_json_export/verify_manifest.py --skip-json-parse
    python tools/ue5/cooked_json_export/verify_manifest.py --manifest m.json --out-root DIR
    python tools/ue5/cooked_json_export/verify_manifest.py --json
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
from pathlib import Path

MANIFEST_SCHEMA = "dgps4.cooked_export_manifest/1"
ASSET_SCHEMA = "dgps4.cooked_asset_json/1"
DEFAULT_OUT_ROOT = r"C:\dgps4-cache\extracted\cooked_json"
MARKER_FILE = ".dgps4_cooked_json_root"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
ALLOWED_EXTENSIONS = {".uasset", ".umap"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Verifier:
    def __init__(self, manifest_path: Path, out_root: Path, skip_files: bool, skip_json_parse: bool, out_root_explicit: bool = False):
        self.manifest_path = manifest_path
        self.out_root = out_root
        self.skip_files = skip_files
        self.skip_json_parse = skip_json_parse
        self.out_root_explicit = out_root_explicit
        self.errors: list[str] = []
        self.checks = 0
        self.notes: list[str] = []
        self.stats: dict[str, object] = {}

    def check(self, cond: bool, message: str) -> bool:
        self.checks += 1
        if not cond:
            if len(self.errors) < 80:
                self.errors.append(message)
        return bool(cond)

    def eq(self, actual, expected, message: str) -> bool:
        return self.check(actual == expected, f"{message}: got {actual!r}, expected {expected!r}")

    def is_hex64(self, value, message: str) -> bool:
        return self.check(isinstance(value, str) and HEX64.match(value) is not None, f"{message}: expected lowercase sha256 hex, got {value!r}")

    # ------------------------------------------------------------------ manifest
    def verify(self) -> None:
        if not self.manifest_path.is_file():
            self.errors.append(f"manifest not found: {self.manifest_path}")
            return
        try:
            raw = self.manifest_path.read_bytes()
            m = json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            self.errors.append(f"manifest is not valid UTF-8 JSON: {exc}")
            return
        self.stats["manifest_bytes"] = len(raw)
        self.stats["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
        if not self.check(isinstance(m, dict), "manifest root must be a JSON object"):
            return

        self.verify_header(m)
        pkgs = m.get("packages")
        if not self.check(isinstance(pkgs, list), "packages must be a list"):
            return
        self.stats["packages"] = len(pkgs)
        self.verify_packages(m, pkgs)
        self.verify_aggregates(m, pkgs)
        if not self.skip_files:
            if self.out_root.is_dir():
                self.verify_files(m, pkgs)
            elif self.out_root_explicit:
                self.errors.append(f"out-root does not exist: {self.out_root}")
            else:
                self.notes.append(f"skipped file verification: out-root not present ({self.out_root}); pass --out-root or --skip-files explicitly")
        else:
            self.notes.append("skipped per-package JSON file verification (--skip-files)")

    def verify_header(self, m: dict) -> None:
        required = [
            "schema", "tool", "tool_version", "cue4parse_version", "asset_schema", "engine", "inputs",
            "mappings", "containers", "selection", "run", "summary", "top_export_classes", "references",
            "data_tables", "string_tables", "localization_data_assets", "errors", "value_errors", "truncations",
            "packages", "limitations",
        ]
        for key in required:
            self.check(key in m, f"manifest missing top-level key {key!r}")
        self.eq(m.get("schema"), MANIFEST_SCHEMA, "manifest.schema")
        self.eq(m.get("asset_schema"), ASSET_SCHEMA, "manifest.asset_schema")
        self.eq(m.get("tool"), "tools/ue5/cooked_json_export", "manifest.tool")
        self.check(isinstance(m.get("tool_version"), str) and m["tool_version"], "tool_version must be a non-empty string")
        self.check(isinstance(m.get("cue4parse_version"), str) and m["cue4parse_version"], "cue4parse_version must be a non-empty string")
        self.check(isinstance(m.get("limitations"), list) and len(m["limitations"]) >= 3, "limitations must be a non-empty list")

        engine = m.get("engine") or {}
        self.eq(engine.get("egame"), "GAME_UE5_8", "engine.egame")
        self.check(isinstance(engine.get("detected_exe_release"), str) and engine["detected_exe_release"], "engine.detected_exe_release missing")
        self.check("UnversionedProperties" in str(engine.get("note", "")), "engine.note should mention PKG_UnversionedProperties")

        mappings = m.get("mappings") or {}
        self.is_hex64(mappings.get("usmap_sha256"), "mappings.usmap_sha256")
        self.check(isinstance(mappings.get("usmap_bytes"), int) and mappings["usmap_bytes"] > 0, "mappings.usmap_bytes must be > 0")
        self.check(isinstance(mappings.get("struct_types"), int) and mappings["struct_types"] > 0, "mappings.struct_types must be > 0")
        self.check(isinstance(mappings.get("enum_types"), int) and mappings["enum_types"] > 0, "mappings.enum_types must be > 0")
        self.eq(mappings.get("committed"), False, "mappings.committed")
        self.eq(mappings.get("required_for_unversioned_packages"), True, "mappings.required_for_unversioned_packages")
        self.eq(mappings.get("generated_once_per_run"), True, "mappings.generated_once_per_run")
        self.check(mappings.get("source") in ("generated_from_shipping_executable", "provided"), f"mappings.source unexpected: {mappings.get('source')!r}")

        inputs = m.get("inputs") or {}
        containers = inputs.get("container_files")
        if self.check(isinstance(containers, list) and len(containers) >= 3, "inputs.container_files must list >= 3 files"):
            names = [c.get("name") for c in containers]
            self.eq(names, sorted(names), "inputs.container_files must be sorted by name")
            self.eq(len(names), len(set(names)), "inputs.container_files names must be unique")
            for c in containers:
                self.check(isinstance(c.get("name"), str) and c["name"], "container entry missing name")
                self.check(isinstance(c.get("bytes"), int) and c["bytes"] > 0, f"container {c.get('name')} bytes invalid")
                self.is_hex64(c.get("sha256"), f"container {c.get('name')} sha256")
        exe = inputs.get("exe")
        if isinstance(exe, dict):
            self.check(isinstance(exe.get("bytes"), int) and exe["bytes"] > 0, "inputs.exe.bytes invalid")
            self.is_hex64(exe.get("sha256"), "inputs.exe.sha256")
        else:
            self.assert_note("inputs.exe is absent (unusual for unversioned packages)")

        cont = m.get("containers") or {}
        mounted = cont.get("mounted")
        if self.check(isinstance(mounted, list) and len(mounted) > 0, "containers.mounted must be non-empty"):
            self.check(all(isinstance(v.get("files"), int) and v["files"] >= 0 for v in mounted), "containers.mounted files must be ints")
            self.eq(cont.get("total_mounted_files"), sum(v["files"] for v in mounted), "containers.total_mounted_files")
            self.check(isinstance(cont.get("unmounted"), list), "containers.unmounted must be a list")

        sel = m.get("selection") or {}
        self.eq(sel.get("root"), "/Game/Bacchus", "selection.root")
        self.eq(sel.get("package_extensions"), [".uasset", ".umap"], "selection.package_extensions")
        self.check(isinstance(sel.get("root_indexed_files"), int) and sel["root_indexed_files"] > 0, "selection.root_indexed_files invalid")
        ext_counts = sel.get("root_files_by_extension") or {}
        self.check(isinstance(ext_counts, dict) and ext_counts.get(".uasset", 0) > 0 and ext_counts.get(".umap", 0) > 0, "selection.root_files_by_extension missing .uasset/.umap")
        self.check(isinstance(sel.get("packages_selected"), int), "selection.packages_selected invalid")
        self.check("packages_matching_root_and_extensions" in sel, "selection.packages_matching_root_and_extensions missing")

        run = m.get("run") or {}
        self.check(isinstance(run.get("jobs"), int) and run["jobs"] >= 1, "run.jobs invalid")
        self.eq(run.get("parallel_packages"), isinstance(run.get("jobs"), int) and run["jobs"] > 1, "run.parallel_packages vs run.jobs")
        self.check(run.get("mapping_generation_count") in (0, 1), "run.mapping_generation_count invalid")
        lw = run.get("log_warning_count")
        self.check(isinstance(lw, int) and lw >= 0, "run.log_warning_count invalid")
        lws = run.get("log_warnings_distinct_sorted")
        self.check(isinstance(lws, list) and len(lws) <= 20, "run.log_warnings_distinct_sorted invalid")
        if isinstance(lws, list):
            self.eq(lws, sorted(lws), "run.log_warnings_distinct_sorted must be sorted")
            self.check(isinstance(lw, int) and len(lws) <= lw, "run.log_warnings_distinct_sorted longer than log_warning_count")

    def assert_note(self, message: str) -> None:
        self.notes.append(message)

    def rel_ok(self, rel: str) -> bool:
        if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel or ":" in rel:
            return False
        return all(seg not in ("", ".", "..") for seg in rel.split("/"))

    def verify_packages(self, m: dict, pkgs: list) -> None:
        files = []
        ok_entries = []
        failed_entries = []
        valid_hashes = True
        for i, p in enumerate(pkgs):
            if not self.check(isinstance(p, dict), f"packages[{i}] must be an object"):
                continue
            f = p.get("file")
            if not self.check(self.rel_ok(f), f"packages[{i}].file invalid: {f!r}"):
                continue
            files.append(f)
            ext = Path(f).suffix
            self.check(ext in ALLOWED_EXTENSIONS, f"{f}: extension {ext!r} not in {sorted(ALLOWED_EXTENSIONS)}")
            self.eq(p.get("extension"), ext, f"{f}: extension field")
            self.eq(p.get("asset_path"), "/Game/" + f, f"{f}: asset_path")
            status = p.get("status")
            if status == "ok":
                ok_entries.append(p)
                self.eq(p.get("json_file"), f + ".json", f"{f}: json_file")
                self.check(isinstance(p.get("json_bytes"), int) and p["json_bytes"] > 0, f"{f}: json_bytes must be > 0")
                if not self.is_hex64(p.get("json_sha256"), f"{f}: json_sha256"):
                    valid_hashes = False
                self.check(isinstance(p.get("cooked_class"), str) and p["cooked_class"], f"{f}: cooked_class missing")
                for key in ("import_count", "export_count", "top_level_export_count", "property_count", "reference_count"):
                    self.check(isinstance(p.get(key), int) and p[key] >= 0, f"{f}: {key} must be a non-negative int")
                self.check(p.get("export_count", 0) >= 1, f"{f}: export_count must be >= 1")
                self.check(p.get("top_level_export_count", 0) >= 1, f"{f}: top_level_export_count must be >= 1")
                self.check(p.get("top_level_export_count", 0) <= p.get("export_count", 0), f"{f}: top_level_export_count > export_count")
                for key in ("data_table_rows", "string_table_keys", "localization_entries", "value_errors", "truncated_values"):
                    if key in p:
                        self.check(isinstance(p[key], int) and p[key] >= 0, f"{f}: {key} invalid")
                self.check("error" not in p and "error_category" not in p, f"{f}: ok entry unexpectedly has error fields")
            elif status == "error":
                failed_entries.append(p)
                self.check(p.get("json_file") is None, f"{f}: failed entry json_file must be null")
                self.eq(p.get("json_bytes"), 0, f"{f}: failed entry json_bytes")
                self.check(p.get("json_sha256") is None, f"{f}: failed entry json_sha256 must be null")
                self.check(isinstance(p.get("error_category"), str) and p["error_category"], f"{f}: failed entry missing error_category")
                self.check(isinstance(p.get("error"), str) and p["error"], f"{f}: failed entry missing error")
            else:
                self.check(False, f"{f}: unknown status {status!r}")
        self.eq(files, sorted(files), "packages must be sorted by file (ordinal)")
        self.eq(len(files), len(set(files)), "packages must have unique file paths")
        self.stats["manifest_ok"] = len(ok_entries)
        self.stats["manifest_failed"] = len(failed_entries)
        self.stats["manifest_uasset"] = sum(1 for p in pkgs if isinstance(p, dict) and p.get("extension") == ".uasset")
        self.stats["manifest_umap"] = sum(1 for p in pkgs if isinstance(p, dict) and p.get("extension") == ".umap")
        self.stats["manifest_json_bytes"] = sum(p.get("json_bytes", 0) for p in ok_entries)
        sel = m.get("selection") or {}
        self.eq(len(pkgs), sel.get("packages_selected"), "len(packages) vs selection.packages_selected")
        if sel.get("filter") is None and sel.get("limit") is None:
            self.eq(sel.get("packages_matching_root_and_extensions"), len(pkgs), "selection.packages_matching_root_and_extensions vs packages")
            self.eq(sel.get("uasset_matching"), self.stats["manifest_uasset"], "selection.uasset_matching vs packages")
            self.eq(sel.get("umap_matching"), self.stats["manifest_umap"], "selection.umap_matching vs packages")
            ext_counts = sel.get("root_files_by_extension") or {}
            self.eq(len(pkgs), ext_counts.get(".uasset", 0) + ext_counts.get(".umap", 0), "selected packages vs root ext counts")

    # ---------------------------------------------------------------- aggregates
    def verify_aggregates(self, m: dict, pkgs: list) -> None:
        ok = [p for p in pkgs if isinstance(p, dict) and p.get("status") == "ok"]
        failed = [p for p in pkgs if isinstance(p, dict) and p.get("status") == "error"]
        uassets = [p for p in pkgs if isinstance(p, dict) and p.get("extension") == ".uasset"]
        umaps = [p for p in pkgs if isinstance(p, dict) and p.get("extension") == ".umap"]
        s = m.get("summary") or {}

        def cnt(pred, seq):
            return sum(1 for x in seq if pred(x))

        def total(key, seq):
            return sum(x.get(key, 0) for x in seq if isinstance(x.get(key, 0), int))

        uasset_ok = cnt(lambda p: True, [p for p in ok if p.get("extension") == ".uasset"])
        dt_pkgs = [p for p in ok if "data_table_rows" in p]
        st_pkgs = [p for p in ok if "string_table_keys" in p]
        loc_pkgs = [p for p in ok if "localization_entries" in p]
        expected = {
            "packages_total": len(pkgs),
            "uasset_total": len(uassets),
            "umap_total": len(umaps),
            "succeeded": len(ok),
            "failed": len(failed),
            "uasset_succeeded": uasset_ok,
            "uasset_failed": len(uassets) - uasset_ok,
            "total_json_files": len(ok),
            "total_json_bytes": total("json_bytes", ok),
            "total_imports": total("import_count", ok),
            "total_exports": total("export_count", ok),
            "top_level_exports": total("top_level_export_count", ok),
            "subobject_exports": total("export_count", ok) - total("top_level_export_count", ok),
            "total_properties": total("property_count", ok),
            "total_references": total("reference_count", ok),
            "data_tables_count": len(dt_pkgs),
            "data_table_rows_total": sum(p.get("data_table_rows", 0) for p in dt_pkgs),
            "string_tables_count": len(st_pkgs),
            "localization_data_assets_count": len(loc_pkgs),
            "localization_entries_total": sum(p.get("localization_entries", 0) for p in loc_pkgs),
            "unique_cooked_classes": len({p.get("cooked_class") for p in ok if p.get("cooked_class")}),
            "value_errors_total": total("value_errors", pkgs),
            "truncated_values_total": total("truncated_values", pkgs),
        }
        for key, exp in expected.items():
            self.eq(s.get(key), exp, f"summary.{key}")
        self.check(isinstance(s.get("unique_export_classes"), int) and s["unique_export_classes"] >= len(m.get("top_export_classes") or {}), "summary.unique_export_classes invalid")

        exp_rate = round(len(ok) / len(pkgs), 6) if pkgs else 0.0
        exp_uasset_rate = round(uasset_ok / len(uassets), 6) if uassets else 0.0
        self.check(abs(float(s.get("success_rate", -1)) - exp_rate) < 1e-9, f"summary.success_rate: got {s.get('success_rate')!r}, expected {exp_rate}")
        self.check(abs(float(s.get("uasset_success_rate", -1)) - exp_uasset_rate) < 1e-9, f"summary.uasset_success_rate: got {s.get('uasset_success_rate')!r}, expected {exp_uasset_rate}")
        self.eq(s.get("acceptance_95pct_uasset_met"), bool(uassets) and uasset_ok / len(uassets) >= 0.95, "summary.acceptance_95pct_uasset_met")
        self.check(s.get("acceptance_95pct_uasset_met") is True, "acceptance bar not met: uasset success rate < 95%")

        # by_extension / by_group
        def aggregate(seq, group_fn=None):
            groups: dict[str, list] = collections.defaultdict(list)
            for p in seq:
                groups[group_fn(p) if group_fn else p.get("extension")].append(p)
            out = {}
            for key in sorted(groups):
                items = groups[key]
                ok_items = [x for x in items if x.get("status") == "ok"]
                rec = {
                    "total": len(items),
                    "succeeded": len(ok_items),
                    "failed": len(items) - len(ok_items),
                    "json_bytes": total("json_bytes", ok_items),
                    "imports": total("import_count", ok_items),
                    "exports": total("export_count", ok_items),
                    "properties": total("property_count", ok_items),
                }
                if not group_fn:
                    rec["references"] = total("reference_count", ok_items)
                out[key] = rec
            return out

        self.eq(s.get("by_extension"), aggregate(pkgs), "summary.by_extension")
        self.eq(s.get("by_group"), aggregate(pkgs, lambda p: "/".join(str(p.get("file", "")).split("/")[:2])), "summary.by_group")

        cooked = collections.Counter(p.get("cooked_class") for p in ok if p.get("cooked_class"))
        expected_cooked = dict(sorted(cooked.items(), key=lambda kv: (-kv[1], kv[0])))
        self.eq(s.get("by_cooked_class"), expected_cooked, "summary.by_cooked_class")

        # top_export_classes ordering/shape (full recomputation happens when JSON is parsed)
        tec = m.get("top_export_classes") or {}
        if isinstance(tec, dict):
            items = list(tec.items())
            self.check(len(items) <= 60, "top_export_classes must be capped at 60")
            self.eq(items, sorted(items, key=lambda kv: (-kv[1], kv[0])), "top_export_classes must be sorted by count desc then class asc")
            self.eq(len(items), min(60, int(s.get("unique_export_classes", 0))), "top_export_classes length")
            self.check(all(isinstance(k, str) and isinstance(v, int) and v > 0 for k, v in items), "top_export_classes entries invalid")

        # DataTables
        dts = m.get("data_tables") or []
        dt_by_file = collections.defaultdict(list)
        for p in ok:
            if "data_table_rows" in p:
                dt_by_file[p["file"]].append(p["data_table_rows"])
        self.eq(sum(d.get("row_count", 0) for d in dts), sum(p.get("data_table_rows", 0) for p in ok), "data_tables row total vs packages")
        self.eq(len(dts), sum(1 for p in ok if "data_table_rows" in p), "data_tables count vs packages")
        self.eq(sum(1 for p in ok if "data_table_rows" in p), len(dt_by_file), "DataTable packages should have one DataTable export each")
        seen_dt = set()
        for d in dts:
            f = d.get("file")
            self.check(f in dt_by_file, f"data_tables entry references unknown file {f!r}")
            key = (f, d.get("export_index"))
            self.check(key not in seen_dt, f"duplicate data_tables entry {key}")
            seen_dt.add(key)
            self.check(isinstance(d.get("row_count"), int) and d["row_count"] > 0, f"data_tables {f}: row_count invalid")
            cols = d.get("columns")
            self.check(isinstance(cols, list) and len(cols) > 0 and all(isinstance(c.get("name"), str) and isinstance(c.get("type"), str) for c in cols), f"data_tables {f}: columns invalid")
            self.check(isinstance(d.get("row_struct"), str) and d["row_struct"], f"data_tables {f}: row_struct missing")
            self.eq(d.get("json_file"), f + ".json", f"data_tables {f}: json_file")
        by_file_rows = collections.defaultdict(int)
        for p in ok:
            if "data_table_rows" in p:
                by_file_rows[p["file"]] += p["data_table_rows"]
        for f, rc in by_file_rows.items():
            self.eq(sum(d["row_count"] for d in dts if d.get("file") == f), rc, f"data_tables row_count sum for {f}")
        self.eq([(d.get("file"), d.get("export_index")) for d in dts], sorted((d.get("file"), d.get("export_index")) for d in dts), "data_tables must be sorted by file/export_index")

        # StringTables
        sts = m.get("string_tables") or []
        self.eq(len(sts), sum(1 for p in ok if "string_table_keys" in p), "string_tables count vs packages")
        self.eq(sum(d.get("key_count", 0) for d in sts), sum(p.get("string_table_keys", 0) for p in ok), "string_tables key total vs packages")
        for d in sts:
            self.check(isinstance(d.get("file"), str) and d.get("json_file") == d.get("file", "") + ".json", "string_tables entry file/json_file invalid")
            self.check(isinstance(d.get("key_count"), int) and d["key_count"] >= 0, "string_tables key_count invalid")
            self.check(isinstance(d.get("table_namespace"), str), "string_tables table_namespace invalid")

        # Localization DataAssets
        locs = m.get("localization_data_assets") or []
        exp_locs = [
            {"file": p["file"], "entries": p["localization_entries"], "languages": p.get("localization_languages")}
            for p in ok if "localization_entries" in p
        ]
        self.eq(len(locs), len(exp_locs), "localization_data_assets count vs packages")
        self.eq([x.get("file") for x in locs], sorted(x.get("file") for x in locs), "localization_data_assets must be sorted by file")
        self.eq(sum(x.get("entries", 0) for x in locs), sum(p.get("localization_entries", 0) for p in ok), "localization entries total vs packages")
        for x in locs:
            self.check(isinstance(x.get("entries"), int) and x["entries"] > 0, f"localization {x.get('file')}: entries invalid")
            if "languages" in x and x["languages"] is not None:
                self.check(isinstance(x["languages"], int) and x["languages"] > 0, f"localization {x.get('file')}: languages invalid")
        self.eq([{"file": x.get("file"), "entries": x.get("entries")} for x in locs], [{"file": x["file"], "entries": x["entries"]} for x in exp_locs], "localization_data_assets entries vs packages")

        # Errors
        errs = m.get("errors") or {}
        by_cat = collections.Counter(p.get("error_category") for p in failed)
        exp_cat = dict(sorted(by_cat.items(), key=lambda kv: (-kv[1], kv[0])))
        self.eq(errs.get("failed_packages"), len(failed), "errors.failed_packages")
        self.eq(errs.get("by_category"), exp_cat, "errors.by_category")
        cats = errs.get("categories")
        if self.check(isinstance(cats, list), "errors.categories must be a list"):
            self.eq(len(cats), len(exp_cat), "errors.categories length")
            self.eq(sorted(c.get("category") for c in cats), sorted(exp_cat), "errors.categories names")
            for c in cats:
                self.eq(c.get("count"), exp_cat.get(c.get("category")), f"errors.categories count for {c.get('category')}")
                ex = c.get("examples")
                self.check(isinstance(ex, list) and len(ex) <= 10, "errors.categories examples invalid")
                self.check(all(isinstance(e.get("file"), str) and isinstance(e.get("message"), str) for e in (ex or [])), "errors.categories example fields invalid")
                self.check(len(ex or []) == min(10, c.get("count", 0)) if isinstance(c.get("count"), int) else False, f"errors.categories example count for {c.get('category')}")

        # Value errors / truncations
        ve = m.get("value_errors") or {}
        vcats = collections.Counter()
        for p in pkgs:
            if isinstance(p, dict) and p.get("value_errors"):
                # category granularity is not in per-package entries; only totals are cross-checked
                pass
        self.eq(ve.get("total"), expected["value_errors_total"], "value_errors.total")
        self.eq(sum((ve.get("by_category") or {}).values()), ve.get("total"), "value_errors.by_category sum")
        self.check(isinstance(ve.get("examples"), list), "value_errors.examples must be a list")
        tr = m.get("truncations") or {}
        self.eq(tr.get("total"), expected["truncated_values_total"], "truncations.total")
        self.eq(sum((tr.get("by_kind") or {}).values()), tr.get("total"), "truncations.by_kind sum")

        # References aggregate shape
        refs = m.get("references") or {}
        self.eq(refs.get("total"), expected["total_references"], "references.total")
        by_kind = refs.get("by_kind") or {}
        self.eq(sum(by_kind.values()), refs.get("total"), "references.by_kind sum")
        self.eq(list(by_kind.items()), sorted(by_kind.items(), key=lambda kv: (-kv[1], kv[0])), "references.by_kind ordering")
        top_ref = refs.get("top_referenced_packages") or []
        self.check(isinstance(top_ref, list) and len(top_ref) <= 30, "references.top_referenced_packages must be a list of <= 30")
        targets = [r.get("target") for r in top_ref]
        self.eq(len(targets), len(set(targets)), "references.top_referenced_packages targets must be unique")
        self.eq([(r.get("packages_referencing"), r.get("target")) for r in top_ref],
                sorted(((r.get("packages_referencing"), r.get("target")) for r in top_ref), key=lambda x: (-(x[0] or 0), x[1] or "")),
                "references.top_referenced_packages ordering")
        for r in top_ref:
            self.check(isinstance(r.get("target"), str) and r["target"].startswith("/Game/"), f"top_referenced target invalid: {r.get('target')!r}")
            self.check(isinstance(r.get("packages_referencing"), int) and 1 <= r["packages_referencing"] <= len(ok), f"top_referenced count invalid for {r.get('target')}")

    # --------------------------------------------------------------------- files
    def verify_files(self, m: dict, pkgs: list) -> None:
        root = self.out_root
        marker = root / MARKER_FILE
        self.check(marker.is_file(), f"output root marker missing: {marker}")
        if marker.is_file():
            self.notes.append(f"output root marker present ({MARKER_FILE})")
        expected_hashes = {}
        extras = []
        for p in pkgs:
            if p.get("status") == "ok":
                expected_hashes[p["json_file"]] = p
        actual_json = set()
        other = []
        for dirpath, _dirnames, filenames in os.walk(root):
            for name in filenames:
                full = Path(dirpath) / name
                rel = full.relative_to(root).as_posix()
                if name.endswith(".json"):
                    actual_json.add(rel)
                elif rel != MARKER_FILE:
                    other.append(rel)
        expected_set = set(expected_hashes)
        missing = sorted(expected_set - actual_json)
        extra = sorted(actual_json - expected_set)
        self.check(not missing, f"missing JSON files: {len(missing)} (e.g. {missing[:5]})")
        self.check(not extra, f"unexpected extra JSON files: {len(extra)} (e.g. {extra[:5]})")
        self.check(not other, f"unexpected non-JSON files in output root: {len(other)} (e.g. {other[:5]})")
        self.eq(len(actual_json), len(expected_set), "JSON file count in out-root vs ok packages")
        for p in pkgs:
            if p.get("status") == "error":
                fp = root / (p["file"] + ".json")
                self.check(not fp.exists(), f"failed package unexpectedly has JSON file: {p['file']}")
        self.stats["files_checked"] = 0
        size_bad = hash_bad = missing_bad = 0
        for rel, p in expected_hashes.items():
            fp = root / rel
            if not fp.is_file():
                missing_bad += 1
                continue
            try:
                st_size = fp.stat().st_size
                if st_size != p["json_bytes"]:
                    size_bad += 1
                    self.check(False, f"{rel}: size {st_size} != manifest json_bytes {p['json_bytes']}")
                digest = sha256_file(fp)
                if digest != p["json_sha256"]:
                    hash_bad += 1
                    self.check(False, f"{rel}: sha256 {digest} != manifest json_sha256 {p['json_sha256']}")
                self.stats["files_checked"] += 1
            except OSError as exc:
                self.check(False, f"{rel}: cannot read: {exc}")
        self.check(missing_bad == 0 and size_bad == 0 and hash_bad == 0,
                   f"file byte checks failed: missing={missing_bad} size={size_bad} hash={hash_bad}")
        self.stats["files_missing"] = missing_bad
        self.stats["files_size_mismatch"] = size_bad
        self.stats["files_sha_mismatch"] = hash_bad
        if self.skip_json_parse:
            self.notes.append("skipped per-file JSON parsing (--skip-json-parse)")
            return
        self.verify_json_documents(m, pkgs, root, expected_hashes)

    def verify_json_documents(self, m: dict, pkgs: list, root: Path, expected_hashes: dict) -> None:
        s = m.get("summary") or {}
        dt_manifest = {(d["file"], d["export_index"]): d for d in (m.get("data_tables") or [])}
        st_manifest = {(d["file"], d["export_index"]): d for d in (m.get("string_tables") or [])}
        loc_manifest = {d["file"]: d for d in (m.get("localization_data_assets") or [])}
        export_classes = collections.Counter()
        ref_kinds = collections.Counter()
        target_counts = collections.Counter()
        totals = collections.Counter()
        parsed = 0
        parse_errors = 0
        for p in pkgs:
            if p.get("status") != "ok":
                continue
            rel = p["json_file"]
            fp = root / rel
            if not fp.is_file():
                continue
            try:
                doc = json.loads(fp.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                parse_errors += 1
                self.check(False, f"{rel}: invalid JSON: {exc}")
                continue
            parsed += 1
            if not self.check(isinstance(doc, dict), f"{rel}: root must be an object"):
                continue
            f = p["file"]
            self.eq(doc.get("schema"), ASSET_SCHEMA, f"{rel}: schema")
            for key in ("file", "asset_path", "extension", "cooked_class", "export_count",
                        "top_level_export_count", "property_count", "reference_count"):
                self.eq(doc.get(key), p.get(key), f"{rel}: {key} vs manifest")
            exports = doc.get("exports")
            imports = doc.get("imports")
            refs = doc.get("references")
            pkg = doc.get("package") or {}
            if not self.check(isinstance(exports, list) and isinstance(imports, list) and isinstance(refs, list), f"{rel}: exports/imports/references must be lists"):
                continue
            self.eq(len(exports), p["export_count"], f"{rel}: len(exports)")
            self.eq(len(imports), p["import_count"], f"{rel}: len(imports)")
            self.eq(len(refs), p["reference_count"], f"{rel}: len(references)")
            self.eq(pkg.get("import_count"), p["import_count"], f"{rel}: package.import_count")
            self.eq(pkg.get("export_count"), p["export_count"], f"{rel}: package.export_count")
            self.eq(pkg.get("top_level_export_count"), p["top_level_export_count"], f"{rel}: package.top_level_export_count")
            self.eq(pkg.get("name"), "/Game/" + f[: -len(p["extension"])], f"{rel}: package.name")
            for idx, imp in enumerate(imports):
                self.eq(imp.get("index"), idx, f"{rel}: import[{idx}].index")
                self.check(isinstance(imp.get("type"), str) and imp["type"], f"{rel}: import[{idx}].type missing")
                if not imp.get("null"):
                    self.check(isinstance(imp.get("target"), str) and imp["target"], f"{rel}: import[{idx}].target missing")
            top_count = 0
            prop_sum = 0
            for idx, e in enumerate(exports):
                self.eq(e.get("export_index"), idx, f"{rel}: export[{idx}].export_index")
                name = e.get("name")
                self.check(isinstance(name, str) and name, f"{rel}: export[{idx}].name missing")
                cls = e.get("class")
                self.check(isinstance(cls, str) and cls, f"{rel}: export[{idx}].class missing")
                if isinstance(cls, str) and cls:
                    export_classes[cls] += 1
                is_top = e.get("is_top_level")
                self.check(isinstance(is_top, bool), f"{rel}: export[{idx}].is_top_level not bool")
                if is_top:
                    top_count += 1
                props = e.get("properties", [])
                self.check(isinstance(props, list), f"{rel}: export[{idx}].properties not list")
                props = props if isinstance(props, list) else []
                self.eq(e.get("property_count"), len(props), f"{rel}: export[{idx}].property_count vs len(properties)")
                prop_sum += len(props)
                if s.get("value_errors_total") == 0:
                    self.check("error" not in e, f"{rel}: export[{idx}] has error despite value_errors_total=0")
                for pr in props:
                    self.check(isinstance(pr.get("name"), str) and isinstance(pr.get("type"), str) and "value" in pr, f"{rel}: export[{idx}] property shape invalid")
                dt = e.get("data_table")
                if dt is not None:
                    self.check(isinstance(dt, dict), f"{rel}: export[{idx}].data_table not object")
                    if isinstance(dt, dict):
                        key = (f, idx)
                        self.check(key in dt_manifest, f"{rel}: data_table export {idx} missing from manifest data_tables")
                        md = dt_manifest.get(key, {})
                        self.eq(dt.get("row_struct"), md.get("row_struct"), f"{rel}: data_table row_struct")
                        self.eq(dt.get("row_count"), md.get("row_count"), f"{rel}: data_table row_count")
                        self.eq(dt.get("columns"), md.get("columns"), f"{rel}: data_table columns")
                        rows = dt.get("rows")
                        self.check(isinstance(rows, list), f"{rel}: data_table rows not list")
                        rows = rows if isinstance(rows, list) else []
                        self.eq(len(rows), dt.get("row_count"), f"{rel}: data_table len(rows)")
                        col_names = [c.get("name") for c in dt.get("columns", []) if isinstance(c, dict)]
                        self.eq(len(col_names), len(set(col_names)), f"{rel}: data_table duplicate column names")
                        for r_i, row in enumerate(rows):
                            self.check(isinstance(row.get("row_key"), str) and isinstance(row.get("values"), dict), f"{rel}: data_table row[{r_i}] shape")
                            self.eq(list(row.get("values", {}).keys()), col_names, f"{rel}: data_table row[{r_i}] keys vs columns")
                        totals["dt_rows"] += len(rows)
                st = e.get("string_table")
                if st is not None:
                    self.check(isinstance(st, dict), f"{rel}: export[{idx}].string_table not object")
                    if isinstance(st, dict):
                        key = (f, idx)
                        self.check(key in st_manifest, f"{rel}: string_table export {idx} missing from manifest string_tables")
                        ms = st_manifest.get(key, {})
                        self.eq(st.get("table_namespace"), ms.get("table_namespace"), f"{rel}: string_table namespace")
                        self.eq(st.get("key_count"), ms.get("key_count"), f"{rel}: string_table key_count")
                        ent = st.get("entries")
                        self.check(isinstance(ent, dict) and len(ent) == st.get("key_count"), f"{rel}: string_table entries/key_count mismatch")
                fn = e.get("function")
                if fn is not None:
                    self.check(isinstance(fn, dict) and isinstance(fn.get("function_flags"), str) and isinstance(fn.get("script_expression_count"), int), f"{rel}: export[{idx}].function shape")
            self.eq(top_count, p["top_level_export_count"], f"{rel}: top-level export count")
            self.eq(prop_sum, p["property_count"], f"{rel}: property count sum")
            totals["exports"] += len(exports)
            totals["top_exports"] += top_count
            totals["properties"] += prop_sum
            totals["refs"] += len(refs)
            totals["imports"] += len(imports)
            ext_targets = set()
            self_pkg = "/Game/" + f[: -len(p["extension"])]
            for ref in refs:
                self.check(isinstance(ref, dict), f"{rel}: reference entry not object")
                if not isinstance(ref, dict):
                    continue
                kind = ref.get("kind")
                self.check(isinstance(kind, str) and kind, f"{rel}: reference kind missing")
                if isinstance(kind, str):
                    ref_kinds[kind] += 1
                self.check(isinstance(ref.get("target"), str) and ref["target"], f"{rel}: reference target missing")
                self.check(isinstance(ref.get("raw"), str) and ref["raw"], f"{rel}: reference raw missing")
                self.check(isinstance(ref.get("export_index"), int) and 0 <= ref["export_index"] < len(exports), f"{rel}: reference export_index out of range")
                self.check(isinstance(ref.get("export_name"), str) and isinstance(ref.get("property"), str), f"{rel}: reference export_name/property invalid")
                tgt = ref.get("target")
                if isinstance(tgt, str) and tgt.startswith("/Game/") and tgt.lower() != self_pkg.lower():
                    ext_targets.add(tgt)
            for t in ext_targets:
                target_counts[t] += 1
            # DataTables / StringTables / localization summary consistency at package level
            ndt = sum(1 for e in exports if e.get("data_table") is not None)
            if "data_table_rows" in p:
                self.eq(sum(e["data_table"]["row_count"] for e in exports if e.get("data_table") is not None), p["data_table_rows"], f"{rel}: data_table_rows vs exports")
                self.eq(ndt, 1, f"{rel}: DataTable export count")
            else:
                self.eq(ndt, 0, f"{rel}: unexpected DataTable export")
            nst = sum(1 for e in exports if e.get("string_table") is not None)
            if "string_table_keys" in p:
                self.eq(sum(e["string_table"]["key_count"] for e in exports if e.get("string_table") is not None), p["string_table_keys"], f"{rel}: string_table_keys vs exports")
                self.eq(nst, 1, f"{rel}: StringTable export count")
            else:
                self.eq(nst, 0, f"{rel}: unexpected StringTable export")
            if "localization_entries" in p:
                loc = doc.get("localization") or {}
                self.eq(loc.get("entries"), p["localization_entries"], f"{rel}: localization.entries")
                lm = loc_manifest.get(f, {})
                if "languages" in lm and lm["languages"] is not None:
                    self.eq(loc.get("languages"), lm["languages"], f"{rel}: localization.languages")
            else:
                self.check("localization" not in doc, f"{rel}: unexpected localization block")

        self.stats["json_parsed"] = parsed
        self.stats["json_parse_errors"] = parse_errors
        self.eq(parsed, len(expected_hashes), "parsed JSON document count")
        self.eq(totals["exports"], s.get("total_exports"), "JSON-derived total_exports")
        self.eq(totals["top_exports"], s.get("top_level_exports"), "JSON-derived top_level_exports")
        self.eq(totals["properties"], s.get("total_properties"), "JSON-derived total_properties")
        self.eq(totals["refs"], s.get("total_references"), "JSON-derived total_references")
        self.eq(totals["imports"], s.get("total_imports"), "JSON-derived total_imports")
        self.eq(totals["dt_rows"], s.get("data_table_rows_total"), "JSON-derived data_table_rows_total")
        self.eq(len(export_classes), s.get("unique_export_classes"), "JSON-derived unique_export_classes")
        top_expected = dict(sorted(export_classes.items(), key=lambda kv: (-kv[1], kv[0]))[:60])
        self.eq(m.get("top_export_classes"), top_expected, "JSON-derived top_export_classes")
        self.eq(m.get("references", {}).get("by_kind"), dict(sorted(ref_kinds.items(), key=lambda kv: (-kv[1], kv[0]))), "JSON-derived references.by_kind")
        top_ref_expected = [{"target": t, "packages_referencing": c} for t, c in sorted(target_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:30]]
        self.eq(m.get("references", {}).get("top_referenced_packages"), top_ref_expected, "JSON-derived top_referenced_packages")
        self.stats["json_exports"] = totals["exports"]
        self.stats["json_references"] = totals["refs"]
        self.stats["json_imports"] = totals["imports"]

    def report(self) -> dict:
        return {
            "ok": not self.errors,
            "checks": self.checks,
            "errors": self.errors,
            "notes": self.notes,
            "stats": self.stats,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify the a14 cooked-asset JSON export manifest and optional per-package JSON output.")
    parser.add_argument("--manifest", default=None, help="manifest JSON path (default: <repo>/analysis/gameplay/cooked_export_manifest.json)")
    parser.add_argument("--out-root", default=None, help=f"per-package JSON output root (default: {DEFAULT_OUT_ROOT} or $DG_COOKED_JSON_OUT)")
    parser.add_argument("--skip-files", action="store_true", help="verify only the manifest, not output files")
    parser.add_argument("--skip-json-parse", action="store_true", help="verify file sizes/SHA-256 only, do not parse the per-package JSON documents")
    parser.add_argument("--json", action="store_true", help="print a machine-readable verification report instead of text lines")
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[3]
    manifest_path = Path(args.manifest) if args.manifest else repo_root / "analysis" / "gameplay" / "cooked_export_manifest.json"
    default_out = Path(os.environ.get("DG_COOKED_JSON_OUT", DEFAULT_OUT_ROOT))
    out_root = Path(args.out_root) if args.out_root else default_out
    out_root_explicit = args.out_root is not None or "DG_COOKED_JSON_OUT" in os.environ

    v = Verifier(manifest_path, out_root, args.skip_files, args.skip_json_parse, out_root_explicit)
    v.verify()
    report = v.report()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"[verify] manifest {manifest_path}")
        print(f"[verify] manifest bytes={v.stats.get('manifest_bytes')} sha256={v.stats.get('manifest_sha256')}")
        print(
            "[verify] packages={} ok={} failed={} uasset={} umap={} json_bytes={}".format(
                v.stats.get("packages"), v.stats.get("manifest_ok"), v.stats.get("manifest_failed"),
                v.stats.get("manifest_uasset"), v.stats.get("manifest_umap"), v.stats.get("manifest_json_bytes"),
            )
        )
        if "files_checked" in v.stats:
            print(f"[verify] files_checked={v.stats['files_checked']} json_parsed={v.stats.get('json_parsed', 0)} exports={v.stats.get('json_exports')} references={v.stats.get('json_references')} imports={v.stats.get('json_imports')}")
        for n in v.notes:
            print(f"[verify] note: {n}")
        print(f"[verify] checks={v.checks} errors={len(v.errors)}")
        for e in v.errors[:40]:
            print(f"[verify] FAIL: {e}")
        if len(v.errors) > 40:
            print(f"[verify] ... {len(v.errors) - 40} more errors suppressed")
        print("[verify] RESULT: PASS" if not v.errors else "[verify] RESULT: FAIL")
    return 0 if not v.errors else 1


if __name__ == "__main__":
    sys.exit(main())
