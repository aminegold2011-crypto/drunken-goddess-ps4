#!/usr/bin/env python3
"""Mutation tests for the tam04 project verifiers (owner verify_project.py + agent-15 independent).

Copies a golden prepared+overlaid Unity project once, then for each mutation:
  * snapshots the touched files,
  * applies the mutation in place,
  * runs both verifiers as subprocesses,
  * checks the expected check name appears in each verifier's FAIL output,
  * restores the touched files byte-for-byte.

Two informational mutations document gaps in the owner verifier:
  * ghost_orphan_cs_meta: a .cs.meta without a .cs (catches the CI 4fcdb10
    _PrivateImplementationDetails_.cs.meta regression class generically),
  * extra_unlisted_scene: an extra .unity file under Assets/Scenes not listed
    in EditorBuildSettings.asset.
The owner verifier is expected to miss those two; the independent verifier
must catch them.

Usage:
  mutation_test_verifiers.py --golden DIR --overlay DIR
      --owner-verifier verify_project.py --independent-verifier verify_tam04_independent.py
      [--baseline-orphan-massage-room FILE] [--work DIR] [--json-out FILE]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time


def sha_tree(root):
    out = {}
    for top in ("Assets", "Packages", "ProjectSettings"):
        base = os.path.join(root, top)
        for cur, dirs, files in os.walk(base):
            dirs.sort()
            for name in sorted(files):
                path = os.path.join(cur, name)
                rel = os.path.relpath(path, root).replace(os.sep, "/")
                with open(path, "rb") as handle:
                    out[rel] = hashlib.sha256(handle.read()).hexdigest()
    return out


class MutationContext:
    def __init__(self, project, overlay, owner_verifier, independent_verifier):
        self.project = project
        self.overlay = overlay
        self.owner_verifier = owner_verifier
        self.independent_verifier = independent_verifier

    def p(self, rel):
        return os.path.join(self.project, *rel.split("/"))

    def read(self, rel):
        with open(self.p(rel), "rb") as handle:
            return handle.read()

    def write(self, rel, data):
        path = self.p(rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)

    def replace_once(self, rel, old, new):
        data = self.read(rel)
        if isinstance(old, str):
            old = old.encode("utf-8")
        if isinstance(new, str):
            new = new.encode("utf-8")
        count = data.count(old)
        if count != 1:
            raise RuntimeError("mutation pattern count %d != 1 in %s" % (count, rel))
        self.write(rel, data.replace(old, new, 1))

    def run_verifier(self, script, style, with_overlay=True):
        if style == "owner":
            cmd = [sys.executable, script, self.project]
            if with_overlay:
                cmd += ["--overlay", self.overlay]
        else:
            cmd = [sys.executable, script, "--project", self.project]
            if with_overlay:
                cmd += ["--overlay", self.overlay]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def apply_cases(ctx, baseline_massage_room):
    """Return list of dicts: name, kind, owner_expected (substring or None if expected miss),
    indep_expected, setup(ctx) -> list of touched rel paths, cleanup optional."""
    cases = []

    def add(name, setup, owner_expected, indep_expected, expect_owner=True, expect_indep=True):
        cases.append({
            "name": name, "setup": setup,
            "owner_expected": owner_expected, "indep_expected": indep_expected,
            "expect_owner": expect_owner, "expect_indep": expect_indep,
        })

    ps = "ProjectSettings/ProjectSettings.asset"
    add("settings.orientation_portrait_enabled",
        lambda c: c.replace_once(ps, "  allowedAutorotateToPortrait: 0\n", "  allowedAutorotateToPortrait: 1\n"),
        "settings.allowedAutorotateToPortrait", "settings.allowedAutorotateToPortrait")
    add("settings.bundle_id_wrong",
        lambda c: c.replace_once(ps, "  applicationIdentifier:\n    iPhone: com.warumiyo.tamingmassageparlor\n",
                                 "  applicationIdentifier:\n    iPhone: com.evil.wrong\n"),
        "settings.iOS.applicationIdentifier_iPhone", "settings.applicationIdentifier.iPhone")
    add("settings.min_ios_wrong",
        lambda c: c.replace_once(ps, "  iOSTargetOSVersionString: 15.0\n", "  iOSTargetOSVersionString: 12.0\n"),
        "settings.iOSTargetOSVersionString", "settings.iOSTargetOSVersionString")
    add("settings.ios_sdk_simulator",
        lambda c: c.replace_once(ps, "  iPhoneSdkVersion: 988\n", "  iPhoneSdkVersion: 989\n"),
        "settings.iPhoneSdkVersion", "settings.iPhoneSdkVersion")
    add("settings.scripting_backend_mono",
        lambda c: c.replace_once(ps, "  scriptingBackend:\n    iPhone: 1\n", "  scriptingBackend:\n    iPhone: 0\n"),
        "settings.iOS.scriptingBackend_iPhone", "settings.scriptingBackend.iPhone")
    add("settings.api_compat_wrong",
        lambda c: c.replace_once(ps, "  apiCompatibilityLevelPerPlatform:\n    iPhone: 3\n",
                                 "  apiCompatibilityLevelPerPlatform:\n    iPhone: 2\n"),
        "settings.iOS.apiCompatibilityLevelPerPlatform_iPhone", "settings.apiCompatibilityLevelPerPlatform.iPhone")
    add("settings.color_space_linear",
        lambda c: c.replace_once(ps, "  m_ActiveColorSpace: 0\n", "  m_ActiveColorSpace: 1\n"),
        "settings.m_ActiveColorSpace", "settings.m_ActiveColorSpace")
    add("settings.orientation_upside_down",
        lambda c: c.replace_once(ps, "  allowedAutorotateToPortraitUpsideDown: 0\n",
                                 "  allowedAutorotateToPortraitUpsideDown: 1\n"),
        "settings.allowedAutorotateToPortraitUpsideDown", "settings.allowedAutorotateToPortraitUpsideDown")

    def drop_module(c):
        rel = "Packages/manifest.json"
        obj = json.loads(c.read(rel).decode("utf-8"))
        obj["dependencies"].pop("com.unity.modules.video")
        c.write(rel, (json.dumps(obj, indent=2, sort_keys=True)).encode("utf-8"))
    add("manifest.missing_module", drop_module,
        "manifest.module_count", "manifest.exact_module_set")

    def add_ugui(c):
        rel = "Packages/manifest.json"
        obj = json.loads(c.read(rel).decode("utf-8"))
        obj["dependencies"]["com.unity.ugui"] = "2.0.0"
        c.write(rel, (json.dumps(obj, indent=2, sort_keys=True)).encode("utf-8"))
    add("manifest.colliding_ugui_package", add_ugui,
        "manifest.only_builtin_modules", "manifest.no_non_module_packages")

    add("plugin.any_disabled",
        lambda c: c.replace_once("Assets/Plugins/DOTween.dll.meta", "    Any:\n      enabled: 1\n",
                                 "    Any:\n      enabled: 0\n"),
        "plugins.any_enabled", "plugins.any_enabled")
    add("plugin.editor_disabled",
        lambda c: c.replace_once("Assets/Plugins/UnityEngine.UI.dll.meta", "    Editor:\n      enabled: 1\n",
                                 "    Editor:\n      enabled: 0\n"),
        "plugins.editor_enabled", "plugins.editor_enabled")
    add("plugin.guid_corrupt",
        lambda c: c.replace_once("Assets/Plugins/DOTween.dll.meta", "guid: 9684ab7ac98f2cc8be57bb5146ddf8ea",
                                 "guid: 00000000000000000000000000000001"),
        "plugins.guid_formula", "plugins.guid_formula_md5_assembly")

    add("scripts.remove_generated_cs_meta",
        lambda c: os.remove(c.p("Assets/Scripts/Assembly-CSharp/ArinTolerance.cs.meta")),
        "scripts.all_have_meta", "scripts.all_cs_have_meta")
    add("scripts.guid_corrupt",
        lambda c: _replace_guid(c, "Assets/Scripts/Assembly-CSharp/ArinTolerance.cs.meta"),
        "scripts.meta_guid_formula", "scripts.meta_guid_formula_assembly_namespace_type")

    def dup_guid(c):
        rel = "Assets/Scripts/Assembly-CSharp/ArinTolerance.cs.meta"
        other = c.read("Assets/Scripts/Assembly-CSharp/CustomerSlot.cs.meta").decode("utf-8")
        og = re.search(r"(?m)^guid: ([0-9a-f]{32})$", other).group(1)
        text = c.read(rel).decode("utf-8")
        text = re.sub(r"(?m)^guid: [0-9a-f]{32}$", "guid: " + og, text, count=1)
        c.write(rel, text.encode("utf-8"))
    add("metas.duplicate_guid", dup_guid,
        "metas.no_duplicate_guid", "metas.no_duplicate_guid")

    def scene_scriptless(c):
        rel = "Assets/Scenes/OpeningTitle.unity"
        data = c.read(rel)
        m = re.search(rb"(?m)^  m_Script: \{fileID: [^\n]+\}\n", data)
        if not m:
            raise RuntimeError("no m_Script line in " + rel)
        c.write(rel, data[:m.start()] + b"  m_Script: {fileID: 0}\n" + data[m.end():])
    add("scene.scriptless_monobehaviour", scene_scriptless,
        "scenes.no_scriptless_monobehaviours", "scenes.no_scriptless_monobehaviours")

    def scene_dangling(c):
        rel = "Assets/Scenes/OpeningTitle.unity"
        data = c.read(rel)
        m = re.search(rb"\{fileID: [1-9]\d*\}", data)
        if not m:
            raise RuntimeError("no positive local ref in " + rel)
        c.write(rel, data[:m.start()] + b"{fileID: 987654321}" + data[m.end():])
    add("scene.dangling_local_fileid", scene_dangling,
        "scenes.no_dangling_local_fileids", "scenes.no_dangling_local_fileids")

    def scene_unresolved_guid(c):
        rel = "Assets/Scenes/OpeningTitle.unity"
        data = c.read(rel)
        old = b"guid: d3e719b59ab71ba3f6b398058c866280"
        if old not in data:
            raise RuntimeError("target guid missing")
        c.write(rel, data.replace(old, b"guid: 0123456789abcdef0123456789abcdef"))
    add("scene.unresolved_guid", scene_unresolved_guid,
        "scenes.no_unresolved_guids", "scenes.no_unresolved_guids")

    add("buildlist.stale_scene_guid",
        lambda c: c.replace_once("ProjectSettings/EditorBuildSettings.asset",
                                 "guid: 81866990987eef34983fafeec4bb09c9",
                                 "guid: 0123456789abcdef0123456789abcdef"),
        "scenes.build_list_guid_matches_meta", "buildList.guid_matches_meta")
    add("buildlist.missing_scene",
        lambda c: c.replace_once("ProjectSettings/EditorBuildSettings.asset",
                                 "  - enabled: 1\n    path: Assets/Scenes/DateSkip.unity\n    guid: 53fa2c47ff45a4c43afb37dc1253a539\n", ""),
        "scenes.build_list_paths_order", "buildList.exact_paths_order")
    add("projectversion.missing_revision",
        lambda c: c.replace_once("ProjectSettings/ProjectVersion.txt",
                                 "m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)\n", ""),
        "projectVersion.lines", "projectVersion.exact_lines")

    def massage_restore(c):
        if not baseline_massage_room or not os.path.isfile(baseline_massage_room):
            raise RuntimeError("missing baseline MassageRoom.unity for mutation")
        c.write("Assets/Scenes/MassageRoom.unity", open(baseline_massage_room, "rb").read())
    add("massageroom.restore_pristine_with_5_orphans", massage_restore,
        "massageRoom.orphan_doc_removed.1108", "massageRoom.orphan_doc_absent.1108")

    add("overlay.project_file_bytes_differ",
        lambda c: c.write("ProjectSettings/ProjectVersion.txt",
                          c.read("ProjectSettings/ProjectVersion.txt") + b"\n"),
        "overlay.bytes_match_project", "overlay.all_files_copied_identical_to_project")

    # Informational gaps: owner verifier expected to miss, independent verifier catches.
    def ghost_meta(c):
        c.write("Assets/Scripts/Assembly-CSharp/GhostOrphan.cs.meta",
                ("fileFormatVersion: 2\nguid: fedcba9876543210fedcba9876543210\n"
                 "timeCreated: 1798640797\nlicenseType: Free\nMonoImporter:\n"
                 "  serializedVersion: 2\n  externalObjects: {}\n  defaultReferences: []\n"
                 "  executionOrder: 0\n  icon: {fileID: 0}\n  userData:\n"
                 "  assetBundleName:\n  assetBundleVariant:\n").encode("utf-8"))
    add("gap.ghost_orphan_cs_meta", ghost_meta,
        None, "scripts.no_orphan_cs_meta", expect_owner=False, expect_indep=True)

    def extra_scene(c):
        c.write("Assets/Scenes/ExtraUnlisted.unity",
                c.read("Assets/Scenes/OpeningTitle.unity"))
        c.write("Assets/Scenes/ExtraUnlisted.unity.meta",
                ("fileFormatVersion: 2\nguid: abcdefabcdefabcdefabcdefabcdefab\n"
                 "DefaultImporter:\n  externalObjects: {}\n  userData: \n"
                 "  assetBundleName: \n  assetBundleVariant: \n").encode("utf-8"))
    add("gap.extra_unlisted_scene", extra_scene,
        None, "buildList.all_unity_files_listed", expect_owner=False, expect_indep=True)

    return cases


def _replace_guid(c, rel):
    text = c.read(rel).decode("utf-8")
    text = re.sub(r"(?m)^guid: [0-9a-f]{32}$", "guid: 00000000000000000000000000000002", text, count=1)
    c.write(rel, text.encode("utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True)
    ap.add_argument("--overlay", required=True)
    ap.add_argument("--owner-verifier", required=True)
    ap.add_argument("--independent-verifier", required=True)
    ap.add_argument("--baseline-orphan-massage-room", default=None)
    ap.add_argument("--work", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    golden = os.path.abspath(args.golden)
    work = os.path.abspath(args.work or (golden + "-mutations"))
    if os.path.isdir(work):
        shutil.rmtree(work)
    t0 = time.time()
    shutil.copytree(golden, work)
    print("copied golden project -> %s (%.1fs)" % (work, time.time() - t0))
    digest_before = sha_tree(work)
    ctx = MutationContext(work, os.path.abspath(args.overlay),
                          os.path.abspath(args.owner_verifier),
                          os.path.abspath(args.independent_verifier))

    baseline_mr = args.baseline_orphan_massage_room
    cases = apply_cases(ctx, baseline_mr)
    results = []
    snapshot = {}
    # Snapshot every file that any case may touch, plus the golden versions of paths created/deleted.
    touch_rels = set()
    for c in cases:
        # We snapshot lazily: record current full digest of touched paths before each case by reading all files
        # on restore from a persistent backup map keyed by rel.
        pass
    known_backup = {}

    def backup(rel):
        if rel not in known_backup:
            path = os.path.join(work, *rel.split("/"))
            known_backup[rel] = open(path, "rb").read() if os.path.isfile(path) else None

    # Pre-populate backups for all paths referenced in mutations.
    for rel in (
        "ProjectSettings/ProjectSettings.asset", "Packages/manifest.json",
        "Assets/Plugins/DOTween.dll.meta", "Assets/Plugins/UnityEngine.UI.dll.meta",
        "Assets/Scripts/Assembly-CSharp/ArinTolerance.cs.meta",
        "Assets/Scripts/Assembly-CSharp/CustomerSlot.cs.meta",
        "Assets/Scenes/OpeningTitle.unity", "Assets/Scenes/MassageRoom.unity",
        "ProjectSettings/EditorBuildSettings.asset", "ProjectSettings/ProjectVersion.txt",
        "Assets/Scripts/Assembly-CSharp/GhostOrphan.cs.meta",
        "Assets/Scenes/ExtraUnlisted.unity", "Assets/Scenes/ExtraUnlisted.unity.meta",
    ):
        backup(rel)

    def restore():
        # Ensure no leftovers from prior case and exact golden bytes for all backed-up paths.
        for rel, data in known_backup.items():
            path = os.path.join(work, *rel.split("/"))
            if data is None:
                if os.path.exists(path):
                    os.remove(path)
            else:
                if (not os.path.isfile(path)) or open(path, "rb").read() != data:
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "wb") as h:
                        h.write(data)

    restore()
    for case in cases:
        restore()
        error = None
        try:
            case["setup"](ctx)
        except Exception as exc:  # noqa
            error = repr(exc)
        owner_rc, owner_out = ctx.run_verifier(ctx.owner_verifier, "owner")
        indep_rc, indep_out = ctx.run_verifier(ctx.independent_verifier, "independent")
        def detected(rc, out, expected):
            # For expected=None (documented owner gap) "detected" simply means the verifier failed.
            if expected is None:
                return rc != 0
            return rc != 0 and expected in out
        owner_detected = detected(owner_rc, owner_out, case["owner_expected"])
        indep_detected = detected(indep_rc, indep_out, case["indep_expected"])
        if case["owner_expected"] is None:
            owner_pass = not owner_detected
        else:
            owner_pass = (owner_detected == case["expect_owner"])
        indep_pass = (indep_detected == case["expect_indep"])
        result = {
            "mutation": case["name"], "error": error,
            "owner_expected": case["owner_expected"], "owner_rc": owner_rc,
            "owner_detected": owner_detected, "owner_expectation_met": bool(owner_pass),
            "indep_expected": case["indep_expected"], "indep_rc": indep_rc,
            "indep_detected": indep_detected, "indep_expectation_met": bool(indep_pass),
            "owner_first_fail": next((l for l in owner_out.splitlines() if l.startswith("FAIL:")), ""),
            "indep_first_fail": next((l for l in indep_out.splitlines() if l.startswith("FAIL:")), ""),
        }
        results.append(result)
        print("%-46s owner=%-5s(%s) indep=%-5s(%s)%s" % (
            case["name"], owner_detected, "ok" if owner_pass else "UNEXPECTED",
            indep_detected, "ok" if indep_pass else "UNEXPECTED",
            (" ERROR=" + error) if error else ""))
    restore()
    digest_after = sha_tree(work)
    restored_ok = digest_before == digest_after
    owner_all_ok = all(r["owner_expectation_met"] for r in results)
    indep_all_ok = all(r["indep_expectation_met"] for r in results)
    owner_missed = [r["mutation"] for r in results if r["owner_expected"] is None and not r["owner_detected"]]
    summary = {
        "golden": golden, "overlay": ctx.overlay, "work": work,
        "cases": len(results), "owner_all_expected": owner_all_ok,
        "indep_all_expected": indep_all_ok, "restored_tree_digest_equal": restored_ok,
        "golden_tree_digest_equal_after_restore": digest_before == digest_after,
        "owner_informational_misses": owner_missed,
        "owner_misses_expected_for_standard_cases": [
            r["mutation"] for r in results if r["owner_expected"] is not None and not r["owner_detected"]
        ],
        "indep_misses": [r["mutation"] for r in results if not r["indep_detected"]],
        "results": results,
    }
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print("mutation suite: cases=%d owner_all_expected=%s indep_all_expected=%s restored_ok=%s" % (
        len(results), owner_all_ok, indep_all_ok, restored_ok))
    print("owner expected misses (documented gaps): %r" % (owner_missed,))
    return 0 if (owner_all_ok and indep_all_ok and restored_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
