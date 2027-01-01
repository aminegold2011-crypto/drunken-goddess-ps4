#!/usr/bin/env python3
import datetime, hashlib, json, os, subprocess

REPO = r"C:\dgps4-a58\repo"
TAM = os.path.join(REPO, "taming", "tam17")
EVID = os.path.join(TAM, "evidence")
OUT = os.path.join(EVID, "manifest.json")


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def rel(p):
    return os.path.relpath(p, REPO).replace("\\", "/")


files = []
for root in (os.path.join(TAM, "overrides"), EVID):
    for dirpath, _, names in os.walk(root):
        for n in sorted(names):
            p = os.path.join(dirpath, n)
            if os.path.abspath(p) == os.path.abspath(OUT):
                continue
            files.append({"path": rel(p), "bytes": os.path.getsize(p), "sha256": sha256(p)})
files.sort(key=lambda x: x["path"])

base = json.load(open(os.path.join(EVID, "baseline_compile.json"), encoding="utf-8"))
final = json.load(open(os.path.join(EVID, "final_compile.json"), encoding="utf-8"))
cmpf = json.load(open(os.path.join(EVID, "final_vs_baseline.json"), encoding="utf-8"))


def summ(d):
    return {k: d[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors",
                              "files_zero_error", "files_zero_error_zero_markers")}


manifest = {
    "schema": "tam17-owner-manifest/1",
    "task": "tam17",
    "owner_agent": 58,
    "branch": "agent-58/tam17",
    "base_main": "613896ee",
    "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "toolchain": {
        "dotnet": "11.0.101",
        "csc": r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll",
        "compile_driver": r"C:\taming\tools\compile_real.py",
        "ilspycmd": "11.3.0.10298",
        "python": "3.12.10",
        "recovered_dll": {
            "path": r"C:\taming\GameAssemblies\Assembly-CSharp.dll",
            "bytes": 3726848,
            "sha256": sha256(r"C:\taming\GameAssemblies\Assembly-CSharp.dll"),
        },
    },
    "baseline": summ(base) | {"markers_total": sum(base["per_file_markers"].values())},
    "final": summ(final) | {"markers_total": sum(final["per_file_markers"].values())},
    "delta": cmpf["delta"],
    "conservation": cmpf["conservation"],
    "changed_files": cmpf["changed_files"],
    "regressions_errors": cmpf["regressions_errors"],
    "regressions_markers": cmpf["regressions_markers"],
    "baseline_inputs": {
        "WRMY/Opening/PlayerNameEntry.cs": {
            "bytes": 115894,
            "sha256": "8e85bbb68412facc965207bc33a4d06449029c87cab5e4fa9d67894b973790f4",
            "errors": 272, "markers": 393,
        },
        "WRMY/Lobby/OpeningStageScript.cs": {
            "bytes": 173458,
            "sha256": "a1f6890d8e8384e3927ce78c2d30869fb356d77f05aae1e9e69e960878e9a1dd",
            "errors": 302, "markers": 627,
        },
        "ArinRequest.cs": {
            "bytes": 224111,
            "sha256": "1f58c3e76ca3ac2f130774bb41a388539e4ee635d0050dc105ef7dce852b4bb4",
            "errors": 387, "markers": 873, "status": "BLOCKED - no override shipped",
        },
        "Reception/Controllers/ExpressionResolver.cs": {
            "bytes": 118755,
            "sha256": "3f6e91ed24bf85b9f41f016461a78ce8ecefe35b2ee3e2ebb786337bf0e75d3c",
            "errors": 288, "markers": 543, "status": "BLOCKED - no override shipped",
        },
    },
    "helper_deliverables": {
        "agent-42": {
            "branch": "agent-42/help-tam17",
            "commit": "f1946e90e974ec73818bf21f95a3392d04bdd31e",
            "file": "WRMY/Lobby/OpeningStageScript.cs",
            "override_sha256": "930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71",
            "owner_verification": "oss_only_vs_baseline.json (0e/0mk, -302e/-627mk, 0 regressions)",
        },
        "agent-43": {
            "branch": "agent-43/help-tam17",
            "commit": "12868fa0acf26b4e077cca1c6e68e365765eb3fa",
            "audit": "evidence/blockers/agent-43/, helper report copied as helper-report.md",
            "owner_verification": "evidence/blockers/agent-43/owner_verification.json (all checks pass)",
        },
        "agent-55": {
            "status": "no candidate branch agent-55/help-tam17 existed at integration time; original PNE reconstructed and verified by owner",
        },
    },
    "evidence_files": files,
    "evidence_total_bytes": sum(f["bytes"] for f in files),
}
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(manifest, indent=1) + "\n")
print("wrote", OUT, "files", len(files), "bytes", manifest["evidence_total_bytes"])
