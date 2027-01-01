#!/usr/bin/env python3
"""Assemble the Taming Unity project for CI from the AssetRipper export artifact.

Usage: prepare_project.py <taming-unity-export.zip> <UnityProject dir>
       prepare_project.py --selftest

The AssetRipper full-project export (output/taming/ExportedProject) is
extracted into a Unity project, then patched so the managed plugin assemblies
exported from the original Windows IL2CPP build are also loaded by the Unity
Editor (AssetRipper exports them as player-only, which would hide
UnityEngine.UI / TextMeshPro / Spine / DOTween / URP types from the compiler),
duplicate AssemblyInfo files are dropped, and the batch-mode iOSBuild editor
script is installed.
"""
import hashlib
import os
import re
import shutil
import sys
import tempfile
import zipfile

EXPORT_PREFIX = "taming/ExportedProject/"

# Duplicate [assembly: AssemblyVersion] attributes exported by AssetRipper.
DROP_FILES = {
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    # Engine module DLLs exported into Assets/Plugins although the Unity editor
    # and iOS player provide them; unused by game scripts and conflicting with
    # the built-in engine assemblies.
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    # Compiler-generated Roslyn helper; AssetRipper writes it as a zero-byte
    # stub with no .meta when there is no array initializer data.
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
}

# Original ProjectSettings/EditorBuildSettings.asset scene list (9 scenes).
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
EXPECTED_UNITY_VERSION = "6000.0.85f1"
EDITOR_SCRIPT_SOURCE = "iOSBuild.cs"
EDITOR_SCRIPT_TARGET = "Assets/Editor/iOSBuild.cs"

# AssetRipper/Cpp2IL empty-attribute-text bug (metadata 29+): the original URP
# assembly has [MovedFrom("")] (empty namespace) on FullScreenPassRendererFeature
# but the export serializes the string as null (CustomAttribute blob 0xFF).
# Unity 6000.0.85f1's MovedFromExtractor calls sourceNamespace.Split('.') on it
# (ApiUpdater.MovedFromExtractor Program.cs:85) and throws NullReferenceException,
# aborting Bee script compilation before Roslyn/csc runs. Restore the serialized
# empty string (one byte in the blob: 0xFF null -> 0x00 empty) in the extracted
# copy; the export artifact is immutable. Strict SHA-256 guards make a different
# or updated export fail loudly instead of silently corrupting the assembly.
MOVEDFROM_DLL = "Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll"
MOVEDFROM_DLL_SHA256 = "061dd3dce9c5f406048034d25ec60278f72066a643ed09ff459e37aea609c8a0"
MOVEDFROM_DLL_PATCHED_SHA256 = "de625845260fed4d16fce27ef65e3893d90c20252c79e504e49d5b23801cfe87"
MOVEDFROM_NULL_BLOB = bytes.fromhex("050100ff0000")
MOVEDFROM_EMPTY_BLOB = bytes.fromhex("050100000000")


class PrepareError(RuntimeError):
    """Input or post-condition failure reported as a clean ERROR line."""


def extract_export(zip_path, project, min_files=1000):
    if not os.path.isfile(zip_path):
        raise PrepareError("export zip not found: " + zip_path)
    os.makedirs(project, exist_ok=True)
    count = 0
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        prefixed = [n for n in names if n.startswith(EXPORT_PREFIX)]
        if not prefixed:
            raise PrepareError(
                "export zip has no %r entries (top-level entries: %s)"
                % (EXPORT_PREFIX, sorted({n.split("/")[0] for n in names})[:10]))
        for info in zf.infolist():
            name = info.filename
            if not name.startswith(EXPORT_PREFIX) or name.endswith("/"):
                continue
            rel = name[len(EXPORT_PREFIX):]
            if not rel or rel.startswith("/") or ".." in rel.split("/"):
                raise PrepareError("unsafe zip member path: " + name)
            dst = os.path.join(project, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with zf.open(info) as src, open(dst, "wb") as out:
                shutil.copyfileobj(src, out)
            count += 1
    if count < min_files:
        raise PrepareError("export zip had too few files: %d" % count)
    return count


def rel_posix(path, start):
    """Stable forward-slash relative path (identical on Windows and POSIX)."""
    return os.path.relpath(path, start).replace(os.sep, "/")


def drop_files(project):
    removed = []
    for rel in sorted(DROP_FILES):
        for suffix in ("", ".meta"):
            path = os.path.join(project, *rel.split("/")) + suffix
            if os.path.exists(path):
                os.remove(path)
                removed.append(rel + suffix)
    return removed


def enable_editor_for_plugins(project, min_patched=20):
    """AssetRipper marks managed plugins as player-only (Editor enabled: 0).
    Re-enable Editor so Assembly-CSharp and Assembly-CSharp-Editor can
    reference them."""
    plugins = os.path.join(project, "Assets", "Plugins")
    if not os.path.isdir(plugins):
        raise PrepareError("Assets/Plugins directory missing from export")
    # Accept LF and CRLF metadata (read/write with newline="" to preserve the
    # file's existing line endings instead of converting them).
    pattern = re.compile(r"(\r?\n    Editor:\r?\n      enabled: )0(\r?\n)")
    enabled_pattern = re.compile(r"\r?\n    Editor:\r?\n      enabled: 1\r?\n")
    disabled_pattern = re.compile(r"\r?\n    Editor:\r?\n      enabled: 0\r?\n")
    patched = []
    for root, _dirs, files in os.walk(plugins):
        for name in sorted(files):
            if not name.endswith(".dll.meta"):
                continue
            path = os.path.join(root, name)
            with open(path, encoding="utf-8", errors="replace", newline="") as handle:
                text = handle.read()
            new_text, n = pattern.subn(r"\g<1>1\g<2>", text)
            if n:
                with open(path, "w", encoding="utf-8", newline="") as handle:
                    handle.write(new_text)
                patched.append(rel_posix(path, project))
            elif not enabled_pattern.search(text):
                raise PrepareError("plugin meta has no Editor platform entry: " + path)
    if len(patched) < min_patched:
        raise PrepareError("expected >=%d plugin metas patched, got %d" % (min_patched, len(patched)))
    # Post-condition: no Editor-disabled plugin meta remains.
    still_disabled = []
    for root, _dirs, files in os.walk(plugins):
        for name in sorted(files):
            if not name.endswith(".dll.meta"):
                continue
            path = os.path.join(root, name)
            with open(path, encoding="utf-8", errors="replace", newline="") as handle:
                text = handle.read()
            if disabled_pattern.search(text):
                still_disabled.append(rel_posix(path, project))
    if still_disabled:
        raise PrepareError("plugin metas still Editor-disabled: %s" % still_disabled[:5])
    return patched


def repair_empty_movedfrom_attribute(project):
    """Fix [MovedFrom(null)] -> [MovedFrom("")] in the exported URP DLL."""
    path = os.path.join(project, *MOVEDFROM_DLL.split("/"))
    if not os.path.isfile(path):
        raise PrepareError("missing plugin DLL: " + MOVEDFROM_DLL)
    with open(path, "rb") as handle:
        data = bytearray(handle.read())
    digest = hashlib.sha256(data).hexdigest()
    if digest == MOVEDFROM_DLL_PATCHED_SHA256:
        return path
    if digest != MOVEDFROM_DLL_SHA256:
        raise PrepareError("unexpected sha256 for %s: %s" % (MOVEDFROM_DLL, digest))
    if data.count(MOVEDFROM_NULL_BLOB) != 1:
        raise PrepareError("expected exactly one MovedFrom null blob in " + MOVEDFROM_DLL)
    offset = data.find(MOVEDFROM_NULL_BLOB)
    data[offset:offset + len(MOVEDFROM_EMPTY_BLOB)] = MOVEDFROM_EMPTY_BLOB
    if hashlib.sha256(data).hexdigest() != MOVEDFROM_DLL_PATCHED_SHA256:
        raise PrepareError("patched DLL sha256 mismatch for " + MOVEDFROM_DLL)
    tmp = path + ".movedfrom.tmp"
    with open(tmp, "wb") as handle:
        handle.write(data)
    os.replace(tmp, path)
    return path


def install_editor_script(project):
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), EDITOR_SCRIPT_SOURCE)
    if not os.path.isfile(src):
        raise PrepareError("missing editor script source: " + src)
    dst = os.path.join(project, *EDITOR_SCRIPT_TARGET.split("/"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)


def project_version(project):
    path = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    if not os.path.isfile(path):
        raise PrepareError("ProjectSettings/ProjectVersion.txt missing")
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"m_EditorVersion:\s*(\S+)", text)
    if not m:
        raise PrepareError("ProjectVersion.txt has no m_EditorVersion")
    return m.group(1)


def validate(project, min_scripts=300, min_plugins=20):
    version = project_version(project)
    if version != EXPECTED_UNITY_VERSION:
        raise PrepareError("export Unity version %s != expected %s" % (version, EXPECTED_UNITY_VERSION))
    for rel in ("Assets", "ProjectSettings", "Packages/manifest.json"):
        if not os.path.exists(os.path.join(project, *rel.split("/"))):
            raise PrepareError("missing project path: " + rel)
    settings_path = os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset")
    settings = open(settings_path, encoding="utf-8", errors="replace").read()
    listed = re.findall(r"path: (Assets/[^\n]+\.unity)", settings)
    if tuple(p.strip() for p in listed) != EXPECTED_SCENES:
        raise PrepareError("EditorBuildSettings scenes mismatch: %r" % (listed,))
    for rel in EXPECTED_SCENES:
        path = os.path.join(project, *rel.split("/"))
        metapath = path + ".meta"
        if not os.path.isfile(path) or not os.path.isfile(metapath):
            raise PrepareError("scene or meta missing: " + rel)
    scripts = []
    for root, _dirs, files in os.walk(os.path.join(project, "Assets", "Scripts")):
        scripts.extend(f for f in files if f.endswith(".cs"))
    if len(scripts) < min_scripts:
        raise PrepareError("too few exported scripts: %d" % len(scripts))
    plugin_dlls = []
    plugins = os.path.join(project, "Assets", "Plugins")
    for name in os.listdir(plugins):
        if name.endswith(".dll"):
            plugin_dlls.append(name)
    if len(plugin_dlls) < min_plugins:
        raise PrepareError("too few plugin DLLs: %d" % len(plugin_dlls))
    editor_script = os.path.join(project, *EDITOR_SCRIPT_TARGET.split("/"))
    if not os.path.isfile(editor_script):
        raise PrepareError("iOSBuild.cs editor script missing")
    for rel in sorted(DROP_FILES):
        for suffix in ("", ".meta"):
            if os.path.exists(os.path.join(project, *rel.split("/")) + suffix):
                raise PrepareError("duplicate exported file was not dropped: " + rel + suffix)
    movedfrom_dll = os.path.join(project, *MOVEDFROM_DLL.split("/"))
    if os.path.isfile(movedfrom_dll):
        with open(movedfrom_dll, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        if digest != MOVEDFROM_DLL_PATCHED_SHA256:
            raise PrepareError("MovedFrom empty-attribute repair missing for %s: %s"
                               % (MOVEDFROM_DLL, digest))
    print("Prepared UnityProject: %d scripts, %d plugin DLLs, %d scenes, Unity %s"
          % (len(scripts), len(plugin_dlls), len(EXPECTED_SCENES), version))
    return {"scripts": len(scripts), "plugin_dlls": len(plugin_dlls), "scenes": len(EXPECTED_SCENES)}


def prepare(zip_path, project):
    # Preserve an existing UnityProject/Library (restored from the CI cache)
    # across the clean re-extraction so Unity does not rebuild its whole import
    # database from scratch on every run.
    library = os.path.join(project, "Library")
    backup = project + ".library-cache-backup"
    if os.path.isdir(backup):
        shutil.rmtree(backup)
    library_saved = os.path.isdir(library)
    if library_saved:
        shutil.move(library, backup)
    try:
        if os.path.exists(project):
            shutil.rmtree(project)
        extracted = extract_export(zip_path, project)
        removed = drop_files(project)
        patched = enable_editor_for_plugins(project)
        repair_empty_movedfrom_attribute(project)
        install_editor_script(project)
        stats = validate(project)
    finally:
        if library_saved and os.path.isdir(backup):
            if os.path.isdir(library):
                shutil.rmtree(library)
            shutil.move(backup, library)
    stats["extracted"] = extracted
    stats["dropped"] = removed
    stats["plugin_metas_patched"] = len(patched)
    stats["library_preserved"] = library_saved
    print("prepare_project OK: extracted=%d dropped=%d plugin_metas_patched=%d library_preserved=%s"
          % (extracted, len(removed), len(patched), library_saved))
    return stats


def selftest():
    tmp = tempfile.mkdtemp(prefix="taming-prep-")
    try:
        zip_path = os.path.join(tmp, "export.zip")
        with zipfile.ZipFile(zip_path, "w") as zf:
            # Exercise both LF and CRLF metas so the Windows and macOS paths stay covered.
            zf.writestr(EXPORT_PREFIX + "Assets/Plugins/Test.dll.meta",
                        "fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\nPluginImporter:\n  platformData:\n    Any:\n      enabled: 1\n    Editor:\n      enabled: 0\n")
            zf.writestr(EXPORT_PREFIX + "Assets/Plugins/TestCrlf.dll.meta",
                        "fileFormatVersion: 2\r\nguid: fedcba9876543210fedcba9876543210\r\nPluginImporter:\r\n  platformData:\r\n    Any:\r\n      enabled: 1\r\n    Editor:\r\n      enabled: 0\r\n")
            zf.writestr(EXPORT_PREFIX + "Assets/Plugins/Test.dll", b"MZ")
            zf.writestr(EXPORT_PREFIX + "Assets/Plugins/TestCrlf.dll", b"MZ")
            zf.writestr(EXPORT_PREFIX + "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs", "")
            zf.writestr(EXPORT_PREFIX + "ProjectSettings/ProjectVersion.txt",
                        "m_EditorVersion: %s\n" % EXPECTED_UNITY_VERSION)
            zf.writestr(EXPORT_PREFIX + "Packages/manifest.json", "{}")
            scenes = "".join("  - enabled: 1\n    path: %s\n" % p for p in EXPECTED_SCENES)
            zf.writestr(EXPORT_PREFIX + "ProjectSettings/EditorBuildSettings.asset",
                        "EditorBuildSettings:\n  m_Scenes:\n" + scenes)
            for p in EXPECTED_SCENES:
                zf.writestr(EXPORT_PREFIX + p, "")
                zf.writestr(EXPORT_PREFIX + p + ".meta", "fileFormatVersion: 2\n")
        project = os.path.join(tmp, "UnityProject")
        extracted = extract_export(zip_path, project, min_files=1)
        assert extracted >= 1
        drop_files(project)
        patched = enable_editor_for_plugins(project, min_patched=2)
        assert patched == ["Assets/Plugins/Test.dll.meta", "Assets/Plugins/TestCrlf.dll.meta"], patched
        text = open(os.path.join(project, "Assets", "Plugins", "Test.dll.meta"), encoding="utf-8").read()
        assert "\n    Editor:\n      enabled: 1\n" in text
        crlf_bytes = open(os.path.join(project, "Assets", "Plugins", "TestCrlf.dll.meta"), "rb").read()
        assert b"\r\n    Editor:\r\n      enabled: 1\r\n" in crlf_bytes, crlf_bytes
        install_editor_script(project)
        validate(project, min_scripts=0, min_plugins=0)
        print("selftest OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if len(argv) == 2 and argv[1] == "--selftest":
        selftest()
        return 0
    if len(argv) != 3:
        print("usage: prepare_project.py <taming-unity-export.zip> <UnityProject dir>", file=sys.stderr)
        return 2
    try:
        prepare(argv[1], argv[2])
        return 0
    except PrepareError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
