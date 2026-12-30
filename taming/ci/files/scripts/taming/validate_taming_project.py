#!/usr/bin/env python3
"""Fast pre-import validation of the prepared + overlaid Taming Unity project.

Usage: validate_taming_project.py <UnityProject-dir> [--json-out report.json] [--strict]

Exit code 0 = no hard blockers, 1 = hard blockers (or any warning with --strict).
The check is intentionally independent of the Unity Editor so it can run on any
agent/runner and fail a CI job in seconds before the Unity licence is consumed.

Hard blockers are markers of broken IL recovery that cannot compile as C#:
  /*Error ... */, "Error near IL_...", "Stack underflow", or "void x = ...".
Everything else (Dummy stubs, zero-byte scripts, missing .cs.meta, dummy shaders)
is reported as a warning; --strict turns warnings into failures.
"""
import argparse
import json
import os
import re
import sys

EXPECTED_UNITY_VERSION = "6000.0.85f1"
EXPECTED_SCENES = (
    "Assets/Scenes/OpeningTitle.unity",
    "Assets/Scenes/StartMenu.unity",
    "Assets/Scenes/Opening.unity",
    "Assets/Scenes/Lobby.unity",
    "Assets/Scenes/MassageRoom.unity",
    "Assets/Scenes/Reception.unity",
    "Assets/Scenes/DateSkip.unity",
    "Assets/LockerMiniGame/Scenes/LockerMiniGame.unity",
    "Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity",
)
DROPPED_FILES = (
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
)
HARD_MARKER = re.compile(r"/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=", re.MULTILINE)
EDITOR_DISABLED = re.compile(r"\r?\n    Editor:\r?\n      enabled: 0\r?\n")


def _walk_files(base, suffix):
    out = []
    if not os.path.isdir(base):
        return out
    for root, dirs, files in os.walk(base):
        dirs.sort()
        for name in sorted(files):
            if name.endswith(suffix):
                out.append(os.path.join(root, name))
    return out


def validate_project(project):
    project = os.path.abspath(project)
    errors = []
    warnings = []
    details = {}

    def error(msg):
        errors.append(msg)

    def warn(msg):
        warnings.append(msg)

    def rel(path):
        return os.path.relpath(path, project).replace(os.sep, "/")

    if not os.path.isdir(project):
        return {
            "project": os.path.basename(project),
            "errors": ["project directory missing: " + project],
            "warnings": [],
            "counts": {},
        }

    version_path = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    version = None
    if not os.path.isfile(version_path):
        error("ProjectSettings/ProjectVersion.txt missing")
    else:
        with open(version_path, encoding="utf-8", errors="replace") as handle:
            m = re.search(r"m_EditorVersion:\s*(\S+)", handle.read())
        version = m.group(1) if m else None
        if version != EXPECTED_UNITY_VERSION:
            error("Unity version %r != %r" % (version, EXPECTED_UNITY_VERSION))

    for required in ("Assets", "ProjectSettings", "Packages/manifest.json", "Assets/Editor/iOSBuild.cs"):
        if not os.path.exists(os.path.join(project, *required.split("/"))):
            error("missing project path: " + required)

    manifest_path = os.path.join(project, "Packages", "manifest.json")
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, encoding="utf-8", errors="replace") as handle:
                manifest = json.loads(handle.read())
            deps = manifest.get("dependencies", {}) if isinstance(manifest, dict) else {}
            details["manifest_dependencies"] = len(deps)
            if not isinstance(deps, dict) or not deps:
                error("Packages/manifest.json has no dependencies object")
        except Exception as exc:
            error("Packages/manifest.json is not valid JSON: %s" % exc)

    # EditorBuildSettings scene list + files + metas.
    settings_path = os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset")
    scenes = []
    if not os.path.isfile(settings_path):
        error("ProjectSettings/EditorBuildSettings.asset missing")
    else:
        with open(settings_path, encoding="utf-8", errors="replace") as handle:
            settings = handle.read()
        scenes = [p.strip() for p in re.findall(r"path: (Assets/[^\r\n]+\.unity)", settings)]
        if tuple(scenes) != EXPECTED_SCENES:
            error("EditorBuildSettings scenes mismatch: %r" % (scenes,))
        for scene in scenes:
            full = os.path.join(project, *scene.split("/"))
            if not os.path.isfile(full):
                error("build scene missing: " + scene)
            if not os.path.isfile(full + ".meta"):
                error("build scene meta missing: " + scene + ".meta")
    details["scenes"] = scenes

    # Duplicate exported files dropped by prepare_project.py.
    for item in DROPPED_FILES:
        if os.path.exists(os.path.join(project, *item.split("/"))):
            error("duplicate exported file must be dropped: " + item)

    # Plugin metas + DLL count.
    plugins = os.path.join(project, "Assets", "Plugins")
    dlls = []
    disabled = []
    metas = []
    if os.path.isdir(plugins):
        for name in sorted(os.listdir(plugins)):
            path = os.path.join(plugins, name)
            if name.endswith(".dll") and os.path.isfile(path):
                dlls.append(name)
            if name.endswith(".dll.meta") and os.path.isfile(path):
                metas.append(name)
                with open(path, encoding="utf-8", errors="replace", newline="") as handle:
                    text = handle.read()
                if EDITOR_DISABLED.search(text):
                    disabled.append("Assets/Plugins/" + name)
    else:
        error("Assets/Plugins directory missing")
    if len(dlls) < 20:
        error("too few plugin DLLs: %d" % len(dlls))
    if disabled:
        error("plugin metas still Editor-disabled: %s" % ", ".join(disabled[:10]))
    details["plugin_dlls"] = len(dlls)
    details["plugin_metas"] = len(metas)

    # C# scan: hard compile blockers vs. quality warnings.
    scripts_cs = _walk_files(os.path.join(project, "Assets", "Scripts"), ".cs")
    all_cs = _walk_files(os.path.join(project, "Assets"), ".cs")
    firstpass_cs = [p for p in all_cs if "Assembly-CSharp-firstpass" in rel(p).split("/")]
    hard_markers = []
    marker_lines = {}
    zero_byte = []
    dummy_files = []
    missing_meta = []
    hard_marker_occurrences = 0
    for path in all_cs:
        rp = rel(path)
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except Exception as exc:
            error("cannot read C# file %s: %s" % (rp, exc))
            continue
        if os.path.getsize(path) == 0:
            zero_byte.append(rp)
        if "Dummy class" in text:
            dummy_files.append(rp)
        if not os.path.isfile(path + ".meta"):
            missing_meta.append(rp)
        matches = list(HARD_MARKER.finditer(text))
        if matches:
            hard_markers.append(rp)
            hard_marker_occurrences += len(matches)
            marker_lines[rp] = []
            lines = text.splitlines()
            for m in matches[:5]:
                line_no = text.count("\n", 0, m.start()) + 1
                line_text = lines[line_no - 1].strip() if 0 < line_no <= len(lines) else ""
                marker_lines[rp].append({"line": line_no, "text": line_text[:160]})
    details["scripts_cs"] = len(scripts_cs)
    details["firstpass_cs"] = len(firstpass_cs)
    details["all_cs"] = len(all_cs)
    details["hard_marker_files"] = len(hard_markers)
    details["hard_marker_occurrences"] = hard_marker_occurrences
    details["zero_byte_cs"] = sorted(zero_byte)
    details["dummy_class_cs"] = len(dummy_files)
    details["missing_cs_meta"] = sorted(missing_meta)
    details["hard_markers"] = marker_lines

    if len(scripts_cs) < 300:
        error("too few exported Assembly-CSharp scripts: %d" % len(scripts_cs))
    if hard_markers:
        error(
            "%d C# file(s) contain unrecovered IL markers that cannot compile: %s"
            % (len(hard_markers), ", ".join(hard_markers))
        )
    if zero_byte:
        warn("%d zero-byte C# file(s): %s" % (len(zero_byte), ", ".join(sorted(zero_byte))))
    if dummy_files:
        warn("%d C# file(s) are still Dummy class stubs" % len(dummy_files))
    if missing_meta:
        warn("%d C# file(s) have no .cs.meta: %s" % (len(missing_meta), ", ".join(sorted(missing_meta))))

    # Shader stubs.
    shaders = _walk_files(os.path.join(project, "Assets"), ".shader")
    dummy_shaders = []
    for path in shaders:
        with open(path, encoding="utf-8", errors="replace") as handle:
            shader_text = handle.read()
        if "DummyShaderTextExporter" in shader_text:
            dummy_shaders.append(rel(path))
    details["shaders"] = len(shaders)
    details["dummy_shaders"] = len(dummy_shaders)
    details["dummy_shader_files"] = sorted(dummy_shaders)
    if dummy_shaders:
        warn("%d/%d shader(s) are AssetRipper DummyShaderTextExporter stubs" % (len(dummy_shaders), len(shaders)))

    details["unity_version"] = version
    return {"project": os.path.basename(project), "errors": errors, "warnings": warnings, "counts": details}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("project")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)
    report = validate_project(args.project)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    counts = report["counts"]
    print(
        "[preflight] Unity %s scripts=%s firstpass=%s plugin_dlls=%s scenes=%s"
        % (
            counts.get("unity_version"),
            counts.get("scripts_cs"),
            counts.get("firstpass_cs"),
            counts.get("plugin_dlls"),
            len(counts.get("scenes", [])),
        )
    )
    print(
        "[preflight] hard_marker_files=%s hard_marker_occurrences=%s dummy_cs=%s zero_byte=%s missing_cs_meta=%s dummy_shaders=%s"
        % (
            counts.get("hard_marker_files", 0),
            counts.get("hard_marker_occurrences", 0),
            counts.get("dummy_class_cs", 0),
            len(counts.get("zero_byte_cs", [])),
            len(counts.get("missing_cs_meta", [])),
            counts.get("dummy_shaders", 0),
        )
    )
    for note in report["warnings"]:
        print("[preflight] WARN: " + note)
    for failure in report["errors"]:
        print("[preflight] FAIL: " + failure)
    failures = len(report["errors"])
    if args.strict:
        failures += len(report["warnings"])
    if failures:
        print("[preflight] RESULT: FAILED (%d error(s), %d warning(s))" % (len(report["errors"]), len(report["warnings"])))
        return 1
    print("[preflight] RESULT: OK (%d warning(s))" % len(report["warnings"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
