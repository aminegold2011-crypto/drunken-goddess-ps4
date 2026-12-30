#!/usr/bin/env python3
"""Unit + negative-control tests for verify_v21_provenance.py (agent-16, p93).

Builds small synthetic release fixtures in a temp dir (never touches real PKG
payloads) and asserts the provenance verifier passes a well-formed v2.1-shaped
release and fails closed on every v2.0 / stale-ELF / missing-extra mutation.

Run:  python tools/ps4/p93/agent16/test_verify_v21_provenance.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("verify_v21_provenance", HERE / "verify_v21_provenance.py")
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

PKG_NAME = MOD.PKG_NAME
PKG_MAGIC_BYTES = bytes.fromhex(MOD.PKG_MAGIC)
PREPARED_SHA = hashlib.sha256(b"prepared-movies-manifest-fixture").hexdigest()
PREPARED_BYTES = 37
FINAL_ELF_SHA = "1" * 64
FINAL_ELF_BYTES = 5000000
SHADER_FILES = [
    "clear.frag.sb",
    "dg_2d.frag.sb",
    "dg_2d.vert.sb",
    "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb",
    "tri_static.frag.sb",
    "tri_static.vert.sb",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_shader_manifest(path: Path) -> list[dict]:
    shaders = []
    for i, name in enumerate(SHADER_FILES):
        size = 200 + i
        digest = hashlib.sha256(f"shader-{name}".encode()).hexdigest()
        shaders.append({"file": name, "size": size, "sha256": digest})
    path.write_text(
        json.dumps({"schema": 1, "target": "base", "gnm_target_mode": 1, "shaders": shaders}, indent=1),
        encoding="utf-8",
    )
    return [{"path": f"assets/shaders/{s['file']}", "bytes": s["size"], "sha256": s["sha256"], "kind": "shader"} for s in shaders]


def make_release(root: Path, *, elf_sha: str = FINAL_ELF_SHA, elf_bytes: int = FINAL_ELF_BYTES, render_gnm: str = "ON", shader_extras: list[dict] | None = None, include_prepared: bool = True, reference_label: str = MOD.DEFAULT_REFERENCE_LABEL, staged_inner: int = 108, extract_checked: int = 108, tamper_part_manifest: bool = False, omit_manifest_sum: bool = False, bad_sum: bool = False) -> dict:
    """Create a synthetic but structurally complete split release under root."""
    root.mkdir(parents=True, exist_ok=True)
    shader_manifest_path = root / "shader-manifest.json"
    if shader_extras is None:
        shader_extras = make_shader_manifest(shader_manifest_path)
    else:
        make_shader_manifest(shader_manifest_path)

    joined = PKG_MAGIC_BYTES + bytes((i * 7) % 251 for i in range(400))
    joined_sha = sha256_bytes(joined)
    joined_bytes = len(joined)
    part_a = joined[:180]
    part_b = joined[180:]
    part_a_name = f"{PKG_NAME}.part-aa"
    part_b_name = f"{PKG_NAME}.part-ab"
    (root / part_a_name).write_bytes(part_a)
    (root / part_b_name).write_bytes(part_b)

    extras = list(shader_extras)
    if include_prepared:
        extras.append(
            {"path": MOD.EXPECTED_PREPARED_PATH, "bytes": PREPARED_BYTES, "sha256": PREPARED_SHA, "kind": "prepared-movies-manifest"}
        )
    extra_bytes = sum(e["bytes"] for e in extras)

    inner_files = [{"path": f"uroot/assets/file_{i:03d}.bin", "bytes": i + 1} for i in range(staged_inner)]
    staged_files = [
        {"path": "sce_sys/param.sfo", "bytes": 10},
        {"path": "sce_sys/icon0.png", "bytes": 20},
        *inner_files,
    ]

    report = {
        "schema": "dg.ps4-package-report/1",
        "mode": "full",
        "dry_run": False,
        "status": "ok",
        "extra_asset_file_count": len(extras),
        "extra_asset_total_bytes": extra_bytes,
        "app": {
            "elf": {"sha256": elf_sha, "bytes": elf_bytes, "magic": MOD.ELF_MAGIC},
            "eboot": {"sha256": "e" * 64, "bytes": 123456, "magic": MOD.FSELF_MAGIC},
            "fself": "created-from-elf",
        },
        "package": {
            "name": PKG_NAME,
            "bytes": joined_bytes,
            "sha256": joined_sha,
            "magic": MOD.PKG_MAGIC,
            "pkg_validate": {"exit_code": 0, "fail_checks": 0, "ok_checks": 28},
        },
        "validation": {
            "pkg_extract": {
                "exit_code": 0,
                "checked_files": extract_checked,
                "matched_files": extract_checked,
                "mismatches": [],
            }
        },
        "staging": {
            "file_count": len(staged_files),
            "asset_file_count": 96,
            "extra_asset_file_count": len(extras),
            "extra_asset_total_bytes": extra_bytes,
            "files": staged_files,
            "extras": extras,
        },
        "bundle": {
            "reference": {
                "reference_verified": True,
                "reference_kind": "versioned-reference-json",
                "reference_label": reference_label,
                "allow_nonreference": False,
            },
            "counts": {"packs": 10, "entries": 2681, "loose_entries": 85},
            "totals": {
                "pack_bytes": 2444803422,
                "loose_bytes": 118386369,
                "total_bytes": 2563189791,
            },
            "manifest": {
                "sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
                "bytes": 1131680,
                "build_id": "game-bundle-v2",
            },
            "lock": {"complete": True},
        },
    }
    (root / "package-report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

    manifest = {
        "schema": "dg.ps4-release-split/1",
        "package": {"name": PKG_NAME, "bytes": joined_bytes, "sha256": joined_sha, "magic": MOD.PKG_MAGIC},
        "split": {"chunk_bytes": MOD.CHUNK_BYTES, "max_part_bytes": 180, "part_count": 2},
        "parts": [
            {"name": part_a_name, "bytes": len(part_a), "sha256": sha256_bytes(part_a)},
            {"name": part_b_name, "bytes": len(part_b), "sha256": sha256_bytes(part_b)},
        ],
        "files": [],
    }
    if tamper_part_manifest:
        manifest["parts"][0]["sha256"] = "0" * 64
    (root / "release-manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    eboot_sha = "e" * 64
    bi = {
        "elf_sha256": elf_sha,
        "elf_bytes": str(elf_bytes),
        "pkg_sha256": joined_sha,
        "pkg_bytes": str(joined_bytes),
        "eboot_sha256": eboot_sha,
        "eboot_bytes": "123456",
        "packaging": "ok",
        "package_mode": "full",
        "package_dry_run": "0",
        "split_release": "1",
        "split_chunk_bytes": str(MOD.CHUNK_BYTES),
        "bundle_reference_verified": "true",
        "bundle_reference_label": reference_label,
        "render_ps4_gnm": render_gnm,
        "pkg_extract_checked_files": str(extract_checked),
        "pkg_extract_matched_files": str(extract_checked),
    }
    (root / "build-info.txt").write_text("".join(f"{k}={v}\n" for k, v in bi.items()), encoding="utf-8")
    (root / "reproduce.sh").write_text("#!/usr/bin/env bash\necho fixture\n", encoding="utf-8")

    sums = {}
    for name in [part_a_name, part_b_name, "package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json"]:
        if omit_manifest_sum and name == "release-manifest.json":
            continue
        digest = sha256_bytes((root / name).read_bytes())
        if bad_sum and name == "package-report.json":
            digest = "f" * 64
        sums[name] = digest
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in sums.items()), encoding="utf-8"
    )
    return {
        "root": root,
        "joined_sha": joined_sha,
        "joined_bytes": joined_bytes,
        "shader_manifest": shader_manifest_path,
        "shader_extras": shader_extras,
    }


def failed_names(checks: list[dict]) -> set[str]:
    return {c["name"] for c in checks if not c["ok"]}


class ProvenanceVerifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="p93-a16-")
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_joined(self, fixture: dict, **kwargs):
        joined = fixture["root"] / "_joined.pkg"
        joined.write_bytes(PKG_MAGIC_BYTES + bytes((i * 7) % 251 for i in range(400)))
        opts = {
            "expected_elf_sha256": FINAL_ELF_SHA,
            "expected_elf_bytes": FINAL_ELF_BYTES,
            "shader_manifest_path": fixture["shader_manifest"],
            "require_render_gnm_on": True,
        }
        opts.update(kwargs)
        return MOD.verify_release_metadata(fixture["root"], joined, **opts)

    def test_well_formed_v21_fixture_passes(self) -> None:
        fixture = make_release(self.tmp / "good")
        checks, summary = self._run_joined(fixture, prepared_manifest_path=None)
        self.assertEqual(failed_names(checks), set())
        self.assertEqual(summary["elf"]["sha256"], FINAL_ELF_SHA)
        self.assertEqual(len(summary["extras"]), 8)
        self.assertEqual(summary["render_ps4_gnm"], "ON")

    def test_old_p21_elf_fails_closed(self) -> None:
        old = MOD.OLD_P21_ELF_SHA256
        fixture = make_release(self.tmp / "old", elf_sha=old)
        checks, _ = self._run_joined(fixture, expected_elf_sha256=old)
        failed = failed_names(checks)
        self.assertIn("report.app.elf_not_old_p21", failed)
        self.assertIn("build_info.elf_not_old_p21", failed)

    def test_expected_final_elf_mismatch_fails(self) -> None:
        fixture = make_release(self.tmp / "mismatch")
        checks, _ = self._run_joined(fixture, expected_elf_sha256="2" * 64)
        failed = failed_names(checks)
        self.assertIn("report.app.elf_sha256.final", failed)
        self.assertIn("build_info.elf_sha256.final", failed)

    def test_v20_five_shader_layout_fails(self) -> None:
        fixture = make_release(self.tmp / "v20shape")
        # Drop dg_scene3d shaders + prepared manifest -> v2.0-like 5 shader / 6 extra layout
        shader_manifest = json.loads(fixture["shader_manifest"].read_text(encoding="utf-8"))
        shader_manifest["shaders"] = [s for s in shader_manifest["shaders"] if "dg_scene3d" not in s["file"]]
        fixture["shader_manifest"].write_text(json.dumps(shader_manifest), encoding="utf-8")
        old_extras = [e for e in fixture["shader_extras"] if "dg_scene3d" not in e["path"]]
        fixture2 = make_release(self.tmp / "v20shape2", shader_extras=old_extras, include_prepared=True)
        # Shader manifest in fixture2 still pins 7 shaders; mutate to 5 like v2.0.
        sm = json.loads(fixture2["shader_manifest"].read_text(encoding="utf-8"))
        sm["shaders"] = [s for s in sm["shaders"] if "dg_scene3d" not in s["file"]]
        fixture2["shader_manifest"].write_text(json.dumps(sm), encoding="utf-8")
        checks, _ = self._run_joined(fixture2)
        failed = failed_names(checks)
        self.assertIn("report.extras.count", failed)
        self.assertIn("shader_manifest.pins_extras", failed)

    def test_missing_prepared_manifest_fails(self) -> None:
        fixture = make_release(self.tmp / "noprepared", include_prepared=False)
        checks, _ = self._run_joined(fixture)
        self.assertIn("report.extras.count", failed_names(checks))

    def test_render_gnm_off_fails_when_required(self) -> None:
        fixture = make_release(self.tmp / "gnmoff", render_gnm="OFF")
        checks, _ = self._run_joined(fixture)
        self.assertIn("build_info.render_ps4_gnm_on", failed_names(checks))
        checks2, _ = self._run_joined(fixture, require_render_gnm_on=False)
        self.assertNotIn("build_info.render_ps4_gnm_on", failed_names(checks2))

    def test_wrong_elf_bytes_fails(self) -> None:
        fixture = make_release(self.tmp / "bytes", elf_bytes=FINAL_ELF_BYTES - 1)
        checks, _ = self._run_joined(fixture)
        failed = failed_names(checks)
        self.assertIn("report.app.elf_bytes.final", failed)
        self.assertIn("build_info.elf_bytes.final", failed)

    def test_tampered_part_hash_fails(self) -> None:
        fixture = make_release(self.tmp / "part", tamper_part_manifest=True)
        checks, _ = self._run_joined(fixture)
        self.assertIn("manifest.parts.match_files", failed_names(checks))

    def test_missing_or_bad_sha256sums_fail(self) -> None:
        f1 = make_release(self.tmp / "nomanifestsum", omit_manifest_sum=True)
        checks1, _ = self._run_joined(f1)
        self.assertIn("sums.coverage", failed_names(checks1))
        f2 = make_release(self.tmp / "badsum", bad_sum=True)
        checks2, _ = self._run_joined(f2)
        self.assertIn("sums.hashes", failed_names(checks2))

    def test_extract_count_mismatch_fails(self) -> None:
        fixture = make_release(self.tmp / "extract", staged_inner=108, extract_checked=107)
        checks, _ = self._run_joined(fixture)
        self.assertIn("report.pkg_extract", failed_names(checks))

    def test_wrong_bundle_reference_label_fails(self) -> None:
        fixture = make_release(self.tmp / "label", reference_label="bundle-uniform720-v1")
        checks, _ = self._run_joined(fixture)
        self.assertIn("report.bundle.reference", failed_names(checks))

    def test_shader_manifest_hash_mismatch_fails(self) -> None:
        fixture = make_release(self.tmp / "shadermismatch")
        sm = json.loads(fixture["shader_manifest"].read_text(encoding="utf-8"))
        sm["shaders"][0]["sha256"] = "9" * 64
        fixture["shader_manifest"].write_text(json.dumps(sm), encoding="utf-8")
        checks, _ = self._run_joined(fixture)
        self.assertIn("shader_manifest.pins_extras", failed_names(checks))

    def test_cli_rejects_bad_expected_elf_hash(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = MOD.main(
                [
                    "--expected-elf-sha256",
                    "not-a-hash",
                    "--expected-elf-bytes",
                    "123",
                    "--work-dir",
                    str(self.tmp / "cli"),
                ]
            )
        self.assertEqual(rc, 1)
        self.assertIn("sha256 hex digest", err.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
